# 当前模型状态

日期：2026-12-16  
决策依据：[ADR 0007](adr/0007-remove-unconfirmed-buildings.md)  
统计唯一来源：`scripts/showcase-meta.json`

## 当前保留

- 北门、扇形广场、弧形综合楼、圆形展厅、图书馆。
- 三栋约 33° 斜置教学楼、学术报告厅、阶梯课室。
- 8 栋宿舍、主食堂、11 块球场、田径场、体育馆、泳池、医务室。
- 艺术楼、实训楼、东西校门、道路、绿化与景观小件。

## 已移除

行政楼、图书馆侧学生活动中心、宿舍排西侧培训中心、第三食堂、全部连廊。  
它们只出现在历史记录与旧 ADR 中，不属于当前模型。

## 页面与验收

- 单文件页面：`gzwpc-showcase.html`，首页副本：`index.html`。
- 第一人称漫游页：`walkthrough.html`（与展示页并列，同标签入口/返回），使用共享 `assets/campus-viewer.bundle.js`、漫游专用 `gzwpc-walk.compressed.glb`（烘焙 AO/ORM）、`walkthrough-collision.json` 与 `assets/bake/`；展示页 GLB 与光照不变。步行 3 m/s，按住 Shift（桌面）或把左摇杆推到边缘 0.35 s（触屏）加速到 6 m/s，0.3 s 斜坡，碰撞仍用同一胶囊与逐轴解算。已接受偏差（整树 AABB 碰撞、`mode='walk'` 分支而非独立入口模块、三套光照只换灯光参数、`?spawn` 调试起点、HUD 另有「回到北门」按钮）见 `docs/first-person-jolteon-bake-design.md` 与 ADR 0008。
- 模型/页面验收：`python scripts/verify.py`（220 项）。
- 产物字节漂移：`python scripts/rebuild.py --check`。
- 行尾策略：`python scripts/check-eol.py`。
- 真实浏览器证据：`node scripts/browser-review.js`（展示页 48 项 → `report.json`）与 `--walkthrough`（漫游页 35 项 → `walkthrough-report.json`），均提交在 `docs/browser-evidence/`；展示页受 `scripts/showcase-contract.json`（v1）约束（48 项检查 + 六个 seam 分组 + advisory 阈值 + 10 张截图，`verify.py` 的 `review.showcase-contract` 校验），漫游页受 `scripts/walkthrough-contract.json`（v1）约束。

体量、实例、GLB、页面与纹理计数从 `scripts/showcase-meta.json` 读取，本文不复制数值。
