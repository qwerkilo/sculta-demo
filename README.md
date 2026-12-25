# sculta demo

sculta-3d 0.5.0（纯 Rust / WASM 无头 3D 建模引擎）在本机的演示与建模工程。

## 广东女子职业技术学院 · 番禺主校区校园沙盘

番禺主校区的彩色示意沙盘（示意布局，非测绘；以低模体量与配色打底，图书馆、圆形展厅、教学组团、宿舍、食堂、体育馆、艺术楼、实训楼、东西校门与景观已统一为 C 级近景细节：全校 C + 光影；页面内嵌 Meshopt 压缩 GLB，完全离线）。模型按学校官方总平面图与公开资料校正：**正门为北门**（市莲路，正对地铁 4 号线石碁站），入口序列是**扇形放射广场 → 弧形综合楼 + 圆形展厅**；图书馆在圆形展厅正南、5 层、南北长向；宿舍为 **3 组 U 形双栋 + 2 栋条形**，只在东南、U 连接体在西、庭院朝东，主食堂夹在 U(3,4)/U(5,6) 之间；11 块球场在田径场正北；田径场/体育馆南北长向，泳池与医务室在体育馆南侧；艺术楼、实训楼与停车场在西侧/西北角；教学区居中，三栋教学楼约 33° 斜列，学术报告厅/阶梯课室在东南；教学组团不保留连廊。行政楼、图书馆侧学生活动中心、宿舍排西侧培训中心、第三食堂与全部连廊在 2026-12-16 按用户复核移除，不再属于当前模型（见 [ADR 0007](docs/adr/0007-remove-unconfirmed-buildings.md)）。当前体量清单与统计入口见 [docs/current-state.md](docs/current-state.md)。

配景补齐了入口、图书馆、宿舍与运动区的多层绿化（乔木、棕榈、绿篱），以及图书馆前庭的白色半身像（低模示意，身份/位置待核实）、吹笛女铜像与水景牌坊（位置示意）；校园内另有人物与车辆点缀。

### 交付状态

