#!/usr/bin/env python3
"""Attach deterministic procedural textures to a sculta-exported GLB.

sculta 0.5.0 evaluates geometry and solid materials only; it has no bitmap
material op.  This post-process keeps sculta as the sole geometry source and
adds the material layer promised by ADR 0006:

* generated tileable patterns are embedded as PNG images (no research photo
  crops, no external material library);
* every primitive whose material has a pattern gets a box-projected
  TEXCOORD_0 accessor (metres -> UV, scale per material);
* CJK signs use RGBA transparent textures pre-baked under ``assets/signs/`` and
  full-panel UVs, so rebuilds are byte-identical on any OS without a CJK font;
* geometry, node/mesh names and the source material colour factors are
  preserved unchanged.

Usage:
  python3 scripts/texture-glb.py --input gzwpc.glb --output gzwpc.glb
  python3 scripts/texture-glb.py --input gzwpc.glb          # in place

Regenerate the committed sign PNGs (only needed when sign text/size/colour
changes; requires a CJK font).  --only NAME... restricts the bake to those
signs so unrelated committed sign PNGs stay byte-identical:
  python3 scripts/texture-glb.py --regen-signs --font /path/to/font.ttc
  python3 scripts/texture-glb.py --regen-signs --only sign_gate_cn \\
      --font /path/to/font.ttc
"""
from __future__ import annotations

import argparse
import io
import json
import os
import random
import struct
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

from glb_json import GlbFormatError, read_glb, strip_sculta_extras, write_glb

ROOT = Path(__file__).resolve().parent.parent
SIGN_ASSETS = ROOT / "assets" / "signs"
BAKE_ASSETS = ROOT / "assets" / "bake"
BAKE_MANIFEST = BAKE_ASSETS / "bake-manifest.json"
FLOAT = 5126
ARRAY_BUFFER = 34962

# Material name -> pattern family.  UV scale lives in UV_DIVISOR per family;
# per-material metre values are intentionally not stored here because the
# shared template meshes carry their own local units.
TILE_MATERIALS = {
    "wall_white", "tile", "dorm_wall", "hall_white", "stone_white",
}
PANEL_MATERIALS = {
    "concrete", "wall_gray", "wall_seam", "stone_grey", "planter",
    "black_stone", "terrazzo",
}
PAINT_MATERIALS = {
    "white", "orange", "rib_orange", "terra", "brick_red", "tower_red",
    "tower_blue", "tower_green", "tower_yellow", "dorm_red", "maroon", "red",
    "flower", "flower_bed", "court_green", "court_red", "court_pink",
    "track", "cream", "gold", "gold_dark",
}
ROOF_MATERIALS = {
    "roof", "roof_rib", "roof_circle", "metal", "steel", "louver",
    "win_frame", "ac", "rail", "tank", "tank_base", "tank_cap", "arm",
    "strip", "solar",
}
PAVING_MATERIALS = {
    "plaza", "deck", "inlay", "base", "line",
}
ASPHALT_MATERIALS = {
    "road",
}
GROUND_MATERIALS = {
    "lawn", "field", "hedge", "tree", "pine", "palm", "lily",
}
WATER_MATERIALS = {
    "water", "pond_water",
}
# Patterns are shared across canonical box/cylinder meshes with different
# local node transforms; use the template mesh's local units instead of world
# metres.  Most template boxes span ~20 local units and each texture holds
# several visual repeats, keeping density plausible on 60 m walls and 0.5 m trim.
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
for _pattern, _names in (
    ("tile", TILE_MATERIALS),
    ("panel", PANEL_MATERIALS),
    ("paint", PAINT_MATERIALS),
    ("roof", ROOF_MATERIALS),
    ("paving", PAVING_MATERIALS),
    ("asphalt", ASPHALT_MATERIALS),
    ("ground", GROUND_MATERIALS),
    ("water", WATER_MATERIALS),
):
    for _name in _names:
        PATTERN_FOR[_name] = _pattern

SIGNS = {
    "sign_gate_cn": ("广东女子职业技术学院", "horizontal", (1600, 144), 108, 20),
    "sign_zong_left_cn": ("自尊自信", "horizontal", (800, 144), 108, 26),
    "sign_zong_right_cn": ("自立自强", "horizontal", (800, 144), 108, 26),
    # Real-photo ticket 03 (photo 06): the entrance complex east wing carries the
    # 「教育要面向现代化 面向世界 面向未来」 slogan in orange, single line, on the
    # roof overhang.  Baked with --only so the other committed sign PNGs stay
    # byte-identical.
    "sign_zong_slogan_cn": ("教育要面向现代化 面向世界 面向未来", "horizontal", (3840, 256), 200, 8),
    "sign_library_vertical": ("图书馆", "vertical", (256, 1024), 138, 36),
    "sign_gym_cn": ("体育馆", "horizontal", (640, 160), 120, 24),
    "sign_innov_cn": ("大众创业 万众创新", "horizontal", (1500, 200), 128, 30),
    # 2026-12-29 user photos: 实训楼正门 金字「实训大楼」+ 红竖牌「服务中心」
    "sign_shixun_cn": ("实训大楼", "horizontal", (640, 160), 120, 24),
    "sign_shixun_red": ("服务中心", "vertical", (160, 400), 90, 20),
}
SIGN_MATERIALS = set(SIGNS)

