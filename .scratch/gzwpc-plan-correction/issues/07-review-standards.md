# 07: 复审标准修正（plan-correction）

**What to build:** 修掉 `/code-review`（`ef19946...a68c097`）Standards 轴的全部硬违约与高价值判断项。不改布局（报告厅东南由 06 负责），不扩大范围到活动中心简化体量。

**Blocked by:** 06: 学术报告厅移至第三教学楼东南

**Status:** resolved

- [ ] 硬违约：`inspect_glb` 改用 `scripts/glb_json.py` 的共享读取（删除重复 magic/chunk 解析）；删除 `campus-viewer.js` 的 `data-pos` 测试专用标记并调整 `verify-page.js` 断言（保留真实点击/在框内/地标检查）；`build-showcase.py --index` 只在 `--out` 为默认值或显式给 `--index` 时写 `index.html`，`--out /tmp/x` 不得重写 tracked 文件；`verify-page.js` 用法示例改用当前统计/占位符，不再写 640/1904/1451/4181。
- [ ] 判断项：热点锚点三处（viewer/verify/verify-page）改为单一来源或一致性断言；页面测试的中文字符串去重；`teach_closeup_layout` 与 `verify_layout` 的去重；`verify_c_slice` 的 `total_1` 收紧到有意义的范围并注释（当前 12–55 m 过宽）；`page.index-pipeline` 改为真正检查输出而非 grep 源码；`page.copy-layout` 只检查可见文本（`body.innerText`），不让内嵌脚本满足断言；`verify_east_axis` 文档串更新并补/恢复东门与宿舍/食堂间隙守卫；`training_*` 局部命名/注释彻底改为 `activity_*`（或明确它们属于哪栋）；README 01/02 的“当前页面仍是旧版”改为完成时；`requirements-design.md` 重复的连廊 caveat 合并；`_union_rect` 空集合改为报告 FAIL 而不是崩溃。
- [ ] 不改模型、不重出 GLB/渲染/页面（除必要测试修正）；若必须重建页面，`index.html` 保持逐字节一致。
- [ ] `python3 scripts/verify.py` PASS、`python3 scripts/rebuild.py --check` MATCH；08 仍 ready-for-human。

## Comments

- **Merged:** `ticket/review-07-standards` (`c3d309a`, one fix commit, parent `4846cc5`) → `integration/gzwpc-showcase-delivery` as `--no-ff` merge **`43a8873`** (first parent `4846cc5`, second parent `c3d309a`); **no conflicts**. Ticket markdown was recorded after the merge, so this resolution is a separate tracker commit on integration. No push; `main`/Pages not moved.
- **Verified on `43a8873`:** `python3 scripts/verify.py` → **PASS (126 checks)**, exit 0 (model 52 + page 68 + lighting 2 + gallery 3 + artifacts 1); `python3 scripts/rebuild.py --check` → **MATCH** (staging only in `.rebuild/`, tracked files untouched).
  - model: **706 parts / 2205 insts**, bbox **300.0 × 32.4 × 480.0 m**; source GLB **4,300 KB**, compressed **1,548 KB** (unchanged — only source-level local renames in `gzwpc.sculta`, no geometry).
  - page: `gzwpc-showcase.html` **4,693,655 bytes (4.48 MiB ≤ 10 MB)**; `index.html` byte-identical, sha256 `1531b46bc6388a36edeaa5762903609d2d0ad00eef66debb97a41a7c9bfcadf5`; **7 hotspots, 5 gallery images**, viewer ready, 0 external requests, 0 unhandled page errors. Desktop 1440×900, mobile 390×844 touch and no-WebGL fallback all pass.
