# 07: CI 重建漂移检查移至 Windows job（PNG 压缩字节跨 OS 不同）

**What to build:** 修复 2026-12-15 GitHub Actions `verify` 在 `75d3602` 上的红灯：Ubuntu job 的 `rebuild.py --check` 报 15 个产物漂移，导致 `browser-review` 步骤被跳过。根因是 Pillow 的 PNG/zlib 压缩字节在 Windows 与 Linux 上不同（解码像素完全一致、WebP/图集字节一致），而规范产物在 Windows（Python 3.14 + Pillow 12.3.0）上生成。把逐字节漂移检查移到 windows-latest job（Python 3.14 + Pillow 12.3.0），Ubuntu job 保留 `verify.py`（160 项）、`check:viewer` 与 `browser-review.js`（48 项），并更新 AGENTS/README 说明。

**Blocked by:** None

**Status:** ready-for-agent

- [ ] 复现定位：Linux（Android Termux，Pillow 12.3.0）`rebuild.py --check` 漂移 15 文件 = 7 张调色 PNG（解码像素与 tracked 完全相同，zlib 压缩流不同）+ 4 个嵌 PNG 纹理的 GLB + 压缩 GLB + `gzwpc-showcase.html`/`index.html` + `scripts/showcase-meta.json`；5 张 WebP 与图集字节一致。CI run 49514970793：`verify.py` 成功、`Canonical rebuild drift check` 失败、`browser-review` 跳过。
- [ ] `.github/workflows/verify.yml`：从 Ubuntu `verify` job 移除 `Canonical rebuild drift check`；新增 `rebuild-drift` job（`windows-latest`，Python 3.14，Node 24，Pillow 12.3.0，`python scripts/rebuild.py --check`，失败时把漂移文件列表写入 check-run annotation）。
- [ ] `AGENTS.md` 与 `README.md`：Drift check / CI / 重建说明注明平台事实与两条 CI job；不改历史设计文档。
- [ ] 推送后两条 CI job（`verify`、`rebuild-drift`）均绿，记录 run 编号；`index.html` 与线上 Pages 不变（本次无产物改动）。
- [ ] 08 人工走查仍 ready-for-human，不因 CI 绿灯关闭。
