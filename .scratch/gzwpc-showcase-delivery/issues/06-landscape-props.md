# 06: 景观 + 雕塑 + 配景

**What to build:** 在建筑分区定稿后补齐校园气氛：更密的树木/棕榈、白色半身像（标注待核实）、吹笛女铜像、黑石水景牌坊、适量人物与车辆、标题牌与指北针；保持低模彩色风格与渲染性能。同步重建图集与展示页。

**Blocked by:** 02: 入口 + 图书馆 + 培训中心细节；03: 教学/行政 + 艺术/实训 + 西门细节；04: 宿舍 + 食堂 + 东门细节；05: 体育区细节

**Status:** resolved

- [ ] 树木/棕榈密度接近「树比楼多」的观感，但不遮挡主要地标；入口、图书馆、宿舍、运动区各有可辨的绿化层次。
- [ ] 半身像明确标注为待核实/简化；铜像与水景牌坊不虚构未证实细节。
- [ ] 人物/车辆数量适中，不引入明显穿模或悬空。
- [ ] 模型 lint/strict 通过；图集与页面重建；页面冒烟绿；无外部请求；体积 ≤ 10 MB；旋转性能无明显下降。

## Comments

- **Merged:** `ticket/06-landscape-props` (`cd74accb2c7542dbb17f037bb301921a71bc750c`) → `integration/gzwpc-showcase-delivery` via merge commit `f123ac69bb5bb60cf431df9ffc35f0ce5e629f1c`; no conflicts (ticket branched at the then-current integration head `a82c28e`).
- **Verified:** `python3 scripts/verify.py` in the main repo (`/mnt/sdcard/Download/sculta-demo`) → **PASS (32 checks)**, including `model.greenery`, `model.props`, `model.landscape` and `model.title_compass`.
  - model: parts=229, insts=300, glb=816 KB (836,068 bytes; verify/README/page use KiB), bbox 420.0 × 32.4 × 320.0; lint exit 0 (0 errors, 666 warnings), strict eval ok=True (0 warnings); 192 required landmark parts present.
  - greenery: 97 trees (round/pine/courtyard) + 18 palms, 115/115 grounded, clear of roads/plaza/sports flats; new layers include the entrance green edge (`entry_hedge_e`, palms at the gate/library), the south boundary hedge/tree belt, dorm/canteen perimeter planting and sports-zone edge trees.
  - props: 30 people + 12 cars, all grounded; the ISO/top renders show them as small, plausible dots with no visible floating or clipping.
  - landscape: bust 0.5–2.9 m at (62.0,112.0); flute statue 0.5–2.5 m at (66.0,48.0); pond top 0.8 m at (35.0,80.0); paifang top 4.0 m with all three portals in the pond. Title text 41.4 m wide; compass 14.0 m (N glyph 2.8 m), on the base.
  - close-ups unchanged: gate 36 parts / 71 insts, bbox 110.0 × 31.9 × 83.2, 1200×1200, 206 KB; library 30 parts / 10 insts, bbox 150.0 × 29.5 × 100.0, 1200×1200, 189 KB.
  - page: 2.80 MiB (2,933,456 bytes; limit 10 MiB), 7 hotspots, 4 gallery images 1793×915 / 1621×1251 / 1793×1083 / 1793×935, viewer ready, 13 page checks, 0 page errors, 0 console errors, 0 external requests.
  - repo: tracked artifacts untouched by verification (output in gitignored `.verify/`).
- **Copy check:** the page “关于” panel and known-limitations note, plus README, state that the white bust is a low-poly schematic whose identity (third-party caption: 宋庆龄) and location are unverified, and that the flute statue / water-feature paifang locations (and pond shape) are schematic. Page stats and README both read 229 named parts / 300 instances / 816 KB; README says the page is ~2.8 MB, matching the 2.80 MiB build.
- **Gallery/page freshness:** `python3 scripts/prepare-images.py && python3 scripts/build-showcase.py` regenerated `assets/gallery/*.webp` and a page byte-identical to the committed `gzwpc-showcase.html` (`git status` stayed clean); the embedded overview/top images match the ticket's updated renders, and the gate/library gallery images and close-ups are unchanged.
- **Honest notes / performance:** no quantitative FPS benchmark was run (headless SwiftShader cannot represent desktop rotation); the GLB grew 743,744 → 836,068 bytes (+12.4%) and the page 2.63 → 2.80 MiB (+6.2%), while page load/interaction smoke remains green. The bust is a simplified bust-on-plinth, not a portrait likeness; the flute figure is a blocky seated silhouette; the paifang is three black portal frames in a shallow pond, not a surveyed reconstruction. No other zone's geometry or the ticket 01–05 harness was altered.
