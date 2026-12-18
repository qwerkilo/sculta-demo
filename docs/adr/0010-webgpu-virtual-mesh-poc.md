# ADR 0010: WebGPU 虚拟网格先做独立 PoC

Status: accepted (2026-12-18)；PoC 实测未达标，交付页保持 WebGL（见 Result）
Date: 2026-12-18

## Context

展示页与漫游页当前用 three.js/WebGL，交付形态是离线单文件：0 外链、`file://` 可打开、压缩 GLB 约 2.7 MB、校园场景 644 个命名部件 / 1665 个实例。为“提高渲染效率”，提出结合 `ericflo/webgpu-virtual-mesh`。该项目的定位是 WebGPU 上的虚拟化 micro-LOD 几何引擎：`.vgm` 资产经 HTTP/2 Range 流式加载，面向 1 亿+ 三角面，Apache-2.0，且不是 three.js 插件。

两者不是同一渲染栈：直接替换会同时打破离线单文件、0 外链与现有 three.js 灯光/碰撞/HUD 能力；而校园当前是低多边形场景，瓶颈未必是三角面数。没有同资产、同视角的测量，无法判断收益。

## Decision

1. **先 PoC，不替换**：在 `poc/webgpu-virtual-mesh/` 做独立实验，交付页不链接、不依赖它。
2. **全校园、现有资产**：用现有 `gzwpc.glb` 转换，不先从 sculta 重导出更高细分；这样帧率差异只归因到渲染器。
3. **基线是展示页轨道默认视角**：1440×900，与当前 WebGL 页面同视角比较。
4. **成功阈值**：交互帧率 ≥2× 当前，加载 ≤5 s；未达到就不替换。
5. **许可与归属**：PoC 保留 webgpu-virtual-mesh 的 Apache-2.0 许可与来源说明；第三方素材按其 CC0/PD 条款。
6. **离线约束不变**：PoC 可以起本地静态服务器并使用 HTTP Range；展示页与漫游页的 0 外链、单文件验收不被 PoC 改变。

## Consequences

- 交付页零改动风险；PoC 失败也不影响现有页面。
- PoC 只能在支持 WebGPU 的桌面浏览器验证；Safari/旧浏览器不在范围。
- 全校园 `.vgm` 资产可能很大，PoC 的资产是否入库需在测量后另定（可能只提交转换脚本与清单）。
- 低多边形场景可能达不到 2×；结论若为“不替换”，也记录为有效结果。
- 未来若替换，需要重新评估离线单文件、0 外链、碰撞清单、三套光照与 HUD 的归属。

## Result (2026-12-18)

**判定：不替换。** 决策条 4 的两条门槛同时要求（交互帧率 ≥2× 当前展示页，且加载 ≤5 s）；实测只有加载通过，帧率没通过，所以交付页继续用 three.js/WebGL，PoC 只作记录保留。

| 指标 | 展示页（WebGL，`file://`） | PoC（WebGPU，HTTP Range） | 门槛 | 结果 |
| --- | --- | --- | --- | --- |
| 交互 fps（3 次中位数） | 59.2 | 51.54 | ≥ 118.4（2×） | 未达标 |
| 加载 ms（3 次中位数） | 549 | 2866 | ≤ 5000 | 达标 |
| 帧率比值 | — | **0.8706×** | ≥ 2.0× | **未达标** |

- **环境**：Windows 11 `10.0.26300`、Intel Core i5-9500 @ 3.00 GHz / 16 GiB、Intel UHD Graphics 630（WebGPU `gen-9`）、ANGLE / D3D11、Chromium `148.0.7778.96`（完整 headless 构建，`--enable-unsafe-webgpu --use-angle=d3d11`）、Playwright 1.58.0、1440×900 dpr 1、每侧 3 次取中位数。协议、相机、画布尺寸逐次写入证据 JSON。
- **证据**：`poc/webgpu-virtual-mesh/evidence/bench-report.json`（判定在 `decision` 块：`fps_ratio = 0.8706`、`fps_threshold = 2.0`、`fps_ok = false`、`load_threshold_ms = 5000.0`、`load_ok = true`、`decidable = true`、`verdict = "fail"`）；原始测量见同目录 `bench-raw.json`，重跑命令见 PoC `README.md` 与 `.scratch/research-plan-webgpu/issues/06-webgpu-bench.md`。
- **原因与局限**：开垂直同步时两侧都被约 60 Hz 的 rAF 上限压住，比值天然接近 1×，2× 在本机结构上不可达；去掉上限的补充 pass 为 66.0 fps（PoC）对 54.02 fps（展示页），两侧都在约 13–18 ms/帧，没有 2× 余量（该 pass 的 `load_ms` 被标志拉高，不参与判定）。PoC 画布 1440×900 对展示页 stage 1178×594（1.87× 像素）未归一化。单机单 GPU，不进 CI。

**后果：**

- 交付页、`index.html`、`walkthrough.html`、GLB、`docs/browser-evidence/` 与 `scripts/` 验收代码零改动；页面不链接 PoC，离线单文件与 0 外链约束不变。
- `poc/webgpu-virtual-mesh/` 整目录保留为记录（README 与 Apache-2.0 归属、`scripts/`、`tests/`、`assets/manifest.json`、`evidence/`）；上游 `vendor/` 检出与派生的 `assets/*.obj`、`assets/*.vgm` 仍按该目录 `.gitignore` 不入库、按 README 重生成。
- 决策条 6（离线约束不变）与 Consequences 中“低多边形场景可能达不到 2×；结论若为不替换，也记录为有效结果”按预期实现。
- 重开条件：换 GPU/浏览器，或 PoC 换成更小资产与更低每帧开销并重新测出 ≥2× 且 ≤5 s 的同视角结果；仅“技术更新”不构成重开理由。
- 本 ADR 的 2× 门槛本身未变；本机若关掉垂直同步也难有 2× 余量，说明门槛对“低模 + 集成显卡”这一组合偏严，但结论仍按既定门槛执行，不在事后下调。

## Alternatives rejected

- **直接替换展示页**：未测量先打破离线约束，失败时回滚面大。
- **只替换漫游页**：漫游页还带碰撞/HUD/光照，变量更多，不适合作为第一版 PoC。
- **不结合**：用户明确要求评估 WebGPU 虚拟网格，直接拒绝缺少证据。
- **从 sculta 重导出更高细分**：会把资产密度变化混进帧率对比。
