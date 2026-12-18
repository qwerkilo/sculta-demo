# 05: WebGPU PoC 独立脚手架与资产

**What to build:** 在独立目录搭一个与交付页无关的 WebGPU 虚拟网格 PoC：用现有校园 GLB 生成 `.vgm`（若上游没有 GLB 转换工具，写最小转换器），通过本地静态服务器 + HTTP Range 加载全校园，在支持 WebGPU 的 Chromium 中可打开并显示。保留 Apache-2.0 许可、来源说明与运行命令；展示页/漫游页字节与 0 外链不变。

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] PoC 在支持 WebGPU 的桌面 Chromium 中加载全校园资产并显示，不依赖交付页。
- [ ] 转换路径可复现：从现有 GLB 到 PoC 资产的命令/脚本有说明；上游若无转换器，最小转换器随 PoC 保留。
- [ ] 本地服务器与 HTTP Range 需求写清楚；不声称可直接 `file://` 打开。
- [ ] 许可与来源说明完整；展示页、漫游页、证据与外部请求计数均无变化。