- **移除未确认体量（2026-12-16）**：按用户复核删除行政楼（`admin`）、图书馆侧学生活动中心（`activity_center`）、宿舍排西侧培训中心（`training_center`）、第三食堂（`canteen3`）与全部连廊（`cor_1a`/`cor_1b`/`cor_1_platform` 及 `cor_2`–`cor_5`），并删除 `sign_activity_vertical`、`sign_training_vertical` 两个标识及 PNG；教学区保留三栋教学楼、学术报告厅/阶梯课室；全部连廊一并移除。当前产物（数值以 `scripts/showcase-meta.json` 为准）：**644 个命名部件 / 1665 个实例**；未压缩源 GLB **5,540 KB**，Meshopt 压缩 GLB **2,770 KB（约 50.0%）**；单文件页面 **6.14 MiB**；**7 个热点、5 张图集、0 外部请求**；主场景 **13 张位图 / 313 个带 UV primitive**（8 平铺 + 5 标识），教学切片 6 张/39 UV。页面文案、图集标注、`verify.py` 守卫（`model.removed_buildings`、`model.corridors`）与文档同步；决策见 [ADR 0007](docs/adr/0007-remove-unconfirmed-buildings.md)。验收：`verify.py` **157 项 PASS**、`rebuild.py --check` **MATCH**、`browser-review.js` **48/48**（当时；当前计数见 `docs/current-state.md`）（`docs/browser-evidence/`）。
- **基于研究照片的建模精修（gzwpc-research-photo-refinement）ticket 01–10 + review-fix**（2026-12-15，历史记录，含随后已移除的体量）：最终收口完成。按 `research/` 照片证据在官方平面图楼位内完成第二轮体量/立面精修，并把位图贴图与中文标识接入确定性 GLB 后处理。最终产物：**758 个命名部件 / 2262 个实例**；未压缩源 GLB **6,714,528 bytes（6557 KB）**，Meshopt 压缩 GLB **3,338,912 bytes（3261 KB，约 49.7%）**；单文件页面 **7,172,020 bytes（6.84 MiB）**，`index.html` 逐字节相同，`.nojekyll` 存在；**7 个热点、5 张图集、0 外部请求**。`python scripts/verify.py` **160 项 PASS**（模型/纹理/页面三层守卫，含桌面 1440×900、手机 390×844 touch、无 WebGL 回退；原 148 项 + 优化轮运行时/无障碍/字体/编码/构建守卫），`python scripts/rebuild.py --check` **MATCH**；真实 Chromium/Playwright `file://` 复核脚本与截图/report 已提交（`scripts/browser-review.js`、`docs/browser-evidence/`；桌面 1440×900、手机 390×844，WebGL 开启，（当时）**48 项检查**）：确认贴图与中文标识可见、无空白面板/明显穿插、热点交互正常、0 console/page error、0 外部请求。逐项几何改动：ticket 02 培训中心（西长立面橙红竖向肋板 + 空白白色标识墩竖排金色位图「培训中心」+ 北半白墙橙色横带与成对窗）；03 宿舍群（外廊白色女儿墙/深色阴影缝/压顶，窗位 7→11 开间 @3.6 m，仅每栋一条长立面，8 栋 U 形/条形位置与红带不变）；04 实训楼（30×22 m 固定，6 层叠层连桥、圆形奶油色圆柱与栏杆/百叶背板）；05 艺术楼（突出白色楼梯塔 +2.8 m、南/东立面 7+7 竖向肋板与东立面 5 道层缝；白色附楼与玻璃桁架桥因用地限制延后）；06 教学组团（报告厅 4 级阶梯屋面至 11.25 m + 南/北/中百叶带，阶梯课室第四道屋面带，主场景与教学切片同步）；07 体育馆（屋面减薄至 0.40 m、檐口 0.45×0.55 m、13 榀桁架 @5 m、斜梃 10+10、红棕色端墙、绿色玻璃转角外凸 +2.0 m 东/南；review-fix 恢复原 55×70 m 主体与 66×80 m 屋面足迹的 80 m 南北向跨度，东北 10.5×2 m 角部在培训中心立面前收分，东檐口/上弦同步收至 78 m，屋檐仍高于池岸 17.6 m 且无实体相交）；08 入口地标（圆展厅总高 11.93 m + 檐下深色带形窗，图书馆实心屋顶塔改为 4 柱开敞白框架 + 顶梁 + 独立盖板，北门/图书馆特写同步）；09 公共小项（广场中心环移至 (48,190) 并与北门特写一致、侧门净宽 6.0 m、学生活动中心竖排中文位图标识；食堂标识/体量因无外观证据未改）。review-fix 另修正：页面统计/尺寸改为 `showcase-meta.json` 占位符（15 纹理/374 UV、49.7%、11.93 m、6.0 m 不再硬编码）；`texture-glb.py` 使用共享 `glb_json.py` 读写、保留源材质颜色因子、嵌入 `assets/signs/` 预烘焙 PNG（无需运行时字体）；7 热点坐标校准（广场中心环/教学楼/宿舍）；验证缝改检查刚导出的暂存 GLB 并补纹理计数/特写/标识 UV 朝向/材质因子守卫；Chromium D3D11 参数仅在 Windows 默认启用并可经环境变量关闭/追加。**已知限制与延后项**：静态 sculta 渲染与图集只表现几何与纯色材质，程序化位图贴图与中文标识仅在 GLB/WebGL 可见；证据缺口仍按 `[V]`/`[I]`/`[?]` 标注（行政楼立面、东西校门形式、食堂外观、连廊标高/开敞度、雕像身份等，逐项见下方「证据分级」）；艺术楼附楼+玻璃桥因东侧仅 9 m 净带（北有树列、西临道路/路灯、南有雨棚台阶）延后；食堂标识与体量因无外观证据不变；学生活动中心体量仍为推断示意；侧门为简化形式；图书馆入口台阶高于地面 0.2 m 为既有保留；结构/测绘级精度、室内、照片裁切贴图仍不在范围内。ticket 10 真实浏览器复核发现并最小修复两处朝向问题：中文位图标识在朝北（-z）/朝东（+x）面 UV 镜像、北门英文 3D 校名在街面视角镜像（`gzwpc.sculta` 与 `gate.sculta` 同步）；修正后重建并复验。
- **本地 MCP/skills 驱动的优化轮（local-mcp-skills-optimization）ticket 01–06 实现、验收与远端交付**（2026-12-15）：运行时改为**按需渲染**（空闲停止 rAF）、**静态阴影贴图**（加载后只渲染一次，灯光/模型变化才刷新）、**WebGL 上下文丢失提示/恢复/重新载入回退**、**自适应画质**（桌面 high DPR 上限 2 / 2048² PCFSoft；受限/移动端 low DPR 上限 1.5 / 1024² PCF，可用 `?quality=low` 查询参数或 `window.CAMPUS_VIEWER_QUALITY = 'low'` 覆盖）；页面支持 `prefers-reduced-motion`、查看器/画布/热点分组 ARIA、热点面板 `aria-live`、键盘操作热点与图集、灯箱焦点陷阱/Escape 关闭/焦点返回触发项；`verify.py` 子进程输出改为 UTF-8 安全解码，图集使用仓库固定字体子集 `scripts/fonts/DroidSansFallbackFull-subset.ttf`（14,596 B，75 字形，Droid Sans Fallback 子集，Apache-2.0，仅构建期使用）；新增仓库内 `package.json`/`package-lock.json`（three 0.185.0、esbuild 0.25.10）与 `scripts/build-viewer.mjs`；CI 增加 `npm run check:viewer`、`rebuild.py --check` 与真实浏览器复核。**最终统计**：模型保持 **758 部件 / 2262 实例**、源 GLB **6557 KB**、压缩 GLB **3261 KB**、7 热点 / 5 图集 / 0 外部请求；页面 **7,172,020 bytes（6.84 MiB）**；`verify.py` **160 项 PASS**、`rebuild.py --check` **MATCH**、`npm run check:viewer` **MATCH（661067 bytes，sha256 `b8ee64e9...`）**；`scripts/browser-review.js` **48 项检查通过**（当时；当前计数见 `docs/current-state.md`）（桌面 1440×900、移动 390×844、DPR 上限、低画质覆盖、上下文丢失恢复、可访问性/键盘/减弱动效/触控拖动与缩放、加载耗时与 FPS 记录；`docs/browser-evidence/report.json` + 10 张截图；阈值可配置且默认记录型，0 页面/控制台/外部请求错误）；Windows 可复现验收与固定图集字体跨 OS 字节一致。**约束与门禁**：本轮无模型几何改动；ticket 01–06 全部完成，优化 spec 已标记 completed（tickets resolved）；ticket 06 已完成远端交付，将 `integration/local-mcp-skills-optimization`、`integration/gzwpc-showcase-delivery` 与 `main` 推送到远端并核对 GitHub Pages 页面字节/sha 与本地 `index.html` 一致；ticket 08 人工真实浏览器走查保持 `ready-for-human`，自动化复核不等同于人工视觉/fps 验收（移动端证据为 Chromium 模拟，真机仍待测）。CI workflow 已配置于 `.github/workflows/verify.yml`；本地验收在 Windows 完成，未在本机观测 Linux CI 运行结果。
- **官方总平面校正（gzwpc-plan-correction）ticket 01**（2026-12-14）：北向竖版基准重排完成。base 改为 **300×480 m**（旧版 420×320 横版）；北门在扇形广场西北角，月牙综合楼包南/东南，圆形展厅在月牙东北端，图书馆在展厅正南；宿舍排、球场、田径/体育馆/泳池/医务室、教学/行政/学术报告厅、艺术/实训/停车、食堂/学生活动中心占位全部迁到官方图分区；新增东北**侧门**与四周边界墙；道路骨架/校门/景观实例重排。模型 **665 个命名部件 / 1996 个实例**；未压缩源 GLB **4,487,644 bytes（4382 KB）**，压缩 GLB **1,535,132 bytes（1499 KB）**；单文件页面 **4,630,120 bytes（4.42 MiB）**。`verify.py` **115 项 PASS**（新增 10 项布局/朝向/边界/校门/旧位置守卫）。02/03 仍负责分区细节（U 形镜像、主食堂入排、11 块球场、图书馆/体育馆/田径场南北长向、行政楼到 teach_3 西南），04 负责热点/图集/北门/图书馆特写与页面文案；当时页面的热点坐标、5 张图集和 gate/library 特写仍为旧版，属预期中间态，随后由 ticket 04 重建。与官方图的并排对照见 [`docs/plan-correction-01-compare.png`](docs/plan-correction-01-compare.png)。
- **官方总平面校正（gzwpc-plan-correction）ticket 02**（2026-12-14）：入口/教学/行政/学术报告厅/艺术/实训/停车按官方图细排。北门落到扇形广场西北角；弧形综合楼改为包东/南的**非对称月牙**（12 段弧，西端在南、东北端接圆厅），圆形展厅在月牙东北端，图书馆旋转 90° 成**南北长向**并位于展厅正南；教学 1/2/3 由 15° 转到 **约 33°**、自西南向东北错位，行政楼移到 teach_3 **西南**（长边东西），学术报告厅/阶梯课室移到教学组团**东南**（review 06 修正；ticket 02 曾误放东北），第一阶梯课室接 teach_1 东北端，五段连廊全部按新坐标重接；艺术楼仍在实训楼北侧，两组西移让出中部道路，停车场移到**西北角**（艺术楼北侧）；原 `training_center` 体量**重命名为学生活动中心**（review 08 按官方三维地图另补独立培训中心，见下），不再把「教师公寓」当作图面事实。模型 **665 个命名部件 / 1996 个实例**；源 GLB **4,330,780 bytes（4229 KB）**，压缩 GLB **1,503,288 bytes（1468 KB）**；单文件页面 **4,576,932 bytes（4.36 MiB）**；`verify.py` 新增月牙/圆厅/图书馆正南/教学角度/行政西南/报告厅东南/停车场西北/旧位置守卫，**55 项模型检查 PASS**（页面 seam 在重建后复验）。与官方图的并排对照见 [`docs/plan-correction-02-compare.png`](docs/plan-correction-02-compare.png)。页面热点/图集/北门/图书馆特写随后由 ticket 04 重建。
- **官方总平面校正（gzwpc-plan-correction）ticket 03**（2026-12-14）：宿舍/食堂/球场/体育区按官方图重排。8 栋宿舍 = 3 组 U + 2 条形，从南到北为 **条形 8 – U(1,2) – U(3,4) – 主食堂 – U(5,6) – 条形 7**；U 连接体镜像到**西端**、庭院朝**东**，主食堂 L 形体插入 U(3,4) 与 U(5,6) 之间；球场扩为 **11 块**（西列 1 大 + 2 小，东列 4 篮球 + 4 网/排），全部位于田径场正北、教学区西侧，篮球场补篮筐/中圈/禁区线；田径场与体育馆转为**南北长向**（体育馆波形檐口/幕墙整体旋转），泳池在馆南，医务室移到泳池南并加长到 24×8 m；学生活动中心从南排占位体量移到第二食堂与图书馆之间（20×18 m，仍是简化体量）。模型 **693 个命名部件 / 2004 个实例**；源 GLB **4,385,964 bytes（4283 KB）**，压缩 GLB **1,531,832 bytes（1496 KB）**；单文件页面 **4,649,888 bytes（4.43 MiB）**；`verify.py` 新增 `model.dorm_plan` / `model.court_kit` 并收紧球场/体育/旧位置守卫，**118 项 PASS**。与官方图的并排对照见 [`docs/plan-correction-03-compare.png`](docs/plan-correction-03-compare.png)。页面热点/图集/北门/图书馆/教学特写与文案仍按 04 计划重建。
- **官方总平面校正（gzwpc-plan-correction）ticket 04**（2026-12-14）：页面/图集/特写/07 QA 收口。北门特写按新入口重写为**街面机位**（白墙红字、钢架塔、扇形广场、12 段非对称月牙、圆厅在月牙东北端）；图书馆特写改为**南北长向**（橙色南端墙、西侧玻璃槽/入口、屋顶花架）；教学组团特写重建为 **33° 三栋条形楼 + 行政楼西南 + 报告厅/阶梯课室东南（review 06 修正）+ 五段连廊**（三联图：西南侧近景 + 北向顶视 + 楼梯端墙细节）。7 个热点锚点移到新分区；页面文案删除「培训中心/教师公寓」「生活区在东侧」「泳池在馆西」「行政楼保持 P0」等旧说法（review 08 按官方三维地图恢复独立的培训中心并区分图书馆侧活动中心）；图集说明改到 8 栋东南宿舍、11 块球场、南北长向体育馆/泳池/医务室、学生活动中心。`index.html` 成为 `gzwpc-showcase.html` 的逐字节首页副本（`.nojekyll` 保留），`rebuild.py` 重建并 `--check` 比对两者。`verify.py` 新增特写布局守卫、热点锚点/文案守卫和首页/`.nojekyll` 守卫，**124 项 PASS**；页面 **4.38 MiB**，0 外部请求。08 清单同步到新布局，仍待人工走查。
- **官方总平面校正（gzwpc-plan-correction）ticket 05**（2026-12-14）：最终验证与文档。在 integration head（含 ticket 01–04）上 `python3 scripts/verify.py` → **PASS（124 项）**：模型 50（lint 0 错误 / strict 0 warning、**693 部件 / 2004 实例**、外包框 **300.0 × 32.4 × 480.0 m**，布局/朝向/边界/校门/分区/旧位置守卫全绿）、页面 68（页面 **4,593,728 bytes（4.38 MiB）** ≤10 MB、**7 热点、5 图、0 外部请求**、桌面 1440×900 / 手机 390×844 / 无 WebGL 全绿）、光影 2、图集 3、产物 1；`index.html` 与 `gzwpc-showcase.html` 逐字节相同，`.nojekyll` 存在；`python3 scripts/rebuild.py --check` → **MATCH**（模型、压缩 GLB、7 张渲染、5 张图集、页面与首页均可逐字节重建）。README、需求文档、ADR 0005（标记 accepted final 并加 Outcome）与 08 清单更新；无代码改动；08 仍为 ready-for-human。
- **官方总平面校正（gzwpc-plan-correction）review-fix 06**（2026-12-14）：按官方总平面图、官方三维地图与校正报告 §2.5/P0-11 修正学术报告厅方位。`hall_report` 从 `teach_3` 东北的 (48,58) 移到**东端南侧 (38,25)**（24×16 m 紧凑矩形），并把它此前遗留在 (42,1…19) 的阶梯课室附楼 `step_1–3` 一起移到 **x 16–26、y 19–44.2 m**（西侧、短于主厅进深）；第三教学楼东端经 **10.7 m** 短连廊 `cor_4` 接附楼北端，`step_first` 仍在 teach_1 东北端不动。A/C 窗框/玻璃/檐口/屋顶设备全部保留；`teach-closeup.sculta`、`teach-closeup.png`/`-top.png`、`teach.webp` 三联图、页面教学热点/文案、`showcase-meta.json` 与守卫（`model.zone_teaching` 东南、`model.old_positions` 不再是东北、`model.c_detail` 阶梯附楼、`teach_closeup_layout` 短连廊）同步。模型 **693 部件 / 1997 实例**；源 GLB **4,319,712 bytes（4218 KB）**，压缩 GLB **1,520,168 bytes（1485 KB）**；页面 **4,600,992 bytes（4.39 MiB）**；`verify.py` **124 项 PASS**、`rebuild.py --check` MATCH；活动中心仍为 20×18 m 简化占位。
- **官方总平面校正（gzwpc-plan-correction）review-fix 08**（2026-12-14）：按学校官方**三维地图**补回独立的 **培训中心**。三维地图在宿舍排西侧、蕙园 A/B 与学生食堂旁标注了一栋 6 层长楼，而 2D 总平面图没有可读的「培训中心」标签；旧 `training_center` 占位已在 ticket 02 改名并移到图书馆侧成为学生活动中心，两者不是同一栋。新增 `training_center` **17×56 m、6 层、22 m**（x 45–62 / y −68…−12，长边南北），配 C 级窗框/玻璃（东西长立面各 42 樘 + 南端 18 樘小窗）、红色楼板横带、入口雨棚/台阶/竖向金字、女儿墙/压顶、屋顶空调/蓝色水箱/楼梯间与 4 根落水管；`activity_center` 保持在图书馆侧 (84,58) 的 20×18 m 简化体量。`road_ew` 西收、`road_dorm` 移到培训中心西侧，移除 2 棵落在新体量/道路上的树，并把 1 辆车移出路口。页面文案明确「学生活动中心（图书馆侧）」与「培训中心（宿舍排西侧）」是两栋；`verify.py` 新增 `model.zone_training_center` / `model.training_center_detail`，并把旧 (108,55) 位置不得回归、学生活动中心仍在图书馆侧写入 `model.old_positions`；`verify-page.js`/`verify.py` 增加「培训中心」必需要求并禁止「原培训中心占位」等旧混淆。模型 **706 部件 / 2205 实例**；源 GLB **4,403,148 bytes（4300 KB）**，压缩 GLB **1,585,512 bytes（1548 KB，36.0%）**；页面 **4,693,679 bytes（4.48 MiB）**；`verify.py` **126 项 PASS**、`rebuild.py --check` MATCH；7 热点/5 图不变，08 仍为 ready-for-human。
- **展示页走查 09（相机拟合，2026-12-15）**：真实浏览器预走查（Kimi WebBridge，Adreno 840，桌面 1152×720、手机 390×844）发现默认相机过远过低——旧公式用 480 m 长轴同时拟合横纵视场且忽略俯视透视，竖版校园在宽屏舞台只占约 1/4 宽度，手机上北门与扇形广场热点重叠。查看器改为 38° 北侧俯视并按 300×480 m 包围盒 8 个角点对当前视锥拟合（margin 1.10），窗口尺寸变化且用户未拖动时自动重拟合，`回到北门` 按当前视口重算；扇形广场锚点移到 (60,1,−178) 避开北门热点。真实浏览器验证：模型填满舞台高度、7 个热点分开且都在舞台内、聚焦标签页 60 fps（2220×1096 canvas）、图集/灯箱/隐藏热点/重置正常。页面 4,694,161 bytes（4.48 MiB，sha256 `58915595…6efa`），`index.html` 逐字节相同。
- **ticket 01–06**：模型 P0/P1/P2、北门/图书馆特写、图集与主模型重建已完成。
- **ticket 07**：页面内容、响应式与无 WebGL 回退 QA 已完成（2026-12-13）。
- **官方总平面校正（gzwpc-plan-correction）ticket 04 合并后（历史，ticket 05 已复验）**（2026-12-14）：`verify.py` **124 项 PASS**、`rebuild.py --check` MATCH（含 `index.html`）；08 清单已同步到新布局，仍为 ready-for-human，等待真实桌面/手机走查。
- **高模升级（gzwpc-hi-detail）ticket 01**：A 级立面细节基础（窗框/竖梃/窗台/栏杆/雨棚/屋顶设备）已落在图书馆与圆形展厅。
- **高模升级（gzwpc-hi-detail）ticket 02**：A 级细节已铺到其余校园——宿舍屋顶太阳能阵列/蓝色水塔/矩形花架/机房与立面窗、食堂推断立面与屋顶设备、体育馆斜梃幕墙/百叶/檐口桁架/屋面肋、艺术楼窗带/女儿墙、实训楼细百叶/砖墙带/连桥圆柱、学生活动中心（旧 training_center 占位改名，非培训中心）橙肋/金字/屋顶水箱、东西门压顶与板缝、广场/道路灯具与石球。
- **高模升级（gzwpc-hi-detail）ticket 03**：行政楼、三栋教学楼、五段连廊、学术报告厅/阶梯课室升级为 C 近景细节——窗框/玻璃分格/窗台、白瓷砖方柱、不锈钢栏杆、水磨石双深色条带、实体屋面、楼梯端墙红色竖板与 2×4 校训字符块、屋顶白色花架与圆形构件、门廊/雨棚/台阶/灯具/屋顶设备。教学楼立面已改为**红色檐口带 + 红色楼梯间端墙 + 红色竖排校训**，不再每层连续红横带；行政楼在该轮保持 P0 位置 (-78,38)、34×14 m / rot15（低模 ticket 03 体量；2026-12-14 官方图校正 ticket 01 先随教学组团整体平移 +59/+45，ticket 02 再调为 teach_3 西南）；行政楼→第三教学楼为 8 m 东 + 41.6 m 南的 L 形连廊（6×6 m 转折平台，总长 49.6 m），其余四段按总平面连接关系落位。调研的「先东 20–25 m、再东南 15–20 m」受 P0 楼距与 60×15 m 教学楼体量限制无法到达第三教学楼：调研的 20–25 m 东段会让南段穿过第二教学楼（P0 体量下约 14.6 m 就会贴到其西角），因此采用最接近的诚实路线并在 ADR 0003 记录。C 切片为页面放大查看重点。
- **高模升级（gzwpc-hi-detail）ticket 04**：单文件页面装入 A 全校 + C 教学切片。北门特写按主模型重建圆形展厅（平顶环、绿色穹顶与径向肋、白柱廊、红/蓝腰带、白檐口）；新增 `teach-closeup.sculta` C 切片近景并生成三联图集（东南侧近景 + 顶视五段连廊 + 楼梯端墙/校训/连廊柱细节）。图集扩为 5 张，页面 6.19 MiB；07 桌面/手机/无 WebGL 检查重跑通过。
- **高模升级（gzwpc-hi-detail）ticket 05**：最终模型/页面验证与文档完成（2026-12-13）。`python3 scripts/verify.py` → **PASS（79 项）**；`python3 scripts/rebuild.py --check` 确认 A 总览/顶视、C 切片近景/顶视与北门/图书馆特写、5 张图集和单文件页面均可由当前源码逐字节重建；README、需求设计文档与 ADR 0003 更新到最终状态。高模 ticket 01–05 至此全部完成，08 是最后一项人工验收。
- **全校 C（gzwpc-all-c-lighting）ticket 01**：全校建筑与近景升级为 C 级细节（宿舍、食堂、体育馆、艺术楼、实训楼、学生活动中心（旧 training_center 占位改名，非培训中心）、东西门、景观、图书馆与圆形展厅），主模型 **640 个命名部件 / 1904 个实例 / 4181 KB GLB**。
- **全校 C（gzwpc-all-c-lighting）ticket 02**：GLB 以 **Meshopt + KHR_mesh_quantization** 压缩到 **1451 KB（35%）**，页面从 7.82 MiB 降到 **4.29 MiB**；MeshoptDecoder（wasm 内联）打包进查看器，单文件页面在 `file://` 下离线加载压缩 GLB，无 CDN/外部 decoder 请求。未压缩 `gzwpc.glb` 保留为场景源，`rebuild.py` 同时重建两者。
- **全校 C（gzwpc-all-c-lighting）ticket 03**：查看器光影统一为 ACES Filmic（曝光 1.0）+ PCFSoft 2048² 柔和阴影 + 暖主光/冷辅光/半球光 + 基座接触阴影 + 程序化 paper/horizon 背景与雾；7 张正式渲染（含四视图）经 `grade-renders.py` 统一暖调后重出 5 张图集。页面 **4.32 MiB**，`verify.py` **98 项全部 PASS**；无后处理，真机帧率留给 08。
- **全校 C（gzwpc-all-c-lighting）ticket 04**：页面文案/统计从「A 全校 + C 教学切片」改为「全校 C + 光影」——标题、meta、H1 副标题、viewer aria-label、关于/模型说明、页脚与统计区；统计与关于面板显示（当时）640 部件 / 1904 实例、源 GLB 4181 KB、压缩 GLB 1451 KB、页面 4.32 MiB。5 张图集说明复核（总体/总平/北门/图书馆/教学三联图），「示意 · 非测绘」与半身像/吹笛铜像/水景牌坊 caveat 保留；07 桌面 1440×900、手机 390×844、无 WebGL 全部复跑通过。`verify.py` 扩到 **102 项 PASS**（模型 35 + 光影 5 + 页面 61 + 产物 1），页面 ≤10 MB、无外部请求，`rebuild.py --check` MATCH。08 走查清单更新到最终页面；ticket 05 的最终验证以合并后的本页面/本分支为准。08/05 仍未标记完成。
- **全校 C（gzwpc-all-c-lighting）ticket 05**：最终验证与文档完成（2026-12-14）。在合并后的 integration head（含 ticket 01–04）上 `python3 scripts/verify.py` → **PASS（102 项）**：lint/strict、640 命名部件 / 1904 实例（审查修正后为 654）、压缩 GLB 的 `EXT_meshopt_compression` + `KHR_mesh_quantization` 与内嵌 MeshoptDecoder、页面 4.32 MiB ≤10 MB、0 外部请求、7 热点、5 图、桌面/手机/无 WebGL 全绿；`python3 scripts/rebuild.py --check` → **MATCH**，5 张图集与单文件页面等正式产物均可由当前源码逐字节重建。README、需求文档、ADR 0004 与 08 走查清单更新到最终状态；08 仍为 ready-for-human，05/08 的 tracker 状态由编排者更新。
- **all-C 审查修正（`ticket/allc-review-fixes`，2026-12-14）**：按 review 逐条修正——`gzwpc-quad.png` 纳入统一调色（7 张正式渲染全覆盖）；移除查看器 `scene.userData.lighting` 测试标记，改为断言真实渲染器/灯光属性；GLB JSON 读取收敛到 `scripts/glb_json.py`；光影检查拆成源码/打包/图集/纸底四个焦点；页面尺寸替换改为 `__PAGE_MB__` 专用占位；`meta.glb_compressed_kb` 缺失时硬失败；`stage-backdrop` 的查看器纹理与 CSS 舞台分开断言；东西门“只做压顶/板缝”的旧说明更新为示意性墩板/梁底/门灯词汇；泳池/跑道在 P0 尺寸内补 C 级池岸/出发台/泳道/终点触板/球门网/看台座椅/栏杆/台阶/角旗；新增 `docs/lighting-before-after.png` 光影前后证据；README 不再断言固定的无头 shader 警告条数（ticket 03 记录 3 条，最终复验 2 条，条数随运行变化）。重建后 **654 个命名部件 / 1904 个实例 / 4312 KB 源 GLB / 1482 KB 压缩 GLB / 4.37 MiB 页面**，102 项检查复验通过。

