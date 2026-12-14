# 03: 宿舍/食堂/球场/体育区重排

**What to build:** 在 01 的竖版基准上，按官方图修正宿舍/食堂、11 块球场、田径/体育馆/泳池/医务室、侧门/学生活动中心：宿舍 3 U + 2 条只在右下/东南，U 连接体在西、庭院朝东，主食堂在 U(3,4) 与 U(5,6) 之间；球场 11 块（4 篮球 + 4 网/排 + 2 小 + 1 大）在田径场北侧；田径/体育馆南北长向；泳池在体育馆南侧；医务室在泳池南；侧门/学生活动中心按图补。重建相关图集。

**Blocked by:** 01: 北向竖版基准 + 全区分区重排

**Status:** resolved

- [ ] 8 栋宿舍（3 U + 2 条）只在右下/东南；U 连接体在西、庭院朝东；主食堂在 U(3,4)/U(5,6) 之间。
- [ ] 球场 11 块按图布置（4 篮球 + 4 网/排 + 2 小 + 1 大）；不再只有 3 块或在教学区东侧。
- [ ] 田径/体育馆南北长向；泳池在体育馆南侧；医务室在泳池南；侧门/学生活动中心按图。
- [ ] C 级细节随体块迁移；屋顶设备/看台/泳道/球场线不丢失。
- [ ] harness 增加宿舍/球场/体育区/旧位置回归守卫；lint/strict 通过；重建模型/图集。
- [ ] 与官方图对照，报告剩余偏差。

## Comments

- **Merged:** `ticket/plan-03-dorms-courts-sports` (ticket commit `2f17ae2`, branch head) → `integration/gzwpc-showcase-delivery` via merge commit `a3b73a1eefe7ea680a4c46886c042012c863d3a3` (`--no-ff`). **No conflicts:** the ticket commit was based directly on the then-integration head `6dfd19c`, so the merge had zero divergence and carried only the ticket's 14 files. The all-C detail, Meshopt compression, lighting rig, portrait base, the GitHub Pages homepage (`index.html`, `.nojekyll`) and the 01/02 compare images carried through untouched — both Pages files are byte-identical to `fc23f46`.
- **Verified:** `python3 scripts/verify.py` → **PASS (118 checks)**, exit 0; `python3 scripts/rebuild.py --check` → **MATCH** (canonical rebuild byte-identical to tracked artifacts).
  - model: parts=**693**, insts=**2004**, source GLB **4283 KB (4,385,964 bytes)**, bbox **300.0 × 32.4 × 480.0 m**; lint exit 0 (0 errors, 2367 warnings); iso/top/gate/library/teach-closeup renders regenerated.
  - page: **4.43 MiB (4,649,888 bytes ≤ 10 MB)**, 7 hotspots, 5 gallery images (1793×915, 1029×1603, 1793×955, 1793×935, 2000×1500), compressed GLB **1496 KB (1,531,832 bytes, 34.9% of source)**, embedded GLB identical to `gzwpc.compressed.glb`, viewer ready, 0 page/console errors, 0 external requests.
  - desktop 1440×900 and mobile 390×844 (single column, 390/390 no h-scroll, 26 controls all ≥44 px) pass; no-WebGL fallback message/controls/gallery/lightbox pass.
- **Layout changes:** dorms remain **3 U pairs + 2 bars** but now only in the southeast, ordered south → north **bar 8 – U(1,2) – U(3,4) – main canteen – U(5,6) – bar 7**; 8-body envelope x **70.5…115.5**, y **−218…18**, centre **(93,−100)**. All three U connectors mirrored to the **west** end (x 67.5, west of body x0 70.5), so every courtyard opens **east** (9 `dorm_court_tree` instances east of the connectors); the main L-shaped canteen sits at **(88,−64)** between the U(3,4) and U(5,6) connectors (y −104/−24), its wing east. Courts expanded from 3 to **11**: envelope x **−114.5…−22.9**, y **−83…−36** (48 m deep), directly north of the track (track top −85) and west of the teaching cluster — west column 1 large + 2 small, east block 4 basketball + 4 net/volley. Sports rotated to **north-south**: track **60×90 m**, gym **55×70 m** (wave fascia/curtain-wall kit rotated −90°), pool at (21,−158) south of the gym (21,−106), clinic at (21,−187) south of the pool and lengthened to 24×8 m; `activity_center` moved off the dorm row to between canteen 3 and the library (20×18 m simplified massing).
- **New guards:** two new checks `model.dorm_plan` (U connector west / 2 free bars at the row ends / main canteen between U(3,4)/U(5,6) / courtyard trees east) and `model.court_kit` (11/11 court line kits, 8 hoops, west large+smalls, east 4+4 block), plus tightened `model.zone_courts`, `model.zone_sports`, service and `model.old_positions` checks (total checks 116 → 118), all green. Compare image: `docs/plan-correction-03-compare.png` (1228×1010).
- **Ticket 04 handoff (remaining 03 deviations):** page hotspots still sit at pre-03 anchors (dorms at viewer x 155 vs body x 70.5…115.5; track at x −125 vs the new N-S field); overview/top gallery frames were regenerated, but the gate/library/teach close-ups and the page copy are still 01/02 content (3 × 培训中心, "生活区在东侧与东南角", pool described as a P0 48×28 m area, track as 90×60 m without N-S orientation). Page copy must adopt **8 dorms, 11 courts, N-S track/gym, pool + clinic south of the gym, and the activity-centre placeholder**; `index.html` is still the pre-02 GitHub Pages copy (4,630,120 bytes, stale 1499 KB / 4.42 MiB stats), refresh it in ticket 04.
- **Scope:** tickets 04–05 remain `ready-for-agent`; ticket 04 was not started, and the spec/other tickets were not modified.
