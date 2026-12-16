#!/usr/bin/env python3
"""Assemble the standalone first-person walkthrough page.

The walkthrough page is the second offline entry beside the single-file
showcase page. It reuses ``assets/campus-viewer.bundle.js`` and loads the same
``gzwpc.compressed.glb`` from the same directory, so this script only stamps
the shared artifact sizes into ``scripts/walkthrough-template.html``; the GLB
is never copied or inlined.

The canonical artifact is written with CRLF (``.gitattributes`` pins
``walkthrough.html`` to ``eol=crlf``), so the page rebuilds byte-identically on
Windows and Linux.

Usage:
  python scripts/build-walkthrough.py                 # write walkthrough.html
  python scripts/build-walkthrough.py --out FILE      # write elsewhere
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "scripts" / "walkthrough-template.html"
OUT = ROOT / "walkthrough.html"
GLB = ROOT / "gzwpc-walk.compressed.glb"
BUNDLE = ROOT / "assets" / "campus-viewer.bundle.js"
META = ROOT / "scripts" / "showcase-meta.json"
PLACEHOLDERS = ("__GLB_KB__", "__BUNDLE_KB__")
REQUIRED_MARKERS = (
    'id="walkthrough-config"',
    'href="index.html"',
    "示意 · 非测绘",
    "assets/campus-viewer.bundle.js",
    "gzwpc-walk.compressed.glb",
)

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--out", type=Path, default=OUT, help="output HTML path")
parser.add_argument("--template", type=Path, default=TEMPLATE)
parser.add_argument("--glb", type=Path, default=GLB)
parser.add_argument("--bundle", type=Path, default=BUNDLE)
parser.add_argument("--meta", type=Path, default=META)
args = parser.parse_args()

out = args.out if args.out.is_absolute() else Path.cwd() / args.out
out.parent.mkdir(parents=True, exist_ok=True)

meta = json.loads(args.meta.read_text(encoding="utf-8"))
glb_kb = round(args.glb.stat().st_size / 1024)
if meta.get("glb_walk_compressed_kb") != glb_kb:
    raise SystemExit(
        f"{args.meta}: glb_walk_compressed_kb {meta.get('glb_walk_compressed_kb')} does not match "
        f"{args.glb} ({glb_kb} KB); run scripts/rebuild.py to refresh the metadata"
    )
bundle_kb = round(args.bundle.stat().st_size / 1024)

html = args.template.read_text(encoding="utf-8")
missing = [token for token in PLACEHOLDERS if token not in html]
if missing:
    raise SystemExit(f"{args.template}: missing placeholders {', '.join(missing)}")
missing = [marker for marker in REQUIRED_MARKERS if marker not in html]
if missing:
    raise SystemExit(f"{args.template}: missing page markers {', '.join(missing)}")

html = html.replace("__GLB_KB__", str(glb_kb))
html = html.replace("__BUNDLE_KB__", str(bundle_kb))
leftover = [token for token in PLACEHOLDERS if token in html]
if leftover:
    raise SystemExit(f"{args.template}: unreplaced placeholders {', '.join(leftover)}")

config_match = html.split('id="walkthrough-config"', 1)[1].split("</script>", 1)[0]
config = json.loads(config_match.split(">", 1)[1].strip())
if config.get("glb") != args.glb.name:
    raise SystemExit(f"{args.template}: config glb {config.get('glb')!r} != {args.glb.name!r}")
if config.get("glbKb") != glb_kb:
    raise SystemExit(f"{args.template}: config glbKb {config.get('glbKb')!r} != {glb_kb} KB")

out.write_bytes(html.replace("\n", "\r\n").encode("utf-8"))
print(
    f"{out.name}: {out.stat().st_size / 1024:.1f} KiB "
    f"(shared GLB {glb_kb} KB, viewer bundle {bundle_kb} KB)"
)
