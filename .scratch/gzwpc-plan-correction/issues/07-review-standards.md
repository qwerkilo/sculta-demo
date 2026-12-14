# 07: 复审标准修正（plan-correction）

**What to build:** 修掉 `/code-review`（`ef19946...a68c097`）Standards 轴的全部硬违约与高价值判断项。不改布局（报告厅东南由 06 负责），不扩大范围到活动中心简化体量。

**Blocked by:** 06: 学术报告厅移至第三教学楼东南

**Status:** ready-for-agent

- [ ] 硬违约：`inspect_glb` 改用 `scripts/glb_json.py` 的共享读取（删除重复 magic/chunk 解析）；删除 `campus-viewer.js` 的 `data-pos` 测试专用标记并调整 `verify-page.js` 断言（保留真实点击/在框内/地标检查）；`build-showcase.py --index` 只在 `--out` 为默认值或显式给 `--index` 时写 `index.html`，`--out /tmp/x` 不得重写 tracked 文件；`verify-page.js` 用法示例改用当前统计/占位符，不再写 640/1904/1451/4181。
- [ ] 判断项：热点锚点三处（viewer/verify/verify-page）改为单一来源或一致性断言；页面测试的中文字符串去重；`teach_closeup_layout` 与 `verify_layout` 的去重；`verify_c_slice` 的 `total_1` 收紧到有意义的范围并注释（当前 12–55 m 过宽）；`page.index-pipeline` 改为真正检查输出而非 grep 源码；`page.copy-layout` 只检查可见文本（`body.innerText`），不让内嵌脚本满足断言；`verify_east_axis` 文档串更新并补/恢复东门与宿舍/食堂间隙守卫；`training_*` 局部命名/注释彻底改为 `activity_*`（或明确它们属于哪栋）；README 01/02 的“当前页面仍是旧版”改为完成时；`requirements-design.md` 重复的连廊 caveat 合并；`_union_rect` 空集合改为报告 FAIL 而不是崩溃。
- [ ] 不改模型、不重出 GLB/渲染/页面（除必要测试修正）；若必须重建页面，`index.html` 保持逐字节一致。
- [ ] `python3 scripts/verify.py` PASS、`python3 scripts/rebuild.py --check` MATCH；08 仍 ready-for-human。
