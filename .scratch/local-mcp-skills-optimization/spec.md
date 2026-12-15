# 本地 MCP/skills 驱动的展示页与工程可移植性优化

Status: completed
Created: 2026-12-15
Completed: 2026-12-15 (tickets 01–06 delivered; remote push and Pages check verified)
Tracker: local markdown
Feature slug: local-mcp-skills-optimization
Design doc: docs/local-mcp-skills-optimization-design.md
Related: ADR 0001、0002、0005、0006

## Problem Statement

用户要求利用本机合适的 MCP 与 skills 对项目做一轮优化。目前校园沙盘和展示页已完成两轮照片精修并通过 148 项验收，但真实使用与工程复现仍有明显短板：

- 展示页的 3D 查看器在空闲时仍持续逐帧渲染，2048² PCFSoft 阴影每帧重算，未处理 WebGL 上下文丢失，也缺少自适应 DPR/移动端阴影降级，手机 GPU、电量与稳定性有优化空间。
- 页面可访问性与浏览器复核不完整：缺少 `prefers-reduced-motion`、部分 ARIA 语义、灯箱焦点返回与键盘操作路径；真实浏览器复核脚本只有基本点击和无错误检查，没有加载耗时、FPS、触控手势、键盘、减弱动效和可访问性指标。
- 本机默认 Windows 环境无法复现验收：验收脚本的子进程文本按 GBK 解码会崩溃，图集生成脚本找不到 Windows CJK 字体；图集文字依赖系统字体导致跨 OS 字节不可复现。
- CI 只运行主验收脚本，不检查重建漂移与真实浏览器复核；viewer bundle 的构建依赖仓库外目录且版本描述与实际不一致；开发/测试依赖没有仓库内固定。
- `AGENTS.md` 与部分文档仍描述旧环境或过期状态；17 张研究图片约 3.6 MB 仍未提交；已完成集成成果领先 `main` 34 个提交，之前推送因网络失败未完成，GitHub Pages 可能仍展示旧版页面。
- 模型已完成两轮照片精修，剩余改动受证据等级或用地包络限制；静态 sculta 渲染与图集只表现几何和纯色材质，位图贴图与中文标识仅在 GLB/WebGL 可见。本轮不应继续无证据改造模型，也不应打破已有离线单文件、sculta 0.4.6 权威与官方平面图楼位等约束。

## Solution

按已确认的优化设计，在保持校园沙盘证据边界、离线单文件展示页与 sculta 0.4.6 为唯一几何/渲染来源的前提下，聚焦三组高价值改进和三组收尾：

1. **展示页运行时体验**：改为按需渲染、加载后静态阴影贴图、WebGL 上下文丢失恢复、自适应 DPR 与移动端阴影降级；保持相机、热点、灯光和既有画面不回归。
2. **可访问性与真实浏览器复核**：修正页面语义、键盘路径、焦点管理、减弱动效与移动端触控；扩展现有浏览器复核脚本，记录加载耗时、FPS、触控/键盘操作、减弱动效和可访问性检查，并更新截图/报告证据。
3. **工程可移植性与 CI**：修复 Windows 文本编码和 CJK 字体发现问题；固定图集字体或子集使图集跨 OS 可复现；提交 viewer 构建脚本与版本锁；CI 增加重建漂移和浏览器复核。
4. **文档与研究证据收口**：修正 AGENTS 的本机路径、hooks、exclude 与版本描述；更新过期 spec/README 状态并保留 08 人工走查门禁；把 17 张研究图片连同来源/用途说明提交入库。
5. **远端交付**：在全部任务合入集成分支并通过验收后，将集成分支快进/合并到 `main`，推送集成分支、`integration/gzwpc-showcase-delivery` 与 `main`，并核对 GitHub Pages 新页面字节大小与 sha 和本地 `index.html` 一致。
6. **保持边界**：不新增模型几何改造，不用浏览器 WebGL 截图替换静态图集；本地 MCP/skills 按任务匹配使用（sculta、codegraph、browse/Playwright、argus、context7、memory 及相关 three.js/前端/诊断/审查 skills），不强行全量接入，不替换 sculta 产出权威渲染。

## User Stories

