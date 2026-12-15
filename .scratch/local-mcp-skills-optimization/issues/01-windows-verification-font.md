# 01: Windows 可复现验收与图集字体

**What to build:** 让默认 Windows 环境和其他平台都能直接跑通主验收与图集生成：验收脚本不再因子进程文本按 GBK 解码而崩溃，图集准备能在 Windows 找到可用 CJK 字体或使用仓库固定字体，并让生成的图集在 Windows、Linux 与 CI 上字节可复现。

**Blocked by:** None (can start immediately)

**Status:** resolved

- [x] 默认 Windows 环境下主验收可运行并通过，子进程输出按 UTF-8 安全读取，不再出现 GBK 解码异常或连带崩溃。
- [x] 图集文字生成自动发现 Windows CJK 字体，或使用显式固定字体/字体子集；保留手动字体覆盖能力。
- [x] 固定字体后，图集生成（含教学组团图集）跨平台字节可复现；重建漂移检查为 MATCH。
- [x] 既有 148 项验收检查全部通过，新增/调整的检查覆盖 Windows 编码与字体复现路径。
- [x] 不改变展示页运行时离线行为，不引入运行时外部依赖；新增字体/依赖仅属开发或生成期。
- [x] 记录字体来源、许可确认与重新生成方式，供后续文档和交付引用。

## Comments

- Merge: `d04222e` (`merge: ticket 01 Windows verification and pinned gallery font`, `--no-ff`) into `integration/local-mcp-skills-optimization`; source `ticket/01-windows-verification-font` @ `459f3f9` (contains integration merge `e837d06`); no conflicts.
- Summary: `verify.py` captures child output as UTF-8 bytes with replacement decode and sets `PYTHONIOENCODING`; `rebuild.py`/`compress-glb.py` use explicit UTF-8; `prepare-images.py` prefers pinned repo font first, adds Windows CJK fallbacks, preserves `--font`/`SHOWCASE_FONT` override; font fixture `scripts/fonts/DroidSansFallbackFull-subset.ttf` is 14,596 B, 75 glyphs, subset of Debian/AOSP Droid Sans Fallback (Apache-2.0) with README/LICENSE/glyphs.txt; CI removes system font install; `verify.py` adds encoding and font reproducibility checks.
- Evidence (default Windows env without `SHOWCASE_FONT`/`PYTHONUTF8`): `verify.py` PASS 153 checks; `rebuild.py --check` MATCH; `teach.webp` 181,852 B sha256 `01fb49c8...`; stats 758 parts / 2262 instances / 6557 KB / 3261 KB / 6.83 MiB.
- Concerns: Linux/CI parity relies on pinned font and Pillow 12.3.0, not run locally.
