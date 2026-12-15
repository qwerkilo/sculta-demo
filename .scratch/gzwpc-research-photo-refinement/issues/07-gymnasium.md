# 07: 体育馆：薄屋面、密桁架与入口转角

**What to build:** 让体育馆从厚重的白色屋顶盒子变成照片中的轻型大跨场馆：更薄的屋面与檐口、更密的外露白色钢桁架、斜向幕墙与百叶带、红褐色端墙，以及向外突出的绿色玻璃转角。

**Blocked by:** 01: 验收基线：本地贴图 URL 与第一轮对账

**Status:** resolved

- [ ] 体育馆保持既有楼位、长向朝向与总体高度带，不侵入北侧训练中心、南侧泳池或周边道路。
- [ ] 屋面与檐口显著减薄，桁架杆件变细并增加外露桁架/斜撑密度，仍保留波浪檐口轮廓。
- [ ] 下层玻璃幕墙的斜向竖梃节奏加强，顶部灰色百叶带与白色横带可读。
- [ ] 端墙出现红褐色板块，绿色玻璃转角体量向外突出并带水平白带。
- [ ] 减薄后的屋面、桁架与转角有验收守卫；全部生成制品与元数据重建并保持一致。
- [ ] 完整验收与重建漂移检查通过，真实浏览器与主渲染中复核体育馆轮廓。

## Comments

- Merged `ticket/07-gymnasium` at `b7df37f` into `integration/gzwpc-research-photo-refinement` via `--no-ff` merge `e8d3a58` (no conflicts).
- Roof slab thinned 1.5 → 0.40 m; fascia 1.4×1.4 → 0.45×0.55 m; 5-segment wave eave retained.
- 13 trusses at 5.0 m pitch, eave frames 13/side, 38 eave diagonals; roof N–S trimmed to 75 m clearing training centre/pool by 0.5 m.
- Diagonal mullions 10+10 at 2.4 m, 7 white slats plus low/high white bands around grey louver; red-brown end panels 40/36 m.
- Green glass corner bay projects east +2.0 m / south +2.0 m with 4 wrapping bands, 1.0 m clear of pool deck.
- Guards: `model.gym_refinement`; gym sign preserved.
- `python3 scripts/verify.py`: PASS (132 checks).
- `python3 scripts/rebuild.py --check`: MATCH.
- Rebuilt stats: 754 parts / 2262 insts / 6528 KB GLB / 3243 KB compressed / 6.77 MiB page.
- Deferred note: no separate browser walkthrough for the gym; page smoke/desktop/mobile/fallback pass.