1. As a phone viewer, I want the 3D viewer to stop rendering every frame while idle, so that the page does not drain battery or heat the device when I am reading the gallery or text.
2. As a phone viewer, I want shadows to be rendered once and reused, so that static campus lighting does not waste GPU every frame.
3. As a phone viewer, I want a graceful recovery or clear reload prompt when the WebGL context is lost, so that switching apps or backgrounding does not leave a blank canvas.
4. As a phone viewer, I want adaptive pixel ratio and shadow quality on mobile/low-power devices, so that interactions stay usable without sacrificing the whole visual experience.
5. As a desktop viewer, I want orbit, pan, zoom and hotspot interactions to keep the same smoothness and camera behavior after the runtime changes.
6. As a viewer who prefers reduced motion, I want animations/transitions to respect `prefers-reduced-motion`, so that the page is comfortable and predictable.
7. As a keyboard user, I want to reach every hotspot, gallery item, lightbox control and link by keyboard, so that I can explore the showcase without a mouse or touch.
8. As a screen-reader user, I want meaningful roles, labels and `aria-live` updates for hotspot content, so that interactive controls are not hidden inside a single image role.
9. As a lightbox user, I want focus trapped while the dialog is open and returned to the triggering item after close, so that I do not lose my place.
10. As a mobile viewer, I want touch drag and pinch gestures to keep working after on-demand rendering changes, so that navigation remains natural.
11. As a reviewer, I want the browser review report to include load timing, FPS, touch/keyboard checks, reduced-motion behavior, accessibility findings, console/page errors and network status, so that runtime and accessibility changes are verified with evidence rather than assumed.
12. As a maintainer, I want the browser review evidence (report and screenshots) refreshed and reproducible, so that the optimization can be reviewed and handed off.
13. As a Windows maintainer, I want the verification command to work without GBK decode crashes, so that the same acceptance gate runs on my machine.
14. As a Windows maintainer, I want image preparation to discover Windows CJK fonts or use a pinned font fixture, so that gallery generation works without manual environment hacks.
15. As a cross-platform maintainer, I want gallery text rendering to use a pinned font or subset, so that `teach.webp` and drift checks are byte-identical across Windows, Linux and CI.
16. As a CI maintainer, I want CI to run the rebuild drift check as well as the main verification, so that tracked artifacts cannot silently diverge from sources.
17. As a CI maintainer, I want CI to run the real-browser review, so that runtime, accessibility and offline behavior are checked before merging.
18. As a maintainer, I want a repository-owned viewer build script with pinned dependency versions, so that the bundle can be rebuilt without relying on a machine-specific external directory.
19. As a developer, I want the documented viewer build versions and commands to match the actual bundle, so that future rebuilds are reproducible.
20. As a developer, I want any new development/test dependencies pinned and isolated from the delivered page, so that the page remains a single offline file with zero runtime external requests.
21. As a future agent, I want `AGENTS.md` to describe this Windows checkout accurately (paths, hooks, exclude, CodeGraph, tool commands), so that I do not repeat environment mistakes.
22. As a reader, I want completed specs and README sections to reflect the current state, while the 08 human walkthrough remains visibly gated as `ready-for-human`.
23. As a reader, I want the known limits — static sculta renders/gallery omit bitmap textures and signs, evidence grades stay `[V]/[I]/[?]`, deferred site/evidence items — to remain documented honestly.
24. As a repository collaborator, I want the 17 untracked research images committed with provenance/usage notes, so that photo evidence is reproducible from the remote repository.
25. As a remote collaborator, I want the verified integration branch and `main` to contain the same delivered commits, so that I can review and build from remote.
26. As a site visitor, I want GitHub Pages to serve the new refined showcase build after delivery, so that the public link reflects the latest visuals and page.
27. As a maintainer, I want remote pushes retried safely after transient network failures and no force-push/rewrite, so that history remains intact.
28. As a maintainer, I want the live GitHub Pages page's byte size and sha to be compared with local `index.html` before declaring delivery complete, so that Pages lag is not mistaken for a finished deploy.
29. As a viewer, I want the campus geometry to remain unchanged in this round, so that verified plan positions and evidence boundaries are not disturbed by unproven tweaks.
30. As a reviewer, I want the static gallery to remain generated from pinned sculta renders only, so that the rendering evidence chain stays consistent.
31. As a maintainer, I want all existing invariants preserved: sculta 0.4.6 pinned, no hand-editing generated artifacts, canonical rebuild is the only refresh path, metadata is single source for stats, 7 hotspots / 5 gallery images, single offline page ≤10 MiB, 0 external requests, `示意 · 非测绘` and caveats intact.
32. As a tool user, I want local MCP/skills selection to stay task-matched and documented, so that sculta remains the authoritative geometry/eval/export/render engine and irrelevant or risky tools are not forced into the project.
33. As a reviewer, I want each delivered ticket to carry concrete verification evidence (commands, counts, report/screenshot paths, commit hashes), so that the optimization is auditable.
34. As a maintainer, I want the work delivered through the integration branch and ticket branches with no unrelated untracked files mixed in, so that review and rollback stay clean.
35. As a maintainer, I want the final result to preserve current 148-check acceptance and add focused checks for the new runtime, accessibility and portability contracts, so that regressions are caught early.

