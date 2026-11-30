"""Render one work-scenario poster from local JSON and image files."""

import argparse
from html import escape
from io import BytesIO
import json
from pathlib import Path
import shutil
from string import Template
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops
from playwright.sync_api import Error as BrowserError, sync_playwright

ASSETS = Path(__file__).resolve().parent.parent / "assets"
DEFAULT_PROFILE = Path.home() / ".config/yl-toolbox/work-scenario-posters/profile.json"
SCALE = 2.5
QR_SIZE = 450
PROFILE_TEXT = (
    "brand", "series_label", "title_end", "offer", "offer_detail",
    "gains_heading", "price_note", "course_name", "course_detail", "qr_hint",
)
SCENE_TEXT = (
    "number", "sector", "headline", "pain", "solution", "comparison_label",
    "before_label", "after_label", "before", "after", "tool",
)


def load_object(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return data


def field(data, key, allow_blank=False):
    value = data.get(key)
    if not isinstance(value, str) or (not allow_blank and not value.strip()):
        raise ValueError(f"{key} must be a {'string' if allow_blank else 'nonempty string'}")
    return value


def local_file(value, config_path):
    path = (config_path.parent / Path(value).expanduser()).resolve()
    if not path.is_file():
        raise ValueError(f"File not found: {path}")
    return path


def text_markup(value):
    return escape(value).replace("\n", "<br>")


def poster_markup(profile, scene, profile_path, scene_path):
    title = profile.get("title_lines")
    if not isinstance(title, list) or len(title) != 3 or any(not isinstance(part, str) for part in title):
        raise ValueError("title_lines must contain three strings")
    gains = profile.get("gains")
    if not isinstance(gains, list) or len(gains) != 3 or any(not isinstance(item, dict) for item in gains):
        raise ValueError("gains must contain three objects with title and body")

    values = {key: text_markup(field(profile, key, key in {"title_end", "price_note"})) for key in PROFILE_TEXT}
    values.update({key: text_markup(field(scene, key)) for key in SCENE_TEXT})
    values.update(zip(("title_first", "title_start", "title_accent"), map(text_markup, title)))
    values["gains"] = "".join(
        '<li class="gain"><span class="index">'
        f'{index:02d}</span><div><h3>{text_markup(field(item, "title"))}</h3>'
        f'<p>{text_markup(field(item, "body").replace("{tool}", scene["tool"]))}</p></div></li>'
        for index, item in enumerate(gains, start=1)
    )
    qr_path = local_file(field(profile, "qr"), profile_path)
    values["stylesheet"] = escape((ASSETS / "poster.css").as_uri(), quote=True)
    values["cover"] = escape(local_file(field(profile, "cover"), profile_path).as_uri(), quote=True)
    values["image"] = escape(local_file(field(scene, "image"), scene_path).as_uri(), quote=True)
    values["font_style"] = ""
    if profile.get("font"):
        font_url = local_file(field(profile, "font"), profile_path).as_uri()
        values["font_style"] = (
            '<style>@font-face{font-family:YLBlack;'
            f'src:url("{font_url}");font-weight:900;}}</style>'
        )
    template = Template((ASSETS / "poster.html").read_text(encoding="utf-8"))
    return template.substitute(values), qr_path


def launch_browser(chromium, profile, profile_path):
    options = {
        "headless": True,
        "args": ["--allow-file-access-from-files", "--force-color-profile=srgb", "--disable-extensions"],
    }
    if profile.get("browser"):
        browser_path = local_file(field(profile, "browser"), profile_path)
        return chromium.launch(executable_path=str(browser_path), **options)
    if Path(chromium.executable_path).is_file():
        return chromium.launch(**options)
    for channel in ("chrome", "msedge"):
        try:
            return chromium.launch(channel=channel, **options)
        except BrowserError:
            continue
    executable = shutil.which("chromium")
    if executable:
        return chromium.launch(executable_path=executable, **options)
    raise ValueError("Install Playwright Chromium or set browser to your local Chromium executable")


def render(html_path, profile, profile_path):
    with sync_playwright() as pw:
        browser = launch_browser(pw.chromium, profile, profile_path)
        try:
            page = browser.new_page(viewport={"width": 1080, "height": 768}, device_scale_factor=SCALE)
            page.route("**/*", lambda route: route.abort() if route.request.url.startswith(("https:", "http:")) else route.continue_())
            page.goto(html_path.as_uri())
            page.evaluate(
                """async () => {
                    await Promise.all([...document.images].map(image => image.decode()));
                    await document.fonts.ready;
                }"""
            )
            overflow = page.evaluate(
                """() => {
                    const comparison = document.querySelector('.comparison');
                    const [before, arrow, after] = comparison.children;
                    const textOverlaps = (text, boundary) => {
                        const range = document.createRange();
                        range.selectNodeContents(text.querySelector('strong'));
                        return range.getBoundingClientRect().right > boundary;
                    };
                    return textOverlaps(before, arrow.getBoundingClientRect().left) ||
                           textOverlaps(after, comparison.getBoundingClientRect().right) ||
                           document.body.scrollWidth > 1080;
                }"""
            )
            if overflow:
                raise ValueError("Text overflows the poster. Shorten the affected copy.")
            footer = page.locator(".strip").bounding_box()
            qr = page.locator(".qr").bounding_box()
            if footer["height"] != 236 or qr["width"] != 180 or qr["height"] != 180:
                raise ValueError("Unexpected footer or product-code dimensions")
            return page.locator(".page").screenshot(animations="disabled"), qr
        finally:
            browser.close()


def save_poster(screenshot, qr_position, qr_path, output_path, temporary_path):
    with Image.open(qr_path) as original:
        if original.width != original.height:
            raise ValueError("Use a square original product-code image")
        rgb = Image.new("RGB", original.size, "white")
        alpha = original.convert("RGBA")
        rgb.paste(alpha, mask=alpha.getchannel("A"))
        code = rgb.resize((QR_SIZE, QR_SIZE), Image.Resampling.LANCZOS)

    x = round(qr_position["x"] * SCALE)
    y = round(qr_position["y"] * SCALE)
    bounds = (x, y, x + QR_SIZE, y + QR_SIZE)
    with Image.open(BytesIO(screenshot)) as image:
        poster = image.convert("RGB")
    if poster.width != 2700 or not (0 <= x < bounds[2] <= poster.width and 0 <= y < bounds[3] <= poster.height):
        raise ValueError("Unexpected output width or product-code position")
    poster.paste(code, (x, y))
    temporary_output = temporary_path / "poster.png"
    poster.save(temporary_output)
    with Image.open(temporary_output) as saved:
        if ImageChops.difference(saved.crop(bounds), code).getbbox() is not None:
            raise ValueError("Product-code pixels do not match the scaled original")
        dimensions = saved.size
    temporary_output.replace(output_path)
    return dimensions, bounds


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, default=DEFAULT_PROFILE)
    parser.add_argument("--scene", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        profile_path = args.profile.expanduser().resolve()
        scene_path = args.scene.expanduser().resolve()
        output_path = args.output.expanduser().resolve()
        if output_path.suffix.lower() != ".png":
            raise ValueError("The output file must end in .png")
        profile = load_object(profile_path)
        scene = load_object(scene_path)
        markup, qr_path = poster_markup(profile, scene, profile_path, scene_path)
        inputs = {profile_path, scene_path, qr_path}
        inputs.add(local_file(field(profile, "cover"), profile_path))
        inputs.add(local_file(field(scene, "image"), scene_path))
        if output_path in inputs:
            raise ValueError("The output path must differ from the input files")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix=".poster-", dir=output_path.parent) as directory:
            work = Path(directory)
            html_path = work / "poster.html"
            html_path.write_text(markup, encoding="utf-8")
            screenshot, qr_position = render(html_path, profile, profile_path)
            size, bounds = save_poster(screenshot, qr_position, qr_path, output_path, work)
    except (OSError, ValueError, BrowserError) as exc:
        parser.exit(1, f"{exc}\n")
    print(json.dumps({"output": str(output_path), "size": size, "qr_bounds": bounds, "qr_pixels_verified": True}))


if __name__ == "__main__":
    main()

