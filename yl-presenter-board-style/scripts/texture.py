"""Render a reusable background plate using the active presenter preset."""
import hashlib
import math
import re
from pathlib import Path


def subtitle_rows(path):
    text = Path(path).read_text(encoding="utf-8-sig").strip()
    rows = []
    for block in re.split(r"\n[ \t]*\n", text):
        lines = block.splitlines()
        time_index = next((i for i, line in enumerate(lines[:2]) if "-->" in line), None)
        if time_index is None or not lines[time_index + 1:]:
            raise ValueError("Expected timed SRT cues followed by their subtitle lines.")
        rows.append([line.strip() for line in lines[time_index + 1:]])
    return rows


def render_background(layout, captions, destination):
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    width, height = layout["width"], layout["height"]
    paper = layout["palette"]["background"]
    image = Image.new("RGB", (width, height), paper)
    zones = []
    mark = layout.get("watermark")
    if mark:
        coordinates = (*mark["origin"], *mark["step"], mark["row_offset"], mark["reference_height"], mark["font_size"])
        if not all(math.isfinite(v) for v in coordinates) or min(mark["reference_height"], mark["font_size"]) <= 0:
            raise ValueError("Use finite grid coordinates and positive reference height and font size.")
        scale = height / mark["reference_height"]
        font = ImageFont.truetype(mark["font_file"], max(1, round(mark["font_size"] * scale)))
        x0, y0 = mark["origin"]
        dx, dy = mark["step"]
        if min(dx, dy) <= 0 or not mark["text"].strip():
            raise ValueError("A watermark requires text and positive grid spacing.")
        ink = Image.new("L", (width, height))
        draw = ImageDraw.Draw(ink)
        row = 0
        while (y := round((y0 + row * dy) * scale)) < height + font.size:
            x = x0 + (row % 2) * mark["row_offset"]
            while x * scale < width:
                draw.text((round(x * scale), y), mark["text"], font=font, fill=255, anchor="lm")
                x += dx
            row += 1
        image.paste(mark["color"], (0, 0, width, height), ink)
        guard = mark.get("caption_guard")
        if guard and captions:
            rows = subtitle_rows(captions)
            lines = guard["lines"]
            if len(lines) != len(layout["caption_centres"]) or any(len(cue) > len(lines) for cue in rows):
                raise ValueError("Match each rendered subtitle line to a configured reading zone.")
            mask = Image.new("L", image.size)
            draw = ImageDraw.Draw(mask)
            pad_x, pad_y = (round(v * scale) for v in guard["padding"])
            for i, (line, cy) in enumerate(zip(lines, layout["caption_centres"])):
                values = [cue[i] for cue in rows if len(cue) > i and cue[i]]
                if not values:
                    continue
                face = ImageFont.truetype(line["font_file"], max(1, round(line["font_size"] * scale)))
                half_width = round(max(face.getlength(value) for value in values) / 2) + pad_x
                half_height = round(line["height"] * scale / 2) + pad_y
                box = (max(0, width // 2 - half_width), max(0, cy - half_height),
                       min(width - 1, width // 2 + half_width), min(height - 1, cy + half_height))
                zones.append(box)
                draw.rectangle(box, fill=255)
            quiet = Image.new("RGB", image.size, paper)
            quiet.paste(guard["color"], (0, 0, width, height), ink)
            image.paste(quiet, (0, 0), mask.filter(ImageFilter.GaussianBlur(guard["feather"] * scale)))
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    image.save(destination, format="PNG")
    return {"file": str(destination.resolve()), "sha256": hashlib.sha256(destination.read_bytes()).hexdigest(),
            "caption_zones": zones}
