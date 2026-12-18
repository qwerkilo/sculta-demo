# 04: 批次 3 招牌、小品与景观

**What to build:** 只执行票 01 清单中的招牌、小品与景观项。涉及文字/尺寸/颜色的标识需要按既有流程重烘 PNG 并重新接入 GLB；同步近景场景，补守卫，刷新全链产物与证据。

**Blocked by:** 03

**Status:** resolved (2026-12-18)

- [x] 只改票 01 批次 3 列出的项；不借机改体量与立面。
- [x] 标识文字/尺寸变化时重烘标识资源；不依赖系统字体。
- [x] 新增或更新招牌/小品守卫；位图贴图与 GLB 接线校验通过。
- [x] 四条现有验收缝全部通过；对比图与清单关闭记录齐全。

## Answer

### 批次 3 目标（详见 `plan-diff-inventory.md` §9）

可实施集（有 `[V]`/`[I]` 证据）：

| 项 | 类型 | 证据等级 | 当前几何（GLB 命名节点实测） |
|---|---|---|---|
| 北门校名墙 `gate_zh`/`gate_en` | 标识 | `[V]` | 中 26.0×1.8×0.14 z 2.75…4.55；英 20.99×0.55×0.15 z 1.78…2.32 |
| 综合楼屋名双牌 `zong_sign_l/r` | 标识 | `[I]` | 各 12.83×2.40×8.12 z 25.30…27.70（「自尊自信/自立自强」） |
| 图书馆竖排校名 `library_sign` + 背墙 `library_sign_wall` | 标识 | `[V]` | 竖 0.16×8.80×2.10 z 9.20…18.00；背墙 0.30×15.50×5.00 |
| 体育馆 `gym_sign` | 标识 | `[I]` | 0.16×1.90×6.80 z 11.45…13.35 |
| 教学组团屋顶校训块 `teach_1/2/3_motto` | 标识 | `[I]` | 各 8 块（0.14×0.55×0.8），共 24 |
| 半身像 `bust_*` / 吹笛像 `flute_*` / 三亭牌坊 `paifang_1/2/3` | 小品 | `[V]` | 底 0.5…2.9 m @ (75,128)；0.5…2.5 m @ (−20,−95)；顶 4.0 m 池内 |
| 图书馆西水池 `water_*` + `land_water_coping` | 景观 | `[V]` | 池顶 0.8 m @ (55,100) |
| 街道家具 `land_bench`(3)/`land_bin`(4)/`plaza_bollard`(11)/`plaza_lamp`(8)/`road_lamp`(31) | 景观 | `[V]` | 全部 z 底 0.40…0.75 落地；灯 4.38/4.76 m |
| 地面附件 `land_tree_grate`/`land_drain_grate`/`land_planter_kerb`/`land_bollard_collar` | 景观 | `[V]` | 单件落地 |
| 绿篱 `entry_hedge_e`/`south_hedge`/`gate_hedge`/`park_hedge`/`dorm_court_hedge_0/1/2` | 景观 | `[V]` | z 底 0.0…0.5、顶 0.85…1.5 |
| 树阵 `tree_round`(156)/`tree_pine`(14)/`dorm_court_tree`(9) | 树阵 | `[I]` | 行道/庭院树 |
| 人车 `person_a`(16)/`person_b`(14)/`car`(14) | 人车 | `[I]` | 示意行人与机动车 |

`[?]` 项（只标注不改，见 §8.2）：东/西校门形式、食堂外观、雕像身份、宿舍栋号与园名对应、球场单格片数。

### 实施结果：唯一几何改动 = 扇形广场放射纹；其余项复核一致

逐项实测后，可实施集**除扇形广场放射纹外已全部与照片/图纸规格一致**（旧系列票 01–09 已按同一批证据建成）。本批次唯一几何变更：

- **扇形广场放射纹 `stripe`**：9 条 → **16 条**，宽 0.7 m → **0.3 m**，间距 11.25° → **6°**（0.05 m 贴地纹，z 0.72…0.77，绕扇心 (48,170)，跨 −45°…+45°）。证据：官方 3D 图扇形广场深灰放射铺装带（`[I]`；扇面本身 `[V]`）。`gzwpc.sculta` 只改 `_stripe` 定义与 `inst(_stripe, …)`，**未动任何体量与立面**（批次 1 平面关系、批次 2 立面节奏均未变，`model.plan_overlay`/`model.layout`/`model.facade_*` 全 PASS）。
- **未触发 sign 重烘**：本批次未改任何标识文字/尺寸/颜色，`assets/signs/*.png` 5 张保持原字节，不依赖系统字体（`scripts/texture-glb.py --regen-signs` 未运行）。位图贴图与 GLB 接线经 `model.sign_wiring`/`model.sign_assets`/`model.sign_uv_orientation` 复核全部通过。
- 近景场景（`gate.sculta`/`library.sculta`/`teach-closeup.sculta`）无需镜像：主场景几何仅扇形广场铺装细节变化，无共享构件改动。

