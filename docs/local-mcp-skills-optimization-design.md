# 本地 MCP / skills 驱动的项目优化设计

## Summary

本设计确定 `sculta-demo` 的下一轮优化方向：在保持既有校园模型证据边界、离线单文件展示页、sculta 0.4.6 几何与渲染权威、官方平面图楼位等不变量前提下，优先解决真实用户可感知的运行时体验与工程可复现性问题。范围包括：WebGL 按需渲染/静态阴影/上下文丢失恢复/自适应 DPR、页面可访问性与浏览器复核扩展、Windows 与 CI 可移植性、viewer bundle 可复现构建、AGENTS 与文档状态收口、提交 17 张研究图片，以及把已完成的集成成果推送到远端并核对 GitHub Pages。模型部分不再新增无证据改造，静态图集继续由 sculta 渲染并明确其纯色限制。本地 MCP/skills 按任务匹配使用，不做全量接入。

## Terms

See `GLOSSARY.md`（本仓库使用根词汇表，没有 `CONTEXT.md`）。

本轮未向 `GLOSSARY.md` 引入新的项目领域术语；以下为本文档的工作用语，不进入领域词汇表：

- **运行时体验**：展示页在真实浏览器/手机上的加载、交互、渲染开销、可访问性与离线稳定性。
- **工程可移植性**：同一套重建与验收命令在 Windows、Linux、CI 上行为一致、结果可复现。
- **工具适配**：从本机已装 MCP 与 skills 中按任务选择合适工具，而不是全量接入。

## Why

用户要求“利用本机对应的所有 MCP 和 skills 中合适的部分，对本项目进行优化”。事实排查显示，项目在最近一轮照片建模精修后已经具备 148 项验收、重建漂移检查、真实浏览器复核与完整文档，但仍存在以下高价值差距：

- **页面运行时**：`scripts/campus-viewer.js` 每帧无条件 `requestAnimationFrame` 渲染，2048² PCFSoft 阴影每帧重算，DPR 上限 2，且没有 WebGL context-loss 处理；手机 GPU/电量与稳定性存在明显优化空间。
- **可访问性与复核**：`scripts/browser-review.js` 只验证页面存在、无错误与基本点击，缺少加载耗时、FPS、触控手势、键盘操作、`prefers-reduced-motion` 和可访问性检查；页面本身也有 ARIA、灯箱焦点返回与减弱动效缺口。
- **工程可移植性**：本机 Windows 上默认运行 `python scripts/verify.py --skip-model` 会因 `verify.py` 子进程文本按 GBK 解码崩溃，且 `prepare-images.py` 没有 Windows CJK 字体候选；`teach.webp` 依赖系统字体，跨 OS 字节不可复现；CI 只跑 `verify.py`，不跑 `rebuild.py --check` 或 `browser-review.js`；viewer bundle 构建依赖仓库外 `/root/viewer-build`，且版本与 README 描述不一致。
- **文档与证据**：`AGENTS.md` 的 `/mnt/sdcard`、`/root`、SSH hooks 描述与本机 Windows 检出不一致；研究精修 spec 仍写 `ready-for-agent`；`research/` 下 17 张图片（约 3.6 MB）未跟踪；GitHub Pages 仍可能停留在旧版页面。
- **模型边界**：模型已完成两轮照片精修，剩余项受证据缺口或用地包络限制；静态图集受 sculta 0.4.6 限制只能显示几何与纯色，位图贴图与中文标识只在 GLB/WebGL 可见。

## Locked decisions

本轮 16 个问题均未被标记为 `durable`，因此没有新建 ADR。以下既有约束继续锁定，后续实现不得破坏：

- `docs/adr/0001-low-poly-color-style.md`：低多边形与色彩证据规则。
- `docs/adr/0002-offline-single-file-showcase.md`：单文件离线展示页、`file://` 验收、0 外部网络请求。
- `docs/adr/0005-official-plan-rebuild.md`：官方平面图为唯一布局源、竖版 300×480 m 校园、楼位与证据等级。
- `docs/adr/0006-research-photo-modeling-refinement.md`：照片证据等级、程序化贴图与预烘焙中文标识、模型与静态渲染限制。
- `AGENTS.md`：sculta 0.4.6 固定版本；sculta 为唯一几何/eval/export/render 来源；不手改生成制品；`rebuild.py` 为唯一刷新入口；`showcase-meta.json` 为统计单一来源；7 热点 / 5 图集；`示意 · 非测绘` 与 caveat 保留。

