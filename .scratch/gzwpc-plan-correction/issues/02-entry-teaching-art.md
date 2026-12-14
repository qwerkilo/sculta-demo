# 02: 入口/教学/行政/艺术/实训重排

**What to build:** 在 01 的竖版基准上，按官方图修正入口组团、教学/行政/学术报告厅、艺术/实训/停车：校门在扇形广场西北角，月牙包东/南，圆厅东北，图书馆正南；教学/行政/学术报告厅整体东移 55–60 m，行政楼在第三教学楼西南，学术报告厅在东北；艺术楼在实训楼北侧，实训楼南移，停车场西北角；删除/标注“培训中心”“教师公寓”的旧推断。重建相关特写/图集。

**Blocked by:** 01: 北向竖版基准 + 全区分区重排

**Status:** resolved

- [ ] 入口组团按图：校门—扇形广场—月牙综合楼—圆厅—图书馆的关系与图一致。
- [ ] 教学 1/2/3、行政楼、学术报告厅、阶梯课室的位置/朝向与图一致；行政楼在 teach_3 西南。
- [ ] 艺术楼在实训楼北侧；实训楼南移；停车场西北角；不再把“培训中心/教师公寓”当图面事实。
- [ ] C 级细节随体块迁移，窗框/柱廊/楼梯/屋顶设备不丢失；五段连廊按新坐标重接。
- [ ] harness 增加本区位置/关系/旧位置回归守卫；lint/strict 通过；重建模型/特写/图集。
- [ ] 与官方图对照，报告剩余偏差。

## Comments

- **Merged:** `ticket/plan-02-entry-teaching-art` (ticket commit `4dced99`, branch head `a10ae31`) → `integration/gzwpc-showcase-delivery` via merge commit `1a9013f92edd5a502ea4caf4d650629ad8cbcb7b` (`--no-ff`). **No conflicts:** the ticket branch had already merged integration `fc23f46`, so `a10ae31`'s merge base equalled the integration head. The all-C detail, Meshopt compression, lighting rig, portrait base, and the GitHub Pages homepage (`index.html`, `.nojekyll`) carried through untouched — both Pages files are byte-identical to `fc23f46`.
- **Verified:** `python3 scripts/verify.py` → **PASS (116 checks)**, exit 0; `python3 scripts/rebuild.py --check` → **MATCH** (canonical rebuild byte-identical to tracked artifacts).
  - model: parts=**665**, insts=**1996**, source GLB **4229 KB (4,330,780 bytes)**, bbox **300.0 × 32.4 × 480.0 m**; lint exit 0 (0 errors, 2376 warnings); iso/top/gate/library/teach-closeup renders regenerated.
  - page: **4.36 MiB (4,576,932 bytes ≤ 10 MB)**, 7 hotspots, 5 gallery images (1793×915, 1029×1603, 1793×955, 1793×935, 2000×1500), compressed GLB **1468 KB (1,503,288 bytes, 34.7% of source)**, embedded GLB identical to `gzwpc.compressed.glb`, viewer ready, 0 page/console errors, 0 external requests.
  - desktop 1440×900 and mobile 390×844 (single column, 390/390 no h-scroll, 26 controls all ≥44 px) pass; no-WebGL fallback message/controls/gallery/lightbox pass.
- **Layout changes:** north gate on the fan's NW corner (gate wall centre (22,220), fan centre (48,191), fan north edge 212); asymmetric crescent wrapping the east/south rim, x −4…100, y 158…216.9, west cusp y 198.4 → east end y 210.0; round hall at the crescent NE end (104,204); library rotated to N-S at (102,114), due south of the hall and off the gate axis. Teaching bars rigidly rotated from 15° to **33°**: teach_1 (20,94), teach_2 (3,68), teach_3 (−14,42); admin (34×14 m, E-W) at (−30,−10), SW of teach_3; report hall at (48,58) NE; first tiered classroom at (70,106) NE; five covered corridors re-routed (1.8 m rails, 4/14/14 columns). Art at y 60 north of shixun at y 5; parking (−72,140) in the NW, 80 m north of art; `training_center` renamed `activity_center` (student activity centre). Roof AC: teach_1/2/3 + admin = 2/2/2/3 units.
- **New guards:** one new check `model.crescent`, plus reworked `model.entry_group`, `model.zone_teaching`, `model.zone_west`, `model.old_positions`, and updated corridor/roof-AC specs (total checks 115 → 116), all green. Compare image: `docs/plan-correction-02-compare.png` (1228×1000).
- **Ticket 04 handoff (remaining 02 deviations):** schematic entry/straight boundary edges; the crescent is 12 box segments, not a true curved facade; fan plaza is a simplified extruded polygon; the three teaching bars are uniform 60×15 m boxes at 33°; admin (34×14 m) and report hall (24×16×9 m) are simplified massings; shixun's U-courtyard cut still opens south rather than the official orientation; library facade detail is schematic after the 90° rotation. Page copy still says **培训中心** in 3 places (lead, gallery caption, model panel) even though the model now uses `activity_center`; `gate.webp`/`library.webp`/`teach.webp`, hotspot anchors and most copy remain ticket-01 content — all ticket 04's job.
- **GitHub Pages note:** `index.html` (4,630,120 bytes) is still the pre-02 copy of the showcase and shows stale stats (2002 inst / 4382 KB / 1499 KB / 4.42 MiB) versus `gzwpc-showcase.html` (1996 / 4229 KB / 1468 KB / 4.36 MiB). It survives the merge untouched; refresh it from the final showcase in ticket 04. `.nojekyll` is present.
- **Scope:** tickets 03–05 remain `ready-for-agent`; ticket 03 was not started, and the spec/other tickets were not modified.
