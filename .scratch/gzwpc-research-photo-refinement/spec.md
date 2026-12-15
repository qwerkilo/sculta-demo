# 基于研究照片的校园建模精修（第二轮收口）

Status: completed
Created: 2026-12-15
Tracker: local markdown
Feature slug: gzwpc-research-photo-refinement
Related: design doc `docs/modeling-research-refinement-design.md`, ADR 0006
Completion: all 10 tickets resolved/accepted (design doc and ADR 0006 accepted final); final acceptance recorded at 758 parts / 2262 instances, page 6.84 MiB, verify 160 PASS, browser-review 48 checks, rebuild --check MATCH. The later local-MCP/skills optimization round changed runtime, accessibility, build tooling, docs and research evidence only; no model geometry changes. Human walkthrough 08 remains `ready-for-human` and is not closed by automated checks.

## Problem Statement

用户指出 `research/` 下已有各栋建筑的照片和细节报告，但校园沙盘的体量与立面仍与真实建筑有明显差距。第一轮已经加入程序化贴图后处理、真实中文楼名、综合楼竖向分格与中央绿玻璃湾、教学楼五层外廊、图书馆密柱花架与灰橙端墙、宿舍细红带等改动，但仍有若干楼栋的体量特征、立面节奏和屋顶轮廓没有按照片收口；同时展示页因嵌入位图贴图产生本地 `blob:` URL，被旧验收规则误判为外部请求，`verify.py` 尚未全绿。

## Solution

在保持官方平面图楼位、朝向、相互距离和 300×480 m 竖版框架不变的前提下，按 `research/gzwpc-campus-detail.md` 的照片证据等级（`[V]`/`[I]`/`[?]`）完成第二轮建筑精修，并在现有验收与重建管线上收口：

- 继续用共享构件库和程序化位图贴图补齐剩余建筑体量特征与立面节奏，不裁切研究照片、不引入外部材质库。
- 保持 sculta 为唯一几何来源，位图贴图继续通过确定性的 GLB 后处理接入重建流水线。
- 更新 7 个热点坐标与页面文案以匹配新模型，保持 7 个地标语义与 5 张图集。
- 更新验收脚本，使 `blob:` 本地内存 URL 与真实外部网络请求区分开；补齐新几何断言；让完整回归、重建漂移检查和真实浏览器视觉复核全绿。
- 同步 `GLOSSARY.md`、ADR 0006 结果、设计文档、README 与需求设计文档中的统计、证据说明和已知限制。

## User Stories