C 切片连廊做法（历史，2026-12-16 已全部移除）：单层开敞风雨连廊，5 m 宽、3.4 m 净高、4.5 m 柱距、0.55 m 白瓷砖方柱、不锈钢栏杆、水磨石地面双深色条带、实体白屋面；二层玻璃桁架桥只作为调研记录的备选，未默认使用。

all-C 基线（历史，已被官方总平面重排取代，2026-12-14）：**654 个命名部件 / 1904 个实例**；未压缩场景源 GLB **4312 KB（4,415,736 bytes）**，页面内嵌压缩 GLB **1482 KB（1.45 MiB，34.4%）**；展示页 **4,578,784 bytes（4.37 MiB）**（≤10 MB），7 个热点、5 张图集，桌面 1440×900 与手机 390×844 均通过自动化布局/触控检查，无 WebGL 时显示明确回退提示且图集仍可用。`python3 scripts/verify.py` **102 项全部 PASS**（模型 35 + 光影 5 + 页面 61 + 产物 1），0 外部请求、0 页面错误；`python3 scripts/rebuild.py --check` MATCH。

**官方总平面校正 + 研究照片建模精修 + 优化轮 + 2026-12-16 清理后的当前产物**：**644 个命名部件 / 1665 个实例**；未压缩源 GLB **5,540 KB**，压缩 GLB **2,770 KB（约 50.0%）**；单文件页面 **6.14 MiB**（`gzwpc-showcase.html` 与 `index.html` 逐字节相同）；另有独立漫游页 `walkthrough.html`（引用同一份 `gzwpc.compressed.glb`、`assets/campus-viewer.bundle.js` 与构建期 `walkthrough-collision.json`，从北门内侧 1.6 m 眼高、面向中轴进入，桌面 WASD + 鼠标、手机左摇杆 + 右半屏拖拽，胶囊被建筑/围墙/树冠 AABB 挡住，`回到北门` 一键复位，可同标签返回展示页；入口在展示页页首）。主场景 GLB 嵌入 **13 张位图**（8 张程序化平铺纹理 + 5 张预烘焙透明中文标识：北门校名、综合楼左右校名、体育馆、图书馆竖牌），覆盖 **313** 个带 UV 的 primitive；北门特写 10 张/52 UV、图书馆特写 7 张/41 UV、教学切片 6 张/39 UV。`verify.py` 当前为 **194 项检查**（移除培训中心/活动中心专项后；含 `blob:` 本地资源离线判定、模型守卫与 `model.removed_buildings`、贴图/标识材质与 UV/朝向/资产字节/材质因子守卫、桌面/手机/无 WebGL 页面检查、漫游页入口/资源/北门起点/返回/离线检查、漫游页步行/视角/碰撞/手机摇杆检查、碰撞清单结构与命名节点推导/逐字节复现/接线/北门可走检查、运行时/无障碍/字体/编码/构建检查、图集与产物检查）；0 外部请求、0 页面错误；`rebuild.py --check` MATCH（含 `index.html`、`walkthrough.html` 与 `walkthrough-collision.json`）；真实浏览器复核 **48 项通过**（当时；当前计数见 `docs/current-state.md`）（证据 `docs/browser-evidence/`）。历史基线（官方图重排 + review-fix 08 + 走查 09）为 706 部件 / 2205 实例 / 源 GLB 4300 KB / 压缩 GLB 1548 KB / 页面 4.48 MiB / 126 项 PASS。

