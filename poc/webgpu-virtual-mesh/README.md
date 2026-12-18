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

## Bench: same machine, same view, 1440×900

`scripts/bench.js` measures both renderers in one browser and one window, then
`scripts/bench_decision.py` applies the ADR 0010 bar ("PoC fps ≥ 2× showcase **and**
load ≤ 5 s"). The decision is a pure function with unit tests, because a missed bar
is a valid result and must not depend on how the script happens to round.

Median of three runs, 1440×900, both pages at the delivered page's default orbit
eye/target and 35° vertical fov (the PoC is re-aimed with `setSceneLookAt` before
warm-up, so the two draw the same view):

| | showcase (WebGL, `file://`) | PoC (WebGPU, HTTP Range) |
| --- | --- | --- |
| interactive fps | **59.2** | **51.54** |
| load | 549 ms | 2,866 ms |
| canvas | 1178×594 (its own stage) | 1440×900 |
| rAF interval p50 / p95 during the drag | 16.7 / 16.8 ms | 16.7 / 33.4 ms |
| page errors | 0 | 0 |

**Decision: not met** — 0.87× the frame rate (bar ≥ 2×), load 2.87 s (bar ≤ 5 s).

Headroom pass (`--disable-gpu-vsync --disable-frame-rate-limit`, pointer moves at
maximum rate): **54.02 vs 66.0 fps** in the committed run; an earlier pass of the
same command measured 75.4 vs 74.5. That spread is the point: with the display
ceiling removed, both renderers land in the 50–80 fps band (≈13–18 ms per frame),
so neither side has 2× of headroom to give, and the pass is evidence about frame
cost, not a second verdict. The PoC also fills 1.87× the pixels (full 1440×900
against the page's 1178×594 stage), so its per-pixel cost is already lower — which
is not what ADR 0010 asked for.

Evidence: [`evidence/bench-report.json`](evidence/bench-report.json) (raw numbers,
environment, protocol) — `evidence/bench-raw.json` is its pre-decision half. The
adoption call belongs to
[`07-poc-decision`](../../.scratch/research-plan-webgpu/issues/07-poc-decision.md).

Rerun (full Chromium: the headless shell has no `dxil.dll`, see workaround 3):

```powershell
$env:PLAYWRIGHT_PATH = "C:\...\pw\node_modules\playwright"
$env:PLAYWRIGHT_BROWSERS_PATH = "C:\...\pw-browsers"
node poc/webgpu-virtual-mesh/scripts/bench.js --runs=3 --uncapped
# raw measurements only (no verdict):            --no-decision
# reuse a vendor prepared elsewhere:             --vendor=<checkout>/poc/webgpu-virtual-mesh/vendor
```

What the numbers do and do not cover:

- **Display ceiling.** With vsync on, both sides are bounded by the ~60 Hz
  `requestAnimationFrame` cadence, so the fps ratio is capped near 1× on this
  machine. `--uncapped` exists to see the render cost behind that ceiling; its
  `load_ms` is inflated by the flag and is not part of the decision.
- **Different "load".** The showcase counts to `#loading.done` (GLB parsed, first
  frame shown); the PoC counts to streaming convergence, the same criterion ticket
  05 recorded (resident pages + visible triangles). Both are "ready to interact",
  but they are not the same event.
- **Canvas area differs** because the delivered page sizes its own stage; the
  recorded `canvas` block keeps that visible instead of normalising it away.
- **Run-to-run spread.** The three committed runs gave 56.1–59.6 fps for the
  showcase and 51.2–52.1 fps for the PoC; showcase load ranged 390–1477 ms
  (first run pays for the `file://` read of the 6.1 MiB page). Medians are quoted
  and every run stays in the report.
- **One machine, one GPU.** Intel UHD 630 (gen-9) through ANGLE/D3D11, Chromium
  148.0.7778.96, Windows 11. Nothing here runs in CI.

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
against the delivered showcase at 1440×900. The bench above now measures that
comparison (result: not met, 0.87× fps and 2.9 s load), but it runs on one Intel
`gen-9` integrated GPU, so every number describes this machine only. Treat it as
"feasible and measured on one machine", not as a verdict: whether the PoC should
replace anything is
[`07-poc-decision`](../../.scratch/research-plan-webgpu/issues/07-poc-decision.md)'s
call.

## Files

```
poc/webgpu-virtual-mesh/
├── README.md                     this file
├── .gitignore                    vendor/, assets/*.obj, assets/*.vgm
├── assets/manifest.json          committed record of the gitignored artifacts
├── evidence/render-report.json   verification output
├── evidence/bench-report.json    showcase-vs-PoC bench, with the ADR 0010 verdict
├── evidence/bench-raw.json       the same bench before the decision step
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
├── scripts/bench.js              showcase-vs-PoC fps/load measurement
├── scripts/bench_decision.py     the ADR 0010 verdict, from the bench JSON
└── tests/test_pipeline.py        OBJ/VGM seam tests against a glTF-JSON oracle
    tests/test_bench_decision.py  2x / 5 s boundaries, missing values, CLI
```

`scripts/prepare-vendor.ps1` makes exactly these upstream edits, each anchored so
an upstream change fails loudly instead of silently dropping the campus:
register `campus` in `src/demo/main.ts` (import, world-id set, scene factory),
restrict `tools/pack-static.mjs` `worldDefs` to `['campus', 'campus-scene.ts']`,
disable the studio assets, and point `tools/compress-textures.py` at the AVIF shim.
