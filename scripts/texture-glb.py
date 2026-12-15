#!/usr/bin/env python3
"""Attach deterministic procedural textures to a sculta-exported GLB.

sculta 0.4.6 evaluates geometry and solid materials only; it has no bitmap
material op.  This post-process keeps sculta as the sole geometry source and
adds the material layer promised by ADR 0006:

* generated tileable patterns are embedded as PNG images (no research photo
  crops, no external material library);
* every primitive whose material has a pattern gets a box-projected
  TEXCOORD_0 accessor (metres -> UV, scale per material);
* CJK signs use RGBA transparent textures and full-panel UVs;
* geometry, node/mesh names and existing base colours are preserved.

Usage:
  python3 scripts/texture-glb.py --input gzwpc.glb --output gzwpc.glb
  python3 scripts/texture-glb.py --input gzwpc.glb          # in place
"""
from __future__ import annotations

import argparse
import io
import json
import math
import os
import random
import struct
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent

GLB_MAGIC = 0x46546C67
CHUNK_JSON = 0x4E4F534A
CHUNK_BIN = 0x004E4942
FLOAT = 5126
ARRAY_BUFFER = 34962

# material name -> (pattern key, metres per texture repeat)
TILE_MATERIALS = {
    "wall_white": 2.2,
    "tile": 1.8,
    "dorm_wall": 2.2,
    "hall_white": 2.2,
    "stone_white": 2.0,
}
PANEL_MATERIALS = {
    "concrete": 2.6,
    "wall_gray": 2.6,
    "wall_seam": 1.2,
    "stone_grey": 2.4,
    "planter": 1.8,
    "black_stone": 1.4,
    "terrazzo": 1.4,
}
PAINT_MATERIALS = {
    "white": 2.4,
    "orange": 2.4,
    "rib_orange": 2.4,
    "terra": 2.4,
    "brick_red": 2.2,
    "tower_red": 2.2,
    "tower_blue": 2.2,
    "tower_green": 2.2,
    "tower_yellow": 2.2,
    "dorm_red": 2.2,
    "maroon": 2.2,
    "red": 2.2,
    "flower": 1.6,
    "flower_bed": 1.6,
    "court_green": 3.0,
    "court_red": 3.0,
    "court_pink": 3.0,
    "track": 2.2,
    "cream": 2.4,
    "gold": 1.4,
    "gold_dark": 1.4,
}
ROOF_MATERIALS = {
    "roof": 2.4,
    "roof_rib": 2.4,
    "roof_circle": 1.6,
    "metal": 1.6,
    "steel": 1.6,
    "louver": 1.4,
    "win_frame": 1.6,
    "ac": 1.4,
    "rail": 1.2,
    "tank": 1.4,
    "tank_base": 1.4,
    "tank_cap": 1.4,
    "arm": 1.2,
    "strip": 1.6,
    "solar": 1.2,
}
PAVING_MATERIALS = {
    "plaza": 2.6,
    "deck": 2.4,
    "inlay": 1.6,
    "base": 3.0,
    "line": 1.4,
}
ASPHALT_MATERIALS = {
    "road": 4.0,
}
GROUND_MATERIALS = {
    "lawn": 3.2,
    "field": 3.2,
    "hedge": 1.4,
    "tree": 1.4,
    "pine": 1.4,
    "palm": 1.4,
    "lily": 0.8,
}
WATER_MATERIALS = {
    "water": 2.4,
    "pond_water": 2.4,
}
# sculta shares a handful of canonical box/cylinder meshes across nodes with
# different node scales, so one UV accessor cannot encode world metres.  Use
# the canonical mesh's local units instead: most template boxes span ~20 local
# units, and each texture already holds several visual repeats.  This keeps the
# pattern density plausible on both 60 m walls and 0.5 m trim.
UV_DIVISOR = {
    "tile": 1.7,
    "panel": 2.5,
    "paint": 4.0,
    "roof": 5.0,
    "paving": 2.5,
    "asphalt": 3.3,
    "ground": 3.3,
    "water": 8.0,
}

PATTERN_FOR = {}
for _pattern, _table in (
    ("tile", TILE_MATERIALS),
    ("panel", PANEL_MATERIALS),
    ("paint", PAINT_MATERIALS),
    ("roof", ROOF_MATERIALS),
    ("paving", PAVING_MATERIALS),
    ("asphalt", ASPHALT_MATERIALS),
    ("ground", GROUND_MATERIALS),
    ("water", WATER_MATERIALS),
):
    for _name in _table:
        PATTERN_FOR[_name] = _pattern

