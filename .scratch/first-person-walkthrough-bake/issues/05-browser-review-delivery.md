# 05: 真实浏览器复核与交付验收

**What to build:** 扩展现有真实浏览器复核，覆盖漫游页桌面键盘、手机触控、三套光照、碰撞、加载时间、交互帧率、返回按钮与无 WebGL 回退；用现有验收缝完成漫游页与展示页的最终验收，刷新证据并收口文档。

**Blocked by:** 04 HUD、热点与无障碍

**Status:** resolved (2026-12-16)

- [x] `browser-review.js` 覆盖漫游页桌面键盘与手机触控。
- [x] 覆盖三套光照切换、碰撞、返回按钮与无 WebGL 回退。
- [x] 记录 `file://` 加载时间：桌面 ≤5 s、手机 ≤8 s。
- [x] 记录交互帧率：≥30 fps。
- [x] `verify.py` 覆盖入口、页面结构、资产哈希、无外部请求与示意声明；展示页 157 项仍通过。
- [x] `rebuild.py --check` 覆盖漫游页产物，展示页字节一致性保持。
- [x] 刷新真实浏览器证据与报告。
- [x] 更新 README、设计文档、ADR 与当前状态文档，记录漫游页入口、共享 GLB、烘焙资产与验收结果。

## Answer（2026-12-16）

- `scripts/browser-review.js` 新增 `--walkthrough` / `--both` 模式：独立浏览器上下文驱动入口（`index.html` 页首同标签进入）、桌面键盘/鼠标、手机摇杆/拖拽、day/dusk/night、碰撞探针、`#walk-reset`、返回链接、HUD/ARIA、减弱动效、无 WebGL 回退，并记录加载时间与键盘步行帧率；输出 `docs/browser-evidence/walkthrough-report.json` + 7 张 `walkthrough-*.png`。展示页 48 项与 10 张截图保持原有形状，`--both` 一次刷新两页证据。
- `scripts/verify.py` 新增 `review.walkthrough-evidence`：校验报告 ok/33 项检查、相对路径、截图字节、6 个上下文诊断（无 WebGL 上下文只保留页面自身失败日志）与三档阈值。完整运行 **217 项 PASS**。
- `rebuild.py --check` **MATCH**（含 `walkthrough.html`、`walkthrough-collision.json`、`gzwpc-walk.compressed.glb`）；`verify-walkthrough.js` 41 项通过；`npm run check:viewer` MATCH。
- 实测（Windows + Chromium 148 ANGLE/D3D11，`file://`）：桌面 load 139 ms / 就绪 621 ms，手机 load 118 ms / 就绪 374 ms，键盘步行 50.58 fps；碰撞停在 `hall_body` 墙外 0.35 m，`inside=0`；三套光照只换参数、GLB 仅请求一次。
- 已知限制：`file://` 直开漫游页需允许读取同目录文件（本地静态服务器或 `--allow-file-access-from-files`），页面自身提示；ticket 08 真机视觉/fps 人工门禁仍为 `ready-for-human`。
- **提交**：`beca300`（`ticket/05-browser-review-delivery`，经 `bcf5685` 合入 `integration/first-person-walkthrough-bake`）。
