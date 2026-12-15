#!/usr/bin/env python3
"""Crop the sculta renders to their content and write WebP gallery images.

The teach close-up is a three-panel explainer built from the same scene:
left = south-east iso (facades, red cornice/stair ends/motto), top-right =
plan view (all five corridors incl. the admin L link), bottom-right = stair-end
and corridor detail crop.  This keeps the single gallery image honest about
what each viewpoint can show.

Fonts: ``--font`` or ``SHOWCASE_FONT`` overrides the CJK font; otherwise the
tracked development fixture ``scripts/fonts/DroidSansFallbackFull-subset.ttf``
is used first (so gallery bytes reproduce on Windows, Linux and CI), followed
by common Windows/Linux CJK paths as fallbacks.  Missing fonts are a hard error
with the override documented, never a silent tofu-labelled panel.
"""
from pathlib import Path
import argparse
import os
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
BG = (250, 249, 246)
INK = (120, 112, 100)
LINE = (224, 219, 209)
PINNED_FONT = ROOT / "scripts" / "fonts" / "DroidSansFallbackFull-subset.ttf"
FONT_CANDIDATES = (
    os.environ.get("SHOWCASE_FONT"),
    str(PINNED_FONT),
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simsun.ttc",
    "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
)

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--render-dir", type=Path, default=ROOT,
                    help="directory holding the sculta render PNGs (default: repo root)")
parser.add_argument("--out-dir", type=Path, default=ROOT / "assets" / "gallery",
                    help="gallery output directory (default: assets/gallery)")
parser.add_argument("--font", default=None, help="CJK font path (default: auto-discover)")
args = parser.parse_args()
RENDERS = args.render_dir.resolve()
OUT = args.out_dir.resolve()
OUT.mkdir(parents=True, exist_ok=True)

JOBS = [
    ("gzwpc-iso.png", "overview.webp", 2000),
    ("gzwpc-top.png", "top.webp", 2000),
    ("gate.png", "gate.webp", 2000),
    ("library.png", "library.webp", 2000),
]


_resolved_font: str | None = None


def font_label(path: str) -> str:
    resolved = Path(path).resolve()
    try:
        return resolved.relative_to(ROOT).as_posix()
    except ValueError:
        return resolved.as_posix()


def resolve_font_path() -> str:
    global _resolved_font
    if _resolved_font:
        return _resolved_font
    candidates = (args.font,) + FONT_CANDIDATES if args.font else FONT_CANDIDATES
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            _resolved_font = str(candidate)
            print(f"font: {font_label(_resolved_font)}")
            return _resolved_font
    raise SystemExit(
        "No CJK font found for the teach triptych. Pass --font PATH or set "
        "SHOWCASE_FONT to a .ttf/.ttc with Chinese glyphs."
    )


def load_font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(resolve_font_path(), size)


def content_image(path: Path, margin_strip: int = 60) -> Image.Image:
    """Trim the render's background and top-left view label."""
    im = Image.open(path).convert("RGB")
    w, h = im.size
    work = im.crop((0, margin_strip, w, h))
    px = work.load()
    min_x, min_y, max_x, max_y = w, h, 0, 0
    for y in range(0, work.height, 2):
        for x in range(0, work.width, 2):
            r, g, b = px[x, y]
            if min(r, g, b) < 210:
                if x < min_x:
                    min_x = x
                if x > max_x:
                    max_x = x
                if y < min_y:
                    min_y = y
                if y > max_y:
                    max_y = y
    if max_x > min_x and max_y > min_y:
        return im.crop((min_x, min_y + margin_strip, max_x + 1, max_y + 1 + margin_strip))
    return im


def crop_content(path: Path, margin: int = 36) -> Image.Image:
    im = content_image(path)
    w, h = im.size
    canvas = Image.new("RGB", (w + margin * 2, h + margin * 2), BG)
    canvas.paste(im, (margin, margin))
    return canvas


