#!/usr/bin/env python3
"""Enforce the repository line-ending policy from .gitattributes.

Hand-edited sources use LF. The Windows rebuild toolchain writes the
canonical page/meta artifacts with CRLF, so those paths are pinned to CRLF.
The check covers files changed against a base ref (CI) or in the working tree
(local), so legacy files are not rewritten just to satisfy the check.
"""
from __future__ import annotations

import argparse
import fnmatch
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ATTR = ROOT / ".gitattributes"


def parse_rules() -> list[tuple[str, str]]:
    rules: list[tuple[str, str]] = []
    for raw in ATTR.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        pattern = parts[0]
        attrs = parts[1:]
        if "binary" in attrs:
            rules.append((pattern, "binary"))
        elif "eol=crlf" in attrs:
            rules.append((pattern, "crlf"))
        elif "eol=lf" in attrs:
            rules.append((pattern, "lf"))
    return rules


def git_z(*args: str) -> list[str]:
    out = subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, check=True
    ).stdout
    return [p for p in out.decode("utf-8").split("\0") if p]


def changed_files(base: str | None) -> list[str]:
    if base:
        return git_z("diff", "--name-only", "-z", f"{base}...HEAD")
    out = subprocess.run(
        ["git", "status", "--porcelain=v1", "-z", "--untracked-files=all"],
        cwd=ROOT,
        capture_output=True,
        check=True,
    ).stdout
    files: list[str] = []
    for entry in out.decode("utf-8").split("\0"):
        if not entry:
            continue
        # "XY path" (or "XY old -> new" for a rename; the new path follows).
        path = entry[3:]
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        files.append(path)
    return sorted(set(files))


def expected_eol(rel: str, rules: list[tuple[str, str]]) -> str:
    mode = "lf"
    for pattern, rule in rules:
        if fnmatch.fnmatchcase(rel, pattern):
            mode = rule
    return mode


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base",
        help="check files changed against this ref (default: working tree changes)",
    )
    args = parser.parse_args()

    rules = parse_rules()
    files = changed_files(args.base)
    problems: list[str] = []
    checked = 0
    crlf_files = 0
    for rel in files:
        mode = expected_eol(rel, rules)
        if mode == "binary":
            continue
        path = ROOT / rel
        if not path.is_file():
            continue
        data = path.read_bytes()
        checked += 1
        lf = data.count(b"\n")
        crlf = data.count(b"\r\n")
        if mode == "crlf":
            crlf_files += 1
            if lf != crlf:
                problems.append(f"{rel}: expected CRLF, found {lf - crlf} bare LF")
        elif crlf:
            problems.append(f"{rel}: expected LF, found {crlf} CRLF")
    if problems:
        print("EOL check FAILED", file=sys.stderr)
        for problem in problems[:40]:
            print(f"  {problem}", file=sys.stderr)
        if len(problems) > 40:
            print(f"  ... and {len(problems) - 40} more", file=sys.stderr)
        return 1
    scope = f"vs {args.base}" if args.base else "in working tree"
    print(f"EOL check OK: {checked} text files {scope} ({crlf_files} canonical CRLF)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
