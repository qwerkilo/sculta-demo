# 第一人称漫游与 Jolteon 烘焙光照设计

Status: delivered (tickets 01–05, 2026-12-16)
Date: 2026-12-16

## Summary

在现有校园展示页旁新增独立的 `walkthrough.html` 第一人称步行页，复用现有 viewer bundle，使用漫游页独立的 baked GLB。页面从北门内侧出发，支持桌面 WASD/鼠标与手机左摇杆/右拖拽，使用构建期 AABB 清单做碰撞。Jolteon 负责三套光照参考图，Hullyeah 提供 AO/ORM 证据；运行时 AO/ORM 由确定性 box-UV 烘焙生成，再与三套灯光参数表现白天、黄昏、夜晚。展示页保持不变，仅在页首加入口。

## Terms

见 `GLOSSARY.md`。本设计新增：**第一人称漫游**、**独立漫游页**、**烘焙贴图**、**AABB 碰撞清单**、**三套光照**、**漫游入口**。

## Why

用户要求“能够第一人称视角浏览”，并明确希望用 Jolteon 等 MCP 做烘焙渲染和光照处理。现有查看器只有轨道相机，无法进入建筑之间；现有页面也没有碰撞、眼高或步行输入。需要在不破坏现有展示页与验收的前提下，增加一个专门的第一人称入口，并把离线渲染能力接入运行时观感。

## Locked decisions

- **D1 独立漫游页**：新增 `walkthrough.html`，与展示页并列；`index.html` 页首主按钮“进入第一人称漫游”，同标签进入，漫游页内提供返回按钮。展示页的轨道查看器、热点、图集与验收保持不变。拒绝替换首页、同页 URL 参数进入。见 [ADR 0008](adr/0008-first-person-bake.md)。
- **D2 步行第一人称**：眼高 1.6 m；桌面 WASD + 鼠标视角，手机左固定摇杆 + 右半屏拖拽；胶囊碰撞。拒绝自由飞行、只贴地高度。
- **D3 碰撞清单**：构建期从 GLB 命名节点包围盒导出 JSON；只取建筑、围墙、树冠等命名体量；运行时读清单，不逐 mesh 计算。验收通过 smoke 的运行时 stats 证明清单已装载（`available`、`boxes`、`capsule`、出生点 `inside=0`），不在 Python 里重算胶囊判定。拒绝全网格 BVH、手写白名单。
- **D4 烘焙组合**：Jolteon 出白天/黄昏/夜晚参考图；Hullyeah `bake_maps` 提供 AO/ORM 证据；运行时 AO/ORM 由确定性 box-UV 烘焙生成，覆盖建筑、围墙、地面、树冠，再与三套灯光参数表现三套光照。Hullyeah 全场景图集需重排 UV，作为后续独立事项。拒绝只做参考图、自建 EXR→lightmap、三次真实重烘。
- **D5 贴图规格**：建筑 1024、地面 2048；切换光照只换贴图与灯光参数，不重载 GLB。拒绝全部 2048、全部 512、三套独立页面。
- **D6 质量优先**：独立页不设体积硬上限；验收看 `file://` 加载（桌面 ≤5 s、手机 ≤8 s）与交互 ≥30 fps。展示页不接入新光照。见 [ADR 0008](adr/0008-first-person-bake.md)。
- **D7 代码复用**：复用 `assets/campus-viewer.bundle.js`，新增漫游入口模块；扩展 `scripts/browser-review.js` 覆盖漫游页。拒绝独立 bundle、复制 viewer。
- **D8 烘焙资产**：MCP 手工烘焙，提交资产并做哈希校验；不把 MCP 调用塞进 `rebuild.py`，直到有稳定 CLI。拒绝只提交参考图。

## Routine choices

- 漫游页从北门内侧出发，面向中轴。
- 保留 7 个热点与说明面板；热点以底部横向 7 个按钮出现。
- 页面 HUD 只放准星、操作提示、热点按钮与光照切换；不放小地图/罗盘/帧率面板。
- 光照切换用页面按钮循环白天/黄昏/夜晚。
- 漫游页不带图集，只保留热点。
- 手机摇杆固定在左下；右半屏拖拽视角。
- 入口按钮位于 `index.html` 页首；同标签进入。
- 验收扩展现有 `browser-review.js`，不新建脚本。

## Verified facts

