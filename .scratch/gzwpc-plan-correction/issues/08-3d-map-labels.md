# 08: 官方三维地图标注校正：培训中心 / 学生活动中心

**What to build:** 用户提供的学校官方「校园三维地图」截图 `research/mmexport1797238966678.jpg`（清洁裁切 `research/gzwpc-photos/campus-3d-map-official.jpg`）明确标注了两个不同建筑：

- **学生活动中心**：图书馆西南、第一教学楼/综合楼旁的 L 形建筑；当前 `activity_center`（由旧 `training_center` 改名并移到图书馆侧）对应它，位置基本正确，保留。
- **培训中心**：宿舍排西侧、紧邻蕙园 A/B、学生食堂与绿叶广场的独立 6 层长楼；当前模型**没有**这栋。旧 2D 总平面图未标它，旧调研因此把「培训中心」当成不存在；官方 3D 地图给出了标签，需补回独立体量。

**Blocked by:** 06: 学术报告厅移至第三教学楼东南

**Status:** ready-for-agent

- [ ] 保存/引用 3D 地图参考（原图 + 裁切）；在调研/布局文档注明：2D 总平面无标签，官方 3D 地图有独立「培训中心」，两者不矛盾。
- [ ] 在 `gzwpc.sculta` 增加独立 `training_center` 体量（参考 x 45–68、y −70…−10，宿舍排西侧、学生食堂/绿叶广场旁；长条形 6 层，按 3D 地图），配 C 级窗框/红带/屋顶设备/入口细节；不要与 `activity_center` 合并。
- [ ] TDD 守卫：`training_center` 在宿舍排西侧且靠近学生食堂/蕙园；`activity_center` 仍在图书馆侧；两者不同体量；旧位置/旧命名不回归。先红后绿。
- [ ] 页面文案/热点：明确「学生活动中心（图书馆侧）」与「培训中心（宿舍排西侧）」是两栋；删除「学生活动中心（原培训中心占位）」等混淆说法；宿舍热点可提及西侧培训中心。重建页面并保持 `index.html` 逐字节一致。
- [ ] 文档：README、spec、ADR 0005、`docs/sculta-demo-requirements-design.md`、`docs/gzwpc-walkthrough-08.md`、`research/gzwpc-campus-plan-corrections.md` 同步；08 走查仍为 ready-for-human，本票不勾选。
- [ ] `python3 scripts/verify.py` PASS、`python3 scripts/rebuild.py --check` MATCH、页面 ≤10 MiB、7 热点/5 图/桌面/手机/无 WebGL；不开始 07。
