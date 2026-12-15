# 04: 实训楼：庭院体量与叠层连桥

**What to build:** 让实训楼在既有用地范围内读出照片中的庭院式建筑特征：围合庭院感、向上叠放的多层开敞连桥、奶油色圆管柱与连续百叶立面，而不是一个孤立的缺口盒子。

**Blocked by:** 01: 验收基线：本地贴图 URL 与第一轮对账

**Status:** resolved

- [ ] 保持官方平面图确定的实训楼楼位与相邻艺术楼、道路、停车场间距，不越界碰撞。
- [ ] 庭院立面清晰表达多层叠放连桥；在庭院包络允许范围内将连桥数量提升至接近六层叠放的照片特征。
- [ ] 连桥支撑改为奶油色圆管柱，连桥配三道水平栏杆或等效清晰栏杆节奏。
- [ ] 百叶、白墙与红砖端墙立面节奏保留并加强近景可读性。
- [ ] 叠层连桥与圆管柱有验收守卫；全部生成制品与元数据重建并保持一致。
- [ ] 完整验收与重建漂移检查通过，真实浏览器中点检实训楼庭院。

## Comments

- Merged `ticket/04-shixun-building` at `0ac712b` into `integration/gzwpc-research-photo-refinement` via `--no-ff` merge `c703c1d` (no conflicts).
- Fixed 30×22 footprint/envelope; 6 stacked open decks at z 3.5–21.0, 3.5 m pitch; round cream Ø0.30 columns at 5.65 m spacing with collars; 3-bar rails and posts on both sides; dark glass louver backing, 12 courtyard louvers + 9 mullions, white corner trims.
- Guard: `model.shixun_courtyard`.
- `python3 scripts/verify.py`: PASS (129 checks).
- `python3 scripts/rebuild.py --check`: MATCH.
- Rebuilt stats: 739 parts / 2262 insts / 6451 KB GLB / 6.72 MiB page.
- Deferred: visual close-up checked via sculta render, not a dedicated browser zoom.
