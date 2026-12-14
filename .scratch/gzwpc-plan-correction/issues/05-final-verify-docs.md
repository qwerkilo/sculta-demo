# 05: 重排版最终验证与 08 交接

**What to build:** 对官方图重排版做最终验证：布局/朝向/边界/校门/分区守卫、lint/strict、全校 C、压缩 GLB、页面 ≤10 MB、7 热点、5 图、桌面/手机/无 WebGL、`rebuild.py --check`；更新 README/需求文档/ADR 0005；把 08 指向重排版页面。

**Blocked by:** 04: 重排版页面/特写/图集/07 QA

**Status:** resolved

- [ ] 模型 lint/strict 通过；布局/朝向/边界/校门/旧位置守卫全绿。
- [ ] 页面 ≤10 MB、无外部请求、7 热点、5 图、桌面/手机/无 WebGL 通过。
- [ ] `rebuild.py --check` MATCH；模型/压缩/页面体积记录。
- [ ] README/需求文档/ADR 0005 更新；08 清单/路径指向重排版。
- [ ] 08 仍为 ready-for-human，未开始；09/10 未动。

## Comments

- **Merged:** `ticket/plan-05-final-verify-docs` (`18cfbebfe6bf4e3957afb8d503910fee7066b158`, one docs commit on `5785781`) → `integration/gzwpc-showcase-delivery` as `--no-ff` merge **`bbcb00c04e915d2ba958b307339064f4860455d2`**; no conflicts. Integration head is now **`bbcb00c`**. Docs-only: `README.md`, `docs/sculta-demo-requirements-design.md`, `docs/adr/0005-official-plan-rebuild.md`, `docs/gzwpc-walkthrough-08.md` (+61/−20); no code, scene, artifact or tracker changes in the ticket commit.
- **Verified on `bbcb00c`:** `python3 scripts/verify.py` → **PASS (124 checks)** (model 50 + page 68 + lighting 2 + gallery 3 + artifacts 1), exit 0; `python3 scripts/rebuild.py --check` → **MATCH** (model, compressed GLB, 7 renders, 5 gallery images, page and homepage all byte-identical; stages only in `.rebuild/`).
  - model: **693 parts / 2004 insts**, bbox **300.0 × 32.4 × 480.0 m**, 326 required landmarks present, lint 0 errors, strict eval 0 warnings; source `gzwpc.glb` **4,385,964 bytes (4283 KB)**, `gzwpc.compressed.glb` **1,531,832 bytes (1496 KB, 34.9%)**; layout/orientation/boundary/gate/zone/old-position guards green; close-ups gate 70/74, library 42/214, teach 148/1076.
  - page: `gzwpc-showcase.html` **4,593,728 bytes (4.38 MiB ≤ 10 MB)**; `index.html` byte-identical (sha256 `18f9f505…49f2`), `.nojekyll` present and empty; **7 hotspots, 5 gallery images** (1793×915, 1029×1603, 1793×951, 1793×939, 2000×1500), 0 external requests, 0 page errors.
  - desktop 1440×900, mobile 390×844 touch (single column, 390/390 no h-scroll, 26 controls all ≥44 px) and no-WebGL fallback (message + disabled 3D controls + gallery/lightbox) all pass; screenshots in `.verify/screenshots/`.
- **Docs refreshed:** README records ticket 05 evidence and final sizes; requirements doc adds the plan-correction 01–05 section, final model/page stats and updated limitations; ADR 0005 is marked **accepted (final, 2026-12-14)** with an Outcome section (layout, artifacts, verification, remaining deviations); `docs/gzwpc-walkthrough-08.md` points at the relayout page and adds the ticket 05 baseline plus a “known deviations — do not misread” section.
- **Remaining deviations:** teaching C slice rides simplified massing (60×15 m bars, 34×14 m admin); corridor 1/2 lengths and corridor elevation/openness are schematic (old “8 m east + 41.6 m south” retracted); admin facade, east/west gates, canteen exterior and corridor elevations remain research gaps; static renders use a fixed studio light; in the street-side gate close-up the 24 m crescent partly hides the round hall (real occlusion, visible in overview/top). Page 4.38 MiB is below the 7–8.5 MB target but far below the 10 MB limit.
- **Scope:** ticket 08 remains **`ready-for-human`** (`Blocked by` and checklist untouched); 09/10 remain `ready-for-agent`; `spec.md` unmodified. No push, no `main`/Pages change.
