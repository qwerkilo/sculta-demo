#!/usr/bin/env python3
"""Read the JSON chunk of a binary glTF (.glb) container.

``compress-glb.py`` and ``verify.py`` both need the same header/chunk rules.
Keeping the magic numbers and validation here stops the two readers drifting
apart.  ``verify-page.js`` keeps a deliberately short browser-side reader: it
runs inside the page, only needs the JSON chunk, and is documented at its use
site instead of importing Python.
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


def read_glb_json(path: Path) -> dict:
    """Return the parsed JSON document from *path* without walking the scene."""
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
    chunk_length, chunk_type = _CHUNK_HEADER.unpack_from(data, 12)
    if chunk_type != GLB_JSON_CHUNK:
        raise GlbFormatError(f"{path.name}: missing JSON chunk")
    end = _JSON_OFFSET + chunk_length
    if end > len(data):
        raise GlbFormatError(f"{path.name}: truncated JSON chunk")
    try:
        return json.loads(data[_JSON_OFFSET:end].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise GlbFormatError(f"{path.name}: invalid JSON chunk ({exc})") from exc
