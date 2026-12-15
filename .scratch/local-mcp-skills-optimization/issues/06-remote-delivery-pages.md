# 06: 远端交付与 Pages 核对

**What to build:** 在全部优化实现并验收通过后，把集成分支的验证结果安全交付到远端与 GitHub Pages：快进/合并 `main`，推送集成分支、既有展示集成分支与 `main`，并核对线上页面与本地构建一致。

**Blocked by:** 05: 文档收口与研究图片入库

**Status:** ready-for-agent

- [ ] 在最新集成分支确认完整主验收、重建漂移检查、真实浏览器复核均通过，工作树除预期文件外干净。
- [ ] 将集成分支快进/合并到 `main`，无 force-push、无历史重写。
- [ ] 推送集成分支、`integration/gzwpc-showcase-delivery` 与 `main`；遇到临时 GitHub 网络失败时安全重试，仍失败则清晰报告。
- [ ] 等待 GitHub Pages 部署，比较线上页面字节大小与 sha 与本地 `index.html` 一致；若仍有部署延迟，明确记录状态而不是宣称完成。
- [ ] 报告最终提交哈希、远端分支状态、线上页面核对结果与任何遗留项。
