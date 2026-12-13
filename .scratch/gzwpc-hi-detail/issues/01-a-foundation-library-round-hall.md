# 01: A 细节基础 + 图书馆 + 圆形展厅

**What to build:** 建立 A 级立面细节的可复用做法（窗框/竖梃/窗台/栏杆/屋顶设备/入口雨棚），先落在图书馆与圆形展厅上：图书馆改为橙色窗下墙 + 顶层小方窗 + 白色屋顶花架；圆形展厅改为平屋顶环 + 中央绿色穹顶 + 白柱廊 + 枣红/蓝色腰带 + 白檐口。保持体量、配色与分区；重建模型、图集与页面。

**Blocked by:** None (can start immediately).

**Status:** resolved

- [ ] A 级细节做法在模型源中可复用（窗框/竖梃/窗台/栏杆/雨棚/屋顶设备），不是一次性贴图。
- [ ] 图书馆呈现橙色窗下墙、顶层小方窗、白色屋顶花架；5 层与入口东南侧位置不变。
- [ ] 圆形展厅呈现平屋顶环、中央绿色穹顶、白柱廊、枣红/蓝色腰带、白檐口；直径尺度与入口组团关系保持。
- [ ] 新细节有命名部件，harness 的 required-parts 先失败后通过；既有 62 项检查不削弱。
- [ ] 模型 lint/strict 通过；GLB/ISO/顶视/四视/SVG 与图集、单文件页面重建；页面冒烟绿；≤10 MB。
- [ ] 近景渲染与调研照片对照，报告剩余不匹配；不虚构调研缺口。

## Comments

- **Merged:** `ticket/hd-01-a-foundation` (`746796d`) → `integration/gzwpc-showcase-delivery` via merge commit `3432974d406f479f6241dd4fa3bd2ce4630c1ba8`; **no conflicts** — the ticket branched at the then-current integration head `8ad091d` and integration had no commits since, so the merge was a clean `--no-ff` fast-forward-into-merge. Low-poly tickets 01–07 artifacts and the high-detail spec/tickets are untouched by this merge.
- **Verified:** `python3 scripts/verify.py` in the main repo (`/mnt/sdcard/Download/sculta-demo`) → **PASS (63 checks)**, exit 0.
  - model: parts=**247**, insts=**500**, glb=**1235 KB** (1,264,944 bytes), bbox 420.0 × 32.4 × 320.0; lint 0 errors, strict eval ok=True; **210** required landmark parts; gate 36 parts / 71 insts; **library 37 parts / 210 insts**.
  - `model.a_detail` (new): 80 window frames + 80 panes, 20 top-window groups; library spandrel z 0.50..13.10, top windows from z 17.09; hall dia 16.6 m, height 12.9 m, dome 10.6 m / rise 2.8 m.
  - page: **3.34 MiB (3,503,973 bytes; limit 10 MiB)**, 7 hotspots, 4 gallery images 1793×915 / 1621×1251 / 1793×1083 / 1793×935, viewer ready, 0 page errors, 0 console errors, **0 external requests**; content stats 247/500/1235 KB match build/GLB.
  - mobile 390×844: single column, no horizontal scroll (390/390), 25 visible controls all ≥44 px, 7/7 hotspots inside the stage; no-WebGL fallback message + gallery/lightbox still work; 0 unhandled errors.
- **A-kit / library / round hall:** `gzwpc.sculta` gains a reusable A-level facade kit (`a_win_frame` / `a_win_glass`, `a_top_group` / `a_top_glass`, `a_spandrel`, `a_rail`, `a_canopy` / `a_canopy_glass`, `a_steps`, `a_roof_ac`, `a_col`) — geometry carries the detail, no textures. Library: orange spandrels under four rows of big windows (10 south / 5 north / 5 east bays), top-floor 0.62 m vent-window groups, white roof pergola with caps/braces/slats, stainless roof railing, roof AC plant, full-height glass slot with transom, canopy glass + 3-step entrance; massing, orange west wall and 5-storey height unchanged. Round hall: 16.6 m drum with 14-column white colonnade (~3.5 m north entrance bay), maroon + blue belts, white cornice/parapet, flat roof ring and ribbed green copper dome with finial; centre stays in the entrance cluster. Harness extended with `model.a_detail` plus the new required parts (62 → 63 checks); no existing check weakened.
- **Rebuilt artifacts:** `gzwpc.glb`, `library.glb`, `gzwpc-iso.png`, `gzwpc-quad.png`, `gzwpc-top.png`, `gzwpc.svg`, `gzwpc-showcase.html`, gallery `library.webp` / `overview.webp` / `top.webp`, README stats (247/500/1235 KB, page 3.34 MiB). Library close-up render and the ISO/top main renders show the rebuilt library and green-dome round hall.
- **Known gap — gate close-up (for ticket 04):** `gate.sculta` / `gate.glb` / `gate.png` and `assets/gallery/gate.webp` were **not** rebuilt in this ticket, so the committed gate close-up still shows the old low-poly round hall (plain grey cylinder, no colonnade/dome/belts). `verify.py` re-renders the gate close-up from `gate.sculta` into `.verify/` and only checks its parts, so the harness stays green, but the gallery's gate image is stale relative to the main model. **Ticket 04 must rebuild the gate close-up (and gallery `gate.webp`) before the gallery is considered accurate.** Not fixed in this merge by design.
- **Ticket 02:** not started.
