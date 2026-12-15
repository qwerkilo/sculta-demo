# 09: Retro 机械性检查（测试标记 / GLB 单读 / 建筑净距）

**What to build:** 把这次复审里反复出现、且靠人工复审才抓到的机械性错误变成确定性检查，防止下一轮再犯。`/retro` 的候选 3；先于 delivery 09（人工走查修复）执行。

**Blocked by:** gzwpc-showcase-delivery/08-real-browser-walkthrough（等人工走查把已知遮挡/重叠也纳入白名单）

**Status:** ready-for-agent

- [ ] `artifacts.no_test_markers`：扫描 `assets/campus-viewer.bundle.js` 与构建页，禁止 `dataset.pos` / `dataset.test` / `userData.lighting` 等只服务测试的标记（07 已移除 `data-pos`；此检查防复发）。
- [ ] `artifacts.single_glb_reader`：`scripts/*.py` 中只有 `scripts/glb_json.py` 允许出现 GLB magic/chunk 解析（`GLB_MAGIC`、`0x46546C67`、chunk 循环）；其余模块必须调用共享读取（07 已让 `inspect_glb` 走 `read_glb_document`）。
- [ ] `model.building_clearance`：命名建筑体量的 AABB 净距/重叠检查；先暴露 08 记录的体育馆北檐口与培训中心南端约 2 m 隐藏重叠；对连廊/附属翼/雨棚等合法相接做白名单；09 修复或显式白名单。
- [ ] `tooling.sculta_pin`：`verify.py` 与 `rebuild.py` 的 `SCULTA` 必须钉死 `sculta-3d@0.4.6`（2026-12-15 实测未钉版本会拉到 0.4.7，GLB 字节与渲染改变导致 `rebuild.py --check` 21 个产物漂移）；CI 与本地使用同一版本。
- [ ] 07 已覆盖的 `page.index-pipeline`、热点锚点单一来源、`teach_closeup_layout` 去重不重做；新检查加入 `verify.py` 后保持 126+ PASS、`rebuild.py --check` MATCH。
- [ ] 页面/模型只在 09 修复重叠时重建；`index.html` 保持与展示页逐字节一致；08 人工走查状态不动。
