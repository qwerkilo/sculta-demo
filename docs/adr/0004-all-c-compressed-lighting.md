# ADR 0004: 全校 C 高模 + 压缩 GLB + 光影

Status: accepted（最终结果记录于 2026-12-14）
Date: 2026-12-13
Finalized: 2026-12-14
Supersedes: ADR 0003 的「A 全校 + C 切片」精度范围（保留 ADR 0002 的单文件/离线目标，但页面预算改为「压缩后 ≤10 MB」）
Superseded in part: ADR 0007（2026-12-16 移除行政楼、图书馆侧学生活动中心、宿舍排西侧培训中心、第三食堂与全部连廊）

## Context

用户要求「所有模型都用高模版本，同时优化光影」。当前 A 全校 + C 教学切片页面 6.19 MiB / 422 部件 / 1904 实例 / 2971 KB GLB。近景原型测量：全校 C 约 6.44 MB GLB → 约 11.2 MB 单文件页面，超出 10 MB。GLB 几何以不可复用的女儿墙、栏杆、楼梯、屋顶设备为主，实例节点 JSON 也占体积。

压缩测试方向：Draco / Meshopt / 量化可把 6.44 MB GLB 压到约 3–4 MB，单文件页面约 7–8.5 MB；three.js 需要内嵌 DRACOLoader/MeshoptDecoder（约 100–300 KB）。

光影：当前查看器固定方向光 + 阴影；静态图由 sculta 固定棚拍光生成。用户要求优化光影，需同时处理 viewer 实时阴影/色调映射/补光与静态图光位。

## Decision

- 全校所有建筑与近景统一到 C 级细节（不再保留 A 区）。
- GLB 采用 Draco/Meshopt/量化压缩；three.js viewer 内嵌所需 decoder；保持单文件、完全离线。
- 页面硬上限 10 MB；目标 7–8.5 MB。压缩后仍超限时优先压缩非重点几何，不削减 C 细节。
- 光影优化：viewer 使用柔和阴影、ACES 色调映射、主光/辅光/半球光与接触阴影；静态渲染经统一确定性调色，但 sculta 0.4.6 的固定棚拍光无法移动光位；手机端以 08 走查实测为准。
- 08 人工走查顺延到全校 C + 光影 + 压缩页面完成之后；09/10 随后。

## Consequences

- GLB 需要解压 decoder，页面/viewer 增加少量体积与初始化成本；需离线内嵌。
- 全校 C 的模型、近景、图集、页面全部重建；08 走查对象再次更新。
- 10 MB 预算仍保留；如果压缩无法达标，需回头找用户决定放宽或拆页。实际压缩后页面 4.37 MiB，预算达标，无需放宽或拆页。
- 光影会改变现有 5 张图集与 viewer 观感，需要重新走查；before/after 证据保存在 `docs/lighting-before-after.png`。
- 研究缺口（行政楼立面、东西校门、食堂外观、连廊标高）仍不虚构。

## Outcome（2026-12-14 最终验证）

- 页面 `gzwpc-showcase.html` **4,578,784 bytes（4.37 MiB）**，低于 10 MB 硬上限，也低于 7–8.5 MB 目标；压缩效率高于预估，未删减 C 细节。源 `gzwpc.glb` **4,415,736 bytes（4312 KB）** → `gzwpc.compressed.glb` **1,517,972 bytes（1482 KB，34.4%）**；页面内嵌 GLB 与压缩产物逐字节一致。
- 压缩扩展为 `EXT_meshopt_compression` + `KHR_mesh_quantization`（glTF-Transform v4.5.1）；MeshoptDecoder 与 wasm 内联，`file://` 离线加载，0 外部请求。
- `python3 scripts/verify.py` **PASS（102 项：模型 35 + 光影 5 + 页面 61 + 产物 1）**，覆盖 lint/strict、654 命名部件 / 1904 实例、桌面 1440×900、手机 390×844 touch、无 WebGL 回退、7 热点、5 图集。
- `python3 scripts/rebuild.py --check` **MATCH**：主模型/特写渲染、quad、5 张图集与单文件页面均可由当前源码逐字节重建。
- 保留的偏差与限制：C 切片沿用 P0 低模体量（教学楼 60×15 m、行政楼 34×14 m / rot15）；1 号连廊为 8 m 东 + 41.6 m 南（总长 49.6 m，偏离调研 35–45 m），2 号连廊约 26.5 m；行政楼立面、东西门、食堂外观、连廊立面等调研缺口不虚构；东西门只做示意性墩板/梁底/压顶/板缝/门灯词汇；泳池/跑道保留 P0 尺寸，仅补 C 级池岸/出发台/泳道/球门网/看台座椅等示意细节；sculta 静态渲染固定棚拍光，无法与查看器光位完全一致（只统一曝光/色温）；手机真机帧率与阴影观感仍由 ticket 08 走查，不在自动化验收范围。
- ADR 状态维持 accepted；08 仍为 ready-for-human（`Blocked by` 含本迭代 05）。

## Review fixes（2026-12-14）

- 调色覆盖：`grade-renders.py` 的 TARGETS 加入 `gzwpc-quad.png`，7 张正式渲染全部经过同一条确定性调色；5 张图集仍由其中 5 张裁切，quad 只作为正式渲染同步。
- 测试标记：删除查看器 `scene.userData.lighting` 字符串；`verify.py` 改为断言真实渲染器/灯光属性（ACES、曝光 1.0、PCFSoft 2048²、命名 key/fill/hemi、接触阴影、背景与雾）并断言无测试专用 scene 标记；打包产物检查这些属性名随页面发布。
- 去重与聚焦：GLB JSON chunk 读取共用 `scripts/glb_json.py`（`compress-glb.py`/`verify.py`），JS 侧保留最小、带注释的浏览器读取；光影检查拆为源码/打包/图集重建/纸底四个焦点；`stage-backdrop` 由 CSS 舞台与查看器纹理两个不同属性分别断言。
- 页面与元数据：`build-showcase.py` 只替换 `__PAGE_MB__` 占位，不再全局改写 `0.00 MiB`；`verify-page.js` 在 `glb_compressed_kb` 缺失时直接失败，不再回退到源 GLB 体积。
- 模型与 caveat：泳池/跑道在 P0 尺寸内补 C 级池岸/出发台/泳道/触板/扶梯/起终点/道次/路缘/球门网/看台座椅/栏杆/台阶/角旗；东西门 README 说明改为示意性词汇，不虚构门房/道闸/题字。
- 证据：`docs/lighting-before-after.png` 用同一份全校 C 模型的图书馆视图，对照旧棚拍光/旧图集调色与当前查看器光影/统一调色；README、需求文档与 ticket 证据同步更新（无头 SwiftShader 的 `VALIDATE_STATUS false` 警告改为环境相关描述：ticket 03 一次 3 条、最终复验 2 条 `wall_white` / `MeshBasicMaterial`，条数随运行变化且不计为 page error）。
