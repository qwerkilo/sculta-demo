# 01: 独立漫游页与入口

**What to build:** 在展示页页首加入“进入第一人称漫游”入口；新增独立的漫游页，加载共享校园 GLB，从北门内侧以 1.6 m 眼高打开，并能返回展示页。展示页的轨道查看器、热点、图集和验收保持不变。

**Blocked by:** None (can start immediately)

**Status:** resolved

- [x] 展示页页首入口可见、可点击、可键盘触发。
- [x] 漫游页独立打开，使用共享 GLB 与现有 viewer bundle。
- [x] 初始机位在北门内侧，面向中轴，眼高 1.6 m。
- [x] 漫游页提供返回展示页按钮，同标签返回。
- [x] 漫游页保留“示意 · 非测绘”声明。
- [x] 漫游页无外部请求；共享 GLB 与资源引用正确。
- [x] 展示页现有 157 项验收全部通过，页面字节一致性不变。
- [x] 页面结构、入口和资源引用进入 `verify.py` 的页面缝检查。

## Comments

- 展示页：`scripts/showcase-template.html` 页首 `.head-cta` 同标签链接 `walkthrough.html`（`<a>`，天然可聚焦，移动端整行 44 px）。
- 漫游页：`scripts/walkthrough-template.html` → `scripts/build-walkthrough.py` → `walkthrough.html`（CRLF 产物，列入 `rebuild.py` 产物与 `--check`）。页面用 XHR 读取同目录 `gzwpc.compressed.glb`，`<script src="assets/campus-viewer.bundle.js">` 复用打包查看器；配置块 `#walkthrough-config` 记录 GLB/bundle 体积、`eyeHeight 1.6`、`groundY 0.5`、`spawn (46, -208)`、`yawDeg 180`。
- 查看器：`scripts/campus-viewer.js` 新增 `mode: 'walk'` + `walk {eyeHeight, groundY, spawn, yawDeg}` 与 `glbUrl` 载入路径；步行模式不创建 `OrbitControls`/热点层，相机落在 `groundY + 1.6 m`（世界 y = 2.10 m）并朝 +z 中轴；`getRuntimeStats()` 增加 `mode`/`walk`/`direction`。轨道模式默认路径不变。
- 验收：`python scripts/verify.py` → **PASS (180 checks)**，其中新增 `page.walkthrough-*` 12 项（页面/资源/返回/声明/离线/起点/入口/重建）与 `scripts/verify-walkthrough.js` 14 项（Playwright `file://`，`--allow-file-access-from-files`：步行就绪、相机 y=2.10、起点/朝向、一次本地 GLB 请求、0 外部请求、返回链接、无 WebGL 回退）。
- 已知边界：`fetch()` 不支持 `file://`，页面改用 XHR 读取同目录 GLB；普通双击打开时浏览器仍会拦截本地文件，页面给出明确失败提示。若要求“双击即走”，需要把 GLB 内嵌进漫游页（spec 列为后续可选项）或改用本地静态服务器。

## Answer（2026-12-16）

- **实现**：展示页页首 `.head-cta` 新增同标签「进入第一人称漫游」链接（`<a>`，天然可聚焦）→ `walkthrough.html`；独立漫游页 `scripts/walkthrough-template.html` → `scripts/build-walkthrough.py` → `walkthrough.html`（CRLF 产物，列入 `rebuild.py` 产物与 `--check`）。页面用 XHR 读同目录 `gzwpc.compressed.glb` 与 `<script src="assets/campus-viewer.bundle.js">` 复用打包查看器；`#walkthrough-config` 记录 GLB/bundle 体积、`eyeHeight 1.6`、`groundY 0.5`、`spawn (46,-208)`、`yawDeg 180`。`scripts/campus-viewer.js` 新增 `mode:'walk'` + `walk {eyeHeight,groundY,spawn,yawDeg}` 与 `glbUrl` 载入路径；步行模式不建 `OrbitControls`/热点层，相机落于 `groundY+1.6 m`（世界 y=2.10 m）朝 +z 中轴；`getRuntimeStats()` 暴露 `mode`/`walk`/`direction`；轨道模式默认路径不变。
- **检查**：`python scripts/verify.py` **PASS（180 checks）**，新增 `page.walkthrough-*` 12 项与 `scripts/verify-walkthrough.js` 14 项（Playwright `file://`、`--allow-file-access-from-files`：步行就绪、相机 y=2.10、起点/朝向、一次本地 GLB 请求、0 外部请求、返回链接、无 WebGL 回退）。展示页既有 157 项不回归，页面字节一致性不变。
- **提交**：`aa64358`（`ticket/01-walkthrough-page-entry`，经 `c66c813` 合入 `integration/first-person-walkthrough-bake`）。
