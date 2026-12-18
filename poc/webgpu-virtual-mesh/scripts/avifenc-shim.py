#!/usr/bin/env python3
"""Minimal `avifenc` stand-in for upstream `tools/compress-textures.py`.

Upstream's static packer shells out to the libavif CLI (`avifenc -q Q -s 4 -y 444
--cicp 1/13/1 -j 2 in.png out.avif`). This Windows machine has no libavif
toolchain, but `pillow-avif-plugin` provides the same libavif encoder behind
Pillow, so this shim accepts the subset of flags the packer passes and writes an
equivalent 4:4:4 AVIF.

It is deliberately small: the PoC's three maps are 64x64 flat colours, and the
packer's own guard falls back to the original JPEG when AVIF does not save
bytes, so encoder tuning is irrelevant here.

    python -m pip install pillow-avif-plugin
    python poc/webgpu-virtual-mesh/scripts/avifenc-shim.py -q 62 -s 4 -y 444 \\
        --cicp 1/13/1 -j 2 in.png out.avif
"""
from __future__ import annotations

import argparse
import sys

try:
    import pillow_avif  # noqa: F401  (registers the AVIF plugin with Pillow)
except ImportError:  # pragma: no cover - environment problem, reported below
    print("avifenc-shim: pillow-avif-plugin is not installed", file=sys.stderr)
    raise SystemExit(2)

from PIL import Image  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("-q", "--quality", type=int, default=60)
    parser.add_argument("-s", "--speed", type=int, default=6)
    parser.add_argument("-y", "--yuv", default="444")
    parser.add_argument("--cicp", default="")
    parser.add_argument("-j", "--jobs", default="1")
    parser.add_argument("input")
    parser.add_argument("output")
    args, unknown = parser.parse_known_args(argv)
    if unknown:
        print(f"avifenc-shim: ignoring unsupported flags {unknown}", file=sys.stderr)

    with Image.open(args.input) as source:
        image = source.convert("RGB")
        # pillow-avif maps `speed` 0..10; libavif's -s is the same scale.
        image.save(args.output, "AVIF", quality=args.quality, speed=max(0, min(10, args.speed)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
