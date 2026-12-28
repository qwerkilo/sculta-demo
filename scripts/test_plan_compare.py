"""Pin the plan-compare calibration contracts (ticket 02 evidence tooling).

The old ``plan-compare.py`` resized the whole sheet -- title block, perimeter
roads and outside-wall tree belt included -- onto the model wall rectangle, so
every mapped footprint shifted together and the sheet's own aspect was squashed.
The recalibration registers the model track complex on the plan's own athletics
oval in native sheet pixels.  These tests pin that registration and the mask
reuse, so a future change cannot silently re-introduce whole-image scaling.
"""
import importlib.util
import sys
import unittest
from pathlib import Path

import numpy as np

_HERE = Path(__file__).resolve().parent
ROOT = _HERE.parent
sys.path.insert(0, str(_HERE))
from plan_masks import brick_red, components

SPEC = importlib.util.spec_from_file_location("plan_compare", _HERE / "plan-compare.py")
PC = importlib.util.module_from_spec(SPEC)
sys.modules["plan_compare"] = PC
SPEC.loader.exec_module(PC)

RED = (180, 80, 70)  # matches brick_red: r 110-210, g 50-140, b 45-135, r-g/r-b > 40


def red_rect(h, w, x0, y0, x1, y1):
    a = np.zeros((h, w, 3), dtype=np.int16)
    a[y0:y1, x0:x1] = RED
    return a


class CalibrationTest(unittest.TestCase):
    def test_aspect_skew_zero_when_isotropic(self):
        c = PC.Calibration(9.0, 9.0, 100.0, 200.0, 0.0, 0.0, (0, 0, 0, 0))
        self.assertEqual(c.aspect_skew, 0.0)

    def test_aspect_skew_positive_and_bounded(self):
        c = PC.Calibration(9.67, 9.04, 100.0, 200.0, 0.0, 0.0, (0, 0, 0, 0))
        self.assertGreater(c.aspect_skew, 0.0)
        self.assertLess(c.aspect_skew, 1.0)

    def test_model_to_sheet_north_up(self):
        c = PC.Calibration(9.0, 9.0, 100.0, 200.0, 0.0, 0.0, (0, 0, 0, 0))
        _, py_south = PC.model_to_sheet(0.0, -10.0, c)  # south of centre -> below
        _, py_north = PC.model_to_sheet(0.0, 10.0, c)   # north of centre -> above
        self.assertGreater(py_south, 200.0)
        self.assertLess(py_north, 200.0)

    def test_model_to_sheet_centre_lands_on_oval_centre(self):
        c = PC.Calibration(9.0, 9.0, 100.0, 200.0, 3.0, -7.0, (0, 0, 0, 0))
        px, py = PC.model_to_sheet(3.0, -7.0, c)
        self.assertAlmostEqual(px, 100.0)
        self.assertAlmostEqual(py, 200.0)

    def test_sheet_box_order_and_centre(self):
        c = PC.Calibration(9.0, 9.0, 100.0, 200.0, 0.0, 0.0, (0, 0, 0, 0))
        box = PC.sheet_box(c, (-5.0, 5.0, -10.0, 10.0))
        self.assertLessEqual(box[0], box[2])
        self.assertLessEqual(box[1], box[3])
        self.assertAlmostEqual((box[0] + box[2]) / 2, 100.0)
        self.assertAlmostEqual((box[1] + box[3]) / 2, 200.0)


class OvalAnchorTest(unittest.TestCase):
    def test_oval_bbox_takes_largest_component(self):
        a = red_rect(400, 400, 10, 10, 110, 210)     # 100x200 blob (20k px)
        a = red_rect(400, 400, 200, 200, 360, 360)   # 160x160 blob (25.6k px)
        x0, x1, y0, y1 = PC.oval_bbox(a)
        # bbox is max-min of the mask pixels, so x1/y1 are one short of the slice
        self.assertEqual((x0, x1, y0, y1), (200, 359, 200, 359))

    def test_calibrate_matches_known_rectangle(self):
        # plan oval ~100 x 200 px, model track 50 x 100 m -> sx~2, sy~2
        a = red_rect(400, 400, 150, 100, 250, 300)
        c = PC.calibrate(a, (0.0, 50.0, -100.0, 0.0))
        self.assertAlmostEqual(c.sx, 2.0, delta=0.05)   # off-by-one mask span
        self.assertAlmostEqual(c.sy, 2.0, delta=0.05)
        self.assertAlmostEqual(c.cx, 200.0, delta=1.0)
        self.assertAlmostEqual(c.cy, 200.0, delta=1.0)

    def test_calibrate_rejects_degenerate_track(self):
        a = red_rect(400, 400, 150, 100, 250, 300)
        with self.assertRaises(ValueError):
            PC.calibrate(a, (0.0, 0.0, -100.0, 0.0))

    def test_real_plan_oval_anchor(self):
        """The real sheet's oval vs the real model track complex: the registration
        must come out near-isotropic (within the plan's schematic reading error)."""
        from PIL import Image
        plan = ROOT / "research/gzwpc-photos/campus-plan-official-correct-north-up.jpg"
        a = np.asarray(Image.open(plan).convert("RGB")).astype(np.int16)
        c = PC.calibrate(a, (-114.35, -39.0, -210.0, -63.0))
        self.assertAlmostEqual(c.sx, 9.6749, delta=0.05)
        self.assertAlmostEqual(c.sy, 9.0408, delta=0.05)
        self.assertLess(c.aspect_skew, 0.10)  # 6.6 %, inside the schematic error


class MaskReuseTest(unittest.TestCase):
    def test_brick_red_matches_component_scan(self):
        a = red_rect(50, 50, 5, 5, 45, 45)
        self.assertEqual(len(components(brick_red(a), 100)), 1)

    def test_complex_names(self):
        glb = {"names": ["track", "track_inner", "track_outer", "field"]}
        self.assertEqual(PC.complex_names(glb, "track"),
                         ["track", "track_inner", "track_outer"])

    def test_groups_for_shape(self):
        glb = {"names": ["track", "track_inner", "court1", "teach_1"]}
        groups = dict(PC.groups_for(glb))
        self.assertEqual(set(groups), {"track", "courts", "teach"})
        self.assertEqual(len(groups["courts"]), 11)
        self.assertEqual(groups["teach"], ["teach_1", "teach_2", "teach_3"])
        self.assertIn("track_inner", groups["track"])


if __name__ == "__main__":
    unittest.main()
