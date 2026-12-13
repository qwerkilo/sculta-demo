#!/usr/bin/env python3
"""Crop the sculta renders to their content and write WebP gallery images."""
from pathlib import Path
from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "gallery"
OUT.mkdir(parents=True, exist_ok=True)

JOBS = [
    ("gzwpc-iso.png", "overview.webp", 2000),
    ("gzwpc-top.png", "top.webp", 2000),
    ("gate.png", "gate.webp", 2000),
    ("library.png", "library.webp", 2000),
]


def crop_content(path: Path, margin: int = 36) -> Image.Image:
    im = Image.open(path).convert("RGB")
    # sculta previews have a faint gradient background and a tiny view label
    # in the top-left; ignore the top strip and keep any non-background pixel.
    w, h = im.size
    work = im.crop((0, 60, w, h))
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
        im = im.crop((min_x, min_y + 60, max_x + 1, max_y + 61))
    w, h = im.size
    canvas = Image.new("RGB", (w + margin * 2, h + margin * 2), (250, 249, 246))
    canvas.paste(im, (margin, margin))
    return canvas


for src, dest, max_w in JOBS:
    p = ROOT / src
    if not p.exists():
        print(f"SKIP {src} (missing)")
        continue
    im = crop_content(p)
    if im.width > max_w:
        im = im.resize((max_w, round(im.height * max_w / im.width)), Image.LANCZOS)
    out = OUT / dest
    im.save(out, "WEBP", quality=87, method=6)
    print(f"{dest}: {im.size[0]}x{im.size[1]} {out.stat().st_size // 1024} KB")