def fit(im: Image.Image, max_w: int, max_h: int) -> Image.Image:
    scale = min(max_w / im.width, max_h / im.height)
    return im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)


def flatten(im: Image.Image) -> Image.Image:
    """Replace the render's near-white gradient with the gallery background."""
    from collections import deque

    im = im.convert("RGB")
    w, h = im.size
    px = im.load()
    seen = bytearray(w * h)
    queue: deque[tuple[int, int]] = deque()

    def seed(x: int, y: int) -> None:
        if seen[y * w + x]:
            return
        if min(px[x, y]) < 225:
            return
        seen[y * w + x] = 1
        queue.append((x, y))

    for x in range(w):
        seed(x, 0)
        seed(x, h - 1)
    for y in range(h):
        seed(0, y)
        seed(w - 1, y)

    while queue:
        x, y = queue.popleft()
        r, g, b = px[x, y]
        px[x, y] = BG
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if nx < 0 or ny < 0 or nx >= w or ny >= h or seen[ny * w + nx]:
                continue
            rr, gg, bb = px[nx, ny]
            if min(rr, gg, bb) >= 220 and max(abs(rr - r), abs(gg - g), abs(bb - b)) <= 4:
                seen[ny * w + nx] = 1
                queue.append((nx, ny))
    return im


def compose_teach() -> None:
    iso = flatten(content_image(RENDERS / "teach-closeup.png"))
    top = flatten(content_image(RENDERS / "teach-closeup-top.png"))
    detail = flatten(Image.open(RENDERS / "teach-closeup.png").convert("RGB").crop((900, 760, 1200, 1060)))

    canvas = Image.new("RGB", (2000, 1500), BG)
    draw = ImageDraw.Draw(canvas)
    label_font = load_font(30)
    small_font = load_font(24)
    note_font = load_font(22)

    # left: iso close-up, vertically centred in the left panel
    iso_panel = fit(iso, 1280, 1200)
    canvas.paste(iso_panel, (30, (1500 - iso_panel.height) // 2 - 30))
    draw.text((32, 26), "教学组团、西南侧近景（高模细节）", font=label_font, fill=INK)
    draw.text((34, 1360), "红色檐口带、楼梯间与竖排校训在三栋楼东北端；", font=note_font, fill=INK)
    draw.text((34, 1396), "报告厅与阶梯课室组合体在第三教学楼东端南侧，短连廊相接。", font=note_font, fill=INK)
    draw.text((34, 1432), "连廊为单层开敞廊，标高与开敞度为示意。", font=note_font, fill=INK)

    # divider
    draw.line([(1348, 30), (1348, 1470)], fill=LINE, width=2)

    # top right: plan view of the five corridors
    top_panel = fit(top, 610, 520)
    canvas.paste(top_panel, (1368, 76))
    draw.text((1368, 36), "顶视、五段连廊（行政楼转折平台）", font=small_font, fill=INK)

    # bottom right: red stair-end/motto + corridor detail
    detail_panel = fit(detail, 610, 610)
    canvas.paste(detail_panel, (1368, 790))
    draw.text((1368, 750), "楼梯端墙、校训、连廊柱与栏杆", font=small_font, fill=INK)

    out = OUT / "teach.webp"
    canvas.save(out, "WEBP", quality=87, method=6)
    print(f"teach.webp: {canvas.size[0]}x{canvas.size[1]} {out.stat().st_size // 1024} KB")


for src, dest, max_w in JOBS:
    p = RENDERS / src
    if not p.exists():
        print(f"SKIP {src} (missing)")
        continue
    im = crop_content(p)
    if im.width > max_w:
        im = im.resize((max_w, round(im.height * max_w / im.width)), Image.LANCZOS)
    out = OUT / dest
    im.save(out, "WEBP", quality=87, method=6)
    print(f"{dest}: {im.size[0]}x{im.size[1]} {out.stat().st_size // 1024} KB")

if (RENDERS / "teach-closeup.png").exists():
    compose_teach()
else:
    print("SKIP teach.webp (teach-closeup.png missing)")
