# ADR 0007: 移除官方平面图未确认的体量

Status: accepted (final, 2026-12-16)
Date: 2026-12-16
Supersedes: 涉及行政楼、学生活动中心、培训中心、第三食堂与全部连廊的建模/文案描述（ADR 0003–0006 中的对应段落仅作为历史记录，不再描述当前模型）

## Context

第二轮研究照片精修在官方总平面图与官方三维地图之外，仍保留了若干无可靠图面或照片依据的体量：行政楼（`admin`，34×14 m 与教学组团西南的 L 形连廊）、图书馆侧学生活动中心（`activity_center`）、宿舍排西侧培训中心（`training_center`）、第三食堂（`canteen3`），以及全部连廊（`cor_1a`/`cor_1b`/`cor_1_platform` 与 2–5 号段 `cor_2`…`cor_5`）。这些体量在早期官方图校正与三维地图解读中被加入，随后又被页面文案、验证守卫、图集标注和两张中文标识（`sign_activity_vertical`、`sign_training_vertical`）当成既有建筑固化下来。

用户复核当前沙盘后要求移除这些没有图面/照片确认的建筑，而不是继续在它们上面增加细节。教学区保留三栋约 33° 斜置的教学楼与东南侧学术报告厅/阶梯课室；行政楼、图书馆侧活动中心、培训中心、第三食堂与全部连廊不再保留。

## Decision

- 从 `gzwpc.sculta` 与 `teach-closeup.sculta` 删除以下体量及其全部构件、实例与材质：`admin*`、`activity_center*`、`training_center*`、`canteen3*`、`cor_1a*`、`cor_1b*`、`cor_1_platform*` 以及 `cor_2*`–`cor_5*`。
- 删除 `sign_activity_vertical`、`sign_training_vertical` 两个中文标识材质及其预烘焙 PNG；主场景保留 5 个标识（北门、综合楼左右、体育馆、图书馆）与 8 类平铺纹理。
- 保留教学区三栋教学楼、学术报告厅与阶梯课室；不保留任何连廊，教学组团为独立体量。
- 页面、图集、README、需求/设计文档、walkthrough、`GLOSSARY.md` 与验证脚本不再把上述建筑描述为现有体量；历史交付记录保留日期与上下文，新增本 ADR 作为当前事实来源。
- `verify.py` 增加 `model.removed_buildings` 守卫：节点、材质、嵌入图像与 `assets/signs/` 中不得重新出现这些名称；教学切片与主场景都不再包含任何 `cor_*` 部件。
- 标识改为单面（`doubleSided=false`）：平面标识板按观察面朝向建模，背面不显示镜像文字；`verify.py` 与 `browser-review.js` 同步断言。

## Consequences

- 模型更小、更少无依据的体量（统计以 `scripts/showcase-meta.json` 为准）：**644 个命名部件 / 1665 个实例**；未压缩 GLB **5,540 KB**，Meshopt 压缩 GLB **2,770 KB（约 50.0%）**；单文件页面 **6.12 MiB**；主场景 **13 张位图 / 313 个带 UV primitive**（8 平铺 + 5 标识）。
- 教学区从“行政楼 + 五段连廊”变为“三栋教学楼 + 报告厅/阶梯课室”，页面文案与图集三联图标注同步；不新增替代建筑，也不把未确认体量重新命名后保留。
- 证据缺口相应减少：不再需要“行政楼立面”“学生活动中心体量”“培训中心尺寸”“连廊标高/开敞度”等占位说明；东/西校门形式、食堂外观、雕像身份等仍按 `[V]`/`[I]`/`[?]` 保留。
- 任何再次引入这些体量的改动必须先补充官方图面或一手照片证据，并更新本 ADR 与 `model.removed_buildings` 守卫。

## Verification（2026-12-16）

- `python scripts/verify.py`：**157 项 PASS**（含 `model.removed_buildings`、`model.corridors`、13 张位图/313 UV、5 个单面标识、教学切片 6 张/39 UV、页面与运行时/无障碍/字体/构建守卫）。
- `python scripts/rebuild.py --check`：**MATCH**（模型、GLB、7 张渲染、5 张图集、页面与 `index.html` 可逐字节重建）。
- `node scripts/browser-review.js gzwpc-showcase.html --shots=docs/browser-evidence`：**48/48**，0 页面/控制台/外部请求错误，证据已刷新。
