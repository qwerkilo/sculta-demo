# 01: 北向竖版基准 + 全区分区重排

**What to build:** 以官方总平面图为唯一布局源，把校园基准从横版 420×320 m 改成南北向竖版约 300×480 m；按右北→北上重设道路、边界、校门与全部分区坐标。把现有全校 C 体块迁到新坐标（入口组团、宿舍/食堂、球场/田径/体育馆/泳池/医务室、教学/行政/学术报告厅、艺术/实训/停车、图书馆/展厅/弧形综合楼、侧门/学生活动中心）。本票负责“位置/朝向/道路/校门”，02/03 负责分区细节与新增体量。

**Blocked by:** None (can start immediately).

**Status:** resolved

- [ ] 模型 base 改为南北向竖版约 300×480 m；北向朝上；官方图旋转 90° 的坐标已换算。
- [ ] 道路/边界/北校门/东校门/侧门位置按图重设；扇形广场西北角为校门，月牙包东/南，圆厅在东北，图书馆在圆厅正南。
- [ ] 宿舍/食堂、球场、田径/体育馆/泳池/医务室、教学/行政/学术报告厅、艺术/实训/停车、图书馆/展厅/弧形楼、学生活动中心的体块都在新分区。
- [ ] 旧错误位置清除：宿舍不再填满东边界；球场不再在教学区东侧；泳池不再在体育馆西侧；弧形楼/展厅不再在北门正轴。
- [ ] harness 增加布局/朝向/边界/校门/旧位置回归守卫；模型 lint/strict 通过。
- [ ] 重建 GLB/渲染；页面可暂时保留旧图集/文案，04 收口；记录模型与未压缩页面体积。
- [ ] 与官方图对照 top/iso，报告剩余偏差；不虚构未证实细节。

## Comments

- **Merged:** `ticket/plan-01-base-relayout` (`3145c0e`) → `integration/gzwpc-showcase-delivery` via merge commit `9e5ee08152141bb8c8711f30c89a8b71a6f32714`; **no conflicts** (the ticket branched at the then-current integration head `ef19946`, so the merge base equalled integration head). The spec, other tickets, all-C detail, Meshopt compression, lighting rig and single-file page constraints are untouched.
- **Verified:** `python3 scripts/verify.py` in the main repo (`/mnt/sdcard/Download/sculta-demo`) → **PASS (115 checks)**, exit 0; `python3 scripts/rebuild.py --check` → **MATCH** (canonical rebuild byte-identical to tracked artifacts).
  - model: parts=**665**, insts=**2002**, source GLB **4382 KB (4,487,644 bytes)**, bbox **300.0 × 32.4 × 480.0 m**; lint exit 0 (0 errors, 2083 warnings); iso/top/gate/library/teach-closeup renders regenerated.
  - page: **4.42 MiB (4,630,120 bytes ≤ 10 MB)**, 7 hotspots, 5 gallery images (1793×915, 1029×1603, 1793×955, 1793×935, 2000×1500), compressed GLB **1499 KB (1,535,132 bytes, 34% of source)**, embedded GLB identical to `gzwpc.compressed.glb`, viewer ready, 0 page errors, 0 console errors, 0 external requests.
  - desktop 1440×900 and mobile 390×844 (single column, 390/390 no h-scroll, 26 controls all ≥44 px) pass; no-WebGL fallback message/controls/gallery/lightbox pass.
- **Portrait layout:** base rebuilt from the 420×320 landscape frame to **300×480 m north-up** (portrait ratio 1.60), coordinates re-derived from the official plan's 90° rotation. North gate at the fan's NW corner (gate wall centre (22,196) vs fan centre (55,149)); crescent wraps south/east; round hall at (100,135) NE; library at (95,100) directly south of it; 8 dorm bodies in the southeast envelope x 70.5–115.5, y −218…−6; courts west of teaching and north of the track (track centre y −144); gym (21,−106) → pool (21,−158) → clinic (21,−187); teaching cluster centre-north (teach_3 (0,29), admin 57.2 m SW, report hall 33.2 m); art north of shixun, parking NW at (−72,101); **new NE side gate** at (110,228); boundary walls at north y 228 / south y −224 / east x 134 / west x −122; road ring E/W span 420 m. Trees/palms/people/cars/lamps regenerated and the pond/bust/flute relocated.
- **13 layout guards added** (all green): `model.layout_base`, `model.gate_north`, `model.entry_group`, `model.gates_ew_side`, `model.zone_dorms`, `model.zone_courts`, `model.zone_sports`, `model.zone_teaching`, `model.zone_west`, `model.zone_service`, `model.roads`, `model.boundary`, `model.old_positions`, plus the required-parts `model.layout` check; total checks 102 → 115.
- **Page staleness / handoff:** only the gallery **overview + top** images were re-rendered; `gate.webp` / `library.webp` / `teach.webp` close-ups, hotspot anchors and part of the page copy still reflect the old layout — **ticket 04**'s job. Remaining model deviations for **02/03**: dorm U mirror orientation and main canteen not yet between U(3,4)/U(5,6); only 3 court rectangles vs the plan's 11 (track/gym north–south orientation); library orientation; teaching-cluster angle/admin position; crescent asymmetry; activity-centre is a placeholder, not a real student activity centre. 02/03/04/05 stay `ready-for-agent`; 02 was not started.
- **Tooling note:** model eval/export/render go through the `sculta-3d 0.4.6` **Rust/WASM engine**; `npx -y sculta-3d` is only its Node launcher, and the harness contains no DSL/eval reimplementation.
