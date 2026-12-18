# 03: 批次 2 关键立面修正

**What to build:** 在批次 1 锁定平面关系后，只执行票 01 清单中的关键立面项：窗带、层带、柱廊、栏杆、屋顶节奏等。同步近景场景，补模型守卫，刷新全链产物与证据，保持展示页/漫游页可用。

**Blocked by:** 02

**Status:** resolved (2026-12-18)

- [x] 只改票 01 批次 2 列出的立面项；平面关系不再变动。
- [x] 共享构件同步；位图贴图与中文标识仍走既有确定性后处理。
- [x] 新增或更新立面守卫，断言实际几何节奏而不是实现字符串。
- [x] 四条现有验收缝全部通过；批次前后对比图与清单关闭记录齐全。

## Answer

### 批次 2 目标（详见 `plan-diff-inventory.md` §8）

可实施集（有 `[V]`/`[I]` 证据）：

| 建筑/立面 | 立面项 | 证据等级 | 当前几何（GLB 命名节点实测） |
|---|---|---|---|
| 图书馆 `library` | 橙色端墙、4×10 窗带、橙色层带、玻璃槽、屋顶花架、竖式校名 | `[I]` | 南面 40 窗框 = 4 行 × 10 列，行距 3.9 m；`library_spandrel` 橙带 z 0.5…13.1；玻璃槽通高 20+ m；`library_pergola_slat` 屋顶 |
| 综合楼 `zong_*` | 12 段弧 + 12 窗带 + 12 红翼 + 12 柱列 + 绿色玻璃圆柱 + 屋名双牌 + 校徽 | `[V]` | `zong_seg/band/fin/pier` 各 12；`zong_glass` 绿玻通高至 24.5 m |
| 教学组团 `teach_1/2/3` | 每栋 11 开间 × 5 层窗格 + 红檐口 + 屋顶花架 + 校训 | `[V]` | 每栋 55 窗框 = 11 列 × 5 行，开间 2.45 m、层 3.9 m |
| 艺术楼 `art` | 橙色体量 + 白色条窗 + 玻璃塔 | `[V]` | `art_glass_strip_e` 通高 21.8 m 条窗 |
| 实训大楼 `shixun` | 百叶幕墙 + 砖红端墙 + 高空连桥 + 屋顶栏杆 | `[V]` | `shixun_louver_slats` 通高 21.9 m；`shixun_c_bridge_deck/rail`；`shixun_c_roof_rail` |
| 体育馆 `gym` | 红基座 + 波浪檐 + 钢桁架 + 幕墙玻璃 + 绿带 + 百叶 | `[V]` | 已有旧票守卫 `model.gym_refinement`，本次复核通过 |
| 宿舍排 `dorm_*` | 红带 + 拱框 + 太阳能 + 楼梯塔 + 外廊栏杆 | `[V]` | 已有旧票守卫 `model.dorm_corridor`，本次复核通过 |

`[?]` 项（只标注不改）：东/西校门形式、食堂外观、雕像身份、宿舍栋号与园名对应、球场单格片数。

### 实施结果：零几何改动，交付为守卫套件

逐项实测后，可实施集的立面节奏**已全部与照片/图纸规格一致**——它们在旧系列票 01–09 已按同一批证据建成（旧系列的 ticket 01–08 就是「按实景照片规格建立面」）。因此批次 2 不改 `gzwpc.sculta` 几何，交付物是把「立面节奏与照片一致」变成可回归断言的 5 条新守卫；这是批次 2 唯一未被旧守卫覆盖的部分。

- 位图贴图与中文标识（`library_sign` 竖式、`zong_sign_l/r`、`art` 等）仍走 `scripts/texture-glb.py` 确定性后处理，本次未触碰任何 PNG/标识资产。
- 近景场景（`gate.sculta`/`library.sculta`/`teach-closeup.sculta`）无需镜像：主场景几何未改，且批次 2 无共享构件改动。
- 平面关系**未再变动**：跑道 150 m、球场北移 21 m、教学中心距 24 m；入口组团位置不动；ADR 0007 已删除体量未回归（`model.removed_buildings` PASS）。

### 新增守卫（`scripts/verify.py` → `verify_facade_rhythm`）

全部读 `gzwpc.glb` 命名节点的**计数 + 间距 + 材质**，不断言源码字符串、不设硬编码坐标窗口：

| 守卫名 | 断言 |
|---|---|
| `model.facade_library` | 南面窗框 = 40（4 行 × 10 列）、楼层间距 3.7–4.1 m、橙端墙材质 `orange` 且深 ~10 m / 通高 20+ m、橙层带 ≥30 m 长、玻璃槽通高、屋顶花架 `white`、`sign_library_vertical` 标识 |
| `model.facade_zong` | `zong_seg/band/fin/pier` 各 12、绿玻圆柱 `green_glass` 通高 24+ m、屋顶双牌 `sign_zong_left_cn`/`right_cn`、红色校徽 |
| `model.facade_teach` | 三栋各 55 窗框（11 开间 × 5 层）、`*_cornice` 红色、`*_pergola` 屋顶通高 22+ m、`*_motto_*` 校训 |
| `model.facade_art` | 主体 `orange`、`art_glass_strip_e` 通高 18+ m 且长 21–23 m、`art_tower_glass` 玻璃、塔高 27+ m |
| `model.facade_shixun` | 端墙 `brick_red`、百叶通高 21+ m、连桥 deck 跨 15+ m、连桥栏杆通高 20+ m、屋顶栏杆 30+ m |

**红/绿验证**（`scripts/_tmp_facade_redgreen.py`，读真实 GLB 后在内存里删掉 `teach_1` 顶层一整层窗框再跑同一守卫）：

```
green  facade_teach: (True, '3 bars x 55 window frames (11 bays x 5 floors) + red cornice + roof pergola + motto')
red    facade_teach: (False, 'teach_1 frames 44 (want 55)')
RED/GREEN OK: guard is live
```

### 前后对比

`docs/plan-batch2-compare.jpg`（左右同像：批次 2 无几何改动，证明批次 2 目标无回归）。批次 1 前后对比图仍为 `docs/plan-batch1-compare.jpg`。

### 门禁结果

| 门禁 | 结果 |
|---|---|
| `python scripts/verify.py`（全量，model/lighting/accessibility/portability/page） | **RESULT: PASS (226 checks)**（自 221 上调 5 = 5 条新守卫） |
| `python scripts/rebuild.py --check` | **RESULT: MATCH**（规范重建与跟踪产物逐字节一致；无几何改动故无需重建） |
| `python scripts/check-eol.py` | PASS |
| `python scripts/check-tickets.py` | PASS |
| `python scripts/check-evidence-paths.py` | PASS |
| `python scripts/check-counts.py` | PASS |
| `git diff --check` | 无输出（干净） |

`docs/current-state.md` 的 verify 项数由 221 改为 226。

### 遗留 `[?]`

东/西校门形式、食堂外观、雕像身份、宿舍栋号与「蕙园/芷园/兰园/馨园/睿园」对应、球场单格片数——均保持 `[?]`，不做提升、不做修改（`plan-diff-inventory.md` §8.2）。
