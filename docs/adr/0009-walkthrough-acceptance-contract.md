# ADR 0009: 漫游验收契约

Status: accepted (2026-12-17)
Date: 2026-12-17

## Context

漫游页的验收由三个 module 分别持有同一份检查契约（当时的规模：`scripts/verify-walkthrough.js` 页面缝 43 项、`scripts/browser-review.js` 真实浏览器 35 项、`scripts/verify.py` 提交证据守卫 28 项必需；当前计数见 `docs/current-state.md`）。检查名、阈值与截图名各存一份；一次改名可能在两个 module 里静默通过，而 `verify.py` 的 `review.walkthrough-evidence` 只是重新校验写入方已经知道的列表。ADR 0008 的验证计划要求保留页面缝与真实浏览器证据两层，但没有规定谁拥有这份契约。

## Decision

1. **一个 JSON 契约**：新增 `scripts/walkthrough-contract.json`，`version: 1`，扁平三段——`checks[]`（`name`、`runners`、`required`、可选 `advisory`）、`thresholds{}`（`value` + `max`/`min` 比较方向，可选 `advisory`）、`screenshots[]`。
2. **只覆盖漫游**：展示页的检查（计数见 `docs/current-state.md`）保持现状；契约第一版只收敛漫游页的三处重复。
3. **只拥有元数据**：断言代码留在各自 runner；契约不执行逻辑，只规定“谁必须发射什么、阈值多少、证据有哪些”。
4. **统一报告信封**：两个 runner 都写 `page`、`ok`、`checks`、`thresholds`、`threshold_results`；`metrics`、`diagnostics`、`screenshots` 可选。
5. **两边自检**：runner 在写报告前按契约检查自己必需的 checks；缺失时把名字写到 stderr 并以 1 退出，不写半成品报告。`verify.py` 另加 `review.walkthrough-contract`，校验契约 schema 与提交报告。
6. **必需集齐全、额外允许**：`required` 列出必须发射该检查的 runner；未列出的额外检查允许存在。可选检查一旦发射并失败，仍使 `ok=false`。
7. **advisory 不拉红**：`walkthrough-performance` 与 `interaction_fps` 阈值标记 advisory；数据照实写入 `threshold_results`，但只有 `--enforce-thresholds`/runner env 打开时才影响 `ok`。
8. **同义改名**：只归一语义相同的名字——`walkthrough-return-link` → `walkthrough-back-link`，`walkthrough-lighting-renders` → `walkthrough-lighting-visuals`；粒度不同的检查保留各自名字，用 `runners` 标明归属。
9. **一次迁移**：报告形状变化后重新生成提交证据；不保留双形状兼容层。

## Consequences

- 改名或新增必需检查只改契约一处；两个 runner 与提交证据守卫同时看到。
- `verify.py` 不再复制 `WALK_BROWSER_CHECKS`/`WALK_BROWSER_SHOTS`/`WALK_BROWSER_THRESHOLDS`。
- 契约 schema 由 JS 与 Python 两个薄加载器各自校验；两边都在启动时失败。
- 慢机器上的 fps 不再让验收变红，但仍记录在证据里供人工判断。
- 展示页的检查契约尚未收敛；候选 3（拆 `browser-review.js`）仍待后续。

## Alternatives rejected

- 合并两个 runner：页面缝与 GPU 证据的分层是 ADR 0008 的决定，合并会把复杂度移到 CI 平台差异。
- 契约拥有断言逻辑：runner 变成解释器，改动面大于收益。
- 只由 `verify.py` 校验：单跑 runner 时漏项不报。
- 保留双形状兼容：兼容层会长期留存，且掩盖迁移遗漏。

## Verification plan

- `python scripts/verify.py`（含 `review.walkthrough-contract`）PASS。
- `node scripts/verify-walkthrough.js walkthrough.html` 与 `node scripts/browser-review.js --both` 通过；当前计数见 `docs/current-state.md`，由 `python scripts/check-counts.py` 与契约、提交报告交叉校验。
- 红/绿证据：runner 漏必需检查 → stderr 列名并退出 1；`verify.py` 拒绝缺必需检查的报告；未知 comparator 被两个加载器拒绝。
- `python scripts/rebuild.py --check` MATCH；`python scripts/check-eol.py` OK。
