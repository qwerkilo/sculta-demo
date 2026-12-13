# 02: 入口 + 图书馆 + 培训中心细节

**What to build:** 把北门入口组团、图书馆与培训中心从 P0 的体量正确推进到「认得出、经得起看」：白墙红字校名与彩色钢架塔、扇形放射广场、弧形综合楼与圆形展厅；图书馆 5 层白墙红横带、西端橙色实墙、中部通高玻璃竖槽、屋顶白色花架与竖排标识；培训中心橙红竖肋。同步重建北门与图书馆特写场景、图集与展示页。

**Blocked by:** 01: 验收脊梁：模型 + 页面双缝验证

**Status:** resolved

- [ ] 入口组团在顶视/总览/北门特写中可辨：白墙红字、彩塔、扇形广场、弧形综合楼、圆形展厅；不添加调研未证实的细节。
- [ ] 图书馆特写呈现 5 层、红横带、橙色端墙、玻璃竖槽、屋顶花架与竖排标识；与主模型一致。
- [ ] 培训中心橙红竖肋可辨；与图书馆/入口的相对位置保持 P0 结论。
- [ ] 模型 lint/strict 求值通过；北门与图书馆特写 GLB/渲染重出；图集与单文件页面重建。
- [ ] 页面冒烟绿；无外部请求；体积 ≤ 10 MB；总览/顶视图集反映本次修改，说明文字与实际视角一致。

## Comments

- **Merged:** `ticket/02-entrance-library-training` (`a1a579b`) → `integration/gzwpc-showcase-delivery` via merge commit `df5578439c278f8339d9c25bcb604e8950c45afe`; no conflicts.
- **Verified:** `python3 scripts/verify.py` in the main repo (`/mnt/sdcard/Download/sculta-demo`) → **PASS (26 checks)**.
  - model: parts=152, insts=186, glb=605 KB, bbox 420.0 × 32.4 × 320.0; lint exit 0 (0 errors, 572 warnings), strict eval ok=True (0 warnings); 76 required landmark parts present.
  - close-ups: gate 36 parts / 71 insts, bbox 110.0 × 31.9 × 83.2; library 30 parts / 10 insts, bbox 150.0 × 29.5 × 100.0; both rendered 1200×1200.
  - page: 2.41 MiB (limit 10 MiB), 7 hotspots, 4 gallery images 1793×915 / 1621×1251 / 1793×1083 / 1793×935, viewer ready, 0 page errors, 0 console errors, 0 external requests.
  - repo: tracked artifacts untouched by verification (output in gitignored `.verify/`).
- **Gallery/page freshness:** `python3 scripts/prepare-images.py && python3 scripts/build-showcase.py` reproduced the committed `assets/gallery/*.webp` byte-for-byte and the committed `gzwpc-showcase.html` modulo build date; canonical artifacts are current, no stale rebuild needed.
- **P0 relative positions preserved:** gate wall/tower, fan plaza, round hall (0, 104), library (82, 86) and training centre (108, 55) keep baseline coordinates; the ticket's changes are detail-level (walls, bars, ribs, glass slot, trellis, signage).
