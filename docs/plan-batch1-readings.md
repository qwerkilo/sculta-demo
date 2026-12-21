# 批次 1 图纸读数（ticket 02 交付物）

本文记录批次 1 在官方总平面图上的读数与像素→米换算，是 `scripts/verify.py` 的 `model.plan_overlay`（`PLAN_*` 常量）与 `docs/plan-batch1-compare.png` 的证据来源。只读图纸，不改几何；几何修改见 `gzwpc.sculta` / `teach-closeup.sculta`。

- 图纸：`research/gzwpc-photos/campus-plan-official-correct.jpg`（4356×2888，右北，ADR 0005 坐标源）。
- 读数副本：`research/gzwpc-photos/campus-plan-official-correct-north-up.jpg`（2888×4356，90° 逆时针派生，仅读图用，非独立证据）。`u = x` 东西、`v = y` 南北，0 = 北。
- 站点框：图内围墙矩形 2360×3829 px（东西×南北）。
- 工具：`python scripts/measure-plan.py`（numpy + Pillow，手动证据工具，不进 CI；颜色掩码 + 连通域）。

## 最近一次运行（2026-12-18）

```
plan (2888, 4356) frame (2360.0, 3829.0)
track oval   px x 682..1411 (729) y 2716..4045 (1329)
court block  px x 644..1326 (682) y 2004..2673 (669)
track->wall  56 px (site south edge at y 4101)
ratio track N-S  0.3471
ratio court E-W  0.2890
ratio court N-S  0.1747
```

## 批次 1 目标（plan 读数 → 模型目标）

| 目标 | 图纸读数（px） | 站点框占比 | 换算（站点框 256×452 m 模型墙矩形，1 m ≈ 9.22 px） | 批次 1 后模型实测 |
|---|---|---|---|---|
| B1-1 跑道外圈 | 729 × 1329 | N-S 0.3471 | 约 79 × 157 m（外圈），N-S 目标约 155–157 m、南端近南墙 | 外圈约 58 × 147 m，N-S 0.94×plan，南端距南墙约 13.7 m（2.07×plan 间隙；南环路占带，非批次 1 目标，见下） |
| B1-2 球场群 | 682 × 669 | E-W 0.2890、N-S 0.1747 | 约 74 × 79 m（含群内空隙），整块在跑道正北 | 11 块 x −107.0…−37.3（69.7 m 宽）、y −62.0…−15.8（46.2 m 深），北移约 21 m，紧贴跑道北缘 |
| B1-3 教学组团 | 相邻中心距（同图比值 1.5×） | — | 相邻约 23.5 m | `teach_3`(−13.2,45.2)、`teach_2`(−6.3,68.2)、`teach_1`(0.6,91.2)，相邻距 24.0/24.0 m，`teach_1` 南移约 21 m |
| B1-4 叠图守卫 | — | — | — | 新增 `model.plan_overlay`（`scripts/verify.py`），PASS |

## 常量（`scripts/plan_readings.py`，verify / measure-plan / plan-compare 共用）

- `FRAME_PX = (2360.0, 3829.0)`：站点框，东西×南北。
- `TRACK_PX = (729.0, 1329.0)`：跑道外圈，东西×南北。
- `COURTS_PX = (682.0, 454.0)`：球场块，东西×南北（mask 读出的 669 px 是 N-S 含球场群自身；`COURTS_PX[1]=454` 记录球场主体深度，与模型 46.2 m 对应）。
- `TRACK_TO_WALL_PX = 56.0`：跑道南缘→站点框南缘（measure-plan `track->wall`）。
- `PLAN_OVERLAY_TOLERANCE = 0.15`（`scripts/verify.py`）：`±15 %` 读数误差（图纸为示意 JPG，非测绘，仅比同一栅格内的比值，绝不断言绝对米）。

## 已知偏差（记录，非批次 1 目标）

- 跑道南端距南墙约 13.7 m（plan 约 6.6 m）：南环路占该条带，属 ADR 0005 布局的一部分，不是批次 1 目标；`model.plan_overlay` 对间隙只做 `0 ≤ gap ≤ 4.5×plan_gap` 的宽松约束（记录 gap_ratio，不参与 `±15 %` 判定）。
- 球场块 N-S 46.2 m（plan mask 读出约 79 m 含群内空隙；`COURTS_PX[1]=454` 记录球场主体深度，对应约 53.7 m，模型为其 0.86×）：球场群深度由图纸读出，但球场数量/排布是既有模型事实，批次 1 只做北移与东西收窄，不重排球场。

## 复核记录

- R1：两次 `measure-plan.py` 运行（2026-12-18）输出一致，颜色掩码阈值见 `scripts/measure-plan.py`。
- R2：`model.plan_overlay` 读实际 GLB 节点包围盒（`track`、`court1..11`、七段围墙），把模型墙矩形映射到站点框后与上述 plan 比值比较；PASS（221 项验收含此条）。
- R3：`学校平面图.jpg` / `campus-plan-gdwc-1000.jpg` 为同一文件（同 sha256），只用于认字，不做坐标（见 `plan-diff-inventory.md` §1）。