### 新增守卫（`scripts/verify.py` → `verify_sign_geometry`/`verify_landscape_detail`/`verify_plaza_radial`）

全部读 `gzwpc.glb` 命名节点的**存在性 + 计数 + 尺寸/安装 + 落地 + 朝向**，不断言源码字符串、不设硬编码坐标窗口（扇心由 `plaza_fan` 足迹导出）：

| 守卫名 | 断言 |
|---|---|
| `model.sign_geometry` | 7 个招牌节点存在；`gate_zh` 高 1.5–2.2 m @z 2.4–3.2、`gate_en` 高 0.4–0.8 m、`zong_sign_l` 高 2.0–2.8 m、`gym_sign` 高 1.6–2.2 m；`library_sign` 竖式（高 >6 m 且 >4×宽）、背墙包住竖牌；`teach_*_motto` 共 24 块 |
| `model.landscape_detail` | 长椅 3 / 垃圾桶 4 / 广场门柱 11 / 广场灯 8 / 路灯 31；全部 z 底 0.40–0.75 落地；地面附件 5 件存在；绿篱 7 段存在且 z 底 0.0–0.6 / 顶 0.85–1.5 |
| `model.plaza_radial` | 放射纹 16 条；扇心 (48,170) 导出；角度跨 −45°…+45°、相邻 6°±1°；全部 z 0.70–0.80 贴地且在扇面足迹内 |

**红/绿验证**（读真实 GLB 后在内存里改几何再跑同一守卫）：

```
green  plaza_radial: (True, '16 radial bands @6deg from (48,170); span -45.0..45.0 deg')
red    plaza_radial: (False, '9 radial bands @6deg from (48,170); span -45.0..45.0 deg')   # 旧 9 条 → 红
red    sign_geometry: (False, 'missing: gate_zh')                                          # 删招牌 → 红
red    landscape_detail: (False, 'bench=3 bin=0 bollard=11 plaza_lamp=8 road_lamp=31')     # 删垃圾桶 → 红
RED/GREEN OK: guards are live
```

### 前后对比

`docs/plan-batch3-compare.jpg`（左旧右新：扇形广场放射纹 9→16 条、0.7→0.3 m）。顶视 PNG 无法分辨 0.3 m 贴地纹，故该图为从两个 GLB 节点包围盒读出的**实测几何**（角度 + 带宽，与 `model.plaza_radial` 同一数据源）绘制的示意对比；批次 1/2 对比图仍为 `docs/plan-batch1/2-compare.jpg`。

### 门禁结果

| 门禁 | 结果 |
|---|---|
| `python scripts/verify.py`（全量，model/lighting/accessibility/portability/page） | **RESULT: PASS (229 checks)**（自 226 上调 3 = 3 条新守卫） |
| `python scripts/rebuild.py`（全链重建） | 已跑；insts 1665→1672，glb 5540→5541 KB，页面 6.14 MiB 不变 |
| `python scripts/rebuild.py --check` | **RESULT: MATCH**（规范重建与跟踪产物逐字节一致） |
| `python scripts/check-eol.py` | PASS |
| `python scripts/check-tickets.py` | PASS |
| `python scripts/check-evidence-paths.py` | PASS |
| `python scripts/check-counts.py` | PASS |
| `git diff --check` | 无输出（干净） |
| `python -m unittest discover -s scripts -p "test_*.py"` | PASS |
| `npm test` | PASS |

`docs/current-state.md` 的 verify 项数由 226 改为 229，并注明批次 3 新守卫与「未触发重烘」。

### 遗留 `[?]`

东/西校门形式、食堂外观、雕像身份、宿舍栋号与「蕙园/芷园/兰园/馨园/睿园」对应、球场单格片数——均保持 `[?]`，不做提升、不做修改（`plan-diff-inventory.md` §8.2，本批次未触碰）。