## Implementation Decisions

### Runtime rendering and WebGL resilience

- Replace unconditional per-frame rendering with on-demand rendering: render when the camera moves, controls change, hotspots resize/project, the model/gallery UI changes, or the tab resumes; stop scheduling frames while idle.
- Keep damping/orbit/controls behavior visually equivalent; ensure the first frame and post-interaction frames still present correctly and resize updates the renderer dimensions before drawing.
- Render shadow maps once after the GLB/model is ready and when lighting/materials legitimately change, instead of recomputing the static shadow map every frame.
- Add WebGL context loss handling: prevent default where appropriate, pause rendering while lost, attempt restore/reinitialize or surface an accessible reload/recovery state rather than leaving a blank canvas; cover with a simulated context-loss check.
- Add adaptive quality: cap device pixel ratio and reduce shadow map size/quality on mobile or constrained devices, with an environment/config override for review scripts; preserve existing desktop visual character.
- Preserve existing scene lights, tone mapping/exposure, hotspot count and projection behavior; rebuild the tracked viewer bundle after source changes.

### Accessibility and interaction

- Respect `prefers-reduced-motion`: disable/shorten non-essential transitions and viewer auto-motion when requested, without breaking manual orbit/zoom.
- Fix semantics: interactive viewer container must not expose interactive hotspot buttons inside a single `role="img"` wrapper; provide clear region/canvas labeling, hotspot button names/states, an `aria-live` announcement region for hotspot panel content, and accessible gallery/lightbox naming.
- Harden lightbox focus management: move focus into the dialog on open, trap Tab/Shift+Tab within the dialog, close on Escape, and restore focus to the opener on close.
- Support keyboard exploration: focusable hotspots with Enter/Space activation, keyboard-accessible gallery controls and visible focus indicators; keep 44 px touch targets and single-column mobile behavior.
- Extend the existing real-browser review script (not a new framework) to record load timing, idle/interaction FPS, touch drag/pinch behavior, keyboard navigation, reduced-motion emulation and basic accessibility assertions alongside existing screenshot/console/network/page-error checks; store a machine-readable report and refresh committed evidence artifacts.
- Review metrics should be recorded data and configurable thresholds rather than brittle hard failures where headless GPU variance exists.

### Portability, deterministic gallery and build tooling

- Make verification subprocess text handling UTF-8-safe (explicit encoding and replacement/decoding behavior) so Windows never crashes with GBK decode errors; ensure error output is still readable in logs.
- Make image preparation discover Windows CJK fonts or use an explicitly pinned font/fixture; pin a repository-usable font or font subset so gallery text pixels and generated WebP bytes reproduce across Windows, Linux and CI; keep an explicit font override for local use.
- Add a repository-owned viewer bundle build script and pinned dependency manifest/lock for the exact three.js and esbuild versions used by the tracked bundle; document the build command and remove reliance on a machine-specific external build directory.
- Allow new development/test dependencies (pinned, not loaded by the delivered page); keep the delivered page a single offline file with no runtime external dependency or CDN.
- Extend CI so the standard run includes the canonical rebuild drift check and the real-browser review in addition to the main verification; keep dependency setup pinned and reproducible.
- Preserve `verify.py` as the existing acceptance seam and add focused checks for runtime/accessibility/portability contracts without splitting the monolith in this round.

### Documentation and evidence

- Update `AGENTS.md` to reflect the actual checkout/tooling (Windows paths, git/remote behavior if described, hooks/exclude state, CodeGraph path, viewer build command, review/verify commands) while keeping repo-wide constraints accurate.
- Mark the completed research-photo refinement spec/status as done in README/design/tracker while leaving the 08 human walkthrough `ready-for-human` and explaining that automated review does not close it.
- Update README/requirements/design docs with current stats, verification counts, browser-review evidence location, known-limitations and deferred items; keep existing evidence grades and static-render limitation wording.
- Commit the 17 untracked research images under `research/` and add a concise provenance/usage note describing their role in the refinement evidence; do not silently drop or rewrite image content.

### Model, gallery and tool boundaries

- Do not change campus geometry, building placements, textures/signs or evidence grades in this round unless a clear correctness defect is found; no speculative model additions.
- Keep the static gallery produced by pinned sculta renders; do not replace it with browser WebGL screenshots; retain the documented limitation that bitmap textures and CJK signs are GLB/WebGL-only.
- Use local MCP/skills by task fit: sculta tools/engine for any geometry work (none planned), codegraph for script navigation, browse/Playwright/browser-review for real-browser evidence, argus for process/resource measurements if used, context7 for three.js/Playwright/gltf-transform docs, memory for durable facts, and relevant three.js/frontend/accessibility/diagnosing-bugs/review/answer-page skills; do not replace sculta with alternative renderers, do not generate external art/assets, and do not install/configure every available tool.

