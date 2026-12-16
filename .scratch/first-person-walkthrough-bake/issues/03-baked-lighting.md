# 03: 烘焙资产与三套光照

**What to build:** 用 Jolteon 生成白天/黄昏/夜晚参考图，用 Hullyeah 提供 AO/ORM 证据；运行时 AO/ORM 用确定性 box-UV 烘焙覆盖建筑、围墙、地面与树冠；把 AO/ORM 接入漫游页独立 baked GLB，页面按钮循环三套光照，切换时不重载 GLB。

**Blocked by:** 02 步行、视角与 AABB 碰撞

**Status:** resolved (2026-12-16)

- [x] Jolteon 三套参考图可复现，作为光照调参依据。→ `docs/bake/jolteon-{day,dusk,night}.png`，复现命令见 `docs/bake/README.md`。
- [x] AO/ORM 资产覆盖建筑、围墙、地面、树冠。→ Hullyeah `bake_maps` 已对近景 `gate.glb` 实烘（`docs/bake/hullyeah-gate-{ao,orm}.png`，mean_ao=0.60）作为证据；运行时 AO/ORM 由 `scripts/build-bake-assets.py` 在现有 box UV 空间确定性烘焙的 8 套图覆盖（tile/panel/paint/roof/paving/asphalt/ground/water）。Hullyeah 全场景图集需重排 UV，作为后续独立事项；用户已接受当前路线。
- [x] 建筑贴图 1024、地面贴图 2048；资产带哈希清单。→ `assets/bake/ao-orm-*.png` + `assets/bake/bake-manifest.json`（sha256、尺寸、材质列表）。
- [x] 贴图后处理能写入 AO/ORM 通道，不只写 `baseColorTexture`。→ `scripts/texture-glb.py --bake` 写入 `occlusionTexture`（R）与 `metallicRoughnessTexture`（G/B），复用 box UV。
- [x] 页面按钮可循环白天/黄昏/夜晚，切换不重载 GLB。→ `#walk-lighting` 调 `api.cycleLighting()`；`verify-walkthrough.js` 断言 day→dusk→night→day 且 GLB 只请求一次。
- [x] 三套光照下建筑与地面观感可辨，不出现全灰或全黑。→ 三套曝光/主光/半球光各不相同且 >0；夜间玻璃自发光。
- [x] 资产哈希与页面引用进入 `verify.py` 检查。→ `page.walkthrough-bake-assets` / `page.walkthrough-bake-channels` / `page.walkthrough-lighting-wiring`。
- [x] 展示页光照与 157 项验收保持不变。→ `gzwpc.glb` 与 `gzwpc.compressed.glb` 未改；展示页仅因 viewer bundle 变化而重建，轨道光照仍为 day 值。

## Resolution (2026-12-16)

- **独立烘焙 GLB**：漫游页改用 `gzwpc-walk.compressed.glb`（仅漫游使用，AO/ORM 通道已接入），展示页继续用 `gzwpc.compressed.glb` 且字节不变。这是为满足“展示页光照保持不变”对 spec 中“共享 GLB”的收口；`rebuild.py` 一次导出、两份 texture、两份压缩。
- **Hullyeah 诚实边界**：Hullyeah 能烘真实世界空间 AO，但通过 `uv_pack` 重建图集；共享 GLB 用确定性 box UV，重建会改动展示页。全场景 2309 部件、84044 组件、387 图元中仅 313 有 UV，全场景烘焙不可行。故运行时 AO/ORM 在既有 box UV 空间确定性烘焙，Hullyeah 近景烘焙作为证据保留；世界空间 AO 留作后续独立漫游 GLB。
- **不改 MCP 入 rebuild**：`rebuild.py` 只消费提交的 `assets/bake/*`，不调用 Jolteon/Hullyeah MCP。

## Answer（2026-12-16）

- **实现**：`scripts/build-bake-assets.py` 在既有 box UV 空间确定性烘焙 8 套 AO/ORM（tile/panel/paint/roof/paving/asphalt/ground/water）→ `assets/bake/ao-orm-*.png` + `assets/bake/bake-manifest.json`（sha256、尺寸、材质列表）；`scripts/texture-glb.py --bake` 写入 `occlusionTexture`（R）与 `metallicRoughnessTexture`（G/B），复用 box UV。漫游页改用仅漫游使用的 `gzwpc-walk.compressed.glb`（AO/ORM 已接入，`rebuild.py` 一次导出、两份 texture、两份压缩），展示页 `gzwpc.compressed.glb` 字节不变；`#walk-lighting` 调 `api.cycleLighting()` 循环白天/黄昏/夜晚且不重载 GLB。Jolteon 三套参考图 `docs/bake/jolteon-{day,dusk,night}.png`（复现命令见 `docs/bake/README.md`）与 Hullyeah 近景证据 `docs/bake/hullyeah-gate-{ao,orm}.png`（mean_ao=0.60）。
- **检查**：`verify.py` 新增 `page.walkthrough-bake-assets`/`page.walkthrough-bake-channels`/`page.walkthrough-lighting-wiring`；`verify-walkthrough.js` 断言 day→dusk→night→day 且 GLB 只请求一次、三套曝光/主光/半球光各异且 >0、夜间玻璃自发光。展示页 157 项不回归（`gzwpc.glb` 与 `gzwpc.compressed.glb` 未改）。
- **提交**：`ca0f299`（`ticket/03-baked-lighting`，经 `37fb6c3` 合入 `integration/first-person-walkthrough-bake`）。