历史对照（2026-12-14，官方总平面 review-fix 08 修正后；随后由研究照片精修继续深化，2026-12-16 清理已移除其中的行政楼/活动中心/培训中心/第三食堂/全部连廊）：重出的全校 C 总览/顶视/四视图、教学组团近景/顶视与北门/图书馆特写和仓库正式渲染逐字节一致；5 张图集与单文件页面也可由当前源码逐字节重建。对照官方总平面，北门在扇形广场西北角、非对称月牙包东/南、圆厅在月牙东北端、图书馆在展厅正南且南北长向（橙色南端墙/西侧玻璃槽/屋顶花架）、教学三栋条形楼约 33° 斜置且行政楼在第三教学楼西南、报告厅在东南、五段连廊、宿舍只在东南且庭院朝东、11 块球场在田径场北、体育馆/泳池/医务室南北依次、图书馆侧学生活动中心与宿舍排西侧培训中心两栋均可辨认。仍保留的偏差（教学组团 C 切片沿用低模体量 60×15 m、行政楼 34×14 m；1/2 号连廊长度与连廊标高/开敞度为示意；行政楼立面/东西门/食堂外观/连廊立面等调研缺口；静态渲染固定棚拍光而无法与查看器光位完全一致；北门街面特写中圆厅被 24 m 月牙部分遮挡，属实际遮挡，总览/顶视可见；页面 4.48 MiB 低于 7–8.5 MB 目标但远低于 10 MB 上限；培训中心按 3D 地图推断为 17×56 m、6 层示意体量，未测绘）见文末「已知限制」。

### 展示页

| 文件 | 说明 |
|---|---|
| `gzwpc-showcase.html` | **单文件、完全离线的展示页**（6.14 MiB，全校 C + 光影 + 程序化位图贴图/中文标识，官方总平面校正 + 第二轮研究照片精修 + 2026-12-16 未确认体量清理）：内嵌 Meshopt 压缩 GLB（2770 KB，源 5540 KB）、查看器（three.js 打包 + 内嵌 MeshoptDecoder；按需渲染、静态阴影、上下文丢失恢复、自适应画质）、5 张图集、7 个热点、项目说明与「示意 · 非测绘」声明；桌面 1440×900 / 手机 390×844 响应式，触控目标 ≥44 px，支持键盘与 `prefers-reduced-motion`，无 WebGL 时显示回退提示而图集仍可用。 |
| `index.html` | GitHub Pages 首页，内容与 `gzwpc-showcase.html` 逐字节相同（由 `build-showcase.py` 同时生成，`rebuild.py` 重建/校验）；`.nojekyll` 保留，Pages 无构建步骤。 |
| `walkthrough.html` | 独立第一人称漫游页（`scripts/build-walkthrough.py` 由 `scripts/walkthrough-template.html` 生成，CRLF 产物）：复用 `assets/campus-viewer.bundle.js`、同目录**漫游专用** `gzwpc-walk.compressed.glb`（5129 KB，同几何 + 烘焙 AO/ORM 通道）与构建期 `walkthrough-collision.json`（253 个 AABB），从北门内侧 1.6 m 眼高、面向校园中轴打开；桌面 WASD + 鼠标（点击锁定或拖拽转向）、手机左固定摇杆 + 右半屏拖拽；胶囊（半径 0.35 m、高 1.8 m）被建筑、围墙与树冠 AABB 挡住，`回到北门` / `R` 一键复位；HUD 只有准星、操作提示、7 个底部热点按钮与说明面板、`光照 · 白天/黄昏/夜晚` 循环与返回按钮；提供同标签「返回展示页」与「示意 · 非测绘」声明，无外部请求。展示页页首有「进入第一人称漫游」入口。以 `file://` 直接打开时浏览器默认拦截同目录 GLB 的 XHR，需本地静态服务器或 `--allow-file-access-from-files`，页面自身会给出该提示。 |

展示页由 `scripts/build-showcase.py` 从模板、`gzwpc.compressed.glb`、`assets/campus-viewer.bundle.js` 与 `assets/gallery/*.webp` 组装；漫游页由 `scripts/build-walkthrough.py` 从 `scripts/walkthrough-template.html` 组装（只把共享 GLB/bundle 的体积写进页面，不复制模型）；不要手改生成的 HTML。

### 模型与产物

| 文件 | 说明 |
|---|---|
| `gzwpc.sculta` | 参数化源脚本（644 个命名部件 + 1665 个实例；含可复用 C 级立面/屋顶细节函数、共享构件库、第二轮精修构件与教学楼构件；体育馆屋面 80 m 南北向跨度，东北角收分） |
| `gzwpc.glb` | 未压缩 glTF 2.0 场景源（5540 KB），模型验证缝使用它；经 `texture-glb.py` 后处理嵌入 13 张位图与 UV（313 个带 UV primitive） |
| `gzwpc.compressed.glb` | 页面内嵌的压缩 GLB（2770 KB；`EXT_meshopt_compression` + `KHR_mesh_quantization`），保留原始节点/网格名称与贴图 |
| `gzwpc-iso.png` | ISO 主渲染（2000 px；西南侧/运动区视角） |
| `gzwpc-quad.png` | 四视图（2000 px） |
| `gzwpc-top.png` | 顶视图（1800 px） |
| `gzwpc.svg` | 三视图矢量蓝图 |
| `gate.sculta` / `gate.glb` / `gate.png` | 北门特写（ticket 04 按新入口重写：街面机位，白墙红字、彩色钢架塔、扇形广场、12 段非对称月牙综合楼；圆形展厅在月牙东北端，从正北街面会被月牙遮挡，总览/东南视角可见） |
| `library.sculta` / `library.glb` / `library.png` | 图书馆特写（ticket 04 重建：南北长向 36×55 m、5 层，橙色南端墙与窗下墙、四排大窗、顶层小方窗、西侧通高玻璃槽/入口、白色屋顶花架与屋顶设备、入口雨棚/台阶与圆形花坛） |
| `teach-closeup.sculta` / `teach-closeup.glb` / `teach-closeup.png` | 教学组团 C 级近景切片（ticket 04 重建，2026-12-16 清理后：三栋 5 层教学楼约 33° 斜置、学术报告厅/阶梯课室在东南，无连廊）；`teach-closeup-top.png` 为同场景北向顶视，图集 `teach.webp` 由西南侧近景 + 顶视 + 楼梯端墙细节拼成三联图 |
| `gzwpc-design.md` | 最初的需求与设计文档（布局部分已被调研修正，见文首说明） |
| `docs/sculta-demo-requirements-design.md` | 展示版需求设计（grill 产出） |
| `research/gzwpc-campus.md` | 校园资料与实景参考调研（原始调研 28 张参考图清单；后续平面校正/精修补充至 `research/gzwpc-photos/` 45 个跟踪文件） |
| `research/README.md` | 17 张补充研究图片的来源/用途说明（2026-12-15 原字节入库，仅作建模参考，不随页面分发；无来源 URL 不编造） |
| `scripts/fonts/DroidSansFallbackFull-subset.ttf` | 固定图集/标语字体子集（17,140 B，94 字形，Droid Sans Fallback，Apache-2.0；来源/重生成见 `scripts/fonts/README.md`、`glyphs.txt`、`LICENSE-Apache-2.0.txt`；仅构建期使用，不进交付页） |
| `package.json` / `package-lock.json` / `scripts/build-viewer.mjs` | viewer bundle 仓库内固定构建（three 0.185.0、esbuild 0.25.10，均为 `devDependencies`；`npm run build:viewer` / `check:viewer`；`node_modules/` gitignore，仅供构建，不进入页面） |
| `docs/browser-evidence/` | 真实浏览器复核证据：`report.json`（展示页检查，计数见 `docs/current-state.md`；桌面/移动/DPR/低画质/上下文丢失/可访问性/减弱动效上下文）与截图；`walkthrough-report.json`（漫游页检查，计数见 `docs/current-state.md`；桌面/手机/碰撞/冲刺/减弱动效/无 WebGL 上下文、加载时间与交互帧率）与 `walkthrough-*.png` |

### 重建

规范重建只需一条命令（主模型/GLB/ISO/顶视/四视图/SVG、北门/图书馆/C 教学切片特写、四份 GLB 的确定性纹理后处理、压缩 GLB、7 张正式渲染统一调色、5 张图集、单文件页面、`index.html`、漫游页 `walkthrough.html`、碰撞清单 `walkthrough-collision.json` 与 `scripts/showcase-meta.json`）：

```powershell
cd F:\sculta-demo   # 本机 Windows 检出；其他平台/CI 用对应仓库根目录
python scripts/rebuild.py
```

只校验、不写正式产物：

```bash
python scripts/rebuild.py --check   # 在 .rebuild/ 内重建并逐字节对比，漂移时非零退出
```

模型 eval/export/render 全部走官方 `sculta` 入口：`npx -y sculta-3d@0.5.0` 只是 `sculta-3d 0.5.0` **Rust/WASM 引擎**的 Node 启动包装（版本必须钉死：0.5.0 默认 `--strict`、拒绝摄动布尔，且改变 GLB 字节与渲染；0.5.0 的 GLB 导出还嵌入约 2.7 MB 的 `extras` 溯源元数据，`texture-glb.py` 通过 `glb_json.strip_sculta_extras` 剥离——meshopt 不压缩 GLB 的 JSON chunk，不剥离会把页面从约 6.1 MiB 推高到约 8.9 MiB）；`opencode.json` 里的 `sculta` MCP 运行独立安装的包（当前 0.4.7），GLB 字节与 0.5.0 不同，故 **MCP 与 CLI 不等价**，正式产物只走钉死的 CLI；`verify.py`/`rebuild.py` 不包含 DSL 的 JS/Python 重实现。`verify.py` 与 `rebuild.py --check` 都只读正式产物；前者把中间结果写入 `.verify/`，后者写入 `.rebuild/`（均已 gitignore）。`scripts/showcase-meta.json` 是部件数/实例数/未压缩与压缩 GLB 体积/热点数/图集数/日期的单一来源，`build-showcase.py`、`verify-page.js` 与 `verify.py` 都从它读取。

