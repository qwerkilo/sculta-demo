# 03: 教学/行政 + 艺术/实训 + 西门细节

**What to build:** 补齐中轴与西侧：三栋五层错位教学楼、行政楼、学术报告厅组团；艺术楼橙色陶板立面与白色竖窗；实训楼红砖端墙、白色水平百叶与跨院连廊；西校门与停车场。同步重建图集与展示页。

**Blocked by:** 01: 验收脊梁：模型 + 页面双缝验证

**Status:** resolved

- [ ] 三栋教学楼呈平行错位条形，五层，平屋顶；行政楼与报告厅组团位置正确、体量可辨。
- [ ] 艺术楼橙色/陶土色立面 + 白色竖窗条；实训楼红砖端墙 + 白色百叶 + 连廊；西校门与停车场不虚构未证实细节。
- [ ] 模型 lint/strict 通过；图集与页面重建；页面冒烟绿；无外部请求；体积 ≤ 10 MB。
- [ ] 总览/顶视中本区与相邻分区的道路、树木衔接自然；说明文字不夸大精度。

## Comments

- **Merged:** `ticket/03-teaching-west-zone` (`db46a27`) → `integration/gzwpc-showcase-delivery` via merge commit `5f69d460eb22af967e7edd1236f1a8d19387d735`; no conflicts (ticket branched at the then-current integration head `a38a159`).
- **Verified:** `python3 scripts/verify.py` in the main repo (`/mnt/sdcard/Download/sculta-demo`) → **PASS (27 checks)**, including the new `model.west_axis` guard.
  - model: parts=182, insts=194, glb=649 KB, bbox 420.0 × 32.4 × 320.0; lint exit 0 (0 errors, 627 warnings), strict eval ok=True (0 warnings); 107 required landmark parts present.
  - west axis: west-gate beam y 23.0–37.0 (mid 30.0), art building starts y 52.0, driveway y 26.5–33.5; piers at x −188.
  - close-ups: gate 36 parts / 71 insts, bbox 110.0 × 31.9 × 83.2; library 30 parts / 10 insts, bbox 150.0 × 29.5 × 100.0; both rendered 1200×1200.
  - page: 2.51 MiB (limit 10 MiB), 7 hotspots, 4 gallery images 1793×915 / 1621×1251 / 1793×1083 / 1793×935, viewer ready, 0 page errors, 0 console errors, 0 external requests.
  - repo: tracked artifacts untouched by verification (output in gitignored `.verify/`).
- **Gallery/page freshness:** `python3 scripts/prepare-images.py` reproduced `assets/gallery/*.webp` byte-for-byte, `python3 scripts/build-showcase.py` reproduced `gzwpc-showcase.html` byte-for-byte, and fresh quad/SVG renders matched `gzwpc-quad.png` / `gzwpc.svg` byte-for-byte; ISO/top renders matched too, so no stale rebuild was needed.
- **P0 positions preserved:** gate wall/tower, fan plaza, round hall, library (82, 86) and training centre (108, 55) keep baseline coordinates; teaching bars, art building and shixun keep their P0 footprints, with detail added on top (pergolas, stair volumes, report-hall group, courtyard, louvers, bridge).
- **Close-ups preserved:** `gate.sculta`/`gate.png` and `library.sculta`/`library.png` are unchanged by this ticket and still pass their verification checks.

