"""Build docs/plan-batch1-compare.jpg: the official plan with the batch-1 masses
drawn twice -- before (dashed blue) and after (solid red) -- mapped from the model
wall frame onto the sheet by an oval anchor.

The plan is a schematic sheet (schematic, not surveyed; ``plan_readings`` records a
+/-10-15 % reading error), so it must not be resized onto the model wall rectangle:
that squashed the sheet's own aspect and pulled the title block and the perimeter
roads into the "site frame".  Instead the model track footprint (survey-grade
metres, read from ``gzwpc.glb``) is registered onto the plan's own athletics oval --
the largest brick-red component of the sheet -- in the sheet's native pixel space,
and the other masses follow from the same affine map.

Both px/m scales are printed with their aspect skew, and the model mass bounds are
printed alongside, so the overlay is read as topology (is the mass where the plan
puts it) rather than as survey: the model node bounds are the authoritative source.

numpy is needed; PIL is.  This is a manual evidence tool, not CI.

    python scripts/plan-compare.py [--base COMMIT]
"""
import argparse
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parent))
sys.path.insert(0, str(_HERE))
import scripts.verify as V  # reuse inspect_glb / _union_rect
from plan_masks import brick_red, components

try:
    import numpy as np
except ImportError:  # pragma: no cover - manual tool
    sys.exit("plan-compare.py needs numpy (manual evidence tool, not CI)")

ROOT = _HERE.parent
PLAN_NORTH_UP = ROOT / "research/gzwpc-photos/campus-plan-official-correct-north-up.jpg"
DEFAULT_BASE = "c12a376"  # batch-1 base commit on integration/research-plan-webgpu

from plan_readings import PLAN_COMPARE_OUT_WIDTH


@dataclass(frozen=True)
class Calibration:
    """Sheet-native registration of the model track footprint on the plan oval."""
    sx: float    # px per m, east-west
    sy: float    # px per m, north-south
    cx: float    # plan oval centre, px x
    cy: float    # plan oval centre, px y
    tcx: float   # model track centre, m x
    tcy: float   # model track centre, m y
    oval_px: tuple  # (x0, x1, y0, y1)

    @property
    def aspect_skew(self) -> float:
        """Relative E-W vs N-S scale difference: 0 means the plan oval is isotropic."""
        return abs(self.sx - self.sy) / max(self.sx, self.sy)


def oval_bbox(a):
    """Plan athletics oval as (x0, x1, y0, y1) -- the largest brick-red component."""
    oval = components(brick_red(a), 5000)[0]
    return (oval[1], oval[2], oval[3], oval[4])


def calibrate(a, track_rect):
    """Register the model track footprint (x0, x1, y0, y1 in m) on the plan oval."""
    x0, x1, y0, y1 = track_rect
    ow, oh = x1 - x0, y1 - y0
    if ow <= 0 or oh <= 0:
        raise ValueError(f"degenerate track footprint {track_rect!r}")
    bx0, bx1, by0, by1 = oval_bbox(a)
    return Calibration(
        sx=(bx1 - bx0) / ow,
        sy=(by1 - by0) / oh,
        cx=(bx0 + bx1) / 2.0,
        cy=(by0 + by1) / 2.0,
        tcx=(x0 + x1) / 2.0,
        tcy=(y0 + y1) / 2.0,
        oval_px=(bx0, bx1, by0, by1),
    )


def model_to_sheet(x, y, c: Calibration):
    """Model metres -> sheet px.  y is north-up: larger model y maps to smaller py."""
    return (c.cx + (x - c.tcx) * c.sx, c.cy + (c.tcy - y) * c.sy)


def sheet_box(c: Calibration, mrect):
    """PIL rectangle box (px0, py0, px1, py1) of a model rect (x0, x1, y0, y1)."""
    px0, py1 = model_to_sheet(mrect[0], mrect[2], c)
    px1, py0 = model_to_sheet(mrect[1], mrect[3], c)
    return (min(px0, px1), min(py0, py1), max(px0, px1), max(py0, py1))


def group_rect(glb, names):
    """Footprint union of a mass group, as (x0, x1, y0, y1).

    Delegates to verify.py's ``_union_rect`` so the tuple order matches every
    other rect in the code base; plan-compare used its own ``(x0, y0, x1, y1)``
    convention, which was a trap for anyone extending it.
    """
    return V._union_rect(glb, list(names))


def load_before(base):
    """inspect_glb() over the base commit's GLB (the pre-batch-1 state)."""
    fd, tmpname = tempfile.mkstemp(suffix=".glb")
    os.close(fd)
    try:
        Path(tmpname).write_bytes(subprocess.check_output(
            ["git", "show", f"{base}:gzwpc.glb"], cwd=ROOT))
        return V.inspect_glb(Path(tmpname))
    finally:
        os.unlink(tmpname)


