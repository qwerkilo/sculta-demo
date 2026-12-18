"""Turn the bench's raw measurements into the ADR 0010 replacement verdict.

ADR 0010 asks one question: does the WebGPU PoC reach **>= 2x** the delivered
showcase's interactive frame rate **and** load in **<= 5 s** at 1440x900? The
browser-side bench (``scripts/bench.js``) only measures; this module owns the
arithmetic and the JSON field, so the verdict is testable without a GPU.

Usage (the bench calls this itself; both steps are also runnable by hand):

    python poc/webgpu-virtual-mesh/scripts/bench_decision.py \
      --raw poc/webgpu-virtual-mesh/evidence/bench-raw.json \
      --out poc/webgpu-virtual-mesh/evidence/bench-report.json

A threshold that is not met is a valid result, not an error: the file is written
and the exit status stays 0.
"""

import argparse
import json
import math
import pathlib
import sys

FPS_RATIO_MIN = 2.0
LOAD_MAX_MS = 5000.0


def _number(value):
    """Return ``value`` as a finite float, or ``None`` when it is not one."""
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def decide(showcase_fps, poc_fps, poc_load_ms):
    """Compare the two measurements against the ADR 0010 bar."""
    base = _number(showcase_fps)
    poc = _number(poc_fps)
    load = _number(poc_load_ms)
    if base is None or base <= 0 or poc is None or poc <= 0 or load is None or load < 0:
        return {
            "fps_ratio": None,
            "fps_ok": None,
            "decidable": False,
            "verdict": "undecidable",
            "reasons": ["missing or invalid measurement"],
        }
    ratio = round(poc / base, 4)
    fps_ok = ratio >= FPS_RATIO_MIN
    load_ok = load <= LOAD_MAX_MS
    return {
        "fps_ratio": ratio,
        "fps_threshold": FPS_RATIO_MIN,
        "load_threshold_ms": LOAD_MAX_MS,
        "fps_ok": fps_ok,
        "load_ok": load_ok,
        "decidable": True,
        "verdict": "pass" if fps_ok and load_ok else "fail",
        "reasons": [
            f"poc {poc:g} fps / showcase {base:g} fps = {ratio:g}x "
            f"({'meets' if fps_ok else 'below'} the {FPS_RATIO_MIN:g}x bar)",
            f"poc load {load:g} ms "
            f"({'meets' if load_ok else 'over'} the {LOAD_MAX_MS:g} ms bar)",
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--raw", required=True, type=pathlib.Path, help="bench.js measurement JSON")
    parser.add_argument("--out", type=pathlib.Path, help="report path (default: rewrite --raw)")
    args = parser.parse_args(argv)

    raw = json.loads(args.raw.read_text(encoding="utf-8"))
    showcase = raw.get("showcase") or {}
    poc = raw.get("poc") or {}
    decision = decide(showcase.get("interaction_fps"), poc.get("interaction_fps"), poc.get("load_ms"))

    report = dict(raw)
    report["decision"] = decision
    out_path = args.out or args.raw
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # LF, two-space indent, trailing newline: same shape as the other evidence JSON.
    out_path.write_bytes((json.dumps(report, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    print(f"decision: {decision['verdict']}")
    for reason in decision["reasons"]:
        print(f"  - {reason}")
    print(f"report: {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
