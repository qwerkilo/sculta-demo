# sculta-demo — agent guide

sculta-3d 0.4.6 campus sandbox (Rust/WASM). `README.md` holds the full pipeline, evidence and known limits; this file is the short list of things an agent would otherwise get wrong.

## Agent skills

### Issue tracker

Issues are local markdown under `.scratch/<feature>/`. See `docs/agents/issue-tracker.md`.

### Triage labels

Default five-role vocabulary: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: root `GLOSSARY.md` + `docs/adr/`. See `docs/agents/domain.md`.

## Commands

- This checkout is on Windows at `F:\sculta-demo`; ticket worktrees live under `C:\Users\qwerkilo\AppData\Local\Temp\opencode\gzwpc-*`. Use `python` (or the shim `python3`) on Windows; CI runs Ubuntu 24.04 and uses `python3`. Commands below run from the repo/worktree root.
- Rebuild all tracked artifacts: `python scripts/rebuild.py` — the only supported way to refresh `gzwpc.glb`, renders, gallery, showcase page, walkthrough page and `showcase-meta.json`.
- Full acceptance: `python scripts/verify.py` (model + light/gallery + page seams, writes `.verify/`; currently **180 checks**). `--skip-page` is the fast model/layout loop; `--skip-model` is the page seam only; `--page FILE` tests an existing page.
- Change-scope checks: docs-only → `python scripts/check-eol.py` + `git diff --check` (no rebuild); page/template/viewer → `python scripts/verify.py --skip-model`; scene/GLB/texture/signs → `python scripts/verify.py` + `python scripts/rebuild.py --check`.
- Line-ending policy: `python scripts/check-eol.py` checks working-tree changes; `--base origin/main` checks a branch diff in CI. Hand-edited sources are LF; the canonical page/meta artifacts are CRLF (`.gitattributes`).
- Drift check: `python scripts/rebuild.py --check` must be `MATCH` on the Windows/Pillow 12.3.0 toolchain that produced the canonical artifacts. It stages in `.rebuild/` and never writes tracked files. Linux Pillow decodes identical PNG pixels but compresses PNG differently, so the byte-exact drift gate lives in the `rebuild-drift` Windows CI job, not the Ubuntu job.
- Page only: `python scripts/build-showcase.py --out gzwpc-showcase.html`.
- Walkthrough page only: `python scripts/build-walkthrough.py` (template `scripts/walkthrough-template.html` → `walkthrough.html`, CRLF; references the shared `gzwpc.compressed.glb` + `assets/campus-viewer.bundle.js`, never inlines them). Its `file://` load reads the sibling GLB with XHR, so Chromium needs `--allow-file-access-from-files` (the smoke adds it); a plain double-click shows the page's own failure message instead.
- GLB compression only: `python scripts/compress-glb.py` (pinned gltf-transform meshopt; deterministic).
- Viewer bundle (repo-owned, `three` 0.185.0 / `esbuild` 0.25.10 pinned as `devDependencies` only): `npm ci`, then `npm run build:viewer` to write the tracked `assets/campus-viewer.bundle.js`, or `npm run check:viewer` to rebuild in a temp dir and compare bytes (currently `662620 bytes sha256=3a9e99e6...`). `node_modules/` is gitignored build-time tooling and never enters the page; do not rely on `/root/viewer-build` or an external build dir.
- Page smoke: `node scripts/verify-page.js <page> --parts=N --insts=N --glb-kb=N --source-glb-kb=N`. Playwright defaults to `/root/pw/node_modules/playwright` in the script for legacy Linux use; on this machine set `PLAYWRIGHT_PATH=C:\Users\qwerkilo\AppData\Local\Temp\opencode\pw\node_modules\playwright` and `PLAYWRIGHT_BROWSERS_PATH=C:\Users\qwerkilo\AppData\Local\Temp\opencode\pw-browsers`.
- Walkthrough smoke: `node scripts/verify-walkthrough.js walkthrough.html` (same Playwright env; launches Chromium with `--allow-file-access-from-files`; 14 checks: walk mode ready, 2.10 m camera y, north-gate start/facing, one local GLB request, 0 external requests, return link, no-WebGL fallback). `verify.py` runs it as part of the page seam.
- Real-browser evidence: `node scripts/browser-review.js gzwpc-showcase.html --shots=docs/browser-evidence` (same `PLAYWRIGHT_PATH`/`PLAYWRIGHT_BROWSERS_PATH`; currently **48 checks**, writes `report.json` + screenshots with repo-relative `page`/`outDir` paths). Chromium D3D11/ANGLE flags live in `scripts/chromium-launch.js` (Windows-only default, opt out with `SHOWCASE_DISABLE_D3D11=1`, extra flags via `SHOWCASE_CHROMIUM_GPU_ARGS`).
- Gallery font: `scripts/prepare-images.py` uses the tracked build-time fixture `scripts/fonts/DroidSansFallbackFull-subset.ttf` (14,596 bytes, 75 glyphs, Droid Sans Fallback subset, Apache-2.0; source/regeneration in `scripts/fonts/README.md`, license in `scripts/fonts/LICENSE-Apache-2.0.txt`). `--font PATH` or `SHOWCASE_FONT` still overrides for local experiments. The font is never loaded by the delivered page; the subset renders byte-identically across Windows/Linux/CI (Pillow 12.3.0 pinned in CI).
- Sign PNGs are pre-baked in `assets/signs/`; regenerate only when sign text/size/colour changes: `python scripts/texture-glb.py --regen-signs --font <CJK font>`. Normal rebuilds need no CJK font.
- CI: `.github/workflows/verify.yml` has three jobs. `verify` (Ubuntu 24.04, Python 3.12, Node 24, Pillow 12.3.0, `npm ci`, `npm run check:viewer`, Playwright 1.58.0 Chromium) runs `verify.py` (180 checks). `rebuild-drift` (windows-latest, Python 3.14, Node 24, Pillow 12.3.0) runs `scripts/rebuild.py --check` byte-exact: Pillow's PNG/zlib compression differs between Windows and Linux for the same pixels (WebP/gallery bytes match), so only the Windows toolchain reproduces the canonical PNG → embedded-texture GLB → compressed GLB → page bytes. `browser-review` (windows-latest, Node 24, Playwright 1.58.0 Chromium) runs `scripts/browser-review.js` (48 checks) because headless Linux SwiftShader loses this page's WebGL context (the same limitation `verify.py` works around by hiding the canvas). Automated evidence is not the human 08 signoff. Windows Python subprocesses that call npx need `cmd /c npx` (`NPX` in verify.py/rebuild.py/compress-glb.py) because npx is a `.cmd` shim.

