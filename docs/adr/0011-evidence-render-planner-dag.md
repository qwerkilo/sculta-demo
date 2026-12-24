# ADR 0011: 证据渲染链以 planner.achieve DAG 声明

Status: accepted (2026-12-24)
Date: 2026-12-24

## Context

`docs/bake/` 下的五张证据渲染（jolteon 日/暮/夜参考 + hullyeah 校门 AO/ORM）是手工多引擎会话的产物，只作参考/证据，交付页从不加载。wrong-nebula 3D 栈 SOP 判定：多引擎任务应声明为 `planner.achieve` DAG，而不是手工 `*_eval`/CLI 链；单引擎 + 纯 Python 后处理的交付链（`scripts/rebuild.py`）不在此列。

`scripts/rebuild.py` 全链是单引擎（sculta 0.5.0）+ 纯 Pillow/Node 后处理，且字节钉死，故保持 CLI。真正多引擎的只有这五张证据渲染（jolteon 3 张 + hullyeah 2 张），无字节约束、不被交付页加载——适合声明为 DAG。

## Decision

1. **只声明证据链为 DAG**：交付链（rebuild.py 单引擎 + 后处理）保持 CLI；多引擎证据链（jolteon 日/暮/夜 + hullyeah 校门 AO/ORM）声明为 `planner.achieve` DAG。
2. **钉文档、不钉版本**：把 MCP/CLI 等价性错误修掉——`opencode.json` 的 sculta MCP 报告 0.4.7，GLB 字节与钉死的 CLI 0.5.0 不同，故 MCP 与 CLI 不等价，正式产物只走钉死的 CLI；证据链则用当前 MCP 版本，不额外钉版本（参考/证据，无字节门槛）。
3. **DAG 产出到 staging**：`planner.achieve` 只写 `goal-planner-*/products/<goal>/` staging，`output` 相对路径不能直写 `docs/bake/`；故 DAG 产 staging，再由仓库内脚本拷贝/校验落地到 `docs/bake/`。
4. **本地独立复现，不进 CI**：证据链复现是本地独立脚本，不进 CI（避免在非交付产物上跑慢/易抖的 jolteon 渲染）。

## Consequences

- 交付链零改动；`rebuild.py --check` 的字节漂移门不受证据链影响。
- 证据链用当前 MCP 版本，输出与已提交参考存在工具链漂移（无字节门槛，见 Result）。
- DAG 产物先在 planner staging，经 `scripts/bake-evidence.py` 校验后拷贝到 `docs/bake/`。
- 证据链不进 CI，CI 不因工具链漂移变红。

## Result (2026-12-24)

**已实现并验证。** `scripts/bake-evidence.py` 驱动 planner gateway（stdio JSON-RPC，`cwd` 临时目录避免 staging 污染仓库），声明 5 节点 flat fan-out（无串行依赖）：`seed_campus`/`seed_gate` 输入 + 3 个 jolteon 参考渲染（日/暮/夜，`calls` 带 `strict:false`，因参考帧豁免 9 不变量门槛）+ 2 个 hullyeah `bake_maps` 导出（`map="ao"`/`"orm"`，因导出相对 staging 解析且 DAG 输出必须非空）。

- **CLI 语义**（`bake-evidence.py`）：默认构建 + 校验 + 拷贝进 `docs/bake/`；`--check` 只比较不拷贝、漂移时非零退出；`--plan-only` 干跑只打印依赖计划。默认先 `plan_only` 再构建（SOP）。
- **产物定位**：从 achieve receipt 的 `products[].files[].file` 绝对路径取（权威），失败时目录扫描兜底；因为 staging 在 `goal-planner-*/<work-*>/products/<goal>/` 下多一层 work-run 目录。
- **5 张产物落地**：jolteon 日 686082 B（原 677634）、暮 284513 B（原 265564）、夜 648690 B（原 638600）、hullyeah AO 354008 B（原 357313）、ORM 346594 B（原 344494）——尺寸贴近原参考，字节差为工具链漂移（无字节门槛）。在 0.5.0 重建后已用当前 `gzwpc.glb`/`gate.glb` 重新渲染落地，尺寸与 0.4.6 版几乎一致（几何三角化变化在远距参考渲染中不可见）。
- **发现的相机取景漂移**：README 原 DSL 用 `camera(fov=35)` 依赖“相机自动框住全模型”，当前 jolteon 版本不再自动取景——保持默认 eye `pos=(3,-4,2.4)`，渲染地面特写、校园出画面。`camera(fov=35) | frame(fill=0.85, az=32, el=25)` 恢复 README 所述全校园等距视角；`fill` 必须 ≥0.85：`fill<=0.75` 时相机贴英雄盒近裁剪面，帧全平（stdev 0.000）。该值在 `_jolteon` docstring 记录为下限而非审美。
- **MCP/CLI 等价性修正**：`AGENTS.md` 与 `README.md` 的“等价 MCP 工具/同一引擎”改为“MCP 0.4.7 ≠ 钉死 CLI 0.5.0，正式产物只走 CLI”。
- **证据链不进 CI**：`rebuild.py` 不引用 `docs/bake/`，`verify.py` 只校验运行时 `assets/bake/bake-manifest.json`（AO/ORM 图与通道），不校验 `docs/bake/` 参考渲染；故证据链漂移不触发任何交付门。

**局限**：jolteon 当前版本的 `frame()` 近裁剪行为（fill≤0.75 全平）未根因修复，只在 DAG 里以 fill=0.85 规避；若 jolteon 升级修复 `frame()`，`fill` 可回落到更贴近提交参考的构图（原参考更远、校园更小）。

## Alternatives rejected

- **整条交付链也声明为 DAG**：交付链单引擎 + 纯 Python 后处理且字节钉死，SOP 的 planner 规则不适用（后处理如 GLB JSON 改写、meshopt、Pillow 调色/裁剪、HTML 组装无 DSL op，无法入 DAG）。
- **证据链也钉版本**：证据是参考/非交付，无字节门槛；钉版本只会让参考随工具链冻结。
- **DAG 直写 `docs/bake/`**：`planner.achieve` 的 `output` 相对 staging，不能直写裸 `docs/bake/`。
- **证据链进 CI**：jolteon 渲染慢/易抖，且产物非交付，进 CI 只添红。
