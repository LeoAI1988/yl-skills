#!/usr/bin/env python3
"""Validate a rendered cover and its manifest."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import math
from tech_background import texture_pixels, prepared_background, STYLE_VERSION, BACKGROUND_ID, BACKGROUND_SHA256
from render_bold_cover import avatar_layer, render_line_image, yellow_character_count
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True, type=Path)
    parser.add_argument("--manifest", type=Path, help="Private manifest path; defaults beside image")
    parser.add_argument("--portrait-layout", type=Path, help="Independent external fixed portrait layout to verify")
    parser.add_argument("--expected-title")
    parser.add_argument("--expected-primary-title")
    parser.add_argument("--expected-supplement")
    parser.add_argument("--source-mode", choices=("screenshot", "script", "video"))
    parser.add_argument(
        "--check-line-overlap",
        action="store_true",
        help="Reject headline lines whose visible glyph areas overlap too heavily.",
    )
    parser.add_argument(
        "--allow-sparse-headline",
        action="store_true",
        help="Deprecated compatibility flag; concise headlines are accepted by default.",
    )
    parser.add_argument("--width", type=int, default=1080)
    parser.add_argument("--height", type=int, default=1440)
    parser.add_argument("--min-title-width", type=int,
                        help="Planned minimum visible glyph width of the widest line, in output pixels")
    args = parser.parse_args()
    if not args.expected_title and not args.expected_primary_title:
        parser.error("pass --expected-title or --expected-primary-title")
    if args.min_title_width is not None and not 0 < args.min_title_width <= args.width:
        parser.error("minimum title width must be within the canvas")
    return args


def visible_content_units(text: str) -> int:
    """Count visible letters, numbers, and CJK characters for density checks."""
    return len(re.findall(r"[\w\u3400-\u9fff]", text, flags=re.UNICODE))


def measure_headline(image, plate, line_styles, terms, font_path, excluded_portrait=None):
    # Only ink brighter than the same position on the text-free plate counts.
    # Dark outlines over circuit details and a light shirt are not title pixels.
    added = ImageChops.subtract(image.convert("L"), plate.convert("L"))
    visible = added.point(lambda value: 255 if value > 24 else 0)
    if excluded_portrait:
        ImageDraw.Draw(visible).rectangle(excluded_portrait, fill=0)
    red, green, blue = image.split()
    white = ImageChops.darker(ImageChops.darker(red, green), blue).point(
        lambda value: 255 if value >= 232 else 0)
    warm = ImageChops.subtract(red, blue).point(lambda value: 255 if value > 80 else 0)
    yellow = ImageChops.darker(red.point(lambda v: 255 if v > 200 else 0),
                               green.point(lambda v: 255 if v > 120 else 0))
    white = ImageChops.darker(white, visible)
    yellow = ImageChops.darker(ImageChops.darker(yellow, warm), visible)
    rows = []
    for style in line_styles:
        box = style["actualBounds"]
        white_line, yellow_line = white.crop(box), yellow.crop(box)
        bounds = ImageChops.lighter(white_line, yellow_line).getbbox()
        wrong_color = 0
        if font_path and terms:
            font = ImageFont.truetype(str(font_path), style["fontSize"])
            planned = render_line_image(style["text"], font, set(), set(terms), 0)
            planned = planned.crop(planned.getchannel("A").getbbox())
            if planned.size != white_line.size:
                raise ValueError("rendered glyph bounds differ from the recorded font and line layout")
            solid = planned.getchannel("A").point(lambda v: 255 if v == 255 else 0)
            white_face = planned.getchannel("B").point(lambda v: 255 if v >= 240 else 0)
            gold_face = ImageChops.subtract(planned.getchannel("R"), planned.getchannel("B"))
            gold_face = gold_face.point(lambda v: 255 if v >= 240 else 0)
            swapped = ImageChops.lighter(ImageChops.darker(white_face, yellow_line),
                                         ImageChops.darker(gold_face, white_line))
            wrong_color = ImageChops.darker(solid, swapped).histogram()[255]
        rows.append((white_line.histogram()[255], yellow_line.histogram()[255],
                     bounds[2] - bounds[0] if bounds else 0, wrong_color))
    return rows


def main() -> None:
    args = parse_args()
    errors: list[str] = []
    if not args.image.exists():
        errors.append(f"missing image: {args.image}")
    manifest_path = args.manifest or args.image.with_suffix(".json")
    if not manifest_path.exists():
        errors.append(f"missing manifest: {manifest_path}")

    if errors:
        print("VALIDATE_COVER=FAIL")
        for error in errors:
            print(f"- {error}")
        raise SystemExit(1)

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    fixed = manifest.get("fixedPortrait")
    portrait_layer = None
    if args.portrait_layout and not fixed:
        errors.append("independent fixed portrait expectation requires fixedPortrait evidence")
    if fixed:
        if not args.portrait_layout:
            errors.append("fixed portrait requires --portrait-layout as an independent expectation")
        else:
            try:
                from fixed_portrait import fixed_portrait_layer
                portrait_layer, expected = fixed_portrait_layer(manifest["avatar"], (args.width, args.height), args.portrait_layout)
                for key in ("layoutSha256", "avatarSha256", "x", "y", "width", "height", "approvedRightCropPx", "pixelMaskSha256", "referenceSha256"):
                    if fixed.get(key) != expected.get(key):
                        errors.append("fixed portrait differs: " + key)
                if len(manifest.get("lines", [])) < expected["minTitleLines"]:
                    errors.append("title has fewer lines than the user's fixed template requires")
            except (ValueError, OSError, KeyError) as error:
                errors.append("fixed portrait invalid: " + str(error))
    lines = manifest.get("lines", [])
    if not 1 <= len(lines) <= 4 or any(not isinstance(line, str) or not line.strip() for line in lines):
        errors.append("headline must contain 1-4 non-empty lines including supplement; prefer three semantic lines")
    with Image.open(args.image) as image:
        if image.size != (args.width, args.height):
            errors.append(f"dimensions {image.size} != {(args.width, args.height)}")
        if image.format != "PNG":
            errors.append(f"format {image.format} != PNG")
        preview = image.convert("RGB").resize((270, 360))
        colors = preview.getcolors(maxcolors=270 * 360)
        if colors is not None and len(colors) < 16:
            errors.append("image appears visually sparse or corrupted")

    if manifest.get("style") != "outlined-tech":
        errors.append("missing outlined technology style; legacy solid-black output is not accepted")
    if manifest.get("styleVersion") != STYLE_VERSION or manifest.get("background") != BACKGROUND_ID:
        errors.append("approved mature circuit template identity is required")
    if manifest.get("backgroundSha256") != BACKGROUND_SHA256:
        errors.append("background master hash does not match the approved template")
    if manifest.get("outline") != {"align": "outside", "width": 9}:
        errors.append("9px outward black outline is required")
    if manifest.get("boxedTerms"):
        errors.append("yellow rectangles are not part of this style")
    if manifest.get("lineAlignment") != "left":
        errors.append("all lines must share the left edge")
    if len(manifest.get("yellowTerms", [])) > 3:
        errors.append("at most three yellow keywords are allowed")
    title = manifest.get("title", "")
    if "".join(lines) != title:
        errors.append("line text does not reconstruct exact headline")
    terms = manifest.get("yellowTerms", [])
    accent = manifest.get("accent")
    if accent not in ("yellow", "none") or bool(terms) != (accent == "yellow"):
        errors.append("accent and selected yellow keywords must agree")
    for term in terms:
        if not term or not any(term in line for line in lines):
            errors.append("each yellow keyword must occur within a title line")
    if yellow_character_count(lines, terms) > math.ceil(sum(c.isalnum() for c in title)/3):
        errors.append("yellow emphasis exceeds one third of headline, rounded up")
    with Image.open(args.image) as rendered:
        # Exclude measured visible text and portrait bounds, rather than reserving
        # a fixed corridor that can legitimately contain large lower-left words.
        expected = prepared_background(args.width, args.height).convert("RGB")
        sample = Image.new("L", expected.size, 255)
        draw = ImageDraw.Draw(sample)
        boxes = [style.get("actualBounds") for style in manifest.get("lineStyles", [])]
        portrait = manifest.get("avatarPlacement", {}).get("visibleBounds")
        if manifest.get("avatar") and not portrait:
            errors.append("portrait visible bounds missing")
        for box in boxes + ([portrait] if portrait else []):
            if (not isinstance(box, list) or len(box) != 4
                    or any(not isinstance(v, (int, float)) or not math.isfinite(v) for v in box)):
                errors.append("measured visible bounds missing or invalid")
                continue
            x0,y0,x1,y1 = box
            if not (0 <= x0 < x1 <= args.width and 0 <= y0 < y1 <= args.height):
                errors.append("visible bounds exceed canvas")
                continue
            draw.rectangle((max(0,x0-3),max(0,y0-3),min(args.width-1,x1+3),min(args.height-1,y1+3)), fill=0)
        samples = sample.histogram()[255]
        if samples < args.width * args.height * .12:
            errors.append("insufficient exposed background for verification")
        diff = ImageChops.difference(rendered.convert("RGB"), expected)
        channels = diff.split()
        worst = ImageChops.lighter(ImageChops.lighter(channels[0],channels[1]),channels[2])
        bad = ImageChops.multiply(worst.point(lambda v: 255 if v > 2 else 0),sample).histogram()[255]
        if samples and bad / samples > .02:
            errors.append("exposed background pixels differ from the approved master")
        if not boxes or [row.get("text") for row in manifest.get("lineStyles", [])] != lines:
            errors.append("each title line needs measured bounds for ink verification")
        if not errors:
            placement = manifest.get("avatarPlacement", {})
            avatar = manifest.get("avatar")
            if (avatar and not fixed and Path(avatar).is_file()
                    and all(key in placement for key in ("scale", "xShift", "yShift"))):
                portrait_layer = avatar_layer(Path(avatar), expected.size, placement["scale"],
                                              placement["xShift"], placement["yShift"])
            if portrait_layer is not None:
                expected = Image.alpha_composite(expected.convert("RGBA"), portrait_layer).convert("RGB")
            # Older adaptive manifests may travel without the external cutout.
            excluded = portrait if avatar and portrait_layer is None else None
            font_path = Path(manifest["font"]) if manifest.get("font") else None
            if font_path and not font_path.is_file():
                font_path = None
            try:
                rows = measure_headline(rendered.convert("RGB"), expected, manifest["lineStyles"],
                                        terms, font_path, excluded)
            except (KeyError, ValueError, OSError) as error:
                errors.append(f"headline ink check failed: {error}")
                rows = []
        if not errors:
            white_area = sum(white for white, _, _, _ in rows)
            yellow_area = sum(yellow for _, yellow, _, _ in rows)
            widest = max(width for _, _, width, _ in rows)
            print(f"TITLE_INK white_share={white_area / max(1, white_area + yellow_area):.1%} "
                  f"widest_line_px={widest} color_check={'glyph' if font_path and terms else 'line'}")
            if white_area <= yellow_area:
                errors.append("white must occupy the majority of the visible headline ink")
            for line, (white, yellow, _, wrong_color) in zip(lines, rows):
                if not white and not yellow:
                    errors.append(f"no visible headline ink in line: {line}")
                if bool(yellow) != any(term in line for term in terms):
                    errors.append(f"actual yellow ink differs from selected keywords in line: {line}")
                if wrong_color:
                    errors.append(f"wrong color on keyword or surrounding glyphs in line: {line}")
            if args.min_title_width is not None and widest < args.min_title_width:
                errors.append(f"widest visible title line is {widest}px, planned minimum is {args.min_title_width}px")
    if any(abs(x.get("angle", 0)) > 0.001 for x in manifest.get("lineStyles", [])):
        errors.append("rotated text is not part of technology cover style")

    if args.expected_title:
        expected = args.expected_title.replace("|", "").replace("\n", "").strip()
        if manifest.get("title") != expected:
            errors.append(f"title {manifest.get('title')!r} != {expected!r}")
    if args.expected_primary_title:
        expected_primary = args.expected_primary_title.replace("|", "").replace("\n", "").strip()
        actual_primary = manifest.get("primaryTitle", manifest.get("title"))
        if actual_primary != expected_primary:
            errors.append(f"primary title {actual_primary!r} != {expected_primary!r}")
    if args.expected_supplement is not None:
        expected_supplement = args.expected_supplement.replace("|", "").replace("\n", "").strip()
        if manifest.get("supplement", "") != expected_supplement:
            errors.append(
                f"supplement {manifest.get('supplement', '')!r} != {expected_supplement!r}"
            )

    line_styles = manifest.get("lineStyles")
    if line_styles:
        if len(line_styles) != len(manifest.get("lines", [])):
            errors.append("line style count does not match line count")
        font_sizes = [style.get("fontSize", 0) for style in line_styles]
        angles = [abs(style.get("angle", 0)) for style in line_styles]
        title_bottom = max(
            style.get("y", 0) + round(style.get("fontSize", 0) * 1.12)
            for style in line_styles
        )
        bounds = [style.get("actualBounds") for style in line_styles]
        if len({b[0] for b in bounds if isinstance(b,list) and len(b)==4}) > 1:
            errors.append("visible headline lines do not share left edge")
        for style in line_styles:
            if style.get("portraitOverlapRatio", 0) >= .5:
                errors.append("portrait obscures headline")
        if args.check_line_overlap:
            for a,b in zip(bounds,bounds[1:]):
                if isinstance(a,list) and isinstance(b,list) and len(a)==len(b)==4 and a[3] > b[1]:
                    errors.append("visible headline line bounds overlap")
    digest = hashlib.sha256(args.image.read_bytes()).hexdigest()
    if manifest.get("sha256") != digest:
        errors.append("image hash does not match manifest")
    if args.image.stat().st_size < 10_000:
        errors.append(f"image file too small: {args.image.stat().st_size} bytes")

    if errors:
        print("VALIDATE_COVER=FAIL")
        for error in errors:
            print(f"- {error}")
        raise SystemExit(1)

    print(
        f"VALIDATE_COVER=PASS title={manifest['title']} "
        f"size={args.width}x{args.height} bytes={args.image.stat().st_size}"
    )


if __name__ == "__main__":
    main()
