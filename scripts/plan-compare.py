"""Build docs/plan-batch1-compare.jpg: the official plan with the batch-1 masses
drawn twice -- before (dashed blue) and after (solid red) -- mapped through the
model wall rectangle onto the plan's 2360 x 3829 px site frame.

The wall frame is unchanged by batch 1, so one mapping is valid for both states.
Before = ``gzwpc.glb`` at the batch-1 base commit; after = the current GLB.
numpy is not needed; PIL is.  This is a manual evidence tool, not CI.

    python scripts/plan-compare.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parent))
sys.path.insert(0, str(_HERE))
import scripts.verify as V  # reuse inspect_glb / model_xy_range / _union_rect

ROOT = _HERE.parent
PLAN_NORTH_UP = ROOT / "research/gzwpc-photos/campus-plan-official-correct-north-up.jpg"
FRAME_PX = (2360.0, 3829.0)  # site frame, E-W x N-S (measure-plan.py convention)
BASE = "c12a376"  # batch-1 base commit on integration/research-plan-webgpu
WALLS = ("south_wall", "north_wall_w", "north_wall_e",
         "east_wall_n", "east_wall_s", "west_wall_n", "west_wall_s")
GROUPS = (("track", ("track",)),
          ("courts", tuple(f"court{i}" for i in range(1, 12))),
          ("teach", ("teach_1", "teach_2", "teach_3")))


def group_rect(glb, names):
    """Footprint union of a mass group, as (x0, x1, y0, y1).

    Delegates to verify.py's ``_union_rect`` so the tuple order matches every
    other rect in the code base; plan-compare used its own ``(x0, y0, x1, y1)``
    convention, which was a trap for anyone extending it.
    """
    return V._union_rect(glb, list(names))


def main() -> int:
    after = V.inspect_glb(ROOT / "gzwpc.glb")
    fd, tmpname = tempfile.mkstemp(suffix=".glb")
    os.close(fd)
    try:
        Path(tmpname).write_bytes(subprocess.check_output(
            ["git", "show", f"{BASE}:gzwpc.glb"], cwd=ROOT))
        before = V.inspect_glb(Path(tmpname))
    finally:
        os.unlink(tmpname)
    frame = V._union_rect(after, list(WALLS))
    fx0, fx1, fy0, fy1 = frame  # _union_rect returns (x0, x1, y0, y1)
    fw, fh = fx1 - fx0, fy1 - fy0

    def px(x):
        return (x - fx0) / fw * FRAME_PX[0]

    def py(y):
        return (fy1 - y) / fh * FRAME_PX[1]

    img = Image.open(PLAN_NORTH_UP).convert("RGB").resize(
        (int(FRAME_PX[0]), int(FRAME_PX[1])))
    draw = ImageDraw.Draw(img, "RGBA")
    for state, glb, colour, width in (
        ("before", before, (40, 90, 220, 255), 4),
        ("after", after, (220, 30, 30, 255), 3),
    ):
        for _label, names in GROUPS:
            rect = group_rect(glb, names)
            if rect is None:
                continue
            x0, x1, y0, y1 = rect  # _union_rect order: (x0, x1, y0, y1)
            bx0, bx1 = sorted((px(x0), px(x1)))
            by0, by1 = sorted((py(y0), py(y1)))
            box = (bx0, by0, bx1, by1)
            if state == "before":
                for i in range(int(box[2] - box[0]), int(box[0]), -8):
                    draw.line((i, box[1], i + 6, box[1]), fill=colour, width=width)
                    draw.line((i, box[3], i + 6, box[3]), fill=colour, width=width)
                for i in range(int(box[3] - box[1]), int(box[1]), -8):
                    draw.line((box[0], i, box[0] + 6, i), fill=colour, width=width)
                    draw.line((box[2], i, box[2] + 6, i), fill=colour, width=width)
            else:
                draw.rectangle(box, outline=colour, width=width)
                draw.rectangle((box[0] + width, box[1] + width,
                                box[2] - width, box[3] - width),
                               outline=colour, width=width)

    for pos, colour in (((20, 20), (40, 90, 220, 255)),
                        ((20, 56), (220, 30, 30, 255))):
        draw.rectangle((pos[0], pos[1], pos[0] + 40, pos[1] + 20), fill=colour)
    draw.text((20, 132), f"plan frame {int(FRAME_PX[0])}x{int(FRAME_PX[1])} px "
                         f"= model wall rect {fw:.0f} x {fh:.0f} m "
                         f"(batch-1 base {BASE})", fill=(255, 255, 0))

    out = ROOT / "docs/plan-batch1-compare.jpg"
    w = 900
    h = int(w * img.size[1] / img.size[0])
    img.resize((w, h), Image.LANCZOS).convert("RGB").save(out, quality=86, optimize=True)
    print("wrote", out, (w, h))
    return 0


if __name__ == "__main__":
    sys.exit(main())