- `scripts/campus-viewer.js` 只有 `OrbitControls`；没有第一人称、pointer lock、WASD、眼高、碰撞、raycast 或 BVH。相机 `PerspectiveCamera(35, …, 1, 6000)`，单位为米。
- 运行时只有整体 `Box3`；GLB 节点/网格名称保留，但没有逐节点碰撞数据。
- `scripts/showcase-meta.json`：644 个命名部件、1665 个实例、GLB 5540 KB、压缩 2770 KB、页面 6.14 MiB、13 张位图、313 个 UV primitive、7 热点、5 图集。viewer bundle 661,067 B。
- Jolteon 可出 realtime/fast/pt 渲染与 PNG/EXR/contact sheet；没有 lightmap、UV 或贴图写入。Hullyeah 有 `bake_maps`，可出 AO/ORM/albedo；没有证据会写回 GLB。`texture-glb.py` 目前只写 `baseColorTexture`。
- 展示页约束：离线单文件、0 外部请求、10 MiB 上限、验收计数（verify、展示页/漫游页 browser review）见 `docs/current-state.md`、`rebuild.py --check` 字节一致；手工改产物禁止。

## Risks

- Hullyeah 的 `bake_maps` 是否适用于 644 部件的实例化校园 GLB 未验证；可能需要按建筑拆 bake。
- AO/ORM 贴图通道与现有 `texture-glb.py` 的 box-projected UV 可能不匹配；需要新增 UV/材质后处理。
- 三套光照是 AO + 灯光参数近似，不是三次真实重烘；黄昏/夜晚观感可能不如 Jolteon 参考图。
- AABB 碰撞对楼梯、坡道和树冠过于粗糙，可能出现穿模或卡住。
- 手工 MCP 烘焙依赖操作者；哈希校验只能保证资产未变，不能保证可重烘。
- 漫游页若引用同目录 GLB，则不是单文件；若内嵌，则体积与加载时间上升。
- 扩展 `browser-review.js` 会增加脚本复杂度与失败定位成本。

## Deferred

- 漫游页单文件内嵌 GLB：当前收口为引用同目录 `gzwpc-walk.compressed.glb`（漫游专用 baked GLB，5129 KB）；单文件作为后续可选项。
- 楼梯/坡道的精细碰撞；当前按 AABB 近似。
- 手柄支持；当前桌面 + 手机。
- 漫游页 `file://` 直开需要浏览器允许读取同目录文件（本地静态服务器或 `--allow-file-access-from-files`）；页面自身给出提示，验收脚本按该限制运行。

## Delivery (ticket 05, 2026-12-16)

- 入口：`index.html` / 展示页页首「进入第一人称漫游」同标签进入；漫游页「返回展示页」同标签回到 `index.html`。
- 共享与独立资产：两页共用 `assets/campus-viewer.bundle.js`（673435 B，sha256 `18ae3c96…`）；展示页仍用 `gzwpc.compressed.glb`（2770 KB，未改），漫游页用 `gzwpc-walk.compressed.glb`（5129 KB，同几何 + box-UV 烘焙 AO/ORM）+ `walkthrough-collision.json`（253 AABB）。烘焙贴图与清单在 `assets/bake/`（sha256 清单 + Jolteon 三套参考图），手工产物不进入 `rebuild.py` 自动重建，由哈希校验覆盖。
- 三套光照：day/dusk/night 只换灯光参数与曝光（1.00/1.08/1.18，主光 2.65/2.10/0.95），不重载 GLB。
- 验收结果（当时；当前计数见 `docs/current-state.md`；Windows + Chromium 148 ANGLE/D3D11，`file://`）：`verify.py` **PASS**；`rebuild.py --check` **MATCH**（含 `walkthrough.html`、碰撞清单、baked GLB、展示页与首页逐字节一致）；`verify-walkthrough.js` 43 项通过；`browser-review.js` 展示页 48 项 + 漫游页 35 项通过（证据 `docs/browser-evidence/`）；`npm run check:viewer` MATCH。
- 加载与帧率：桌面 load 139 ms / 就绪 621 ms（≤5 s），手机 load 118 ms / 就绪 374 ms（≤8 s），键盘步行 50.58 fps（≥30）；阈值与实测写入 `walkthrough-report.json`，人工视觉/fps 判断仍属 ticket 08 的真机门禁。

## Accepted deviations (2026-12-16)

交付后按“记录而非重设计”收口的 5 条已接受偏差（spec 的措辞保持最小澄清，不再回改设计）：

