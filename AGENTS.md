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

- Rebuild all tracked artifacts: `python3 scripts/rebuild.py` — the only supported way to refresh `gzwpc.glb`, renders, gallery, page and `showcase-meta.json`.
- Full acceptance: `python3 scripts/verify.py` (model + page seams, writes `.verify/`). `--skip-page` is the fast model/layout loop; `--skip-model` is the page seam only; `--page FILE` tests an existing page.
- Drift check: `python3 scripts/rebuild.py --check` must be `MATCH`. It stages in `.rebuild/` and never writes tracked files.
- Page only: `python3 scripts/build-showcase.py --out gzwpc-showcase.html`.
- GLB compression only: `python3 scripts/compress-glb.py` (pinned gltf-transform meshopt; deterministic).
- Page smoke: `node scripts/verify-page.js <page> --parts=N --insts=N --glb-kb=N --source-glb-kb=N`. Playwright defaults to `/root/pw/node_modules/playwright`; override `PLAYWRIGHT_PATH`.
- Real-browser evidence: `node scripts/browser-review.js gzwpc-showcase.html --shots=docs/browser-evidence` (same `PLAYWRIGHT_PATH`); Chromium D3D11 flags live in `scripts/chromium-launch.js` (Windows-only default, opt out with `SHOWCASE_DISABLE_D3D11=1`, extra flags via `SHOWCASE_CHROMIUM_GPU_ARGS`).
- Sign PNGs are pre-baked in `assets/signs/`; regenerate only when sign text/size/colour changes: `python3 scripts/texture-glb.py --regen-signs --font <CJK font>`.
- Viewer bundle: edit `scripts/campus-viewer.js`, then esbuild from `/root/viewer-build` (commands in README). Keep node_modules and executables off `/mnt/sdcard` — the mount has no exec bits.
- CI: `.github/workflows/verify.yml` runs the full `verify.py` on push to `main`/`integration/**` and PRs (Playwright, Droid CJK font, Pillow 12.3.0, npx sculta).

## Model and tooling

- `npx -y sculta-3d@0.4.6` is pinned (0.4.7 changed GLB bytes/determinism); it is only the Node launcher, and eval/export/render run in the sculta-3d 0.4.6 Rust/WASM engine (or the equivalent sculta MCP tools). Never reimplement the DSL, eval, export or render in JS/Python.
- `gzwpc.sculta` is the campus scene. `gate.sculta`, `library.sculta` and `teach-closeup.sculta` are independent close-ups; sculta has no include, so shared C-kit changes must be mirrored in every scene that copies them.
- `scripts/showcase-meta.json` is the single source for parts/instances/GLB/page/hotspot/gallery stats; read it instead of hardcoding counts.
- Never hand-edit generated artifacts: `gzwpc.glb`, `gzwpc.compressed.glb`, `gzwpc-*.png`, `gzwpc.svg`, close-up GLB/PNG files, `assets/gallery/*.webp`, `gzwpc-showcase.html`, `index.html`.
- Static sculta renders use a fixed studio light (only `--view`/`--size`); `scripts/grade-renders.py` is the only colour bridge and must cover all 7 formal PNGs, including `gzwpc-quad.png`. Do not claim light-position parity with the WebGL viewer.
- CJK gallery text needs a font: `prepare-images.py` auto-discovers one; override with `--font` or `SHOWCASE_FONT`.

## Layout and page facts

- Sole layout sources: `research/gzwpc-photos/campus-plan-official-correct.jpg` (right-north, read north-up) and `research/gzwpc-photos/campus-3d-map-official.jpg` (official 3D map labels). The real campus is ~300×480 m portrait; ADR 0005 records the correction; the old 420×320 landscape and web-research zone positions are obsolete. Read relative directions from the maps themselves — a summary's NE/SE is not evidence, and a missing label is not absence (the 3D map added the training centre). Compare against `docs/plan-correction-0*-compare.png`.
- Keep unverified items marked, never asserted: admin facade, east/west gate form, canteen exterior, corridor elevation/openness, statue identity. Research gaps are listed in `research/gzwpc-campus-plan-corrections.md`.
- The page is one offline file, ≤10 MiB, with a Meshopt GLB and embedded decoder, 7 hotspots, 5 gallery images, 0 external requests; acceptance runs over `file://`. Keep the 示意 · 非测绘 statement and the statue/pond caveats when editing copy.
- GitHub Pages homepage: root `index.html` mirrors `gzwpc-showcase.html`, with `.nojekyll`; Pages has no build step.
- Headless Chromium/SwiftShader can lose WebGL, so `verify.py` hides the 3D canvas for layout screenshots. Headless 3D pixels are not acceptance; the 08 real-browser walkthrough (`docs/gzwpc-walkthrough-08.md`) is. For the 3D pass, open the page in the user's real browser (Kimi WebBridge) and capture screenshots/console; the human still judges visuals and fps.

## Git and delivery

- `origin` is `git@github.com:qwerkilo/sculta-demo.git`; `main` is the Pages branch. Work lands on `integration/gzwpc-showcase-delivery` through `ticket/*` branches in worktrees under `/tmp/opencode/gzwpc-*`, merged `--no-ff`; then point `main` at integration and push both.
- After pushing `main`, GitHub Pages can keep serving the previous build for minutes; compare the live page's byte size/sha with `index.html` before handing a walkthrough.
- Keep build tools in `/root` (`/root/viewer-build`, `/root/pw`, `/root/.cache/ms-playwright`), not in the repo.

## CodeGraph

Indexed at `.codegraph/` (9 code files under `scripts/`). Prefer `codegraph_explore` with `projectPath: /mnt/sdcard/Download/sculta-demo`, or `codegraph explore "<query>"`, over grep/read loops.

This working copy auto-syncs: a 5-minute automation plus `post-commit`/`post-merge`/`post-checkout` hooks (`core.hooksPath=/root/.config/sculta-demo-hooks`). After bulk edits outside git, run `codegraph sync`. The minified `assets/campus-viewer.bundle.js` is excluded via `.git/info/exclude`.
