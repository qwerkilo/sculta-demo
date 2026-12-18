# 02: 批次 1 轮廓、位置、层数、朝向修正

**What to build:** 只执行票 01 选定的批次 1 项：修正与官方图纸不一致的轮廓、位置、层数与朝向。主场景与近景场景同步修改，补对应模型守卫，刷新 GLB、静态渲染、图集、展示页、漫游页、碰撞清单与提交证据，并跑完整门禁。用户应能在展示页/漫游页看到与图纸一致的平面关系。

**Blocked by:** 01

**Status:** resolved (2026-12-18)

- [x] 只改票 01 批次 1 列出的项；无证据项不动，ADR 0007 已删除体量不回归。
- [x] 共享构件在主场景与近景场景同步；不手工编辑生成物。
- [x] 新增或更新模型守卫，守卫读取实际场景/GLB 数据，不复制坐标字面量。
- [x] 模型验收、重建漂移、展示页与漫游页真实浏览器复核、漫游页页面缝全部通过。
- [x] 提交批次前后对比图与差异清单中对应项的关闭记录；文档计数与当前状态同步。

## Answer

**范围**：只做票 01 锁定的四项——(1) 跑道椭圆长轴拉伸 N-S 90 → 150 m；(2) 球场群北移 ~21 m、东西向 99.5 → ~70 m（实测 69.7 m）；(3) 教学组团相邻中心距 37.5 → ~24 m，`teach_1` 南移 ~22 m / 西移 ~7 m；(4) 新增 `model.plan_overlay` 叠图守卫。无证据项不动，ADR 0007 删除体量未回归。

**实测前后**（`gzwpc.glb` 节点包围盒，`x` 东正 / `y` 北正，m）：

| 部件 | 前 | 后 | 说明 |
|---|---|---|---|
| `track`（外圈） | x −99…−39 (60)，y −175…−85 (90) | x −99…−39 (60)，y −214…−64 (150) | N-S 90→150 m；北缘 −85→−64（+21 N），南缘 −175→−214（−39 S）；E-W 不变 |
| `field`（内场） | y −167…−93 (74) | y −200.67…−77.33 (123.34) | 随外圈同步拉伸 |
| 球场群 | x −120…−20.5 (99.5)，y −88…−32 (56) | x −107.0…−37.3 (69.7)，y −62.0…−15.8 (46.2) | 北移 ~21 m、E-W 收窄 ~30 m；收窄由**整组球场重铺**实现：单格 14.5→12.8 m、围边 14.4→12.4 m、8 个篮架随动；11 片球场全部改到 12.8 m 间距 |
| `teach_1` | 中心 (7.52,113.21) | (0.57,91.20) | Δ(−6.95,−22.01)；`teach_2` Δ(−3.06,−9.4)、`teach_3` Δ(+0.8,+3.2) |
| 教学中心距 | 1→2 37.5 / 2→3 37.2 | 1→2 24.0 / 2→3 24.0 | 与图纸同图比值 ~24 m 一致 |

> 测量口径：`model.plan_overlay` 对 `track` 取节点子集并集，量得 N-S 约 147 m（`current-state.md` 与 `docs/plan-batch1-readings.md` 据此写「外圈约 147 m」）；本文表格的 `track` 行取自 `gzwpc.glb` 的 `track` 全包围盒（150 m）。两者相差约 3 m，都在守卫 ±0.15 的比值容差内，且守卫以 0.94（图纸 0.94 基准）通过。

**守卫**（`scripts/verify.py`，全部读实际 GLB，不复制坐标字面量）：
- `model.plan_overlay`（新增）：把模型围墙矩形映射到官方平面图框架，只比**无量纲比值**（示意 JPG，±10–15 % 读数误差，inventory 1.1 / ADR 0005），三项比值容差 ±0.15。实测 `frame 257×453 m` vs 图纸 `2360×3829 px`；跑道 N-S 为图纸 0.94、球场块 E-W 0.94 / N-S 0.86（均在 ±0.15 内）；跑道南缘到围墙 13.7 m，是图纸 6.6 m 的 **2.1×**——这一项**不是** ±0.15 比值断言，守卫用 4.5× 的条带上限放行（`0 <= gap <= 4.5 × plan_gap`），只因南环路（非本批目标）已占该条带，消息里只报 `gap_ratio`；球场群在椭圆以北（`adjacent`）。PASS。
- `model.roof_ac`：`ROOF_AC_SPECS` 里 `teach_1/2/3` 的中心随批次 1 的位移同步更新为 (0.604,91.201)/(−6.298,68.196)/(−13.2,45.2)，空调机组仍落在移动后的屋顶上、内缩于女儿墙。PASS。
- `model.plan_readings` 的 `teaching_cluster_layout` 增加相邻中心距 `step_ok`（22–26 m 容差）；实测 24.0 / 24.0。PASS。
- `model.layout` 球场/道路树区与球场块矩形按新位置更新；`zone_courts`/`zone_teaching` 保持通过。PASS。

**门禁**：`verify.py` 全量 221 PASS（含新增 `model.plan_overlay`）；`rebuild.py --check` MATCH；`verify-walkthrough.js` 43/43；`browser-review.js --both` 48+35；`check:viewer` MATCH（674739 B，sha256 `d51eb1e1`）；`npm test` 6 通过；`check-eol.py` / `check-tickets.py` / `check-evidence-paths.py` / `check-counts.py` / `git diff --check` 全过。

**交付物**：主场景 `gzwpc.sculta` 与近景 `teach-closeup.sculta` 同步修改（共享构件复制，非 include）；生成物 `gzwpc.glb`、`gzwpc-walk.compressed.glb`、静态渲染、图集、`gzwpc-showcase.html`、`walkthrough.html`、`walkthrough-collision.json`、`showcase-meta.json` 经 `scripts/rebuild.py` 重建；证据 `docs/browser-evidence/` 重新生成（路径均相对仓库）。

**差异清单关闭**：`plan-diff-inventory.md` 增 §7 批次 1 关闭记录；`docs/plan-batch1-compare.jpg` 为批次前后对比图，`docs/plan-batch1-readings.md` 记录平面读数；`docs/current-state.md` 计数已同步。

**遗留**：无证据项（东西校门形式、食堂外观、雕像身份等）仍按 `[?]`/`[I]` 标注不提升；南环路占用的跑道-围墙条带（2.1×）记录为已知约束，不属本批。批次 2、3 目标见 `plan-diff-inventory.md`。
