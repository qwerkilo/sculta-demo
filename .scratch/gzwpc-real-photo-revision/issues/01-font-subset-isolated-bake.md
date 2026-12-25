# 01: CJK 字体子集扩展 + 隔离标语烘焙（prefactor）

**What to build:** 新增标语/横幅所需 CJK 字形进入 tracked 字体子集；烘焙支持只烘新增/受影响标语 PNG（不触发全量 `--regen-signs`），无关旧标语 PNG 字节不变。

**Blocked by:** None (can start immediately)

**Status:** resolved

- [x] 新字形（教育要面向现代化 面向世界 面向未来 / 大众创业 万众创新 等）进入 `scripts/fonts/` tracked 子集，字体 README/license 更新。
- [x] 烘焙脚本支持按标语名只烘新增/受影响 PNG；不重烘无关旧标语。
- [x] 无关旧标语 `assets/signs/*.png` 字节不变（哈希验证）。
- [x] 字体子集扩展后 `rebuild.py` 重建 + `rebuild.py --check` MATCH；`verify.py` 通过。

## Answer

- 字体子集：`scripts/fonts/DroidSansFallbackFull-subset.ttf` 由 75 → 94 字形（14,596 → 17,140 B），
  覆盖两个新标语（教育要面向现代化 面向世界 面向未来 / 大众创业 万众创新）与图集说明行
  「楼梯端墙、校训与立面细节」；新 SHA-256
  `96e8f5d185ea6815181781473ea01164fcba48a367b7fc6673f74419d86956d2`（`verify.py` 的
  `PINNED_FONT_SHA256` 同步更新，`scripts/fonts/README.md` 记录字形覆盖与重生成步骤）。
  子集与完整 Droid Sans Fallback 渲染 `assets/gallery/teach.webp` 字节一致（`68f7991d64c9`），
  顺带修复此前图集说明「立面细节」中缺失 立/面 的 tofu（旧 75 字形子集未覆盖，已用完整字体对照证实）。
- 隔离烘焙：`scripts/texture-glb.py --regen-signs --only NAME...` 只烘所选标语；
  `bake_signs(..., only=...)` 不写入任何未选标语文件。默认（`only=None`）仍烘全部标语，
  保持旧全量行为不变。未知标语名报错退出。
- 守卫：`scripts/test_sign_bake.py`（5 项）证明隔离烘焙前后无关标语 PNG SHA-256 逐字节不变、
  只写所选标语、`--only` 正确透传、未知名拒绝；另以真实 CLI 冒烟验证（选中 `sign_gym_cn`
  被重烘、其余 4/4 字节一致、git 恢复后 5/5 一致）。
- `.gitattributes` 增加 `*.ttf binary`：字体为二进制数据，行尾检查此前对字体表内 0x0D0A
  字节对误报（旧子集同样含 1 处 CRLF，仅因未变更而未触发）。
- 门禁全部通过：`rebuild.py --check` MATCH；`verify.py` **PASS（231 项）**；
  `npm run check:viewer` MATCH（674,739 B，sha256 `d51eb1e1...`）；
  `browser-review.js --both` 展示页 **48/48** + 漫游页 **35/35**；
  `check-eol` / `check-tickets` / `check-evidence-paths` / `check-counts` OK；
  `python -m unittest discover -s scripts` **80 项 pass**；`npm test` **12 项 pass**；
  `git diff --check` 干净。
- 交付物：`assets/gallery/teach.webp`（tofu 修复，字节 `68f7991d64c9`）、
  `gzwpc-showcase.html`、`index.html` 由 `rebuild.py` 重建；未新增标语几何（属后续 ticket）。
