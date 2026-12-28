"""Read the batch-1 masses off the official plan (ticket 02, manual evidence).

The plan is JPG-only, so the batch-1 targets are read with colour masks and
connected components on the north-up copy of the official sheet:

    research/gzwpc-photos/campus-plan-official-correct-north-up.jpg  (2888 x 4356)

``u = x`` runs E-W and ``v = y`` runs N-S with 0 = north, so the printed boxes
are directly comparable to ``gzwpc.glb`` footprints in plan metres.  The
numbers are read off the sheet's native pixels and never rescaled onto the
model wall rectangle: ``plan-compare.py`` registers the model track complex on
the plan's own athletics oval, because whole-sheet scaling squashed the sheet
aspect and shifted every mapped footprint.

The output feeds ``PLAN_*`` in ``scripts/verify.py`` (``model.plan_overlay``) and
``docs/plan-batch1-readings.md``.  numpy is needed; it is a manual tool and not
part of the acceptance run.

    python scripts/measure-plan.py
"""
from pathlib import Path
import sys

from plan_readings import FRAME_PX

try:
    import numpy as np
except ImportError:  # pragma: no cover - manual tool
    sys.exit("measure-plan.py needs numpy (manual evidence tool, not CI)")

# Masks and the component scan are shared with plan-compare.py so the two plan
# evidence tools cannot drift apart (see plan_masks.py).
from plan_masks import brick_red, components, green, pink

PLAN = Path("research/gzwpc-photos/campus-plan-official-correct-north-up.jpg")


def main() -> int:
    from PIL import Image

    image = Image.open(PLAN).convert("RGB")
    a = np.asarray(image).astype(np.int16)

    # brick-red track band; the court block shares the hue but sits north of it
    track = brick_red(a)
    court = pink(a) | green(a)

    print("plan", image.size, "frame", FRAME_PX)
    oval = components(track, 5000)[0]
    print(f"track oval   px x {oval[1]}..{oval[2]} ({oval[2] - oval[1]}) "
          f"y {oval[3]}..{oval[4]} ({oval[4] - oval[3]})")
    block = [
        c for c in components(court, 800)
        if 2000 < c[3] and c[4] < oval[3] and 400 < c[1] and c[2] < 1600
    ]
    x0 = min(c[1] for c in block)
    x1 = max(c[2] for c in block)
    y0 = min(c[3] for c in block)
    y1 = max(c[4] for c in block)
    print(f"court block  px x {x0}..{x1} ({x1 - x0}) y {y0}..{y1} ({y1 - y0})")

    # site south edge: the last drawn row under the oval (the boundary road and
    # wall band sit ~78 px below the track)
    background = np.median(a[-30:, :, :].reshape(-1, 3), axis=0)
    drawn = np.abs(a - background).sum(axis=2) > 24
    band = drawn[:, oval[1]:oval[2]].mean(axis=1)
    rows = [y for y in range(oval[4] + 1, band.size - 40) if band[y] >= 0.02]
    edge = rows[-1]
    print(f"track->wall  {edge - oval[4]:.0f} px (site south edge at y {edge})")
    for name, px, frame in (
        ("track N-S", oval[4] - oval[3], FRAME_PX[1]),
        ("court E-W", x1 - x0, FRAME_PX[0]),
        ("court N-S", y1 - y0, FRAME_PX[1]),
    ):
        print(f"ratio {name:10s} {px / frame:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
