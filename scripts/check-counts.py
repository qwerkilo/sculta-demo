#!/usr/bin/env python3
"""Guard that `docs/current-state.md` is the only source of current counts.

Every current doc used to restate the acceptance totals (verify, showcase
review, walkthrough review, walkthrough contract, walkthrough smoke).  A stale
number in a second place reads like evidence, so the numbers now live only in
`docs/current-state.md`, and this read-only check proves the doc still matches
the contracts and the committed browser reports.

It deliberately does not run the acceptance suite: the contract/report totals
are cheap to derive, and the verify total is cross-checked only when a verify
log is supplied (`--verify-log PATH`, `VERIFY_LOG`, or `$RUNNER_TEMP/verify.log`).

Exit codes: 0 when every declared number matches, 1 with a concrete diff
otherwise.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CURRENT_STATE = ROOT / "docs" / "current-state.md"

# (declared key in docs/current-state.md, derived keys that must agree with it)
COMPARISONS = (
    ("showcase_checks", ("showcase_contract_checks", "showcase_report_checks")),
    ("showcase_shots", ("showcase_contract_shots", "showcase_report_shots")),
    ("walk_report_checks", ("walk_report_checks",)),
    ("walk_report_shots", ("walk_report_shots",)),
    ("walk_contract_checks", ("walk_contract_checks",)),
    ("walk_contract_review", ("walk_contract_review",)),
    ("walk_contract_smoke", ("walk_contract_smoke",)),
)

DECLARATIONS = (
    ("verify", re.compile(r"verify\.py`（(\d+) 项）")),
    ("showcase", re.compile(r"展示页真实浏览器证据.*?(\d+) 项检查 / (\d+) 张截图")),
    ("walk_report", re.compile(r"漫游页真实浏览器证据.*?(\d+) 项检查 / (\d+) 张截图")),
    ("walk_contract", re.compile(r"共 (\d+) 项检查，其中 (\d+) 项为复核必需")),
    ("walk_smoke", re.compile(r"verify-walkthrough\.js walkthrough\.html` (\d+) 项")),
)

# sentence key -> the declared keys it fills, for readable failure messages
DECLARATION_KEYS = {
    "verify": "verify",
    "showcase": "showcase_checks/showcase_shots",
    "walk_report": "walk_report_checks/walk_report_shots",
    "walk_contract": "walk_contract_checks/walk_contract_review",
    "walk_smoke": "walk_contract_smoke",
}

RESULT_LINE = re.compile(
    r"RESULT:\s+(?:PASS|FAIL)\s+\((?:(\d+) of (\d+) checks failed|(\d+) checks)\)"
)


def _load(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"{path.name} unreadable: {exc}") from exc


def _names(checks: object) -> list[str]:
    if not isinstance(checks, list):
        return []
    return [str(item.get("name")) for item in checks if isinstance(item, dict)]


def derive_counts(root: Path = ROOT) -> dict:
    """Totals owned by the two contracts and the two committed reports."""
    showcase = _load(root / "scripts" / "showcase-contract.json")
    walk = _load(root / "scripts" / "walkthrough-contract.json")
    showcase_report = _load(root / "docs" / "browser-evidence" / "report.json")
    walk_report = _load(root / "docs" / "browser-evidence" / "walkthrough-report.json")

    walk_checks = walk.get("checks") if isinstance(walk.get("checks"), list) else []
    return {
        "showcase_contract_checks": len(showcase.get("checks") or []),
        "showcase_contract_shots": len(showcase.get("screenshots") or []),
        "showcase_report_checks": len(showcase_report.get("checks") or []),
        "showcase_report_shots": len(showcase_report.get("screenshots") or []),
        "walk_report_checks": len(walk_report.get("checks") or []),
        "walk_report_shots": len(walk_report.get("screenshots") or []),
        "walk_contract_checks": len(walk_checks),
        "walk_contract_review": sum(1 for item in walk_checks if "review" in (item.get("required") or [])),
        "walk_contract_smoke": sum(1 for item in walk_checks if "smoke" in (item.get("required") or [])),
        "walk_contract_names": _names(walk_checks),
        "walk_report_names": _names(walk_report.get("checks")),
    }


def parse_current_state(text: str) -> dict:
    """Read the declarations out of docs/current-state.md.

    The doc states each total exactly once, in a sentence this function can
    find; a missing sentence raises instead of silently passing.
    """
    declared: dict[str, int] = {}
    for key, pattern in DECLARATIONS:
        match = pattern.search(text)
        if not match:
            raise ValueError(
                f"{DECLARATION_KEYS[key]} declaration not found in docs/current-state.md"
            )
        if key == "showcase":
            declared["showcase_checks"] = int(match.group(1))
            declared["showcase_shots"] = int(match.group(2))
        elif key == "walk_report":
            declared["walk_report_checks"] = int(match.group(1))
            declared["walk_report_shots"] = int(match.group(2))
        elif key == "walk_contract":
            declared["walk_contract_checks"] = int(match.group(1))
            declared["walk_contract_review"] = int(match.group(2))
        elif key == "walk_smoke":
            declared["walk_contract_smoke"] = int(match.group(1))
        else:
            declared[key] = int(match.group(1))
    return declared


def parse_verify_log(text: str) -> int:
    match = RESULT_LINE.search(text)
    if not match:
        raise ValueError("verify log has no RESULT line")
    return int(match.group(1) or match.group(3))


def count_problems(counts: dict, declared: dict, verify_total: int | None = None) -> list[str]:
    problems: list[str] = []
    for key, sources in COMPARISONS:
        if key not in declared:
            problems.append(f"{key}: not declared in docs/current-state.md")
            continue
        differing = [source for source in sources if counts[source] != declared[key]]
        if differing:
            said = " and ".join(f"{source} says {counts[source]}" for source in differing)
            problems.append(f"{key}: docs/current-state.md says {declared[key]}, {said}")
    if verify_total is not None and declared.get("verify") != verify_total:
        problems.append(
            f"verify: docs/current-state.md says {declared.get('verify')}, verify run says {verify_total}"
        )
    return problems


def _verify_log(args: argparse.Namespace) -> Path | None:
    if args.verify_log:
        return Path(args.verify_log)
    env = os.environ.get("VERIFY_LOG")
    if env:
        return Path(env)
    runner_temp = os.environ.get("RUNNER_TEMP")
    if runner_temp:
        candidate = Path(runner_temp) / "verify.log"
        if candidate.exists():
            return candidate
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--verify-log",
        metavar="FILE",
        help="verify.py output whose RESULT total must match docs/current-state.md",
    )
    args = parser.parse_args(argv)

    try:
        counts = derive_counts()
        declared = parse_current_state(CURRENT_STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"Count check FAILED: {exc}", file=sys.stderr)
        return 1

    verify_total = None
    log = _verify_log(args)
    if log is not None:
        try:
            verify_total = parse_verify_log(log.read_text(encoding="utf-8", errors="replace"))
        except (OSError, ValueError) as exc:
            print(f"Count check FAILED: verify log unreadable: {exc}", file=sys.stderr)
            return 1

    problems = count_problems(counts, declared, verify_total)
    missing = sorted(set(counts["walk_report_names"]) - set(counts["walk_contract_names"]))
    if missing:
        problems.append(
            "walkthrough-report.json has checks the contract does not list: " + ", ".join(missing)
        )

    if problems:
        print("Count check FAILED", file=sys.stderr)
        for problem in problems:
            print(f"  {problem}", file=sys.stderr)
        print("Update docs/current-state.md, the only current-count source.", file=sys.stderr)
        return 1

    cross = f", verify run {verify_total}" if verify_total is not None else ""
    print(
        "Count check OK: "
        f"showcase {declared['showcase_checks']} checks / {declared['showcase_shots']} shots, "
        f"walkthrough review {declared['walk_report_checks']} checks / "
        f"{declared['walk_report_shots']} shots, "
        f"contract {declared['walk_contract_checks']} checks "
        f"({declared['walk_contract_review']} review-required, "
        f"{declared['walk_contract_smoke']} smoke), "
        f"verify {declared['verify']}{cross}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