### GLB 压缩（all-C ticket 02）

页面内嵌的 `gzwpc.compressed.glb` 由未压缩场景源 `gzwpc.glb` 经固定管线生成（`scripts/compress-glb.py` 封装了同一条命令）：

```bash
npx -y @gltf-transform/cli@4.5.1 meshopt gzwpc.glb gzwpc.compressed.glb \
  --level high --quantize-position 16 --quantize-normal 12 --quantization-volume mesh
```

- 输出使用 `EXT_meshopt_compression` + `KHR_mesh_quantization`；只跑 `meshopt` 一步，不 join/instance/flatten/palette，节点与网格名称、场景图保持原样。
- 体积：`gzwpc.glb` 5540 KB → `gzwpc.compressed.glb` 2770 KB，约 **50.0%**；页面 **6.14 MiB**（ADR 0006 放宽原 10 MiB 硬上限，当前仍低于 10 MiB）。
- 解码器：three.js 0.185.0（r185）与 `MeshoptDecoder`（`meshopt_decoder.module.js`，约 24 KB，wasm 以 base64 内联）打包进 `assets/campus-viewer.bundle.js`（+22 KB）；页面不请求 CDN 或外部 decoder，`file://` 下可直接加载。
- 重新生成只压缩 GLB：`python3 scripts/compress-glb.py`；`rebuild.py` 会重新生成它并纳入 `--check` 逐字节对比。编码器对固定输入/版本是确定性的。

### 位图贴图后处理（research-photo-refinement）

`scripts/texture-glb.py` 在 sculta 导出 GLB 之后、Meshopt 压缩之前运行（`rebuild.py` 对 `gzwpc`、`gate`、`library`、`teach-closeup` 四个场景依次执行），保持 sculta 为唯一几何来源：

- 生成本地、无随机种子的平铺 PNG 纹理（瓷砖缝、混凝土板、涂料、屋面、铺装、沥青、地面植被/场地、水面共 8 类），按材质名映射并写入盒投影 `TEXCOORD_0`；保留几何、节点/网格名称与材质基色/金属度/粗糙度因子不变。
- 嵌入 **预烘焙**透明底中文标识 PNG（`assets/signs/tex_sign_*.png`，RGBA `BLEND` + 整面板 UV）：主场景 5 张（北门校名、综合楼左右竖排校名、体育馆、图书馆竖牌），北门/图书馆特写复用对应标识，教学切片仅平铺纹理。源场景的 5 个标识材质本身为白色因子（金色/深铜/红色由 PNG 烘焙），后处理只绑定纹理、设置 `alphaMode=BLEND`/单面（`doubleSided=false`），不再改写颜色/金属度/粗糙度因子，因此换 OS 或没有 CJK 字体的机器也能逐字节重建。
- 仅在标识文字/尺寸/颜色变化时重新烘焙 PNG（需要一次性 CJK 字体，不参与常规重建）：`python3 scripts/texture-glb.py --regen-signs --font <CJK字体>`（Windows 例如 `--font C:\Windows\Fonts\msyh.ttc`；`assets/signs/` 中 5 张 PNG 为受跟踪资产，由验证缝比对嵌入字节）。
- 主场景 GLB 共嵌入 **13 张图像 / 313 个带 UV 的 primitive**；北门特写 10 张/52 primitive（3 标识）、图书馆特写 7 张/41 primitive（1 标识）、教学切片 6 张/39 primitive。所有图像均由脚本程序化生成/预烘焙，不裁切 `research/` 照片、不引入外部材质库；同版本（Windows，Pillow 12.3.0）下重建字节一致，由 `rebuild.py --check` 校验；Linux 上 Pillow 的 PNG/zlib 压缩字节不同（解码像素完全一致，5 张 WebP 图集字节一致），所以 CI 的字节漂移门禁放在 windows-latest 的 `rebuild-drift` job。
- `scripts/glb_json.py` 统一 GLB 头/块读写（`read_glb` / `write_glb` / `read_glb_json`），`texture-glb.py`、`compress-glb.py` 与 `verify.py` 共用，无重复魔数/分块解析。
- **静态渲染限制**：sculta 0.5.0 的 `render` 只输出几何与纯色材质，不含位图贴图；因此 7 张正式 PNG 与 5 张图集只表现几何、配色与统一调色，程序化位图贴图与中文标识仅在 GLB/WebGL（页面 3D 查看器）中可见。真实浏览器复核见下方 ticket 10 记录。

### 光影（all-C ticket 03）

查看器（`scripts/campus-viewer.js`）：

- ACES Filmic 色调映射，曝光 1.0；桌面 high 画质为 PCFSoft 柔和阴影（2048² shadow map，正交范围 ±360 m，`bias -0.0005` / `normalBias 0.05`）；移动端/受限设备 low 画质降为 1024² PCF + DPR 上限 1.5（桌面 DPR 上限 2），可用 `?quality=low` 查询参数或 `window.CAMPUS_VIEWER_QUALITY = 'low'` 显式覆盖。
- 主光（暖 `0xfff1d6`，2.65，东北高位）、辅光（冷 `0xd9e6f2`，0.72，西南）、半球光（天空 `0xe7eff7` / 地面 `0x8a7458`，1.12）。
- 地面接触阴影：基座下方一张 256 px 程序化软阴影贴图（1.24× 基座足迹，0.62 透明度），不依赖 SSAO。
- 背景/地平线：程序化 paper→horizon 竖向渐变 + 主光方向暖辉光；`Fog(0xf0e6d6, 800, 2800)` 让模型远端融入背景。舞台 CSS 使用同一组渐变，无 WebGL 回退也保持同一色温。
- **按需渲染与静态阴影（optimization ticket 03）**：查看器空闲时不调度 `requestAnimationFrame`、不重绘；相机/控制器变化、阻尼收敛、窗口 resize、标签页恢复可见、热点/面板变化时按需绘制。阴影贴图 `shadowMap.autoUpdate=false`，加载完成后只渲染一次，仅在灯光/模型变化时通过 `refreshShadows` 主动刷新；上下文丢失时暂停帧调度并显示带 `role="alert"`/`aria-live="assertive"` 的提示与「重新载入页面」按钮，恢复后重建阴影并重绘。手机 low 画质已降低阴影分辨率与 DPR，帧预算主要剩 Meshopt 解码与交互帧；真机帧率仍留 08 人工确认。
- **可访问性与减弱动效（optimization ticket 04）**：`prefers-reduced-motion: reduce` 下关闭/缩短非必要 CSS 过渡与动画，并关闭查看器阻尼（手动旋转/缩放仍可用）；查看器容器为 `role="region"` + 标签，画布为 `role="img"`，热点按钮有名称与 `aria-pressed`，说明面板 `aria-live="polite"`，图集按钮可聚焦并以 `role="dialog"`/`aria-modal`/`aria-labelledby` 打开灯箱；灯箱打开时焦点进入对话框并限制 Tab/Shift+Tab，Escape 关闭，关闭后焦点返回触发项；支持 Enter/Space 打开图集与键盘热点浏览，触控拖动/双指缩放保留。
- 不引入 SSAO/bloom 等后处理；静态阴影与自适应画质已降低空闲与移动端开销。

静态图集：

- sculta 0.5.0 的 `render` 是固定 studio，只有 `--view`/`--size`，没有光位、色温或曝光参数。因此 `scripts/grade-renders.py` 对 **7 张正式渲染**（主 ISO/顶视/四视图、北门、图书馆、教学近景/顶视）统一套用一条确定性调色（曝光 1.0、对比 1.025、暖白平衡 1.025/1.0/0.945），再由 `prepare-images.py` 裁切为 5 张 WebP。四视图 `gzwpc-quad.png` 只作为正式渲染同步调色，不进入图集。
- 限制：sculta 0.5.0 的静态渲染无法移动光位，只统一了曝光与色温；这是渲染器的能力边界，不是有意省略。`rebuild.py` 会先重出渲染、再调色、再生成图集，`--check` 可逐字节复现 5 张图集与 quad。
- Before/after：`docs/lighting-before-after.png` 用同一份全校 C 模型的图书馆视图对比光影前后（前：`c222840^` 固定棚拍光 + 旧图集调色；后：当前查看器光影 + 统一调色），查看器参数见上一节。

图集文字使用仓库固定字体子集：`scripts/fonts/DroidSansFallbackFull-subset.ttf`（**14,596 bytes**，75 字形，Droid Sans Fallback 1.00c 子集，Apache License 2.0；来源、字形清单与重生成步骤见 `scripts/fonts/README.md`、`scripts/fonts/glyphs.txt`、`scripts/fonts/LICENSE-Apache-2.0.txt`）。`prepare-images.py` 默认优先使用该 fixture，因此 `teach.webp` 等 5 张图集在 Windows、Linux 与 CI（Pillow 12.3.0）上字节一致；`--font PATH` 或 `SHOWCASE_FONT` 仍可用于本地实验覆盖。字体只在生成图集时读取，交付的单文件页面内嵌 WebP、运行时不加载字体。

`gate.sculta`、`library.sculta` 与 `teach-closeup.sculta` 都是独立近景场景，各自复制了主场景的一部分 C 级构件（sculta 没有跨场景 include）：`gate.sculta` 复制北门/扇形广场/非对称月牙/圆形展厅套件，`library.sculta` 复制南北长向图书馆套件，`teach-closeup.sculta` 复制 33° 教学组团/报告厅/阶梯课室切片（无连廊）。修改主场景对应构件时需同步这些文件，这是为独立渲染特写而保留的固有重复，不是遗漏。

查看器源码在 `scripts/campus-viewer.js`（three.js 0.185.0 + OrbitControls + GLTFLoader + MeshoptDecoder）。构建工具链由仓库根目录 `package.json` / `package-lock.json` 固定为 `devDependencies`（`three` 0.185.0、`esbuild` 0.25.10），构建脚本为 `scripts/build-viewer.mjs`；`node_modules/` 已 gitignore，仅供构建，不会进入交付页。用 Node 24 + npm 在仓库根目录执行：

```bash
npm ci
npm run build:viewer   # 重新生成 assets/campus-viewer.bundle.js
npm run check:viewer   # 在临时目录重建并与 tracked bundle 逐字节比对，不写仓库文件
```

