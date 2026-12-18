"""Decision-seam tests for the WebGPU PoC bench.

ADR 0010 sets the replacement bar as "interactive frame rate >= 2x the delivered
showcase **and** load <= 5 s at 1440x900". The bench measures two raw numbers and
this module turns them into that verdict, so the arithmetic is testable without
a browser.

Seams under test (public only):

  * ``bench_decision.decide(showcase_fps, poc_fps, poc_load_ms)`` - the pure
    decision function. Expected values come from the ADR text, not from the
    implementation: exactly 2x passes (">= 2x"), 1.99x does not; exactly 5000 ms
    passes ("<= 5 s"), 5001 ms does not.
  * ``bench_decision.main(argv)`` - the CLI that reads a raw measurement JSON and
    writes the same JSON plus a ``decision`` block. A failed threshold is a
    valid result, so it must still write the file and exit 0.
"""

import json
import pathlib
import sys
import tempfile
import unittest

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import bench_decision  # noqa: E402


class FpsRatioTest(unittest.TestCase):
    """The ">= 2x interactive frame rate" half of the ADR bar."""

    def test_exactly_twice_passes(self):
        result = bench_decision.decide(showcase_fps=60.0, poc_fps=120.0, poc_load_ms=2000.0)
        self.assertEqual(2.0, result["fps_ratio"])
        self.assertIs(True, result["fps_ok"])
        self.assertEqual("pass", result["verdict"])

    def test_just_below_twice_fails(self):
        result = bench_decision.decide(showcase_fps=60.0, poc_fps=119.4, poc_load_ms=2000.0)
        self.assertIs(False, result["fps_ok"])
        self.assertEqual("fail", result["verdict"])

    def test_ratio_is_poc_over_showcase(self):
        result = bench_decision.decide(showcase_fps=30.0, poc_fps=45.0, poc_load_ms=1000.0)
        self.assertEqual(1.5, result["fps_ratio"])


class LoadThresholdTest(unittest.TestCase):
    """The "<= 5 s load" half of the ADR bar, independent of the fps half."""

    def test_exactly_five_seconds_passes(self):
        result = bench_decision.decide(showcase_fps=60.0, poc_fps=120.0, poc_load_ms=5000.0)
        self.assertIs(True, result["load_ok"])
        self.assertEqual("pass", result["verdict"])

    def test_five_seconds_and_a_millisecond_fails(self):
        result = bench_decision.decide(showcase_fps=60.0, poc_fps=120.0, poc_load_ms=5001.0)
        self.assertIs(False, result["load_ok"])
        self.assertEqual("fail", result["verdict"])

    def test_fast_load_cannot_rescue_a_slow_renderer(self):
        result = bench_decision.decide(showcase_fps=60.0, poc_fps=61.0, poc_load_ms=1200.0)
        self.assertIs(True, result["load_ok"])
        self.assertIs(False, result["fps_ok"])
        self.assertEqual("fail", result["verdict"])


class MissingValueTest(unittest.TestCase):
    """A bench that could not measure a number must not silently pass."""

    def test_missing_poc_fps_is_undecidable(self):
        result = bench_decision.decide(showcase_fps=60.0, poc_fps=None, poc_load_ms=2000.0)
        self.assertIs(False, result["decidable"])
        self.assertEqual("undecidable", result["verdict"])
        self.assertIsNot(True, result["fps_ok"])

    def test_zero_showcase_fps_is_undecidable(self):
        result = bench_decision.decide(showcase_fps=0.0, poc_fps=120.0, poc_load_ms=2000.0)
        self.assertEqual("undecidable", result["verdict"])

    def test_missing_load_is_undecidable(self):
        result = bench_decision.decide(showcase_fps=60.0, poc_fps=120.0, poc_load_ms=None)
        self.assertEqual("undecidable", result["verdict"])

    def test_non_numeric_string_is_undecidable(self):
        result = bench_decision.decide(showcase_fps="n/a", poc_fps=120.0, poc_load_ms=2000.0)
        self.assertEqual("undecidable", result["verdict"])


class CliTest(unittest.TestCase):
    """The bench's JSON seam: raw measurements in, report with a verdict out."""

    def _run(self, raw):
        with tempfile.TemporaryDirectory() as tmp:
            raw_path = pathlib.Path(tmp) / "bench-raw.json"
            out_path = pathlib.Path(tmp) / "bench-report.json"
            raw_path.write_text(json.dumps(raw), encoding="utf-8")
            code = bench_decision.main(["--raw", str(raw_path), "--out", str(out_path)])
            self.assertTrue(out_path.exists(), "the report must be written even when the bar is missed")
            return code, json.loads(out_path.read_text(encoding="utf-8"))

    def test_cli_adds_decision_from_the_two_result_sets(self):
        raw = {
            "showcase": {"interaction_fps": 58.5, "load_ms": 1800.0},
            "poc": {"interaction_fps": 120.0, "load_ms": 3200.0},
        }
        code, report = self._run(raw)
        self.assertEqual(0, code)
        self.assertEqual(58.5, report["showcase"]["interaction_fps"])
        self.assertEqual(120.0, report["poc"]["interaction_fps"])
        self.assertEqual(2.0513, report["decision"]["fps_ratio"])
        self.assertEqual("pass", report["decision"]["verdict"])

    def test_cli_writes_a_failed_verdict_and_still_exits_zero(self):
        raw = {
            "showcase": {"interaction_fps": 59.0, "load_ms": 1500.0},
            "poc": {"interaction_fps": 59.5, "load_ms": 5200.0},
        }
        code, report = self._run(raw)
        self.assertEqual(0, code)
        self.assertEqual("fail", report["decision"]["verdict"])
        self.assertIs(False, report["decision"]["fps_ok"])
        self.assertIs(False, report["decision"]["load_ok"])

    def test_cli_reports_undecidable_when_a_side_did_not_run(self):
        raw = {"showcase": {"interaction_fps": 59.0, "load_ms": 1500.0}, "poc": {"error": "no webgpu device"}}
        code, report = self._run(raw)
        self.assertEqual(0, code)
        self.assertEqual("undecidable", report["decision"]["verdict"])


if __name__ == "__main__":
    unittest.main()
