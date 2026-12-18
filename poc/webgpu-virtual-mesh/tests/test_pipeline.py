#!/usr/bin/env python3
"""Artifact-level seams for the WebGPU virtual-mesh PoC.

The PoC's public surface is two files on disk:

* ``assets/campus.obj`` - the Wavefront conversion of ``gzwpc.glb`` that the
  upstream ``vgm-builder`` ingests (it understands only ``v``/``f``).
* ``assets/campus.vgm`` - the builder's virtualized output that the PoC page
  streams over HTTP Range.

Both are regenerable build artifacts and are gitignored, so every test here
skips when the artifact is absent. The expected triangle count and world bounds
come from an independent oracle: the glTF JSON chunk plus its accessors, walked
here without any mesh library. The converter under test walks the BIN chunk's
index/position buffers instead, so agreement means the conversion is right
rather than self-consistent.

Run from the repo root::

    python -m unittest discover -s poc/webgpu-virtual-mesh/tests -t poc/webgpu-virtual-mesh
"""
from __future__ import annotations

import json
import struct
import sys
import unittest
from pathlib import Path

POC = Path(__file__).resolve().parents[1]
REPO = POC.parents[1]
sys.path.insert(0, str(REPO / "scripts"))

from glb_json import read_glb  # noqa: E402  (repo-owned GLB container reader)

GLB = REPO / "gzwpc.glb"
OBJ = POC / "assets" / "campus.obj"
VGM = POC / "assets" / "campus.vgm"

# The campus is ~300 x 480 m on the plan; the glTF frame is Y-up metres.
CAMPUS_HALF_EXTENT_XZ = (150.0, 240.0)

_IDENTITY = (
    1.0, 0.0, 0.0, 0.0,
    0.0, 1.0, 0.0, 0.0,
    0.0, 0.0, 1.0, 0.0,
    0.0, 0.0, 0.0, 1.0,
)


def _matmul(a, b):
    """Column-major 4x4 product (glTF matrices are column-major)."""
    out = [0.0] * 16
    for col in range(4):
        for row in range(4):
            out[col * 4 + row] = sum(a[k * 4 + row] * b[col * 4 + k] for k in range(4))
    return tuple(out)


def _local_matrix(node):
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


def _transform_point(m, p):
    x, y, z = p
    return (
        m[0] * x + m[4] * y + m[8] * z + m[12],
        m[1] * x + m[5] * y + m[9] * z + m[13],
        m[2] * x + m[6] * y + m[10] * z + m[14],
    )


def glb_expectations(path=GLB):
    """Instance-weighted triangle count and world bounds, straight from the glTF JSON."""
    doc, _ = read_glb(path)
    nodes = doc.get("nodes", [])
    meshes = doc.get("meshes", [])
    accessors = doc.get("accessors", [])

    parent = {}
    for index, node in enumerate(nodes):
        for child in node.get("children", ()):
            parent[child] = index

    world = {}

    def world_matrix(index):
        if index in world:
            return world[index]
        local = _local_matrix(nodes[index])
        up = parent.get(index)
        value = local if up is None else _matmul(world_matrix(up), local)
        world[index] = value
        return value

    triangles = 0
    lo = [float("inf")] * 3
    hi = [float("-inf")] * 3
    parts = 0
    for index, node in enumerate(nodes):
        mesh_index = node.get("mesh")
        if mesh_index is None:
            continue
        parts += 1
        matrix = world_matrix(index)
        for primitive in meshes[mesh_index].get("primitives", ()):
            if "indices" in primitive:
                triangles += accessors[primitive["indices"]]["count"] // 3
            position = accessors[primitive["attributes"]["POSITION"]]
            amin = position.get("min")
            amax = position.get("max")
            if not amin or not amax:
                continue
            for xi in (amin[0], amax[0]):
                for yi in (amin[1], amax[1]):
                    for zi in (amin[2], amax[2]):
                        p = _transform_point(matrix, (xi, yi, zi))
                        for axis in range(3):
                            lo[axis] = min(lo[axis], p[axis])
                            hi[axis] = max(hi[axis], p[axis])
    return {"triangles": triangles, "parts": parts, "min": lo, "max": hi}


def obj_stats(path=OBJ):
    """Triangle count and world bounds read back from the emitted OBJ text."""
    triangles = 0
    lo = [float("inf")] * 3
    hi = [float("-inf")] * 3
    vertices = 0
    with path.open("r", encoding="ascii") as handle:
        for line in handle:
            if line.startswith("v "):
                vertices += 1
                _, xs, ys, zs = line.split()[:4]
                for axis, value in enumerate((float(xs), float(ys), float(zs))):
                    lo[axis] = min(lo[axis], value)
                    hi[axis] = max(hi[axis], value)
            elif line.startswith("f "):
                triangles += len(line.split()) - 3
    return {"triangles": triangles, "vertices": vertices, "min": lo, "max": hi}