1. As a viewer, I want the remaining campus buildings to match the research photos in massing while still matching the official plan, so that the sandbox reads as the real campus rather than a box model.
2. As a viewer, I want the training centre to show its orange vertical ribs, white horizontal-band half and central gold sign bay, so that it is distinguishable from the dorm row.
3. As a viewer, I want the dormitories to show slimmer red bands, deep external-corridor shadow lines and denser window bays, so that they match the 2023 aerial and 2010 facade photos.
4. As a viewer, I want the shixun building to read as a courtyard block with stacked open bridges and round cream columns, so that its distinctive U-shaped circulation is visible.
5. As a viewer, I want the art building to show its separate white annex and glazed truss bridge where the site allows, so that it is not a lone orange box.
6. As a viewer, I want the academic report hall and tiered classrooms to show stepped roof plates and longer facade rhythm within the plan footprint, so that the teaching cluster has the right weight.
7. As a viewer, I want the gymnasium to show a thinner knife-edge roof, denser exposed trusses, diagonal glass mullions, red-brown end walls and a projecting green-glass corner bay, so that it matches the 2026 video frame.
8. As a viewer, I want the round exhibition hall to read at roughly 10–12 m with a dark ribbon window under the cornice, so that its silhouette matches the aerial photo.
9. As a viewer, I want the library rooftop stair tower to read as an open white frame and its entry/sign composition to match the 2010 photo, so that the close-up is convincing.
10. As a viewer, I want the remaining sign locations such as the training centre and activity centre to use real CJK bitmap signage rather than abstract blocks, so that every landmark is readable.
11. As a viewer, I want the campus-wide white walls, tile, paving, roof, ground, water and paint patterns to remain visually consistent after the second pass, so that textures do not fight the architecture.
12. As a viewer, I want the side gate, plaza ring, student activity centre and canteen improvements limited to evidence-supported or restrained schematic changes, so that the model does not invent facts.
13. As a viewer, I want the teaching cluster close-up, gate close-up and library close-up to mirror every shared-kit change in the main scene, so that gallery images stay honest.
14. As a viewer, I want the 7 hotspots to still point at the gate, plaza, library, teaching cluster, dorms, gym/pool and track, so that navigation remains stable.
15. As a mobile viewer, I want the rebuilt page to keep a single column, readable text, 44 px controls and no horizontal scroll, so that the page works on phones.
16. As a viewer without WebGL, I want the fallback message and gallery to remain usable, so that the showcase does not break on unsupported browsers.
17. As a viewer, I want the page to stay a single offline file with zero external network requests, so that it opens by double-click without a server.
18. As a viewer, I want textures and signs to load from the embedded GLB, so that the page and standalone GLB look the same.
19. As a maintainer, I want the GLB texture post-processor to remain deterministic and integrated into the canonical rebuild, so that drift checks stay meaningful.
20. As a maintainer, I want the verification harness to allow local `blob:` URLs created by the GLTF loader while still failing on any real external request, so that the offline check reflects actual network behavior.
21. As a maintainer, I want model assertions updated for the new parts, heights, counts and textures, so that the harness catches regressions instead of failing on expected first-pass changes.
22. As a maintainer, I want all scenes that copy shared C-kit geometry updated together, so that the main scene and close-ups cannot drift.
23. As a maintainer, I want counts and sizes sourced from the shared showcase metadata rather than hardcoded in copy, so that future rebuilds stay coherent.
24. As a maintainer, I want `verify.py` and `rebuild.py --check` to pass together, so that the tracked artifacts truly match the source scenes and pipeline.
25. As a reviewer, I want a real-browser screenshot pass after the rebuild, so that WebGL textures, signs, lighting and layout are checked rather than only the geometry seam.
26. As a reviewer, I want the static sculta render limitation documented honestly, so that readers know gallery images show geometry and colour while bitmap textures appear in GLB/WebGL.
27. As a reviewer, I want evidence gaps such as the unphotographed admin facade, east/west gates, canteen exterior, corridor elevation and statue identity kept marked as inferred, so that the model does not overclaim.
28. As a reader of the project docs, I want the glossary, ADR 0006 outcome, design doc, README and requirements design updated with the final counts, file sizes and verification evidence.
29. As a reader of the issue tracker, I want this spec to be self-contained and the implementation boundaries explicit, so that an AFK agent can finish the work without re-interviewing the user.
30. As a maintainer, I want the first-pass changes preserved and improved rather than reverted, so that the work already invested in textures, signs, zonghelou and teaching galleries is retained.

## Implementation Decisions

### Layout and evidence rules

- Official plan remains the sole layout source: building positions, orientations and mutual distances stay fixed; refinements to building outline or proportions must stay inside each building's existing plan envelope.
- Scope covers building bodies plus the shared facade/corridor kit; landscape, sports surfaces, courts and props stay unchanged unless a building refinement forces a minor clearance fix.
- Year policy stays 2026/2025 current condition first, with 2010 photos used for form where newer evidence is missing.
- Every new detail follows evidence grades `[V]`, `[I]`, `[?]`: verified photo details can be modeled; inferred details stay restrained and documented; unverified elements stay schematic and are never promoted to facts.
- Do not use the older research claims that contradict the official plan (for example, enlarging teaching bars or other footprints until they collide with roads, neighbours or corridors).

### Remaining building refinements

