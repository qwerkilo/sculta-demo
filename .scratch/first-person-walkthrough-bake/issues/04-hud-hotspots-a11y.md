# 04: HUD、热点与无障碍

**What to build:** 给漫游页补齐最小 HUD：准星、操作提示、底部 7 个热点按钮与说明面板、光照切换和返回按钮；键盘可操作，尊重减弱动效，WebGL 丢失时有明确提示；漫游页不带图集。

**Blocked by:** 03 烘焙资产与三套光照

**Status:** resolved (2026-12-16)

- [x] HUD 只含准星、操作提示、热点按钮、光照切换、返回按钮。→ `#walk-crosshair`、`#walk-hint`、`#walk-hotspots`（7 个 `.walk-spot`）、`#walk-lighting`、`#walk-reset`；页首返回链接保留。
- [x] 底部 7 个热点按钮可打开对应说明面板。→ `#walk-panel`（`aria-live=polite`、`aria-atomic=true`）按热点顺序显示 `SPOT 01 / 07` + 名称 + 说明；再次点击同一按钮收起。
- [x] 键盘可切换光照、打开/关闭热点面板、返回展示页。→ `L` 循环光照；按钮 Enter/Space 打开，`Esc` 关闭并把焦点还给来源按钮；返回链接可 Tab 聚焦。
- [x] `prefers-reduced-motion` 生效，视角移动与切换不过度。→ viewer 的 `reducedMotion` 数据集与运行时统计保持，HUD 过渡在 reduce 下关闭；smoke 覆盖 reduce 与实时切换。
- [x] WebGL 上下文丢失时显示提示，提供恢复或重载路径。→ viewer notice（`role=alert`、`aria-live=assertive`、自动恢复提示、`重新载入页面` 按钮）；smoke 用合成 lost/restored 事件验证提示与恢复。
- [x] 漫游页不出现图集、小地图、罗盘或帧率面板。→ `verify.py` 静态检查 + smoke 查询 `.gallery/.minimap/.compass/.fps` 与「图集/小地图/罗盘/帧率」。
- [ ] 无障碍与 HUD 行为进入 `browser-review.js` 检查（留给 05，见下）。
- [x] 展示页 157 项验收不回归。→ `python scripts/verify.py` 216 项全部通过；`rebuild.py --check` MATCH；`check-eol.py` OK；`npm run check:viewer` MATCH。

## Comments

实现（`ticket/04-hud-hotspots-a11y`）：

- **HUD 布局**：`scripts/walkthrough-template.html` 只在 `main` 内新增准星（`pointer-events:none`，居中）、顶部左侧操作提示、顶部右侧光照/回到北门按钮、底部居中 7 个热点按钮，以及按钮上方的说明面板；移动端热点文字隐藏为编号、按钮行与面板限制在视口内。没有图集、小地图、罗盘或帧率面板。
- **面板内容**：7 条地标文案收敛为漫游页常量（与 `scripts/campus-viewer.js` 的 `HOTSPOTS` 同 key 同序），由 `#walk-panel-index/-name/-desc` 渲染；`aria-pressed` 与 `aria-controls` 同步，`Esc`/关闭按钮收起并回焦。
- **键盘**：页面 `keydown` 处理 `L`（循环白天/黄昏/夜晚）与 `Esc`（关闭面板）；按钮、光照、重置与返回链接都是原生可聚焦控件，Enter/Space 直接激活；`R` 仍由 viewer 处理。
- **无障碍**：面板 `aria-live=polite`/`aria-atomic`；光照按钮 `aria-label` 报出当前与下一档；`prefers-reduced-motion` 下 HUD 过渡与加载动画关闭，viewer 的 `data-reduced-motion`/统计随系统设置实时更新。
- **上下文丢失**：复用 viewer 的 `.viewer-notice`（自动恢复提示 + `重新载入页面`）；恢复后通知隐藏、`data-context-state=active` 并继续渲染。
- **验收**：`verify.py` 新增 `page.walkthrough-hud` 1 项；`scripts/verify-walkthrough.js` 由 28 → 41 项（新增 13：准星、操作提示、热点行、逐按钮面板、键盘面板、键盘光照、返回链接、无多余面板、上下文丢失、HUD 离线、手机布局、减弱动效及其无错误项）。
- **留待 05**：`browser-review.js` 的漫游页真实浏览器 HUD/无障碍检查与 `docs/browser-evidence/report.json` 刷新按 ticket 05 统一接入；本轮不改 `browser-review.js`，其 48 项展示页检查与已提交证据保持不变。

## Answer（2026-12-16）

- **实现**：`scripts/walkthrough-template.html` 只在 `main` 内新增准星（`pointer-events:none` 居中）、顶部左操作提示、顶部右光照/回到北门按钮、底部居中 7 个热点按钮与按钮上方说明面板；7 条地标文案收敛为漫游页常量（与 `scripts/campus-viewer.js` 的 `HOTSPOTS` 同 key 同序），`#walk-panel`（`aria-live=polite`、`aria-atomic=true`）按热点序显示 `SPOT 01/07`+名称+说明，再次点击同一按钮收起；`aria-pressed`/`aria-controls` 同步。键盘：页面 `keydown` 处理 `L`（循环光照）与 `Esc`（关闭面板回焦），按钮/光照/重置/返回均为原生可聚焦控件（Enter/Space 直接激活），`R` 仍由 viewer 处理。`prefers-reduced-motion` 下 HUD 过渡与加载动画关闭，viewer `data-reduced-motion`/统计随系统设置实时更新。WebGL 上下文丢失复用 `.viewer-notice`（`role=alert`、`aria-live=assertive`、自动恢复提示、重新载入页面按钮）。无图集/小地图/罗盘/帧率面板。
- **检查**：`verify.py` 新增 `page.walkthrough-hud` 1 项；`scripts/verify-walkthrough.js` 28→41 项（准星、操作提示、热点行、逐按钮面板、键盘面板、键盘光照、返回链接、无多余面板、上下文丢失、HUD 离线、手机布局、减弱动效及其无错误项）。`python scripts/verify.py` 216 项全部通过；`rebuild.py --check` MATCH；`check-eol.py` OK；`npm run check:viewer` MATCH。展示页 157 项不回归。
- **提交**：`e3b473d`（`ticket/04-hud-hotspots-a11y`，经 `5ede1a1` 合入 `integration/first-person-walkthrough-bake`）。
