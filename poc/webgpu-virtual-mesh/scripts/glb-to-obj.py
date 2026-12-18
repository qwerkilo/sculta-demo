#!/usr/bin/env python3
"""Convert a campus GLB into the Wavefront OBJ that ``vgm-builder`` accepts.

Why this exists: upstream ``ericflo/webgpu-virtual-mesh`` ingests only
``.obj`` and ``.vmesh2`` (``tools/vgm-builder/main.cpp``), and its OBJ loader
reads just ``v`` and ``f`` lines - no normals, no UVs, no materials
(``tools/vgm-builder/mesh_gen.hpp``, ``loadObjMesh``). So the conversion is:

* expand the glTF node graph into world space (every instance of every mesh),
* emit flat-shaded triangles in metres, one ``g`` group per glTF node,
* let the builder derive normals and cavity itself.

The output is a throwaway build artifact: it is large, it is gitignored, and it
only needs to be regenerated when ``gzwpc.glb`` changes.

Usage (from the repo root)::

    python poc/webgpu-virtual-mesh/scripts/glb-to-obj.py
    python poc/webgpu-virtual-mesh/scripts/glb-to-obj.py --input gzwpc.glb --output /tmp/campus.obj
"""
from __future__ import annotations

import argparse
import array
import struct
import sys
import time
from pathlib import Path

POC = Path(__file__).resolve().parents[1]
REPO = POC.parents[1]
sys.path.insert(0, str(REPO / "scripts"))

from glb_json import read_glb  # noqa: E402  (repo-owned GLB container reader)

DEFAULT_INPUT = REPO / "gzwpc.glb"
DEFAULT_OUTPUT = POC / "assets" / "campus.obj"

_COMPONENTS = {
    5120: ("b", 1),  # BYTE
    5121: ("B", 1),  # UNSIGNED_BYTE
    5122: ("h", 2),  # SHORT
    5123: ("H", 2),  # UNSIGNED_SHORT
    5125: ("I", 4),  # UNSIGNED_INT
    5126: ("f", 4),  # FLOAT
}
_ELEMENTS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
_MODES_TRIANGLES = 4
_IDENTITY = (1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0)


class ConversionError(RuntimeError):
    """The GLB cannot be expressed as a single static OBJ."""


def _local_matrix(node):
    """glTF node -> column-major 4x4 (matrix, or TRS composed per spec)."""
    if "matrix" in node:
        return tuple(float(v) for v in node["matrix"])
    tx, ty, tz = node.get("translation", (0.0, 0.0, 0.0))
    qx, qy, qz, qw = node.get("rotation", (0.0, 0.0, 0.0, 1.0))
    sx, sy, sz = node.get("scale", (1.0, 1.0, 1.0))
    xx, yy, zz = qx * qx, qy * qy, qz * qz
    xy, xz, yz = qx * qy, qx * qz, qy * qz
    wx, wy, wz = qw * qx, qw * qy, qw * qz
    return (
        (1 - 2 * (yy + zz)) * sx, (2 * (xy + wz)) * sx, (2 * (xz - wy)) * sx, 0.0,
        (2 * (xy - wz)) * sy, (1 - 2 * (xx + zz)) * sy, (2 * (yz + wx)) * sy, 0.0,
        (2 * (xz + wy)) * sz, (2 * (yz - wx)) * sz, (1 - 2 * (xx + yy)) * sz, 0.0,
        tx, ty, tz, 1.0,
    )


def _matmul(a, b):
    out = [0.0] * 16
    for col in range(4):
        for row in range(4):
            out[col * 4 + row] = sum(a[k * 4 + row] * b[col * 4 + k] for k in range(4))
    return tuple(out)


def _world_matrices(doc):
    nodes = doc.get("nodes", [])
    parent = {}
    for index, node in enumerate(nodes):
        for child in node.get("children", ()):
            parent[child] = index
    cache = {}

    def world(index):
        if index not in cache:
            local = _local_matrix(nodes[index])
            up = parent.get(index)
            cache[index] = local if up is None else _matmul(world(up), local)
        return cache[index]

    return world


def _read_accessor(doc, blob, index):
    """Return (typed array of scalars/vectors, component count) for an accessor."""
    accessor = doc["accessors"][index]
    component_type = accessor["componentType"]
    if component_type not in _COMPONENTS:
        raise ConversionError(f"unsupported componentType {component_type} on accessor {index}")
    code, size = _COMPONENTS[component_type]
    count = accessor["count"]
    width = _ELEMENTS[accessor["type"]]
    if "sparse" in accessor:
        raise ConversionError(f"sparse accessor {index} is not supported")
    view = doc["bufferViews"][accessor["bufferView"]]
    base = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    stride = view.get("byteStride") or width * size
    scalar_stride = stride // size
    unpacker = struct.Struct("<" + code * scalar_stride)
    if stride == width * size:
        values = array.array(code)
        values.frombytes(blob[base:base + count * width * size])
        if sys.byteorder != "little":
            values.byteswap()
        return values, width
    # Interleaved: walk the stride explicitly.
    out = array.array(code)
    for item in range(count):
        chunk = unpacker.unpack_from(blob, base + item * stride)
        out.extend(chunk[:width])
    if sys.byteorder != "little":
        out.byteswap()
    return out, width


