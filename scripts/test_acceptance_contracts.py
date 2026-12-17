#!/usr/bin/env python3
"""Unit tests for the pure acceptance-contract and report helpers.

The contract loaders and the browser-report predicates are the schema seam of
`scripts/verify.py`: they decide which checks a runner must emit and which
evidence strings are portable.  These tests pin that behaviour without the
model/GLB/browser seams, using in-memory dicts and temp JSON fixtures.

Run from the repo root:
  python -m unittest discover -s scripts -p "test_*.py"
"""
from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

import acceptance_contracts as ac


def walk_contract() -> dict:
    return {
        "version": 1,
        "checks": [
            {
                "name": "walkthrough-entry",
                "runners": ["smoke", "review"],
                "required": ["smoke", "review"],
            },
            {
                "name": "walkthrough-load",
                "runners": ["smoke", "review"],
                "required": ["smoke", "review"],
            },
            {
                "name": "walkthrough-performance",
                "runners": ["smoke", "review"],
                "required": [],
                "advisory": True,
            },
        ],
        "thresholds": {
            "desktop_load_ms": {"value": 5000, "comparator": "max"},
            "interaction_fps": {"value": 30, "comparator": "min", "advisory": True},
        },
        "screenshots": ["walkthrough-desktop.png", "walkthrough-mobile.png"],
    }


def showcase_contract() -> dict:
    return {
        "version": 1,
        "checks": [
            {"name": "page-load", "groups": ["runtime", "metrics"]},
            {"name": "page-idle", "groups": ["runtime"]},
            {"name": "a11y-aria", "groups": ["a11y-semantics"]},
        ],
        "thresholds": {
            "load_ms": {"value": 5000, "comparator": "max", "advisory": True},
            "viewer_ready_ms": {"value": 10000, "comparator": "max", "advisory": True},
            "idle_fps_max": {"value": 0.5, "comparator": "max", "advisory": True},
            "interaction_fps_min": {"value": 30, "comparator": "min", "advisory": True},
        },
        "screenshots": ["desktop-stage-default.png"],
    }


