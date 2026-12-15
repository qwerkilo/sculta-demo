# 04: 可访问性与浏览器复核扩展

**What to build:** 补齐展示页的可访问性与键盘/触控体验，并扩展现有真实浏览器复核脚本，使加载耗时、FPS、触控手势、键盘路径、减弱动效和可访问性都能被记录和复查，而不是只检查页面存在与点击。

**Blocked by:** 03: 运行时性能与 WebGL 恢复

**Status:** resolved

- [x] 页面遵循 `prefers-reduced-motion`，在用户要求减弱动效时禁用或缩短非必要动画与转场，同时保持手动交互可用。
- [x] 交互式 3D 容器与热点具备清晰 ARIA 语义和标签，交互按钮不再被单独包在 `role="img"` 中；热点面板内容变化有 `aria-live` 通知。
- [x] 图集灯箱具备对话框语义与焦点陷阱，打开后焦点进入对话框，Tab/Shift+Tab 不外泄，Escape 关闭，关闭后焦点返回触发项。
- [x] 键盘用户可聚焦并激活热点、操作图集与关闭灯箱；触控拖动/缩放在按需渲染改动后保持可用；移动端仍 44 px 目标、单列且无横向滚动。
- [x] 真实浏览器复核报告新增加载耗时、空闲/交互 FPS、触控拖拽与缩放、键盘操作、减弱动效、基础可访问性结果，并保留原有 18 项检查、截图、控制台/页面错误与外部请求计数。
- [x] 指标阈值可配置或记录型呈现，避免无 GPU 环境脆弱偶发失败；证据报告与截图刷新并提交。
- [x] 新增焦点/语义/减弱动效等验收守卫；完整验收与重建漂移检查通过，无几何改动。

## Comments

- Merge: `7adb48b` (`merge: ticket 04 accessibility and browser review extensions`, `--no-ff`) into `integration/local-mcp-skills-optimization`; source `ticket/04-accessibility-browser-review` @ `466296b`; no conflicts.
- Summary: reduced-motion CSS plus viewer live map damping disabled while manual drag remains available; ARIA viewer region, canvas img labels, hotspot group, `aria-pressed`, `aria-live` panel, named gallery buttons, dialog `aria-modal`/`aria-labelledby`; lightbox focus enters close button, traps Tab, Escape closes, restores focus, Enter/Space opens; `scripts/browser-review.js` now runs 48 checks preserving the original 40 plus performance/a11y/touch/reduced-motion checks with recorded configurable thresholds (advisory default, enforce opt-in); `scripts/verify.py` adds 5 new a11y/review guards; page, viewer bundle and browser evidence rebuilt.
- Evidence: `verify.py` PASS 160 checks; `rebuild.py --check` MATCH; `npm run check:viewer` MATCH 661,105 B sha256 `4f3c2f3f...`; browser review `ok:true` 48/48, 0 errors, 6 contexts; metrics load 1756 ms, viewer ready 4223 ms, idle FPS 0, interaction FPS 33.05, touch drag delta 459.227, pinch 906.568 → 686.418, reduced-motion +10 frames.
- Concerns: interaction FPS is near the 30 advisory threshold in headless D3D11; touch drag timing includes damping settle.
