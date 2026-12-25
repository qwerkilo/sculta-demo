"""Colour masks + connected components shared by the official-plan evidence tools.

``measure-plan.py`` (batch-1 mass readings) and ``plan-compare.py`` (before/after
overlay) each used to build the same brick-red / pink / green masks and their own
component scan; the hand-synced copies were the same drift hazard that the
``plan_readings.py`` unification removed for the scalar readings.  Import the
masks and ``components`` from here instead of re-declaring them.

numpy is required; both consumers are manual evidence tools, not CI.
"""

try:
    import numpy as np
except ImportError:  # pragma: no cover - manual tools
    raise SystemExit("plan_masks.py needs numpy (manual evidence tool, not CI)")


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


def brick_red(a):
    """Brick-red track band; the court block shares the hue but sits north of it."""
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    return (
        (r > 110) & (r < 210) & (g > 50) & (g < 140) & (b > 45) & (b < 135)
        & (r - g > 40) & (r - b > 40)
    )


def pink(a):
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    return (
        (r > 160) & (r < 250) & (g > 100) & (g < 195) & (b > 90) & (b < 180)
        & (r - g > 28) & (r - b > 22)
    )


def green(a):
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    return (
        (g > 105) & (g < 205) & (r > 85) & (r < 195) & (b > 65) & (b < 155)
        & (g - r > 18) & (g - b > 18)
    )