SIGNS = {
    "sign_gate_cn": ("广东女子职业技术学院", "horizontal", (1600, 144), 108, 20),
    "sign_zong_left_cn": ("自尊自信", "horizontal", (800, 144), 108, 26),
    "sign_zong_right_cn": ("自立自强", "horizontal", (800, 144), 108, 26),
    "sign_library_vertical": ("图书馆", "vertical", (256, 1024), 138, 36),
    "sign_gym_cn": ("体育馆", "horizontal", (640, 160), 120, 24),
    "sign_training_vertical": ("培训中心", "vertical", (224, 1024), 200, 38),
    "sign_activity_vertical": ("学生活动中心", "vertical", (224, 1024), 168, 22),
}
SIGN_MATERIALS = set(SIGNS)

FONT_CANDIDATES = (
    os.environ.get("SHOWCASE_FONT"),
    r"C:\Windows\Fonts\simsun.ttc",
    r"C:\Windows\Fonts\simkai.ttf",
    r"C:\Windows\Fonts\msyh.ttc",
    "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
)

SIGN_RED = (172, 34, 28, 255)
SIGN_COLORS = {
    "sign_library_vertical": (46, 42, 36, 255),  # dark bronze per 2010 photo
    "sign_training_vertical": (191, 143, 36, 255),  # gold CJK per 2010 photos
}


def _font_path(explicit: str | None = None) -> str:
    candidates = ((explicit,) if explicit else ()) + FONT_CANDIDATES
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return candidate
    raise SystemExit(
        "texture-glb: no CJK font for sign textures; set SHOWCASE_FONT to a .ttf/.ttc"
    )


def _noise_layer(size: int, cells: int, seed: int) -> Image.Image:
    rng = random.Random(seed)
    small = Image.new("L", (cells, cells))
    small.putdata([rng.randrange(0, 256) for _ in range(cells * cells)])
    return small.resize((size, size), Image.BICUBIC)


