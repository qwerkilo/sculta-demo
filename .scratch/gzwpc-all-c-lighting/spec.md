# 全校 C 高模 + 压缩 GLB + 光影

Status: ready-for-agent
Created: 2026-12-13
Tracker: local markdown
Feature slug: gzwpc-all-c-lighting
Supersedes: gzwpc-hi-detail 的 A 全校 + C 切片精度范围；08/09/10 保留，08 顺延到本 spec 完成后。

## Problem Statement

当前页面是 A 全校 + C 教学切片：教学组团放大有细节，但宿舍、食堂、体育馆、艺术楼、实训楼、培训中心、校门、景观以及图书馆/圆形展厅仍是 A 级，放大后细节不足。用户要求所有模型都用高模版本，同时优化光影。全校 C 的未压缩页面约 11.2 MB，超过 10 MB 单文件预算，需要压缩 GLB 并保持离线。

## Solution

- 全校所有建筑与近景统一 C 级细节。
- GLB 用 Draco/Meshopt/量化压缩，viewer 内嵌 decoder，保持单文件离线，页面 ≤10 MB（目标 7–8.5 MB）。
- 优化 viewer 光影（柔和阴影、ACES、主/辅/半球光、接触阴影）与静态图光位。
- 重建模型、近景、5 张图集与页面；重跑 07 页面 QA；08 走查在最终页面进行。

## User Stories

1. As a viewer, I want every building to have C-level close-up detail, so that zooming anywhere is rewarding.
2. As a viewer, I want dorm roofs, canteen, gym, art, shixun, training centre and gates to have the same detail level as the teaching cluster.
3. As a viewer, I want the library and round hall upgraded from A to C detail.
4. As a viewer, I want the single-file page to stay under 10 MB after the upgrade.
5. As a viewer, I want the page to stay fully offline with no external requests.
6. As a viewer, I want the 3D viewer to load the compressed GLB with embedded decoders.
7. As a viewer, I want softer, more natural shadows and better tonal range in the viewer.
8. As a viewer, I want the gallery images to use a consistent, improved light setup.
9. As a mobile user, I want the all-C page to remain usable and not stutter.
10. As a viewer, I want the 7 hotspots and 5 gallery images to remain accurate.
11. As a viewer, I want the “示意 · 非测绘” and schematic/unverified notes to remain.
12. As a maintainer, I want the compression pipeline documented and reproducible.
13. As a maintainer, I want the all-C model and compressed page verified by the harness.
14. As a reviewer, I want before/after lighting evidence and page-size numbers.
15. As a reviewer, I want 08 to run on the final all-C page.
16. As a teacher, I want the whole campus to look credible at close range.
17. As a viewer without WebGL, I want the fallback and gallery to keep working.
18. As a maintainer, I want the decoder assets embedded offline, not fetched from a CDN.

## Implementation Decisions

### Model

- All buildings and close-ups at C detail; the existing C teaching cluster is the reference.
- Upgrade the A-rest buildings (dorms, canteens, gym, art, shixun, training, gates, landscape) and the A library/round hall to C.
- Keep the P0 massing, colour palette and positions; no new research claims.
- Rebuild the main model, gate/library/teach close-ups, gallery and page.

### Compression

- Compress the GLB with a reproducible pipeline (Draco, Meshopt, and/or quantization); document exact flags.
- Embed the required three.js decoder(s) in the single-file page; no CDN.
- Keep the uncompressed source scene and the compressed page artifact; `rebuild.py` must regenerate both.
- Page hard cap 10 MB; target 7–8.5 MB.

### Lighting

- Viewer: soft shadows (PCFSoft), ACES tone mapping, key/fill/hemisphere lights, contact shadow, tuned exposure; no test-only switches.
- Static renders/gallery: consistent light position/temperature with the viewer; update the 5 images.
- Mobile performance measured in 08; do not add postprocessing that risks the frame budget.

### Page and QA

- Single-file offline; 7 hotspots; 5 gallery images; desktop/mobile/no-WebGL checks.
- Re-run 07 QA after the page rebuild.
- 08 runs on the final page; 09/10 follow.

## Testing Decisions

- Harness: all-C named parts for every building/close-up; compressed GLB parses in three.js with the embedded decoder; page ≤10 MB; no external requests; 7 hotspots; 5 images; mobile/no-WebGL.
- Compression check: uncompressed and compressed artifacts both rebuildable; page size recorded.
- Lighting: before/after screenshots; no pixel-perfect assertions; 08 real-browser for final.
- Existing 79 checks stay green.

## Out of Scope

- Exact survey/interiors/photoreal materials.
- Research gaps (admin facade, east/west gates, canteen exterior, corridor elevation) as fact.
- Multi-file delivery; single-file offline remains.
- 08/09/10 human/final acceptance (they follow).

## Further Notes

- C campus estimate: 6.44 MB GLB → 11.2 MB page; compressed 3–4 MB → 7–8.5 MB page.
- Decoder assets add ~100–300 KB; page target has headroom.
- The 08 walkthrough is delayed again; the previous 08 checklist will be updated after the all-C page.