- **Training centre:** keep its existing plan footprint; add the orange-red vertical rib half on one long face, keep the opposite half white with orange horizontal bands and paired square windows, and reserve a blank white sign pier with vertical gold signage and small square windows.
- **Dormitories:** keep the eight plan positions; preserve the narrowed red bands, add or strengthen readable external-corridor shadow lines and parapets on the courtyard/long faces, and increase window-bay density where it fits the existing bay rhythm.
- **Shixun building:** express the courtyard block and stacked bridges more clearly within the existing footprint; raise the bridge count toward the six-storey stacking visible in the photos if the courtyard envelope allows, and replace square bridge supports with round cream columns matching the research description.
- **Art building:** add the separate white annex and glazed truss bridge only if they fit inside the allocated site envelope without colliding with roads, trees or neighbours; otherwise deepen the existing facade rhythm and keep the annex documented as deferred spatial constraint. Add a projecting white circulation tower that rises above the roof.
- **Academic report hall and tiered classrooms:** improve stepped roof plates, louver/glass band rhythm and facade proportions within existing footprints; do not move the report hall or corridors.
- **Gymnasium:** thin the roof slab, fascia and truss members while keeping the same footprint and roof height band; increase exposed truss density and diagonal mullion emphasis on the lower glass zone; add red-brown end-wall panels and make the green-glass corner bay project rather than sit flush.
- **Round exhibition hall:** reduce the upper drum/dome stack toward the 10–12 m photo range without moving its centre; add a thin dark ribbon-window ring below the cornice.
- **Library:** replace the solid-looking rooftop stair tower with an open white frame; keep the denser pergola, muted terracotta end wall and dark bronze vertical sign from the first pass; keep the large glass slot and entrance composition prominent.
- **Canteen, activity centre, side gate, plaza ring:** limit changes to restrained evidence-supported corrections and geometry/ring consistency; keep unverified exterior forms schematic and avoid invented ornament.
- **First-pass features:** preserve the zonghelou vertical piers, red fin array, central green-glass bay with dark band, roof slogan signs, gate bilingual wall sign, gym sign and teaching five-storey galleries in the main scene and mirrored close-ups.

### Shared kit and textures

- Extend the shared parametric kit and procedural texture generator only where repeated facade elements justify it; keep material names stable so post-processing maps by material consistently.
- Continue using deterministic procedural patterns generated locally; every pattern and sign texture must rebuild byte-identically.
- Add CJK sign textures for remaining readable signs using the same transparent PNG + normalized panel UV mechanism; update the sign material registry in the post-processor and the corresponding scene panels together.
- Keep the GLB post-processing step inside the canonical rebuild before Meshopt compression; preserve node names, mesh count and material colour factors.
- Keep the texture budget practical: shared tiling patterns and small sign atlases; single-file offline page may exceed 10 MiB per ADR 0006, but should stay reasonably sized and must be re-measured.

### Page, hotspots and copy

- Update hotspot anchors and page copy where refined building positions or visible features require it; keep exactly 7 hotspots and 5 gallery images and preserve the `示意 · 非测绘` statement plus statue/pond caveats.
- Rebuild the viewer bundle if viewer source changes, and rebuild all tracked artifacts through the canonical rebuild command.
- Keep page counts and dimensions sourced from the shared showcase metadata; never hand-edit generated artifacts.

### Verification and documentation

- Update the offline-request page checks to treat `blob:` URLs as local/in-memory resources created by the embedded GLB texture loader while still rejecting any real external network request.
- Update model assertions for new parts/counts/heights/bbox changes and add guards for the new signature features (training centre ribs/sign bay, gym thinner roof/truss, round hall height/ribbon, library open tower, shixun bridge stack, art annex/tower if built).
- Keep `rebuild.py --check` byte-identical and run the full verification harness; run the real-browser visual check for WebGL textures/signs and layout.
- Update glossary, ADR 0006 outcome, design doc, README and requirements design with final counts, byte sizes, verification evidence, remaining evidence gaps and the static-render texture limitation.
- If useful, add a short deferred note for any research photo gap that blocked a change rather than silently guessing.

