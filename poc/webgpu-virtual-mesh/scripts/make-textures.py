#!/usr/bin/env python3
"""Write the three flat PBR maps the PoC scene references.

The campus OBJ carries no UVs (upstream's OBJ loader reads only ``v``/``f``), so
the engine shades it with its triplanar path using one diffuse, one normal and
one ARM map per asset. These are deliberately flat 64x64 maps: the PoC compares
renderers on the same geometry, and the delivered page's real textures are a
separate concern (they only exist in the GLB, not in this conversion).

Output goes to the vendored checkout's ``assets/`` directory, which
``tools/pack-static.mjs`` copies to ``dist-static/assets/`` and feeds to
``tools/compress-textures.py``.

Usage::

    python poc/webgpu-virtual-mesh/scripts/make-textures.py --out <vendor>/assets
"""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image

# Neutral warm concrete for buildings, mid-grey so triplanar shading stays flat.
DIFFUSE = (186, 182, 174)
# Tangent-space normal straight up (+Z in the blue channel).
NORMAL = (128, 128, 255)
# Occlusion / roughness / metalness: fully lit, fully rough, non-metal.
ARM = (255, 255, 255)
SIZE = 64
QUALITY = 92


def write(out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for name, colour in (
        ("campus_diff.jpg", DIFFUSE),
        ("campus_nor.jpg", NORMAL),
        ("campus_arm.jpg", ARM),
    ):
        path = out_dir / name
        Image.new("RGB", (SIZE, SIZE), colour).save(path, "JPEG", quality=QUALITY, optimize=True)
        written.append(path)
    return written


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, required=True, help="target assets directory")
    args = parser.parse_args(argv)
    for path in write(args.out):
        print(f"[make-textures] {path} ({path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
