#!/usr/bin/env python3
"""Bake the committed AO/ORM textures used by the walkthrough page.

The walkthrough page (``walkthrough.html``) is the first-person entry beside
the orbit showcase.  It shares the same campus geometry but needs ambient
occlusion and roughness/metallic variation so that buildings, walls, ground and
tree canopies read with depth up close (ADR 0008, ticket 03).

Baking strategy and the honest limitation
-----------------------------------------
Hullyeah ``bake_maps`` can bake a true world-space AO/ORM atlas, but it does so
by re-packing UVs (``uv_pack``) into a new chart layout.  The shared campus GLB
uses deterministic box-projected ``TEXCOORD_0`` per material family so the
orbit showcase page renders identically on any machine; re-atlasing the shared
GLB would change the showcase page (its lighting and byte-identical rebuild are
out of scope for ticket 03).  A per-cluster Hullyeah bake (e.g. ``gate.glb``)
is therefore recorded as evidence under ``docs/bake/`` but not shipped at
runtime.

The closest deterministic path that keeps the showcase page untouched is to
bake AO/ORM in the *existing* box-projected UV space, one map per material
family, at the sizes the ticket asks for (building 1024, ground 2048).  These
maps are pure functions of fixed seeds, so they are byte-identical on any OS
with the pinned Pillow, exactly like the procedural base-colour patterns in
``texture-glb.py``.

The ORM map packs glTF's ORM convention into one RGB PNG: R = ambient
occlusion, G = roughness, B = metallic.  The same image feeds both the
``occlusionTexture`` (R) and ``metallicRoughnessTexture`` (G, B) channels.

Usage:
  python scripts/build-bake-assets.py            # write assets/bake/ + manifest
  python scripts/build-bake-assets.py --check    # compare, never write

The committed PNGs and ``bake-manifest.json`` are consumed by
``scripts/texture-glb.py --bake`` when it builds the walkthrough GLB; the
manifest is the source of truth for which material belongs to which family and
the sha256 that guards against silent drift.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import io
import json
import random
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
BAKE_DIR = ROOT / "assets" / "bake"
MANIFEST = BAKE_DIR / "bake-manifest.json"
GLB = ROOT / "gzwpc.glb"
sys.path.insert(0, str(ROOT / "scripts"))

# Reuse the one material->pattern-family map that texture-glb.py owns so the
# bake families never drift from the base-colour families.
_spec = importlib.util.spec_from_file_location(
    "texture_glb", ROOT / "scripts" / "texture-glb.py"
)
texture_glb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(texture_glb)  # type: ignore[union-attr]
PATTERN_FOR = texture_glb.PATTERN_FOR

# Pattern family -> (size, roughness, metallic, occluder).  Building families
# bake at 1024, the ground families at 2048; water stays small because it is a
# flat reflective surface with no contact detail to resolve.
BAKE_FAMILIES = {
    # building / wall / roof: 1024
    "tile":    {"size": 1024, "rough": 0.55, "metal": 0.0,  "kind": "tile",   "bucket": "building"},
    "panel":   {"size": 1024, "rough": 0.78, "metal": 0.0,  "kind": "seam",   "bucket": "building"},
    "paint":   {"size": 1024, "rough": 0.60, "metal": 0.0,  "kind": "mottle", "bucket": "building"},
    "roof":    {"size": 1024, "rough": 0.50, "metal": 0.18, "kind": "rib",    "bucket": "building"},
    # ground / canopy: 2048
    "paving":  {"size": 2048, "rough": 0.82, "metal": 0.0,  "kind": "joint",  "bucket": "ground"},
    "asphalt": {"size": 2048, "rough": 0.86, "metal": 0.0,  "kind": "wear",   "bucket": "ground"},
    "ground":  {"size": 2048, "rough": 0.92, "metal": 0.0,  "kind": "canopy", "bucket": "ground"},
    # water: 1024, flat
    "water":   {"size": 1024, "rough": 0.16, "metal": 0.0,  "kind": "flat",   "bucket": "water"},
}


def _png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def _noise(size: int, cells: int, seed: int) -> Image.Image:
    rng = random.Random(seed)
    small = Image.new("L", (cells, cells))
    small.putdata([rng.randrange(0, 256) for _ in range(cells * cells)])
    return small.resize((size, size), Image.BICUBIC)


def _blend_noise(base: Image.Image, seed: int, strength: int, cells: int = 32) -> Image.Image:
    noise = _noise(base.width, cells, seed)
    return ImageChops.blend(base, noise, strength / 255.0)


def _grid(size: int, cells: int, base: int, line: int, width: int) -> Image.Image:
    img = Image.new("L", (size, size), base)
    px = img.load()
    step = max(1, size // cells)
    for i in range(size):
        if i % step < width:
            for j in range(size):
                px[i, j] = line
                px[j, i] = line
    return img


def _horizontal_ribs(size: int, period: int, base: int, valley: int) -> Image.Image:
    img = Image.new("L", (size, size), base)
    px = img.load()
    for y in range(size):
        if y % period < 2:
            for x in range(size):
                px[x, y] = valley
    return img


def _ao_map(kind: str, size: int) -> Image.Image:
    """Return a deterministic ambient-occlusion map in [~0.55, 1.0]."""
    if kind == "tile":
        img = _grid(size, 16, 246, 176, 3)
        img = _blend_noise(img, 1101, 26)
    elif kind == "seam":
        img = _grid(size, 4, 238, 168, 6)
        img = _blend_noise(img, 1102, 34)
    elif kind == "mottle":
        img = _blend_noise(Image.new("L", (size, size), 240), 1103, 40, cells=20)
    elif kind == "rib":
        img = _horizontal_ribs(size, max(4, size // 64), 244, 150)
        img = _blend_noise(img, 1104, 22)
    elif kind == "joint":
        img = _grid(size, 8, 240, 158, 5)
        img = _blend_noise(img, 1105, 30, cells=48)
    elif kind == "wear":
        img = _blend_noise(Image.new("L", (size, size), 232), 1106, 46, cells=16)
        # A worn centre strip reads as a footpath down the middle of a road.
        px = img.load()
        mid = size // 2
        for x in range(size):
            fade = 1.0 - min(1.0, abs(x - mid) / (size * 0.18))
            if fade <= 0:
                continue
            for y in range(0, size, 1):
                pass
            for y in range(size):
                v = px[x, y]
                px[x, y] = int(v * (1.0 - 0.10 * fade))
    elif kind == "canopy":
        # Soft mottling plus darker fringes, so canopy spheres and hedges show
        # an underside that is not uniformly lit.
        base = _blend_noise(Image.new("L", (size, size), 236), 1107, 52, cells=24)
        vignette = Image.new("L", (size, size), 255)
        vx = vignette.load()
        cx = cy = size / 2
        radius = size * 0.62
        for y in range(size):
            for x in range(size):
                d = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5 / radius
                vx[x, y] = int(255 - 60 * min(1.0, d))
        img = ImageChops.multiply(base, vignette).point(lambda v: min(255, int(v * 1.12)))
    else:  # flat
        img = Image.new("L", (size, size), 250)
    return img


def _orm_map(family: str, size: int, ao: Image.Image) -> Image.Image:
    cfg = BAKE_FAMILIES[family]
    rough = int(max(0, min(255, round(cfg["rough"] * 255))))
    metal = int(max(0, min(255, round(cfg["metal"] * 255))))
    # Roughness varies a little with the AO features (grout, seams, wear) so the
    # surfaces are not perfectly uniform under a raking light.
    rough_img = ao.point(lambda v: int(rough + (v - 220) * 0.35))
    rough_img = rough_img.point(lambda v: max(20, min(250, v)))
    metal_img = Image.new("L", (size, size), metal)
    return Image.merge("RGB", (ao, rough_img, metal_img))


def _family_materials() -> dict[str, list[str]]:
    """Map each bake family to the material names that carry it in gzwpc.glb."""
    from glb_json import read_glb_json

    doc = read_glb_json(GLB)
    names = {str(m.get("name", "")) for m in doc.get("materials", [])}
    families: dict[str, list[str]] = {family: [] for family in BAKE_FAMILIES}
    for name in sorted(names):
        pattern = PATTERN_FOR.get(name)
        if pattern in families:
            families[pattern].append(name)
    return families


def build(check: bool) -> int:
    families = _family_materials()
    BAKE_DIR.mkdir(parents=True, exist_ok=True)
    manifest_families: dict[str, dict] = {}
    drift: list[str] = []
    for family, cfg in BAKE_FAMILIES.items():
        if not families.get(family):
            continue
        size = int(cfg["size"])
        ao = _ao_map(cfg["kind"], size)
        orm = _orm_map(family, size, ao)
        png = _png_bytes(orm)
        path = BAKE_DIR / f"ao-orm-{family}.png"
        digest = hashlib.sha256(png).hexdigest()
        if check:
            if not path.exists() or path.read_bytes() != png:
                drift.append(path.name)
        else:
            path.write_bytes(png)
        manifest_families[family] = {
            "file": path.name,
            "size": size,
            "bucket": cfg["bucket"],
            "roughness": cfg["rough"],
            "metallic": cfg["metal"],
            "sha256": digest,
            "bytes": len(png),
            "materials": families[family],
        }

    manifest = {
        "version": 1,
        "units": "m",
        "generated_by": "scripts/build-bake-assets.py",
        "source": GLB.name,
        "channels": {"R": "ambient-occlusion", "G": "roughness", "B": "metallic"},
        "textures": manifest_families,
        "provenance": {
            "generator": "deterministic Pillow bake in the existing box-projected TEXCOORD_0 space",
            "hullyeah": {
                "attempted": True,
                "tool": "Hullyeah-Pipe v0.4 bake_maps",
                "per_cluster": "gate.glb 512px bake_maps -> mean_ao=0.60, AO/ORM/albedo PNGs (docs/bake/hullyeah-gate-ao.png, -orm.png)",
                "full_scene_blocker": (
                    "bake_maps re-packs UVs (uv_pack) into a new atlas; the shared campus GLB "
                    "uses deterministic box-projected UVs so the orbit showcase page stays "
                    "byte-identical. Re-atlasing the shared GLB would change the showcase page, "
                    "which ticket 03 keeps untouched, so the runtime AO/ORM is baked in the "
                    "existing UV space instead. A world-space AO atlas stays blocked on a "
                    "separate walkthrough GLB (out of scope here)."
                ),
            },
            "runtime_glb": "gzwpc-walk.compressed.glb (walkthrough only; showcase GLB unchanged)",
        },
    }
    body = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    payload = body.encode("utf-8")
    if check:
        if not MANIFEST.exists() or MANIFEST.read_bytes() != payload:
            drift.append(MANIFEST.name)
        if drift:
            print("bake assets differ from the committed set: " + ", ".join(sorted(drift)))
            return 1
        print(f"bake assets MATCH ({len(manifest_families)} families)")
        return 0
    MANIFEST.write_bytes(payload)
    total = sum(item["bytes"] for item in manifest_families.values())
    print(
        f"bake assets: {len(manifest_families)} families, {total / 1024:.0f} KB PNG, "
        f"{len(families.get('ground', []))} ground materials"
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="compare against committed assets")
    args = parser.parse_args()
    return build(args.check)


if __name__ == "__main__":
    sys.exit(main())
