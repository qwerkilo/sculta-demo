# 05: 高模最终验证与文档

**What to build:** 对 A 全校 + C 切片做最终模型/页面验证：lint/strict、命名部件、连廊段、页面体积、离线性、热点/图集、手机/无 WebGL；重出 A 总览/顶视与 C 近景/连廊渲染；更新 README、需求文档与 ADR 状态；把 08 走查指向高模版页面。

**Blocked by:** 04: 高模页面：A 全校 + C 切片、图集与 07 QA

**Status:** resolved

- [ ] 模型 lint/strict 通过；A/C 命名部件与五段连廊断言全绿。
- [ ] 页面 ≤10 MB、无外部请求、7 热点、图集完整、桌面/手机/无 WebGL 检查通过。
- [ ] A 总览/顶视、C 近景/连廊渲染重出，与调研照片/平面图对照记录。
- [ ] README、需求文档、ADR 0003 状态更新；08 走查路径指向高模版页面。
- [ ] 08 工单的 Blocked by 指向本工单；08 仍为 ready-for-human，未开始。

## Comments

- **Merged:** `ticket/hd-05-final-verify-docs` (`a5989742a960a7b75c25eacf66600eb4f112c482`) → `integration/gzwpc-showcase-delivery` (then head `bdc3d1f46c3f3d631eb3ba9d66cdcde37382d516`) via merge commit `82f6b235e17819b77aa9437531e5b396eae9d7bf` (`--no-ff`); **no conflicts**. The ticket brought only docs (README, requirements doc, ADR 0003, walkthrough-08); `gzwpc.sculta` / `gzwpc.glb` / pages / harness were untouched, so the ticket 01–04 A+C model and page are preserved byte-for-byte.
- **Final verification on the merge head:** `python3 scripts/verify.py` → **PASS (72 checks)**, exit 0 — model 25 + page 46 + artifacts 1.
  - model: parts=**422**, insts=**1899**, `gzwpc.glb` **2969 KB**, bbox **420.0 × 32.4 × 320.0 m**; lint 0 errors (1904 warnings), strict eval ok; 286 required parts present; all A-level checks (`a_detail`/`a_dorm`/`a_canteen`/`a_gym`/`a_west`/`a_gates`/`a_landscape`) and C checks (`c_detail`/`corridors`: cor_1b 31.6 m, cor_2 26.5 m, cor_3 28.6 m, 4.5 m columns) PASS.
  - close-ups: gate 48 parts / 71 insts; library 37 / 210; teach-closeup 148 / 1073.
  - page: **6.19 MiB** (6,492,748 bytes; hard limit 10 MiB), **7 hotspots**, **5 gallery images** (1793×915 / 1621×1251 / 1793×955 / 1793×935 / 2000×1500), viewer ready, content stats 422/1899/2969 KB match the embedded GLB, **0 external requests / 0 page errors**; all 5 `assets/gallery/*.webp` bytes are embedded in the tracked page exactly, and `artifacts.unchanged` PASS (fresh build/renders reproduce tracked artifacts).
  - desktop 1440×900 / mobile 390×844 (touch) / no-WebGL: single column, no horizontal scroll (390/390), **26 controls ≥44 px**, 7/7 hotspots inside the stage, lightbox/toggle/reset pass; fallback shows the explicit message with the 5-image gallery and lightbox still usable; screenshots desktop/mobile/fallback captured.
- **Docs outcome:** README (72-check final state, 6.19 MiB, gate/C close-ups), `docs/sculta-demo-requirements-design.md` (5-image/422/1899/2969 KB final numbers, known limits, ticket 08 next step), `docs/adr/0003-high-detail-a-campus-c-slice.md` → **Status: accepted (final, 2026-12-13)** with an Outcome section, and `docs/gzwpc-walkthrough-08.md` now points at the high-detail 6.19 MiB page. Page is within the **≤10 MB** requirement (slightly below the 7–9 MB estimate; C detail was not reduced).
- **Ticket 08 handoff:** page `/mnt/sdcard/Download/sculta-demo/gzwpc-showcase.html` (6.19 MiB, high-detail A+C, 5 images); checklist `docs/gzwpc-walkthrough-08.md`. Ticket 08 remains **`**Status:** ready-for-human`**, untouched, with `Blocked by` including `gzwpc-hi-detail/05`; this merge did not start, check or resolve it.
- **Worktree:** `/tmp/opencode/gzwpc-hd-wt-05` was clean and removed with `git worktree remove` (no force). Final walkthrough screenshots copied to `/tmp/opencode/gzwpc-walkthrough-screens/` (`desktop-1440x900.png`, `mobile-390x844.png`, `fallback-no-webgl.png`) before removal. Branch `ticket/hd-05-final-verify-docs` retained.
