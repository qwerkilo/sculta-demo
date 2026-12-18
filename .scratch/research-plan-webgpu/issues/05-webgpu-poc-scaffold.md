# 05: WebGPU PoC 独立脚手架与资产

**What to build:** 在独立目录搭一个与交付页无关的 WebGPU 虚拟网格 PoC：用现有校园 GLB 生成 `.vgm`（若上游没有 GLB 转换工具，写最小转换器），通过本地静态服务器 + HTTP Range 加载全校园，在支持 WebGPU 的 Chromium 中可打开并显示。保留 Apache-2.0 许可、来源说明与运行命令；展示页/漫游页字节与 0 外链不变。

**Blocked by:** None (can start immediately)

**Status:** resolved (2026-12-18)

- [x] PoC 在支持 WebGPU 的桌面 Chromium 中加载全校园资产并显示，不依赖交付页。
- [x] 转换路径可复现：从现有 GLB 到 PoC 资产的命令/脚本有说明；上游若无转换器，最小转换器随 PoC 保留。
- [x] 本地服务器与 HTTP Range 需求写清楚；不声称可直接 `file://` 打开。
- [x] 许可与来源说明完整；展示页、漫游页、证据与外部请求计数均无变化。

## Answer（2026-12-18）

- **交付**：`poc/webgpu-virtual-mesh/`（独立目录，交付页零改动）。`scripts/glb-to-obj.py`（仅标准库，复用 `scripts/glb_json.py`）把 `gzwpc.glb` 展成世界坐标 OBJ（643,550 三角面 / 656,372 顶点 / 2,309 个 glTF 节点组）；`scripts/prepare-vendor.ps1` 把上游克隆进 gitignore 的 `vendor/` 并做三处锚定编辑（`src/demo/main.ts` 注册 `campus`、`pack-static.mjs` 只打 campus 世界、`compress-textures.py` 指向 AVIF shim）；`scripts/build-vgm-builder.ps1` + `scripts/msvc-compat.hpp` 用 MSVC 编译上游 `vgm-builder`（无 g++）；`viewer/campus-scene.ts` 是唯一世界定义（单资产 + 单实例 + 航拍/校门/广场三个机位）。
- **测量**：`campus.obj` 30.70 MiB → `campus.vgm` 14.25 MiB（12 级 LOD、1,024 页、1,525 组、16.3 s 构建）→ `dist-static` 打包含 `campus.vgs` 5.86 MB + `world_campus.wmeta.gz` 158 KiB + `world_campus.wtex` 1,032 B。
- **验证**：`scripts/verify-render.js` 9/9 通过（Windows 11 + Playwright Chromium `channel: 'chromium'` + `--use-angle=d3d11`，adapter Intel `gen-9`）：设备创建成功；`__vgmBench` 遥测可用；2.9–3.3 s 收敛（119 页流式、68–135 页驻留）；56 个 `206` + `Content-Range: bytes 0-33368/5855831`；航拍 2,491 可见三角面、校门机位 120,605（证明 DAG 逐级细化）；画布 luma 均值 141.8 / 方差 2799（非空白帧）；无 page error。证据：`evidence/render-report.json`、`evidence/campus-render.png`、`evidence/campus-render-gate.png`。
- **测试**：`python -m unittest discover -s poc/webgpu-virtual-mesh/tests` — OBJ 与 `.vgm` 头部对照 glTF JSON 独立预言机（三角形数、世界包围盒、LOD/页数），产物缺失时跳过。
- **阻塞与解决**（均写进 README）：无 g++ → MSVC + `__builtin_clz`/OpenMP shim；无 libavif CLI → `pillow-avif-plugin` shim；Playwright headless shell 缺 `dxil.dll`（`DynamicLib.Open` 失败）→ 用完整 Chromium；`navigator.gpu` 需安全上下文 → 在已服务的页面探测；本机 4173 落在 Windows 排除端口段（`EACCES`）→ `PORT` 换端口。
- **未解决/后续**：ADR 0010 的替换门槛（1440×900 下 ≥2× 交互帧率、加载 ≤5 s）**尚未测量**，本 PoC 只证明引擎能跑我们的资产；测量留在 06-webgpu-bench。上游无 GLB 摄取、无蒙皮/动画、透明未文档化、只支持 HTTP Range（`file://` 不可用），因此交付页形态不变。
- **提交**：`ticket/rp-05`（见合并到 `integration/research-plan-webgpu` 的记录）。
