#!/usr/bin/env python3
"""Export the first-person collision manifest from named GLB volumes.

The walkthrough page must not scan the campus GLB (2309 nodes / 1665
instances) at runtime, so this script reads the named node bounds once, at
build time, and writes a committed AABB list the page loads as JSON.

Only named volumes that a visitor should not walk through are exported
(ticket 02):

  building  art, teach_1..3, library, canteen (+ wing), canteen_c, clinic,
            conn_1..3, dorm_body_0..7, gym, hall_body, hall_report, shixun,
            admin, stand1..3 (+ canopy), step_first, tower_base,
            zong_seg_0..11, gatehouse_l/r
  wall      perimeter walls, the north-gate wall and fence, the side-gate
            piers and the west piers
  canopy    tree_round_*, tree_pine_*, palm_*, dorm_court_tree_* (one box per
            tree, so canopies block the visitor)

 `canteen_c` is special: instead of listing one node it unions every
 `canteen_c_*` node, so the box covers the building's window sills, mullions,
 roof vent, downpipe, entry portal and step rail, not just its wall seam
 (see PREFIX_VOLUMES).

Roads, the plaza, parking, courts, the pool, the track, benches, lamps, cars
and people are deliberately absent: they are surface detail, not volumes. Each
box is the union of the named nodes it lists, so the manifest is derived from
the model instead of hand-typed geometry; the file is deterministic (sorted,
3-decimal metres, LF) and `rebuild.py --check` compares it byte-for-byte.

Usage:
  python scripts/build-collision-manifest.py
  python scripts/build-collision-manifest.py --out walkthrough-collision.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GLB = ROOT / "gzwpc.glb"
OUT = ROOT / "walkthrough-collision.json"
CAPSULE = {"radius": 0.35, "height": 1.8}
KIND_ORDER = ("building", "wall", "canopy")

# One box per listed volume; the name is what the page reports when it blocks.
VOLUMES: list[tuple[str, str, tuple[str, ...]]] = [
    ("building", "art", ("art",)),
    ("building", "teach_1", ("teach_1",)),
    ("building", "teach_2", ("teach_2",)),
    ("building", "teach_3", ("teach_3",)),
    ("building", "library", ("library",)),
    ("building", "canteen", ("canteen",)),
    ("building", "canteen_wing", ("canteen_wing",)),
    ("building", "clinic", ("clinic",)),
    ("building", "conn_1", ("conn_1",)),
    ("building", "conn_2", ("conn_2",)),
    ("building", "conn_3", ("conn_3",)),
    ("building", "gym", ("gym",)),
    ("building", "hall", ("hall_body",)),
    ("building", "hall_report", ("hall_report",)),
    ("building", "zong_east_wing", ("zong_east_wing",)),
    ("building", "shixun", ("shixun",)),
    ("building", "admin", ("admin_body", "admin_cornice", "admin_roof", "admin_win_1", "admin_win_2", "admin_win_3")),
    ("building", "stand", ("stand1", "stand2", "stand3", "stand_canopy")),
    ("building", "step_first", ("step_first",)),
    ("building", "tower_base", ("tower_base",)),
    ("building", "gatehouse_l", ("gatehouse_l",)),
    ("building", "gatehouse_r", ("gatehouse_r",)),
    ("wall", "gate_wall", ("gate_wall",)),
    ("wall", "gate_fence_l", ("gate_fence_l",)),
    ("wall", "gate_fence_r", ("gate_fence_r",)),
    ("wall", "north_wall_w", ("north_wall_w",)),
    ("wall", "north_wall_e", ("north_wall_e",)),
    ("wall", "north_wall_ne", ("north_wall_ne",)),
    ("wall", "south_wall", ("south_wall",)),
    ("wall", "east_wall_n", ("east_wall_n",)),
    ("wall", "east_wall_s", ("east_wall_s",)),
    ("wall", "west_wall_n", ("west_wall_n",)),
    ("wall", "west_wall_s", ("west_wall_s",)),
    ("wall", "side_gate_pier_w", ("side_gate_pier_w",)),
    ("wall", "side_gate_pier_e", ("side_gate_pier_e",)),
    ("wall", "west_pier_1", ("west_pier_1",)),
    ("wall", "west_pier_2", ("west_pier_2",)),
]

# Instanced families: one box per matching node, numbered as in the GLB.
FAMILIES: list[tuple[str, str, str]] = [
    ("building", "dorm_body_{index}", r"^dorm_body_(\d+)$"),
    ("building", "zong_seg_{index}", r"^zong_seg_(\d+)$"),
    ("canopy", "tree_round_{index}", r"^tree_round_(\d+)$"),
    ("canopy", "tree_pine_{index}", r"^tree_pine_(\d+)$"),
    ("canopy", "palm_{index}", r"^palm_(\d+)$"),
    ("canopy", "dorm_court_tree_{index}", r"^dorm_court_tree_(\d+)$"),
]

# Prefix volumes: one box unioning every named node under a shared prefix, so a
# building's whole footprint is blocked including its window sills, mullions,
# roof vent, downpipe and entry portal. The trailing underscore in the prefix
# keeps sibling prefixes out (canteen_c_* is not canteen_canopy_*).
PREFIX_VOLUMES: list[tuple[str, str, str]] = [
    ("building", "canteen_c", "canteen_c_"),
]


def node_bounds(glb: Path) -> dict[str, tuple[tuple[float, float, float], tuple[float, float, float]]]:
    sys.path.insert(0, str(ROOT / "scripts"))
    from verify import inspect_glb  # imported late: verify.py is the GLB reader

    return inspect_glb(glb)["node_bounds"]


def build_manifest(glb: Path) -> dict:
    bounds = node_bounds(glb)
    boxes: list[dict] = []

    def add(kind: str, name: str, nodes: tuple[str, ...]) -> None:
        missing = [node for node in nodes if node not in bounds]
        if missing:
            raise SystemExit(f"{glb}: volume {name} names unknown nodes: {', '.join(missing)}")
        low = [min(bounds[node][0][axis] for node in nodes) for axis in range(3)]
        high = [max(bounds[node][1][axis] for node in nodes) for axis in range(3)]
        boxes.append({
            "name": name,
            "kind": kind,
            "nodes": list(nodes),
            "min": [round(value, 3) for value in low],
            "max": [round(value, 3) for value in high],
        })

    for kind, name, nodes in VOLUMES:
        add(kind, name, nodes)
    for kind, template, pattern in FAMILIES:
        regex = re.compile(pattern)
        matches = sorted(
            (int(regex.match(node).group(1)), node)
            for node in bounds
            if regex.match(node)
        )
        for index, node in matches:
            add(kind, template.format(index=index), (node,))
    for kind, name, prefix in PREFIX_VOLUMES:
        nodes = tuple(sorted(n for n in bounds if n.startswith(prefix)))
        if not nodes:
            raise SystemExit(f"{glb}: volume {name} has no nodes under prefix {prefix!r}")
        add(kind, name, nodes)

    boxes.sort(key=lambda box: (KIND_ORDER.index(box["kind"]), box["name"]))
    counts = {kind: sum(1 for box in boxes if box["kind"] == kind) for kind in KIND_ORDER}
    return {
        "version": 1,
        "units": "m",
        "source": glb.name,
        "capsule": dict(CAPSULE),
        "counts": counts,
        "boxes": boxes,
    }


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--glb", type=Path, default=GLB, help="uncompressed campus GLB")
parser.add_argument("--out", type=Path, default=OUT, help="manifest path")
args = parser.parse_args()

out = args.out if args.out.is_absolute() else Path.cwd() / args.out
out.parent.mkdir(parents=True, exist_ok=True)
manifest = build_manifest(args.glb)
out.write_bytes((json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
counts = manifest["counts"]
print(
    f"{out.name}: {len(manifest['boxes'])} boxes "
    f"({counts['building']} buildings, {counts['wall']} walls, {counts['canopy']} canopies), "
    f"{out.stat().st_size / 1024:.1f} KiB"
)
