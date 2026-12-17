# ADR 0008: 第一人称漫游与烘焙光照

Status: accepted (final, 2026-12-16)
Date: 2026-12-16

## Context

用户要求增加第一人称浏览，并用 Jolteon 等 MCP 做烘焙渲染与光照处理。现有展示页只有 `OrbitControls`，没有第一人称、指针锁定、碰撞或眼高；场景单位为米，GLB 有 644 个命名部件 / 1665 个实例，运行时只有整体 `Box3`，没有逐节点碰撞数据。

工具事实：Jolteon 可出 realtime/fast/pt 渲染、PNG/EXR/contact sheet，但没有 lightmap、UV 或贴图写入；Hullyeah 有 `bake_maps(res,samples,ao,gpu)`，可导出 AO/ORM/albedo 贴图，但没有证据会写回 GLB。现有 `texture-glb.py` 只写 `baseColorTexture`。

## Decision

1. **独立漫游页**：新增 `walkthrough.html`，与展示页并列；`index.html` 页首加入口，同标签进入，漫游页提供返回按钮。展示页保持现有轨道查看器与验收。
2. **步行第一人称**：眼高 1.6 m，桌面 WASD + 鼠标，手机左固定摇杆 + 右半屏拖拽；胶囊 + 建筑/围墙/树冠 AABB 碰撞。
3. **碰撞数据**：构建期从 GLB 命名节点包围盒导出 JSON；运行时只读清单，不在运行时扫描全部 mesh。
4. **烘焙组合**：Jolteon 生成白天/黄昏/夜晚参考图；Hullyeah 烘一套 AO/ORM，覆盖建筑、围墙、地面、树冠；运行时用 AO/ORM + 三套灯光参数表现三套光照。
5. **贴图规格**：建筑 1024、地面 2048；切换光照只换贴图与灯光参数，不重载 GLB。
6. **质量优先**：独立页不设体积硬上限；验收看加载时间（file:// 桌面 ≤5 s、手机 ≤8 s）与交互 ≥30 fps。展示页不接入新光照。
7. **代码复用**：复用 `assets/campus-viewer.bundle.js`，新增漫游入口模块；扩展 `scripts/browser-review.js` 覆盖键盘、触控、碰撞与三套光照。
8. **烘焙资产**：MCP 手工烘焙，提交资产并做哈希校验；不把 MCP 调用塞进 `rebuild.py`，直到有稳定 CLI。

## Amendment (2026-12-16)

Hullyeah `bake_maps` re-packs UVs; a full-scene atlas would change the shared showcase GLB. The accepted route is a walkthrough-only baked GLB with deterministic box-UV AO/ORM; Jolteon provides the three reference renders and Hullyeah remains AO/ORM evidence. The showcase GLB is untouched. This supersedes the Hullyeah full-scene part of decision 4.

## Consequences

- 展示页不受影响；漫游页是第二个离线入口。
- `texture-glb.py` 或新的贴图后处理需要支持 AO/ORM 通道与漫游页 GLB，现有只写 `baseColorTexture`。
- 三套光照是 AO + 灯光参数的近似，不是三次真实重烘；黄昏/夜晚观感需人工验收。
- AABB 碰撞粗糙，楼梯与坡道按主要体量近似；复杂碰撞留待后续。
- 手工烘焙意味着重烘需人工触发；提交资产 + 哈希校验保证可复现。
- 漫游页引用同目录的独立 baked GLB，不是单文件；单文件内嵌留作后续可选项。

## Alternatives rejected

- 替换 `index.html` 为漫游页：破坏现有展示页与 Pages。
- 自由飞行：不符合“第一人称浏览”，且无碰撞。
- 只做 Jolteon 参考图：不能满足运行时烘焙光照。
- 全网格 BVH：加载与移动开销过大。
- 三次真实重烘：现有 Jolteon 无 lightmap 导出，成本与体积都不可控。

## Verification plan

- `python scripts/verify.py` 保持展示页通过（当时 **219 项 PASS**，含漫游页页面缝与 `review.walkthrough-evidence`；当前计数见 `docs/current-state.md`）。
- 新增漫游页检查：入口存在、键盘/触控、碰撞、三套光照、返回按钮、加载门槛。
- `node scripts/browser-review.js` 扩展漫游页检查；（当时）保留现有 48 项、漫游页 35 项写入 `walkthrough-report.json`；当前计数见 `docs/current-state.md`。
- 烘焙资产哈希校验；`rebuild.py --check` 仍覆盖展示页与漫游页产物（`walkthrough.html`、`walkthrough-collision.json`、`gzwpc-walk.compressed.glb`）。

## Delivery (2026-12-16)

Ticket 05 closes the automated acceptance:

- `verify.py` 219 项 PASS（当时）；`rebuild.py --check` MATCH；`npm run check:viewer` MATCH。
- `browser-review.js` 展示页 48 项 + 漫游页 35 项通过（当时；当前计数见 `docs/current-state.md`），证据提交在 `docs/browser-evidence/`（`report.json`、`walkthrough-report.json` 与 17 张截图）。
- 漫游页 `file://` 桌面 load 139 ms / 就绪 621 ms（≤5 s），手机 load 118 ms / 就绪 374 ms（≤8 s），键盘步行 50.58 fps（≥30）；阈值随报告记录，headless GPU 数值为记录型。
- 漫游页直开 `file://` 需允许本地文件读取（静态服务器或 `--allow-file-access-from-files`）；这是交付限制，页面自身给出提示。
- ticket 08 的真机视觉/fps 人工门禁保持 `ready-for-human`，自动化证据不替代它。

## Accepted deviations (2026-12-16)

交付后按“记录而非重设计”收口的 5 条已接受偏差（与设计文档 `docs/first-person-jolteon-bake-design.md` 一致）：

- **整树 AABB 碰撞**：树冠框是整棵树的 AABB（地面到树顶，含树干占地与树冠水平投影），比决策 2/3 的「树冠」措辞更粗；不做枝干级碰撞，精细碰撞留待后续。
- **`mode='walk'` 分支而非独立入口模块**：步行控制器以 `mode:'walk'` 分支落在共享 `scripts/campus-viewer.js`，而非决策 7 的“新增漫游入口模块”；展示页 bundle 因此也携带步行代码（两页共用同一 bundle）。
- **光照预设只换灯光参数**：三套光照只换灯光/曝光/雾/背景，不换 AO/ORM/albedo 贴图（AO/ORM 三套共用、同一 box-UV 烘焙），GLB 只请求一次；比决策 5「只换贴图与灯光参数」更窄。
- **`?spawn=x,z&yaw=deg` 调试起点**：spec 未枚举；只用于复现检查，`#walk-reset`/`R` 永远回北门。
- **HUD 多出「回到北门」重置按钮**：spec HUD 清单之外还有 `#walk-reset`（`R` 等价），用于一键回北门。