### Remote delivery

- After all work is merged into the integration branch and all checks pass, fast-forward/merge to `main`, push the integration branch, `integration/gzwpc-showcase-delivery` and `main` without force-pushing.
- Retry transient GitHub connectivity failures safely; report failure clearly if connectivity remains blocked.
- After pushing, compare the live GitHub Pages page byte size and sha with local `index.html`, accounting for Pages deployment lag; only claim delivery complete once they match or state the remaining lag clearly.

## Testing Decisions

- Good tests assert externally observable behavior and evidence: idle rendering stops, shadows are not recomputed per frame, context loss recovers/falls back visibly, keyboard/focus/reduced-motion/ARIA contracts hold in the DOM, review reports contain the expected measurements and zero page/console/network errors, Windows commands succeed without encoding errors, gallery bytes reproduce under `rebuild --check`, and tracked artifacts/page/homepage stay consistent.
- Prefer existing seams over new ones: the main verification harness (model + page + artifacts checks), the canonical rebuild drift check, the existing real-browser review script and the CI workflow. No new test framework or parallel harness should be introduced; extend current named checks and reports.
- Model seam remains shared-function based: verification inspects fresh staged GLBs and generated pages, keeps single-source metadata and template checks, and does not add brittle implementation-detail assertions or exact private intermediate values.
- Browser seam: extend the real-browser review to run over `file://` with desktop/mobile/fallback contexts, record load timing, FPS, touch/keyboard/reduced-motion/accessibility results, console/page errors and external network requests; retain the existing 18 checks and add focused checks for on-demand rendering, context-loss fallback, focus management and semantics; keep Playwright path/GPU flags configurable and Windows-safe.
- Portability seam: run acceptance on this Windows checkout and CI/Linux semantics; verify subprocess decoding is UTF-8 safe; verify image preparation locates a pinned/Windows CJK font; verify rebuild drift check is byte-identical where fonts apply; CI config must include drift and browser review steps.
- Tooling seam: viewer build script with pinned versions must reproduce the tracked bundle (or produce an intentional, committed update); verify no runtime dependency is introduced into the offline page.
- Prior art: existing `verify.py` named checks, page smoke checks, browser-review report/evidence, canonical rebuild drift matching, metadata-driven template checks and the repo's `ready-for-agent` ticket workflow.

## Out of Scope

- Any new campus geometry, building massing, facade, texture, sign, layout or gallery redesign.
- Splitting/rewriting the large verification monolith, or replacing sculta/three.js with another engine/renderer.
- Replacing static sculta gallery images with browser WebGL screenshots or adding bitmap textures to the static gallery.
- Texture/image compression experiments (WebP/JPEG tiling, GLB base64 decoding rewrite) and real-phone hardware testing.
- Closing the 08 human walkthrough (`ready-for-human`); automated checks do not substitute for the human visual/fps judgment.
- Installing or enabling every local MCP/skill, external asset generation, reverse engineering, video generation or unrelated Android/database tools.
- Force-pushing, rewriting history, deleting the untracked research images, or modifying unrelated tracked files such as legacy `flange.*` without separate confirmation.

## Further Notes

- Full design rationale and locked/verified facts: `docs/local-mcp-skills-optimization-design.md`.
- Baseline: branch `integration/gzwpc-research-photo-refinement`, HEAD `d233a73`, 34 commits ahead of `main`/`origin/main`/`origin/integration/gzwpc-showcase-delivery` (`d67befa`); prior push failed with `github.com:443` connection timeout and should be retried.
- Current artifacts: 758 parts / 2262 instances; source GLB 6557 KB; compressed GLB 3261 KB (49.7%); page 6.83 MiB; 15 textures / 374 UV primitives; 7 hotspots / 5 gallery images; verify 148 checks; browser review 18 checks; 17 untracked research images (~3.6 MB); `gzwpc.svg` ~23.3 MB; no `package.json` currently.
- Facts to guide implementation: `scripts/campus-viewer.js` currently always-on rAF, 2048² PCFSoft shadow, DPR cap 2, no context-loss handlers; `verify.py` lacks UTF-8-safe subprocess decoding; `prepare-images.py` has Linux-only CJK font candidates and makes `teach.webp` font-dependent; `browser-review.js` lacks metrics/a11y/touch checks; `AGENTS.md` has stale Linux paths/SSH hook claims; research spec status is stale; CI lacks drift/browser review; viewer build currently depends on an external temp/`/root` build directory with versions differing from README.
- Proposed verification seams are the existing verification harness, rebuild drift check, real-browser review and CI; if you expect a different seam before implementation, say so.
