# 02: Viewer 构建脚本与 CI 门禁

**What to build:** 让 tracked 的 3D viewer bundle 能从仓库内用固定版本和命令重建，不再依赖机器专属外部目录；同时把重建漂移检查与真实浏览器复核纳入 CI，使交付页的离线与运行时质量在合并前被自动验证。

**Blocked by:** None (can start immediately)

**Status:** resolved

- [x] 仓库内提供 viewer 构建脚本与固定开发依赖版本/锁定清单，版本与实际 tracked bundle 一致。
- [x] 按文档命令可从干净依赖重建 bundle，结果与 tracked bundle 一致（或作为有意更新一并提交），不依赖机器外目录。
- [x] 文档中的构建版本与命令与实际一致；开发依赖不进入交付页。
- [x] CI 在原有主验收之外运行重建漂移检查与真实浏览器复核，相关依赖版本固定。
- [x] 交付展示页仍为单文件离线、0 外部请求、无运行时开发依赖；既有 148 项验收与浏览器复核通过。
- [x] 所有生成制品由规范重建流程维护，漂移检查 MATCH。

## Comments

- Merge: `6ab5ae0` (`merge: ticket 02 viewer build and CI gates`, `--no-ff`) into `integration/local-mcp-skills-optimization`; source `ticket/02-viewer-build-ci` @ `14cc4dc`; no conflicts.
- Summary: `package.json`/`package-lock.json` pin `three@0.185.0` and `esbuild@0.25.10` (devDependencies only); `scripts/build-viewer.mjs` builds `assets/campus-viewer.bundle.js` by default and `--check` byte-compares against tracked bundle via temp output; `.gitignore` adds `node_modules`; README commands/version fixed; `scripts/verify.py` adds `viewer.build-manifest` guard; CI (`.github/workflows/verify.yml`) runs pinned `npm ci`, viewer bundle check, `rebuild.py --check` drift check, real-browser review, timeout 45 min.
- Evidence: `verify.py` PASS 149 checks; `rebuild.py --check` MATCH; `npm run build:viewer` / `check:viewer` MATCH (656113 bytes, sha256 `957c6c12...`); real-browser review (browser-review.js) exit 0, local pass.
- Concerns: CI workflow not executed on Linux runner (local Windows verification only); npm `allowScripts` warning observed.

