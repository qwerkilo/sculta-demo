# 03: 运行时性能与 WebGL 恢复

**What to build:** 让 3D 查看器在空闲时不再持续逐帧渲染和重算静态阴影，在 WebGL 上下文丢失时能恢复或给出清晰回退提示，并在移动端/受限设备上自适应 DPR 与阴影质量，同时保持首帧、交互、相机与灯光视觉不回归。

**Blocked by:** 02: Viewer 构建脚本与 CI 门禁

**Status:** resolved

- [x] 空闲时停止持续帧调度与绘制；相机/控制器变化、尺寸变化、热点投影更新、模型就绪或标签页恢复时正确触发渲染。
- [x] 阴影贴图在加载后静态复用，不随空闲帧重复重算；模型或灯光变化时可主动更新。
- [x] 处理 WebGL 上下文丢失与恢复：暂停/恢复渲染或提供可访问的回退提示，不让页面停留在无提示空白画布；有可重复的上下文丢失模拟检查。
- [x] 移动端或受限设备采用自适应 DPR 上限与阴影降级，并提供复核脚本可用的覆盖开关；桌面视觉特征保持。
- [x] 重建 tracked viewer bundle；真实浏览器截图/报告覆盖空闲、交互、上下文丢失与桌面/手机视口。
- [x] 不改变校园沙盘几何、热点数量、图集或离线单文件约束；完整验收与重建漂移检查通过。

## Comments

- Merge: `7dd9b75` (`merge: ticket 03 runtime rendering and WebGL resilience`, `--no-ff`) into `integration/local-mcp-skills-optimization`; source `ticket/03-runtime-webgl-resilience` @ `125f8a4`; no conflicts.
- Summary: `scripts/campus-viewer.js` moves to on-demand `requestAnimationFrame` scheduling; static shadow maps use `autoUpdate=false` with a `refreshShadows` hook; rendering is retriggered by visibility change, resize and control settle; WebGL context loss shows an accessible notice with reload fallback and resumes rendering on restore; adaptive quality presets cap DPR and drop shadow resolution on constrained devices; viewer exposes `refreshShadows`/`getRuntimeStats`; `showcase-template.html` gains the context notice markup plus `viewerApi`; `scripts/browser-review.js` adds runtime instrumentation and checks (idle, orbit settle, static shadows, refresh, visibility, resize, DPR cap, quality override, context loss/restore); `scripts/verify.py` adds runtime source and bundle checks; browser evidence refreshed.
- Evidence: `npm run check:viewer` MATCH at 660,053 B sha256 `e83d767d…`; `rebuild.py --check` MATCH; `verify.py` PASS 155 checks; `browser-review.js` 40/40 pass, 0 failed; desktop idle +0 rAF, orbit 146 frames then +0, shadow binds 3 then +0 and +1 after refresh; mobile quality `low` with DPR cap 1.5 and 1024 PCF, DPR 3 viewport capped to 540x709; `CAMPUS_VIEWER_QUALITY=low` override honored; context-loss notice has `role="alert"`, `aria-live="assertive"`, reload button, paused rendering at +0; restore resumes rendering, reruns shadows and screenshot bytes match; merged page is 6.84 MiB with 7 hotspots / 5 images / 0 external requests.
- Concerns: desktop visual diff is 209 pixels at mean luma 0.005; mobile evidence comes from emulation only, not a physical device.