- **整树 AABB 碰撞**：`walkthrough-collision.json` 的树冠框是**整棵树**的 AABB（从地面到树顶，覆盖树干占地与树冠水平投影），比 D3/spec 的「树冠」措辞更粗：它同时挡住树干占地与树冠水平投影，不做枝干级碰撞。这是「胶囊半径与楼梯近似按主要体量处理」的诚实收口；精细碰撞仍在 Out of Scope。
- **`mode='walk'` 分支而非独立入口模块**：步行控制器（步行相机、输入、胶囊碰撞、HUD 接线、光照预设）以 `mode:'walk'` 分支落在共享 `scripts/campus-viewer.js` 内，而不是 D7/spec 写的“新增漫游入口模块”。因此展示页用的 viewer bundle 也携带步行代码（两页共用同一 `assets/campus-viewer.bundle.js`，由 `npm run build:viewer` 从同一源生成）。接口经 `getRuntimeStats().mode` / `resetWalk()` / `cycleLighting()` 暴露；独立入口模块留作后续重构项。
- **光照预设只换灯光参数**：三套光照（day/dusk/night）只换灯光参数、曝光、雾与背景色，**不换 AO/ORM/albedo 贴图**——AO/ORM 是同一套 box-UV 烘焙、三套共用；GLB 始终只请求一次。这比 D5/spec「只换贴图与灯光参数」收口为「只换灯光参数（AO/ORM 是三套共用的静态资产）」。
- **`?spawn=x,z&yaw=deg` 调试起点**：深链覆盖起点只用于复现检查（如碰撞探针 `?spawn=104,-190&yaw=0`），spec 未枚举该参数；`#walk-reset`/`R` 永远回北门，起点覆盖不影响正常使用。
- **HUD 多出「回到北门」重置按钮**：HUD 除准星、操作提示、7 个底部热点按钮、光照切换、返回按钮外，还有 `#walk-reset` 重置按钮（`R` 键等价），用于“一键回到北门”（user story 4 的验收项），见 spec 的 HUD 最小清单注释。

## Shared acceptance contract (2026-12-17)

Ticket 05 的两个漫游 runner 原先各自硬编码检查名、阈值与截图清单（`verify-walkthrough.js` 41 项、`browser-review.js` 33 项，`verify.py` 另抄 26 项必需名；均为当时的检查数）。现收口为单一契约：

- **`scripts/walkthrough-contract.json`（v1）**：三个平铺段——`checks[]`（`{name, runners[], required[], advisory?}`，`runners` 声明哪个 runner 可产出，`required` 声明哪个 runner 必须产出，允许额外检查）、`thresholds{}`（每项 `{value, comparator: "max"|"min"}`：桌面加载/就绪 5000 ms、手机加载/就绪 8000 ms、交互 30 fps）、`screenshots[]`（7 张提交的 `walkthrough-*.png`）。
- **薄加载器**：`scripts/walkthrough-contract.js`（两个 JS runner 共用）与 `verify.py` 的 `load_walk_contract()`；两者都在缺字段/未知 runner/未知 comparator/重名/空截图时立即失败。
- **写报告前自检**：每个 runner 必须产出契约中 `required` 含自己的检查；缺项把名字写到 stderr 并退出 1，不写报告。任何已产出检查失败都会使 `ok=false`，但 `advisory: true` 的检查（当前只有 `walkthrough-performance`）只记录，除非 runner 的 enforce 标志开启。
- **统一报告信封**：`page`、`ok`、`checks`、`thresholds`、`threshold_results` 必需；`metrics`、`diagnostics`、`screenshots` 可选。冒烟 runner 不测阈值，写空 `thresholds`/`threshold_results`；复核 runner 写契约阈值与结果。
- **仅合并同义名**：冒烟 `walkthrough-return-link` → `walkthrough-back-link`、`walkthrough-lighting-renders` → `walkthrough-lighting-visuals`；`-start-position`/`-facing-axis`（冒烟）与 `-start-gate`（复核）仍是不同检查。
- **`verify.py` 新增 `review.walkthrough-contract`**：校验契约模式、提交报告含全部复核必需检查且无重名、报告阈值/截图与契约一致、信封键齐全；`review.walkthrough-evidence` 改为读契约，删除重复常量；验收总数见 `docs/current-state.md`。
- 同一变更内重新生成 `docs/browser-evidence/walkthrough-report.json` 与截图（计数见 `docs/current-state.md`）；不做双形状兼容。

## Open threads

- 三套光照的具体太阳角度、色温与强度未定；属于实现参数，按 Jolteon 参考图调。
- Hullyeah bake 的资产目录、命名与哈希清单未定；实现时随管线落。
