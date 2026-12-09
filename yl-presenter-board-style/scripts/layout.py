"""Resolve a named landscape presenter style to display-pixel bounds."""
import argparse
import json
from pathlib import Path


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def resolve_style(style, profile=None):
    path = Path(style).expanduser()
    if not path.is_file():
        config = Path(profile) if profile else Path.home() / ".config/yl-toolbox/profile.json"
        names = read(config).get("video", {}).get("presenter_board_styles", {})
        if style not in names:
            raise ValueError(f"Unknown style {style!r}. Supply a preset path or registered name.")
        path = config.parent / Path(names[style]).expanduser()
    result = read(path)
    if result.get("schema") != 1:
        raise ValueError("Expected a version 1 presenter-board preset.")
    if "watermark" in result:
        mark = result["watermark"]
        for face in [mark, *mark.get("caption_guard", {}).get("lines", [])]:
            face["font_file"] = str((path.parent / Path(face["font_file"]).expanduser()).resolve())
    return result


def geometry(preset, width, height):
    if width <= height or min(width, height) < 2:
        raise ValueError("Use a positive landscape canvas.")
    windows = {}
    for mode in ("split", "hero", "demo"):
        rect = preset["windows"][mode]
        if len(rect) != 4 or not (0 <= rect[0] < rect[2] <= 1 and 0 <= rect[1] < rect[3] <= 1):
            raise ValueError(f"Invalid rectangle for {mode}.")
        windows[mode] = [round(v * (width if i % 2 == 0 else height)) for i, v in enumerate(rect)]
    lines = preset["caption_centres"]
    if not 0 < lines[0] < lines[1] < 1:
        raise ValueError("Caption centres must be ordered and inside the canvas.")
    layout = {"width": width, "height": height, "windows": windows,
            "caption_centres": [round(v * height) for v in lines],
            "palette": preset["palette"], "style": preset["name"]}
    if "watermark" in preset:
        layout["watermark"] = preset["watermark"]
    opening = preset.get("opening")
    if opening and opening.get("mode") == "fullscreen_to_split":
        if float(opening["transition_seconds"]) <= 0:
            raise ValueError("Opening transition duration must be positive.")
        layout["opening"] = {**opening, "start_rect": [0, 0, width, height],
                             "end_rect": windows["split"]}
    return layout


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--style", required=True)
    parser.add_argument("--profile")
    parser.add_argument("--width", type=int, default=1920)
    parser.add_argument("--height", type=int, default=1080)
    parser.add_argument("--texture-out", type=Path, help="Render the shared, text-pattern background PNG.")
    parser.add_argument("--captions", type=Path, help="Final UTF-8 SRT with the actual subtitle lines.")
    parser.add_argument("--no-captions", action="store_true", help="Prepare a background for a caption-free video.")
    args = parser.parse_args()
    layout = geometry(resolve_style(args.style, args.profile), args.width, args.height)
    if args.captions and args.no_captions:
        parser.error("Choose --captions or --no-captions.")
    if args.texture_out:
        from texture import render_background
        if not args.no_captions and not args.captions and layout.get("watermark", {}).get("caption_guard"):
            parser.error("The preset protects subtitle regions. Supply --captions or --no-captions.")
        layout["rendered_texture"] = render_background(layout, args.captions, args.texture_out)
    elif args.captions or args.no_captions:
        parser.error("Subtitle inputs apply to --texture-out.")
    print(json.dumps(layout, ensure_ascii=False, indent=2))
