#!/usr/bin/env python3
"""Canonical one-command rebuild of every tracked showcase artifact.

Runs the same pipeline documented in README.md:

  main model  sculta strict eval -> GLB + ISO + SVG, top/quad renders
  compression gzwpc.glb -> gzwpc.compressed.glb (gltf-transform meshopt)
  close-ups   gate, library, C teaching slice (iso + top) eval/render
  gallery     scripts/prepare-images.py (5 WebP images)
  page        scripts/build-showcase.py (single-file offline HTML)
  metadata    scripts/showcase-meta.json (parts/insts/glb_kb/...)
  manifest    walkthrough-collision.json (named building/wall/canopy AABBs)

Usage:
  python3 scripts/rebuild.py            # rebuild the tracked artifacts
  python3 scripts/rebuild.py --check    # rebuild into .rebuild/ and compare

``--check`` never writes a tracked file; it stages everything under
``.rebuild/`` and reports any artifact that differs from the repository.
The verification harness (scripts/verify.py) remains read-only; this command
is the only supported way to refresh tracked render/page artifacts.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STAGE = ROOT / ".rebuild"
# Official sculta entry point. The Node CLI is only the launcher for
# sculta-3d 0.5.0's Rust/WASM engine; eval/export/render run inside that engine.
NPX = ["cmd", "/c", "npx"] if os.name == "nt" else ["npx"]
SCULTA = [*NPX, "-y", "sculta-3d@0.5.0"]
META = ROOT / "scripts" / "showcase-meta.json"
GALLERY_FILES = ["overview.webp", "top.webp", "gate.webp", "library.webp", "teach.webp"]
ARTIFACTS = [
    "gzwpc.glb",
    "gzwpc.compressed.glb",
    "gzwpc-walk.compressed.glb",
    "gzwpc-iso.png",
    "gzwpc-top.png",
    "gzwpc-quad.png",
    "gzwpc.svg",
    "gate.glb",
    "gate.png",
    "library.glb",
    "library.png",
    "teach-closeup.glb",
    "teach-closeup.png",
    "teach-closeup-top.png",
    *[f"assets/gallery/{name}" for name in GALLERY_FILES],
    "gzwpc-showcase.html",
    "index.html",
    "walkthrough.html",
    "walkthrough-collision.json",
    "scripts/showcase-meta.json",
]

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--check", action="store_true",
                    help="stage the rebuild in .rebuild/ and compare, never write tracked files")
parser.add_argument("--date", help="date stamped into the page (default: keep meta date)")
parser.add_argument("--keep", action="store_true", help="keep .rebuild/ after a successful run")
args = parser.parse_args()


def _as_text(value: bytes | str | None) -> str:
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return value or ""


def run(cmd: list[str], label: str) -> str:
    print(f"[{label}] {' '.join(str(part) for part in cmd)}", flush=True)
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    proc = subprocess.run(
        [str(part) for part in cmd],
        cwd=ROOT,
        capture_output=True,
        env=env,
    )
    stdout, stderr = _as_text(proc.stdout), _as_text(proc.stderr)
    log = STAGE / "logs" / f"{label}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(
        f"$ {' '.join(str(part) for part in cmd)}\n\nEXIT: {proc.returncode}\n\n"
        f"--- STDOUT ---\n{stdout}\n\n--- STDERR ---\n{stderr}\n",
        encoding="utf-8",
    )
    if proc.returncode != 0:
        tail = "\n".join((stderr or stdout).splitlines()[-12:])
        raise SystemExit(f"{label} failed (exit {proc.returncode}):\n{tail}\nlog: {log}")
    return stdout


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


if STAGE.exists():
    shutil.rmtree(STAGE)
STAGE.mkdir(parents=True)

# 1. Main model: GLB + ISO + SVG, then top/quad renders.
eval_out = run(
    [
        *SCULTA, "eval", "--scene", "--strict", "--unit", "m",
        "--out", STAGE / "gzwpc.glb",
        "--render", STAGE / "gzwpc-iso.png", "--view", "iso", "--size", "2000",
        "--draw", STAGE / "gzwpc.svg",
        "--json", "gzwpc.sculta",
    ],
    "main-eval",
)
run(
    [*SCULTA, "render", "--scene", "--size", "1800", "--view", "top",
     "--out", STAGE / "gzwpc-top.png", "gzwpc.sculta"],
    "main-top",
)
run(
    [*SCULTA, "render", "--scene", "--size", "2000", "--view", "quad",
     "--out", STAGE / "gzwpc-quad.png", "gzwpc.sculta"],
    "main-quad",
)

counts = re.search(r"parts=(\d+)\s+insts=(\d+)", eval_out)
if not counts:
    raise SystemExit("main eval did not report parts=... insts=...")
parts, insts = int(counts.group(1)), int(counts.group(2))

# 2. Close-ups: gate, library, C teaching slice (iso + top).
for scene in ("gate", "library", "teach-closeup"):
    run(
        [
            *SCULTA, "eval", "--scene", "--strict", "--unit", "m",
            "--out", STAGE / f"{scene}.glb",
            "--render", STAGE / f"{scene}.png", "--view", "iso", "--size", "2000",
            f"{scene}.sculta",
        ],
        f"{scene}-eval",
    )
run(
    [*SCULTA, "render", "--scene", "--size", "2000", "--view", "top",
     "--out", STAGE / "teach-closeup-top.png", "teach-closeup.sculta"],
    "teach-closeup-top",
)

# 2b. Deterministic material layer (procedural textures + UVs, ADR 0006).
# sculta stays the sole geometry source; this adds TEXCOORD_0 / embedded PNGs
# to the exported GLBs before the page artifact is compressed.
#
# The walkthrough gets a *separate* baked GLB: the showcase GLB must stay
# byte-identical (its lighting and renders are out of scope for ticket 03), so
# the raw export is copied before the showcase GLB is textured, then the AO/ORM
# channels are wired into the copy only.
shutil.copyfile(STAGE / "gzwpc.glb", STAGE / "gzwpc-walk.glb")
for scene in ("gzwpc", "gate", "library", "teach-closeup"):
    run(
        [sys.executable, "scripts/texture-glb.py",
         "--input", STAGE / f"{scene}.glb"],
        f"{scene}-texture",
    )
run(
    [sys.executable, "scripts/texture-glb.py",
     "--input", STAGE / "gzwpc-walk.glb",
     "--bake", "assets/bake/bake-manifest.json"],
    "walkthrough-texture",
)

# 2c. Compressed page artifacts: the showcase keeps its shared compressed GLB;
# the walkthrough loads its baked variant (same geometry, AO/ORM channels).
run(
    [sys.executable, "scripts/compress-glb.py",
     "--input", STAGE / "gzwpc.glb",
     "--output", STAGE / "gzwpc.compressed.glb"],
    "compress",
)
run(
    [sys.executable, "scripts/compress-glb.py",
     "--input", STAGE / "gzwpc-walk.glb",
     "--output", STAGE / "gzwpc-walk.compressed.glb"],
    "compress-walkthrough",
)

# 3b. Shared gallery light grade (sculta's studio light is fixed; document the
# limitation in README). This rewrites the staged renders in place, so the
# tracked PNGs and the five WebP gallery images come from one warm grade.
run(
    [sys.executable, "scripts/grade-renders.py", "--render-dir", STAGE],
    "grade-renders",
)

# 4. Metadata shared by the page build and the page harness.
def measure_stage_meta(glb_path: Path) -> dict:
    """Read page-visible texture/dimension stats from the freshly staged GLB."""
    from glb_json import read_glb_json
    from verify import inspect_glb, model_xy_range, part_bottom, part_top

    doc = read_glb_json(glb_path)
    image_names = [str(image.get("name", "")) for image in doc.get("images", [])]
    sign_count = sum(1 for name in image_names if name.startswith("tex_sign_"))
    tile_count = len(image_names) - sign_count
    uv_primitives = sum(
        1
        for mesh in doc.get("meshes", [])
        for prim in mesh.get("primitives", [])
        if "TEXCOORD_0" in (prim.get("attributes") or {})
    )
    scene = inspect_glb(glb_path)
    bounds = scene["node_bounds"]
    hall_height = round(
        part_top(bounds, "hall_finial") - part_bottom(bounds, "hall_body"), 2
    )
    piers = sorted(
        (model_xy_range(scene, "side_gate_pier_w"), model_xy_range(scene, "side_gate_pier_e")),
        key=lambda rect: (rect[0] + rect[1]) / 2,
    )
    side_gate_width = round(piers[1][0] - piers[0][1], 1)
    return {
        "textures": len(doc.get("textures", [])),
        "uv_primitives": uv_primitives,
        "tile_textures": tile_count,
        "sign_textures": sign_count,
        "hall_height_m": hall_height,
        "side_gate_width_m": side_gate_width,
    }


old_meta = {}
if META.exists():
    old_meta = json.loads(META.read_text(encoding="utf-8"))
source_bytes = (STAGE / "gzwpc.glb").stat().st_size
compressed_bytes = (STAGE / "gzwpc.compressed.glb").stat().st_size
walk_bytes = (STAGE / "gzwpc-walk.compressed.glb").stat().st_size
stage_stats = measure_stage_meta(STAGE / "gzwpc.glb")
meta = {
    "parts": parts,
    "insts": insts,
    "glb_kb": round(source_bytes / 1024),
    "glb_compressed_kb": round(compressed_bytes / 1024),
    "glb_walk_compressed_kb": round(walk_bytes / 1024),
    "glb_ratio_pct": round(compressed_bytes / source_bytes * 100, 1),
    **stage_stats,
    "hotspots": old_meta.get("hotspots", 7),
    "images": len(GALLERY_FILES),
    "date": args.date or old_meta.get("date") or datetime.date.today().isoformat(),
}
(STAGE / "showcase-meta.json").write_text(
    json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)

# 5. Gallery images and single-file page.
run(
    [sys.executable, "scripts/prepare-images.py",
     "--render-dir", STAGE, "--out-dir", STAGE / "gallery"],
    "gallery",
)
run(
    [sys.executable, "scripts/build-showcase.py",
     "--glb", STAGE / "gzwpc.compressed.glb",
     "--gallery", STAGE / "gallery",
     "--meta", STAGE / "showcase-meta.json",
     "--out", STAGE / "gzwpc-showcase.html",
     "--index", STAGE / "index.html"],
    "page",
)
run(
    [sys.executable, "scripts/build-walkthrough.py",
     "--glb", STAGE / "gzwpc-walk.compressed.glb",
     "--bundle", ROOT / "assets" / "campus-viewer.bundle.js",
     "--meta", STAGE / "showcase-meta.json",
     "--out", STAGE / "walkthrough.html"],
    "walkthrough",
)
# 5b. Walkthrough collision manifest: named building/wall/tree volumes only.
run(
    [sys.executable, "scripts/build-collision-manifest.py",
     "--glb", STAGE / "gzwpc.glb",
     "--out", STAGE / "walkthrough-collision.json"],
    "walkthrough-collision",
)

# 6. Publish or compare.
changed = []
for relative in ARTIFACTS:
    if relative == "scripts/showcase-meta.json":
        staged = STAGE / "showcase-meta.json"
    else:
        staged = STAGE / (Path("gallery") / Path(relative).name
                          if relative.startswith("assets/gallery/") else relative)
    target = ROOT / relative
    if not staged.exists():
        changed.append(f"{relative} (staged file missing)")
    elif not target.exists() or sha256(staged) != sha256(target):
        changed.append(relative)

if args.check:
    if changed:
        print("\nRebuild differs from tracked artifacts:")
        for name in changed:
            print(f"  - {name}")
        print(f"\nRESULT: DRIFT ({len(changed)} files); staged in {STAGE}")
        sys.exit(1)
    print("\nRESULT: MATCH (canonical rebuild is byte-identical to tracked artifacts)")
    if not args.keep:
        shutil.rmtree(STAGE)
    sys.exit(0)

for relative in ARTIFACTS:
    if relative == "scripts/showcase-meta.json":
        staged = STAGE / "showcase-meta.json"
    else:
        staged = STAGE / (Path("gallery") / Path(relative).name
                          if relative.startswith("assets/gallery/") else relative)
    target = ROOT / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(staged, target)
    print(f"updated {relative}")

print(
    f"\nRESULT: REBUILT ({parts} parts, {insts} insts, {meta['glb_kb']} KB GLB, "
    f"{meta['hotspots']} hotspots, {meta['images']} images, "
    f"{(ROOT / 'gzwpc-showcase.html').stat().st_size / 1024 / 1024:.2f} MiB page)"
)
if not args.keep:
    shutil.rmtree(STAGE)
