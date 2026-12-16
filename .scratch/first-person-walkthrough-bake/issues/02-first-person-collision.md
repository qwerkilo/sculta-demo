# 02: 步行、视角与 AABB 碰撞

**What to build:** 让访客在漫游页里真正走起来：桌面 WASD + 鼠标视角，手机左固定摇杆 + 右半屏拖拽；1.6 m 眼高；建筑、围墙、树冠用构建期导出的 AABB 清单挡住；可一键回到北门起点。

**Blocked by:** 01 独立漫游页与入口

**Status:** resolved (2026-12-16)

- [x] 桌面 WASD 可前后左右移动，鼠标可转向。
- [x] 手机左摇杆可移动，右半屏拖拽可转向。
- [x] 胶囊碰撞能挡住建筑、围墙与树冠，不能穿墙。
- [x] 碰撞清单在构建期从命名节点包围盒生成，运行时只读清单。
- [x] 清单只包含建筑、围墙、树冠等命名体量，不挡道路与细节。
- [x] 提供“回到北门”重置操作。
- [ ] 桌面与手机的移动、视角、碰撞进入 `browser-review.js` 检查（留给 05，见下）。
- [x] 展示页 157 项验收不回归。

## Comments

实现（`ticket/02-first-person-collision`）：

- **构建期清单**：新增 `scripts/build-collision-manifest.py` → `walkthrough-collision.json`（253 个 AABB：41 建筑 / 15 围墙 / 197 树冠，61.6 KiB，LF、3 位小数、按 kind+name 排序）。每个 box 记录 `nodes`（来源命名节点）与并集包围盒，`capsule` 为 0.35 m / 1.8 m。只取命名体量：art、teach_1..3、library、canteen(+wing)、canteen_c、clinic、conn_1..3、dorm_body_0..7、gym、hall_body、hall_report、shixun、stand、step_first、tower_base、zong_seg_0..11、gatehouse；围墙取 north/south/east/west、gate_wall、gate_fence、side_gate_pier、west_pier；树冠按 `tree_round_* / tree_pine_* / palm_* / dorm_court_tree_*` 逐棵。道路、广场、球场、泳池、跑道、长椅、路灯、车辆与人物不入清单。`rebuild.py` 负责暂存与 `--check` 漂移比对。
- **运行时**：`scripts/campus-viewer.js` 的 walk 段读取清单（XHR，同 GLB 一样是 `file://` 兄弟文件），胶囊按 XZ 圆-矩形逐轴解算，可贴墙滑动；眼高保持 1.6 m + 地面 0.5 m；`getRuntimeStats().walk` 暴露位置、朝向、碰撞框数、阻挡计数与输入状态；`resetWalk()` 回到北门。移动只在有输入时按需渲染，保持原来的 on-demand 帧循环。
- **输入**：桌面 WASD / 方向键 + 鼠标（点击 `requestPointerLock`，无锁或 headless 时用拖拽）；手机左半屏下半区固定摇杆（基座 92 px，半径 52 px）+ 右半屏拖拽；`R` 键与 `#walk-reset` 按钮都走 `resetWalk()`。
- **页面**：`scripts/walkthrough-template.html` 增加 `collision` 配置、摇杆样式、`回到北门` 按钮与 `?spawn=x,z&yaw=度` 起点覆盖（供复现检查；复位永远回北门）。
- **验收**：`verify.py` 新增 5 项 `page.walkthrough-collision-*`（清单结构、由命名节点并集推导、脚本可逐字节复现、页面/运行时接线、北门起点可走且附近有体量）；`scripts/verify-walkthrough.js` 23 项（新增 9 项：清单请求与 253 框、WASD 前后/横移、拖拽转向、`hall_body` 阻挡、`#walk-reset`、手机摇杆、右半屏拖拽、手机离线）。
- **留待 05**：`browser-review.js` 的真实浏览器复核扩展（桌面键盘、手机触控、三套光照、加载/帧率门槛）按 ticket 05 统一接入；本轮用 `verify-walkthrough.js` 的真实 Chromium 输入事件覆盖移动、视角、碰撞与手机触控，`browser-review.js` 保持原 48 项展示页检查不变。

## Answer（2026-12-16）

- **实现**：新增 `scripts/build-collision-manifest.py` → `walkthrough-collision.json`（253 AABB：41 建筑/15 围墙/197 树冠，61.6 KiB，LF、3 位小数、按 kind+name 排序）。每 box 记 `nodes`（来源命名节点）与并集包围盒，`capsule` 0.35 m/1.8 m；只取命名体量（建筑/围墙/树冠），道路、广场、球场、泳池、跑道、长椅、路灯、车辆与人物不入清单；`rebuild.py` 暂存并 `--check` 漂移比对。`scripts/campus-viewer.js` walk 段用 XHR 读清单，胶囊按 XZ 圆-矩形逐轴解算（贴墙滑动）；眼高 1.6 m+地面 0.5 m；`getRuntimeStats().walk` 暴露位置、朝向、碰撞框数、阻挡计数与输入；`resetWalk()` 回北门。桌面 WASD/方向键+鼠标（`requestPointerLock`，无锁或 headless 用拖拽）；手机左半屏下半区固定摇杆（基座 92 px、半径 52 px）+右半屏拖拽；`R` 与 `#walk-reset` 均走 `resetWalk()`。`walkthrough-template.html` 增加 `collision` 配置、摇杆样式、回到北门按钮与 `?spawn=x,z&yaw=度` 起点覆盖（复位永远回北门）。
- **检查**：`verify.py` 新增 5 项 `page.walkthrough-collision-*`（清单结构、由命名节点并集推导、脚本逐字节复现、页面/运行时接线、北门起点可走且附近有体量）；`scripts/verify-walkthrough.js` 23 项（清单请求与 253 框、WASD 前后/横移、拖拽转向、`hall_body` 阻挡、`#walk-reset`、手机摇杆、右半屏拖拽、手机离线）。展示页 157 项不回归。
- **提交**：`7ab254b`（`ticket/02-first-person-collision`，经 `67963bb` 合入 `integration/first-person-walkthrough-bake`）。
