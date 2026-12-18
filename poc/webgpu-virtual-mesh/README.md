# WebGPU virtual-mesh PoC — whole gzwpc campus

An **independent** experiment: load the entire campus GLB as one virtualized
micro-LOD asset in [ericflo/webgpu-virtual-mesh](https://github.com/ericflo/webgpu-virtual-mesh)
(WebGPU, HTTP Range streaming) and render it in a desktop Chromium.

It exists because [ADR 0010](../../docs/adr/0010-webgpu-virtual-mesh-poc.md)
decided to measure before replacing anything: the delivered page is a three.js
`file://` single file with 0 external requests, and upstream is a standalone
WebGPU renderer that streams `.vgm` pages over HTTP Range. Nothing here is
linked from, imported by, or required by the delivered pages. `gzwpc-showcase.html`,
`walkthrough.html`, `gzwpc.glb` and `docs/browser-evidence/` are untouched.

Ticket: `.scratch/research-plan-webgpu/issues/05-webgpu-poc-scaffold.md`.

## Status: it renders

`scripts/verify-render.js` passes all nine checks on this machine
(Windows 11, Chromium via Playwright, Intel `gen-9` through ANGLE/D3D11):

| check | result |
| --- | --- |
| `webgpu-adapter` | adapter + device created (`chromium-channel-headless-d3d11`) |
| `bench-hook` | `window.__vgmBench.getTelemetry()` available |
| `streaming-converged` | 68–135 pages resident, 119 pages streamed, ~2.9–3.3 s to first converged frame |
| `visible-triangles` | 2,491 visible of 643,550 source (aerial cut) |
| `http-range-206` | 56 responses with `206` + `Content-Range: bytes 0-33368/5855831` |
| `canvas-pixels` | luma mean 141.8, variance 2799 (not a blank frame) |
| `page-errors` | none |
| `screenshot` | `evidence/campus-render.png` |
| `closer-view-lod` | `campus_gate` bookmark: 120,605 visible tris, 442 pages — the DAG refines |

Evidence: [`evidence/render-report.json`](evidence/render-report.json),
[`evidence/campus-render.png`](evidence/campus-render.png),
[`evidence/campus-render-gate.png`](evidence/campus-render-gate.png).

## License and provenance

- **Upstream engine**: Apache-2.0 (`LICENSE`, `package.json`). Its source is
  **not vendored into this repository** — `scripts/prepare-vendor.ps1` clones it
  into the gitignored `vendor/`, and `poc/webgpu-virtual-mesh/.gitignore` keeps it
  out of commits. Keep upstream's `LICENSE` with any redistribution.
- **Upstream sample assets** (Poly Haven CC0 / ThreeDScans) are not used here; the
  PoC packs only our own campus geometry.
- **Campus geometry**: our own `gzwpc.glb` (generated from `gzwpc.sculta`), used
  unmodified. Conversion and packing are ours.
- Upstream commit used for the verified run is recorded in
  [`assets/manifest.json`](assets/manifest.json) (`upstream.commit`).

## Pipeline

Four steps, all reproducible from the repo root. Requires Node 20+ (24 here),
Python 3 with Pillow, and Visual Studio 2022 Build Tools (MSVC) on Windows.

```powershell
# 1. gzwpc.glb -> campus.obj  (std lib only; world-space, one `g` group per glTF node)
python poc/webgpu-virtual-mesh/scripts/glb-to-obj.py

# 2. clone upstream + apply the PoC's anchored edits + stage assets
powershell -NoProfile -ExecutionPolicy Bypass -File poc/webgpu-virtual-mesh/scripts/prepare-vendor.ps1

# 3. build upstream's .vgm compiler with MSVC (no g++ needed)
powershell -NoProfile -ExecutionPolicy Bypass -File poc/webgpu-virtual-mesh/scripts/build-vgm-builder.ps1

# 4. campus.obj -> campus.vgm, then record the result
poc/webgpu-virtual-mesh/vendor/tools/vgm-builder/vgm-builder.exe `
  --input poc/webgpu-virtual-mesh/assets/campus.obj `
  --out   poc/webgpu-virtual-mesh/assets/campus.vgm --merge-disconnected
python poc/webgpu-virtual-mesh/scripts/write-manifest.py
```

Then serve it (Range is mandatory, see below) and open it:

```powershell
cd poc/webgpu-virtual-mesh/vendor
npm ci
npm run pack:static          # vite build + .vgm -> .vgs + VMT3 meta + WTX1 textures
npm run serve                # http://127.0.0.1:4173/?asset=campus
```

`npm run pack:static` and `npm run serve` are upstream scripts. If port 4173 is
inside a Windows excluded port range (it is on this machine: `EACCES`), start the
server on another port with `$env:PORT=4713; npm run serve`.

Verify headlessly:

```powershell
$env:PLAYWRIGHT_PATH = "C:\...\pw\node_modules\playwright"
$env:PLAYWRIGHT_BROWSERS_PATH = "C:\...\pw-browsers"
node poc/webgpu-virtual-mesh/scripts/verify-render.js
```

Tests for the conversion seam (skips when the gitignored artifacts are absent):

```powershell
python -m unittest discover -s poc/webgpu-virtual-mesh/tests
```

## Measured pipeline output

From [`assets/manifest.json`](assets/manifest.json) (artifacts are gitignored;
the manifest records their sizes, hashes and statistics):

| stage | file | size | notes |
| --- | --- | --- | --- |
| source | `gzwpc.glb` | 5.41 MiB | 643,550 triangles, 2,309 glTF node-mesh pairs |
| converted | `assets/campus.obj` | 30.70 MiB | world-space, 656,372 vertices, triangles only |
| virtualized | `assets/campus.vgm` | 14.25 MiB | 12 LOD levels, 1,024 pages, 1,525 groups, 1,285,123 DAG triangles |
| packed (`.vgs` + meta) | `dist-static/static-assets/` | 5.86 MB + 158 KiB | what the browser streams |
| build time | — | 16.3 s | single-threaded MSVC build of `vgm-builder` |

`--merge-disconnected` is required: the campus is 2,309 disconnected parts
(buildings, trees, props) and without it the builder cannot collapse them
spatially across LOD levels.

## What upstream does not support (and why this stays a PoC)

- **HTTP Range, not `file://`.** The engine streams byte ranges (`206 Partial
  Content`); a `file://` origin returns `200` with the whole body. The delivered
  pages are offline single files by design, so this cannot be adopted without
  changing the delivery contract (ADR 0006/0010).
- **WebGPU-only, no three.js bridge.** Upstream owns its device, pipelines and
  WGSL. Context-loss handling, on-demand rendering, lighting and `prefers-reduced-motion`
  in `assets/campus-viewer.bundle.js` are three.js-side features that would need
  re-implementing.
- **No skinning, animation, physics or scripting** (`NORTH_STAR.md`). Transparency
  is undocumented. The campus is static geometry, so this is tolerable here but
  rules out the walkthrough's camera/collision/HUD work without new code.
- **No GLB ingestion.** Upstream's `vgm-builder` reads `.obj`/`.vmesh2` only
  (`tools/vgm-builder/mesh_gen.hpp`, `loadObjMesh` reads just `v`/`f`), which is
  why `scripts/glb-to-obj.py` exists and why UVs and the sign bitmaps are lost.
  The three flat PBR maps from `scripts/make-textures.py` stand in for them.

## Windows workarounds the PoC ships (all documented at their site)

1. **No g++, so MSVC.** Upstream builds with `g++ -fopenmp`. MSVC rejects
   `__builtin_clz` and OpenMP loops with unsigned indices (`C3016`), so
   `scripts/build-vgm-builder.ps1` force-includes `scripts/msvc-compat.hpp` and
   drops OpenMP (single-threaded; the `.vgm` bytes are unaffected).
2. **No libavif CLI, so a shim.** `tools/compress-textures.py` shells out to
   `avifenc`; `scripts/avifenc-shim.py` provides the same encode through
   `pillow-avif-plugin`. `prepare-vendor.ps1` copies it in and points the packer
   at it (`python -m pip install pillow-avif-plugin`).
3. **Playwright's headless build has no `dxil.dll`.** `requestDevice` fails with
   `DynamicLib.Open: dxil.dll Windows Error: 87` in `chromium_headless_shell`.
   `verify-render.js` launches the full build (`channel: 'chromium'`), which
   ships `dxcompiler.dll` + `dxil.dll`, and creates the device headless.
4. **`navigator.gpu` needs a secure context.** The adapter probe runs on a served
   `http://127.0.0.1` page, never on `about:blank`.

## What this PoC does *not* answer

ADR 0010 sets the replacement bar at **≥2× interactive frame rate and ≤5 s load**
against the delivered showcase at 1440×900. This PoC establishes that the engine
runs on our asset; it does not yet measure the comparison, and it runs on an
Intel `gen-9` integrated GPU, so any number here describes this machine only.
Treat the result as "feasible, measured on one machine", not as a verdict.

## Files

```
poc/webgpu-virtual-mesh/
├── README.md                     this file
├── .gitignore                    vendor/, assets/*.obj, assets/*.vgm
├── assets/manifest.json          committed record of the gitignored artifacts
├── evidence/render-report.json   verification output
├── evidence/campus-render.png    aerial screenshot
├── evidence/campus-render-gate.png  ground-level screenshot
├── viewer/campus-scene.ts        the PoC scene definition (copied into vendor)
├── scripts/glb-to-obj.py         gzwpc.glb -> campus.obj
├── scripts/make-textures.py      flat PBR maps for the triplanar path
├── scripts/build-vgm-builder.ps1 MSVC build of upstream's compiler
├── scripts/msvc-compat.hpp       __builtin_clz shim + notes
├── scripts/avifenc-shim.py       pillow-avif stand-in for the libavif CLI
├── scripts/prepare-vendor.ps1    clone upstream + anchored edits + staged assets
├── scripts/write-manifest.py     writes assets/manifest.json
├── scripts/verify-render.js      the acceptance run (Playwright + Range server)
└── tests/test_pipeline.py        OBJ/VGM seam tests against a glTF-JSON oracle
```

`scripts/prepare-vendor.ps1` makes exactly these upstream edits, each anchored so
an upstream change fails loudly instead of silently dropping the campus:
register `campus` in `src/demo/main.ts` (import, world-id set, scene factory),
restrict `tools/pack-static.mjs` `worldDefs` to `['campus', 'campus-scene.ts']`,
disable the studio assets, and point `tools/compress-textures.py` at the AVIF shim.
