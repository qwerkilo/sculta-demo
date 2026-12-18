# 按 research 真实照片与官方图纸修正校园模型 — 设计文档

Status: draft (2026-12-18)
Grill session: `20261218-081530-4c93`

## Summary

两条并行工作流。**A. 证据修正**：以 `research/学校平面图.jpg`（官方总平面图，配合 `campus-3d-map-official.jpg` 与实景照片）为准，只改有 `[V]/[I]` 证据的轮廓、位置、层数与关键立面；按“轮廓/层数 → 关键立面 → 招牌与小品”三批推进，每批走现有全链门禁。**B. 渲染效率 PoC**：在 `poc/webgpu-virtual-mesh/` 用 `ericflo/webgpu-virtual-mesh` 对全校园、现有 `gzwpc.glb` 做独立 WebGPU 虚拟网格实验，展示页轨道 1440×900 同视角对比，交互帧率 ≥2× 且加载 ≤5 s 才考虑替换；交付页保持离线单文件与 0 外链。决策记录见 [ADR 0010](../adr/0010-webgpu-virtual-mesh-poc.md)。

## Result (2026-12-18)

PoC 决策已收口，结论是**不替换**：帧率比值 0.8706×（PoC 51.54 fps / 展示页 59.2 fps）低于 2× 门槛，加载 2866 ms 通过 5 s 门槛，两条门槛同时要求，故判定 `fail`。交付页与漫游页保持 three.js/WebGL，PoC 目录与证据作为记录保留，不链接进页面。证据：`poc/webgpu-virtual-mesh/evidence/bench-report.json`（`decision.verdict = "fail"`）；环境、数字与后果见 ADR 0010 的 “Result (2026-12-18)”，逐条任务结论见 `.scratch/research-plan-webgpu/issues/07-poc-decision.md`。工作流 A（证据修正）不受影响。

## Terms

见 `GLOSSARY.md`：**官方图纸**、**修正**、**证据等级**、**WebGPU 虚拟网格**。

- 官方图纸：`research/学校平面图.jpg`（与 `campus-plan-gdwc-1000.jpg` 同为 663,468 B），配合 `campus-3d-map-official.jpg`；仓库没有 DWG/DXF。
- 修正：有图纸或照片支撑的几何/位置/层数改动；无证据不改。
- WebGPU 虚拟网格：`ericflo/webgpu-virtual-mesh`，WebGPU micro-LOD，`.vgm` + HTTP Range，Apache-2.0，不是 three.js 插件。

## Why

用户要求“根据 research 中的真实图片和官方图纸，对项目进行修正”，并补充“为了提高渲染效率，结合 webgpu-virtual-mesh”。当前模型已按 ADR 0005/0007 做过一轮图纸修正并删除未确认体量，但仍可能存在与官方平面图不一致的轮廓、位置或层数；同时展示页是 WebGL 低多边形场景，是否值得换成 WebGPU 虚拟网格缺少同资产测量。

## Locked decisions

1. **官方图纸以 `research/学校平面图.jpg` 为准**（q1）。拒绝：等 DWG/DXF（当前没有）；以照片为主（平面关系不如图纸可靠）。代价是 JPG 精度限制。
2. **只改有明确证据的冲突**（q2）。拒绝：全量重建（会把推断混进已确认部分）；只修纹理（不解决体量错误）。代价是照片拍不到的细节保持 `[?]`。
3. **三批推进**（q3）：轮廓/层数 → 关键立面 → 招牌与小品。拒绝：按区域逐栋（批次验收碎片化）；一次全场景（回归面过大）。代价是周期更长。
4. **全链交付**（q4）：几何 + GLB + 页面 + 证据。拒绝：只改 sculta/GLB（页面与证据脱节）；只出对比图（不落地）。
5. **沿用现有门禁**（q5）：`verify.py`、`rebuild.py --check`、浏览器评审与契约计数。拒绝：只跑 `--skip-page`（漏页面缝）；只看人工图（无自动回归）。
6. **WebGPU 先做独立 PoC**（q6）。拒绝：直接替换展示页/漫游页（未测量先破约束）；不结合（缺少证据）。代价是多一个 PoC 周期。
7. **PoC 放 `poc/webgpu-virtual-mesh/`，交付页不链接**（q7）。拒绝：新增 `webgpu.html` 入口（把实验依赖带进交付面）；直接替换（回滚面大）。
8. **PoC 用全校园资产**（q8）。拒绝：教学组团（只覆盖局部）；单栋（看不出规模收益）。代价是转换成本更高。
9. **成功阈值：同视角 1440×900 交互帧率 ≥2× 当前，加载 ≤5 s**（q9）。拒绝：只要有提升（不足以承担 WebGPU-only 成本）；只看画质（无法证明效率）。代价是低多边形场景可能达不到。
10. **PoC 网格来自现有 `gzwpc.glb`**（q10）。拒绝：从 sculta 重导出更高细分（把资产密度变化混进对比）；两版对比（PoC 周期翻倍）。
11. **基线是展示页轨道默认视角**（q11）。拒绝：漫游页（碰撞/HUD/光照变量多）；两者都测（本轮只定一个基线，漫游留待后续）。