## Routine choices

- **Q1 优化覆盖层面 → A（全项目端到端）**：模型证据边界、WebGL 页面体验、验收自动化、文档同步一起优化；单轮改动面较大，需要更多回归验证。
- **Q2 优先导向 → A（可见质量与技术债并重）**：优先 WebGL/手机体验、模型可信度、验收可靠性；视觉与工程都不追求极端。
- **Q3 本地 MCP/skills 使用程度 → A（按任务选型）**：使用匹配任务的已装工具与 skills，必要时补配置，不做全量接入；部分工具只盘点不启用。
- **Q4 交付形式 → A（设计文档 + 任务单 + 直接实现与验收）**：文本设计文档确认后创建任务单并完整实现。
- **Q5 硬约束 → C（允许较大改动，包括新增依赖或重构产物流水线）**：实现可新增开发依赖或重构流水线，但仍受 Q7 边界约束。
- **Q6 页面体验优先项 → A（运行时体验）**：首屏/加载性能、移动端触控与布局、可访问性、离线稳定性优先于视觉重设计和导览内容重写。
- **Q7 依赖与流水线边界 → A**：允许新增开发/测试依赖与流水线脚本；交付页面保持单文件离线、0 运行时外部依赖，不使用 CDN。
- **Q8 范围 → A（聚焦最高价值 3–5 项）**：本轮聚焦运行时性能、可访问性/浏览器复核、工程可移植性三个主项，以及文档收口、研究图入库、远端发布三个收尾项；低优先级问题留到后续。
- **Q9 模型态度 → A**：以展示与工程优化为主，模型只修有明确证据的错误或小缺陷，不继续深挖受证据/用地限制的项。
- **Q10 运行时性能 → A**：按需渲染 + 静态阴影贴图 + WebGL 上下文丢失恢复 + 自适应 DPR/移动端阴影降级。改变 `scripts/campus-viewer.js` 后必须重建 viewer bundle、跑浏览器截图回归并模拟 context loss。
- **Q11 可访问性与复核 → A**：页面修正 `prefers-reduced-motion`、ARIA 语义（交互容器不能只包 `role="img"`）、热点面板 `aria-live`、灯箱焦点陷阱与关闭后焦点返回、键盘操作；扩展 `scripts/browser-review.js` 记录加载耗时、FPS、触控拖动/缩放、键盘路径、减弱动效与可访问性检查到 `report.json`。
- **Q12 工程可移植性 → A**：修 `verify.py` 子进程 UTF-8 解码与文本读取；修 `prepare-images.py` 的 Windows CJK 字体发现；固定图集字体（字体子集或仓库内可复现字体）使 `teach.webp` 字节跨 OS 可复现；提交 viewer 构建脚本与版本锁（three 0.185.0 / esbuild 0.25.10 或仓库实际一致版本）并修正 README；CI 增加 `rebuild.py --check` 与 `browser-review.js`。允许新增开发依赖，页面运行时不外链。
- **Q13 AGENTS 与文档 → A**：更新 `AGENTS.md` 的本机路径/hooks/exclude/版本描述；把已完成研究精修 spec 标记为完成态；保留 08 人工走查为 `ready-for-human` 并说明门禁；同步 README 当前状态与证据。
- **Q14 未跟踪研究图 → A**：将 17 张研究图片提交进 `research/`，在研究说明中补来源/用途说明；确认这些图片可入库。
- **Q15 远端发布 → A**：实现与验收通过后，将集成分支快进/合并到 `main`，推送 integration 分支、`integration/gzwpc-showcase-delivery` 与 `main`，并核对 GitHub Pages 新页面字节大小/sha 是否与本地 `index.html` 一致；之前 push 失败是网络原因，需重试。
- **Q16 静态图集与模型边界 → A**：保持静态图集与模型证据边界；不新增模型改造、不用浏览器 WebGL 截图替换 sculta 图集；图集继续不展示贴图与标识，限制在文档中保持说明。

