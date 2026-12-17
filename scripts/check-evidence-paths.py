#!/usr/bin/env python3
"""Reject machine-specific absolute paths in committed browser evidence.

`verify.py` checks the reports it parses, but the evidence guard is one regex
away from a blind spot (a `file:///C:/...` URL once slipped through). This
read-only check scans every committed JSON under docs/browser-evidence/ so a
bad refresh fails fast, before the full acceptance run.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVIDENCE = ROOT / "docs" / "browser-evidence"
ABSOLUTE = re.compile(
    r"(?:^|[\s\"(=])[A-Za-z]:[\\/]"
    r"|file:/{2,3}[A-Za-z]:[\\/]"
    r"|(?:^|[\s\"(=])/(?:tmp|home|Users|root)/"
)


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)


def main() -> int:
    problems: list[str] = []
    files = sorted(EVIDENCE.glob("*.json"))
    if not files:
        problems.append("no JSON evidence files")
    for path in files:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            problems.append(f"{path.name}: {exc}")
            continue
        for text in strings(data):
            if ABSOLUTE.search(text):
                problems.append(f"{path.name}: absolute path {text[:120]!r}")
    if problems:
        print("Evidence path check FAILED", file=sys.stderr)
        for problem in problems[:40]:
            print(f"  {problem}", file=sys.stderr)
        return 1
    print(f"Evidence path check OK: {len(files)} JSON files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
