# 05: 最终验证与 08 交接

**What to build:** 对全校 C + 压缩 + 光影做最终验证：lint/strict、全楼命名部件、压缩 GLB 解析、页面 ≤10 MB、无外部请求、7 热点、5 图、桌面/手机/无 WebGL；更新 README、需求文档、ADR 0004；把 08 指向最终页面。

**Blocked by:** 04: 全校 C + 光影页面：图集/热点/07 QA

**Status:** resolved

- [ ] 模型 lint/strict 通过；全楼 C 部件与压缩 GLB 检查全绿。
- [ ] 页面 ≤10 MB、无外部请求、7 热点、5 图、桌面/手机/无 WebGL 通过。
- [ ] `rebuild.py --check` MATCH；压缩前后体积记录。
- [ ] README、需求文档、ADR 0004 更新；08 走查清单指向最终页面。
- [ ] 08 仍为 ready-for-human，未开始；09/10 未动。

## Comments

- **Merged:** `ticket/allc-05-final-verify-docs` (`e17305471641ab9bb8517161795142785e16ec17`) → `integration/gzwpc-showcase-delivery` (head `104c7f9769740bc97bdef1ef86d31135180d19c4`) via merge commit `104c7f9` (`--no-ff`); **no conflicts**, and `e173054` is confirmed an ancestor of the integration head. The ticket brought only docs (README, requirements doc, ADR 0004, walkthrough-08); the all-C model (`gzwpc.sculta`, `gzwpc.glb`), compression (`gzwpc.compressed.glb`, decoder bundle), gallery assets, page, verify/rebuild harness, spec and other tickets are untouched.
- **Final verification on the merge head:** `python3 scripts/verify.py` → **PASS (102 checks)**, exit 0 — model 35 + lighting 5 + page 61 + artifacts 1. `python3 scripts/rebuild.py --check` → **RESULT: MATCH** (model, four close-up renders, five WebP gallery images and the single-file page rebuild byte-identically from the current sources).
  - model: parts=**640**, insts=**1904**, `gzwpc.glb` **4181 KB** (4,281,824 bytes), bbox **420.0 × 32.4 × 320.0 m**; lint 0 errors (2040 warnings), strict eval ok=True, 286 required parts present, all A/C/gate/landscape checks green.
  - page: **4,529,951 bytes (4.32 MiB)** ≤10 MB, **7 hotspots**, **5 gallery images** (1793×915, 1621×1251, 1793×955, 1793×935, 2000×1500), viewer ready, stats 640/1904/1451 KB and source 4181 KB shown on the page; embedded GLB 1,485,336 bytes byte-identical to `gzwpc.compressed.glb`.
  - compression: `gzwpc.compressed.glb` **1451 KB (1,485,336 bytes, 35% of source)**, extensions `EXT_meshopt_compression` + `KHR_mesh_quantization` (glTF-Transform v4.5.1), MeshoptDecoder + inline wasm embedded, `file://` offline load with **0 external requests**.
  - desktop 1440×900, mobile 390×844 (touch, 26 controls ≥44 px, 7/7 hotspots in stage, no horizontal scroll) and no-WebGL fallback (explicit message, controls disabled, 5-image gallery/lightbox usable) all PASS; **0 page errors**; screenshots in `.verify/screenshots/`.
- **Docs outcome:** `README.md` records the final numbers (640/1904, 4181 KB → 1451 KB, 4.32 MiB, 102 checks, MATCH); `docs/sculta-demo-requirements-design.md` reflects the merged all-C page; `docs/adr/0004-all-c-compressed-lighting.md` stays **accepted**, finalized **2026-12-14**, with an **Outcome** section (page below the 7–8.5 MB target because compression beat the estimate, C detail not reduced; deviation/limitation list kept); `docs/gzwpc-walkthrough-08.md` points at the final all-C page and keeps the real-browser-only caveats.
- **Ticket 08 handoff:** page `/mnt/sdcard/Download/sculta-demo/gzwpc-showcase.html` (4.32 MiB all-C + compressed + lighting, 7 hotspots, 5 images); checklist `docs/gzwpc-walkthrough-08.md` (desktop / mobile / optional no-WebGL sections, symptom log and acceptance verdict). Ticket 08 remains **`**Status:** ready-for-human`**, untouched, with `Blocked by` including `gzwpc-all-c-lighting/05`; this merge did not start, check or resolve it. Tickets 09/10 remain `ready-for-agent`, untouched.
- **Worktree:** `/tmp/opencode/gzwpc-allc-wt-05` was clean at `e173054` and removed with `git worktree remove` (no force). Branch `ticket/allc-05-final-verify-docs` retained. Integration tree left clean on `104c7f9` plus this tracker commit.
- **Post-review corrections (`ticket/allc-review-fixes`, 2026-12-14):** the all-C review raised 17 standards/spec findings; the fixes changed the model (pool/track C kit inside the P0 footprints) and the harness/docs. Rebuilt numbers supersede the ticket-05 snapshot above: **654 named parts / 1904 instances**, 2558 GLB nodes / 406 meshes, lint 0 errors (2053 warnings), 300 required landmark parts, source `gzwpc.glb` **4,415,736 bytes (4312 KB)**, `gzwpc.compressed.glb` **1,517,972 bytes (1482 KB, 34.4%)**, page **4,578,784 bytes (4.37 MiB)**; `verify.py` **102 checks PASS** and `rebuild.py --check` **MATCH** re-run on the corrected tree. Grade now covers 7 formal renders incl. `gzwpc-quad.png`; the viewer test-only `userData.lighting` marker is gone; gate caveat now states the schematic pier/soffit/lamp vocabulary; before/after evidence is `docs/lighting-before-after.png`. 08 remains untouched/ready-for-human.