def vgm_header(path=VGM):
    """Read the 128-byte VGM3 FileHeader (see upstream tools/vgm-builder/vgm_format.hpp)."""
    with path.open("rb") as handle:
        raw = handle.read(128)
    magic, version, flags, total_clusters = struct.unpack_from("<4I", raw, 0)
    total_pages, root_pages, max_lod, source_tris = struct.unpack_from("<4I", raw, 16)
    source_verts, dag_tris, max_page_bytes, total_groups = struct.unpack_from("<4I", raw, 32)
    aabb_min = struct.unpack_from("<4f", raw, 48)
    aabb_max = struct.unpack_from("<4f", raw, 64)
    return {
        "magic": magic,
        "version": version,
        "flags": flags,
        "total_clusters": total_clusters,
        "total_pages": total_pages,
        "root_pages": root_pages,
        "max_lod": max_lod,
        "source_triangles": source_tris,
        "source_vertices": source_verts,
        "dag_triangles": dag_tris,
        "max_page_bytes": max_page_bytes,
        "total_groups": total_groups,
        "min": aabb_min[:3],
        "max": aabb_max[:3],
    }


class GlbToObjTest(unittest.TestCase):
    """The OBJ the builder ingests must describe the same campus as the GLB."""

    @classmethod
    def setUpClass(cls):
        if not OBJ.exists():
            raise unittest.SkipTest(f"{OBJ.name} not built (run scripts/glb-to-obj.py)")
        cls.expected = glb_expectations()
        cls.actual = obj_stats()

    def test_triangle_count_matches_gltf_instance_weighting(self):
        self.assertEqual(self.actual["triangles"], self.expected["triangles"])

    def test_world_bounds_match_gltf_node_transforms(self):
        for axis, name in enumerate("xyz"):
            # The GLB oracle bounds a transformed AABB (a superset), so the OBJ
            # must sit inside it, and must not be much smaller than it either.
            self.assertGreaterEqual(self.actual["min"][axis], self.expected["min"][axis] - 0.05, name)
            self.assertLessEqual(self.actual["max"][axis], self.expected["max"][axis] + 0.05, name)
            self.assertLess(
                (self.expected["max"][axis] - self.expected["min"][axis])
                - (self.actual["max"][axis] - self.actual["min"][axis]),
                2.0,
                f"{name} extent shrank too much",
            )

    def test_bounds_describe_the_real_campus(self):
        span_x = self.actual["max"][0] - self.actual["min"][0]
        span_z = self.actual["max"][2] - self.actual["min"][2]
        self.assertAlmostEqual(span_x, CAMPUS_HALF_EXTENT_XZ[0] * 2, delta=6.0)
        self.assertAlmostEqual(span_z, CAMPUS_HALF_EXTENT_XZ[1] * 2, delta=10.0)

    def test_every_face_is_a_triangle(self):
        with OBJ.open("r", encoding="ascii") as handle:
            for line in handle:
                if line.startswith("f "):
                    self.assertEqual(len(line.split()) - 1, 3, line)


class VgmHeaderTest(unittest.TestCase):
    """The builder output must carry the campus and the VGM3 header contract."""

    @classmethod
    def setUpClass(cls):
        if not VGM.exists():
            raise unittest.SkipTest(f"{VGM.name} not built (run scripts/build-vgm.sh/.ps1)")
        cls.header = vgm_header()
        cls.expected = glb_expectations()

    def test_magic_and_version(self):
        self.assertEqual(self.header["magic"], 0x334D4756)  # "VGM3"
        self.assertEqual(self.header["version"], 3)

    def test_source_triangle_count_matches_the_glb(self):
        self.assertEqual(self.header["source_triangles"], self.expected["triangles"])

    def test_aabb_covers_the_glb(self):
        for axis in range(3):
            self.assertLessEqual(self.header["min"][axis], self.expected["min"][axis] + 0.5)
            self.assertGreaterEqual(self.header["max"][axis], self.expected["max"][axis] - 0.5)

    def test_dag_has_lods_and_pages(self):
        self.assertGreater(self.header["max_lod"], 0)
        self.assertGreater(self.header["total_pages"], 0)
        self.assertGreaterEqual(self.header["dag_triangles"], self.header["source_triangles"])


if __name__ == "__main__":
    unittest.main()
