#!/usr/bin/env python3
"""Validate ticket status lines against the local issue-tracker vocabulary.

Triage roles and the resolved/claimed states are documented in
docs/agents/triage-labels.md and docs/agents/issue-tracker.md. A ticket that
moves to `resolved` must carry an `## Answer` section. The check covers tickets
changed against a base ref (CI) or in the working tree (local), so legacy
tickets that predate the convention are not rewritten just to pass.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATUSES = {
    "needs-triage",
    "needs-info",
    "ready-for-agent",
    "ready-for-human",
    "wontfix",
    "claimed",
    "resolved",
}
STATUS_RE = re.compile(r"^(?:\*\*Status:\*\*|Status:)\s*([^\s(]+)", re.MULTILINE)
ANSWER_RE = re.compile(r"^##\s+Answer\b", re.MULTILINE)


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, check=True
    ).stdout.decode("utf-8")


def changed_files(base: str | None) -> list[str]:
    if base:
        return [
            p
            for p in git("diff", "--name-only", "-z", f"{base}...HEAD").split("\0")
            if p
        ]
    out = subprocess.run(
        ["git", "status", "--porcelain=v1", "-z", "--untracked-files=all"],
        cwd=ROOT,
        capture_output=True,
        check=True,
    ).stdout.decode("utf-8")
    files: list[str] = []
    for entry in out.split("\0"):
        if not entry:
            continue
        path = entry[3:]
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        files.append(path)
    return sorted(set(files))


def is_ticket(rel: str) -> bool:
    return rel.startswith(".scratch/") and "/issues/" in rel and rel.endswith(".md")


def parse_status(text: str) -> str | None:
    match = STATUS_RE.search(text)
    return match.group(1) if match else None


def base_status(base: str | None, rel: str) -> str | None:
    if not base:
        return None
    try:
        text = git("show", f"{base}:{rel}")
    except subprocess.CalledProcessError:
        return None
    return parse_status(text)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base",
        help="check tickets changed against this ref (default: working tree changes)",
    )
    args = parser.parse_args()

    problems: list[str] = []
    checked = 0
    answered = 0
    for rel in changed_files(args.base):
        if not is_ticket(rel):
            continue
        path = ROOT / rel
        if not path.is_file():
            continue
        checked += 1
        text = path.read_text(encoding="utf-8-sig")
        status = parse_status(text)
        if status is None:
            problems.append(f"{rel}: missing Status line")
            continue
        if status not in STATUSES:
            problems.append(
                f"{rel}: unknown status {status!r} "
                f"(expected one of {', '.join(sorted(STATUSES))})"
            )
            continue
        if status != "resolved":
            continue
        has_answer = bool(ANSWER_RE.search(text))
        if has_answer:
            answered += 1
        # Grandfather tickets that were already resolved before this change.
        if base_status(args.base, rel) != "resolved" and not has_answer:
            problems.append(f"{rel}: resolved ticket needs an '## Answer' section")

    if problems:
        print("Ticket check FAILED", file=sys.stderr)
        for problem in problems[:40]:
            print(f"  {problem}", file=sys.stderr)
        if len(problems) > 40:
            print(f"  ... and {len(problems) - 40} more", file=sys.stderr)
        return 1
    scope = f"vs {args.base}" if args.base else "in working tree"
    print(f"Ticket check OK: {checked} tickets {scope} ({answered} resolved with Answer)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