class WalkContractTests(unittest.TestCase):
    def test_rejects_unknown_comparator(self):
        contract = walk_contract()
        contract["thresholds"]["desktop_load_ms"]["comparator"] = "at_most"
        with self.assertRaises(ac.WalkContractError):
            ac.validate_walk_contract(contract)

    def test_rejects_duplicate_check_name(self):
        contract = walk_contract()
        contract["checks"][1]["name"] = contract["checks"][0]["name"]
        with self.assertRaises(ac.WalkContractError):
            ac.validate_walk_contract(contract)

    def test_rejects_missing_runners(self):
        for runners in ([], None, ["runner"]):
            contract = walk_contract()
            contract["checks"][0]["runners"] = runners
            with self.assertRaises(ac.WalkContractError):
                ac.validate_walk_contract(contract)

    def test_rejects_required_runner_not_listed(self):
        contract = walk_contract()
        contract["checks"][0]["required"] = ["review"]
        contract["checks"][0]["runners"] = ["smoke"]
        with self.assertRaises(ac.WalkContractError):
            ac.validate_walk_contract(contract)

    def test_rejects_non_boolean_advisory(self):
        contract = walk_contract()
        contract["checks"][2]["advisory"] = "yes"
        with self.assertRaises(ac.WalkContractError):
            ac.validate_walk_contract(contract)
        contract = walk_contract()
        contract["thresholds"]["interaction_fps"]["advisory"] = 1
        with self.assertRaises(ac.WalkContractError):
            ac.validate_walk_contract(contract)

    def test_required_checks_follow_contract_order(self):
        contract = ac.validate_walk_contract(walk_contract())
        self.assertEqual(
            ac.contract_required_checks(contract, "review"),
            ["walkthrough-entry", "walkthrough-load"],
        )
        self.assertEqual(
            ac.contract_required_checks(contract, "smoke"),
            ["walkthrough-entry", "walkthrough-load"],
        )

    def test_advisory_helpers(self):
        contract = ac.validate_walk_contract(walk_contract())
        self.assertEqual(ac.advisory_checks(contract), ("walkthrough-performance",))
        self.assertEqual(ac.advisory_thresholds(contract), {"interaction_fps": 30})

    def test_load_reads_temp_fixture(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "walk.json"
            path.write_text(json.dumps(walk_contract()), encoding="utf-8")
            self.assertEqual(ac.load_walk_contract(path)["version"], 1)

    def test_load_rejects_invalid_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "walk.json"
            path.write_text("{", encoding="utf-8")
            with self.assertRaises(ac.WalkContractError):
                ac.load_walk_contract(path)

    def test_rejects_empty_screenshots(self):
        contract = walk_contract()
        contract["screenshots"] = []
        with self.assertRaises(ac.WalkContractError):
            ac.validate_walk_contract(contract)


class ShowcaseContractTests(unittest.TestCase):
    def test_committed_contract_shape(self):
        contract = ac.load_showcase_contract()
        self.assertEqual(len(ac.contract_checks(contract)), 48)
        self.assertEqual(len(ac.contract_screenshots(contract)), 10)

    def test_group_union_covers_every_grouped_check(self):
        contract = ac.load_showcase_contract()
        union = set()
        for group in ac.SHOWCASE_CONTRACT_GROUPS:
            names = ac.contract_group(contract, group)
            self.assertTrue(names, f"group {group} is empty")
            union |= set(names)
        grouped = {
            item["name"] for item in contract["checks"] if item["groups"]
        }
        self.assertEqual(union, grouped)
        for item in contract["checks"]:
            for group in item["groups"]:
                self.assertIn(item["name"], ac.contract_group(contract, group))

    def test_unknown_group_rejected(self):
        contract = ac.load_showcase_contract()
        with self.assertRaises(ac.ShowcaseContractError):
            ac.contract_group(contract, "nope")

    def test_committed_thresholds_are_advisory(self):
        contract = ac.load_showcase_contract()
        self.assertEqual(
            set(ac.advisory_thresholds(contract)),
            set(ac.SHOWCASE_CONTRACT_THRESHOLDS),
        )
        self.assertEqual(
            ac.contract_thresholds(contract)["load_ms"],
            contract["thresholds"]["load_ms"]["value"],
        )

    def test_rejects_unknown_group_in_contract(self):
        contract = showcase_contract()
        contract["checks"][0]["groups"] = ["runtime", "made-up"]
        with self.assertRaises(ac.ShowcaseContractError):
            ac.validate_showcase_contract(contract)

    def test_rejects_duplicate_screenshots(self):
        contract = showcase_contract()
        contract["screenshots"] = ["a.png", "a.png"]
        with self.assertRaises(ac.ShowcaseContractError):
            ac.validate_showcase_contract(contract)

    def test_rejects_missing_required_threshold(self):
        contract = showcase_contract()
        del contract["thresholds"]["idle_fps_max"]
        with self.assertRaises(ac.ShowcaseContractError):
            ac.validate_showcase_contract(contract)

    def test_rejects_non_boolean_advisory(self):
        contract = showcase_contract()
        contract["thresholds"]["load_ms"]["advisory"] = "yes"
        with self.assertRaises(ac.ShowcaseContractError):
            ac.validate_showcase_contract(contract)

    def test_valid_contract_is_returned_unchanged(self):
        contract = showcase_contract()
        original = copy.deepcopy(contract)
        self.assertIs(ac.validate_showcase_contract(contract), contract)
        self.assertEqual(contract, original)

    def test_load_rejects_wrong_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "showcase.json"
            path.write_text('{"version": 2}', encoding="utf-8")
            with self.assertRaises(ac.ShowcaseContractError):
                ac.load_showcase_contract(path)


class ReportHelperTests(unittest.TestCase):
    def test_report_check_problems_reports_missing_and_failed(self):
        data = {
            "checks": [
                {"name": "page-load", "ok": True, "detail": "loaded"},
                {"name": "page-idle", "ok": False, "detail": "x" * 200},
            ]
        }
        problems = ac.report_check_problems(data, ("page-load", "page-idle", "page-gone"))
        self.assertEqual(len(problems), 2)
        self.assertIn("missing browser check page-gone", problems)
        self.assertTrue(problems[0].startswith("browser check page-idle failed"))
        self.assertLessEqual(len(problems[0]), len("browser check page-idle failed (") + 120 + 1)

    def test_report_check_problems_ignores_malformed_entries(self):
        data = {
            "checks": [
                "not-an-object",
                {"name": 7, "ok": True},
                {"name": "page-load", "ok": True},
            ]
        }
        self.assertEqual(ac.report_check_problems(data, ("page-load",)), [])
        self.assertEqual(
            ac.report_check_problems({"checks": "nope"}, ("page-load",)),
            ["missing browser check page-load"],
        )

    def test_duplicate_check_problems(self):
        self.assertEqual(
            ac.duplicate_check_problems(["a", "b", "a"]),
            ["duplicate check names"],
        )
        self.assertEqual(ac.duplicate_check_problems(["a", "b"]), [])

    def test_absolute_path_problems_catch_windows_forms(self):
        for text in (
            "C:/Users/qwerkilo/page.html",
            "file:///C:/Users/qwerkilo/page.html",
            "file://C:/Users/qwerkilo/page.html",
            "/tmp/report.json",
            "/home/ci/report.json",
            "/Users/ci/report.json",
            "/root/pw/report.json",
        ):
            with self.subTest(text=text):
                self.assertEqual(
                    ac.absolute_path_problems({"note": text}),
                    ["absolute path in report"],
                )

    def test_absolute_path_problems_accept_relative_paths(self):
        data = {
            "page": "walkthrough.html",
            "outDir": "docs/browser-evidence",
            "screenshots": [{"name": "walkthrough-desktop.png", "bytes": 12}],
            "checks": [{"name": "a", "ok": True, "detail": "loaded in 1200 ms"}],
        }
        self.assertEqual(ac.absolute_path_problems(data), [])

    def test_report_strings_walks_dict_keys_and_lists(self):
        data = {"a": ["b", {"c": "d"}], "e": 1}
        self.assertEqual(list(ac.report_strings(data)), ["a", "b", "c", "d", "e"])

    def test_required_meta_int(self):
        problems: list[str] = []
        self.assertEqual(ac.required_meta_int({"images": 5}, "images", "meta", problems), 5)
        self.assertEqual(problems, [])
        self.assertIsNone(ac.required_meta_int({"images": True}, "images", "meta", problems))
        self.assertIsNone(ac.required_meta_int({}, "hotspots", "meta", problems))
        self.assertEqual(len(problems), 2)

    def test_zero_times(self):
        self.assertTrue(ac.zero_times("0s,0ms"))
        self.assertTrue(ac.zero_times("0.0s"))
        self.assertFalse(ac.zero_times("1s"))
        self.assertFalse(ac.zero_times(""))
        self.assertFalse(ac.zero_times("0"))

    def test_is_number(self):
        self.assertTrue(ac.is_number(0))
        self.assertTrue(ac.is_number(1.5))
        self.assertFalse(ac.is_number(True))
        self.assertFalse(ac.is_number("1"))
        self.assertFalse(ac.is_number(float("nan")))
        self.assertFalse(ac.is_number(float("inf")))


if __name__ == "__main__":
    unittest.main()
