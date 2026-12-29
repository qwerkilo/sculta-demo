# 当前模型状态

日期：2026-12-29
决策依据：[ADR 0014](adr/0014-corridors-shixun-stairs-user-correction.md)（连廊回归 / 实训楼 U 朝西 / 行政楼与体育馆长石阶）；[ADR 0013](adr/0013-gym-admin-photo-revision.md)（行政楼回补）；[ADR 0007](adr/0007-remove-unconfirmed-buildings.md)
统计唯一来源：`scripts/showcase-meta.json`

## 当前保留

- 北门、扇形广场、弧形综合楼（含东翼标语）、圆形展厅、图书馆。
- 三栋约 33° 斜置教学楼、学术报告厅、阶梯课室、四条连廊（teach_1–2 / teach_2–3 五层，teach_3–行政楼 3/5 楼，teach_1–综合楼 1–4 楼）。
- 8 栋宿舍、主食堂、11 块球场、田径场、体育馆（弧形桁架屋盖 + 西侧石台阶）、泳池、医务室。
- 行政楼（五层，东侧长楼梯）、艺术楼、实训楼（U 形缺口朝西门）、东西校门、道路、绿化与景观小件。

## 已移除

图书馆侧学生活动中心、宿舍排西侧培训中心、第三食堂。
它们只出现在历史记录与旧 ADR 中，不属于当前模型。行政楼（ADR 0013）与四条连廊（ADR 0014）已按 2026-12-28/29 的证据与用户现场照片回归。

## 页面与验收

模型布局按官方总平面图（`research/gzwpc-photos/campus-plan-official-correct.jpg`，ADR 0005）修正：批次 1 已把田径场南北向拉长（外圈约 147 m，北缘 y ≈ −63）、球场群北移约 21 m 并东西收窄到约 70 m、教学组团相邻距收到约 24 m，并新增平面叠图守卫 `model.plan_overlay`（读实际 GLB、把关键体量投影到官方图栅格并断言占位比/相邻关系）。读数与像素换算见 `docs/plan-batch1-readings.md`，前后对比见 `docs/plan-batch1-compare.jpg`，目标与判定见 `docs/research-cad-correction-design.md` 与 `.scratch/research-plan-webgpu/plan-diff-inventory.md` 批次 1。批次 2（关键立面节奏，票 03）只锁守卫、不改几何；批次 3（招牌/小品/景观，票 04）改扇形广场放射纹（0.3 m、6°、16 条）并新增 3 条守卫 `model.sign_geometry` / `model.landscape_detail` / `model.plaza_radial`。

本文是当前验收计数（verify、展示页/漫游页复核、漫游页契约与页面缝）的唯一来源；其他当前文档只指向本文或契约，`python scripts/check-counts.py` 用两份契约与提交报告校验这些数字。

- 单文件页面：`gzwpc-showcase.html`，首页副本：`index.html`。
- 第一人称漫游页：`walkthrough.html`（与展示页并列，同标签入口/返回），使用共享 `assets/campus-viewer.bundle.js`、漫游专用 `gzwpc-walk.compressed.glb`（烘焙 AO/ORM）、`walkthrough-collision.json` 与 `assets/bake/`；展示页 GLB 与光照不变。步行 3 m/s，按住 Shift（桌面）或把左摇杆推到边缘 0.35 s（触屏）加速到 6 m/s，0.3 s 斜坡，碰撞仍用同一胶囊与逐轴解算。已接受偏差（整树 AABB 碰撞、`mode='walk'` 分支而非独立入口模块、三套光照只换灯光参数、`?spawn` 调试起点、HUD 另有「回到北门」按钮）见 `docs/first-person-jolteon-bake-design.md` 与 ADR 0008。
- 渲染栈：交付页（展示页、首页副本、漫游页）继续用 three.js/WebGL。WebGPU 虚拟网格 PoC 的同视角实测帧率 0.8706×，低于 ADR 0010 的 2× 门槛（加载 2866 ms 通过 5 s 门槛），结论为**不替换**；PoC 只作记录保留在 `poc/webgpu-virtual-mesh/`，交付页不链接它（见 ADR 0010 “Result (2026-12-18)”）。
- 模型/页面验收：`python scripts/verify.py`（237 项）；批次 2 新增 5 条立面节奏守卫 `model.facade_library/zong/teach/art/shixun`；批次 3 新增 3 条招牌/小品/景观守卫 `model.sign_geometry` / `model.landscape_detail` / `model.plaza_radial`；实景照片修订新增颜色次序守卫 `model.tower_bar_colour_order`（入口彩塔横梁自下而上蓝/黄/红/绿，`gate.sculta` 镜像同守）、宿舍每层双红橙条带守卫 `model.dorm_band_count`、音乐家雕像计数守卫 `model.musician_statue_count`（坐姿笛手 + 站立小提琴手 = 2）、创新创业玻璃楼守卫 `model.glass-innovation-building`（最小玻璃体块 + 「大众创业 万众创新」横幅，位置/横幅记 `[?]` 近似，不入碰撞清单）、东翼+标语守卫 `model.slogan_east_wing`（入口综合体东翼连成一体 + 「教育要面向现代化 面向世界 面向未来」橙字单行标语，照片 06 读定）与行政楼守卫 `model.admin_building`（P0-10：行政楼置于教学三栋南偏西、东西长轴 ~80×20 m，2026-12-28 依 ADR 0007 之后的 P0-10 修正回补；教学三栋按 P1-C 复核重摆，中心距 ~34 m、净距 ~7 m，替换旧 24 m 中心距）；引擎 pin 单一来源守卫 `page.engine-version`（`scripts/engine_pin.py`）；叠图证据守卫 `docs.plan-compare-artifact`（`docs/plan-batch1-compare.jpg` 的尺寸须等于 `scripts/plan-compare.py` 对官方总平面图的确定性下采样，尺寸漂移即判过期校准）。
- 展示页真实浏览器证据：`node scripts/browser-review.js` 写 `report.json`，48 项检查 / 10 张截图，受 `scripts/showcase-contract.json`（v1）约束（六个 seam 分组 + advisory 阈值，`verify.py` 的 `review.showcase-contract` 校验）。
- 漫游页真实浏览器证据：`node scripts/browser-review.js --walkthrough` 写 `walkthrough-report.json`，35 项检查 / 7 张截图，受 `scripts/walkthrough-contract.json`（v1）约束（`verify.py` 的 `review.walkthrough-contract` 与 `review.walkthrough-evidence` 校验）。
- 漫游页契约：`scripts/walkthrough-contract.json`（v1）共 53 项检查，其中 28 项为复核必需。
- 漫游页页面缝：`node scripts/verify-walkthrough.js walkthrough.html` 43 项。
- 产物字节漂移：`python scripts/rebuild.py --check`。
- 行尾策略：`python scripts/check-eol.py`。
- 证据路径与计数一致性：`python scripts/check-evidence-paths.py`、`python scripts/check-counts.py`。

体量、实例、GLB、页面与纹理计数从 `scripts/showcase-meta.json` 读取，本文不复制数值。
