# sculta demo

用 sculta 引擎在本机做 3D 建模演示的项目上下文：既有校园沙盘，也有引擎能力示例。

## Language

**沙盘**:
以体量、立面节奏与有限表面细节表达校园的 3D 模型，仍属示意、不追求测绘级还原。
_Avoid_: 模型、场景

**低模**:
以简化几何体块和纯色材质表达对象、面数很低的风格，靠体量、配色和光影辨认。
_Avoid_: 简模、卡通风

**白模**:
统一浅色、无彩色材质的形体模型，用来观察体量与光影。
_Avoid_: 素模

**GDWPC**:
Guangdong Women's Polytechnic College 的缩写，用于模型内的英文刻字。
_Avoid_: 校名缩写

**Sculta-Pipe**:
Sculta 的声明式管道建模语言（`box | bevel | cut …`），本项目的几何都用它书写。
_Avoid_: 建模脚本语言

**展示页**:
面向学校师生的单文件、离线校园沙盘展示页面，包含 3D 查看器、热点、图集与项目说明。
_Avoid_: 网页、demo 页

**证据等级**:
研究文档标记建筑特征来源强度的三级：`[V]` 已核实、`[I]` 推断、`[?]` 未核实。证据缺口不得提升为已核实，延后或简化处保留原等级标注。
_Avoid_: 置信度、真实性

**官方图纸**:
`research/学校平面图.jpg`（校园总平面图，与 `campus-plan-gdwc-1000.jpg` 同尺寸）配合 `campus-3d-map-official.jpg` 使用的官方布局依据；仓库内没有 DWG/DXF，精度受 JPG 限制。
_Avoid_: 官方 CAD、测绘底图

**修正**:
有官方图纸或实景照片支撑的几何、位置或层数改动；无证据的猜测不改，保持原证据等级。
_Avoid_: 美化、重做

**WebGPU 虚拟网格**:
`ericflo/webgpu-virtual-mesh`，WebGPU 上的虚拟化 micro-LOD 几何引擎，`.vgm` 资产经 HTTP Range 流式加载，Apache-2.0；不是 three.js 插件。本项目对它做过同视角实测，结论是不替换，交付页仍用 WebGL（ADR 0010 Result）。
_Avoid_: WebGL 虚拟网格、GLB 直读

**体量**:
建筑的占地轮廓、层数、高度与屋顶形体。
_Avoid_: 外形、体积

**立面节奏**:
窗带、层带、柱廊、栏杆等沿立面重复的构图规律。
_Avoid_: 立面细节、花纹

**共享构件库**:
多栋建筑复用的窗、栏杆、柱、花架、太阳能、水塔、百叶、红字等参数化构件；sculta 无 include，复制到近景场景的共享构件必须同步镜像。
_Avoid_: 组件库、素材库

**位图贴图**:
嵌入 GLB 的 PNG 透明/平铺图像材质（8 类程序化平铺纹理 + 5 张 `assets/signs/` 预烘焙透明底中文标识），用于瓷砖缝、板缝、窗格、文字等表面细节；由确定性 GLB 后处理接入并保留源材质颜色因子。**静态 sculta 渲染与图集只表现几何与纯色材质，位图贴图与中文标识仅在 GLB/WebGL 查看器中可见。**
_Avoid_: 材质图、皮肤

**已移除体量**:
官方总平面图与一手照片未确认、已从当前模型删除的体量：图书馆侧学生活动中心、宿舍排西侧培训中心、第三食堂。它们只作为历史记录出现在旧 ADR/交付记录中，不得作为当前建筑重新加入；再次引入必须先补图面或照片证据（见 ADR 0007）。行政楼原亦列于此，但 2026-12-28 依平面修正 P0-10（南/西南位、东西长轴 ~80×20 m）与 `行政楼正面` 照片（ADR 0013）重新加入，不再属于本组。**连廊**原亦列于此，但 2026-12-29 依用户现场照片（ADR 0014）恢复：teach_1–2、teach_2–3 五层；teach_3–行政楼 3/5 楼；teach_1–综合楼 1–4 楼（5 楼无）。
_Avoid_: 占位楼、未建楼

**静态渲染**:
sculta 0.5.1 `render` 的固定棚拍输出，只含几何与纯色材质，不渲染位图贴图，不能移动光位；展示页图集由静态渲染经统一调色/裁切生成，3D 贴图与中文标识以 GLB/WebGL 为准。
_Avoid_: 最终渲染、真实光影

**第一人称漫游**:
以人眼高度和步行输入在校园模型中移动的浏览模式；眼高 1.6 m，桌面 WASD/鼠标，手机左摇杆/右拖拽。
_Avoid_: 第一视角、FPS 模式

**独立漫游页**:
与展示页并列、专门承载第一人称步行的单文件页面 `walkthrough.html`。
_Avoid_: 漫游模式、子页面

**烘焙贴图**:
由离线渲染器预先算出的光照/AO 图像，运行时作为材质贴图使用；本项目的三套光照是 AO/ORM 加灯光参数的近似，不是三次真实重烘。
_Avoid_: 光照图、渲染图

**AABB 碰撞清单**:
构建期从 GLB 命名节点导出的轴对齐包围盒列表，运行时用于步行碰撞。
_Avoid_: 碰撞网格、物理体

**三套光照**:
白天、黄昏、夜晚三组可切换的运行时灯光与贴图配置。
_Avoid_: 多套烘焙、时段

**漫游入口**:
展示页 `index.html` 上进入独立第一人称页面的按钮或链接。
_Avoid_: 漫游模式、子页面

