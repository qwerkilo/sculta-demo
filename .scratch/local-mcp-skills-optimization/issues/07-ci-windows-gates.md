# 07: CI 三条 job：Linux verify + Windows rebuild-drift + Windows browser-review

**What to build:** 修复 `75d3602` / `aa1b935` 上 GitHub Actions `verify` 的红灯，并让三条 job 都真实通过：Ubuntu `verify.py`（160）、Windows `rebuild.py --check`（逐字节）、Windows `browser-review.js`（48）。根因：(1) Pillow 的 PNG/zlib 压缩字节在 Windows 与 Linux 上不同（解码像素一致、WebP/图集一致），规范产物在 Windows 生成，Linux 漂移 15 个 PNG 相关文件；(2) 无头 Linux SwiftShader 会丢失本页 WebGL 上下文，`browser-review.js` 的桌面检查（阴影刷新/可见性/resize 得到 +0 rAF）失败，上下文丢失提示层 `.viewer-notice` 拦截热点点击并抛 `locator.click` 超时；(3) Windows 上 Python `subprocess` 调用裸 `npx` 找不到 `npx.cmd`，`rebuild-drift` 首次运行报 `FileNotFoundError: [WinError 2]`。

**Blocked by:** None

**Status:** ready-for-agent

- [x] 定位：Linux 本地 `rebuild.py --check` 漂移 15 文件（7 张调色 PNG 解码像素与 tracked 完全相同、仅 zlib 压缩流不同；4 个嵌 PNG 纹理的 GLB、压缩 GLB、`gzwpc-showcase.html`/`index.html`、`scripts/showcase-meta.json` 连带不同；5 张 WebP 图集字节一致）。Linux 本地 `browser-review.js` 复现桌面检查失败与 `.viewer-notice` 拦截点击。
- [x] `.github/workflows/verify.yml`：Ubuntu `verify` job 只保留 `npm run check:viewer` + `verify.py`；`rebuild-drift`（windows-latest，Python 3.14，Pillow 12.3.0）运行 `rebuild.py --check`；`browser-review`（windows-latest，Node 24，Playwright 1.58.0 Chromium）运行 `browser-review.js`。失败时把漂移文件/失败检查写入 check-run annotation。
- [x] `scripts/verify.py` / `scripts/rebuild.py` / `scripts/compress-glb.py`：Windows 下用 `cmd /c npx`（`NPX` 常量）调用 `.cmd` shim；Linux 保持 `npx`。
- [x] `AGENTS.md` / `README.md`：记录三条 job、平台原因与 Windows `npx` 规则；历史设计文档不改。
- [ ] 推送后三条 job 在 `main` 上全绿，记录 run 编号；`index.html` 与线上 Pages 不变（本次无产物改动）。
- [ ] 08 人工走查仍 ready-for-human，不因 CI 绿灯关闭。

## Comments

### 2026-12-15 — 第二次 CI（650659d）
- `verify`（Ubuntu）：**success**（160 项）。
- `rebuild-drift`（Windows）：只剩 **`gzwpc.svg`** 漂移。原因：仓库里 `gzwpc-showcase.html`/`index.html`/`showcase-meta.json` 的 blob 是 CRLF（Windows Python 文本模式写出），而 `gzwpc.svg` 的 blob 是 LF（Node `fs.writeFile` 不转换换行）；GitHub Windows runner 的 checkout 开了 `core.autocrlf=true`，把 SVG 工作树转成 CRLF，与 sculta 生成的 LF 不一致。修复：Windows 重建 job 在 checkout 前执行 `git config --global core.autocrlf false`，保持仓库存储的换行。
- `browser-review`（Windows runner，D3D11）：WebGL 正常，上下文丢失恢复、可访问性/键盘/灯箱、触控、减弱动效、诊断（0 页面/控制台/外部错误）等检查通过；仍有失败项，但旧 annotation 只截到最后 30 行 name/detail，看不到失败项。修复：annotation 解析 `"ok": false` 的每个检查并输出 `name: detail`，重跑定位。

### 2026-12-15 — 第三次 CI（85a6ce3）
- `verify`（Ubuntu）：**success**。
- `rebuild-drift`（Windows）：**success**（`core.autocrlf=false` 后 `gzwpc.svg` 不再漂移）。
- `browser-review`（Windows）：42 秒即失败且未产生自定义 annotation（PowerShell 行解析在早退/空日志场景下未输出失败列表）。改为 `scripts/annotate-browser-review.mjs`：读取 stdout JSON 报告，逐项输出 `ok:false` 的 `name: detail`（超过 2400 字符截断并转义 `%`/换行），无 JSON 时输出 stdout/stderr 末尾 12 行；本地用 Linux 失败日志验证可正确提取 6 个失败检查。重跑定位 Windows 失败项。
