# 03: C 近景切片：行政楼 + 教学组团 + 五段连廊

**What to build:** 按官方总平面图和调研，把行政楼、三栋教学楼、五段连廊、学术报告厅/阶梯课室做成 C 级近景高模：行政楼→第三教学楼 L 形连廊（约 35–45 m、宽 5–6 m、转折平台）、第三→第二、第三→学术报告厅、第一→第一阶梯课室、第二→第一；连廊为单层开敞风雨连廊（5 m 宽、3.4 m 净高、4.5 m 柱距、白瓷砖方柱、不锈钢栏杆、水磨石双深色条带、实体屋面）。教学楼立面按红色檐口带 + 红色楼梯间端墙 + 红色竖排校训修正；屋顶做白色花架与圆形构件。C 切片是页面放大查看的重点。

**Blocked by:** 01: A 细节基础 + 图书馆 + 圆形展厅

**Status:** resolved

- [ ] 五段连廊按平面图的连接关系出现：行政楼→第三教学楼、第三→第二、第三→学术报告厅、第一→第一阶梯课室、第二→第一；端点/转折平台与图一致。
- [ ] 连廊为单层开敞风雨连廊，白瓷砖方柱、不锈钢栏杆、水磨石双深色条带、实体屋面；不默认做二层玻璃桁架桥。
- [ ] 教学楼立面改为红色檐口带 + 红色楼梯间端墙 + 红色竖排校训，不再每层连续红横带。
- [ ] 行政楼、教学楼、报告厅/阶梯课室达到 C 级细节（窗框/玻璃分格/楼梯/柱廊/门/灯具/屋顶设备）。
- [ ] 新细节有命名部件；harness 增加连廊段/端点/C 切片部件断言，先失败后通过；既有检查不削弱。
- [ ] C 切片 GLB 体积与整页体积有记录；页面 ≤10 MB；如超预算先压非 C 区域。
- [ ] 近景渲染与调研照片/平面图对照；连廊标高/开敞度等未确认项标注为示意。

## Comments

- **Merged:** `ticket/hd-03-c-teaching-cluster` (`d7b031d`) → `integration/gzwpc-showcase-delivery` via merge commit `c07035ddb4510f74fa934383aa8041d259a6097c`; **no conflicts** — the ticket branched at the then-current integration head `4b8a41e`, so the `--no-ff` merge was clean. Tickets 01–02, the low-poly delivery and other tracker files are untouched.
- **Verified:** `python3 scripts/verify.py` in the main repo (`/mnt/sdcard/Download/sculta-demo`) → **PASS (71 checks)**, exit 0.
  - model: parts=**422**, insts=**1899**, glb=**2969 KB** (3,039,828 bytes), bbox 420.0 × 32.4 × 320.0; lint 0 errors, strict eval ok=True; `model.c_detail` PASS — windows teach=110/110/110, admin=80, hall=32; motto=8 and roof circles=6 per bar; admin annex/porch/stair/roof kit, hall tiers and `step_first` present.
  - `model.corridors` PASS: five segments + 6×6 m turn platform, endpoint-touch checks against their target parts, 4.5 m white-tile column rhythm, rail top 1.8 m, roof at 4.05 m; admin→teach_3 L total 39.6 m (within 35–45 m).
  - page: **5.72 MiB** (5,996,687 bytes; limit 10 MiB), 7 hotspots, 4 gallery images 1793×915 / 1621×1251 / 1793×1083 / 1793×935, viewer ready, **0 external requests / 0 page errors**; content stats 422/1899/2969 KB match build+GLB. Mobile 390×844 single column, no horizontal scroll (390/390), 25 visible controls all ≥44 px, 7/7 hotspots inside the stage; no-WebGL fallback message + gallery/lightbox still work.
  - page/gallery freshness: a fresh `scripts/build-showcase.py` build is byte-identical to the tracked `gzwpc-showcase.html` (no rebuild needed). `assets/gallery/overview.webp` and `top.webp` were rebuilt and embedded (190,086 / 113,466 bytes); `library.webp` is unchanged from ticket 01; `gate.webp` is intentionally unchanged/stale (see follow-up below).
  - library/round hall unchanged: `model.library` 37 parts / 210 insts, bbox 150.0 × 29.5 × 100.0 — same as ticket 01.
- **Five corridor segments (model centreline x,y; GLB z = −y):**
  1. 行政楼→第三教学楼 L 形：`cor_1a` (-90.0, 17.2) → (-82.0, 17.2), 8.0 m east; 6×6 m platform at (-82.0, 17.2); `cor_1b` (-82.0, 17.2) → (-82.0, −14.4), 31.6 m south (L total 39.6 m).
  2. 第三→第二：(-30.56, −8.38) → (-11.06, 9.53), 26.5 m @ 42.6°.
  3. 第二→第一：(-11.06, 9.53) → (5.94, 32.53), 28.6 m @ 53.5°.
  4. 第三→学术报告厅：(-36.0, −17.6) → (-36.0, −32.0), 14.4 m south.
  5. 第一→第一阶梯课室：(3.44, 39.62) → (16.76, 38.06), 13.4 m @ −6.7°.
- **Teaching facade correction:** continuous per-floor red bands removed (`teach_*_bands` absent); replaced with a red roof cornice (0.5 m high at z 19.9), red stair-end wall (≥15 m, top z 20.7), and 2×4 red vertical motto character blocks per bar; white roof pergola slats + 6 circular roof elements (~2 m) per bar. Construction kit: 5 m wide, 3.4 m clear, 4.5 m column spacing, 0.55 m white-tile square columns, stainless rail, terrazzo floor with two dark strips, solid white roof — no second-storey glass truss bridge by default.
- **Deviations — inferred, not surveyed:** admin moved **10 m south** (ticket 03) so the official-plan L corridor fits 35–45 m and passes west of teach_2 instead of crossing it. Massing stays from the low-poly base: teaching bars 60×15 m (research ~90×12 m) and admin 34×14 m (research ~80×20 m); cor_2 is 26.5 m vs plan ~15–20 m because of the existing bar offsets. `step_first` placement is inferred from official-plan segment 5. Corridor travel elevation/openness has no ground photo — modeled as a single-storey open ground corridor (research first choice) and labelled 示意. C-slice GLB and page sizes are recorded; page stays within the 10 MiB budget.
- **Known gap — north gate close-up (for ticket 04):** `gate.sculta` / `gate.glb` / `gate.png` and `assets/gallery/gate.webp` were **not** rebuilt in this ticket and remain the low-poly close-up (101,234 bytes, old plain round hall). Ticket 04 must rebuild the gate close-up and gallery `gate.webp`; not fixed here by design.
- **Ticket 04:** not started.
