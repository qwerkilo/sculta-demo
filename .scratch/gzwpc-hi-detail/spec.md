# 高模校园展示：A 全校 + C 教学组团切片

Status: ready-for-agent
Created: 2026-12-13
Tracker: local markdown
Feature slug: gzwpc-hi-detail
Supersedes (showcase detail): gzwpc-showcase-delivery 的低模精度决定；该 spec 的 08–10 保留，08 顺延到本 spec 完成后。

## Problem Statement

当前展示页是低模彩色体块：从总览看分区清楚，但放大后看不到窗框、栏杆、连廊、屋顶设备等真实细节。用户还指出行政楼与教学楼之间应该有走道相连，而现有模型没有按真实连廊链建模。用户要求把低模升级为高模，并能在页面的放大视角里看到局部细节，同时保持单文件、离线、可在桌面和手机打开的交付形态。

## Solution

按 A 全校 + C 教学组团切片升级：

- 全校按 A 立面细节建模，保留现有体量、配色和分区。
- 行政楼 + 三栋教学楼 + 五段连廊 + 学术报告厅/阶梯课室按 C 近景高模建模，成为放大查看的重点。
- 按调研修正圆形展厅、图书馆、教学楼、宿舍屋顶等关键立面/屋顶。
- 重建 GLB、渲染、图集与单文件页面；目标页面 7–9 MB，硬上限 10 MB。
- 高模页完成后重跑页面 QA，再做 08 真实浏览器走查。

## User Stories

1. As a viewer, I want the campus model to show real facade detail when I zoom in, so that it feels like the actual campus rather than colored blocks.
2. As a viewer, I want window frames, mullions, sills and glass panes on the main buildings, so that close-up views have readable architecture.
3. As a viewer, I want the library to show orange spandrels, small top windows and a white roof pergola, so that it matches the real library.
4. As a viewer, I want the round exhibition hall to have a green dome, white colonnade, maroon/blue belts and a white cornice, so that the entrance landmark is recognizable.
5. As a viewer, I want the teaching buildings to show a red cornice band, red stairwell end walls and a red vertical school motto, so that the facade rhythm matches the campus.
6. As a viewer, I want the dorm roofs to show solar arrays, blue round water tanks, white pergolas and machine rooms, so that zooming into roofs is informative.
7. As a viewer, I want a covered corridor between the admin building and the teaching buildings, so that the real circulation is represented.
8. As a viewer, I want the five corridor segments from the official plan, so that the teaching cluster reads as a connected group.
9. As a viewer, I want the corridor to have white tile columns, stainless steel railings, terrazzo strips and a solid roof, so that the close-up matches the reference.
10. As a viewer, I want the admin/teaching cluster to be the highest-detail area, so that I can zoom in and study the local architecture.
11. As a viewer, I want the rest of the campus to keep A-level detail, so that the whole model is coherent and the page stays within budget.
12. As a viewer, I want the model to remain offline and single-file, so that I can open it without a server.
13. As a viewer, I want the page to stay at or below 10 MB, so that it remains practical to share.
14. As a mobile user, I want the high-detail page to load and rotate acceptably, so that the detail does not make the page unusable.
15. As a viewer, I want the 3D viewer to zoom into the C slice without losing context, so that I can inspect details.
16. As a viewer, I want the gallery to include a close-up of the corridor/teaching cluster, so that the detail is visible without manual navigation.
17. As a viewer, I want the seven existing hotspots to remain accurate after the rebuild, so that navigation still works.
18. As a viewer, I want the “示意 · 非测绘” and schematic/unverified notes to remain, so that the model is not mistaken for a survey.
19. As a maintainer, I want the research evidence and the A/C decision documented, so that the model changes are traceable.
20. As a maintainer, I want the model harness to assert the new named parts, corridor segments and page budget, so that regressions are caught.
21. As a reviewer, I want renders that show the A campus and the C close-up, so that I can verify the detail level.
22. As a reviewer, I want the 08 walkthrough to run on the high-detail page, so that the final acceptance reflects the delivered model.
23. As a teacher, I want the corridor and teaching cluster to reflect the real plan, so that the sandbox is credible for orientation.
24. As a viewer without WebGL, I want the fallback and gallery to keep working, so that the page is still useful.