## Model and tooling

- `npx -y sculta-3d@0.4.6` is pinned (0.4.7 changed GLB bytes/determinism); it is only the Node launcher, and eval/export/render run in the sculta-3d 0.4.6 Rust/WASM engine (or the equivalent sculta MCP tools). Never reimplement the DSL, eval, export or render in JS/Python.
- `gzwpc.sculta` is the campus scene. `gate.sculta`, `library.sculta` and `teach-closeup.sculta` are independent close-ups; sculta has no include, so shared C-kit changes must be mirrored in every scene that copies them.
- `scripts/showcase-meta.json` is the single source for parts/instances/GLB/page/hotspot/gallery stats; read it instead of hardcoding counts.
- Never hand-edit generated artifacts: `gzwpc.glb`, `gzwpc.compressed.glb`, `gzwpc-*.png`, `gzwpc.svg`, close-up GLB/PNG files, `assets/gallery/*.webp`, `gzwpc-showcase.html`, `index.html`, `docs/browser-evidence/*` (regenerate via the scripts).
- Static sculta renders use a fixed studio light (only `--view`/`--size`); `scripts/grade-renders.py` is the only colour bridge and must cover all 7 formal PNGs, including `gzwpc-quad.png`. Do not claim light-position parity with the WebGL viewer. Static renders/gallery show geometry and solid colours only; bitmap textures and CJK signs are GLB/WebGL-only.
- Viewer runtime/accessibility facts: on-demand rendering (no idle rAF), static shadow maps refreshed only on load/lighting changes, WebGL context-loss notice + restore/reload fallback, adaptive quality (desktop high DPR cap 2 / 2048² PCFSoft; constrained/mobile low DPR cap 1.5 / 1024 PCF; override with URL query `?quality=low`/`?quality=high` or `window.CAMPUS_VIEWER_QUALITY = 'low'`; browser-review sets the window global). Page respects `prefers-reduced-motion`, exposes viewer region/canvas/hotspot ARIA with `aria-live` panel, keyboard-operable hotspots/gallery and a focus-trapped lightbox with focus return. Sign bitmap materials are single-sided (`doubleSided=false`); do not restore mirrored back faces. Keep these when touching `scripts/campus-viewer.js` or `scripts/showcase-template.html`, then rebuild the viewer bundle/page and browser evidence.
- `research/` photos are reference-only, not redistributed in the page and not cropped into textures; provenance/usage note for the 17 root research images is in `research/README.md`. Keep image bytes unchanged. Do not touch legacy `flange.*` files without separate confirmation.

