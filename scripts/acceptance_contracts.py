#!/usr/bin/env python3
"""Pure acceptance-contract and browser-report helpers.

`scripts/verify.py` owns the model/page seams; this module owns the schema
seam they share: the walkthrough/showcase contract loaders, the contract
queries the seams use, and the portable predicates over a committed browser
report.  Nothing here touches the filesystem beyond the two JSON contracts, so
the behaviour is unit-testable without a model, a GLB or a browser.

Usage:
  python -m unittest discover -s scripts -p "test_*.py"
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WALK_CONTRACT = ROOT / "scripts" / "walkthrough-contract.json"
WALK_CONTRACT_RUNNERS = ("smoke", "review")
WALK_CONTRACT_COMPARATORS = ("max", "min")
SHOWCASE_CONTRACT = ROOT / "scripts" / "showcase-contract.json"
SHOWCASE_CONTRACT_GROUPS = (
    "runtime",
    "reduced-motion",
    "a11y-semantics",
    "lightbox-focus",
    "metrics",
    "a11y-coverage",
)
SHOWCASE_CONTRACT_COMPARATORS = ("max", "min")
SHOWCASE_CONTRACT_THRESHOLDS = ("load_ms", "viewer_ready_ms", "idle_fps_max", "interaction_fps_min")


def is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


ABSOLUTE_PATH = re.compile(
    r"(?:^|[\s\"(=])[A-Za-z]:[\\/]|file:/{2,3}[A-Za-z]:[\\/]|(?:^|[\s\"(=])/(?:tmp|home|Users|root)/"
)


def report_strings(value: object):
    """Every string in a JSON-ish report, keys included."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from report_strings(key)
            yield from report_strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from report_strings(item)


def absolute_path_problems(data: object) -> list[str]:
    """Machine-dependent paths that would break committed browser evidence."""
    if any(ABSOLUTE_PATH.search(text) for text in report_strings(data)):
        return ["absolute path in report"]
    return []


def report_check_problems(data: dict, names: tuple[str, ...]) -> list[str]:
    checks = data.get("checks")
    by_name = {
        item.get("name"): item
        for item in checks
        if isinstance(item, dict) and isinstance(item.get("name"), str)
    } if isinstance(checks, list) else {}
    problems = []
    for name in names:
        item = by_name.get(name)
        if item is None:
            problems.append(f"missing browser check {name}")
        elif not item.get("ok"):
            problems.append(f"browser check {name} failed ({str(item.get('detail') or '')[:120]})")
    return problems


def duplicate_check_problems(names: list[str]) -> list[str]:
    if len(names) != len(set(names)):
        return ["duplicate check names"]
    return []


def required_meta_int(
    meta: dict, key: str, label: str, problems: list[str],
) -> int | None:
    value = meta.get(key)
    if not isinstance(value, int) or isinstance(value, bool):
        problems.append(f"{label} missing integer '{key}'")
        return None
    return value


def zero_times(value: object) -> bool:
    parts = str(value or "").split(",")
    for part in parts:
        match = re.fullmatch(r"\s*([0-9]*\.?[0-9]+)(m?s)\s*", part)
        if not match or float(match.group(1)) != 0:
            return False
    return bool(parts)


class ShowcaseContractError(ValueError):
    """The shared showcase contract is missing or malformed."""


def _showcase_contract_fail(message: str) -> None:
    raise ShowcaseContractError(f"showcase contract: {message}")


def validate_showcase_contract(contract: object) -> dict:
    """Fail fast on a malformed contract; return it unchanged when valid."""
    if not isinstance(contract, dict):
        _showcase_contract_fail("top level must be an object")
    if contract.get("version") != 1:
        _showcase_contract_fail("version must be 1")
    checks = contract.get("checks")
    if not isinstance(checks, list) or not checks:
        _showcase_contract_fail("checks must be a non-empty list")
    names: list[str] = []
    for index, item in enumerate(checks):
        if not isinstance(item, dict):
            _showcase_contract_fail(f"checks[{index}] must be an object")
        name = item.get("name")
        if not isinstance(name, str) or not name.strip():
            _showcase_contract_fail(f"checks[{index}].name must be a non-empty string")
        if name in names:
            _showcase_contract_fail(f"duplicate check name {name}")
        names.append(name)
        groups = item.get("groups")
        if not isinstance(groups, list):
            _showcase_contract_fail(f"check {name}: groups must be a list")
        for group in groups:
            if group not in SHOWCASE_CONTRACT_GROUPS:
                _showcase_contract_fail(f"check {name}: unknown group {group!r}")
    thresholds = contract.get("thresholds")
    if not isinstance(thresholds, dict) or not thresholds:
        _showcase_contract_fail("thresholds must be a non-empty object")
    for key, threshold in thresholds.items():
        if not isinstance(threshold, dict):
            _showcase_contract_fail(f"threshold {key} must be an object")
        if not is_number(threshold.get("value")):
            _showcase_contract_fail(f"threshold {key}: value must be a finite number")
        comparator = threshold.get("comparator")
        if comparator not in SHOWCASE_CONTRACT_COMPARATORS:
            _showcase_contract_fail(
                f"threshold {key}: comparator must be max or min (got {comparator!r})"
            )
        if "advisory" in threshold and not isinstance(threshold["advisory"], bool):
            _showcase_contract_fail(f"threshold {key}: advisory must be a boolean")
    for key in SHOWCASE_CONTRACT_THRESHOLDS:
        if key not in thresholds:
            _showcase_contract_fail(f"thresholds must record {key}")
    screenshots = contract.get("screenshots")
    if not isinstance(screenshots, list) or not screenshots:
        _showcase_contract_fail("screenshots must be a non-empty list")
    if len(set(screenshots)) != len(screenshots):
        _showcase_contract_fail("screenshots must be unique")
    for shot in screenshots:
        if not isinstance(shot, str) or not shot.strip():
            _showcase_contract_fail("screenshots must be non-empty strings")
    return contract


