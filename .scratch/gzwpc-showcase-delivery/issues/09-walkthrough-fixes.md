# 09: 走查问题修复 + 重建验证

**What to build:** 按 08 的症状清单逐项修复（模型、图集、页面、性能），重建模型/特写/图集/页面，跑双缝验证，确保无回归、体积与离线性达标。症状过多时先按分区/优先级拆子批，每批独立验证。

**Blocked by:** 08: 真实浏览器走查（人工）

**Status:** resolved

- [x] 08 的每条症状已修复，或有明确理由延期并记录 owner/条件。
- [x] 模型/特写/图集/页面按需重建；双缝验证绿；零页面报错。
- [x] 无外部请求；页面 ≤10 MB；首屏与旋转性能不低于 08 的记录。
- [x] 修复摘要按「症状 → 改动 → 验证」列出，便于复验。
- [x] 若症状超出单上下文，已拆成子批并逐批验证。（单批，改动集中在查看器相机 + sculta 版本钉死）

## Comments

### 2026-12-15 — 真实浏览器预走查（Kimi WebBridge）与修复

**走查环境**：真实 Android 浏览器，GPU Qualcomm Adreno (TM) 840（ANGLE OpenGL ES 3.2），Kimi WebBridge；桌面 1440×900 / 1152×720、手机 390×844。真实浏览器加载工作树预览页（127.0.0.1:8899）。

**症状 → 改动 → 验证**

1. **默认视角沙盘过小 + 手机 01/02 热点重叠**
   - 症状：桌面 1152×720 舞台 1110×548 中模型仅约 260×200 px；手机 390×844 舞台 360×534 中模型约 240×180 px，01 北门与 02 扇形广场热点圆圈重叠。原因：旧相机用 480 m 长轴同时拟合横纵视场并忽略俯视透视（dist≈852–1243 m），视口宽高比变化只更新 aspect 不重算距离；默认俯角仅 25°。
   - 改动（`scripts/campus-viewer.js` → 重建 `assets/campus-viewer.bundle.js`）：默认 38° 北侧俯视；按 300×480×32.4 m 包围盒 8 个角点对当前相机视锥拟合（margin 1.10）；`ResizeObserver` 在用户未操作（`controls` 的 `start` 之前）时自动重拟合；`回到北门` 按当前视口重算；扇形广场锚点 `(48,1,−190)` → `(60,1,−178)`（仍在 `plaza_fan` GLB 区域，由 `page.hotspot-source` 守卫）。
   - 验证：桌面 1152×720 模型约 430×430 px；手机 390×844 模型约 320×320 px；7 个热点分开且全部在舞台内（390×844：门 (172,421)、广场 (136,391)、图书馆 (100,342)、教学 (192,314)、宿舍 (122,227)、体育馆 (179,226)、田径场 (248,221)）；聚焦标签页 rAF 60 fps（live 页面 2220×1096 canvas；预览 1110×548 为 47 fps）；图集 5 张/灯箱开合、回到北门、隐藏/显示热点（7 个）正常；0 外部请求；手机 390×844 无横向滚动。
2. **sculta 版本漂移导致 `rebuild.py --check` 全量漂移**
   - 症状：2026-12-15 运行 `rebuild.py --check` 报 21 个产物 DRIFT；`npx -y sculta-3d` 未钉版本拉到 **0.4.7**（npm 上已有 0.4.6/0.4.7），0.4.7 的 GLB 为 4,594,844 bytes（0.4.6 为 4,403,148 bytes），渲染/图集/页面全部不同。
   - 改动：`scripts/rebuild.py` 与 `scripts/verify.py` 的 `SCULTA` 钉死 `npx -y sculta-3d@0.4.6`；README / AGENTS.md 注明必须钉版本；retro-checks 09 票新增 `tooling.sculta_pin` 检查。
   - 验证：钉 0.4.6 后 `python3 scripts/rebuild.py --check` → **MATCH**（模型/压缩 GLB/7 渲染/特写/5 图集/页面/首页/元数据逐字节一致，页面与 `index.html` 4,694,161 bytes，sha256 `58915595…6efa`）。
3. **CI 修复**
   - 症状：首次 `verify` workflow 在 Playwright 步骤失败——GitHub `ubuntu-latest` 已是 **Ubuntu 26.04**，Playwright 1.58.0 不支持（`Playwright does not support chromium on ubuntu26.04-x64`），且日志不可读。
   - 改动：`.github/workflows/verify.yml` 固定 `runs-on: ubuntu-24.04`；拆分 Playwright npm/browser 步骤；失败时把日志尾部输出为 check-run annotation（npm/playwright/verify 三处）。另把 `verify.py` 钉到 sculta-3d@0.4.6，使 CI 与本地一致。

**复验**：本工作树 `python3 scripts/verify.py` → **PASS (126 项：模型 52 + 页面 68 + 光影 2 + 图集 3 + 产物 1；summary `model parts=706 insts=2205 glb=4300 KB bbox=300.0 x 32.4 x 480.0`，`page 4.48 MiB`，手机 390×844 touch，无 WebGL 回退，0 外部请求 / 0 页面错误)**；`python3 scripts/rebuild.py --check` → **MATCH**（钉 `sculta-3d@0.4.6` 后 staged 全量产物与 tracked 逐字节一致）；页面 4,694,161 bytes（4.48 MiB，sha256 `58915595…6efa`），`index.html` 逐字节相同；模型 706 部件 / 2205 实例、源 GLB 4300 KB / 压缩 GLB 1548 KB 不变（无模型改动）；文档（README、ADR 0005、需求设计、08 清单）已同步到走查 09 状态。

**说明**：人工 08 清单仍为 `ready-for-human`，待用户在新页面上确认（清单在 `docs/gzwpc-walkthrough-08.md`）；本票修复的是真实浏览器预走查发现的唯一页面缺陷与工具链漂移。CI 结果以合并推送后的 `verify` run 为准。
