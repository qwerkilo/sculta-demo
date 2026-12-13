# 02: A 级细节：宿舍/食堂/体育馆/艺术/实训/校门/景观

**What to build:** 把 A 级立面与屋顶细节铺到其余校园：宿舍屋顶的太阳能阵列、蓝色圆水塔、白色矩形花架与机房；食堂、体育馆、艺术楼、实训楼、培训中心、东/西校门的 A 级细节；景观与配景随高模调整。保持体量、配色与分区；重建模型、图集与页面。

**Blocked by:** 01: A 细节基础 + 图书馆 + 圆形展厅

**Status:** resolved

- [ ] 宿舍屋顶呈现太阳能阵列、蓝色圆水塔、白色矩形花架、机房；6 层白墙红横带不变。
- [ ] 食堂、体育馆、艺术楼、实训楼、培训中心的 A 级细节与调研照片一致；不虚构食堂外观等缺口。
- [ ] 东/西校门的 A 级细节与已知证据一致；不虚构门房/道闸/题字。
- [ ] 景观/配景不遮挡地标；树木、人物、车辆不悬空、不穿模。
- [ ] 新细节有命名部件；harness 先失败后通过；既有检查不削弱。
- [ ] 模型 lint/strict 通过；GLB/渲染/图集/页面重建；页面冒烟绿；≤10 MB。
- [ ] 近景/总览与调研照片对照，报告剩余不匹配。

## Comments

- **Merged:** `ticket/hd-02-a-rest` (`b912e63`) → `integration/gzwpc-showcase-delivery` via merge commit `da022d1642da5137e6f4f5dfdf01ddcd8213859a`; **no conflicts** — the ticket branched at the then-current integration head `a1e99a0` and integration had no commits since, so the merge was a clean `--no-ff` fast-forward-into-merge. Low-poly tickets 01–07 artifacts, high-detail ticket 01 and the high-detail spec/tickets are untouched; the C teaching cluster (`teach_*` block) has no diff and remains ticket 03.
- **Verified:** `python3 scripts/verify.py` in the main repo (`/mnt/sdcard/Download/sculta-demo`) → **PASS (69 checks)**, exit 0.
  - model: parts=**306**, insts=**834**, glb=**1822 KB** (1,865,456 bytes), 1140 nodes / 203 meshes, bbox 420.0 × 32.4 × 320.0; lint 0 errors, strict eval ok=True with 0 warnings; **286** required landmark parts.
  - `model.a_dorm` (new): 16 solar arrays (15.6 × 6.0 m, top 24.7), 6 rectangular pergolas (top 27.0), 3 machine rooms, 2.2 m blue tanks (top 26.3); 48 window frames + 48 panes; parapet top 24.6. 6-storey white walls / red bands and U+bar layout unchanged.
  - `model.a_canteen` (new): 40 inferred window frames + 40 panes; massing 24.0 × 28.0 m unchanged; canopy glass z 3.9; parapet top 10.6; exhaust hood top 13.1.
  - `model.a_gym` (new): massing 70 × 55 × 16 m unchanged; diagonal mullions + 60 m transoms; louver band z 14.0–16.5; eave outriggers to 20.4; roof ribs top 18.1.
  - `model.a_west` (new): art 44 × 26 m (glass strips z 2.0–18.5, parapet 24.8); shixun 30 × 22 m (slat louvres top 21.9, brick bands, cornice 23.3, roof pergola/AC, 11.4 m bridge pipe); training centre 20 × 18 m (sign/chars top 15.5, 45 windows, canopy/door/steps, parapet 24.1, roof tank 25.3).
  - `model.a_gates` (new): east beam 3.0 × 8.0 m, caps to 8.3; west beam 3.0 × 14.0 m, caps to 8.3; wall copings at 3.0; panel seams on both walls.
  - `model.a_landscape` (new): 8 plaza lamps + 19 road lamps + 11 stone bollards; grounded 38/38, clear of road lanes, heights in range.
  - page: **4.16 MiB (4,366,857 bytes; limit 10 MiB)**, 7 hotspots, 4 gallery images 1793×915 / 1621×1251 / 1793×1083 / 1793×935, viewer ready, **0 external requests, 0 page errors**; content stats 306/834/1822 KB match build/GLB. Tracked page is byte-identical to a fresh `scripts/build-showcase.py` build, so no rebuild was needed.
  - mobile 390×844: single column, no horizontal scroll (390/390), 25 visible controls all ≥44 px, 7/7 hotspots inside the stage; no-WebGL fallback message + gallery/lightbox still work; 0 unhandled errors.
- **A-rest detail:** `gzwpc.sculta` gains dorm facade windows + roof kit (solar arrays, blue round water tanks, white rectangular pergolas, machine rooms, parapets), canteen window rhythm/canopy/steps/parapets/exhaust hoods/roof AC, gym diagonal-mullion glass wall/transoms/louvre band/eave outrigger frames/roof ribs/corner glass, art glass strips + slot windows + parapet/coping + tower glazing + roof AC, shixun fine louvres/brick bands/cornice/roof pergola/AC/bridge pipes, training-centre sign + small-window grid + canopy/door/steps + parapet/coping + roof tank/AC, east/west gate pier/beam caps and wall panel seams, and plaza/road lamps + stone bollards. Geometry carries the detail, no textures. Harness extended with `verify_a_rest` and six new checks (63 → 69: model 16 → 22, page 43 → 46, artifact 1); no existing check weakened. README and page stats updated to 306/834/1822 KB and 4.16 MiB.
- **Caveats — inferred, not surveyed:** the canteen has no exterior close-up photo, so its window rhythm, canopy, parapets and roof equipment are inferred from the general plan/interior and massing (24 × 28 m) is unchanged; east/west gate form is unverified, so only pier/beam caps and wall panel seams were added — no gatehouse, boom barrier or lettering was invented.
- **Known gap — gate close-up (for ticket 04):** `gate.sculta` / `gate.glb` / `gate.png` and `assets/gallery/gate.webp` were **not** rebuilt in this ticket (unchanged since the low-poly `a1a579b`), so the committed north-gate close-up still shows the **old plain round hall** (cyl 5 × 7, four parts, no colonnade/dome/belts) instead of the A-level hall in the main scene. `verify.py` re-renders `gate.png` from `gate.sculta` into `.verify/` and only checks its parts, so the harness stays green, but gallery image 3 is stale. **Ticket 04 must rebuild the gate close-up and gallery `gate.webp` so all four original gallery images are accurate.** Not fixed in this merge by design.
- **Ticket 03:** not started.