## Layout and page facts

- Sole layout sources: `research/gzwpc-photos/campus-plan-official-correct.jpg` (right-north, read north-up) and `research/gzwpc-photos/campus-3d-map-official.jpg` (official 3D map labels). The real campus is ~300×480 m portrait; ADR 0005 records the correction; the old 420×320 landscape and web-research zone positions are obsolete. Read relative directions from the maps themselves — a summary's NE/SE is not evidence, and a missing label is not absence. The 2026-12-16 cleanup removed the admin building, library-side activity centre, dorm-row training centre, canteen 3 and all corridor segments; do not reintroduce them from old summaries (ADR 0007). Compare against `docs/plan-correction-0*-compare.png`.
- Keep unverified items marked, never asserted: east/west gate form, canteen exterior, statue identity, etc. The admin building, library-side activity centre, dorm-row training centre, canteen 3 and all corridor segments were removed on 2026-12-16 (ADR 0007) and must not return without new plan/photo evidence. Research gaps are listed in `research/gzwpc-campus-plan-corrections.md` and README's evidence-grades table; keep `[V]`/`[I]`/`[?]` grades.
- The page is one offline file, ≤10 MiB (currently 6.12 MiB; ADR 0006 relaxed the old hard cap but current size stays below 10 MiB), with a Meshopt GLB and embedded decoder, 7 hotspots, 5 gallery images, 0 external requests; acceptance runs over `file://`. Keep the 示意 · 非测绘 statement and the statue/pond caveats when editing copy. Do not replace the static sculta gallery with WebGL screenshots.
- GitHub Pages homepage: root `index.html` mirrors `gzwpc-showcase.html` byte-for-byte, with `.nojekyll`; Pages has no build step.
- Headless Chromium/SwiftShader can lose WebGL, so `verify.py` hides the 3D canvas for layout screenshots. Headless 3D pixels are not acceptance; the 08 real-browser walkthrough (`docs/gzwpc-walkthrough-08.md`, `.scratch/gzwpc-showcase-delivery/issues/08-real-browser-walkthrough.md`) remains `ready-for-human`. Automated browser-review checks (48) are evidence, not human signoff; the human still judges visuals and fps in a real desktop/phone browser.

## Git and delivery

- `origin` is `https://github.com/qwerkilo/sculta-demo` (HTTPS, not SSH); `main` is the Pages branch. Work lands on the feature integration branch (currently `integration/local-mcp-skills-optimization`; previous deliveries used `integration/gzwpc-showcase-delivery`) through `ticket/*` branches in temp worktrees under `C:\Users\qwerkilo\AppData\Local\Temp\opencode\gzwpc-*`, merged `--no-ff`; then point `main` at integration and push both. No force-push or history rewrite.
- This checkout has **no configured git hooks** (`core.hooksPath` unset; no post-commit/post-merge/post-checkout auto-sync automation). `.git/info/exclude` has no project entries; `assets/campus-viewer.bundle.js` is **tracked**, not excluded. `.gitignore` already ignores `node_modules/`, `.verify/`, `.rebuild/`, `__pycache__/`, `.codegraph/`. After bulk edits, run `codegraph sync` manually if you use CodeGraph.
- After pushing `main`, GitHub Pages can keep serving the previous build for minutes; compare the live page's byte size/sha with local `index.html` before handing a walkthrough or claiming delivery complete.
- Keep build tools out of the repo tree: npm packages live in gitignored `node_modules/` (repo root) for this checkout; Playwright and browser binaries live in temp dirs (`PLAYWRIGHT_PATH`, `PLAYWRIGHT_BROWSERS_PATH` on Windows; runner temp in CI). Do not assume Linux-only `/mnt/sdcard` or `/root` paths exist on this checkout.

## CodeGraph

- The main checkout `F:\sculta-demo` is indexed at `.codegraph/` (9 code files under `scripts/`). Temp worktrees do not carry the gitignored index; prefer `codegraph_explore` with `projectPath: F:\sculta-demo`, or run `codegraph explore "<query>"` from the main checkout, over grep/read loops. Run `codegraph sync` from the main checkout after edits made outside git.
