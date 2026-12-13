# 校园沙盘展示页交付 v1

Status: ready-for-agent
Created: 2026-12-13
Tracker: local markdown
Feature slug: gzwpc-showcase-delivery

## Problem Statement

我手里已经有一座按学校官方总平面图修正过 P0 的校园沙盘，以及一个单文件、离线的展示页初版。但 P1/P2 的建筑与配景细节还没补齐，3D 页面也还没在真实浏览器里走过查；我需要一个能直接发给学校师生、双击打开、内容准确、在桌面和手机上都能看的最终交付。现在的沙盘能认出「这是女院」，但还没到可以放心拿出去展示的完成度。

## Solution

以 `research/gzwpc-campus.md` 的调研结论和参考图为准，补齐 P1/P2 的模型细节（艺术楼、实训楼、培训中心、食堂、东/西校门、雕塑与水景、树木密度、球场细节等），保持低模彩色风格与单文件离线交付形态；重建主模型、北门/图书馆特写、图集与展示页；用两处验收缝自动验证模型与页面，再在桌面和手机真实浏览器各走查一次，修掉观察到的视觉问题，达到已定的验收标准。

## User Stories

1. As a school teacher or student, I want to open a single HTML file offline, so that I can view the campus sandbox without installing anything.
2. As a viewer, I want to rotate and zoom the model with mouse or touch, so that I can explore the campus from any angle.
3. As a viewer, I want the default camera to face the north gate, so that the entrance is immediately recognizable.
4. As a viewer, I want the north gate to show the white name wall, red lettering, and colored steel tower, so that it matches the real campus.
5. As a viewer, I want to click seven hotspots for the main landmarks, so that I can learn the campus layout.
6. As a viewer, I want the dorm hotspot to list the eight dorm names, so that I can find my own dorm.
7. As a viewer, I want a legend of all landmarks, so that I can jump between them without hunting on the model.
8. As a viewer, I want to reset the view to the north gate, so that I do not get lost after rotating.
9. As a viewer, I want to hide hotspots, so that I can see the model cleanly.
10. As a viewer, I want a four-image gallery with a lightbox, so that I can see fixed-angle details.
11. As a viewer, I want the gallery to cover the overall campus, the top view, the gate, and the library, so that I get both overview and detail.
12. As a viewer, I want a prominent "示意 / 非测绘" notice, so that I do not mistake the sandbox for a survey.
13. As a school reader, I want the page in Chinese with the school name and campus name, so that it feels familiar.
14. As a mobile user, I want a single-column layout with readable text and touch-friendly hotspots, so that I can use the page on a phone.
15. As a desktop user, I want a wide layout with a large viewer and gallery, so that I can see the model clearly.
16. As a viewer without WebGL, I want a clear fallback message and the gallery to remain usable, so that the page is still useful.
17. As a viewer, I want the page to load quickly and rotate smoothly, so that it does not feel broken.
18. As a teacher, I want the project info and rebuild commands on the page, so that I can explain how the sandbox was made.
19. As a builder, I want the P1/P2 details grounded in the research report, so that the model is more accurate and identifiable.
20. As a builder, I want the art building, training building, training centre, canteens, gates, sculptures, water feature, trees, and courts refined, so that the campus reads as the real place.
21. As a builder, I want the gate and library close-up scenes to stay in sync with the main model, so that the gallery does not drift.
22. As a builder, I want a one-command rebuild of the model, close-ups, gallery, and page, so that updates are repeatable.
23. As a builder, I want model lint and strict evaluation to fail on broken geometry, so that I do not ship invalid meshes.
24. As a builder, I want the page smoke test to run on the built artifact, so that I test what users actually open.
25. As a builder, I want the smoke test to assert no external requests, so that the offline promise holds.
26. As a builder, I want the smoke test to assert seven hotspots and four gallery images, so that content cannot silently disappear in a rebuild.
27. As a builder, I want the page size checked against the 10 MB budget, so that the single-file limit holds.
28. As a reviewer, I want a desktop and mobile real-device walkthrough, so that I can accept the page with confidence.
29. As a reviewer, I want the model checked against the official campus plan and research photos, so that major layout errors are caught.
30. As a maintainer, I want the README, requirements doc, ADRs, and research references updated, so that the next person can rebuild and understand the deliverable.
31. As a maintainer, I want the pre-P0 model versions archived, so that I can compare old and new layouts.
32. As a viewer, I want tightly cropped, high-resolution gallery images, so that the details are visible without huge empty margins.
33. As a viewer, I want the page to work from a local `file://` URL, so that I can double-click it from the Downloads folder.

## Implementation Decisions

### Model

- Keep the P0 corrections already made: north gate on 市莲路; fan plaza → curved comprehensive building + round hall; library southeast of the entrance; 5-storey library; 3 U-shaped dorm pairs + 2 bar buildings on the east/southeast; gym/pool/sports area in the south/southwest; art/training/parking on the west; teaching in the centre.
- Keep the low-poly colour style and flat roofs (gym excepted), per ADR-0001 and ADR-0002.
- P1/P2 detail pass, driven by the research report:
  - Art building: orange/terracotta façade with white vertical window strips.
  - Practical-training building: red-brick end walls, white horizontal louver façade, white bridge across the courtyard.
  - Training centre: white walls with orange vertical ribs.
  - Canteens: L-shaped main canteen plus the independent third canteen; add a simple entrance canopy and roof equipment.
  - East and west gates: simplified white piers, beam, and wall; no invented detail beyond the plan.
  - Library: keep the orange end wall, red bands, glass slot, roof trellis, and vertical sign blocks; refine only if a better reference is found.
  - Gym: improve the wave-like eave silhouette and truss reading; keep the glass curtain wall, red base, and large cantilever.
  - Dorm roofs: keep solar panels, water tanks, and white arches; add a few more arches/roof objects where the aerial reference supports them.
  - Grounds: add the white bust (marked as unverified in the research), the flute statue, the black-stone water feature, denser trees/palms, court lines, and the blue fitness area.
  - Roads/paths: keep the ring road and branches; add only what improves legibility.
