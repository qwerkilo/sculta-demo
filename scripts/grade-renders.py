#!/usr/bin/env python3
"""Apply the shared gallery light grade to the sculta render PNGs.

sculta 0.4.6's ``render`` command is a fixed studio: the only render knobs are
``--view`` and ``--size`` (no light position, colour temperature or exposure).
The viewer, however, is an ACES-filmic scene with a warm key, cool fill and a
cream horizon.  This step is the honest bridge between the two: a deterministic
global grade (slightly lifted midtones, a small warm white balance and a little
extra contrast) is applied to the canonical renders before the gallery is cut.
It does not move the studio light -- sculta has no such knob, and that limitation
is documented in README.  Every formal render is graded, including the quad view
(kept as a render, not a gallery image).

Run from the repo root, usually through ``scripts/rebuild.py``:

  python3 scripts/grade-renders.py --render-dir .
"""
from pathlib import Path
import argparse

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent

# One grade for every formal render so the gallery (and the quad) share a light
# family. LUTs are precomputed per channel and applied band-wise; same input +
# same Pillow/libwebp build => byte-identical output (rebuild.py checks this).
GRADE = {
    "exposure": 1.0,
    "contrast": 1.025,
    "pivot": 128,
    "warm": (1.025, 1.0, 0.945),
}
TARGETS = (
    "gzwpc-iso.png",
    "gzwpc-top.png",
    "gzwpc-quad.png",
    "gate.png",
    "library.png",
    "teach-closeup.png",
    "teach-closeup-top.png",
)


def channel_luts() -> list[int]:
    flat: list[int] = []
    for gain in GRADE["warm"]:
        for value in range(256):
            graded = value * GRADE["exposure"] * gain
            graded = (graded - GRADE["pivot"]) * GRADE["contrast"] + GRADE["pivot"]
            flat.append(max(0, min(255, round(graded))))
    return flat


def grade(path: Path) -> None:
    with Image.open(path) as source:
        image = source.convert("RGB")
    image = image.point(channel_luts())
    image.save(path, format="PNG", compress_level=9)


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--render-dir", type=Path, default=ROOT,
                    help="directory holding the render PNGs (default: repo root)")
args = parser.parse_args()
render_dir = args.render_dir.resolve()
for name in TARGETS:
    path = render_dir / name
    if not path.exists():
        raise SystemExit(f"missing render: {path}")
    grade(path)
    print(f"graded {name}")
