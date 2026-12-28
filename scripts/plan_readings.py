"""Official-plan readings shared by the batch-1 (ticket 02) tooling.

Single source for the same-frame readings taken on the north-up official plan
(ADR 0005 / ticket 01).  verify.py, measure-plan.py and plan-compare.py each
used to carry their own copy of these numbers; the hand-synced triplication was
the root cause of the batch-1 target drift the dual-axis review found.  Import
from here instead of re-declaring.

The site frame is the 2360 x 3829 px rectangle inside the sheet; the track
oval, the court block and the track-to-wall band are the batch-1 masses read
with colour masks by measure-plan.py.  Only ratios inside that one raster are
compared -- the sheet is a schematic JPG with a +/-10-15 % reading error
(inventory 1.1, ADR 0005), so absolute metres are never asserted from it.
docs/plan-batch1-readings.md records the runs.
"""
from pathlib import Path

_HERE = Path(__file__).resolve().parent

# The north-up official sheet (ADR 0005) is the sole layout source for the
# batch-1 masses.  verify.py, plan-compare.py, measure-plan.py and
# test_plan_compare.py each used to re-declare its path; one of them drifted
# onto a machine-specific drive letter.  Import it instead.
PLAN_NORTH_UP = (_HERE.parent / "research" / "gzwpc-photos"
                 / "campus-plan-official-correct-north-up.jpg")

FRAME_PX = (2360.0, 3829.0)   # site frame inside the sheet, E-W x N-S
TRACK_PX = (729.0, 1329.0)    # oval outer edge, E-W x N-S
COURTS_PX = (682.0, 454.0)    # court block, E-W x N-S
TRACK_TO_WALL_PX = 56.0       # track south edge -> site frame south edge

# plan-compare.py downsizes the north-up sheet to this width for
# docs/plan-batch1-compare.jpg; verify.py derives the expected artifact size
# from it so the overlay cannot silently drift from the calibration that
# produced it.  plan_compare_out_size() is the one place the height comes from.
PLAN_COMPARE_OUT_WIDTH = 1200


def plan_compare_out_size(sheet_w: int, sheet_h: int) -> tuple:
    """Deterministic (width, height) of the downscaled plan-compare overlay."""
    return (PLAN_COMPARE_OUT_WIDTH, int(PLAN_COMPARE_OUT_WIDTH * sheet_h / sheet_w))

# The model wall rectangle is the frame the GLB footprints are mapped onto.
# verify_plan_overlay and plan-compare.py both union these 7 walls.
WALLS = (
    "south_wall", "north_wall_w", "north_wall_e",
    "east_wall_n", "east_wall_s", "west_wall_n", "west_wall_s",
)