def convert(input_path: Path = DEFAULT_INPUT, output_path: Path = DEFAULT_OUTPUT) -> dict:
    """Write *output_path* and return statistics about what was written."""
    started = time.perf_counter()
    doc, blob = read_glb(input_path)
    if not blob:
        raise ConversionError(f"{input_path.name}: no BIN chunk, nothing to convert")
    nodes = doc.get("nodes", [])
    meshes = doc.get("meshes", [])
    world = _world_matrices(doc)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    triangles = 0
    vertices = 0
    parts = 0
    skipped = 0
    lo = [float("inf")] * 3
    hi = [float("-inf")] * 3

    with output_path.open("w", encoding="ascii", newline="\n") as handle:
        handle.write(f"# campus.obj - generated from {input_path.name} by poc/webgpu-virtual-mesh/scripts/glb-to-obj.py\n")
        handle.write("# World-space metres, Y-up, flat triangles only (vgm-builder derives normals).\n")
        for node_index, node in enumerate(nodes):
            mesh_index = node.get("mesh")
            if mesh_index is None:
                continue
            matrix = world(node_index)
            m0, m1, m2 = matrix[0], matrix[1], matrix[2]
            m4, m5, m6 = matrix[4], matrix[5], matrix[6]
            m8, m9, m10 = matrix[8], matrix[9], matrix[10]
            m12, m13, m14 = matrix[12], matrix[13], matrix[14]
            name = node.get("name") or f"node_{node_index}"
            handle.write(f"g {name}\n")
            parts += 1
            for primitive in meshes[mesh_index].get("primitives", ()):
                mode = primitive.get("mode", _MODES_TRIANGLES)
                if mode != _MODES_TRIANGLES:
                    skipped += 1
                    continue
                if "indices" not in primitive:
                    raise ConversionError(f"primitive of node {name} has no index buffer")
                positions, width = _read_accessor(doc, blob, primitive["attributes"]["POSITION"])
                if width != 3:
                    raise ConversionError("POSITION accessor is not VEC3")
                indices, _ = _read_accessor(doc, blob, primitive["indices"])
                if len(indices) % 3:
                    raise ConversionError(f"index count {len(indices)} is not a multiple of 3")

                vertex_count = len(positions) // 3
                chunk = []
                for vertex in range(vertex_count):
                    x = positions[vertex * 3]
                    y = positions[vertex * 3 + 1]
                    z = positions[vertex * 3 + 2]
                    wx = m0 * x + m4 * y + m8 * z + m12
                    wy = m1 * x + m5 * y + m9 * z + m13
                    wz = m2 * x + m6 * y + m10 * z + m14
                    chunk.append(f"v {wx:.4f} {wy:.4f} {wz:.4f}\n")
                    if wx < lo[0]:
                        lo[0] = wx
                    if wy < lo[1]:
                        lo[1] = wy
                    if wz < lo[2]:
                        lo[2] = wz
                    if wx > hi[0]:
                        hi[0] = wx
                    if wy > hi[1]:
                        hi[1] = wy
                    if wz > hi[2]:
                        hi[2] = wz
                handle.write("".join(chunk))
                base = vertices
                for corner in range(0, len(indices), 3):
                    handle.write(
                        f"f {base + indices[corner] + 1} {base + indices[corner + 1] + 1} "
                        f"{base + indices[corner + 2] + 1}\n"
                    )
                vertices += vertex_count
                triangles += len(indices) // 3

    elapsed = time.perf_counter() - started
    return {
        "input": input_path,
        "output": output_path,
        "parts": parts,
        "vertices": vertices,
        "triangles": triangles,
        "skipped_primitives": skipped,
        "min": lo,
        "max": hi,
        "bytes": output_path.stat().st_size,
        "seconds": elapsed,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="source GLB (default: gzwpc.glb)")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="target OBJ (default: poc assets/campus.obj)")
    args = parser.parse_args(argv)
    try:
        stats = convert(args.input, args.output)
    except ConversionError as error:
        print(f"[glb-to-obj] ERROR: {error}", file=sys.stderr)
        return 1
    print(f"[glb-to-obj] {stats['input'].name} -> {stats['output'].name}")
    print(f"  parts:     {stats['parts']}")
    print(f"  vertices:  {stats['vertices']}")
    print(f"  triangles: {stats['triangles']}")
    if stats["skipped_primitives"]:
        print(f"  skipped:   {stats['skipped_primitives']} non-triangle primitives")
    print("  bounds:    min ({0[0]:.2f}, {0[1]:.2f}, {0[2]:.2f})  max ({1[0]:.2f}, {1[1]:.2f}, {1[2]:.2f})".format(
        stats["min"], stats["max"]))
    print(f"  file:      {stats['bytes'] / 1048576:.2f} MiB in {stats['seconds']:.2f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
