# 05: ② 小提琴雕像（第二尊音乐家雕像）

**What to build:** 入口广场草坪加第二尊雕像（站立女性、全身长裙、左臂持琴于腮侧、右手执弓，照片 11 定形）；近似位置并在文档标注；模型音乐家雕像数 1→2。

**Blocked by:** None (can start immediately)

**Status:** resolved

- [x] 新雕像构件加入 `gzwpc.sculta`（入口广场草坪，近似位置文档标注；独立于坐姿吹笛像）。
- [x] 雕像计数守卫（模型音乐家雕像 = 2；删雕像即红）。
- [x] 碰撞清单不变（装饰级，不入碰撞）。
- [x] `rebuild.py` 重建 + `rebuild.py --check` MATCH + `verify.py` 通过。

## Answer

新增第二尊音乐家雕像——站立女性提琴手，落地于模型世界坐标 **(12, 156)**（入口扇形广场西南前方草坪、广场弧座/门柱以西、南侧矮柱带以南约 10 m），面向广场/北。照片 11 定形（站立、全身长裙、左臂持琴于腮侧、右手执弓），位置无平面/实测依据，记 **[I] 近似**并写入设计文档 02 节。

- 新构件 9 节点 `violin_statue_base/dress/waist/shoulders/head/arm_l/violin/arm_r/bow`（bronze 材质），独立于 `flute_*`（坐姿吹笛像）命名，互不合并；sculta 0.5.0 `--strict` 通过（水密、无退化解）。
- 新增守卫 `model.musician_statue_count`（scripts/verify.py）：断言音乐家雕像 = 2（flute + violin）、提琴各命名部件齐全、基座落地、尺寸同吹笛像、位置在广场草坪窗口。红/绿验证：删 `violin_statue_*` 节点即红（`test_off_lawn_reddens` / `test_missing_statue_reddens` / `test_ungrounded_reddens` / `test_missing_part_reddens` / `test_musician_count_reddens`，35 个守卫测试全过）。
- 碰撞清单不变：`walkthrough-collision.json` 仍 253 箱，无 `violin_statue_*`（装饰级，不入碰撞，由 `build-collision-manifest.py` 的 VOLUMES/FAMILIES 显式清单保证）。
- 验收：`rebuild.py` REBUILT（653 部件、5697 KB GLB、6.15 MiB 页）+ `rebuild.py --check` MATCH + `verify.py` **PASS (234 checks)** + `npm run check:viewer` MATCH（674739 B）+ `npm test` 12 pass + `browser-review.js --both` 通过（showcase 48 / walkthrough 35 checks）。

位置选择说明：初版落于 (24, 182)（扇缘以西），复查发现落入广场弧形座带/地漏上方，非纯草坪；已改至 (12, 156)，经顶视渲染像素采样确认周围 ≥8 m 全为草坪绿、无树/灯/矮柱/座带/东翼重叠。
