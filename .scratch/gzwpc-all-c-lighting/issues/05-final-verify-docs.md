# 05: 最终验证与 08 交接

**What to build:** 对全校 C + 压缩 + 光影做最终验证：lint/strict、全楼命名部件、压缩 GLB 解析、页面 ≤10 MB、无外部请求、7 热点、5 图、桌面/手机/无 WebGL；更新 README、需求文档、ADR 0004；把 08 指向最终页面。

**Blocked by:** 04: 全校 C + 光影页面：图集/热点/07 QA

**Status:** ready-for-agent

- [ ] 模型 lint/strict 通过；全楼 C 部件与压缩 GLB 检查全绿。
- [ ] 页面 ≤10 MB、无外部请求、7 热点、5 图、桌面/手机/无 WebGL 通过。
- [ ] `rebuild.py --check` MATCH；压缩前后体积记录。
- [ ] README、需求文档、ADR 0004 更新；08 走查清单指向最终页面。
- [ ] 08 仍为 ready-for-human，未开始；09/10 未动。
