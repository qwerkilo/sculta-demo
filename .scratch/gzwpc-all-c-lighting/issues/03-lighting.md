# 03: 光影优化：viewer + 图集

**What to build:** 优化查看器光影（柔和阴影/PCFSoft、ACES 色调映射、主光/辅光/半球光、接触阴影、曝光、背景），并统一静态图集的光位与色温；重建 5 张图集。输出 before/after 对比证据；不引入会拖垮手机的 postprocessing。

**Blocked by:** 02: GLB 压缩 + 单文件页面 ≤10 MB

**Status:** resolved

- [ ] viewer 阴影更柔和、暗部有层次、主体与地面有接触阴影；色调映射/曝光统一。
- [ ] 刻度/地标在光影下仍可读；热点与地标不被阴影遮挡。
- [ ] 5 张图集使用统一光位/色温，与 viewer 观感一致；before/after 截图记录。
- [ ] 页面仍 ≤10 MB、无外部请求；手机/无 WebGL 检查不回归。
- [ ] 性能风险记录，留给 08 真机确认；不做高风险后处理。

## Comments

- **Merged:** `ticket/allc-03-lighting` (`c2228407cda1abd70643d10fe8eabbdce3921178`) → `integration/gzwpc-showcase-delivery` via merge commit `83b9143224bf45c937854d684e1ad75f4fc3667e`; no conflicts (the branch sat exactly on the then-current integration head `1c68329`, so the merged tree is identical to the ticket tip; `--no-ff` kept the ticket and merge commits distinct). The all-C model, compression pipeline, spec and other tickets were untouched by the merge.
- **Verified:** `python3 scripts/verify.py` in the main repo (`/mnt/sdcard/Download/sculta-demo`) → **PASS (98 checks)** (model 35 + lighting 5 + page 57 + artifacts 1), up from 92 at ticket 02; 0 page errors, 0 external requests, 0 failed requests.
  - lighting: `lighting.viewer-source` (ACES + PCFSoft 2048² + key/fill/hemi + contact shadow + viewer backdrop/fog, no test-only scene flag) and `lighting.viewer-bundle` (shipped bundle carries `ACESFilmicToneMapping`, `toneMappingExposure`, `shadowMap`, named lights, `contact-shadow`, `stage-backdrop`) both PASS; `gallery.rebuild` confirms the five WebP regenerate byte-identically from the tracked graded renders and that all 7 formal renders (incl. quad) are graded; `gallery.files` five images; `gallery.paper` shared warm paper background on all five.
  - model: parts=640, insts=1904, glb=4181 KB; lint exit 0, strict eval ok=True — unchanged from ticket 02.
  - page: **4.32 MiB (4,529,095 bytes**; limit 10 MiB), 7 hotspots, 5 gallery images 1793×915 / 1621×1251 / 1793×955 / 1793×935 / 2000×1500, embedded GLB 1,485,336 bytes byte-identical to `gzwpc.compressed.glb` (Meshopt + quantization), meshopt decoder + inline wasm embedded, stage-backdrop gradient check; desktop 1440×900 / mobile 390×844 (26 touch targets ≥44 px) / no-WebGL fallback all green; viewer ready in desktop and mobile passes.
  - repo: `artifacts.unchanged` PASS; `python3 scripts/rebuild.py --check` → **RESULT: MATCH (canonical rebuild is byte-identical to tracked artifacts)**, including the five graded gallery WebP and the 4.32 MiB page.
- **Viewer lighting (`scripts/campus-viewer.js`):** ACES Filmic tone mapping at exposure 1.0; PCFSoft 2048² shadow map over a wider ±360 m ortho frustum (`bias -0.0005`, `normalBias 0.05`); warm key `0xfff1d6` 2.65 at (280, 520, -240), cool fill `0xd9e6f2` 0.72 at (-300, 210, 300), hemisphere `0xe7eff7`/`0x8a7458` 1.12; procedural 256 px contact shadow under the plinth (1.24× footprint, 0.62 opacity, no SSAO); procedural paper→horizon backdrop plus warm key glow and `Fog(0xf0e6d6, 800, 2800)`; the stage CSS reuses the same gradient so the no-WebGL fallback keeps the same colour family. No bloom/SSAO or other postprocessing; the 2048² PCFSoft shadow map (same cost class as ticket 02) is the main mobile risk, left to ticket 08's real-device check.
- **Gallery grade:** `scripts/grade-renders.py` applies one deterministic grade (exposure 1.0, contrast 1.025, warm white balance 1.025/1.0/0.945) to the seven formal renders (main ISO/top/quad, gate, library, teach iso/top) before `prepare-images.py` cuts the five WebP; the quad is graded but not used as a gallery image. sculta 0.4.6's `render` has a fixed studio light (only `--view` / `--size`), so the static light position cannot be moved to match the viewer exactly — a documented renderer limitation, not an omission. Rebuild order is now renders → grade → gallery → page, and `--check` reproduces all of it. Before/after evidence: `docs/lighting-before-after.png`.
- **Page copy / handoff — ticket 04:** the page copy is still the A+C wording — meta description “A 级全校立面/屋顶细节与 C 级教学组团近景” and footer “A 级全校 + C 教学切片” — deliberately untouched here. Ticket 04 should reword to the all-C + lighting page, recheck 7 hotspots / 5 images / 07 desktop, mobile and no-WebGL, and update the 08 walkthrough; the page is 4.32 MiB and the compressed GLB, decoders and gallery grade come along with the rebuild.
- **Known headless note:** under SwiftShader the desktop pass may log `THREE.WebGLProgram ... VALIDATE_STATUS false` console errors (one ticket-03 run recorded 3; the final review run recorded 2: `wall_white` and `MeshBasicMaterial`). They are environment-dependent, not page errors (`page-errors` stays 0), and every check passes; the headless canvas is not a visual acceptance anyway. The all-C review fixes removed the fixed 2/3 count from README and describe the range instead; real-device look stays with ticket 08.
