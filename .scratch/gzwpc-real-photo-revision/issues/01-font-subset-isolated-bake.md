# 01: CJK 字体子集扩展 + 隔离标语烘焙（prefactor）

**What to build:** 新增标语/横幅所需 CJK 字形进入 tracked 字体子集；烘焙支持只烘新增/受影响标语 PNG（不触发全量 `--regen-signs`），无关旧标语 PNG 字节不变。

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] 新字形（教育要面向现代化 面向世界 面向未来 / 大众创业 万众创新 等）进入 `scripts/fonts/` tracked 子集，字体 README/license 更新。
- [ ] 烘焙脚本支持按标语名只烘新增/受影响 PNG；不重烘无关旧标语。
- [ ] 无关旧标语 `assets/signs/*.png` 字节不变（哈希验证）。
- [ ] 字体子集扩展后 `rebuild.py` 重建 + `rebuild.py --check` MATCH；`verify.py` 通过。
