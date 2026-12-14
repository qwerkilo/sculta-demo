# ADR 0004: 全校 C 高模 + 压缩 GLB + 光影

Status: accepted（最终结果记录于 2026-12-14）
Date: 2026-12-13
Finalized: 2026-12-14
Supersedes: ADR 0003 的「A 全校 + C 切片」精度范围（保留 ADR 0002 的单文件/离线目标，但页面预算改为「压缩后 ≤10 MB」）

## Context

用户要求「所有模型都用高模版本，同时优化光影」。当前 A 全校 + C 教学切片页面 6.19 MiB / 422 部件 / 1904 实例 / 2971 KB GLB。近景原型测量：全校 C 约 6.44 MB GLB → 约 11.2 MB 单文件页面，超出 10 MB。GLB 几何以不可复用的女儿墙、栏杆、楼梯、屋顶设备为主，实例节点 JSON 也占体积。

压缩测试方向：Draco / Meshopt / 量化可把 6.44 MB GLB 压到约 3–4 MB，单文件页面约 7–8.5 MB；three.js 需要内嵌 DRACOLoader/MeshoptDecoder（约 100–300 KB）。

光影：当前查看器固定方向光 + 阴影；静态图由 sculta 固定棚拍光生成。用户要求优化光影，需同时处理 viewer 实时阴影/色调映射/补光与静态图光位。

## Decision

- 全校所有建筑与近景统一到 C 级细节（不再保留 A 区）。
- GLB 采用 Draco/Meshopt/量化压缩；three.js viewer 内嵌所需 decoder；保持单文件、完全离线。
- 页面硬上限 10 MB；目标 7–8.5 MB。压缩后仍超限时优先压缩非重点几何，不削减 C 细节。
- 光影优化：viewer 使用柔和阴影、ACES 色调映射、主光/辅光/半球光与接触阴影；静态图统一光位；手机端以 08 走查实测为准。
- 08 人工走查顺延到全校 C + 光影 + 压缩页面完成之后；09/10 随后。

## Consequences

- GLB 需要解压 decoder，页面/viewer 增加少量体积与初始化成本；需离线内嵌。
- 全校 C 的模型、近景、图集、页面全部重建；08 走查对象再次更新。
- 10 MB 预算仍保留；如果压缩无法达标，需回头找用户决定放宽或拆页。实际压缩后页面 4.32 MiB，预算达标，无需放宽或拆页。
- 光影会改变现有 5 张图集与 viewer 观感，需要重新走查。
- 研究缺口（行政楼立面、东西校门、食堂外观、连廊标高）仍不虚构。

## Outcome（2026-12-14 最终验证）

- 页面 `gzwpc-showcase.html` **4,529,951 bytes（4.32 MiB）**，低于 10 MB 硬上限，也低于 7–8.5 MB 目标；压缩效率高于预估，未删减 C 细节。源 `gzwpc.glb` **4,281,824 bytes（4181 KB）** → `gzwpc.compressed.glb` **1,485,336 bytes（1451 KB，35%）**；页面内嵌 GLB 与压缩产物逐字节一致。
- 压缩扩展为 `EXT_meshopt_compression` + `KHR_mesh_quantization`（glTF-Transform v4.5.1）；MeshoptDecoder 与 wasm 内联，`file://` 离线加载，0 外部请求。
- `python3 scripts/verify.py` **PASS（102 项：模型 35 + 光影 5 + 页面 61 + 产物 1）**，覆盖 lint/strict、640 命名部件 / 1904 实例、桌面 1440×900、手机 390×844 touch、无 WebGL 回退、7 热点、5 图集。
- `python3 scripts/rebuild.py --check` **MATCH**：主模型/特写渲染、5 张图集与单文件页面均可由当前源码逐字节重建。
- 保留的偏差与限制：C 切片沿用 P0 低模体量（教学楼 60×15 m、行政楼 34×14 m / rot15）；1 号连廊为 8 m 东 + 41.6 m 南（总长 49.6 m，偏离调研 35–45 m），2 号连廊约 26.5 m；行政楼立面、东西门、食堂外观、连廊立面等调研缺口不虚构；sculta 静态渲染固定棚拍光，无法与查看器光位完全一致（只统一曝光/色温）；手机真机帧率与阴影观感仍由 ticket 08 走查，不在自动化验收范围。
- ADR 状态维持 accepted；08 仍为 ready-for-human（`Blocked by` 含本迭代 05）。
