#!/usr/bin/env python3
"""Compress the canonical campus GLB for the single-file offline page.

The page embeds this compressed artifact as base64 and decodes it with
three.js GLTFLoader + MeshoptDecoder (bundled into campus-viewer.bundle.js, so
no CDN or decoder fetch is needed). The uncompressed ``gzwpc.glb`` remains the
scene source used for the model verification seam.

Fixed, reproducible pipeline (pinned CLI + flags):

  npx -y @gltf-transform/cli@4.5.1 meshopt gzwpc.glb gzwpc.compressed.glb \
      --level high --quantize-position 16 --quantize-normal 12

Output extensions: EXT_meshopt_compression + KHR_mesh_quantization. The
compressed GLB keeps the source node/mesh names and scene graph (only the
``meshopt`` step runs; no join/instance/flatten/palette rewrites). The encoder
is deterministic for a given input and CLI version, so ``rebuild.py --check``
can compare it byte for byte.

Usage:
  python3 scripts/compress-glb.py
  python3 scripts/compress-glb.py --input gzwpc.glb --output /tmp/out.glb
"""
from __future__ import annotations

import argparse
import json
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLI = ["npx", "-y", "@gltf-transform/cli@4.5.1"]
CODEC_ARGS = [
    "meshopt",
    "--level", "high",
    "--quantize-position", "16",
    "--quantize-normal", "12",
    "--quantization-volume", "mesh",
]
REQUIRED = {"EXT_meshopt_compression", "KHR_mesh_quantization"}


def read_glb_json(path: Path) -> dict:
    data = path.read_bytes()
    if len(data) < 20:
        raise SystemExit(f"{path}: file too small for a GLB header")
    magic, version, length = struct.unpack_from("<III", data, 0)
    if magic != 0x46546C67 or version != 2 or length != len(data):
        raise SystemExit(f"{path}: not a valid glTF 2.0 GLB")
    chunk_length, chunk_type = struct.unpack_from("<II", data, 12)
    if chunk_type != 0x4E4F534A or 20 + chunk_length > len(data):
        raise SystemExit(f"{path}: JSON chunk missing or truncated")
    return json.loads(data[20:20 + chunk_length].decode("utf-8"))


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--input", type=Path, default=ROOT / "gzwpc.glb")
parser.add_argument("--output", type=Path, default=ROOT / "gzwpc.compressed.glb")
args = parser.parse_args()
source = args.input if args.input.is_absolute() else Path.cwd() / args.input
target = args.output if args.output.is_absolute() else Path.cwd() / args.output
if not source.exists():
    raise SystemExit(f"input GLB not found: {source}")
if source.resolve() == target.resolve():
    raise SystemExit("--output must differ from --input (keep the uncompressed source)")
target.parent.mkdir(parents=True, exist_ok=True)

doc_in = read_glb_json(source)
cmd = [*CLI, "meshopt", str(source), str(target), *CODEC_ARGS[1:]]
print(f"[compress] {' '.join(cmd)}", flush=True)
proc = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True)
if proc.returncode != 0:
    tail = "\n".join((proc.stderr or proc.stdout).splitlines()[-12:])
    raise SystemExit(f"gltf-transform meshopt failed (exit {proc.returncode}):\n{tail}")

doc = read_glb_json(target)
used = set(doc.get("extensionsUsed") or [])
required = set(doc.get("extensionsRequired") or [])
if not REQUIRED <= used or not REQUIRED <= required:
    raise SystemExit(
        f"{target.name}: expected {sorted(REQUIRED)} in extensionsUsed/Required, "
        f"got used={sorted(used)} required={sorted(required)}"
    )
if len(doc.get("nodes") or []) != len(doc_in.get("nodes") or []):
    raise SystemExit(f"{target.name}: node count changed ({len(doc_in.get('nodes') or [])} -> "
                     f"{len(doc.get('nodes') or [])}); the scene graph must be preserved")
if len(doc.get("meshes") or []) != len(doc_in.get("meshes") or []):
    raise SystemExit(f"{target.name}: mesh count changed; the scene graph must be preserved")

source_kb = source.stat().st_size / 1024
target_kb = target.stat().st_size / 1024
print(
    f"[compress] {source.name} {source_kb:.0f} KB -> {target.name} {target_kb:.0f} KB "
    f"({target_kb / source_kb:.0%}); extensions={'+'.join(sorted(used))}"
)
