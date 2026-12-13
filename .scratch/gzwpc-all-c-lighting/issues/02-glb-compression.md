# 02: GLB 压缩 + 单文件页面 ≤10 MB

**What to build:** 对全校 C 的 GLB 做可复现压缩（Draco/Meshopt/量化），把三个 decoder 资产内嵌进单文件页面；页面目标 7–8.5 MB、硬上限 10 MB；保持完全离线。保留未压缩场景源与压缩后的页面产物，`rebuild.py` 能重建两者。

**Blocked by:** 01: 全校 C 级细节：A 区 + 图书馆/圆厅

**Status:** ready-for-agent

- [ ] 压缩管线有固定命令与参数，文档可复现；压缩后 GLB 可被 three.js + 内嵌 decoder 在 `file://` 下加载。
- [ ] decoder 资产内嵌，不请求 CDN；页面无外部请求。
- [ ] 页面 ≤10 MB（目标 7–8.5 MB）；记录压缩前后 GLB/页面体积。
- [ ] 未压缩场景源保留；`rebuild.py` 重建 canonical 产物；`--check` 为 MATCH。
- [ ] 7 热点、5 图、桌面/手机/无 WebGL 不回归；harness 增加压缩/decoder 检查。
