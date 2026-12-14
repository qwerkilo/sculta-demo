# 04: 全校 C + 光影页面：图集/热点/07 QA

**What to build:** 把全校 C + 压缩 + 光影装进最终单文件页面：7 热点仍准确、5 张图集（总体/总平/北门/图书馆/教学组团）与高模一致；放大任意区域可看 C 级细节；重跑 07 桌面/手机/无 WebGL 检查；更新 08 走查清单。

**Blocked by:** 03: 光影优化：viewer + 图集

**Status:** resolved

- [ ] 单文件页面内嵌压缩 GLB + decoder + 5 图；默认视角、7 热点、图例、重置/显隐正常。
- [ ] 放大宿舍/食堂/体育馆/艺术/实训/培训/校门/图书馆/圆厅/教学组团均可看 C 级细节。
- [ ] 5 图说明与视角一致；教学组团三联图仍明确；图集光影与 viewer 一致。
- [ ] 页面 ≤10 MB、无外部请求、`file://` 冒烟绿；07 桌面/手机/无 WebGL 全绿。
- [ ] 08 走查清单更新到「全校 C + 光影」页面；页面统计/README 更新。

## Comments

- **Merged:** `ticket/allc-04-page-qa` (`1a65e1e499beb017cbfa84dadc00e72e395a5e6a`) → `integration/gzwpc-showcase-delivery` via merge commit `d0f37398b4e6b0290b0cc47c26d438cc8b3c6c18`; no conflicts (the branch sat exactly on the then-current integration head `23a87fe`, so the merged tree is identical to the ticket tip; `--no-ff` kept the ticket and merge commits distinct). The merge touches only page copy/stats, the build/verify harness, README, the requirements doc and the 08 walkthrough. The all-C model (`gzwpc.sculta`, `gzwpc.glb`), compression (`gzwpc.compressed.glb`, decoder bundle), lighting rig, gallery assets, spec and other tickets are unchanged.
- **Verified:** `python3 scripts/verify.py` in the main repo (`/mnt/sdcard/Download/sculta-demo`) → **PASS (102 checks)** (model 35 + lighting 5 + page 61 + artifacts 1), up from 98 at ticket 03; 0 page errors, 0 external requests, 0 failed requests.
  - page: **4.32 MiB (4,529,951 bytes**; limit 10 MiB), 7 hotspots, 5 gallery images (1793×915, 1621×1251, 1793×955, 1793×935, 2000×1500), embedded GLB 1,485,336 bytes byte-identical to `gzwpc.compressed.glb`, meshopt decoder + inline wasm embedded, stage backdrop; stats 640 parts / 1904 insts / 1451 KB.
  - copy: new checks `content-all-c` (H1 “全校 C + 光影”, viewer aria, lead lists 图书馆/宿舍/食堂/体育馆/艺术/实训/培训/校门, model panel and footer all-C; no “A 级”), `content-title`, `content-meta` (Meshopt/压缩, no “A 级”/“低模示意”), `content-glb-sizes` (source 4181 KB / page 1451 KB / Meshopt), `content-page-size` (built 4.32 MiB shown on page), `content-gallery-copy` (C 级 + 三联图 + 暖调); existing `content-captions`/`content-footer` now also require the all-C wording. Caveats preserved: “示意 · 非测绘”, bust/flute/pond notices.
  - desktop 1440×900, mobile 390×844 touch (26 visible controls ≥44 px, 7/7 hotspots within the stage, no horizontal scroll) and no-WebGL fallback (explicit message, 3D controls disabled, 5 gallery images/lightbox usable) all PASS, screenshots in `.verify/screenshots/`.
  - repo: `artifacts.unchanged` PASS; `python3 scripts/rebuild.py --check` → **RESULT: MATCH (canonical rebuild is byte-identical to tracked artifacts)**, including the 4.32 MiB page and the five WebP.
- **Page copy / stats changes:** title, meta description, H1 subtitle, viewer aria-label, lead paragraph, gallery intro, about/model panels and footer switched from “A 级全校 + C 教学切片” to “全校 C + 光影”; stats show 640 命名部件 · 全校 C / 1904 实例 / **压缩 GLB 1451 KB**, and the about factlines show **源 GLB 4181 KB**, **压缩 GLB 1451 KB (Meshopt + 量化)** and **页面 4.32 MiB**. `scripts/build-showcase.py` now fills `__GLB_SOURCE_KB__`, `__GLB_COMPRESSED_KB__` and a two-pass `__PAGE_MB__` (same-width placeholder, so measuring cannot change the size); `scripts/verify-page.js` derives expectations from `showcase-meta.json` (`glb_compressed_kb` for the embedded page GLB, `glb_kb` for the source) and `scripts/verify.py` passes `--source-glb-kb` from `gzwpc.glb`. The five captions stay unchanged; the teaching caption remains an explicit 三联图 with 示意 wording.
- **Docs:** `README.md` final numbers are 640/1904 parts/instances, source GLB 4181 KB → compressed 1451 KB (35%), page 4.32 MiB, 102 checks and `rebuild.py --check` MATCH; `docs/sculta-demo-requirements-design.md` describes the all-C + compressed + lighting page and records ticket 04 as merged; `docs/gzwpc-walkthrough-08.md` now targets the final 4.32 MiB all-C page and adds compression, lighting and performance checks for desktop/mobile. ADR 0004 already documents the all-C/compression/lighting decision.
- **Handoff — ticket 05 (final verification & docs):** not started here. It should run the full `verify.py` + `rebuild.py --check` on the merged integration branch, reconcile README/requirements/ADR 0004 against the merged page, and keep ticket 05 `ready-for-agent`. Ticket 08 remains `ready-for-human`: the headless page seam cannot accept 3D look, default view, shadow feel or frame rate — those still need the real desktop/phone walkthrough.