def complex_names(glb, prefix):
    """A node plus its underscore-children (``track`` -> ``track`` + ``track_*``).

    The calibration anchor and the drawn track box use the whole oval complex;
    the guard's own ``track`` node is only the inner ring, so anchoring on it
    would over-scale the registration by the ring width.
    """
    names = glb["names"]
    return [n for n in names if n == prefix or n.startswith(prefix + "_")]


def groups_for(glb):
    """(label, names) for the three batch-1 masses, using each GLB's own nodes."""
    return [("track", complex_names(glb, "track")),
            ("courts", [f"court{i}" for i in range(1, 12)]),
            ("teach", ["teach_1", "teach_2", "teach_3"])]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default=DEFAULT_BASE,
                        help=f"base commit for the before state ({DEFAULT_BASE})")
    args = parser.parse_args()

    after = V.inspect_glb(ROOT / "gzwpc.glb")
    before = load_before(args.base)
    a = np.asarray(Image.open(PLAN_NORTH_UP).convert("RGB")).astype(np.int16)
    cal = calibrate(a, V._union_rect(after, complex_names(after, "track")))
    img = Image.open(PLAN_NORTH_UP).convert("RGB")

    def dashed(box, colour, width):
        x0, y0, x1, y1 = int(box[0]), int(box[1]), int(box[2]), int(box[3])
        for i in range(x1 - 4, x0, -14):
            draw.line((i, y0, i + 8, y0), fill=colour, width=width)
            draw.line((i, y1, i + 8, y1), fill=colour, width=width)
        for i in range(y1 - 4, y0, -14):
            draw.line((x0, i, x0, i + 8), fill=colour, width=width)
            draw.line((x1, i, x1, i + 8), fill=colour, width=width)

    draw = ImageDraw.Draw(img, "RGBA")
    for state, glb, colour, width in (
        ("before", before, (40, 90, 220, 255), 12),
        ("after", after, (220, 30, 30, 255), 8),
    ):
        for label, names in groups_for(glb):
            rect = group_rect(glb, names)
            if rect is None:
                continue
            box = sheet_box(cal, rect)
            if state == "before":
                dashed(box, colour, width)
            else:
                draw.rectangle(box, outline=colour, width=width)
                draw.rectangle((box[0] + width, box[1] + width,
                                box[2] - width, box[3] - width),
                               outline=colour, width=width)

    # the plan oval, so the anchor is visible in the output
    draw.rectangle([int(cal.oval_px[0]), int(cal.oval_px[2]),
                    int(cal.oval_px[1]), int(cal.oval_px[3])],
                   outline=(0, 160, 0, 255), width=6)

    out = ROOT / "docs/plan-batch1-compare.jpg"
    w = PLAN_COMPARE_OUT_WIDTH
    h = int(w * img.size[1] / img.size[0])
    small = img.resize((w, h), Image.LANCZOS).convert("RGB")
    d = ImageDraw.Draw(small, "RGBA")
    # caption goes on the downscaled canvas so the default font stays legible
    for pos, colour in (((16, 12), (40, 90, 220, 255)), ((16, 40), (220, 30, 30, 255))):
        d.rectangle((pos[0], pos[1], pos[0] + 34, pos[1] + 18), fill=colour)
    k = w / img.size[0]
    lines = [
        f"plan oval x {int(cal.oval_px[0])}..{int(cal.oval_px[1])} "
        f"y {int(cal.oval_px[2])}..{int(cal.oval_px[3])} (anchor, green)",
        f"before = {args.base} (blue dashed)   after = working tree (red)   "
        f"schematic, not surveyed",
    ]
    y = 66
    for line in lines:
        d.text((16, y), line, fill=(20, 20, 20, 255))
        y += 16
    small.save(out, quality=88, optimize=True)

    print(f"calibration  px/m EW {cal.sx:.4f}  NS {cal.sy:.4f}  "
          f"aspect skew {cal.aspect_skew:.4f}  (plan oval {cal.oval_px})")
    print("model mass bounds, survey-grade metres (authoritative):")
    for label, names in groups_for(after):
        rect = group_rect(after, names)
        if rect is None:
            print(f"  {label:8s} absent")
            continue
        x0, x1, y0, y1 = rect
        cx, cy = model_to_sheet((x0 + x1) / 2, (y0 + y1) / 2, cal)
        print(f"  {label:8s} centre ({(x0+x1)/2:8.2f},{(y0+y1)/2:8.2f})  "
              f"{x1-x0:6.2f} x {y1-y0:6.2f} m  -> sheet ({cx:.0f},{cy:.0f}) px")
    print("wrote", out, (w, h))
    return 0


if __name__ == "__main__":
    sys.exit(main())
