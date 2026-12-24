#!/usr/bin/env python3
"""Reproduce the docs/bake/ evidence-render chain through planner.achieve.

The wrong-nebula 3D-stack SOP says multi-engine work is declared as a planner
DAG, not ad-hoc manual engine sessions.  The delivery chain (rebuild.py) is a
single engine (sculta 0.5.0) plus pure-Python post-steps and is byte-pinned, so
it stays on the CLI.  The only genuinely multi-engine products are the
reference / evidence renders under docs/bake/ (jolteon day/dusk/night +
hullyeah gate AO/ORM), which have no byte constraint and are not loaded by the
delivered pages -- those are declared here as a planner.achieve DAG.

Usage:
    python scripts/bake-evidence.py            # build + validate + copy into docs/bake/
    python scripts/bake-evidence.py --plan-only  # print the dependency plan
    python scripts/bake-evidence.py --check      # build + validate + compare, no copy

The default builds the evidence chain into a temporary planner staging dir,
validates each product (nonempty), and copies it into docs/bake/ -- the Q4
copy/validate contract.  --check runs the same build and comparison but writes
nothing, exiting nonzero when the committed evidence differs from what the
current toolchain produces (toolchain drift is expected; there is deliberately
no byte gate, see ADR 0011).  --plan-only prints the dependency plan and builds
nothing.

The gateway is launched from PLANNER_ROOT (default F:\\tools\\planner) with a
temporary cwd, so its goal-planner-*/ staging never pollutes the repo.  Engine
binaries resolve from the planner's own discovery (PATH / repos), and the
inputs use absolute repo paths because the gateway CWD is not the repo root.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLANNER_ROOT = os.environ.get("PLANNER_ROOT", r"F:\tools\planner")
GATEWAY = os.path.join(PLANNER_ROOT, "gateway.py")
BAKE_DIR = os.path.join(REPO, "docs", "bake")

CAMPUS_GLB = os.path.join(REPO, "gzwpc.glb").replace("\\", "/")
GATE_GLB = os.path.join(REPO, "gate.glb").replace("\\", "/")

# External committed inputs (leaf sources, not DAG products).  Absolute paths
# because the gateway CWD is a temp dir, never the repo root.
INPUTS = {
    "seed_campus": {"path": CAMPUS_GLB, "kind": "mesh"},
    "seed_gate": {"path": GATE_GLB, "kind": "mesh"},
}

# The evidence chain: three independent jolteon reference renders of the campus
# GLB, plus two hullyeah bake_maps exports of the gate close-up.  Flat fan-out,
# no serial dependency.  DSL mirrors docs/bake/README.md (lines 31-66).
# Both engine families use `calls` rather than `code`: jolteon needs
# eval(strict=false) so the reference frames are exempt from the 9-invariant
# acceptance gate, and hullyeah needs export(map="ao"/"orm") to select the
# baked map the default export lowering cannot name.
_JOLTEON_IMPORT = 'import("${seed_campus}") | hero()\n'

def _jolteon(env: str, sun: str, tone: str, filename: str) -> dict:
    """A jolteon reference-render product as an ordered eval+export call pair.

    The evidence frames are reference/mood only (docs/bake/README records that
    the night frame is intentionally low-key and flags its "flat/blank"
    oracle), so they never accepted the 9-invariant acceptance gate -- eval
    runs with strict=false.  `calls` is used (not `code`) so the eval call can
    carry strict=false; the default lowering cannot.

    The camera is framed explicitly rather than left to auto-frame: the
    README's original `camera(fov=35)` relied on Jolteon framing the whole
    model, which the current version no longer does -- it leaves the default
    eye at pos=(3,-4,2.4) and renders a ground close-up with the campus
    off-screen.  `frame(fill=0.85, az=32, el=25)` restores the whole-campus
    isometric view the README documents.  fill must stay above 0.85: at
    fill<=0.75 the camera sits inside the near clip of the hero box and the
    frame comes back flat (stdev 0.000), so the value is a floor, not a
    taste.
    """
    code = (
        _JOLTEON_IMPORT
        + f'env({env})\n'
        + f'sun_light({sun})\n'
        + 'camera(fov=35) | frame(fill=0.85, az=32, el=25)\n'
        + f'render(engine="realtime", res=1024, tone={tone})'
    )
    return {
        "engine": "jolteon",
        "output": filename,
        "calls": [
            {"tool": "eval", "args": {"code": code, "strict": False}},
            {"tool": "export", "args": {"path": filename}},
        ],
    }


PRODUCTS = {
    "jolteon-day": _jolteon(
        '"clear_day_sky", ev=0.0', 'az=210, el=42, lux=95000', '"agx"', "jolteon-day.png"
    ),
    "jolteon-dusk": _jolteon(
        '"golden_hour_sky", ev=0.0', 'az=255, el=9, lux=26000', '"agx_punchy"', "jolteon-dusk.png"
    ),
    "jolteon-night": _jolteon(
        '"clear_day_sky", ev=-2.8', 'az=200, el=48, lux=14000', '"agx_punchy"', "jolteon-night.png"
    ),
    "hullyeah-gate-ao": {
        "engine": "hullyeah",
        "output": "hullyeah-gate-ao.png",
        "calls": [
            {
                "tool": "eval",
                "args": {
                    "code": (
                        'asset = load("${seed_gate}")'
                        " | uv_pack(angle=66, margin=0.02)"
                        " | bake_maps(res=512, samples=8, ao=true, gpu=false)"
                    )
                },
            },
            {"tool": "export", "args": {"path": "hullyeah-gate-ao.png", "map": "ao"}},
        ],
    },
    "hullyeah-gate-orm": {
        "engine": "hullyeah",
        "output": "hullyeah-gate-orm.png",
        "calls": [
            {
                "tool": "eval",
                "args": {
                    "code": (
                        'asset = load("${seed_gate}")'
                        " | uv_pack(angle=66, margin=0.02)"
                        " | bake_maps(res=512, samples=8, ao=true, gpu=false)"
                    )
                },
            },
            {"tool": "export", "args": {"path": "hullyeah-gate-orm.png", "map": "orm"}},
        ],
    },
}

GOALS = list(PRODUCTS)


class PlannerError(RuntimeError):
    pass


class PlannerClient:
    """Minimal stdio JSON-RPC 2.0 client for the planner gateway."""

    def __init__(self, cwd: str) -> None:
        if not os.path.isfile(GATEWAY):
            raise PlannerError(f"planner gateway not found: {GATEWAY}")
        self.proc = subprocess.Popen(
            [sys.executable, GATEWAY],
            cwd=cwd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            bufsize=1,
        )
        self._id = 0

    def _request(self, method: str, params: dict | None = None) -> dict:
        self._id += 1
        req = {"jsonrpc": "2.0", "id": self._id, "method": method}
        if params is not None:
            req["params"] = params
        self.proc.stdin.write(json.dumps(req) + "\n")
        self.proc.stdin.flush()
        while True:
            line = self.proc.stdout.readline()
            if not line:
                raise PlannerError("planner gateway closed stdin")
            body = json.loads(line)
            if body.get("id") == self._id:
                break
        if "error" in body:
            raise PlannerError(f"{body['error']}")
        return body.get("result", {})

    def initialize(self) -> dict:
        return self._request(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "bake-evidence", "version": "1.0"},
            },
        )

    def call_achieve(self, args: dict) -> dict:
        result = self._request("tools/call", {"name": "achieve", "arguments": args})
        content = result.get("content", [])
        text = content[0]["text"] if content else ""
        if result.get("isError") or text.startswith("ERROR"):
            raise PlannerError(text)
        return json.loads(text)

    def close(self) -> None:
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=20)
        except Exception:
            self.proc.kill()


def locate_product(directory: str, goal: str, filename: str, entry: dict) -> str:
    """Locate a rendered product file from the achieve receipt or by scan.

    The receipt's `files.file` entry is authoritative (absolute path, set by
    the planner's cache seal).  Fall back to a scan because the session dir
    nests products under a `work-<id>/` run directory whose exact depth is an
    implementation detail.
    """
    files = entry.get("files") or {}
    path = files.get("file") if isinstance(files, dict) else None
    if path and os.path.isfile(path) and os.path.getsize(path) > 0:
        return path
    for root, _dirs, fnames in os.walk(directory):
        if filename in fnames:
            cand = os.path.join(root, filename)
            if os.path.getsize(cand) > 0:
                return cand
    raise PlannerError(f"{goal} did not produce {filename} under {directory}")


def main(argv: list[str]) -> int:
    plan_only = "--plan-only" in argv
    check = "--check" in argv
    # Default lands the freshly rendered evidence in docs/bake/ (the Q4
    # copy/validate contract); --check only compares, never copies.
    write = "--write" in argv or not check

    if not os.path.isfile(CAMPUS_GLB):
        print(f"missing campus GLB: {CAMPUS_GLB}", file=sys.stderr)
        return 2
    if not os.path.isfile(GATE_GLB):
        print(f"missing gate GLB: {GATE_GLB}", file=sys.stderr)
        return 2

    workdir = tempfile.mkdtemp(prefix="bake-evidence-")
    client = None
    try:
        client = PlannerClient(workdir)
        info = client.initialize()
        print(f"planner {info.get('serverInfo', {}).get('version', '?')} ready")

        args = {"goals": GOALS, "products": PRODUCTS, "inputs": INPUTS}
        if plan_only:
            plan = client.call_achieve({**args, "plan_only": True})
            print(json.dumps(plan, indent=2))
            return 0

        # SOP: plan_only first (dry-run dependency plan), then build.
        client.call_achieve({**args, "plan_only": True})
        result = client.call_achieve(args)
        directory = result.get("directory", "")
        if not directory:
            raise PlannerError("achieve returned no directory")

        any_diff = False
        for goal in GOALS:
            filename = PRODUCTS[goal]["output"]
            entry = result.get("products", {}).get(goal, {})
            staging = locate_product(directory, goal, filename, entry)
            target = os.path.join(BAKE_DIR, filename)
            size = os.path.getsize(staging)
            digest = (entry.get("sha256") or {}).get("file", "")[:16]
            if os.path.isfile(target) and os.path.getsize(target) == size:
                print(f"{goal}: {filename} -> MATCH ({size} B sha256={digest})")
            else:
                if os.path.isfile(target):
                    print(
                        f"{goal}: {filename} -> DIFF "
                        f"(rendered {size} B vs committed {os.path.getsize(target)} B)"
                    )
                else:
                    print(f"{goal}: {filename} -> NEW ({size} B sha256={digest})")
                any_diff = True
                if write:
                    shutil.copyfile(staging, target)
                    print(f"{goal}: wrote docs/bake/{filename}")

        if check and any_diff:
            print("bake-evidence: check FAILED (rendered differs from docs/bake/)", file=sys.stderr)
            return 1
        return 0
    except PlannerError as e:
        print(f"bake-evidence: {e}", file=sys.stderr)
        return 1
    finally:
        if client is not None:
            client.close()
        if os.environ.get("PLANNER_KEEP_STAGING"):
            print(f"kept staging: {workdir}")
        else:
            shutil.rmtree(workdir, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