`check:viewer` 输出 `viewer bundle MATCH: 673435 bytes sha256=18ae3c965767835e7e725341450e4b3160363896f4a8982b448cf2ee2bc55e1d`（与 tracked `assets/campus-viewer.bundle.js` 一致）；不再依赖 `/root/viewer-build` 等仓库外构建目录。`node_modules/` 已 gitignore，仅构建期使用，交付页保持单文件离线、0 运行时外部依赖。

### 验证（模型 + 页面双缝）

```bash
python3 scripts/verify.py
```

一条命令依次检查两侧：

- **模型缝**：`sculta lint` 与 strict `eval` 退出码为 0、无错误；导出 GLB 并解析（GLB 结构、节点包围盒、校园尺度、无失控部件、地标命名部件），断言官方图布局守卫（300×480 m 竖版基准、北门扇形门位、非对称月牙/圆厅—图书馆正南、33° 教学/报告厅东南、11 块球场、田径/体育馆南北长向、宿舍 U 朝向/食堂插入、旧位置不得回归），以及第二轮精修守卫：宿舍外廊女儿墙/阴影缝/11 开间（`model.dorm_corridor`，每栋一条长立面）、实训楼 6 层连桥/圆圆柱（`model.shixun_courtyard`）、艺术楼突出楼梯塔/肋板（`model.art_tower`）、报告厅阶梯屋面/百叶/第四屋面带（`model.teaching_roofs` 与教学切片镜像）、体育馆薄屋面/13 榀桁架/红棕端墙/外凸玻璃转角（`model.gym_refinement`，恢复 66×80 m 屋面跨度/55×70 m 主体、东北角收分无 3D 相交）、圆展厅 11.93 m + 带形窗/图书馆开敞塔架（`model.entry_landmarks` 与两处特写镜像）、广场中心环 (48,190)/6 m 侧门/食堂净空（`model.plaza_ring`、`model.side_gate`、`model.public_clearance`）。`model.removed_buildings` 断言行政楼、活动中心、培训中心、第三食堂、1 号连廊及两个对应标识不再出现在节点/材质/图像/`assets/signs` 中。验证缝先对暂存 `.verify/gzwpc.glb` 运行 `texture-glb.py` 再检查模型/材质，新增 `model.textures`（13 张/313 UV）、`model.material_factors`（源 baseColor/metallic/roughness 逐索引保留，5 标识白色因子）、`model.sign_assets`（5 张 `assets/signs` PNG 与嵌入字节一致）、`model.sign_wiring`、`model.sign_uv_orientation`（竖向标识面 +u 朝观察者右、v 向下）及特写 `model.gate_textures`/`model.library_textures`/`model.teach_closeup_textures`（10/52、7/41、6/39 及标识朝向）；`model.meta_page` 校验元数据与刚导出的 GLB 一致；重出 ISO 与顶视图，重出北门、图书馆与 C 教学切片特写；报告部件数/实例数。
- **光影/图集缝**：查看器源码检查真实渲染器/灯光属性（ACES/曝光 1.0/PCFSoft 2048²/命名主辅半球光/接触阴影/背景与雾），并断言没有测试专用 scene 标记；打包产物检查这些属性名确实随页面发布；`grade-renders.py` 的 7 个正式渲染目标必须覆盖仓库全部正式 PNG（含 quad）；5 张 WebP 从当前正式渲染重新生成并逐字节比对，另检查统一暖纸底色与尺寸。
- **页面缝**：从当前源码重新构建单文件页到 `.verify/`，用 Playwright（headless Chromium）以 `file://` 打开（完整运行 PASS，项数见 `docs/current-state.md`）；检查模板占位符（`page.template-meta` 禁止 13/313、50.0%、11.93、6.0 m 等可变统计硬编码）与页面按 `showcase-meta.json` 渲染的统计值（`content-meta-stats`），以及打包产物/模板 ARIA 契约（按需 rAF、静态阴影、上下文丢失 UI/恢复、自适应画质）与浏览器复核报告证据（无障碍/减弱动效/键盘/灯箱焦点、稳定相对路径、截图像素字节）/字体固定/编码安全/构建清单守卫：
  - **桌面 1440×900**：零页面报错、7 个热点（与图例的键/标签/顺序一致、全部落在舞台框内、逐个点击打开各自 SPOT 面板）、5 张图集、舞台 CSS 地平线渐变（与查看器 canvas 背景分开断言）、热点/图例/灯箱/显隐/重置交互、官方总平面文案（8 栋东南宿舍/11 块球场/南北长向体育馆·泳池·医务室/33° 教学/报告厅东南/无连廊，且无行政楼/学生活动中心/培训中心/第二食堂/五段连廊/四段连廊等旧说法）、统计与关于（644/1665、源 5540 KB、压缩 2770 KB、页面 6.14 MiB）、页面占位符值（13 张/313 UV、50.0%、11.93 m、6.0 m）、压缩 GLB 扩展与内嵌 decoder、无外部请求；离线请求检查允许 GLTFLoader 为内嵌 GLB 贴图创建的本地 `blob:`/`data:` URL，仍拒绝任何 `http`/`https`/`ws`/`wss` 或跨主机 `file:` 请求。
  - **手机 390×844（touch）**：单栏、导航可见、无横向滚动、26 个可见交互控件均 ≥44 px、7 个热点不出查看器边框、触控交互、图集/关于可读。
  - **无 WebGL**：注入禁用 WebGL 后，查看器显示明确失败提示并禁用 3D 控件，5 张图集/灯箱仍可用，无未捕获页面错误。
- 桌面/手机/回退截图写入 `.verify/screenshots/`；截图前隐藏 3D canvas（无头 SwiftShader 不可靠），仅用于检查布局，不把像素当 3D 验收。
- 无头 SwiftShader 在接触阴影多一个材质时**可能**打印 `VALIDATE_STATUS false` shader 日志（ticket 03 一次记录 3 条，最终复验为 2 条 `wall_white` / `MeshBasicMaterial`；条数随运行变化）。它们不是页面错误（`page-errors` 仍为 0），页面缝仍全部通过；这是无头软件 GL 的已知边界，3D 观感以 08 真机为准。
- 验证产物全部写入 `.verify/`（已 gitignore），不覆盖仓库中的正式产物；完整运行覆盖模型/特写/光影/页面/运行时/无障碍/字体/编码/构建/首页/漫游页/产物，失败时以非零码退出。`verify.py` 子进程输出按 UTF-8 字节捕获并 `errors="replace"` 解码（Windows 不再因 GBK 崩溃）；图集字体固定为 `scripts/fonts/DroidSansFallbackFull-subset.ttf`（`gallery.font-pinned` 校验 14,596 B + sha256；`gallery.font-override` 校验 `--font` 覆盖优先于 `SHOWCASE_FONT` 且字节一致）；`viewer.build-manifest` 校验 package/lock 中 three 0.185.0、esbuild 0.25.10 仅为 `devDependencies` 且 `dependencies` 为空。
- `python scripts/verify.py --skip-model` 只跑页面缝；`--page <文件>` 可对指定页面副本跑页面缝（用于故障注入验证）。
- **漫游页缝**（`page.walkthrough-*`）：`walkthrough.html` 存在且由 `scripts/build-walkthrough.py` 逐字节重建、列入 `rebuild.py` 产物；引用共享 `assets/campus-viewer.bundle.js`、`gzwpc.compressed.glb`（体积与 `showcase-meta.json` 一致）与 `walkthrough-collision.json`；1.6 m 眼高、北门内侧门洞 x、门内 12 m 内 z、眼高处无遮挡、朝向 +z 中轴；同标签返回 `index.html` 的链接与「示意 · 非测绘」声明；无绝对 http(s) 引用；展示页页首入口（`index.html` 与模板，位于 `<main>` 之前）。`scripts/verify-walkthrough.js` 用 Playwright 以 `file://` + `--allow-file-access-from-files` 打开，断言步行模式就绪、相机 y=2.10 m（地面 0.50 m + 眼高 1.6 m）、起点与朝向、仅一次本地 GLB 与一次本地碰撞清单请求（253 个 AABB）、WASD 前后/横移、Shift 冲刺（6 m/s）、拖拽转向、`hall_body` 胶囊阻挡（停在墙外 0.35 m）、`#walk-reset` 回北门、手机左摇杆前进、摇杆推到边缘冲刺与右半屏拖拽、0 外部请求/0 页面错误、返回链接与无 WebGL 回退提示。碰撞清单另有 5 项 `page.walkthrough-collision-*` 检查：结构（kind/排序/胶囊）、每个 box 等于所列命名节点的并集、脚本逐字节复现且列入 `rebuild.py`、页面与运行时接线、北门起点可走且附近有体量。`review.walkthrough-evidence` 校验提交的 `docs/browser-evidence/walkthrough-report.json`：漫游检查全部通过（计数见 `docs/current-state.md`）、`walkthrough.html`/`docs/browser-evidence` 相对路径稳定、7 张 `walkthrough-*.png` 字节一致、6 个浏览器上下文的页面/外部/失败请求为 0（无 WebGL 上下文只允许页面自身的失败日志）、以及 `file://` 桌面 ≤5 s、手机 ≤8 s、交互 ≥30 fps 的阈值记录。`review.walkthrough-contract` 校验 `scripts/walkthrough-contract.json`（v1）：契约模式合法（`checks[]` 的 `runners`/`required`、`thresholds{}` 的 `value` + `max`/`min`、截图（计数见 `docs/current-state.md`））、提交报告含契约要求的全部复核必需检查且无重名（计数见 `docs/current-state.md`）、报告 `thresholds`/`screenshots` 与契约一致、报告信封含 `page`/`ok`/`checks`/`thresholds`/`threshold_results`。两个 runner 写报告前按契约自检，缺项即列出并退出 1；`walkthrough-performance` 标记 `advisory: true`，失败只记录、不使 `ok=false`（`--enforce-thresholds`/runner 环境变量开启才升级为失败）。

Playwright 通过 `PLAYWRIGHT_PATH` 加载（脚本默认 `/root/pw/node_modules/playwright` 仅为旧 Linux 开发机回退）；本机 Windows 使用环境变量 `PLAYWRIGHT_PATH=C:\Users\qwerkilo\AppData\Local\Temp\opencode\pw\node_modules\playwright`、`PLAYWRIGHT_BROWSERS_PATH=C:\Users\qwerkilo\AppData\Local\Temp\opencode\pw-browsers`；CI 在 runner temp 安装固定 `playwright@1.58.0` + Chromium。Chromium 启动参数统一在 `scripts/chromium-launch.js`：`--use-angle=d3d11 --ignore-gpu-blocklist` 仅在 Windows 默认启用，非 Windows 不加；Windows 可用 `SHOWCASE_DISABLE_D3D11=1` 关闭，任何平台可用 `SHOWCASE_CHROMIUM_GPU_ARGS` 追加/覆盖显式 GPU 参数。查看器只接受 `?quality=low|high`；漫游页另有 `?spawn=x,z&yaw=度` 起点覆盖（复位仍回北门），用于复现步行与碰撞检查。无头 Chromium 仍不保证 3D 画面质量，3D 观感需在真实桌面/手机浏览器走查。