## Implementation Decisions

### Detail levels

- A level: current massing + window frames/mullions/sills, band details, entrance canopies, roof railings/equipment, facade depth; target ~2× current block detail.
- C level: A + columns/arcade, exterior stairs, balconies, covered corridors with columns/roof, AC/pipes/roof plant, door frames, lamps, handrails, louvers, glass panes; target ~8–10× current block detail.
- Keep the low-poly colour palette and massing; increase geometric detail, not photoreal materials.
- C slice scope: admin building + teaching blocks 1/2/3 + the five corridor segments (admin→teach_3 L-shaped; teach_3→teach_2; teach_3→lecture hall; teach_1→tiered classroom; teach_2→teach_1) + academic lecture hall/tiered classroom. The exact corridor endpoints and form follow the research report.
- Corridor form: single-storey open covered corridor, 5 m wide, 3.4 m clear height, 4.5 m column spacing, white tile square columns, stainless steel railings, terrazzo floor with double dark strips, solid roof. The two-storey glass truss bridge is a documented alternative, not the default.
- The round hall, library, teaching facade and dorm roofs follow the research corrections; do not merely add windows to the old shapes.
- Research gaps (admin facade, east/west gates, canteen exterior, corridor elevation) stay marked; no invented detail.

### Research and evidence

- `research/gzwpc-campus-detail.md` and the 14 new photos are the source of truth for this feature.
- The official site plan shows the five corridor segments; the corridor chain is at the teaching buildings' south end, east side; the admin connects at teach_3's north end.
- The satellite shows a continuous white roof band (5–7 m), consistent with a solid corridor roof; exact elevation/openness remains unconfirmed.
- The model marks inferred/schematic elements.

### Page and budget

- Single-file, fully offline page; keep the existing three.js viewer and embedded GLB/gallery approach.
- Target 7–9 MB; hard limit 10 MB. Prefer compressing non-C areas before reducing C detail.
- Add a gallery close-up of the teaching cluster/corridor; keep the existing four images and seven hotspots accurate.
- Re-run the 07 page QA (desktop/mobile/no-WebGL) after the rebuild.
- 08 walkthrough happens after this feature; the old low-poly page is not the acceptance target.

### Build and verification

- Reuse the ticket 01 harness; extend required named parts for A details, the C slice, the five corridors and the round hall/library/dorm roof corrections.
- Harness guards: corridor segment presence/endpoints; C-slice part count; page size; no external requests; hotspot/gallery counts; mobile layout.
- Render A-level overview/top, C close-ups and the corridor; inspect against the research photos and plan.
- Keep the existing 62 checks green; add the new checks via TDD.

## Testing Decisions

- Tests assert observable model/page behavior: named parts, corridor endpoints, page size, hotspots, gallery, mobile layout, no external requests, fallback.
- The model seam uses sculta lint/strict eval plus the harness's named-part and geometry guards.
- The page seam uses the existing Playwright `file://` smoke plus mobile/no-WebGL checks.
- Visual checks use the A/C renders and the research photos; headless 3D pixels are not asserted.
- 08 remains a human real-browser walkthrough; the model harness cannot validate default camera, hotspot alignment or frame rate.

## Out of Scope

- C detail across the entire campus: measured at ~11.2 MB page, over the 10 MB budget.
- Exact survey/measured drawings; interiors; photoreal materials.
- Rebuilding the research gaps (admin facade, east/west gates, canteen exterior, corridor elevation) as fact; they remain schematic/unverified.
- Changing the single-file/offline delivery decision.
- The old low-poly page as the 08 acceptance target.
- Research reference photo redistribution.

## Further Notes

- Prototype measurements: A 289 KB slice/2.93 MB campus; B 483 KB/4.58 MB; C 747 KB/6.44 MB; A campus + C teaching slice target ≈7–9 MB.
- The C slice is larger than the prototype (three teaching blocks, admin, five corridors, lecture hall/tiered classroom); monitor the page size and compress non-C areas first.
- The research report has the five corridor segments, corridor construction details, round hall/library/teaching/dorm corrections, and the evidence gaps.
- The existing integration branch keeps 01–07; ticket 08 is blocked by this feature's final ticket; 09/10 follow.