- The model must remain parameterised in the campus scene source and exportable as a single scene; named parts remain the contract for tests and gallery.
- Gate and library close-up scenes are separate scenes derived from the same design vocabulary; they must be rebuilt whenever the main model changes those landmarks.

### Showcase page

- Keep the single-file, fully offline deliverable: embedded GLB, bundled viewer, embedded WebP gallery images, no external requests.
- Viewer: three.js + GLTFLoader + OrbitControls, bundled into the page; default camera from the north gate; drag/zoom/touch; reset view; hide/show hotspots.
- Hotspots: seven HTML buttons projected from glTF coordinates; clicking selects the landmark panel; the legend and hotspots stay in sync; the dorm panel lists the eight dorm names.
- Gallery: four tightly cropped images — overall, top, gate close-up, library close-up — with a lightbox.
- Content: Chinese-primary; warm light theme; prominent "示意 · 非测绘" notice; campus/model facts; rebuild commands; credits.
- Responsive: desktop two-column/wide layout, mobile single column, touch targets at least 44 px, readable type.
- Failure behaviour: if WebGL is unavailable or the viewer fails to initialise, show a clear message and keep the gallery usable.
- Size budget: the built page must stay at or below 10 MB.

### Build and verification

- Add one verification entry point that runs both seams: model CLI checks and the built-page smoke test.
- The model seam uses the sculta CLI: scene lint plus strict scene evaluation, then renders for visual comparison.
- The page seam uses Playwright against the built single-file artifact opened through `file://`; it asserts observable behaviour, not internal implementation.
- Build steps remain repeatable: model export/renders → close-up renders → gallery image preparation → single-file page assembly.
- The viewer source lives with the project; the bundled viewer artifact is generated from it. Build dependencies may live outside the repo because the model volume cannot execute binaries.

### Documentation

- Update the README’s artifact table, rebuild commands, and known limitations.
- Keep the requirements design doc’s implementation-status section current; note that the “show first, then model” order was superseded by the research-driven P0-first order.
- Keep the original design doc annotated as historical where it conflicts with the corrected layout.
- Keep the research report and reference photos as the source of truth for P1/P2; do not redistribute the reference photos with the page.

## Testing Decisions

A good test here checks what a user or maintainer can observe: the model builds without invalid geometry and contains the expected landmarks; the built page opens offline, has the expected hotspots and images, and its visible interactions work. It should not lock down internal mesh construction details, helper names, or transient styling.

### Model seam

- Run scene lint and strict scene evaluation through the sculta CLI; require exit code 0 and no errors.
- Assert the scene exports with the expected named-part/instance contract and a sane bounding box (the campus occupies the expected footprint; no runaway part).
- Render the top view and at least one 3/4 or elevation view for visual comparison against the official campus plan and the research photos.
- Render the gate and library close-ups; confirm they match the main model’s gate/library decisions.
- Prior art: the P0 build already used the same CLI checks and renders; the new work codifies them.

### Page seam

- Build the single-file page, then open it through `file://` with Playwright.
- Assert: no page errors; seven hotspot buttons; four gallery images with non-zero natural dimensions; hotspot click updates the landmark panel; legend click updates the panel; lightbox opens/closes; hotspot toggle works; reset action works.
- Assert: no external network requests; the file size is at or below 10 MB.
- A real desktop-browser and real mobile-browser walkthrough remains human work: rotate the model, check the default north-gate view, check hotspot positions, and check that the model reads correctly. The headless Chromium/SwiftShader environment loses the WebGL context during rendering, so it is not a valid 3D visual test.
- Prior art: the v1 build already exercised these behaviours ad hoc; the new test codifies them against the built artifact.

### Verification entry point

- One command runs the model checks and the page smoke test, so a rebuild cannot silently break either side.
- The command reports the built page size and the model’s part/instance counts.

## Out of Scope

- Exact surveying, real dimensions, or a measured campus plan; the sandbox remains schematic.
- Chinese text inside the 3D model (text3d supports ASCII only); Chinese appears in the page, README, and docs.
- Public hosting, a live URL, analytics, or a server-backed page.
- Video, animation, or a guided camera tour.
- Replacing the three.js viewer with `model-viewer`.
- Revisiting the already-completed P0 layout corrections, the low-poly style decision, or the offline single-file decision.
- Redistributing the research reference photos; they remain internal modelling references.
- Rewriting the original design doc’s historical locked decisions.

## Further Notes

- The research report lists the remaining evidence gaps: a high-resolution library front elevation, canteen exterior, east/west gate photos, and first-hand confirmation of the Song Qingling statue. Do not invent detail for these; mark them as simplified or unverified.
- The main model currently has 128 named parts and 180 instances; the GLB is about 545 KB; the single-file page is about 2.25 MB. These numbers may move slightly during P1/P2, but the 10 MB page budget and the named-landmark contract should hold.
- The page’s overall gallery image is a south-side view (sports side); the gate close-up and the viewer provide the north-gate view. Keep captions honest about the viewpoint.
- Acceptance follows the previously agreed standard: offline open, content complete, desktop/mobile layouts intact, first screen ≤ 3 s, rotation ≥ 30 fps on the test devices, and a real desktop + phone walkthrough.
- Relevant decisions: ADR-0001 (keep low-poly colour style) and ADR-0002 (offline single-file showcase). The requirements doc records the full requirement set.
