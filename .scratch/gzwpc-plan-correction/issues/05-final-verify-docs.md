# 05: 重排版最终验证与 08 交接

**What to build:** 对官方图重排版做最终验证：布局/朝向/边界/校门/分区守卫、lint/strict、全校 C、压缩 GLB、页面 ≤10 MB、7 热点、5 图、桌面/手机/无 WebGL、`rebuild.py --check`；更新 README/需求文档/ADR 0005；把 08 指向重排版页面。

**Blocked by:** 04: 重排版页面/特写/图集/07 QA

**Status:** ready-for-agent

- [ ] 模型 lint/strict 通过；布局/朝向/边界/校门/旧位置守卫全绿。
- [ ] 页面 ≤10 MB、无外部请求、7 热点、5 图、桌面/手机/无 WebGL 通过。
- [ ] `rebuild.py --check` MATCH；模型/压缩/页面体积记录。
- [ ] README/需求文档/ADR 0005 更新；08 清单/路径指向重排版。
- [ ] 08 仍为 ready-for-human，未开始；09/10 未动。