## Routine choices

- 术语与证据等级沿用 `GLOSSARY.md`；不新增“CAD”说法。
- PoC 的 Apache-2.0 许可与来源说明随目录保留。
- 修正批次不重新引入 ADR 0007 已删除的行政楼、活动中心、培训中心、第三食堂与连廊。

## Verified facts

- 官方图纸文件：`research/学校平面图.jpg` 663,468 B；`research/gzwpc-photos/campus-plan-gdwc-1000.jpg` 同为 663,468 B；`campus-plan-official-correct.jpg` 5,182,365 B；`campus-3d-map-official.jpg` 266,488 B。前两者是否为同一图像尚未做哈希确认。
- 当前交付事实见 `docs/current-state.md`：644 个命名部件 / 1665 个实例，源 GLB 约 5.5 MB、压缩 GLB 约 2.7 MB，展示页约 6.14 MiB，0 外链，7 热点 / 5 图集。
- `ericflo/webgpu-virtual-mesh` README：Apache-2.0；WebGPU；`.vgm` 资产经 HTTP/2 Range 流式加载；面向 100M+ 三角面；不是 three.js 插件。
- ADR 0007：行政楼、图书馆侧活动中心、宿舍排培训中心、第三食堂、全部连廊已移除，不得无新证据重新加入。

## Risks

- **低多边形收益不足**：校园是体块化低模，瓶颈可能在 draw call/材质而非三角面；2× 阈值可能达不到，结论可能是不替换。**（2026-12-18 已发生：0.8706×，见 Result。）**
- **WebGPU-only**：PoC 只覆盖支持 WebGPU 的桌面浏览器；Safari/旧设备不在范围。
- **资产管线未知**：webgpu-virtual-mesh 的 `.vgm` 转换是否能吃 GLB、资产体积与工具链仍需核实。
- **离线约束冲突**：PoC 需要 HTTP Range 静态托管，不能塞进 `file://` 单文件页。
- **图纸精度**：只有 JPG，没有 DWG/DXF；轮廓误差可能落在米级。
- **差异清单未闭环**：本轮未完成逐栋对照，批次 1 的具体目标清单尚未确定。

## Deferred

- **逐栋差异清单与批次 1 目标**：等图纸/照片对照审计完成后再开问题；重开条件：拿到带坐标的 `[V]/[I]` 差异列表。
- **PoC 资产是否入库**：取决于全校园 `.vgm` 体积；可能只提交转换脚本与清单，资产走本地生成。**（2026-12-18 结论：PoC 目录与 `assets/manifest.json` 入库作记录，`vendor/` 与 `assets/*.obj|*.vgm` 不入库、按 README 重生成。）**
- **漫游页是否也测**：本轮基线只定展示页轨道视角；若展示页达到阈值，再决定是否复测漫游页。**（2026-12-18：展示页未达阈值，本条不再触发。）**
- **`.vgm` 转换工具**：需确认 webgpu-virtual-mesh 是否提供 GLB→`.vgm` 工具；若没有，PoC 需先写转换器。
- **学校平面图与 gdwc-1000 是否同一图像**：需哈希/像素比对后确认，避免重复来源。

## Open threads

- q9 曾选“只看画质”，与“提高渲染效率”冲突；已 reopen 并改为 A（帧率 + 加载阈值）。
- q11 只覆盖展示页；漫游页的渲染效率未定，留作后续。
- “官方 CAD 图”是用户口误，实际是 `research/学校平面图.jpg`；文档不再使用 CAD 说法。
