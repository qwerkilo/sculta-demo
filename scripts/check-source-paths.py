#!/usr/bin/env python3
"""Reject drive-absolute file access in tracked test sources.

The failure this guards against: `test_plan_compare.py` once read the real
north-up plan sheet with ``Image.open(Path(r"F:\\sculta-demo\\research/..."))``
— a Windows drive-absolute literal that is a bogus relative filename on the
Ubuntu verify job, so `unittest discover` errored on import. A bare
`[A-Z]:[\\/]` scan would be unusable here: `test_acceptance_contracts.py`
deliberately embeds absolute-path strings as detector fixtures, and
`prepare-images.py`/`texture-glb.py` carry legitimate Windows font-fallback
literals. So this read-only check flags a drive-absolute literal **only when
it sits on a line that also makes a file-access call** — precisely the
"read a real resource through a machine-specific path" class that is not
CI-portable. Assertion fixtures and font fallbacks do not.

`--base <ref>` scopes the scan to the test files changed since `ref` (CI uses
`--base origin/main`, matching check-eol/check-tickets); the default scans
every tracked test file.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DRIVE_ABS = re.compile(r"[A-Za-z]:[\\/]")
# File-access call tokens: a drive-absolute literal on the same line as one of
# these is treated as real file access, not a fixture string or comment.
FILE_ACCESS = (
    "Path(",
    "open(",
    "Image.open(",
    ".read_text(",
    ".read_bytes(",
    ".exists(",
    ".is_file(",
    "rglob(",
    "iterdir(",
    "glob(",
    "listdir(",
    "os.path.",
    "subprocess.",
)


def tracked_tests(base: str | None) -> list[str]:
    if base:
        out = subprocess.run(
            ["git", "diff", "--name-only", base, "--", "scripts/test_*.py", "scripts/*.test.js"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    else:
        out = subprocess.run(
            ["git", "ls-files", "scripts/test_*.py", "scripts/*.test.js"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    return [line for line in out.splitlines() if line.strip()]


def main(argv: list[str]) -> int:
    base = None
    i = 0
    while i < len(argv):
        if argv[i] == "--base" and i + 1 < len(argv):
            base = argv[i + 1]
            i += 2
        else:
            print(f"unknown argument: {argv[i]}", file=sys.stderr)
            return 2
        i += 1

    files = tracked_tests(base)
    problems: list[str] = []
    for rel in files:
        path = ROOT / rel
        if not path.exists():
            continue
        for lineno, line in enumerate(
            path.read_text(encoding="utf-8", errors="replace").splitlines(), 1
        ):
            if DRIVE_ABS.search(line) and any(tok in line for tok in FILE_ACCESS):
                problems.append(f"{rel}:{lineno}: {line.strip()[:100]}")
    if problems:
        print("Source path check FAILED", file=sys.stderr)
        for problem in problems[:40]:
            print(f"  {problem}", file=sys.stderr)
        return 1
    print(f"Source path check OK: {len(files)} test files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
