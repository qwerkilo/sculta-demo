#!/usr/bin/env python3
"""Record what the PoC built: sizes, hashes and statistics for the gitignored artifacts.

The `.obj` and `.vgm` are 30.7 MiB and 14.3 MiB of regenerable data, so they are
not committed. This manifest is the committed record of what they contain and
which inputs/tools produced them, so a reviewer can tell whether a rebuild
reproduced the same campus without shipping the bytes.

Usage (from the repo root, after the pipeline has run)::

    python poc/webgpu-virtual-mesh/scripts/write-manifest.py
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import struct
import subprocess
import sys
from pathlib import Path

POC = Path(__file__).resolve().parents[1]
REPO = POC.parents[1]
GLB = REPO / "gzwpc.glb"
OBJ = POC / "assets" / "campus.obj"
VGM = POC / "assets" / "campus.vgm"
MANIFEST = POC / "assets" / "manifest.json"

UPSTREAM = "https://github.com/ericflo/webgpu-virtual-mesh"
UPSTREAM_LICENSE = "Apache-2.0"

HEADER = struct.Struct("<12I4f4f4Q2I")


def digest(path: Path) -> dict:
    sha = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            sha.update(block)
    return {"bytes": path.stat().st_size, "sha256": sha.hexdigest()}


def vgm_stats(path: Path) -> dict:
    raw = path.read_bytes()[:128]
    fields = HEADER.unpack_from(raw, 0)
    (
        magic, version, flags, total_clusters,
        total_pages, root_pages, max_lod, source_tris,
        source_verts, dag_tris, max_page_bytes, total_groups,
    ) = fields[:12]
    return {
        "magic": f"0x{magic:08x}",
        "version": version,
        "flags": flags,
        "total_clusters": total_clusters,
        "total_pages": total_pages,
        "root_pages": root_pages,
        "lod_levels": max_lod + 1,
        "source_triangles": source_tris,
        "source_vertices": source_verts,
        "dag_triangles": dag_tris,
        "max_page_bytes": max_page_bytes,
        "total_groups": total_groups,
    }


def obj_stats(path: Path) -> dict:
    triangles = 0
    vertices = 0
    with path.open("r", encoding="ascii") as handle:
        for line in handle:
            if line.startswith("v "):
                vertices += 1
            elif line.startswith("f "):
                triangles += len(line.split()) - 3
    return {"triangles": triangles, "vertices": vertices}


def upstream_commit(vendor: Path) -> str | None:
    if not (vendor / ".git").exists():
        return None
    try:
        out = subprocess.run(
            ["git", "-C", str(vendor), "rev-parse", "HEAD"],
            capture_output=True, text=True, check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return out.stdout.strip()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=MANIFEST)
    parser.add_argument("--vendor", type=Path, default=POC / "vendor")
    args = parser.parse_args(argv)

    missing = [p.name for p in (GLB, OBJ, VGM) if not p.exists()]
    if missing:
        print(f"[manifest] missing artifacts: {', '.join(missing)}", file=sys.stderr)
        return 1

    manifest = {
        "poc": "webgpu-virtual-mesh",
        "note": "Assets are gitignored build artifacts; regenerate with the commands below.",
        "source": {
            "file": GLB.name,
            **digest(GLB),
            "note": "delivered showcase GLB, unmodified; 644 named parts / 1665 instances per scripts/showcase-meta.json",
        },
        "converted": {
            "file": f"assets/{OBJ.name}",
            **digest(OBJ),
            **obj_stats(OBJ),
            "command": "python poc/webgpu-virtual-mesh/scripts/glb-to-obj.py",
        },
        "virtualized": {
            "file": f"assets/{VGM.name}",
            **digest(VGM),
            **vgm_stats(VGM),
            "command": "vgm-builder --input assets/campus.obj --out assets/campus.vgm --merge-disconnected",
        },
        "upstream": {
            "repo": UPSTREAM,
            "license": UPSTREAM_LICENSE,
            "commit": upstream_commit(args.vendor),
            "note": "not vendored in git; scripts/prepare-vendor.ps1 clones it into the gitignored vendor/",
        },
        "toolchain": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "compiler": "MSVC (Visual Studio 2022 Build Tools) via scripts/build-vgm-builder.ps1",
        },
        "reproduce": [
            "python poc/webgpu-virtual-mesh/scripts/glb-to-obj.py",
            "powershell -NoProfile -ExecutionPolicy Bypass -File poc/webgpu-virtual-mesh/scripts/prepare-vendor.ps1",
            "powershell -NoProfile -ExecutionPolicy Bypass -File poc/webgpu-virtual-mesh/scripts/build-vgm-builder.ps1",
            "poc/webgpu-virtual-mesh/vendor/tools/vgm-builder/vgm-builder.exe --input poc/webgpu-virtual-mesh/assets/campus.obj --out poc/webgpu-virtual-mesh/assets/campus.vgm --merge-disconnected",
            "python poc/webgpu-virtual-mesh/scripts/write-manifest.py",
        ],
    }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    # newline="\n": the repo policy is LF for hand-written sources, and Python's
    # text mode would otherwise emit CRLF on Windows.
    with args.out.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(manifest, indent=2) + "\n")
    print(f"[manifest] wrote {args.out}")
    print(f"  source GLB:  {manifest['source']['bytes'] / 1048576:.2f} MiB, {manifest['converted']['triangles']} tris")
    print(f"  campus.obj:  {manifest['converted']['bytes'] / 1048576:.2f} MiB")
    print(f"  campus.vgm:  {manifest['virtualized']['bytes'] / 1048576:.2f} MiB, "
          f"{manifest['virtualized']['lod_levels']} LODs, {manifest['virtualized']['total_pages']} pages")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