def _blend_noise(base: Image.Image, seed: int, strength: int, cells: int = 48) -> Image.Image:
    size = base.size[0]
    noise = _noise_layer(size, cells, seed)
    # noise 0..255 -> +-strength around 0
    delta = Image.eval(noise, lambda v: 128 + (v - 128) * strength // 128)
    return ImageChops.add(base, delta, 1.0, -128)


def _png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def make_tile(size: int = 1024) -> bytes:
    cells = 8
    step = size // cells
    base = Image.new("L", (size, size), 252)
    draw = ImageDraw.Draw(base)
    rng = random.Random(11)
    for gy in range(cells):
        for gx in range(cells):
            shade = 248 + rng.randrange(0, 7)
            x0, y0 = gx * step, gy * step
            draw.rectangle([x0, y0, x0 + step - 1, y0 + step - 1], fill=shade)
            draw.line([x0, y0, x0 + step - 1, y0], fill=255, width=2)
            draw.line([x0, y0, x0, y0 + step - 1], fill=255, width=2)
    for i in range(cells + 1):
        p = min(i * step, size - 1)
        draw.line([p, 0, p, size], fill=214, width=3)
        draw.line([0, p, size, p], fill=214, width=3)
        if p + 3 < size:
            draw.line([p + 2, 0, p + 2, size], fill=240, width=1)
            draw.line([0, p + 2, size, p + 2], fill=240, width=1)
    base = _blend_noise(base, seed=21, strength=7, cells=64)
    return _png_bytes(base.convert("RGB"))


def make_panel(size: int = 512) -> bytes:
    base = Image.new("L", (size, size), 250)
    draw = ImageDraw.Draw(base)
    for i in range(4):
        y = i * (size // 4)
        draw.line([0, y, size, y], fill=228, width=2)
        draw.line([0, y + 3, size, y + 3], fill=252, width=1)
    for i in range(4):
        x = i * (size // 4)
        draw.line([x, 0, x, size], fill=236, width=1)
    base = _blend_noise(base, seed=31, strength=18, cells=32)
    base = _blend_noise(base, seed=32, strength=8, cells=128)
    return _png_bytes(base.convert("RGB"))


def make_paint(size: int = 512) -> bytes:
    base = Image.new("L", (size, size), 252)
    base = _blend_noise(base, seed=41, strength=10, cells=24)
    base = _blend_noise(base, seed=42, strength=5, cells=96)
    return _png_bytes(base.convert("RGB"))


def make_roof(size: int = 512) -> bytes:
    base = Image.new("L", (size, size), 250)
    draw = ImageDraw.Draw(base)
    step = 128
    for i in range(size // step + 1):
        x = i * step
        draw.line([x, 0, x, size], fill=214, width=3)
        draw.line([min(x + 3, size - 1), 0, min(x + 3, size - 1), size], fill=253, width=2)
        draw.line([min(x + 18, size - 1), 0, min(x + 18, size - 1), size], fill=238, width=2)
    base = _blend_noise(base, seed=51, strength=14, cells=40)
    return _png_bytes(base.convert("RGB"))


def make_paving(size: int = 512) -> bytes:
    base = Image.new("L", (size, size), 248)
    draw = ImageDraw.Draw(base)
    step = 128
    rng = random.Random(61)
    for gy in range(size // step):
        for gx in range(size // step):
            shade = 240 + rng.randrange(0, 11)
            draw.rectangle([gx * step, gy * step, (gx + 1) * step - 1, (gy + 1) * step - 1], fill=shade)
    for i in range(size // step + 1):
        p = min(i * step, size - 1)
        draw.line([p, 0, p, size], fill=204, width=3)
        draw.line([0, p, size, p], fill=204, width=3)
    base = _blend_noise(base, seed=62, strength=16, cells=48)
    return _png_bytes(base.convert("RGB"))


def make_asphalt(size: int = 512) -> bytes:
    base = Image.new("L", (size, size), 244)
    base = _blend_noise(base, seed=71, strength=26, cells=128)
    base = _blend_noise(base, seed=72, strength=16, cells=48)
    return _png_bytes(base.convert("RGB"))


def make_ground(size: int = 512) -> bytes:
    base = Image.new("L", (size, size), 250)
    base = _blend_noise(base, seed=81, strength=34, cells=32)
    base = ImageChops.multiply(base, _blend_noise(base, seed=82, strength=18, cells=128))
    return _png_bytes(base.point(lambda v: min(255, 170 + v * 85 // 255)).convert("RGB"))


def make_water(size: int = 512) -> bytes:
    base = Image.new("L", (size, size), 250)
    draw = ImageDraw.Draw(base)
    for y in range(0, size, 16):
        shade = 236 if (y // 16) % 2 == 0 else 254
        draw.line([0, y, size, y], fill=shade, width=2)
    base = _blend_noise(base, seed=91, strength=22, cells=24)
    return _png_bytes(base.convert("RGB"))


PATTERN_BUILDERS = {
    "tile": make_tile,
    "panel": make_panel,
    "paint": make_paint,
    "roof": make_roof,
    "paving": make_paving,
    "asphalt": make_asphalt,
    "ground": make_ground,
    "water": make_water,
}


def make_sign(text: str, mode: str, size: tuple[int, int], font_size: int,
              tracking: int, font_path: str, color: tuple[int, int, int, int]) -> bytes:
    w, h = size
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype(font_path, font_size)
    if mode == "vertical":
        boxes = []
        for ch in text:
            bb = draw.textbbox((0, 0), ch, font=font)
            boxes.append((ch, bb, bb[2] - bb[0], bb[3] - bb[1]))
        total_h = sum(item[3] for item in boxes) + tracking * (len(boxes) - 1)
        y = (h - total_h) / 2
        for ch, bb, cw, chh in boxes:
            x = (w - cw) / 2 - bb[0]
            draw.text((x, y - bb[1]), ch, font=font, fill=color)
            y += chh + tracking
    else:
        widths = [font.getlength(ch) for ch in text]
        total_w = sum(widths) + tracking * (len(widths) - 1)
        # Shrink if text overflows the padded width.
        max_w = w - 48
        if total_w > max_w:
            factor = max_w / total_w
            font = ImageFont.truetype(font_path, max(12, int(font_size * factor)))
            widths = [font.getlength(ch) for ch in text]
            total_w = sum(widths) + tracking * factor * (len(widths) - 1)
            tracking = int(tracking * factor)
        x = (w - total_w) / 2
        bb0 = draw.textbbox((0, 0), "国", font=font)
        text_h = bb0[3] - bb0[1]
        y = (h - text_h) / 2 - bb0[1]
        for ch, cw in zip(text, widths):
            draw.text((x, y), ch, font=font, fill=color)
            x += cw + tracking
    # Convert straight RGBA to premultiplied? glTF expects straight alpha; PIL is straight.
    return _png_bytes(img)


def read_glb(path: Path) -> tuple[dict, bytes]:
    data = path.read_bytes()
    magic, version, total = struct.unpack_from("<III", data, 0)
    if magic != GLB_MAGIC or version != 2 or total > len(data):
        raise SystemExit(f"texture-glb: not a GLB 2.0 file: {path}")
    off = 12
    js = None
    blob = b""
    while off + 8 <= total:
        clen, ctype = struct.unpack_from("<II", data, off)
        payload = data[off + 8:off + 8 + clen]
        if ctype == CHUNK_JSON:
            js = json.loads(payload.decode("utf-8"))
        elif ctype == CHUNK_BIN:
            blob = payload
        off += 8 + clen
    if js is None:
        raise SystemExit(f"texture-glb: missing JSON chunk in {path}")
    return js, blob


def write_glb(path: Path, js: dict, blob: bytes) -> None:
    js_bytes = json.dumps(js, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    js_pad = (-len(js_bytes)) % 4
    js_bytes += b" " * js_pad
    bin_pad = (-len(blob)) % 4
    blob_padded = blob + b"\0" * bin_pad
    total = 12 + 8 + len(js_bytes) + 8 + len(blob_padded)
    out = struct.pack("<III", GLB_MAGIC, 2, total)
    out += struct.pack("<II", len(js_bytes), CHUNK_JSON) + js_bytes
    out += struct.pack("<II", len(blob_padded), CHUNK_BIN) + blob_padded
    path.write_bytes(out)


def read_accessor_vec3(js: dict, blob: bytes, idx: int) -> tuple[list[tuple[float, float, float]], int, int]:
    acc = js["accessors"][idx]
    bv = js["bufferViews"][acc["bufferView"]]
    if acc["componentType"] != FLOAT or acc["type"] != "VEC3":
        raise SystemExit(f"texture-glb: unexpected POSITION/NORMAL accessor {idx}")
    count = acc["count"]
    start = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = bv.get("byteStride", 12)
    out = []
    for i in range(count):
        o = start + i * stride
        out.append(struct.unpack_from("<fff", blob, o))
    return out, count, stride


class BinBuilder:
    def __init__(self, js: dict, blob: bytes):
        self.js = js
        self.blob = bytearray(blob)

    def add(self, payload: bytes, target: int | None = None) -> int:
        pad = (-len(self.blob)) % 4
        if pad:
            self.blob.extend(b"\0" * pad)
        off = len(self.blob)
        self.blob.extend(payload)
        bv = {"buffer": 0, "byteOffset": off, "byteLength": len(payload)}
        if target is not None:
            bv["target"] = target
        idx = len(self.js.setdefault("bufferViews", []))
        self.js["bufferViews"].append(bv)
        return idx

    def add_image(self, name: str, png: bytes) -> int:
        bv = self.add(png)
        idx = len(self.js.setdefault("images", []))
        self.js["images"].append({"name": name, "mimeType": "image/png", "bufferView": bv})
        return idx


def texture_for_primitive(name: str, positions: list[tuple[float, float, float]],
                          normals: list[tuple[float, float, float]]):
    if name in SIGN_MATERIALS:
        xs = [p[0] for p in positions]
        ys = [p[1] for p in positions]
        zs = [p[2] for p in positions]
        minx, maxx = min(xs), max(xs)
        miny, maxy = min(ys), max(ys)
        minz, maxz = min(zs), max(zs)
        dx = max(maxx - minx, 1e-6)
        dy = max(maxy - miny, 1e-6)
        dz = max(maxz - minz, 1e-6)
        uvs = []
        for (x, y, z), (nx, ny, nz) in zip(positions, normals):
            # Mirror u on faces viewed from the negative side of their axis so
            # CJK text reads left-to-right/downwards from the outside face
            # (north faces are -z, east faces are +x in the exported GLB).
            if abs(nz) >= abs(nx) and abs(nz) >= abs(ny):
                u = ((maxx - x) / dx) if nz < 0 else ((x - minx) / dx)
                v = 1.0 - (y - miny) / dy
            elif abs(nx) > abs(ny):
                u = ((maxz - z) / dz) if nx > 0 else ((z - minz) / dz)
                v = 1.0 - (y - miny) / dy
            else:
                u = (x - minx) / dx
                v = 1.0 - (z - minz) / dz
            uvs.append((u, v))
        return uvs
    pattern = PATTERN_FOR.get(name)
    if pattern is None:
        return None
    scale = UV_DIVISOR[pattern]
    uvs = []
    for (x, y, z), (nx, ny, nz) in zip(positions, normals):
        ax, ay, az = abs(nx), abs(ny), abs(nz)
        if ax >= ay and ax >= az:
            u, v = z / scale, y / scale
        elif ay >= ax and ay >= az:
            u, v = x / scale, z / scale
        else:
            u, v = x / scale, y / scale
        uvs.append((u, v))
    return uvs


def process(src: Path, dst: Path, font_path: str | None = None) -> dict:
    js, blob = read_glb(src)
    mats = js.get("materials", [])
    mat_names = [m.get("name", "") for m in mats]
    present = set(mat_names)

    # Which patterns/signs are needed by this GLB?
    needed_patterns = {PATTERN_FOR[n] for n in present if n in PATTERN_FOR}
    needed_signs = {n for n in present if n in SIGN_MATERIALS}
    builder = BinBuilder(js, blob)

    if needed_patterns or needed_signs:
        js.setdefault("samplers", [])
        sampler_idx = len(js["samplers"])
        js["samplers"].append({
            "magFilter": 9729,
            "minFilter": 9987,
            "wrapS": 10497,
            "wrapT": 10497,
        })
        js.setdefault("textures", [])
        js.setdefault("images", [])

    tex_index: dict[str, int] = {}
    if needed_patterns:
        for pat in sorted(needed_patterns):
            png = PATTERN_BUILDERS[pat]()
            img_idx = builder.add_image(f"tex_{pat}", png)
            t_idx = len(js["textures"])
            js["textures"].append({"name": f"tex_{pat}", "sampler": sampler_idx, "source": img_idx})
            tex_index[pat] = t_idx
    if needed_signs:
        fp = _font_path(font_path)
        for name in sorted(needed_signs):
            text, mode, size, font_size, tracking = SIGNS[name]
            png = make_sign(text, mode, size, font_size, tracking, fp,
                            SIGN_COLORS.get(name, SIGN_RED))
            img_idx = builder.add_image(f"tex_{name}", png)
            t_idx = len(js["textures"])
            js["textures"].append({"name": f"tex_{name}", "sampler": sampler_idx, "source": img_idx})
            tex_index[name] = t_idx

    for mat, name in zip(mats, mat_names):
        pbr = mat.setdefault("pbrMetallicRoughness", {})
        if name in SIGN_MATERIALS:
            pbr["baseColorFactor"] = [1.0, 1.0, 1.0, 1.0]
            pbr["baseColorTexture"] = {"index": tex_index[name]}
            pbr["metallicFactor"] = 0.0
            pbr["roughnessFactor"] = 0.65
            mat["alphaMode"] = "BLEND"
            mat["doubleSided"] = True
        elif name in PATTERN_FOR:
            pbr["baseColorTexture"] = {"index": tex_index[PATTERN_FOR[name]]}

    uv_added = 0
    sign_uv_added = 0
    for mesh in js.get("meshes", []):
        for prim in mesh.get("primitives", []):
            mat_idx = prim.get("material")
            if mat_idx is None:
                continue
            name = mat_names[mat_idx] if mat_idx < len(mat_names) else ""
            if name not in PATTERN_FOR and name not in SIGN_MATERIALS:
                continue
            attrs = prim.get("attributes", {})
            if "POSITION" not in attrs or "NORMAL" not in attrs:
                continue
            positions, count, _ = read_accessor_vec3(js, builder.blob, attrs["POSITION"])
            normals, ncount, _ = read_accessor_vec3(js, builder.blob, attrs["NORMAL"])
            if count != ncount:
                continue
            uvs = texture_for_primitive(name, positions, normals)
            if uvs is None:
                continue
            payload = b"".join(struct.pack("<ff", u, v) for u, v in uvs)
            bv_idx = builder.add(payload, target=ARRAY_BUFFER)
            acc_idx = len(js.setdefault("accessors", []))
            js["accessors"].append({
                "bufferView": bv_idx,
                "componentType": FLOAT,
                "count": count,
                "type": "VEC2",
            })
            attrs["TEXCOORD_0"] = acc_idx
            uv_added += 1
            if name in SIGN_MATERIALS:
                sign_uv_added += 1

    js["buffers"][0]["byteLength"] = len(builder.blob)
    write_glb(dst, js, bytes(builder.blob))
    return {
        "textures": len(js.get("textures", [])),
        "uv_primitives": uv_added,
        "sign_primitives": sign_uv_added,
        "bytes": dst.stat().st_size,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--font", default=None, help="CJK font for sign textures")
    args = parser.parse_args()
    src = args.input if args.input.is_absolute() else Path.cwd() / args.input
    dst = (args.output or args.input)
    dst = dst if dst.is_absolute() else Path.cwd() / dst
    if not src.exists():
        raise SystemExit(f"texture-glb: input not found: {src}")
    info = process(src, dst, args.font)
    print(
        f"[texture] {src.name}: {info['textures']} textures, "
        f"{info['uv_primitives']} UV primitives ({info['sign_primitives']} signs), "
        f"{info['bytes'] / 1024:.0f} KB"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