## Verified facts（设计时基线，实现前）

- 当前分支 `integration/gzwpc-research-photo-refinement`，HEAD `d233a73`；本地 `main`、`origin/main`、`origin/integration/gzwpc-showcase-delivery` 均为 `d67befa`；集成领先 34 个提交；之前推送因 `github.com:443` 连接失败未完成；事实排查时 `git ls-remote` 可达。
- 工作树 0 个已跟踪修改；17 个未跟踪研究图片（约 3.57 MB）；173 个已跟踪文件；无 `package.json`、无 hooks 配置；`gzwpc.svg` 约 23.3 MB。
- 模型与产物：758 parts / 2262 insts；`gzwpc.glb` 6,714,528 B（6557 KB）；`gzwpc.compressed.glb` 3,338,912 B（3261 KB，49.7%）；`gzwpc-showcase.html` = `index.html` = 7,165,461 B（6.83 MiB）；7 hotspots / 5 gallery；15 embedded textures / 374 UV primitives；close-ups gate 10/52、library 7/41、teach 6/60；`campus-viewer.bundle.js` 656,113 B，源 `campus-viewer.js` 10,779 B。
- 浏览器证据：`docs/browser-evidence/report.json` 记录 Chromium 148 / ANGLE D3D11 Intel UHD 630，18 项检查通过，桌面 1440×900 + 移动 390×844，0 page/console errors、0 external requests；但缺少加载耗时、FPS、内存、触控手势、真实手机与可访问性指标。
- 验收：README/CI 声称 `verify.py` 148 PASS、`rebuild.py --check` MATCH。在本机 Windows 使用 shim、`SHOWCASE_FONT`、`PYTHONUTF8`、Playwright 环境变量时通过；默认 Windows 环境运行 `verify.py --skip-model` 32.6 s 后在 `gallery.rebuild` 失败（`prepare-images.py` 无 Windows CJK 字体候选），随后因 GBK 解码异常崩溃。
- Viewer 运行时：three 0.185.0、esbuild 0.25.10；DPR cap 2；2048² PCFSoft 阴影、shadow camera ±360 m 每帧重算；ACES exposure 1.0；始终开启 rAF；无 `webglcontextlost`/`webglcontextrestored` 处理；`role="img"` 包裹交互区域，缺少 `prefers-reduced-motion`、`aria-live`、灯箱焦点返回。
- 流水线：CI `.github/workflows/verify.yml` 只跑 `verify.py`；Playwright/Pillow 仅在 workflow 里固定；`verify.py` 约 5,236 行 / 235 KB；`prepare-images.py` 依赖本机 CJK 字体导致 `teach.webp` 跨 OS 字节不可复现；viewer bundle 构建目录在当前机器上为临时目录，AGENTS 写 `/root/viewer-build`。
- 文档漂移：`AGENTS.md` 的 `/mnt/sdcard/Download/sculta-demo`、`/root`、SSH origin、hooks/exclude 描述与本机 Windows 不符；`.scratch/gzwpc-research-photo-refinement/spec.md` 仍为 `ready-for-agent`；`.scratch/gzwpc-showcase-delivery/issues/08-real-browser-walkthrough.md` 仍为 `ready-for-human`；`research/gzwpc-campus.md` 声称 28 张参考图而 `research/` 有 66 个文件（含 17 个未跟踪）；tracked `flange.glb/flange-cli.glb/flange.png/flange.svg` 未在 README 文件表说明。
- 本地工具适配：MCP 相关且适合本项目的是 `sculta`（固定 0.4.6，唯一模型/渲染引擎）、`codegraph`（脚本导航）、`browse` / Playwright（真实浏览器验证）、`argus`（进程/CPU/GPU/内存度量）、`context7`（three/Playwright/gltf-transform 文档）、`memory`（跨会话事实）；`rea`、`dbx`、`gpui`、`remotion-mcp` 不适用。`jolteon`、`hullyeah`、`bonedry`、`rootcaust` 可做外部查看/验证参考，但不得替代 sculta 产出权威渲染或改动确定性模型产物；不引入外部图片/视频生成。skills 侧适配 `threejs-shadow-systems`、`threejs-visual-validation`、`threejs-interaction`、`threejs-textures`、`threejs-loaders`、`ui-ux-pro-max`、`design-taste-frontend`、`modern-web-guidance`、`diagnosing-bugs`、`python-performance-optimization`、`code-review`/`rascal-review`、`answer-me-with-html`、`domain-modeling`；不适用 `baoyu-*` 外部素材、`reverse-engineer-anything`/`rea`、`mmx-cli`、`find-skills`/`darwin-skill` 等。

