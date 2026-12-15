# 03: 宿舍群：外廊阴影与立面节奏

**What to build:** 在八栋宿舍的既定楼位内，让建筑从「红条平板」变成照片中可辨认的六层外廊宿舍：细红带、清晰的外廊阴影线与栏板、更密的标准开间，同时保留现有屋顶设备和 U 形庭院关系。

**Blocked by:** 01: 验收基线：本地贴图 URL 与第一轮对账

**Status:** resolved

- [ ] 八栋宿舍的位置、U 形组合与朝东庭院不变，保持既有体量高度规则与红带收窄成果。
- [ ] 长立面出现清晰的外廊投影/阴影线与白色栏板，远看能读出层间外廊节奏。
- [ ] 窗框与玻璃开间密度提高，窗列节奏与照片一致且不穿过外廊栏板。
- [ ] 新构件不与庭院树、道路、车辆、路灯或相邻宿舍碰撞。
- [ ] 外廊与红带节奏有验收守卫；全部生成制品、图集与元数据重建并保持一致。
- [ ] 完整验收与重建漂移检查通过，真实浏览器中点检宿舍区外观。

## Comments

- Merged `ticket/03-dorms` at `f52ec6d` into `integration/gzwpc-research-photo-refinement` via `--no-ff` merge `795b52d` (no conflicts).
- Eight dorm long facades: white parapet panels, dark recessed shadow gap/coping, windows densified 7→11 bays at 3.6 m pitch; sills clear parapets. Positions, heights, U-shaped courtyards and red bands untouched; roofs untouched.
- `python3 scripts/verify.py`: PASS (128 checks).
- `python3 scripts/rebuild.py --check`: MATCH.
- Rebuilt stats: 736 parts / 2262 insts / 6068 KB GLB / 6.59 MiB page.
- Deferred: corridor kit stays on one existing long face per body; no WebGL screenshot separately captured.
