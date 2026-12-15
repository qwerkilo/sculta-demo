# 06: 教学组团：报告厅与阶梯课室收口

**What to build:** 在不移动报告厅、阶梯课室和五段连廊的前提下，让教学组团东端的报告厅与阶梯课室呈现照片中的阶梯屋面、百叶/玻璃层带与第四道屋面节奏，并同步到教学特写三联图场景。

**Blocked by:** 01: 验收基线：本地贴图 URL 与第一轮对账

**Status:** resolved

- [ ] 报告厅与阶梯课室保持官方平面图楼位、朝向与连廊接口不变，不侵占道路或庭院。
- [ ] 报告厅出现更清楚的多级阶梯屋面板块与百叶/高窗层带节奏，入口雨棚关系保持清晰。
- [ ] 三间阶梯课室增加第四道屋面带或等效阶梯屋面节奏，体量与高度仍在既有包络内。
- [ ] 共享 C 构件变化同步镜像到教学特写场景与主场景；教学图集重建后仍与实际几何一致。
- [ ] 新屋面与立面特征有验收守卫；全部生成制品与元数据重建并保持一致。
- [ ] 完整验收与重建漂移检查通过，真实浏览器与教学三联图中复核。

## Comments

- Merged `ticket/06-teaching-report-hall` at `096b0e1` into `integration/gzwpc-research-photo-refinement` via `--no-ff` merge `69bd288` (no conflicts).
- Built report hall 4-step cascading roof plates topping at 11.25 m (≤11.6 m), north/south high louver bands plus mid louver transom, vents moved onto the third terrace.
- Stepped wing `step_4_roof` at z 9.9–10.45 gives 4 parallel roof bands; classroom bodies untouched.
- Mirrored identically in `teach-closeup.sculta`; teach gallery rebuilt.
- Guards: `model.teaching_roofs` plus closeup mirror check in `teach_closeup_layout`.
- Deferred note: louver rhythm inferred [I]; fourth band is a raised strip within the existing wing footprint.
- `python3 scripts/verify.py`: PASS (131 checks).
- `python3 scripts/rebuild.py --check`: MATCH.
- Rebuilt stats: 750 parts / 2262 insts / 6480 KB GLB / 3227 KB compressed / 6.74 MiB page.