## Implementation status（2026-12-15，ticket 01–06 完成）

tickets 01–06 已全部合入 `integration/local-mcp-skills-optimization`；ticket 06 完成远端交付，将集成分支、`integration/gzwpc-showcase-delivery` 与 `main` 推送到远端，并核对 GitHub Pages 页面字节/sha 与本地 `index.html` 一致；优化 spec 已标记 completed（tickets 01–06 resolved）。上述「Verified facts」保留为设计时基线；实现后的已验证结果：

- **模型与产物**：几何/贴图/标识未改；**758 部件 / 2262 实例**；源 `gzwpc.glb` **6,714,528 B（6557 KB）**、压缩 `gzwpc.compressed.glb` **3,338,912 B（3261 KB，49.7%）**；单文件页面 `gzwpc-showcase.html` = `index.html` **7,172,020 B（6.84 MiB）**；**7 热点 / 5 图集 / 15 纹理 / 374 UV primitive / 0 外部请求**。
- **运行时与可访问性**：查看器按需渲染（空闲 +0 rAF/帧）、静态阴影 `autoUpdate=false` + `refreshShadows`、上下文丢失提示/恢复重绘、自适应画质（桌面 high DPR≤2 / 2048² PCFSoft，移动 low DPR≤1.5 / 1024² PCF，`?quality=low` 查询参数或 `window.CAMPUS_VIEWER_QUALITY = 'low'` 覆盖）；页面 `prefers-reduced-motion` 关过渡/阻尼、region/canvas/热点分组 ARIA、`aria-live` 面板、键盘热点/图集、灯箱焦点陷阱/Escape/返回；触控拖动与双指缩放保留。
- **工程可移植性与 CI**：`verify.py` 子进程 UTF-8 字节捕获/replace 解码；固定图集字体 `scripts/fonts/DroidSansFallbackFull-subset.ttf`（14,596 B，75 字形，Droid Sans Fallback 1.00c 子集，Apache-2.0，附 README/LICENSE/glyphs.txt），`--font`/`SHOWCASE_FONT` 覆盖保留，`teach.webp` 跨 OS 字节一致；`package.json`/`package-lock.json` 以 `devDependencies` 固定 three 0.185.0、esbuild 0.25.10（`dependencies` 为空），`scripts/build-viewer.mjs` 提供 `npm run build:viewer`/`check:viewer`（`MATCH` 661067 B sha256 `b8ee64e909ddedc8b046dd3852f109870dbcdd93f9994b5248379f3c8354fb82`）；`node_modules/` gitignore 不进页面；CI `.github/workflows/verify.yml` 已配置 `npm ci`、`check:viewer`、`rebuild.py --check` 与 `browser-review.js`（本地验收在 Windows 完成，未在本机观测 Linux CI 运行）。
- **验收证据**：`python scripts/verify.py` **PASS 160 checks**；`python scripts/rebuild.py --check` **MATCH**；`npm run check:viewer` **MATCH**；`node scripts/browser-review.js gzwpc-showcase.html --shots=docs/browser-evidence` **48/48 通过**（Chromium 148 / ANGLE D3D11，桌面 1440×900 + 移动 390×844 + DPR 上限 + low 画质覆盖 + 上下文丢失 + 可访问性/减弱动效，6 上下文 0 page/console/external/failed 错误，10 张截图与 `report.json`；load 525 ms、viewer ready 1102 ms、idle FPS 0、interaction FPS 51.9、触控 drag delta 459.227、pinch 906.568→686.418；`report.json` 使用仓库相对路径，不含本机绝对路径；阈值为记录型/可配置，移动端为模拟非真机）。
- **文档与研究证据**：`AGENTS.md` 更新为当前 Windows 检出（`F:\sculta-demo`、临时 worktree 路径、HTTPS origin、无 hooks、无 exclude、bundle tracked、CodeGraph `projectPath: F:\sculta-demo`、新命令与固定字体）；README/需求/建模精修设计/ADR 0006 统计与证据同步；`.scratch/gzwpc-research-photo-refinement/spec.md` 与 `.scratch/local-mcp-skills-optimization/spec.md` 均标记 completed；17 张补充研究图片原字节提交在 `research/` 并在 `research/README.md` 记录建筑/证据映射与“无可核实来源 URL 不编造”边界；`research/gzwpc-campus.md` 参考图数量说明修正；`.scratch/gzwpc-showcase-delivery/issues/08-real-browser-walkthrough.md` 保持 `ready-for-human`，自动化 48 项复核不关闭人工视觉/fps 门禁。legacy `flange.*` 未改动。

