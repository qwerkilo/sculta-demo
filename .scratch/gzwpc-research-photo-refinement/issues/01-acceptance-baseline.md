# 01: 验收基线：本地贴图 URL 与第一轮对账

**What to build:** 展示页嵌入程序化位图贴图的 GLB 后，GLTF 加载器会为内嵌图片创建本地 `blob:` URL。验收脚本必须把这类本地内存资源视为页内资源，同时继续拦截任何真实外部网络请求，让第一轮建模精修基线重新全绿，并确认贴图后处理可重复构建。

**Blocked by:** None (can start immediately)

**Status:** resolved

- [ ] 离线请求检查放行本地 `blob:` 资源；任何 http/https/websocket 等真实外部请求仍判失败。
- [ ] 桌面、手机与无 WebGL 页面检查全部通过；7 个热点、5 张图集与单文件离线要求保持不变。
- [ ] 贴图 GLB 的纹理、UV 与透明中文标识嵌入在页面中可正常加载，0 页面错误。
- [ ] 贴图后处理重复构建字节一致；重建漂移检查 MATCH。
- [ ] 完整验收全绿，并记录第一轮基线统计（部件数、实例数、GLB 与页面体积、纹理数量）。

## Comments

- Merged `ticket/01-acceptance-baseline` (source commit `5d2b4ef`) into `integration/gzwpc-research-photo-refinement` as merge commit `3e343ab` (no conflicts).
- `python3 scripts/verify.py`: PASS (126 checks). `python3 scripts/rebuild.py --check`: MATCH.
- `scripts/verify-page.js` now accepts local `blob:`/`data:` resources (embedded GLTF texture blobs) while still rejecting external `http`/`https`/`ws`/`wss` requests and protocol-relative host file URLs (`file://host/...`); the offline single-file guarantees are unchanged.
