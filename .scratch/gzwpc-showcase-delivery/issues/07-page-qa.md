# 07: 页面内容与响应式 QA

**What to build:** 用最终模型与图集收口展示页：图集说明与实际视角一致；热点文案与调研结论一致，宿舍热点列全八栋名称；桌面宽布局与手机单栏、≥44px 触控目标、无横向滚动；加载态与无 WebGL 回退清楚；离线、体积与性能达标。同步更新项目说明与需求文档。

**Blocked by:** 06: 景观 + 雕塑 + 配景

**Status:** resolved

- [ ] 图集四张图的说明与视角一致；热点文案无夸大；宿舍热点列全八栋名称。
- [ ] 桌面与手机布局完整；手机单栏、触控目标 ≥44px、无横向滚动、文字可读。
- [ ] 加载态、无 WebGL 回退、查看器初始化失败提示均清楚；图集在回退时仍可用。
- [ ] 页面 `file://` 冒烟绿：零报错、7 热点、4 图、交互正常、无外部请求、≤10 MB。
- [ ] 项目说明与需求文档更新；「先展示后模型」被调研修正为「先修正 P0」的记录保留。

## Comments

- **Merged:** `ticket/07-page-qa` (`22bc96a`) → `integration/gzwpc-showcase-delivery` via merge commit `5a1c5606d141a13949a2ea6c8ec43cfb34c0cdc9`; no conflicts (ticket branched at the then-current integration head `4e0f6f7`). Model/render artifacts and the ticket 01–06 harness stay intact; page, template, bundle and docs changes come from the ticket.
- **Verified:** `python3 scripts/verify.py` in the main repo (`/mnt/sdcard/Download/sculta-demo`) → **PASS (62 checks: 15 model + 43 page + 3 build/size + 1 artifact hash)**, exit 0.
  - model: parts=229, insts=300, glb=816 KB (836,068 bytes), bbox 420.0 × 32.4 × 320.0; lint 0 errors, strict eval ok=True; 192 required landmark parts; gate 36 parts / 71 insts; library 30 parts / 10 insts.
  - page: **2.80 MiB (2,935,760 bytes; limit 10 MiB)**, 7 hotspots, 4 gallery images 1793×915 / 1621×1251 / 1793×1083 / 1793×935, viewer ready, 0 page errors, 0 console errors, 0 external requests.
  - mobile 390×844: viewer ready, single column, no horizontal scroll (390/390), 25 visible controls all ≥44 px, 7/7 hotspots inside the stage, tap interactions/lightbox pass, 0 page errors, 0 external requests.
  - no-WebGL fallback: message “查看器初始化失败。请使用支持 WebGL 的浏览器打开；下方图集仍可正常查看。”, reset/toggle disabled, 3D hint hidden, 4 gallery images and lightbox still usable, 0 unhandled page errors.
  - screenshots: `.verify/screenshots/desktop-1440x900.png`, `mobile-390x844.png`, `fallback-no-webgl.png` (copied to `/tmp/opencode/gzwpc-walkthrough-screens/` before worktree removal).
- **Red→green:** the ticket's new page seam was red first — running the merged 43-check harness against the pre-ticket page (`4e0f6f7:gzwpc-showcase.html`) reproduces exactly **8 failures**, all now green: `content-captions`, `content-caveats`, `mobile-hotspot-frame`, `mobile-single-column`, `mobile-touch-targets`, `mobile-lightbox`, `mobile-readable`, `fallback-controls`. Fixes: gallery captions now name the actual viewpoints (south sports side / top view north-up / Shilian Road side / training centre on the right); people/cars caveat added; mobile nav visible with all hotspots framed inside the stage; touch targets raised to ≥44 px (hotspots, legend, 44×44 lightbox close); 13 px readable text; fallback disables reset/toggle and hides the 3D hint.
- **Docs/walkthrough:** `docs/gzwpc-walkthrough-08.md` added with the real-browser checklist; it points at the merged single file `/mnt/sdcard/Download/sculta-demo/gzwpc-showcase.html` (`file://` direct open, no local server). README and `docs/sculta-demo-requirements-design.md` updated; page stats and README show **229/300/816 KB**, page 2.80 MiB ≤ 10 MB, and the “先展示后模型 → 先修正 P0” research correction is retained.
- **Ticket 08:** remains `**Status:** ready-for-human` and untouched; not started or resolved by this merge.
