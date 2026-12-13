# 04: 宿舍 + 食堂 + 东门细节

**What to build:** 把东/东南生活区补齐：3 组 U 形双栋 + 2 栋条形宿舍，6 层白墙红横带，屋顶太阳能板、水塔、白色拱架与设备；L 形主食堂与独立第三食堂，入口雨棚与屋顶设备；东校门。同步重建图集与展示页。

**Blocked by:** 01: 验收脊梁：模型 + 页面双缝验证

**Status:** resolved

- [ ] 八栋宿舍的 3+2 格局、层数、红横带与屋顶设备可辨；白色拱架/水塔不喧宾夺主。
- [ ] 主食堂 L 形与第三食堂位置、体量可辨；雨棚与屋顶设备简化但有依据。
- [ ] 东校门与围墙衔接自然，不虚构未证实细节。
- [ ] 模型 lint/strict 通过；图集与页面重建；页面冒烟绿；无外部请求；体积 ≤ 10 MB。
- [ ] 总览/顶视中生活区与教学区、运动区的道路关系清楚。

## Comments

- **Merged:** `ticket/04-dorm-canteen-east-gate` (`c3f0c62`) → `integration/gzwpc-showcase-delivery` via merge commit `6ab58afc1cc330daf0c6ab9adec565cf4545a1e2`; no conflicts (ticket branched at the then-current integration head `66e0caa`).
- **Verified:** `python3 scripts/verify.py` in the main repo (`/mnt/sdcard/Download/sculta-demo`) → **PASS (28 checks)**, including the new `model.east_axis` guard.
  - model: parts=190, insts=232, glb=668 KB, bbox 420.0 × 32.4 × 320.0; lint exit 0 (0 errors, 654 warnings), strict eval ok=True (0 warnings); 128 required landmark parts present.
  - east axis: gate beam y −4.0–4.0 (mid 0.0), clear opening y −3.0–3.0 (6.0 m) between `conn_2` (y 4.0–56.0) and `conn_3` (y −56.0–−4.0); piers at x 188; driveway y −3.0–3.0, x 122.0–188.0 joining `road_e` to the gate; boundary walls flank the opening.
  - west axis unchanged: beam y 23.0–37.0 (mid 30.0), art building starts y 52.0, west driveway y 26.5–33.5.
  - close-ups: gate 36 parts / 71 insts, bbox 110.0 × 31.9 × 83.2; library 30 parts / 10 insts, bbox 150.0 × 29.5 × 100.0; both rendered 1200×1200 and unchanged by this ticket.
  - page: 2.55 MiB (limit 10 MiB), 7 hotspots, 4 gallery images 1793×915 / 1621×1251 / 1793×1083 / 1793×935, viewer ready, 0 page errors, 0 console errors, 0 external requests.
  - repo: tracked artifacts untouched by verification (output in gitignored `.verify/`).
- **Dorm copy:** the page `dorms` hotspot (`05`) lists all eight names — 蕙园 1/2、芷园 3/4、兰园 5/6、馨园 7、睿园 8 — and both README and page stats match 190 named parts / 232 instances / 668 KB.
- **Gallery/page freshness:** `python3 scripts/prepare-images.py` reproduced `assets/gallery/*.webp` byte-for-byte and `python3 scripts/build-showcase.py` reproduced `gzwpc-showcase.html` byte-for-byte; overview/top reflect the new east zone while gate/library gallery images and `gate.*` / `library.*` close-ups are unchanged, so no stale rebuild was needed.
- **Scope preserved:** sports/landscape zone (gym, pool, track, field, courts) and the rest of the baseline layout keep their P0 coordinates; changes are the dorm roof equipment/courtyards, canteen entrance/roof kit, and the east gate/walls/drive, plus the matching gallery, page and README rebuild.