### 真实浏览器走查（ticket 08 / ticket 10）

最终页面：`gzwpc-showcase.html`（6.14 MiB 全校 C + 位图贴图版；`index.html` 为逐字节相同的 Pages 首页）。双击用桌面浏览器打开，另把同一文件发到手机浏览器走查；逐项清单见 [`docs/gzwpc-walkthrough-08.md`](docs/gzwpc-walkthrough-08.md)。**ticket 08 保持 `ready-for-human`：自动化复核是证据，不等于人工视觉/fps 验收，也不关闭该人工门禁。**

真实浏览器证据可复现（Chromium/Playwright，`file://`，WebGL 不隐藏 canvas，桌面 1440×900 + 手机 390×844 + 移动 DPR 上限/低画质覆盖/上下文丢失/减弱动效上下文）：脚本 `scripts/browser-review.js` 审计内嵌 GLB 的 13 张纹理/313 UV/5 个标识 PNG 字节与 `assets/signs` 一致、WebGL 实际渲染非空、7 个热点逐一点击、5 张图集、0 console/page error、0 外部请求与失败请求，并记录运行时/可访问性/触控/性能指标，写出 `report.json` 与截图。当前脚本在 Windows 真实 Chromium（ANGLE/D3D11）跑通全部契约检查（计数见 `docs/current-state.md`），证据提交在 `docs/browser-evidence/`（`report.json` 与截图：`desktop-stage-default.png`、`desktop-1440x900-full.png`、`desktop-stage-orbit.png`、`mobile-stage-default.png`、`mobile-stage-touch-pinch.png`、`desktop-quality-override-low.png`、`desktop-context-lost.png`、`desktop-context-restored.png`、`desktop-lightbox-open.png`、`desktop-reduced-motion.png`）。复现命令：

```powershell
# 本机 Windows PowerShell（本检出环境）
$env:PLAYWRIGHT_PATH="C:\Users\qwerkilo\AppData\Local\Temp\opencode\pw\node_modules\playwright"
$env:PLAYWRIGHT_BROWSERS_PATH="C:\Users\qwerkilo\AppData\Local\Temp\opencode\pw-browsers"
node scripts/browser-review.js gzwpc-showcase.html --shots=docs/browser-evidence
```

```bash
# Linux/CI（Playwright 路径按环境替换）
PLAYWRIGHT_PATH=/root/pw/node_modules/playwright \
PLAYWRIGHT_BROWSERS_PATH=/root/.cache/ms-playwright \
node scripts/browser-review.js gzwpc-showcase.html --shots=/tmp/browser-evidence
```

展示页复核与漫游页一样受共享契约约束：`scripts/showcase-contract.json`（v1）列出全部检查（计数见 `docs/current-state.md`）与每项所属的 `groups`（`verify.py` 六个 seam 复检的子集：`runtime`、`reduced-motion`、`a11y-semantics`、`lightbox-focus`、`metrics`、`a11y-coverage`，一项可属多组）、四个记录型阈值（`load_ms` 5000 / `viewer_ready_ms` 10000 / `idle_fps_max` 0.5 / `interaction_fps_min` 30，均 advisory，`--max-load-ms` 等 CLI 参数与 `SHOWCASE_REVIEW_*` 环境变量覆盖优先）与提交截图。`scripts/browser-review.js` 写 `report.json` 前按契约自检，缺项即把检查名打到 stderr 并退出 1，不写报告；`verify.py` 的 `review.showcase-contract` 校验契约模式、提交报告含全部契约检查、阈值与截图与契约一致，六个 seam 直接读取契约分组，不再各自重复检查名。

ticket 10 已完成 agent 侧真实 Chromium/Playwright `file://` 视觉复核（WebGL 开启，桌面 1440×900 与手机 390×844）：确认 3D 画面正常渲染、程序化位图贴图与中文标识（北门/综合楼/体育馆/图书馆）在 GLB/WebGL 中可见、无空白面板与明显穿插/裁剪、7 个热点可点击并更新说明面板、0 console/page error、0 外部网络请求（仅 `file:`/`data:`/`blob:` 本地资源）。优化轮（当时）复核扩展为 48 项：空闲 +0 rAF/帧、静态阴影只渲染一次、刷新/可见性/resize 触发重绘、移动 low 画质 DPR 上限 1.5/1024² PCF、`window.CAMPUS_VIEWER_QUALITY='low'`（或 `?quality=low`）覆盖、上下文丢失提示与恢复重绘、ARIA/键盘热点/灯箱焦点陷阱与返回/减弱动效、触控拖拽与双指缩放；桌面记录 load 864 ms、viewer ready 1650 ms、idle FPS 0、interaction FPS 27.99（该指标为记录型 advisory 阈值，本轮低于 30 目标；漫游页键盘步行同机 50.58 fps，见下节），触控 drag camera delta 459.227、pinch 906.569→686.418；6 个上下文 0 页面/控制台/外部/失败请求；`report.json` 使用仓库相对路径（`gzwpc-showcase.html`、`docs/browser-evidence`），不含本机临时 worktree 绝对路径。阈值可配置且默认记录型（advisory），移动端为桌面 GPU Chromium 模拟而非真机；人工设备观感与帧率仍由 ticket 08 清单与真机判断。

### 真实浏览器漫游复核（ticket 05）

同一脚本复核第二入口：`node scripts/browser-review.js --walkthrough --shots=docs/browser-evidence` 只跑漫游页，`--both` 先跑展示页再跑漫游页；漫游页写入独立的 `walkthrough-report.json` 与 `walkthrough-*.png`，展示页 `report.json` 与截图保持原状。本轮（当时）Windows + Chromium 148（ANGLE/D3D11）实测漫游页检查全部通过（计数见 `docs/current-state.md`）：

- **入口与就绪**：`index.html` 页首「进入第一人称漫游」同标签进入，漫游页 `file://` 就绪 621 ms（desktop load 139 ms）。
- **桌面键盘/鼠标**：W 前进、D 横移、拖拽转向（yaw 180°→−149.8°）、`#walk-reset`/`R` 回北门；键盘步行窗口内 50.58 fps（≥30 门槛）。
- **手机触控**：左摇杆前进（900 ms 内 2.90 m）、右半屏拖拽转向（−34.7°）、0 外部请求、一次本地 GLB + 一次本地碰撞清单。
- **三套光照**：按钮与 `L` 键循环 day→dusk→night→day，曝光 1.00/1.08/1.18、主光 2.65/2.10/0.95，昼/昏/夜截图非空且两两不同，GLB 只请求一次（不重载）。
- **碰撞**：从 `?spawn=104,-190&yaw=0` 直走被 `hall_body` 挡住（脚本按住 W 直到出现碰撞接触、限时 15 s），停在 z=−196.05（墙面 −196.40，胶囊 0.35 m），`inside=0`。（等长固定等待在 CPU 争用下会因步行距离不足而误报 `blocked=0`；改为截止时限的接触轮询，断言不变。）
- **HUD/无障碍**：准星、操作提示、7 个底部热点（逐个打开 SPOT 01–07）、`aria-live` 面板、光照/复位/返回可 Tab、Esc 关闭并把焦点还给热点、无图集/小地图/罗盘/帧率面板、`prefers-reduced-motion` 关闭过渡且随媒体查询实时切换。
- **回退与诊断**：无 WebGL 时显示「漫游初始化失败…WebGL」且无 canvas、0 页面错误；6 个上下文 0 页面/外部/失败请求（无 WebGL 上下文只保留页面自身的失败日志）。
- **加载门槛**：`file://` 桌面 ≤5 s、手机 ≤8 s、交互 ≥30 fps 均满足（`walkthrough-report.json` 的 `threshold_results` 记录桌面 load 139 ms / 就绪 621 ms、手机 load 118 ms / 就绪 374 ms、交互 50.58 fps）。

`file://` 直开漫游页需要浏览器允许读取同目录文件：脚本对漫游上下文追加 `--allow-file-access-from-files`（`verify-walkthrough.js` 同样如此），页面本身仍 0 外部请求；普通双击打开时页面会显示「浏览器默认会拦截本地文件请求」的提示，交付说明保留该限制。

```powershell
# 本机 Windows PowerShell：漫游页单独复核，或两页一起
node scripts/browser-review.js --walkthrough --shots=docs/browser-evidence
node scripts/browser-review.js --both --shots=docs/browser-evidence
```

## 运行环境

- **当前检出（Windows）**：仓库在 `F:\sculta-demo`，ticket 临时 worktree 在 `C:\Users\qwerkilo\AppData\Local\Temp\opencode\gzwpc-*`；Python 3.14（`python`，或 shim `python3`）、Node 24、npm 11。viewer 构建通过根目录 `npm ci` 安装到 gitignored `node_modules/`，不进交付页；Playwright 与浏览器使用临时目录并通过 `PLAYWRIGHT_PATH`/`PLAYWRIGHT_BROWSERS_PATH` 指定。本检出**没有配置 git hooks**（`core.hooksPath` 未设，无自动同步），`.git/info/exclude` 无项目条目，`assets/campus-viewer.bundle.js` 是跟踪文件而非被排除；不依赖 `/root` 或 `/mnt/sdcard`。
- **CI（仓库级）**：`.github/workflows/verify.yml` 有三条 job。`verify` 在 Ubuntu 24.04 上用 Python 3.12、Node 24、Pillow 12.3.0、固定 Playwright 1.58.0 Chromium，运行 `check-eol.py`、`check-tickets.py`、`check-evidence-paths.py`、`check-counts.py`、`npm run check:viewer` 与 `verify.py`；`rebuild-drift` 在 windows-latest 上用 Python 3.14、Node 24、Pillow 12.3.0 运行 `rebuild.py --check`（逐字节）；`browser-review` 在 windows-latest 上用 Node 24 + Playwright 1.58.0 Chromium 运行 `browser-review.js`（展示页 + 漫游页，计数见 `docs/current-state.md`）。平台事实（2026-12-15 实测，当时 Linux `verify.py` 157 项通过）：Linux `verify.py` 157 项通过，但 (1) `rebuild.py --check` 报 15 个 PNG 相关产物漂移（7 张调色 PNG 解码像素完全一致、仅 zlib 压缩字节不同；4 个嵌 PNG 纹理的 GLB、压缩 GLB、单文件页面/首页与 meta 随之不同；5 张 WebP 图集字节一致），所以字节级漂移门禁在生成规范产物的 Windows 工具链上运行；(2) 无头 Linux（SwiftShader）会丢失本页 WebGL 上下文，`browser-review.js` 的阴影刷新/可见性/resize 检查得到 +0 rAF，上下文丢失提示层（`.viewer-notice`）拦截热点点击，所以真实浏览器复核放在使用 ANGLE/D3D11 的 Windows runner 上。Windows 上 Python 子进程调用 `npx` 必须经 `cmd /c npx`（`NPX`），否则 `npx.cmd` 报 `WinError 2`。三条 job 均不依赖机器专属 `/root/viewer-build` 或 `/mnt/sdcard`。
- **MCP**：opencode 全局配置 `~/.config/opencode/opencode.jsonc` 的 `mcp.servers.sculta`（`npx -y -p sculta-3d sculta-mcp`），Code Mode 工具 `eval` / `inspect` / `tx` / `export`。
- **无头浏览器限制**：无头 Chromium/SwiftShader 在截图时会丢 WebGL 上下文，`verify.py` 自动化会隐藏 canvas 只检查布局/交互/回退；真实 3D 观感与帧率需在真实浏览器走查（见 ticket 08 人工清单）。

