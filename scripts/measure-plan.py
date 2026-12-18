"""Read the batch-1 masses off the official plan (ticket 02, manual evidence).

The plan is JPG-only, so the batch-1 targets are read with colour masks and
connected components on the north-up copy of the official sheet:

    research/gzwpc-photos/campus-plan-official-correct-north-up.jpg  (2888 x 4356)

``u = x`` runs E-W and ``v = y`` runs N-S with 0 = north, so the printed boxes
are directly comparable to ``gzwpc.glb`` footprints once the model wall
rectangle is mapped onto the sheet's 2360 x 3829 px site frame.

The output feeds ``PLAN_*`` in ``scripts/verify.py`` (``model.plan_overlay``) and
``docs/plan-batch1-readings.md``.  numpy is needed; it is a manual tool and not
part of the acceptance run.

    python scripts/measure-plan.py
"""
from pathlib import Path
import sys

try:
    import numpy as np
except ImportError:  # pragma: no cover - manual tool
    sys.exit("measure-plan.py needs numpy (manual evidence tool, not CI)")

PLAN = Path("research/gzwpc-photos/campus-plan-official-correct-north-up.jpg")
FRAME_PX = (2360.0, 3829.0)  # site frame inside the sheet, E-W x N-S


def components(mask, min_px):
    """4-connected components, largest first: (px, x0, x1, y0, y1)."""
    height, width = mask.shape
    seen = np.zeros_like(mask, dtype=bool)
    out = []
    ys, xs = np.nonzero(mask)
    for y0, x0 in zip(ys.tolist(), xs.tolist()):
        if seen[y0, x0]:
            continue
        stack = [(y0, x0)]
        seen[y0, x0] = True
        points = []
        while stack:
            y, x = stack.pop()
            points.append((y, x))
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ny, nx = y + dy, x + dx
                if 0 <= ny < height and 0 <= nx < width and mask[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    stack.append((ny, nx))
        if len(points) >= min_px:
            py = [p[0] for p in points]
            px = [p[1] for p in points]
            out.append((len(points), min(px), max(px), min(py), max(py)))
    out.sort(reverse=True)
    return out


def main() -> int:
    from PIL import Image

    image = Image.open(PLAN).convert("RGB")
    a = np.asarray(image).astype(np.int16)
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]

    # brick-red track band; the court block shares the hue but sits north of it
    track = (
        (r > 110) & (r < 210) & (g > 50) & (g < 140) & (b > 45) & (b < 135)
        & (r - g > 40) & (r - b > 40)
    )
    pink = (
        (r > 160) & (r < 250) & (g > 100) & (g < 195) & (b > 90) & (b < 180)
        & (r - g > 28) & (r - b > 22)
    )
    green = (
        (g > 105) & (g < 205) & (r > 85) & (r < 195) & (b > 65) & (b < 155)
        & (g - r > 18) & (g - b > 18)
    )

    print("plan", image.size, "frame", FRAME_PX)
    oval = components(track, 5000)[0]
    print(f"track oval   px x {oval[1]}..{oval[2]} ({oval[2] - oval[1]}) "
          f"y {oval[3]}..{oval[4]} ({oval[4] - oval[3]})")
    block = [
        c for c in components(pink | green, 800)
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