**碰撞清单**:
构建期由 `scripts/build-collision-manifest.py` 从 GLB 命名体量（建筑、围墙、树冠）包围盒导出的 AABB JSON（`walkthrough-collision.json`，带 `nodes` 来源与胶囊半径/身高）；漫游运行时只读该清单，不逐 mesh 扫描，也不挡道路、广场与细节。
_Avoid_: 碰撞网格、碰撞数据、BVH

**漫游验收契约**（walkthrough contract）:
`scripts/walkthrough-contract.json`（v1）是漫游页两个自动化验收 runner（`verify-walkthrough.js` 冒烟与 `browser-review.js` 复核）的共享契约：`checks[]` 声明每个检查由哪些 runner 产出、哪些 runner 必须产出（`required`），`thresholds{}` 记录加载/帧率阈值与 `max`/`min` 比较方向，`screenshots[]` 列出提交的截图。两个 runner 写报告前按契约自检，缺项即列出并退出 1；`advisory` 检查只记录、不使报告失败（除非显式 enforce）。
_Avoid_: 检查清单、阈值表、检查白名单

**展示页验收契约**（showcase contract）:
`scripts/showcase-contract.json`（v1）是展示页真实浏览器复核的共享契约：`checks[]` 列出 `browser-review-showcase.js` 必须产出的 48 项检查，每项的 `groups` 标出 `verify.py` 六个 seam（`runtime`、`reduced-motion`、`a11y-semantics`、`lightbox-focus`、`metrics`、`a11y-coverage`）各自复检的子集，一项可属多组；`thresholds{}` 记录加载/帧率阈值（默认全部 advisory，CLI/env 可覆盖，`--enforce-thresholds` 才使超限失败）；`screenshots[]` 列出 10 张提交截图。runner 写 `report.json` 前按契约自检，缺项即列出并退出 1；`verify.py` 的 `review.showcase-contract` 校验契约模式、提交报告含全部 48 项且阈值/截图与契约一致。
_Avoid_: 检查清单、阈值表、检查白名单

**planner**:
wrong-nebula 3D 栈的多引擎编排网关（`F:\tools\planner`，stdio JSON-RPC gateway），把跨引擎任务声明为 DAG，`products` 产物写到 staging 而非任意路径。本项目只用它声明证据渲染链（ADR 0011），交付链保持 CLI。
_Avoid_: 构建系统、工作流引擎

**achieve**:
planner 的编排工具，输入 `goals`/`products`/`inputs`（可带 `plan_only` 干跑），输出依赖计划与每产物 receipt（含 staging 绝对路径与 sha256）。多引擎任务必须经它声明，而不是手工 `*_eval`/CLI 链。
_Avoid_: 直接调用、手工链

**DAG**:
planner.achieve 声明的依赖图；本项目的证据渲染链是 flat fan-out（无串行依赖）：`seed_campus`/`seed_gate` 输入 → 3 个 jolteon 参考渲染 + 2 个 hullyeah `bake_maps` 导出。
_Avoid_: 流程、序列

**staging**:
planner.achieve 产物落地目录 `goal-planner-*/<work-*>/products/<goal>/`；`output` 只接受相对路径、不能直写仓库裸目录，故仓库脚本（`scripts/bake-evidence.py`）从 receipt 绝对路径定位并拷贝/校验到 `docs/bake/`。
_Avoid_: 输出目录、产物目录

**证据渲染链**:
`docs/bake/` 下仅作参考/证据的渲染（jolteon 日/暮/夜全景 + 三个改动主体特写 + hullyeah 校门 AO/ORM），交付页从不加载，由 `scripts/bake-evidence.py` 经 planner.achieve DAG 复现；无字节门槛，工具链漂移只记录不改门（ADR 0011、ADR 0012）。
_Avoid_: 参考渲染、证据图

**标语东翼**:
入口综合体（zong）东端的矩形体块 `zong_east_wing`，与西侧「自尊自信/自立自强」由中央玻璃大堂连成一体；屋顶出挑承载橙字标语 `zong_slogan_banner`（「教育要面向现代化 面向世界 面向未来」）。照片读定标语属于综合体东翼、不是独立体块（ADR 0012）。
_Avoid_: 独立标语楼、东附楼

**创新创业玻璃楼**:
`(38, 143)` 的最小玻璃体块（`glass_innov_*` 6 节点，20×14 m、高 15.7 m），正面贴「大众创业 万众创新」横幅；照片 11 只见背景幕墙与横幅，无平面依据，位置与横幅等级保持 `[?]`，装饰级、不进碰撞清单（ADR 0012）。
_Avoid_: 创业中心、确认楼体

**小提琴雕像**:
入口广场草坪上的站立女性青铜像（`violin_statue_*` 9 节点，`(12, 156)`），与现有坐姿吹笛像 `flute_*` 是不同雕塑、分开命名；存在性 `[V]`、位置 `[I]` 近似（ADR 0012）。
_Avoid_: 第二尊雕塑、音乐雕像

**宿舍双条带**:
宿舍每层的两条红橙带：下线 `dorm_bands_*`（z0 3.6 m）与上线 `dorm_bands_b_*`（z0 4.4 m，高出 0.18 m），仍在 `dorm_body_*` 的 z 区间内，故宿舍包围盒与碰撞盒不变。C 形 `dorm_c_band_seam_*` 保持单条缝，是声明的偏离项（ADR 0012）。
_Avoid_: 楼层线、腰线

**塔楼色序**:
彩色塔楼横档自底向顶的颜色顺序，照片 03 近景读定为蓝/黄/红/绿（照片 06 全景低分辨率冲突，以近景为准）；`gzwpc.sculta` 与 `gate.sculta` 同步（镜像规则）。
_Avoid_: 彩旗顺序、竖条色