## Risks

- **视觉回归**：按需渲染、静态阴影和移动端阴影降级可能改变首次画面或交互帧的阴影/亮度；需要截图对比和真实浏览器复核，不能只靠几何验收。
- **上下文丢失恢复**：WebGL context loss 模拟与恢复逻辑容易只在特定浏览器路径触发；需要浏览器脚本主动 `WEBGL_lose_context` 测试并保留回退重载提示。
- **字体与图集字节**：固定/子集化 CJK 字体可能增加仓库体积或引入许可确认；若不能提交字体，需要改用预烘焙图集或锁定字体文件，并确保 `rebuild --check` 在 Windows/Linux 都 MATCH。
- **开发依赖**：新增 `package.json`/lockfile 与 CI 步骤会延长 CI、增加依赖维护面；必须保证页面运行时不引用这些依赖。
- **研究图入库**：17 张研究图约 3.6 MB，需确认来源可入库并补来源说明；不提交会使证据链在远端不可复现。
- **远端发布**：ticket 06 已完成集成分支/`main` 推送与 GitHub Pages 字节/sha 核对；后续改动仍需重新推送并复核 Pages 字节/sha。
- **浏览器复核环境**：headless/Windows D3D11 与真实手机/GPU 差异仍存在；FPS 阈值或触控测试过严可能偶发失败，需要把阈值写成可配置/记录型证据而非脆弱硬断言。
- **verify.py 单体重构风险**：本轮不拆大文件，只在现有结构内修复；拆分需单独任务与完整守卫对照。

## Deferred

- `verify.py` 5,236 行单体拆分与分项耗时统计：不在本轮聚焦范围；若后续 CI 时长或维护成本继续上升再拆。
- 贴图/图集压缩（WebP/JPEG 替代 PNG tile、GLB base64 解码优化）：收益有限且涉及确定性字节，暂缓。
- 静态图集改用浏览器 WebGL 截图：Q16 已拒绝；若未来需要展示贴图，需单独 ADR 决定新的渲染证据链。
- 模型继续深挖（艺术楼附楼/玻璃桥、食堂外观与标识、活动中心体量、侧门形态、C-kit 去重）：受证据或用地边界限制，等待新证据或新 ADR。
- 08 人工真实浏览器/真人走查：保持 `ready-for-human`，不因自动化复核通过而关闭；由人工完成视觉/fps 判断。
- 真实手机设备测试：本轮只做移动端模拟与资源/触控脚本检查，真机测试后续再做。
- 未文档化的 `flange.*` 文件：先确认来源与用途，再决定是否删除或补 README 说明。

## Open threads

- 无未决讨论串；16 个问题全部已回答并收敛。用户可按 Finish 生成本文档。
