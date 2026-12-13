# 04: 高模页面：A 全校 + C 切片、图集与 07 QA

**What to build:** 把 A 全校 + C 教学组团切片装进单文件页面：3D 查看器默认视角与热点仍准确；新增教学组团/连廊的近景图集；C 切片放大可看局部细节；页面 7–9 MB、硬上限 10 MB；重跑 07 的桌面/手机/无 WebGL 检查。

**Blocked by:** 02: A 级细节：宿舍/食堂/体育馆/艺术/实训/校门/景观；03: C 近景切片：行政楼 + 教学组团 + 五段连廊

**Status:** ready-for-agent

- [ ] 单文件页面内嵌 A 全校 + C 切片的 GLB；默认视角、7 个热点、图例、重置/显隐仍正常。
- [ ] 新增教学组团/连廊近景图集，说明与视角一致；原有四图仍准确。
- [ ] 放大 C 切片可看到窗框、栏杆、连廊柱/屋面、屋顶设备等局部细节。
- [ ] 页面 7–9 MB，硬上限 10 MB；无外部请求；`file://` 冒烟绿。
- [ ] 重跑 07 的桌面/手机/无 WebGL 检查；手机无横向滚动、触控 ≥44 px、回退可用。
- [ ] 页面统计/README 更新；不削弱既有 harness。

## Comments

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

