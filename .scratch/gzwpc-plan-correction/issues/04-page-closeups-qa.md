# 04: 重排版页面/特写/图集/07 QA

**What to build:** 把 01–03 的重排模型装进最终页面：重建 gate/library/teach 特写与 5 张图集，更新 7 个热点坐标与文案，保留全校 C、Meshopt 压缩、光影 rig、单文件 ≤10 MB；重跑 07 桌面/手机/无 WebGL；更新 08 清单。

**Blocked by:** 02: 入口/教学/行政/艺术/实训重排；03: 宿舍/食堂/球场/体育区重排

**Status:** resolved

- [ ] 5 张图集与重排模型一致；北门/图书馆/教学组团机位/说明正确。
- [ ] 7 个热点在新坐标上贴合；图例/重置/显隐/灯箱正常。
- [ ] 全校 C、压缩 GLB/decoder、光影、单文件 ≤10 MB、无外部请求不回归。
- [ ] 07 桌面 1440×900、手机 390×844、无 WebGL 全绿；教学组团三联图在手机上可读。
- [ ] 页面统计/README 更新；08 清单指向重排版。

## Comments

- **Merged:** `ticket/plan-04-page-closeups-qa` (implementation `254abee`, copy fix `7b051ad`) → `integration/gzwpc-showcase-delivery` in two `--no-ff` merges: `d807cb097791f2a37bebf2a122fe2a918e50bb44` for `254abee`, then `7975f9ecbf5f662ef1a3efee7c32ffb56b96e028` for `7b051ad`. Integration is now at **`7975f9e`**; no conflicts (the ticket commit was based on the then-head `e963c3c`, the copy fix on the first merge), and `7b051ad` is an ancestor of the integration head.
- **Verified on `7975f9e`:** `python3 scripts/verify.py` → **PASS (124 checks)**, exit 0; `python3 scripts/rebuild.py --check` → **MATCH** (canonical rebuild byte-identical, including `index.html`).
  - model: parts=**693**, insts=**2004**, bbox **300.0 × 32.4 × 480.0 m**, source `gzwpc.glb` **4,385,964 bytes (4283 KB, 4.18 MiB)**, `gzwpc.compressed.glb` **1,531,832 bytes (1496 KB, 34.9%)**; gate/library/teach close-up GLBs and 7 formal renders rebuilt and byte-identical to the tracked artifacts.
  - page: `gzwpc-showcase.html` and `index.html` are **byte-identical at 4,593,728 bytes (4.38 MiB ≤ 10 MB)** (`cmp` clean); `.nojekyll` present and empty; 7 hotspots, 5 gallery images (1793×915, 1029×1603, 1793×951, 1793×939, 2000×1500), 0 external requests, 0 page errors.
  - desktop 1440×900, mobile 390×844 (single column, 390/390 no h-scroll, 26 controls all ≥44 px) and no-WebGL fallback (message + controls + gallery + lightbox) all pass; screenshots in `.verify/screenshots/`.
- **Close-ups rebuilt:** `gate` now uses the street-side frame (white wall red lettering, steel tower, fan plaza, 12-segment asymmetric crescent, round hall at the crescent's NE end); `library` is the north-south 36×55 m mass (orange south end wall, west full-height glass slot/entrance, roof trellis); `teach-closeup` is the 33° three-bar slice plus north-up top view (admin SW of teach_3, report hall NE, five corridors, red stair-end walls and vertical motto). Gallery `gate.webp`/`library.webp`/`teach.webp` regenerated from them.
- **Hotspot anchors moved and guarded:** gate **(22, 3, −220)**, plaza **(48, 1, −190)**, library **(102, 10, −114)**, teaching **(3, 10, −68)**, dorms **(93, 12, 100)**, gym **(21, 9, 106)**, track **(−69, 0.8, 130)**; `scripts/campus-viewer.js` and `scripts/verify-page.js` agree.
- **Copy corrections:** removed 培训中心/教师公寓 (`training_center`), “生活区在东侧”, pool-west and P0-era claims; page/gallery/README now say 8 southeast dorms, 11 courts north of the N-S track, N-S gym → pool → clinic, 33° teaching bars, and the student activity centre **between the second canteen and the library** (copy fix `7b051ad`). Stats read 693/2004, source 4283 KB, compressed 1496 KB, page 4.38 MiB.
- **Build/docs:** `scripts/build-showcase.py` now writes both `gzwpc-showcase.html` and the canonical `index.html` from one build; `scripts/rebuild.py --check` compares both; `scripts/verify.py` grew 118 → **124 checks** (close-up layout, hotspot anchors, official-plan copy, homepage/`.nojekyll`, artifact guards). `README.md` and `docs/gzwpc-walkthrough-08.md` updated to the corrected layout; 08 remains the handoff checklist.
- **Remaining deviations:** from the due-north street view the 24 m crescent partly hides the round hall (real occlusion; visible in overview/top and from the southeast); the gate name is English lettering plus small red character blocks because `text3d` is ASCII-only; the library site is tight (36×55 m N-S footprint with the activity centre immediately southwest); teaching C detail still rides simplified massing (60×15 m bars, 34×14 m admin) with schematic corridor lengths/elevation, and the admin facade, east/west gates, canteen exterior and corridor elevations remain research gaps. Page 4.38 MiB is below the 7–8.5 MB target but far below the 10 MB limit.
- **Scope:** ticket 05 remains **`ready-for-agent`** and was not started; ticket 08 remains **`ready-for-human`**; spec and other tickets untouched.
