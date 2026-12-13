# 04: 高模页面：A 全校 + C 切片、图集与 07 QA

**What to build:** 把 A 全校 + C 教学组团切片装进单文件页面：3D 查看器默认视角与热点仍准确；新增教学组团/连廊的近景图集；C 切片放大可看局部细节；页面 7–9 MB、硬上限 10 MB；重跑 07 的桌面/手机/无 WebGL 检查。

**Blocked by:** 02: A 级细节：宿舍/食堂/体育馆/艺术/实训/校门/景观；03: C 近景切片：行政楼 + 教学组团 + 五段连廊

**Status:** resolved

- [ ] 单文件页面内嵌 A 全校 + C 切片的 GLB；默认视角、7 个热点、图例、重置/显隐仍正常。
- [ ] 新增教学组团/连廊近景图集，说明与视角一致；原有四图仍准确。
- [ ] 放大 C 切片可看到窗框、栏杆、连廊柱/屋面、屋顶设备等局部细节。
- [ ] 页面 7–9 MB，硬上限 10 MB；无外部请求；`file://` 冒烟绿。
- [ ] 重跑 07 的桌面/手机/无 WebGL 检查；手机无横向滚动、触控 ≥44 px、回退可用。
- [ ] 页面统计/README 更新；不削弱既有 harness。

## Comments

- **Merged:** `ticket/hd-04-page-a-plus-c` (`75cae0d`, feature `6217d08`) → `integration/gzwpc-showcase-delivery` via merge commit `572b917f635461415578bad7a7739a7ac254aae3` (`--no-ff`); **no conflicts** — the ticket branched at the then-current integration head `14dc701`, so the merge brought only the page/gallery/close-up/docs/harness changes. `gzwpc.sculta` / `gzwpc.glb` are byte-identical, so the ticket 01–03 model and corridor work is preserved (`model.c_detail` and `model.corridors` still PASS). **Status is set to `resolved` here; this supersedes the implementer's "not marked resolved" note below.**
- **Verified on the merge head:** `python3 scripts/verify.py` → **PASS (72 checks)**, exit 0.
  - model: parts=**422**, insts=**1899**, glb=**2969 KB**, bbox 420.0 × 32.4 × 320.0; lint 0 errors, strict eval ok; the ticket 01–03 checks (`model.a_detail`/`a_dorm`/`a_canteen`/`a_gym`/`a_west`/`a_gates`/`a_landscape`/`c_detail`/`c_corridors`) all still PASS.
  - close-ups: `model.gate` **48 parts / 71 insts** (bbox 130.0 × 32.4 × 100.0); `model.teach_closeup` **148 parts / 1073 insts** (bbox 150.0 × 27.6 × 120.0); `model.library` unchanged at 37 / 210.
  - page: **6.19 MiB** (6,492,748 bytes; hard limit 10 MiB), 7 hotspots, **5 gallery images** (1793×915 / 1621×1251 / 1793×955 / 1793×935 / 2000×1500), viewer ready, **0 external requests / 0 page errors**; content stats 422/1899/2969 KB match the embedded GLB; a fresh `build-showcase.py` build is byte-identical to the tracked page and `artifacts.unchanged` passes.
- **07 QA rerun (desktop / mobile / no-WebGL):**
  - desktop 1440×900 — hotspot click, legend highlight, lightbox open/close, hotspot hide/show and reset all pass; dorm caption lists 蕙园 1/2、芷园 3/4、兰园 5/6、馨园 7、睿园 8; 3 caveat notices and 0 page errors.
  - mobile 390×844 (touch) — single column, no horizontal scroll (390/390), **26 visible controls all ≥44 px**, 7/7 hotspots inside the stage (360×473), legend/toggle/reset/lightbox pass, images 362 px wide with 13 px text.
  - no-WebGL — explicit fallback message, reset/toggle disabled, 3D hint and canvas hidden, **5-image gallery and lightbox still usable**, 0 unhandled errors, 0 external requests.
  - screenshots: `.verify/screenshots/desktop-1440x900.png`, `mobile-390x844.png`, `fallback-no-webgl.png`.
