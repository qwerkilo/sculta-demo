#!/usr/bin/env python3
"""Unit tests for the acceptance-count guard.

`scripts/check-counts.py` exists so that `docs/current-state.md` is the only
place that states current acceptance totals.  These tests pin the two pure
halves of that guard: deriving the totals from the contracts and committed
reports, and reading the declarations out of the doc, plus the concrete
mismatch message the CLI prints.

Run from the repo root:
  python -m unittest discover -s scripts -p "test_*.py"
"""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "check-counts.py"
SPEC = importlib.util.spec_from_file_location("check_counts", SCRIPT)
check_counts = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(check_counts)

ROOT = SCRIPT.parent.parent

CURRENT_STATE_FIXTURE = """
## 页面与验收

- 模型/页面验收：`python scripts/verify.py`（220 项）。
- 展示页真实浏览器证据：`report.json`，48 项检查 / 10 张截图。
- 漫游页真实浏览器证据：`walkthrough-report.json`，35 项检查 / 7 张截图。
- 漫游页契约：`scripts/walkthrough-contract.json`（v1）共 53 项检查，其中 28 项为复核必需。
- 漫游页页面缝：`node scripts/verify-walkthrough.js walkthrough.html` 43 项。
"""


class DeriveTest(unittest.TestCase):
    def test_derives_totals_from_the_real_contracts_and_reports(self):
        counts = check_counts.derive_counts(ROOT)
        self.assertEqual(counts["showcase_contract_checks"], 48)
        self.assertEqual(counts["showcase_contract_shots"], 10)
        self.assertEqual(counts["showcase_report_checks"], 48)
        self.assertEqual(counts["showcase_report_shots"], 10)
        self.assertEqual(counts["walk_report_checks"], 35)
        self.assertEqual(counts["walk_report_shots"], 7)
        self.assertEqual(counts["walk_contract_checks"], 53)
        self.assertEqual(counts["walk_contract_review"], 28)
        self.assertEqual(counts["walk_contract_smoke"], 43)

    def test_committed_walk_report_checks_are_declared_in_the_contract(self):
        counts = check_counts.derive_counts(ROOT)
        self.assertTrue(
            set(counts["walk_report_names"]) <= set(counts["walk_contract_names"]),
            sorted(set(counts["walk_report_names"]) - set(counts["walk_contract_names"])),
        )


class ParseTest(unittest.TestCase):
    def test_reads_every_declaration(self):
        declared = check_counts.parse_current_state(CURRENT_STATE_FIXTURE)
        self.assertEqual(
            declared,
            {
                "verify": 220,
                "showcase_checks": 48,
                "showcase_shots": 10,
                "walk_report_checks": 35,
                "walk_report_shots": 7,
                "walk_contract_checks": 53,
                "walk_contract_review": 28,
                "walk_contract_smoke": 43,
            },
        )

    def test_missing_declaration_is_reported(self):
        text = CURRENT_STATE_FIXTURE.replace("共 53 项检查", "共若干项检查")
        with self.assertRaises(ValueError) as ctx:
            check_counts.parse_current_state(text)
        self.assertIn("walk_contract_checks", str(ctx.exception))


class ProblemsTest(unittest.TestCase):
    def test_no_problems_when_every_number_matches(self):
        declared = check_counts.parse_current_state(CURRENT_STATE_FIXTURE)
        self.assertEqual(check_counts.count_problems(check_counts.derive_counts(ROOT), declared), [])

    def test_mismatch_names_both_numbers(self):
        declared = check_counts.parse_current_state(CURRENT_STATE_FIXTURE)
        declared["showcase_checks"] = 49
        problems = check_counts.count_problems(check_counts.derive_counts(ROOT), declared)
        self.assertEqual(len(problems), 1)
        self.assertIn("showcase_checks", problems[0])
        self.assertIn("49", problems[0])
        self.assertIn("48", problems[0])

    def test_verify_total_is_cross_checked_against_a_run_log(self):
        counts = check_counts.derive_counts(ROOT)
        declared = check_counts.parse_current_state(CURRENT_STATE_FIXTURE)
        declared["verify"] = 221
        self.assertEqual(check_counts.count_problems(counts, declared), [])
        problems = check_counts.count_problems(counts, declared, verify_total=220)
        self.assertEqual(len(problems), 1)
        self.assertIn("verify", problems[0])
        self.assertIn("221", problems[0])
        self.assertIn("220", problems[0])


class LogTest(unittest.TestCase):
    def test_reads_the_result_line(self):
        log = "…\n[summary]\n\nRESULT: PASS (220 checks)\nrenders: x\n"
        self.assertEqual(check_counts.parse_verify_log(log), 220)

    def test_absent_result_line_raises(self):
        with self.assertRaises(ValueError):
            check_counts.parse_verify_log("no result here")


if __name__ == "__main__":
    unittest.main()
