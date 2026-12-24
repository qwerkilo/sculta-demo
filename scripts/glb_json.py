#!/usr/bin/env python3
"""Read and write the JSON/BIN chunks of a binary glTF (.glb) container.

``texture-glb.py``, ``compress-glb.py`` and ``verify.py`` all need the same
header/chunk rules. Keeping the magic numbers and validation here stops the
readers/writers drifting apart.  ``verify-page.js`` keeps a deliberately short
browser-side reader: it runs inside the page, only needs the JSON chunk, and is
documented at its use site instead of importing Python.
"""
from __future__ import annotations

import json
import struct
from pathlib import Path

GLB_MAGIC = 0x46546C67  # "glTF"
GLB_JSON_CHUNK = 0x4E4F534A  # "JSON"
GLB_BIN_CHUNK = 0x004E4942  # "BIN\0"

_HEADER = struct.Struct("<III")
_CHUNK_HEADER = struct.Struct("<II")
_JSON_OFFSET = 20  # 12-byte file header + 8-byte chunk header


class GlbFormatError(ValueError):
    """The file is not a glTF 2.0 GLB with a readable JSON chunk."""


def read_glb(path: Path) -> tuple[dict, bytes]:
    """Return ``(json_document, bin_chunk)`` from *path*.

    The full chunk table is validated here (JSON first, an optional BIN second)
    so callers never re-implement the magic/chunk walk.  A file without a BIN
    chunk returns ``b""``.
    """
    data = path.read_bytes()
    if len(data) < _JSON_OFFSET:
        raise GlbFormatError(f"{path.name}: file too small for a GLB header")
    magic, version, declared_length = _HEADER.unpack_from(data, 0)
    if magic != GLB_MAGIC:
        raise GlbFormatError(f"{path.name}: bad GLB magic 0x{magic:08x}")
    if version != 2:
        raise GlbFormatError(f"{path.name}: unsupported glTF version {version}")
    if declared_length != len(data):
        raise GlbFormatError(
            f"{path.name}: header length {declared_length} != file size {len(data)}"
        )

    chunks: list[tuple[int, int, int]] = []
    offset = 12
    while offset < len(data):
        if offset + 8 > len(data):
            raise GlbFormatError(f"{path.name}: truncated chunk header")
        chunk_length, chunk_type = _CHUNK_HEADER.unpack_from(data, offset)
        offset += 8
        end = offset + chunk_length
        if end > len(data):
            raise GlbFormatError(f"{path.name}: truncated chunk body")
        chunks.append((chunk_type, offset, end))
        offset = end
    if not chunks or chunks[0][0] != GLB_JSON_CHUNK:
        raise GlbFormatError(f"{path.name}: missing JSON chunk")
    if len(chunks) > 1 and chunks[1][0] != GLB_BIN_CHUNK:
        raise GlbFormatError(f"{path.name}: unexpected second chunk type")
    if len(chunks) > 2:
        raise GlbFormatError(f"{path.name}: unexpected extra chunk")

    _, json_start, json_end = chunks[0]
    try:
        doc = json.loads(data[json_start:json_end].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise GlbFormatError(f"{path.name}: invalid JSON chunk ({exc})") from exc
    blob = b""
    if len(chunks) == 2:
        _, bin_start, bin_end = chunks[1]
        blob = data[bin_start:bin_end]
    return doc, blob


def read_glb_json(path: Path) -> dict:
    """Return the parsed JSON document from *path* without walking the scene."""
    return read_glb(path)[0]


SCULTA_EXTRA_KEYS = ("sculta", "sculta_surfaces", "sculta_tri_surfaces", "quad_tris")


def strip_sculta_extras(doc: dict) -> int:
    """Remove sculta provenance ``extras`` from a parsed GLB JSON document.

    sculta 0.5.0 embeds per-mesh surface descriptors (``sculta_surfaces``),
    per-primitive triangle provenance (``sculta_tri_surfaces``/``quad_tris``)
    and per-node transform hints (``sculta``) as glTF ``extras``. three.js
    ignores ``extras`` and no repo script reads them, but they are ~2.7 MB of
    JSON that survives meshopt compression (the JSON chunk is not compressed),
    so the delivery GLBs drop them. The source ``.sculta`` DSL keeps everything;
    this only shapes the exported render artifact.

    Mutates *doc* in place and returns the number of ``extras`` entries removed.
    """
    removed = 0

    def _clean(holder: dict) -> None:
        nonlocal removed
        ex = holder.get("extras")
        if not isinstance(ex, dict):
            return
        before = len(ex)
        for key in list(ex):
            if key in SCULTA_EXTRA_KEYS or key.startswith("sculta"):
                del ex[key]
                removed += 1
        if not ex:
            del holder["extras"]

    for mesh in doc.get("meshes", []):
        _clean(mesh)
        for prim in mesh.get("primitives", []):
            _clean(prim)
    for node in doc.get("nodes", []):
        _clean(node)
    for accessor in doc.get("accessors", []):
        _clean(accessor)
    return removed


def write_glb(path: Path, doc: dict, blob: bytes = b"") -> None:
    """Write a deterministic glTF 2.0 GLB with a JSON chunk and optional BIN."""
    json_bytes = json.dumps(doc, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    json_bytes += b" " * ((-len(json_bytes)) % 4)
    bin_padded = blob + b"\0" * ((-len(blob)) % 4)
    total = 12 + 8 + len(json_bytes) + (8 + len(bin_padded) if bin_padded else 0)
    out = _HEADER.pack(GLB_MAGIC, 2, total)
    out += _CHUNK_HEADER.pack(len(json_bytes), GLB_JSON_CHUNK) + json_bytes
    if bin_padded:
        out += _CHUNK_HEADER.pack(len(bin_padded), GLB_BIN_CHUNK) + bin_padded
    path.write_bytes(out)