- **Rebuilt close-ups in this merge:** `gate.sculta` / `gate.glb` / `gate.png` now port the main scene's entrance ensemble (flat roof ring, ribbed green dome, white colonnade, maroon/blue belts, white cornice, white name wall + red character blocks, coloured steel tower, fan plaza, curved comprehensive building) and `assets/gallery/gate.webp` was rebuilt at 1793×955 / 114,620 bytes — this closes ticket 03's known gate-close-up gap. New `teach-closeup.sculta` / `.glb` plus iso and top renders mirror the C slice, and `assets/gallery/teach.webp` is a 2000×1500 **three-panel** image (south-east iso + top view of the five corridors + stair-end/motto/corridor detail), captioned as a triptych.
- **Deviation — page size:** 6.19 MiB is within the 10 MB hard limit but below the 7–9 MB estimate; the C slice was already inside the ticket-03 GLB, so embedding it added no payload. No padding was added and no C detail was dropped.
- **Harness:** `verify-page.js` / `verify.py` changes are additive only (5 images, updated gate/teach captions, `TEACH_REQUIRED_PARTS`, `model.teach_closeup`, new canonical files); no existing check was removed or weakened.
- **Ticket 05 handoff:** unchanged from the implementer note above — rerun `python3 scripts/verify.py` on the final integration head; regenerate the A overview/top and C close-up/corridor renders for the docs; update README, requirements doc and ADR 0003 status; point ticket 08's Blocked-by at 05 and keep 08 `ready-for-human`; record that the page is 6.19 MiB. Ticket 05 was not started, ticket 08 was not started, and ticket 07 stays resolved and untouched.
- **Branch / commits:** `ticket/hd-04-page-a-plus-c`; feature commit `6217d08` (`feat(hd-04): A+C single-file page, rebuilt gate close-up, teach C triptych`). `integration/gzwpc-showcase-delivery` was merged in after the commit: already up to date at `14dc701` — no conflicts, no integration commits since the branch point. Ticket status intentionally left `ready-for-agent`; 04 is **not** marked resolved here (ticket 05 owns the final resolve/docs pass).
- **Verification:** `python3 scripts/verify.py` → **PASS (72 checks)**, exit 0, rerun after the integration merge.
  - model: parts=**422**, insts=**1899**, glb=**2969 KB** (3,039,828 bytes), bbox 420.0 × 32.4 × 320.0; lint 0 errors; strict eval ok; `model.c_detail` and `model.corridors` still PASS.
  - close-ups: rebuilt `model.gate` PASS (48 parts / 71 insts, bbox 130.0 × 32.4 × 100.0); new `model.teach_closeup` PASS (148 parts / 1073 insts, bbox 150.0 × 27.6 × 120.0); library unchanged (37 / 210).
  - page: **6.19 MiB** (6,492,748 bytes; hard limit 10 MiB), 7 hotspots, **5 gallery images** 1793×915 / 1621×1251 / 1793×955 / 1793×935 / 2000×1500, viewer ready, 0 external requests / 0 page errors; content stats 422/1899/2969 KB match the build + embedded GLB; fresh `build-showcase.py` output is byte-identical to the tracked page.
  - mobile 390×844: single column, no horizontal scroll (390/390), 26 visible controls all ≥44 px, 7/7 hotspots inside the stage; no-WebGL fallback message + 5-image gallery/lightbox still work.
  - screenshots inspected: `.verify/screenshots/desktop-1440x900.png`, `mobile-390x844.png`, `fallback-no-webgl.png` (3D canvas hidden before capture, layout only).
- **Gate close-up rebuilt (ticket 03 follow-up closed):** `gate.sculta`/`gate.glb`/`gate.png` now port the main scene's entrance ensemble: flat roof ring, ribbed green dome, white colonnade, maroon/blue belts, white cornice, white name wall + red character blocks, coloured steel tower, fan plaza and curved comprehensive building. `assets/gallery/gate.webp` rebuilt (1793×955, 114,620 bytes). Visual check against `research/gzwpc-photos/zhanTing-dome-2026-video.jpg` and `gate-and-zonghelou-2026-video.jpg` matches the dome/colonnade/belt/cornice reading.
- **New C close-up:** `teach-closeup.sculta` mirrors the main scene's C slice (three teaching bars, admin, report hall, tiered classrooms, five corridors incl. the admin→teach_3 L link). `teach-closeup.glb` + `teach-closeup.png` (iso) and `teach-closeup-top.png` (top) are tracked; `assets/gallery/teach.webp` is a 2000×1500 **three-panel** image (south-east iso + top view + stair-end/motto/corridor detail) because a single iso hides the north-side L link. Labels and the page caption say so; the corridor elevation/openness remains 示意.
- **Harness (TDD):** `verify-page.js` now expects 5 images/shots, the updated gate caption (穹顶), and the teach caption (教学/连廊/L 形); mobile/fallback counts also expect 5. `verify.py` adds `TEACH_REQUIRED_PARTS`, extends `GATE_REQUIRED_PARTS` with the rebuilt hall/zong parts, adds `model.teach_closeup`, and lists the new gallery/scene artifacts in `CANONICAL_FILES`. Failures were seen first on the 4-image page, then fixed by the rebuild.
- **Docs:** `README.md` updated (6.19 MiB, 5 images, rebuilt gate, teach close-up commands, 72-check breakdown); `docs/gzwpc-walkthrough-08.md` rewritten for the high-detail page (5 images, gate dome check, C-slice zoom check, teach triptych explanation, 5-image mobile/fallback). Ticket 08 remains `ready-for-human` and is not started/checked.
- **Ticket 05 handoff:** rerun `python3 scripts/verify.py` on the merged integration head; regenerate the final A overview/top and C close-up/corridor renders for the docs; update README/requirements/ADR 0003 status; point ticket 08's Blocked-by at 05 and keep 08 `ready-for-human`; record that the page is **6.19 MiB** (under the 10 MB hard limit and below the 7–9 MB estimate because the C slice was already inside the ticket-03 GLB, not because C detail was dropped). Do not mark 04/05/08 resolved from this ticket.

