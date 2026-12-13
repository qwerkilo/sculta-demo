# 05: 体育区细节

**What to build:** 补齐南侧/西南运动区：体育馆白色钢桁架、波浪形檐口、大悬挑、通高玻璃幕墙与红色基座；馆西 8 道泳池；操场跑道与场地线；篮球/排球/网球场地与蓝色健身区；医务室。同步重建图集与展示页。

**Blocked by:** 01: 验收脊梁：模型 + 页面双缝验证

**Status:** resolved

- [ ] 体育馆的波浪檐口/桁架/玻璃幕墙/红色基座在 3/4 视图中可辨，体量与 P0 一致。
- [ ] 泳池 8 道、操场跑道线、球场线与蓝色健身区可辨；医务室位置正确。
- [ ] 模型 lint/strict 通过；图集与页面重建；页面冒烟绿；无外部请求；体积 ≤ 10 MB。
- [ ] 运动区与宿舍/教学区道路衔接自然；总览图说明视角诚实。

## Comments

- **Merged:** `ticket/05-sports-zone` (`7ff43185c73127a4357237482d4a567d772ca032`) → `integration/gzwpc-showcase-delivery` via merge commit `df1b25a6467c0a4bdad42dffb8f1392ff5236be9`; no conflicts (ticket branched at the then-current integration head `a6573a3`).
- **Verified:** `python3 scripts/verify.py` in the main repo (`/mnt/sdcard/Download/sculta-demo`) → **PASS (28 checks)**.
  - model: parts=208, insts=232, glb=726 KB (743,744 bytes), bbox 420.0 × 32.4 × 320.0; lint exit 0 (0 errors, 694 warnings), strict eval ok=True (0 warnings); 165 required landmark parts present.
  - sports zone: gym with white wave fascia on both long edges, eave truss/top chord, full-height glass with green bands, red base, steps and door; pool west of the gym with 9 lane ropes (8 lanes), end strips and 8 start blocks; track with 6 lane rings, field lines/circle and two goals; covered stand with red roof and white fascia; 3 courts with borders/outlines plus blue fitness pad and equipment; long low clinic with red band, roof and entrance canopy.
  - close-ups unchanged: gate 36 parts / 71 insts, bbox 110.0 × 31.9 × 83.2, 1200×1200, 206 KB; library 30 parts / 10 insts, bbox 150.0 × 29.5 × 100.0, 1200×1200, 189 KB.
  - page: 2.63 MiB (2,761,938 bytes; limit 10 MiB), 7 hotspots, 4 gallery images 1793×915 / 1621×1251 / 1793×1083 / 1793×935, viewer ready, 13 page checks, 0 page errors, 0 console errors, 0 external requests.
  - repo: tracked artifacts untouched by verification (output in gitignored `.verify/`).
- **Copy check:** the page `gym` hotspot says “泳池在馆西侧，8 道（约 50 m）”, i.e. an approximate scale, not a measured 50 m claim; the `track` hotspot says “红色塑胶跑道（6 道）”, “3 片球场”, clinic northwest of the pool. Page stats and README both read 208 named parts / 232 instances / 726 KB.
- **Gallery/page freshness:** `python3 scripts/prepare-images.py && python3 scripts/build-showcase.py` reproduced `assets/gallery/*.webp` and `gzwpc-showcase.html` byte-for-byte (`git status` clean after rebuild); the embedded overview/top images are the ticket's updated renders, gallery and `gzwpc-iso.png` / `gzwpc-top.png` agree, and the canonical page opens on the “运动区一侧” overview caption.
- **Honest P0 deviations:** the gym wave eave is a five-segment stepped fascia with diagonal truss members rather than a smooth lofted wave, and the roof stays flat; the track is drawn with 6 lanes (research says 6–8, ~300 m); 3 courts stand in for the researched 8–10 court cluster; the pool water is modeled at ~44 m inside a ~48 m deck, so “约 50 m” stays approximate. No other zone's geometry, the gate/library close-ups, or the ticket 01–04 harness were altered.