## Testing Decisions

- Good tests assert external behaviour and evidence contracts: geometry existence/relative placement/bounds at the model seam, rendered HTML/copy/hotspot/asset contracts at the page seam, deterministic rebuild output, and network/offline behaviour. They should not assert private helper implementation details or exact internal intermediate values that are free to vary.
- Preferred seam: the existing verification seam (model verification plus page smoke/rebuild drift checks) and the existing real-browser visual review. No new parallel test framework should be introduced; extend the current named checks instead.
- Model seam checks: validate refined component signatures and bounds rather than brittle exact part counts where possible; keep geometry names discoverable; ensure close-up scenes mirror shared kit; ensure new parts do not collide with roads, trees, lamps, cars or neighbouring zones.
- Texture seam checks: verify embedded textures/UV presence, deterministic byte output across rebuild, embedded GLB identity with the page payload, and sign material alpha/texture presence.
- Page seam checks: desktop 1440×900, mobile 390×844 touch, no-WebGL fallback; allow `blob:` local resources in offline request checks; keep 0 page errors, 7 hotspots, 5 gallery images, single-column mobile and accessible controls.
- Visual checks: compare rebuilt top/iso/close-up renders and a real-browser WebGL screenshot against research photos; verify no blank sign panels in WebGL, no missing textures, no z-fighting or clipping; static render outputs are expected to show geometry and solid colours only.
- Prior art: the existing named model guards (zone/layout/detail checks), page smoke checks for desktop/mobile/fallback, gallery regeneration check, artifact drift check, and real-browser walkthrough already used by this repo.

## Out of Scope

- Survey-grade dimensions, interiors, floor plans, structural calculations or exact window-by-window reconstruction.
- Inventing details for stated evidence gaps (admin facade, east/west gate form, canteen exterior, corridor elevation/openness, statue identity, rooftop dot purpose, precise storey heights).
- Cropping or redistributing research photos as textures, or downloading external material libraries.
- Replacing sculta as the modeling/evaluation/export engine or hand-editing generated artifacts.
- Landscape, sports-surface, court-layout and prop redesign except minor clearance corrections required by a building refinement.
- Adding new hotspots or gallery images; changing the 7 landmark semantics.
- Human-only walkthrough signoff if one is separately tracked; automated checks and agent-side visual evidence are still required.

## Further Notes

- Current working-tree baseline after first pass: 719 parts, 2201 instances, 6016 KB source GLB, 3074 KB compressed GLB, 6.54 MiB page, 13 embedded textures/368 UV primitives, `rebuild --check` MATCH. Full verification currently passes 124/126; the only two failures are the offline-request checks flagging local `blob:` URLs created for embedded GLB textures.
- First-pass changes are uncommitted in the working tree on `main`; this spec builds on them and does not revert them.
- There is no include in sculta: shared kit and geometry edits must be mirrored across the main scene and the gate/library/teaching close-ups.
- Static sculta renders and gallery images remain solid-colour geometry because the sculta renderer has no bitmap texturing; procedural `位图贴图` and CJK signs are visible in GLB/WebGL only. Document this limitation rather than implying gallery images show final textures.
- Background research gap inventory identified highest-return remaining candidates in order: shixun courtyard/bridges, training centre ribs/sign, gym roof/truss/end walls/corner bay, dorm corridor/bands/bays, round hall height/ribbon, library open tower; art annex and report hall changes are subject to official-plan footprint limits.
- Accepted durable decisions live in ADR 0006; glossary changes introduced in the grill update `沙盘` and define `证据等级`, `体量`, `立面节奏`, `共享构件库`, `位图贴图`.
- Proposed verification seams are the existing model/page/rebuild-drift harness and real-browser visual review; if the maintainer expects an additional seam, confirm before changing the harness structure.
