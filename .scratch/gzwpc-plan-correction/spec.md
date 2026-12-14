# 官方总平面图校正：北向竖版重排

Status: ready-for-agent
Created: 2026-12-14
Tracker: local markdown
Feature slug: gzwpc-plan-correction
Supersedes: gzwpc-all-c-lighting 的 P0 布局基准（保留全校 C、压缩、光影与页面目标；08/09/10 顺延）

## Problem Statement

用户提供了官方总平面图并指出它是正确地图。当前模型的基准旋转了 90°（横版 420×320，实际校园是南北向竖版约 300×480），导致入口组团、宿舍、球场、教学/行政、艺术/实训、体育区、泳池、校门等分区的位置与朝向普遍错误。全校 C 细节、压缩和光影已经完成，但布局基准不对，必须重排。

## Solution

以 `research/gzwpc-photos/campus-plan-official-correct.jpg` 为唯一布局源，按右北→北上重排：

- 校园基准改为南北向竖版（约 300×480 m），重新铺设道路、边界、校门。
- 入口组团：校门在扇形广场西北角；月牙形综合楼包住广场东/南；圆形展厅在月牙东北端；图书馆在展厅正南。
- 宿舍：3 组 U + 2 条（8 栋）只放在右下/东南；U 连接体在西、庭院朝东；主食堂插在 U(3,4) 与 U(5,6) 之间；宿舍排西侧补独立 6 层培训中心（review 08）。
- 球场：11 块（4 篮球 + 4 网/排 + 2 小 + 1 大）在田径场北侧；田径场/体育馆南北长向；泳池在体育馆南侧；医务室在泳池南；新增侧门与学生活动中心。
- 教学/行政/学术报告厅整体东移 55–60 m；行政楼在第三教学楼西南；学术报告厅在东南。
- 艺术楼在实训楼北侧；实训楼南移；停车场在西北角。
- 2D 图没有可读的「培训中心」「教师公寓」标签，不把旧调研的这两项当 2D 图面事实；但官方**三维地图**明确标注了宿舍排西侧的独立「培训中心」（与图书馆侧学生活动中心是两栋），review 08 按 3D 地图补建。
- 重建模型、特写、5 张图集、页面；保留全校 C、Meshopt 压缩、光影 rig、单文件 ≤10 MB。
- 08 在重排版页面完成后走查。

## User Stories

1. As a viewer, I want the campus to match the official plan, so that the sandbox is credible.
2. As a viewer, I want the campus portrait north-up, so that the orientation matches reality.
3. As a viewer, I want the north gate at the fan plaza's northwest corner, with the crescent and round hall to the east/northeast.
4. As a viewer, I want the library directly south of the round hall.
5. As a viewer, I want the dorms only in the southeast, with U courtyards opening east.
6. As a viewer, I want the main canteen between dorm pairs U(3,4) and U(5,6).
7. As a viewer, I want the 11 courts north of the track.
8. As a viewer, I want the track and gym long north–south, the pool south of the gym, and the clinic south of the pool.
9. As a viewer, I want the teaching/admin/academic cluster east of the central plaza, with the admin southwest of teach_3.
10. As a viewer, I want the art building north of the training building and parking in the northwest.
11. As a viewer, I want the side gate and student activity center where the plan shows them.
12. As a viewer, I want the C detail, compressed GLB, and lighting preserved after the re-layout.
13. As a viewer, I want the 7 hotspots and 5 gallery images to match the new layout.
14. As a maintainer, I want the layout source, rotation and deltas documented.
15. As a reviewer, I want the new model checked against the official plan.
16. As a mobile user, I want the rebuilt page to remain usable.
17. As a viewer without WebGL, I want the fallback/gallery to keep working.
18. As a maintainer, I want the rebuild/harness to catch layout regressions.

## Implementation Decisions

### Base frame and coordinates

- Rotate the official plan to north-up; campus portrait ~300×480 m; map coordinates/roads/gates re-derived.
- All zoning coordinates, roads, trees, people, cars, hotspots, close-up cameras and page copy are re-mapped; not a local translation.
- The official plan is the source of truth; old research claims contradicted by it are corrected.

### Zones

- Entry: gate NW of fan; crescent east/south; round hall NE; library south of hall.
- Dorms: 3 U pairs + 2 bars in the southeast only; U connectors west, courtyards east; canteen between U(3,4) and U(5,6).
- Courts: 11 rectangles north of the track (4 basketball + 4 net + 2 small + 1 large).
- Sports: track/gym long N–S; pool south of gym; clinic south of pool; side gate and student activity center added.
- Teaching/admin/academic: shift east ~55–60 m; admin SW of teach_3; academic NE.
- Art/training: art north of training; training south; parking NW.
- Remove or mark inferred the old training-centre/teacher-apartment claims.

### Detail/compression/lighting

- Keep all-C detail, Meshopt compression, embedded decoder, lighting rig, 5 gallery images, 7 hotspots, page ≤10 MB.
- Rebuild gate/library/teach close-ups and gallery; update page copy/stats.
- 08 after the rebuilt page; 09/10 follow.

## Testing Decisions

- Harness: named parts/zone guards for the new layout; orientation/bounds; gate/courtyard/pool/court counts; no old wrong positions.
- Model lint/strict; GLB/compressed GLB; page 7 hotspots/5 images/≤10 MB/offline; desktop/mobile/no-WebGL.
- Visual: top/iso/close-ups against the official plan; 08 real browser for final.

## Out of Scope

- Exact survey/interiors/photoreal materials.
- Unverified facade details/gates/canteen/corridor elevation as facts.
- 08/09/10 acceptance (they follow).

## Further Notes

- Report: `research/gzwpc-campus-plan-corrections.md` (524 lines) with the label/position table and top 8 corrections.
- North-up reading copy: `research/gzwpc-photos/campus-plan-official-correct-north-up.jpg`.
- 8 dorms is the correct count; the arrangement was wrong.
- The old research’s “pool west of gym” is wrong; pool is south of gym.
- No 教师公寓 label on the 2D plan; the 2D plan also has no readable 培训中心 label, but the official 3D map labels a separate 6-storey 培训中心 west of the dorm row (review 08). Don’t treat the old placeholder as the same building.