- **15 findings fixed (4 hard + 11 judgement):**
  - **Hard 1 — shared GLB reader:** `inspect_glb` now calls `scripts/glb_json.py::read_glb_json`; that reader validates the full chunk table (JSON first, optional BIN second, no truncation) so `verify.py` no longer keeps a copy of the magic/chunk walk.
  - **Hard 2 — no test-only marker:** removed the viewer's `data-pos` dataset. `verify-page.js` instead asserts the 7 rendered hotspots against the legend (same keys/labels/order, all inside the stage) and clicks each one to its own SPOT panel; `verify.py` checks the single viewer-source anchors land on the gate/fan/library/teaching/dorm/gym/track GLB zones. Real click/in-frame/landmark coverage is kept.
  - **Hard 3 — `--index` safety:** `build-showcase.py --index` defaults to `None` and writes `index.html` only when `--out` is the default page or `--index` is explicit; a scratch `--out` no longer rewrites the tracked homepage. `rebuild.py` still passes `--index` explicitly.
  - **Hard 4 — usage examples:** `verify-page.js` examples use flags/placeholders and current statistics, not the stale 640/1904/1451/4181 literals.
  - **J1 — hotspot anchors:** one source (viewer `HOTSPOTS`); the page harness cross-checks rendered keys/labels/order against the legend and `verify.py` checks zone membership, so the three former copies cannot drift silently.
  - **J2/J6 — copy assertions once, visible only:** removed `verify.py`'s duplicate raw-HTML copy greps; required/stale Chinese statements are asserted once in `verify-page.js` reading `body.innerText`, so embedded scripts cannot satisfy them.
  - **J3 — teaching layout de-dupe:** new `teaching_cluster_layout()` helper shared by the main scene and the `teach-closeup.sculta` copy (relative arrangement only; the close-up adds its own corridor set).
  - **J4 — corridor slice:** `verify_c_slice`'s admin→teach_3 `total_1` tightened to **15–20 m** (10.0 + 7.1 = 17.1 m) with a comment on why the old 12–55 m window was too loose.
  - **J5 — real pipeline check:** `page.index-pipeline` now builds a marked probe page with a scratch `--out` and proves the tracked `index.html` is untouched (PASS: “built a different page and left index.html untouched”), instead of grepping source.
  - **J7 — east axis:** `verify_east_axis` docstring updated for the completed 02/03 layout, and the dorm-pair/east-gate gap guard restored: the drive must pass between U(3,4) and U(5,6) with ≥5 m clear on both sides.
  - **J8 — activity locals:** the old activity-centre `_training_*` locals/comments renamed to `_activity_*` (source-only; after ticket 08 added a real `training_center`, the old placeholder is unambiguously `activity_center`).
  - **J9/J10 — docs:** README 01/02 now describe the page rebuild in ticket 04 as completed (past tense); `requirements-design.md` keeps the corridor-openness caveat once, after the model-fact paragraph.
  - **J11 — `_union_rect`:** returns `None` for an empty selection; owners report FAIL (and use an explicit fallback rect) instead of `min()`/`max()` aborting the run.
- **Real drift caught by the new page check:** the new hotspot/legend contract found the track hotspot still labelled `操场` while the legend and panel say `田径场`; fixed to `田径场` and the viewer bundle, page and homepage were rebuilt (`index.html` remains byte-identical to `gzwpc-showcase.html`).
- **Partly paved by 06/08:** 06 had re-synced the close-up `teach_closeup_layout`/`c_slice` and set the 10.0 + 7.1 m corridor, but left two copies and the loose 12–55 m window — 07 extracted the helper and tightened the range. 08 introduced the real `training_center`, which is what made the old `_training_*` locals ambiguous — 07 renamed them `_activity_*`. 02/03 completed the east-gate/dorm layout and 06 moved the teaching hotspot, so 07 only had to update the `verify_east_axis` docstring/guard and replace the `data-pos` assertion with the source anchor.
- **Scope:** no model/GLB/render/gallery change (GLB sizes unchanged, `rebuild.py --check` MATCH); only `scripts/campus-viewer.js` (plus rebuilt bundle), `gzwpc-showcase.html`, byte-identical `index.html`, `gzwpc.sculta` source-only renames and the verification/docs files changed.
- **Handoff/scope:** delivery ticket `08-real-browser-walkthrough` is **unchanged** and remains `ready-for-human`; its entire `Blocked by` list is now resolved (delivery 07; hi-detail 05; all-c-lighting 05; plan-correction 05/06/07/08), so the human walkthrough is unblocked but not started. Tickets 09/10 remain `ready-for-agent`, untouched. Worktree `/tmp/opencode/gzwpc-review-wt-07` was clean and has been removed.
