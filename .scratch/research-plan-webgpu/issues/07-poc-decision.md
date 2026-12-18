# 07: PoC 决策收口

**What to build:** 根据票 06 的测量结果做决策并写清楚：达到阈值则记录“可进入替换评估”的下一步提案（本票不实施替换）；未达到则记录“不替换”，保留现有 WebGL 页面并关闭 PoC。同步设计文档、ADR 0010、GLOSSARY 与当前状态；交付页不变。

**Blocked by:** 06

**Status:** resolved (2026-12-18)

- [x] 决策结论、阈值、实测数字与证据路径写入文档，不用“看起来更快”替代数字。
- [x] 通过时只给下一步替换评估的范围与风险，不直接改交付页。（未通过，本项不适用；未改动任何交付页。）
- [x] 未通过时明确保留 WebGL，并说明 PoC 资产/脚本的去留。
- [x] `check-eol.py`、`check-counts.py` 与文档一致性检查通过。

## Answer（2026-12-18）

**结论：不替换。** 展示页（`gzwpc-showcase.html` / `index.html`）与漫游页（`walkthrough.html`）继续用现有 three.js/WebGL 交付形态；WebGPU 虚拟网格 PoC 只作为记录保留，不进入交付面。判据是 ADR 0010 的两条门槛（同视角 1440×900 交互帧率 **≥2×** 当前展示页，**且** 加载 **≤5 s**），实测只有加载这一条通过，帧率这条没通过，所以判定 `fail`。

### 实测（证据：`poc/webgpu-virtual-mesh/evidence/bench-report.json`，判定在 `decision` 块）

| 指标 | 展示页（WebGL，`file://`） | PoC（WebGPU，HTTP Range） | 门槛 | 结果 |
| --- | --- | --- | --- | --- |
| 交互 fps（3 次中位数） | 59.2 | 51.54 | ≥ 118.4（2×） | 未达标 |
| 加载 ms（3 次中位数） | 549 | 2866 | ≤ 5000 | 达标 |
| 帧率比值 | — | **0.8706×** | ≥ 2.0× | **未达标** |

- `decision`：`fps_ratio = 0.8706`、`fps_threshold = 2.0`、`fps_ok = false`、`load_threshold_ms = 5000.0`、`load_ok = true`、`decidable = true`、`verdict = "fail"`；`reasons` 两条即 “poc 51.54 fps / showcase 59.2 fps = 0.8706x (below the 2x bar)” 与 “poc load 2866 ms (meets the 5000 ms bar)”。
- 两条门槛是“与”关系：加载通过不能抵消帧率未通过，所以不替换。
- **测量环境**（JSON `environment` 块）：Windows 11 `10.0.26300`、Intel Core i5-9500 @ 3.00 GHz / 16 GiB、Intel UHD Graphics 630（WebGPU `gen-9`）、ANGLE / D3D11、Chromium `148.0.7778.96`（完整 headless 构建，`--enable-unsafe-webgpu --use-angle=d3d11`）、Playwright 1.58.0、1440×900 dpr 1、每侧 3 次独立上下文取中位数。
- **随结论一起记录的局限**（不改判定）：
  - 开垂直同步时两侧都被约 60 Hz 的 rAF 上限压住，比值天然接近 1×，2× 门槛在本机结构上不可达；`--uncapped` 补充 pass 去掉上限后为 66.0 fps（PoC）对 54.02 fps（展示页），即两侧都落在约 13–18 ms/帧，谁也没有 2× 余量；该 pass 的 `load_ms` 被标志本身拉高（PoC 14.7 s），只作帧成本证据，不参与判定。
  - PoC 画布 1440×900 对展示页 stage 1178×594（1.87× 像素），没有归一化，逐次画布尺寸记录在 JSON 里。
  - 单机单 GPU，不进 CI；结论描述的是这台机器，不是所有 WebGPU 设备。

### PoC 资产与脚本的去留

- **保留，作记录**：`poc/webgpu-virtual-mesh/` 整个目录不删除、不归档、不改动——`README.md`（含 Apache-2.0 许可与上游来源）、`scripts/`（`glb-to-obj.py`、`write-manifest.py`、`bench.js`、`bench_decision.py`、`verify-render.js` 等）、`tests/`、`assets/manifest.json`、`evidence/`（`render-report.json`、`bench-raw.json`、`bench-report.json` 与两张 PNG）。
- **不入库、按 README 重生成**：上游 `vendor/` 检出与派生的 `assets/*.obj`、`assets/*.vgm` 仍由 `poc/webgpu-virtual-mesh/.gitignore` 忽略，体积大且可再生；`assets/manifest.json` 记录其大小/哈希/统计。
- **不进入交付面**：交付页、`index.html`、`walkthrough.html`、GLB、`docs/browser-evidence/`、`scripts/` 验收代码本票零改动；页面不链接 PoC，`file://` 单文件与 0 外链约束不变。
- **重开条件**：只有在换 GPU/换浏览器、或 PoC 换成更小的资产与更少的每帧开销、并重新跑出 ≥2× 且 ≤5 s 的同视角测量时，才重新评估替换；仅“技术更新”不构成重开理由。

### 文档同步

- [ADR 0010](../../../docs/adr/0010-webgpu-virtual-mesh-poc.md) 新增 “Result (2026-12-18)” 段：日期、环境、数字、判定、后果。
- [设计文档](../../../docs/research-cad-correction-design.md) 新增 “Result (2026-12-18)” 决策/结果说明。
- [当前状态](../../../docs/current-state.md) 记录交付页仍是 WebGL、PoC 只作记录（不在该文写计数）。
- [GLOSSARY](../../../GLOSSARY.md) 的 **WebGPU 虚拟网格** 词条补一句本项目结论，未新增词条。
