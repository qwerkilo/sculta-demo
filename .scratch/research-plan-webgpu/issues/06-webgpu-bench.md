# 06: PoC bench 与同视角对比

**What to build:** 新增独立 bench：同一台机器、同一浏览器、1440×900、展示页轨道默认视角下，先测当前 WebGL 展示页，再测 PoC；预热后测量交互帧率与加载时间，输出机器可读 JSON（含浏览器版本、GPU/后端、相机参数、fps、加载毫秒），并计算是否达到“≥2× 帧率且 ≤5 s 加载”。

**Blocked by:** 05

**Status:** resolved (2026-12-18)

- [x] bench 可重复运行，输出当前页与 PoC 两组结果及判定字段。
- [x] 记录浏览器、GPU/后端、视口、相机与预热策略；不靠人工描述帧率。
- [x] 基线是展示页轨道默认视角；不混入漫游页或高细分资产。
- [x] 结果写入 PoC 报告或设计文档，附重跑命令。

## Answer（2026-12-18）

- **交付**（全部在 `poc/webgpu-virtual-mesh/`，交付页/GLB/`docs/browser-evidence/`/`scripts/` 零改动）：
  - `scripts/bench.js`：Playwright + 完整 Chromium（`channel: 'chromium'`，`--headless=new --enable-unsafe-webgpu --use-angle=d3d11`），1440×900 dpr 1，先测 `gzwpc-showcase.html`（`file://`），再测 PoC（本地静态服务器 + HTTP Range，`?asset=campus`）；每侧 3 次独立上下文取中位数。
  - `scripts/bench_decision.py`：ADR 0010 判定为纯函数（`≥2×`、`≤5000 ms`、缺失值→`undecidable`），只做算术，不碰浏览器；`--raw/--out` 把判定写回 JSON。
  - `tests/test_bench_decision.py`：2× 与 5 s 边界、比值定义、缺失/非法值、CLI 三条（含“未达标仍写文件且 exit 0”）。
  - 证据：`evidence/bench-report.json`（含环境、协议、两次结果、判定）、`evidence/bench-raw.json`（判定前的同一份）。
- **测量协议**（JSON 的 `protocol` 字段逐条记录）：
  - 加载：展示页 = 导航开始 → `#loading.done`（GLB 解析完并出第一帧）；PoC = 导航开始 → 流式收敛（驻留页 + 可见三角面，沿用 05 的口径）。两者都是“可交互”，但不是同一事件，已在报告里写明。
  - 预热：就绪后固定 2 s，再等连续两次 250 ms 轮询无新帧。
  - 交互：真实左键拖拽 6 s（每 8 ms 一次指针移动，高于显示刷新率，避免帧数被输入频率限制）；帧数取页面自己的计数器（展示页 `framesRendered`，PoC `telemetry.frameIndex`），同时记录 rAF 回调数与帧间隔 p50/p95。
  - 同视角：PoC 用 `setSceneLookAt` 设成展示页测得的默认机位（eye `[0, 478.314, -596.598]`、target `[0, 12.2, 0]`、35° 垂直 fov），两侧 `camera`/`camera_after` 都写进 JSON，证明拖拽确实改变了机位。
- **结果**（本机：Windows 11 10.0.26300、Intel UHD Graphics 630 `gen-9`、ANGLE/D3D11、Chromium 148.0.7778.96、Playwright 1.58.0、1440×900）：

  | | 展示页（WebGL，`file://`） | PoC（WebGPU，HTTP Range） |
  | --- | --- | --- |
  | 交互 fps（3 次中位数） | **59.2**（59.55 / 56.09 / 59.2） | **51.54**（51.54 / 51.24 / 52.12） |
  | 加载 ms（3 次中位数） | **549**（1477 / 390 / 549） | **2866**（2959 / 2866 / 2674） |
  | 画布 | 1178×594（页面自己的 stage） | 1440×900 |
  | 拖拽期间 rAF 间隔 p50 / p95 | 16.7 / 16.8 ms | 16.7 / 33.4 ms |
  | page error | 0 | 0 |

- **判定：未达标**（`decision.verdict = "fail"`）——帧率 0.87×（门槛 ≥2×），加载 2866 ms（门槛 ≤5 s 通过）。按 ADR 0010，未达标是有效结论，不替换；是否采纳由 `07-poc-decision` 记录。
- **余量对照**（补充，不参与判定）：`--disable-gpu-vsync --disable-frame-rate-limit` + 最大指针速率下，提交的这一次为 54.02 vs 66.0 fps，此前同一命令的一次为 75.4 vs 74.5 fps。即去掉刷新率上限后两侧都落在 50–80 fps（约 13–18 ms/帧），谁也没有 2× 余量；该 pass 的 `load_ms` 被标志本身拉高（PoC 14.7 s），只作帧成本证据。
- **局限**（写进 README，不藏在脚注）：
  - 开了垂直同步时两侧都被 ~60 Hz `requestAnimationFrame` 上限压住，比值天然接近 1×，所以 2× 门槛在本机结构上不可达；`--uncapped` 只是为了看上限背后的帧成本。
  - PoC 画布 1440×900 对展示页 1178×594（1.87× 像素），没有归一化，JSON 里逐次记录画布尺寸。
  - 单机单 GPU，不进 CI；展示页加载 390–1477 ms 的波动来自首次 `file://` 读取 6.1 MiB 页面。
- **重跑命令**（完整 Chromium；headless shell 缺 `dxil.dll`）：

  ```powershell
  $env:PLAYWRIGHT_PATH = "C:\...\pw\node_modules\playwright"
  $env:PLAYWRIGHT_BROWSERS_PATH = "C:\...\pw-browsers"
  node poc/webgpu-virtual-mesh/scripts/bench.js --runs=3 --uncapped
  # 只出原始测量：        --no-decision
  # 复用别处准备好的 vendor：--vendor=<checkout>/poc/webgpu-virtual-mesh/vendor
  python -m unittest discover -s poc/webgpu-virtual-mesh/tests
  ```

  本次证据的 vendor 复用 `gzwpc-rp-05` worktree 中已打包的 `dist-static`；其 `assets/campus.vgm` sha256 = `a7058e79…304b5`，与提交的 `assets/manifest.json` 记录一致，即被测资产与 05 相同。
- **提交**：`ticket/rp-06`（见合并到 `integration/research-plan-webgpu` 的记录）。