def load_showcase_contract(path: Path | None = None) -> dict:
    target = path or SHOWCASE_CONTRACT
    try:
        raw = target.read_text(encoding="utf-8")
    except OSError as exc:
        raise ShowcaseContractError(f"showcase contract unreadable: {exc}") from exc
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise ShowcaseContractError(f"showcase contract invalid JSON: {exc}") from exc
    return validate_showcase_contract(data)


def showcase_contract_for_seams() -> dict | None:
    """Load the contract for a seam that is not the schema guard itself.

    A malformed contract must never crash a seam: the `review.showcase-contract`
    guard reports the schema error, and the seams then simply add no
    contract-derived names.
    """
    try:
        return load_showcase_contract()
    except ShowcaseContractError:
        return None


def contract_checks(contract: dict | None) -> tuple[str, ...]:
    """Every check the contract requires the showcase review to emit."""
    if not contract:
        return ()
    return tuple(item["name"] for item in contract["checks"])


def contract_group(contract: dict | None, group: str) -> tuple[str, ...]:
    """One contract subset, in contract order, for a single verify.py seam."""
    if group not in SHOWCASE_CONTRACT_GROUPS:
        raise ShowcaseContractError(f"showcase contract: unknown group {group!r}")
    if not contract:
        return ()
    return tuple(item["name"] for item in contract["checks"] if group in item["groups"])


def contract_screenshots(contract: dict | None) -> tuple[str, ...]:
    if not contract:
        return ()
    return tuple(contract["screenshots"])


def contract_thresholds(contract: dict | None) -> dict[str, float]:
    if not contract:
        return {}
    return {key: item["value"] for key, item in contract["thresholds"].items()}


class WalkContractError(ValueError):
    """The shared walkthrough contract is missing or malformed."""


def _contract_fail(message: str) -> None:
    raise WalkContractError(f"walkthrough contract: {message}")


def validate_walk_contract(contract: object) -> dict:
    """Fail fast on a malformed contract; return it unchanged when valid."""
    if not isinstance(contract, dict):
        _contract_fail("top level must be an object")
    if contract.get("version") != 1:
        _contract_fail("version must be 1")
    checks = contract.get("checks")
    if not isinstance(checks, list) or not checks:
        _contract_fail("checks must be a non-empty list")
    names: list[str] = []
    for index, item in enumerate(checks):
        if not isinstance(item, dict):
            _contract_fail(f"checks[{index}] must be an object")
        name = item.get("name")
        if not isinstance(name, str) or not name.strip():
            _contract_fail(f"checks[{index}].name must be a non-empty string")
        if name in names:
            _contract_fail(f"duplicate check name {name}")
        names.append(name)
        runners = item.get("runners")
        if not isinstance(runners, list) or not runners:
            _contract_fail(f"check {name}: runners must be a non-empty list")
        for runner in runners:
            if runner not in WALK_CONTRACT_RUNNERS:
                _contract_fail(f"check {name}: unknown runner {runner!r}")
        required = item.get("required")
        if not isinstance(required, list):
            _contract_fail(f"check {name}: required must be a list")
        for runner in required:
            if runner not in WALK_CONTRACT_RUNNERS:
                _contract_fail(f"check {name}: unknown required runner {runner!r}")
            if runner not in runners:
                _contract_fail(f"check {name}: required runner {runner} is not listed in runners")
        if "advisory" in item and not isinstance(item["advisory"], bool):
            _contract_fail(f"check {name}: advisory must be a boolean")
    thresholds = contract.get("thresholds")
    if not isinstance(thresholds, dict) or not thresholds:
        _contract_fail("thresholds must be a non-empty object")
    for key, threshold in thresholds.items():
        if not isinstance(threshold, dict):
            _contract_fail(f"threshold {key} must be an object")
        if not is_number(threshold.get("value")):
            _contract_fail(f"threshold {key}: value must be a finite number")
        comparator = threshold.get("comparator")
        if comparator not in WALK_CONTRACT_COMPARATORS:
            _contract_fail(f"threshold {key}: comparator must be max or min (got {comparator!r})")
        if "advisory" in threshold and not isinstance(threshold["advisory"], bool):
            _contract_fail(f"threshold {key}: advisory must be a boolean")
    screenshots = contract.get("screenshots")
    if not isinstance(screenshots, list) or not screenshots:
        _contract_fail("screenshots must be a non-empty list")
    for shot in screenshots:
        if not isinstance(shot, str) or not shot.strip():
            _contract_fail("screenshots must be non-empty strings")
    return contract


def load_walk_contract(path: Path | None = None) -> dict:
    target = path or WALK_CONTRACT
    try:
        raw = target.read_text(encoding="utf-8")
    except OSError as exc:
        raise WalkContractError(f"walkthrough contract unreadable: {exc}") from exc
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise WalkContractError(f"walkthrough contract invalid JSON: {exc}") from exc
    return validate_walk_contract(data)


def contract_required_checks(contract: dict, runner: str) -> list[str]:
    return [item["name"] for item in contract["checks"] if runner in item["required"]]


def advisory_checks(contract: dict | None) -> tuple[str, ...]:
    """Checks whose failure is recorded but does not gate acceptance."""
    if not contract:
        return ()
    return tuple(item["name"] for item in contract["checks"] if item.get("advisory"))


def advisory_thresholds(contract: dict | None) -> dict[str, float]:
    """Recorded thresholds that the human review reads but acceptance ignores."""
    if not contract:
        return {}
    return {
        key: item["value"]
        for key, item in contract["thresholds"].items()
        if item.get("advisory")
    }
