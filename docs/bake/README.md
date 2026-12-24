# Baked lighting evidence and assets (ticket 03)

This directory holds the **reference renders** and **Hullyeah evidence** for the
first-person walkthrough's baked lighting.  The runtime AO/ORM maps themselves
live in `assets/bake/` (they are embedded into `gzwpc-walk.compressed.glb`).

Design: `docs/first-person-jolteon-bake-design.md` · ADR `docs/adr/0008-first-person-bake.md`.

## Files

| File | What it is |
| --- | --- |
| `jolteon-day.png` | Jolteon reference render, daylight (tuning basis for the `day` preset) |
| `jolteon-dusk.png` | Jolteon reference render, golden hour (tuning basis for `dusk`) |
| `jolteon-night.png` | Jolteon reference render, moonlit night (tuning basis for `night`) |
| `hullyeah-gate-ao.png` | Hullyeah `bake_maps` AO of the gate close-up (evidence) |
| `hullyeah-gate-orm.png` | Hullyeah `bake_maps` ORM of the gate close-up (evidence) |

These are **reference / evidence only**; the delivered page never loads them.
The reference renders are 512 px whole-campus isometric views (the render tool
caps the preview at 512 px in this environment).  The night reference is
intentionally low-key, so Jolteon's `VAR_OK` "flat/blank" oracle flags it; it is
a lighting-mood reference, not a gallery acceptance frame.

## Reproducing the Jolteon reference renders

Jolteon is render-only: it writes PNG/EXR/contact sheets, never lightmaps or
GLB textures.  Load `gzwpc.glb` once, then run each block (the scene is
Z-up metres).

The camera is framed **explicitly**: Jolteon's `camera(fov=35)` used to
auto-frame the whole model, but the current version no longer does -- it leaves
the default eye at `pos=(3,-4,2.4)` and renders a ground close-up with the
campus off-screen.  `frame(fill=0.85, az=32, el=25)` restores the whole-campus
isometric view documented below.  `fill` must stay above 0.85: at
`fill<=0.75` the camera sits inside the hero box's near clip and the frame
comes back flat (`stdev 0.000`), so 0.85 is a floor, not a taste.

```text
# day
import("gzwpc.glb") | hero()
env("clear_day_sky", ev=0.0)
sun_light(az=210, el=42, lux=95000)
camera(fov=35) | frame(fill=0.85, az=32, el=25)
render(engine="realtime", res=1024, tone="agx")
# -> export docs/bake/jolteon-day.png

# dusk
clear_lights()
env("golden_hour_sky", ev=0.0)
sun_light(az=255, el=9, lux=26000)
camera(fov=35) | frame(fill=0.85, az=32, el=25)
render(engine="realtime", res=1024, tone="agx_punchy")
# -> export docs/bake/jolteon-dusk.png

# night
clear_lights()
env("clear_day_sky", ev=-2.8)
sun_light(az=200, el=48, lux=14000)
camera(fov=35) | frame(fill=0.85, az=32, el=25)
render(engine="realtime", res=1024, tone="agx_punchy")
# -> export docs/bake/jolteon-night.png
```

## Reproducing the whole evidence chain

The five renders are declared as a `planner.achieve` DAG and reproduced by one
script (ADR 0011); the reference renders are not in CI and are not byte-gated,
so re-running them with a newer engine version is expected to differ from the
committed bytes:

```bash
python scripts/bake-evidence.py           # build + validate + copy into docs/bake/
python scripts/bake-evidence.py --check   # compare only, exit 1 on drift
python scripts/bake-evidence.py --plan-only  # print the dependency plan
```

## Hullyeah bake: what works and what is blocked

`Hullyeah-Pipe v0.4 bake_maps` does bake a real world-space AO/ORM atlas, but it
does so by re-packing UVs (`uv_pack`) into a brand-new chart layout:

```text
import gate.glb
uv_pack(angle=66, margin=0.02) | bake_maps(res=512, samples=8, ao=true, gpu=false)
# uv: charts=4511 coverage=76.8% overlap=0 texel_cv=0.03
# bake: res=512x512 mean_ao=0.60 albedo=yes orm=yes
# -> export hullyeah-gate-ao.png / hullyeah-gate-orm.png (map="ao" / map="orm")
```

That is fine for a standalone close-up (`gate.glb`, 28 k verts, 0.56 s), but the
**shared campus GLB** uses deterministic box-projected `TEXCOORD_0` per material
family so the orbit showcase page renders byte-identically on any machine.
Re-atlasing the shared GLB would change the showcase page, which ticket 03 must
leave untouched, and a full-scene bake (2 309 parts / 84 044 components / only
313 of 387 UV primitives) would need that new atlas plus re-baked albedo — a
different, much larger change.

**Blocked:** a true world-space AO atlas on the runtime GLB.  The unblocking work
is a separate walkthrough-only GLB with Hullyeah's atlas (and re-baked albedo),
tracked outside ticket 03.

## What the runtime actually ships

The closest deterministic path that keeps the showcase GLB byte-identical is a
per-material-family AO/ORM baked **in the existing box-projected UV space**
(`scripts/build-bake-assets.py`), at the sizes the ticket asks for:

- building families (`tile`, `panel`, `paint`, `roof`) at 1024 px;
- ground/canopy families (`paving`, `asphalt`, `ground`) at 2048 px;
- `water` at 1024 px.

Each map packs glTF's ORM convention into one RGB PNG (R = AO, G = roughness,
B = metallic), so one image feeds both `occlusionTexture` (R) and
`metallicRoughnessTexture` (G, B).  `scripts/texture-glb.py --bake` embeds the
maps and wires those channels into a **walkthrough-only** GLB
(`gzwpc-walk.compressed.glb`); `gzwpc.compressed.glb` (the showcase) is never
rewritten.  The committed PNGs are guarded by `assets/bake/bake-manifest.json`
(sha256, sizes, material lists, and this provenance note); `verify.py` checks
the manifest, the hashes, the channel wiring and the page references.

Regenerate the committed maps (only when the family rules or seeds change):

```bash
python scripts/build-bake-assets.py          # write assets/bake/*
python scripts/build-bake-assets.py --check  # compare only
```
