# 06: 远端交付与 Pages 核对

**What to build:** 在全部优化实现并验收通过后，把集成分支的验证结果安全交付到远端与 GitHub Pages：快进/合并 `main`，推送集成分支、既有展示集成分支与 `main`，并核对线上页面与本地构建一致。

**Blocked by:** 05: 文档收口与研究图片入库

**Status:** resolved

- [x] 在最新集成分支确认完整主验收、重建漂移检查、真实浏览器复核均通过，工作树除预期文件外干净。
- [x] 将集成分支快进/合并到 `main`，无 force-push、无历史重写。
- [x] 推送集成分支、`integration/gzwpc-showcase-delivery` 与 `main`；遇到临时 GitHub 网络失败时安全重试，仍失败则清晰报告。
- [x] 等待 GitHub Pages 部署，比较线上页面字节大小与 sha 与本地 `index.html` 一致；若仍有部署延迟，明确记录状态而不是宣称完成。
- [x] 报告最终提交哈希、远端分支状态、线上页面核对结果与任何遗留项。

## Comments

- Initial verification (HEAD `66ef3f6`, branch `integration/local-mcp-skills-optimization`, tracked worktree clean; env `PATH` shim + `PLAYWRIGHT_PATH`/`PLAYWRIGHT_BROWSERS_PATH` only, no `SHOWCASE_FONT`/`PYTHONUTF8`): `python scripts/verify.py` PASS 160 checks (model+lighting+accessibility+portability+page seams, artifacts unchanged); `python scripts/rebuild.py --check` MATCH (canonical rebuild byte-identical); `npm run check:viewer` MATCH (661105 bytes sha256 `4f3c2f3feb2514220fa0b1e8128c5f4acabbf0c435be939c08dd809170f61a3f`); `node scripts/browser-review.js gzwpc-showcase.html --shots=<temp dir outside repo>` 48/48 ok, 0 page/console/external/failed errors across 6 contexts, 10 screenshots. Local `index.html` = `gzwpc-showcase.html` = 7,172,058 bytes sha256 `216df67c47fe74f40599ea949169dbeecd49ec383190cec46972457fe1fd49cd`.

## Delivery

- Delivered commit: `5bee32ab8312fec832556d243f334baed240d1a0` (`docs(ticket 06): record initial acceptance for remote delivery`, parent `66ef3f6`). Tracker-only follow-up commit carrying this comment changes no artifacts; `index.html` remains byte-identical.
- Local/remote branches: local `main` fast-forwarded `d67befa` -> `5bee32a` (ancestor check confirmed; no force-push/history rewrite). `git push origin` fast-forwarded/new: `integration/local-mcp-skills-optimization` `[new branch]` -> `5bee32a`; `integration/gzwpc-showcase-delivery` `d67befa..5bee32a`; `main` `d67befa..5bee32a`. `git ls-remote origin` confirmed `HEAD`, `main`, `integration/local-mcp-skills-optimization`, `integration/gzwpc-showcase-delivery` all at `5bee32ab8312fec832556d243f334baed240d1a0`; local `main` matched.
- GitHub Pages: https://qwerkilo.github.io/sculta-demo/index.html returned HTTP 200, 7,172,058 bytes, sha256 `216df67c47fe74f40599ea949169dbeecd49ec383190cec46972457fe1fd49cd`, `last-modified: Tue, 15 Dec 2026 09:32:48 GMT` (cache-busted query), byte-identical to local tracked `index.html` (`match=true`); no deployment lag observed.
- Verification (delivered tree): `verify.py` PASS 160 checks; `rebuild.py --check` MATCH; `npm run check:viewer` MATCH (661105 B, sha256 `4f3c2f3f...`); `browser-review.js` 48/48 ok (6 contexts, 0 errors, 10 screenshots).
- Remaining: tracker-only comment commit pushed to the same three branches (fast-forward; local `main` updated); Pages page bytes/sha re-checked and unchanged. 08 human walkthrough remains `ready-for-human`.

## Code review fixes

- Merge: `merge: code review fixes for local MCP skills optimization`, merge commit `96acddd74d99119a7e17990bacf59ae469738431` (`--no-ff`) on `integration/local-mcp-skills-optimization`, merging source `ticket/review-fixes-optimization` at `8e5f5431546bd918e22a4a19eb0372738e7c3e80`; no conflicts, worktree clean.
- Fixed findings:
  - `verify.py` requires meta images/hotspots with no hardcoded fallback.
  - Replaced brittle source-grep checks with committed browser-report/public DOM/CSS contract checks plus `review.evidence` stable-path/screenshot guards.
  - Reverted `parse_eval_json` scope creep and removed the eval-json check.
  - Simplified the font override test.
  - `browser-review.js`: repo-relative report paths, shared setup, idle helper, unified touch locator, single-source hotspot keys.
  - `campus-viewer.js`: centralized quality preset; viewer bundle rebuilt.
  - `package.json`: `three` moved to `devDependencies` with empty `dependencies`.
  - Docs: spec Status completed, README/AGENTS/requirements/design/ADR 0006/Pages delivery accurate, removed false Linux CI claim, fixed quality override wording.
  - Refreshed browser evidence with no absolute temp paths.
- Checks (merge tree): `python scripts/verify.py` PASS 160; `python scripts/rebuild.py --check` MATCH; `npm run check:viewer` MATCH 661067 bytes sha256 `b8ee64e9...`; `node scripts/browser-review.js gzwpc-showcase.html --shots=docs/browser-evidence` 48/48 ok; page/index refreshed to 7,172,020 bytes.
- Remaining: merge not yet pushed to `origin`; remote delivery still needs push, and 08 human walkthrough remains `ready-for-human`.

## Code review delivery

- Delivered commit: `e0e597ba75e087884a97086629c955c55e837db7` (`docs(ticket 06): record code review fixes merge`, merging `96acddd` + tracker update). Pushed fast-forward from `43f674ca4fc464b15dd6105740788b56414ba8bd` to `integration/local-mcp-skills-optimization`, `integration/gzwpc-showcase-delivery`, and `main` (no force-push, no history rewrite). Local `main` fast-forwarded `43f674c` -> `e0e597b`. `git ls-remote origin` confirmed `HEAD` and all three branches at `e0e597ba75e087884a97086629c955c55e837db7`.
- Local/live page: local tracked `index.html` = `gzwpc-showcase.html` = 7,172,020 bytes sha256 `dc93c3fd3c676a9420b44affc6f2551ba8d4bec90d896357b1004d76a003d386`. GitHub Pages (https://qwerkilo.github.io/sculta-demo/index.html, cache-busted query) returned HTTP 200, 7,172,020 bytes, sha256 `dc93c3fd3c676a9420b44affc6f2551ba8d4bec90d896357b1004d76a003d386`, `last-modified: Tue, 15 Dec 2026 10:05:09 GMT` — byte-identical (`match=true`), no deployment lag observed.
- Viewer bundle: `assets/campus-viewer.bundle.js` 661,067 bytes sha256 `b8ee64e909ddedc8b046dd3852f109870dbcdd93f9994b5248379f3c8354fb82`.
- Verification (delivered tree): `python scripts/verify.py` PASS 160 checks; `python scripts/rebuild.py --check` MATCH; `npm run check:viewer` MATCH; `node scripts/browser-review.js gzwpc-showcase.html` 48/48 ok.
- Tracker-only follow-up commit carries this comment and changes no artifacts; pushed fast-forward to the same three branches and local `main` updated; live page bytes/sha re-checked unchanged. 08 human walkthrough remains `ready-for-human`.