FONT_CANDIDATES = (
    os.environ.get("SHOWCASE_FONT"),
    r"C:\Windows\Fonts\simsun.ttc",
    r"C:\Windows\Fonts\msyh.ttc",
    "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
)

SIGN_RED = (172, 34, 28, 255)
SIGN_COLORS = {
    "sign_library_vertical": (46, 42, 36, 255),  # dark bronze per 2010 photo
    # Real-photo ticket 03 (photo 06): the slogan reads orange (sampled
    # #E8720C from the photo) against the east wing's roof overhang.
    "sign_zong_slogan_cn": (232, 114, 12, 255),
    "sign_innov_cn": (255, 255, 255, 255),  # white glyphs on the red banner
    "sign_shixun_cn": (212, 175, 55, 255),  # gold per 2026-12-29 photo
}

# Photo 11 shows the 创新创业 glass building carrying a red 「大众创业
# 万众创新」 banner, so that one sign bakes a solid ground with white glyphs
# instead of glyphs on transparency.  Every unlisted sign keeps the transparent
# convention and stays byte-identical.
BANNER_SIGNS = {"sign_innov_cn", "sign_shixun_red"}
BANNER_GROUND = (172, 34, 28, 255)

def _font_path(explicit: str | None = None) -> str:
    candidates = ((explicit,) if explicit else ()) + FONT_CANDIDATES
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return candidate
    raise SystemExit(
        "texture-glb: no CJK font for sign regeneration; pass --font or set SHOWCASE_FONT"
    )


def sign_asset_path(name: str) -> Path:
    return SIGN_ASSETS / f"tex_{name}.png"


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
              tracking: int, font_path: str, color: tuple[int, int, int, int],
              background: tuple[int, int, int, int] | None = None) -> bytes:
    w, h = size
    if background is None:
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    else:
        img = Image.new("RGBA", (w, h), background)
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
    # glTF expects straight alpha; PIL RGBA is straight.
    return _png_bytes(img)


def bake_signs(font_path: str, out_dir: Path = SIGN_ASSETS,
               only: set[str] | None = None) -> list[Path]:
    """Regenerate the committed transparent sign PNGs from fixed specs.

    ``only`` restricts the bake to the named signs; ``None`` (the default) bakes
    every sign in ``SIGNS``.  A restricted bake leaves every unselected committed
    sign PNG byte-identical, because those files are never opened for writing —
    so a new sign can be baked without a full ``--regen-signs`` pass over the
    whole directory (ADR 0006 byte-stability, real-photo revision ticket 01).
    """
    if only is None:
        names = set(SIGNS)
    else:
        unknown = sorted(only - set(SIGNS))
        if unknown:
            raise SystemExit(
                f"texture-glb: unknown --only sign name(s): {', '.join(unknown)}; "
                f"known: {', '.join(sorted(SIGNS))}"
            )
        names = set(only)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for name in sorted(names):
        text, mode, size, font_size, tracking = SIGNS[name]
        png = make_sign(text, mode, size, font_size, tracking, font_path,
                        SIGN_COLORS.get(name, SIGN_RED),
                        BANNER_GROUND if name in BANNER_SIGNS else None)
        path = out_dir / f"tex_{name}.png"
        path.write_bytes(png)
        written.append(path)
    return written


def load_sign_png(name: str) -> bytes:
    path = sign_asset_path(name)
    if not path.is_file():
        raise SystemExit(
            f"texture-glb: missing sign asset {path}; regenerate with "
            "--regen-signs --font <CJK font>"
        )
    return path.read_bytes()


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


