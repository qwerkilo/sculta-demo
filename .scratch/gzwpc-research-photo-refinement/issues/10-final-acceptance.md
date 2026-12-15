# 10: 收口验收：真实浏览器复核与文档同步

**What to build:** 对第二轮全部建模精修做最终收口：完整验收全绿、重建漂移检查一致、真实浏览器中完成 WebGL 贴图/标识/布局视觉复核，并同步文档与统计，让读者能准确理解完成内容、证据边界与静态渲染限制。

**Blocked by:** 02: 培训中心：竖向肋板与标识, 03: 宿舍群：外廊阴影与立面节奏, 04: 实训楼：庭院体量与叠层连桥, 05: 艺术楼：附楼、玻璃桁架桥与楼梯塔, 06: 教学组团：报告厅与阶梯课室收口, 07: 体育馆：薄屋面、密桁架与入口转角, 08: 入口地标：圆展厅体量与图书馆塔架, 09: 公共小项：活动中心、食堂、侧门、广场环与剩余标识

**Status:** resolved

- [ ] 完整验收脚本全绿，覆盖模型守卫、桌面/手机/无 WebGL 页面、离线请求、图集与制品检查。
- [ ] 重建漂移检查 MATCH；所有受跟踪制品均由规范重建流程生成，无手改。
- [ ] 真实浏览器复核通过：WebGL 贴图、中文标识、太亮/太暗、穿插、空白面板、热点与页面文案均检查并记录截图结果。
- [ ] 文档同步完成：GLOSSARY、ADR 0006 结果、设计文档、README、需求设计文档中的统计、体积、验证证据、已知限制与延后项一致。
- [ ] 文档明确记录：静态 sculta 渲染/图集只表现几何与纯色材质，位图贴图与中文标识只在 GLB/WebGL 可见；证据缺口仍保持 `[V]`/`[I]`/`[?]` 标注。
- [ ] 未决项（例如艺术楼附楼因用地限制、其他证据缺口）在规格或文档中有明确延后说明。

## Comments

Merged via `--no-ff` at merge commit `e6a983c02ba99448f1e8483f83cd9965c55c0d89` (source commit `43a50c0e1bc5c62ef7483539b01d56634bce390f` — `43a50c0` "docs(ticket 10): final acceptance, sign orientation fixes and doc sync").

- Final verification: `verify.py` PASS 137 checks; `rebuild.py --check` MATCH; stats 756 parts / 2262 insts / 6550 KB GLB / 3258 KB compressed / 6.79 MiB page / 7 hotspots / 5 images / 15 embedded textures / 372 UV primitives.
- Real-browser review: Chromium 148 Playwright over `file://` with WebGL, desktop 1440x900 + mobile 390x844 + no-WebGL fallback; 0 page/console/external/failed requests; 7 hotspots, 5 galleries; mobile scroll 390/390 targets >=44px. Screenshots captured to temp dirs.
- Fixes found during review: CJK sign UV mirroring corrected in `scripts/texture-glb.py`; mirrored English text on gate fixed in main scene `gzwpc.sculta` and `gate.sculta` close-up; generated artifacts rebuilt and committed.
- Docs updated: README, GLOSSARY, requirements design, modeling-research-refinement design doc, ADR 0006, page template (`scripts/showcase-template.html`), and `scripts/showcase-meta.json`.
- Static sculta render limitation recorded (only geometry + flat-colour materials; bitmap textures and CJK signs visible only in GLB/WebGL); deferred items (e.g. art-building annex land constraint, evidence gaps kept `[V]`/`[I]`/`[?]`) recorded in spec/docs.


## Code review

Merged via `--no-ff` at merge commit `b682560618411627a9004cd228e1350175a71a75` (source commit `79ff2a54f584bad84a6f0a74eb3854ab094b839e` -> `79ff2a5` "fix(review): harden texture pipeline, restore gym span and sync docs").

- All Standards/Spec review findings fixed: meta-driven template stats/dims; shared GLB reader/writer; preserved sign material factors; 7 pre-baked sign PNGs in `assets/signs/` (no rebuild font dependency); gym roof/body footprint restored to original 80 m span with corner clearance; staged-GLB texture seam guards and orientation checks for main/close-ups; recalibrated hotspot anchors; committed browser-review script + `docs/browser-evidence/` screenshots/report (18 checks); per-feature evidence-grade table; Windows-only D3D11 flags via `scripts/chromium-launch.js`; `verify.py` dedupe/helpers and membership sets.
- Final stats: `verify.py` PASS 148 checks; `rebuild.py --check` MATCH; 758 parts / 2262 insts / 6557 KB GLB / 3261 KB compressed / 6.83 MiB page / 7 hotspots / 5 images / 15 textures / 374 UV primitives.
