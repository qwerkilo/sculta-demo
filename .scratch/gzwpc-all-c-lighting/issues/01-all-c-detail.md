# 01: 全校 C 级细节：A 区 + 图书馆/圆厅

**What to build:** 把当前 A 级的宿舍、食堂、体育馆、艺术楼、实训楼、培训中心、东西校门、景观，以及图书馆与圆形展厅，全部升级到 C 级近景细节（以现有 C 教学组团为基准）。保持 P0 体量、配色与分区；重建主模型、gate/library/teach 特写、图集与页面。页面在压缩前可能超过 10 MB，记录体积，压缩归 02。

**Blocked by:** None (can start immediately).

**Status:** resolved

- [ ] 所有建筑/近景达到 C 级细节：窗框/玻璃分格/窗台、栏杆、柱廊/门廊、楼梯、雨棚、空调/管线/屋顶设备、灯具、百叶等，按各楼调研照片。
- [ ] 图书馆与圆形展厅从 A 升到 C；C 教学组团不回归。
- [ ] 保持 P0 体量与位置；不虚构行政楼立面/东西校门/食堂外观/连廊标高等缺口。
- [ ] 新细节有命名部件；harness 先失败后通过；既有 79 项检查不削弱。
- [ ] 重建模型/GLB/ISO/顶视/四视/SVG、gate/library/teach 特写、图集、页面；记录未压缩页面体积。
- [ ] 近景/总览与调研照片对照；报告剩余不匹配。

## Comments

- **Merged:** `ticket/allc-01-c-detail` (`3e06608fb795bd07ff824659a1bdd53c34f733ee`) → `integration/gzwpc-showcase-delivery` via merge commit `53d779cdae08f9919344244fbbc229d1ba2505b2`; no conflicts (the ticket branch sat exactly on the then-current integration head `7c40dc1`, and `--no-ff` kept the ticket commit and merge distinct).
- **Verified:** `python3 scripts/verify.py` in the main repo (`/mnt/sdcard/Download/sculta-demo`) → **PASS (86 checks)**.
  - model: parts=640, insts=1904, glb=4181 KB (4,281,824 bytes), bbox 420.0 × 32.4 × 320.0; lint exit 0 (0 errors, 2040 warnings); strict eval ok=True, 0 warnings; 286 required landmark parts present; 2544 GLB nodes / 393 meshes.
  - seven new C-zone checks all pass: `model.c_dorm`, `model.c_canteen`, `model.c_gym`, `model.c_west`, `model.c_gates`, `model.c_landscape`, `model.c_library_hall` — each proves the zone's C vocabulary (window mullion/transom/sill, reveals/seams, railings, columns, canopies/steps, roof plant/vents, downpipes, lamps) rather than a blanket box; 218 new named C parts (dorms 80, canteens 23, gym 11, west zone 36, gates 27, landscape 15, library 14, round hall 12), matching 422 → 640 parts.
  - page: 7.82 MiB (8,200,229 bytes; limit 10 MiB), 7 hotspots, 5 gallery images 1793×915 / 1621×1251 / 1793×955 / 1793×935 / 2000×1500, viewer ready, 47 page checks, 0 page errors, 0 console errors, 0 external requests; desktop/mobile(390×844)/no-WebGL screenshots all green.
  - close-ups: gate 70 parts / 71 insts, bbox 130.0 × 32.4 × 100.0, 1200×1200, 226 KB; library 63 parts / 210 insts, bbox 150.0 × 29.5 × 100.0, 1200×1200, 199 KB; teach 148 parts / 1078 insts, bbox 150.0 × 27.6 × 120.0, 1200×1200, 290 KB.
  - repo: tracked artifacts untouched by verification (output in gitignored `.verify/`).
- **C teaching-cluster regression:** byte-identical to the pre-merge integration head `7c40dc1` — `teach-closeup.glb` (`7f95110`), `teach-closeup.png` (`fc015c2`), `teach-closeup-top.png` (`7a5bf15`), `teach-closeup.sculta` (`26cab2a`) and `assets/gallery/teach.webp` (`7c02c74`) all have unchanged blob hashes; the teaching copy and 三联图 caption are unchanged apart from the shared page stats.
- **Gallery/renders:** all-C — `assets/gallery/{overview,top,gate,library}.webp`, `gzwpc-iso.png`, `gzwpc-top.png`, `gate.png`, `library.png` and the three close-up GLBs/pictures were rebuilt; the gate caption now describes the rebuilt round hall (平顶环、绿色穹顶、白柱廊、红蓝腰带), the library caption the C facade (橙色窗下墙、顶层小方窗、通高玻璃槽、白色屋顶花架), and the page stats read 640 parts / 1904 instances / 4181 KB.
- **Handoff — ticket 02 (compression):** not started. The merged GLB is still uncompressed (4181 KB, `extensionsUsed` empty, no Draco/Meshopt or embedded decoders), so the page loads the full GLB at 7.82 MiB. That is already under the 10 MB cap but the ticket-02 compression pipeline, decoder embedding and post-compression page target remain open.
- **Handoff — ticket 04 (page copy):** the merged page still carries the old A+C wording — meta description “A 级全校立面/屋顶细节与 C 级教学组团近景” and footer “A 级全校 + C 教学切片” — while the gallery/renders/stats already show all-C. Rewording belongs to ticket 04; this merge deliberately did not touch it.
