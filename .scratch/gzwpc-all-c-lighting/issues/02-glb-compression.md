# 02: GLB 压缩 + 单文件页面 ≤10 MB

**What to build:** 对全校 C 的 GLB 做可复现压缩（Draco/Meshopt/量化），把三个 decoder 资产内嵌进单文件页面；页面目标 7–8.5 MB、硬上限 10 MB；保持完全离线。保留未压缩场景源与压缩后的页面产物，`rebuild.py` 能重建两者。

**Blocked by:** 01: 全校 C 级细节：A 区 + 图书馆/圆厅

**Status:** resolved

- [ ] 压缩管线有固定命令与参数，文档可复现；压缩后 GLB 可被 three.js + 内嵌 decoder 在 `file://` 下加载。
- [ ] decoder 资产内嵌，不请求 CDN；页面无外部请求。
- [ ] 页面 ≤10 MB（目标 7–8.5 MB）；记录压缩前后 GLB/页面体积。
- [ ] 未压缩场景源保留；`rebuild.py` 重建 canonical 产物；`--check` 为 MATCH。
- [ ] 7 热点、5 图、桌面/手机/无 WebGL 不回归；harness 增加压缩/decoder 检查。

## Comments

- **Merged:** `ticket/allc-02-compression` (`8248c46f6aecfd15c8e8057aaab465dd5c4f627e`) → `integration/gzwpc-showcase-delivery` via merge commit `69c19afe6f13c4b0915ec1bdc22effe95d9d125f`; no conflicts (the ticket branch sat exactly on the then-current integration head `7dfdc9a`, and `--no-ff` kept the ticket commit and merge distinct).
- **Verified:** `python3 scripts/verify.py` in the main repo (`/mnt/sdcard/Download/sculta-demo`) → **PASS (92 checks)**, up from 86 at ticket 01; still 0 page errors, 0 console errors, 0 external requests.
  - model: parts=640, insts=1904, glb=4181 KB (4,281,824 bytes), bbox 420.0 × 32.4 × 320.0; lint exit 0 (0 errors, 2040 warnings); strict eval ok=True, 0 warnings.
  - compression: `gzwpc.compressed.glb` 1451 KB (1,485,336 bytes), extensions `EXT_meshopt_compression` + `KHR_mesh_quantization`, generator glTF-Transform v4.5.1, 2544 nodes / 393 meshes (scene graph preserved); 4.08 MiB → 1.42 MiB, 35% of source.
  - page: 4.29 MiB (4,493,675 bytes; limit 10 MiB, target 7–8.5 MB met), embedded GLB byte-identical to `gzwpc.compressed.glb`; meshopt decoder + inline wasm in the viewer bundle; 7 hotspots, 5 gallery images (1793×915 / 1621×1251 / 1793×955 / 1793×935 / 2000×1500), viewer ready; desktop / mobile 390×844 / no-WebGL all green, 49 page checks.
  - repo: `artifacts.unchanged` PASS (verification output stays in gitignored `.verify/`).
- **Compression pipeline (reproducible, documented in README and the script docstring):** `npx -y @gltf-transform/cli@4.5.1 meshopt gzwpc.glb gzwpc.compressed.glb --level high --quantize-position 16 --quantize-normal 12 --quantization-volume mesh`. Only the `meshopt` step runs (no join/instance/flatten/palette rewrites); `scripts/compress-glb.py` validates the required extensions and that node/mesh counts are unchanged. The uncompressed `gzwpc.glb` stays the scene source and is still verified by the model seam.
- **Decoder assets:** `three/examples/jsm/libs/meshopt_decoder.module.js` (wasm inlined) is bundled into `assets/campus-viewer.bundle.js`; `scripts/campus-viewer.js` calls `loader.setMeshoptDecoder(MeshoptDecoder)` before parsing the embedded base64 GLB. The page harness asserts both the decoder marker and the inline wasm, so `file://` loading needs no CDN or side-car fetch.
- **Rebuild parity:** `python3 scripts/rebuild.py --check` → **RESULT: MATCH (canonical rebuild is byte-identical to tracked artifacts)**. The rebuild now runs the compression stage between eval and the close-ups, records `glb_compressed_kb` in `scripts/showcase-meta.json`, and `build-showcase.py` embeds `gzwpc.compressed.glb` (1,451 KB) while still reporting the 4181 KB source size.
- **Page scope / handoff — ticket 03 (lighting):** not started, as instructed. The page and viewer are still the unmodified all-C materials/lighting from ticket 01; only compression/decoder plumbing changed. Ticket 03 should edit the viewer lighting and gallery light rig, then rerun `scripts/rebuild.py` so the compressed GLB, page and 5 images are regenerated in one pass; the decoder embedding comes along automatically.
- **Handoff — ticket 04 (page copy/QA):** the page still carries the old A+C prose — meta description “A 级全校立面/屋顶细节与 C 级教学组团近景” and footer “A 级全校 + C 教学切片” — deliberately untouched here; rewording and final QA remain ticket 04.