## 已知限制

- 沙盘按官方总平面重排（北向竖版约 300×480 m），但仍是示意布局，不承诺逐栋测绘精度、间距与比例；不能作为测绘总平面使用。
- 白色半身像为低模示意：第三方配文称其为宋庆龄，但身份与位置均未获一手确认；吹笛铜像与水景牌坊的位置亦为示意，不代表测绘位置。
- 体育馆已加 C 级幕墙/百叶/檐口桁架/屋面肋细节；泳池与操场保留 P0 体量（48×28 m 池区、90×60 m 椭圆跑道/球场），但池岸已补溢水沟、终点触板、出发台仰泳扶手、池边扶梯与泳道砖，跑道/看台已补起终点线、六道起点标记、内圈路缘、球门网、三级看台座椅/前栏杆/两侧台阶与四角旗。仍不声称实测池岸、道次或看台结构；食堂外观没有近景照片，仍按总平面与室内推断做示意。东/西校门形式未核实，只做门墙压顶/板缝与门墩面板、梁底、地脚、壁柱、门灯等**示意性**词汇，不虚构门房/道闸/题字/匾额。
- C 切片沿用低模体量：教学楼按 60×15 m 做近景细节（调研估算约 90×12 m）。2026-12-16 已移除行政楼与全部连廊，不再有行政楼体量、行政楼—第三教学楼 L 形连接或教学组团连廊；学术报告厅/阶梯课室在第三教学楼东南。教学组团图集为同一 C 切片的三联图（西南侧近景/北向顶视/楼梯端墙细节），顶视小图用于读清 33° 斜置的三栋楼与报告厅东南。
- 全部连廊已于 2026-12-16 移除，不再有连廊通行标高或开敞度需要说明。
- 展示页为 6.14 MiB（未压缩 GLB 5540 KB → 页面内嵌压缩 GLB 2770 KB，约 50.0%），ADR 0006 已放宽原 10 MiB 硬上限，当前仍低于 10 MiB；嵌入 13 张 PNG（8 张平铺纹理 + 5 张预烘焙透明中文标识）与 UV 数据。
- **体育馆屋面恢复说明（review-fix）**：git 历史 `b7df37f^` 证明原体育馆主体为 55×70 m（E-W×N-S），原屋面为 66×80 m。现主体保持原 55×70 m，屋面以 55.5 E-W×80 N-S 主块 + 10.5 E-W×78 N-S 东条拼接恢复 66×80 m 外包与原中心；东北 10.5×2 m 角部保持既有收分（该收分原为避让培训中心，培训中心已于 2026-12-16 移除，屋面轮廓不因此改动）。东檐口/东上弦对应收至 78 m，西侧保持 80 m。验证改用三维 AABB 相交判定（`volumes_overlap`）而非二维投影，因此南侧 2 m 悬挑（z 17.6–18.0 m，高于池岸 16.8 m 以上）不再被误报为实体碰撞；与泳池/道路无 3D 体积重叠，也不作“完全无投影重叠”的过度声明。
- **宿舍外廊部分范围**：外廊女儿墙/深色阴影缝/压顶与 11 开间窗位仅加在每栋一条既有长立面（共 8 条），未扩展到全部四面或端墙；这是 ticket 03 的既有范围，本轮 review-fix 未扩大。
- **第二轮研究照片精修的证据边界与延后项**：所有新增细节继续按 `[V]`/`[I]`/`[?]` 标注，不把推断当事实（逐项见下表）。证据缺口仍在：东/西校门形式未核实、食堂外观无近景、图书馆仅 2010 年 640×480 照片、卫星影像日期不明、圆展厅穹顶材料/功能未确认、屋顶「圆点」用途未确认、各栋精确尺寸/层数约 ±1 层或 ±5 m、连廊通行标高/开敞度未确认、白色半身像身份与位置未获一手确认。行政楼、图书馆侧学生活动中心、宿舍排西侧培训中心、第三食堂与 1 号连廊已于 2026-12-16 移除（ADR 0007），不再作为证据缺口或延后项。延后项：**艺术楼白色附楼与玻璃桁架桥**因用地限制延后——东侧仅余 9.0 m 净带（艺术楼外沿至 road_ns），北侧被 y 77..83 / x -93..-57 的树列封住，西侧仅 4 m 且临道路/灯/树冠，南侧为入口雨棚/台阶/楼梯塔；本轮只建突出白色楼梯塔与深化橙色立面肋板。**食堂标识与体量**因无外观证据保持不变（不发明招牌或体量改动）；**侧门**按照片证据简化为 6.0 m 净宽开口/简化墩梁压顶，不添未确认装饰；**图书馆入口台阶高于地面 0.2 m**为既有保留；艺术楼体量内既有两棵树的中心与体量重叠亦为既有保留（未移动楼栋/树木）。
- 人物与车辆仅作点缀，比例偏大，不用于判断真实尺度。
- 模型内中文无法由 sculta `text3d` 直接刻字（仅支持 ASCII）；几何层保留北门英文校名与红色字符块，北门/综合楼/体育馆/图书馆的中文标识由 GLB 后处理以透明位图贴图形式添加（单面，背面不显示镜像文字），仅在 GLB/WebGL 中可见；静态 sculta 渲染与图集只表现几何与纯色材质。
- 静态渲染（sculta）使用固定棚拍光且不渲染位图贴图；查看器使用固定光位的 ACES + 柔和阴影，二者均无昼夜与天气变化。`grade-renders.py` 只统一曝光/色温，不声称静态渲染与 WebGL 查看器光位或贴图一致。
- 无头 Chromium/SwiftShader 在截图时会丢 WebGL 上下文，`verify.py` 自动化会隐藏 canvas 只验证布局/交互/回退；真实 3D 观感与帧率以 ticket 10 的真实 Chromium 截图、优化轮（当时）48 项自动化浏览器证据（`docs/browser-evidence/`）和 ticket 08 人工真机走查为准。手机 low 画质已降为 1024² PCF、DPR 上限 1.5，且阴影静态复用；真机帧率与发热仍待 ticket 08 人工确认（移动端自动化证据是桌面 GPU Chromium 模拟，不是真实手机）。
- 调研参考图（含 `research/README.md` 的 17 张补充图）仅作建模参考，不随展示页分发，也不裁切为贴图；展示页只用自渲染图与自建模型及程序化生成贴图。

### 证据分级（第二轮精修，`[V]` 已核实 / `[I]` 推断 / `[?]` 未核实）

| 特征 | 等级 | 依据与限制 |
|---|---|---|
| 宿舍外廊白色女儿墙、深色阴影缝/压顶、11 开间密窗 | `[V]` 构件形制 / `[I]` 开间与范围 | 2010/2023 照片见白色实心栏板、深色压顶/阴影缝与红横带；11 开间 @3.6 m 为既有节奏加密推断；仅每栋一条长立面，未做全部立面。 |
| 体育馆薄屋面、密桁架、斜梃、红棕端墙、绿色玻璃转角外凸 | `[V]` 形制 / `[I]` 构件尺寸与跨度 | 2026 视频帧与 2010/2023 照片见白色钢桁架、波浪檐口、斜梃、红褐端墙与绿色玻璃转角塔；0.40 m 屋面/0.45×0.55 m 檐口、13 榀@5 m、外凸 +2.0 m 与 80 m 屋面跨度为示意比例，非实测；东北角保持既有收分。 |
| 艺术楼突出白色楼梯塔 + 立面肋板/层缝 | `[V]` 塔/肋板存在 / `[I]` 尺寸与数量；附楼+玻璃桥 `[V]` 但延后 | 2010 照片见中部白色竖向交通塔 + 蓝玻璃/白横带，及橙色竖板/白窗带；+2.8 m、4.2×3.2 m、7+7 肋板/5 层缝为示意；白色附楼+玻璃桁架桥因东侧 9 m 净带等用地限制未落位（推迟，不虚构）。 |
| 学术报告厅阶梯屋面 + 百叶带、阶梯课室第四屋面带 | `[V]/[I]` 屋面 / `[I]` 百叶 | 总平面与卫星见阶梯/斜屋面及四条平行屋面带 `[V]`；无近景立面照片，百叶带位置/数量与窗带为校园语言推断 `[I]`；阶梯课室第四带为既有轮廓内加高条带 `[I]`。 |
| 圆形展厅 11.93 m + 檐下深色带形窗 | `[V]` 高度区间 / `[I]` 带形窗 | 航拍/视频给出约 10–12 m 高度区间，模型 11.93 m 落在区间内；白檐口下深色 `hall_ribbon` 依据照片阴影/带形节奏推断，具体窗格构造未核实。 |
| 图书馆开敞白塔架 + 入口/花架保持 | `[I]` 开敞化 / `[V]` 屋顶机房存在 | 2010 照片与既有模型确认屋顶机房/花架体量；把实心盒改为 4 柱开敞框架+顶梁+独立盖板是按照片轮廓的建筑化推断，非结构实测。 |
| 广场中心环 (48,190)、侧门 6.0 m | `[V]` 位置 / `[I]` 形式 | 广场中心环位置与 2D 平面/北门特写一致；侧门位置按官方图，净宽 6.0 m 开口/墩梁压顶为简化推断，无实景近照。 |
| 实训楼 6 层叠层连桥 + 圆形奶油柱 + 百叶 | `[V]` 形制 / `[I]` 精度 | 2010 实训楼庭院/百叶照片见 6 层开敞连桥、奶油色圆管柱、白色水平百叶；30×22 m 外包固定，桥层 3.5 m 间距、Ø0.30 m 柱与栏杆细部为示意。 |
| 食堂外观/标识、东/西校门 | `[I]` / `[?]` | 无近景照片或一手确认：食堂保持既有推断立面且不加招牌；东西校门只做压顶/板缝/墩板/梁底/门灯示意词汇。 |
| 穹顶材料、屋顶圆点、雕像身份 | `[?]` | 穹顶材料/功能与屋顶圆点用途未确认；白色半身像身份/位置、吹笛铜像与水景牌坊位置均仅示意。连廊已全部移除，不再有连廊等级。 |