def apply_bake(js: dict, builder: BinBuilder, mats: list, mat_names: list[str],
               manifest_path: Path) -> tuple[int, int]:
    """Wire the committed AO/ORM maps into the metallicRoughness + occlusion channels.

    The maps are baked in the same box-projected ``TEXCOORD_0`` space as the
    base-colour patterns, so they reuse the existing UVs.  Each map packs glTF's
    ORM convention into one RGB PNG (R = AO, G = roughness, B = metallic), so a
    single image feeds both ``occlusionTexture`` (R) and
    ``metallicRoughnessTexture`` (G, B).
    """
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SystemExit(f"texture-glb: cannot read bake manifest {manifest_path}: {exc}") from exc
    js.setdefault("samplers", [])
    if not js["samplers"]:
        js["samplers"].append({
            "magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497,
        })
    sampler_idx = 0
    js.setdefault("textures", [])
    js.setdefault("images", [])
    material_family: dict[str, int] = {}
    families = 0
    for family, spec in (manifest.get("textures") or {}).items():
        png_path = BAKE_ASSETS / str(spec.get("file", ""))
        if not png_path.is_file():
            raise SystemExit(f"texture-glb: bake texture missing: {png_path}")
        img_idx = builder.add_image(f"bake_{family}", png_path.read_bytes())
        t_idx = len(js["textures"])
        js["textures"].append({"name": f"bake_{family}", "sampler": sampler_idx, "source": img_idx})
        families += 1
        for name in spec.get("materials") or []:
            material_family[str(name)] = t_idx
    wired = 0
    for mat, name in zip(mats, mat_names):
        t_idx = material_family.get(name)
        if t_idx is None:
            continue
        pbr = mat.setdefault("pbrMetallicRoughness", {})
        pbr["metallicRoughnessTexture"] = {"index": t_idx}
        mat["occlusionTexture"] = {"index": t_idx, "strength": 1.0}
        wired += 1
    return families, wired


def process(src: Path, dst: Path, bake_manifest: Path | None = None) -> dict:
    try:
        js, blob = read_glb(src)
    except (OSError, GlbFormatError) as exc:
        raise SystemExit(f"texture-glb: {exc}") from exc
    # sculta 0.5.0 embeds ~2.7 MB of provenance extras (sculta_surfaces and
    # friends) that three.js ignores; drop them before any texture work so the
    # committed GLB and its compressed page artifact stay small.
    extras_removed = strip_sculta_extras(js)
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
        for name in sorted(needed_signs):
            png = load_sign_png(name)
            img_idx = builder.add_image(f"tex_{name}", png)
            t_idx = len(js["textures"])
            js["textures"].append({"name": f"tex_{name}", "sampler": sampler_idx, "source": img_idx})
            tex_index[name] = t_idx

    for mat, name in zip(mats, mat_names):
        pbr = mat.setdefault("pbrMetallicRoughness", {})
        if name in SIGN_MATERIALS:
            # The source material already carries the white colour factor and
            # roughness; only wire the transparent bitmap and alpha behaviour.
            pbr["baseColorTexture"] = {"index": tex_index[name]}
            mat["alphaMode"] = "BLEND"
            mat["doubleSided"] = False
        elif name in PATTERN_FOR:
            pbr["baseColorTexture"] = {"index": tex_index[PATTERN_FOR[name]]}

    bake_families = 0
    bake_wired = 0
    if bake_manifest is not None:
        bake_families, bake_wired = apply_bake(
            js, builder, mats, mat_names, Path(bake_manifest),
        )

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
        "bake_families": bake_families,
        "bake_materials": bake_wired,
        "extras_removed": extras_removed,
        "bytes": dst.stat().st_size,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=None)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--bake", type=Path, default=None,
                        help="wire AO/ORM maps from this manifest into the "
                             "metallicRoughness and occlusion channels (walkthrough GLB)")
    parser.add_argument("--regen-signs", action="store_true",
                        help="regenerate committed assets/signs/*.png from SIGNS")
    parser.add_argument("--only", nargs="+", default=None,
                        help="with --regen-signs, bake only the listed sign "
                             "names (unrelated committed sign PNGs stay "
                             "byte-identical)")
    parser.add_argument("--font", default=None,
                        help="CJK font used only with --regen-signs")
    args = parser.parse_args()
    if args.regen_signs:
        font = _font_path(args.font)
        only = set(args.only) if args.only else None
        written = bake_signs(font, SIGN_ASSETS, only=only)
        scope = f" ({', '.join(sorted(only))})" if only is not None else ""
        print(f"[texture] regenerated {len(written)} sign PNG{scope} in {SIGN_ASSETS}")
        return 0
    if args.input is None:
        parser.error("--input is required unless --regen-signs is used")
    src = args.input if args.input.is_absolute() else Path.cwd() / args.input
    dst = (args.output or args.input)
    dst = dst if dst.is_absolute() else Path.cwd() / dst
    if not src.exists():
        raise SystemExit(f"texture-glb: input not found: {src}")
    info = process(src, dst, args.bake)
    bake = ""
    if args.bake is not None:
        bake = f", {info['bake_families']} bake maps on {info['bake_materials']} materials"
    stripped = f", {info['extras_removed']} provenance extras dropped"
    print(
        f"[texture] {src.name}: {info['textures']} textures, "
        f"{info['uv_primitives']} UV primitives ({info['sign_primitives']} signs){bake}"
        f"{stripped}, {info['bytes'] / 1024:.0f} KB"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
