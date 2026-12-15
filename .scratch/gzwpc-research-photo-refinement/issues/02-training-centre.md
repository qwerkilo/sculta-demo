# 02: 培训中心：竖向肋板与标识

**What to build:** 让培训中心在现有官方平面图楼位内呈现研究照片中的立面特征：一侧为橙红色竖向肋板，另一侧为白墙加橙色横带与成对方窗；中部留出空白白色标识墙，放置可读的金色竖排楼名。它必须继续与学生活动中心保持为两栋不同建筑。

**Blocked by:** 01: 验收基线：本地贴图 URL 与第一轮对账

**Status:** resolved

- [ ] 培训中心保持既有楼位、朝向与体量边界，不与道路、树木、路灯、车辆或宿舍碰撞。
- [ ] 一侧立面出现连续橙红色竖向肋板，另一侧保留白墙、橙色横带与成对方窗节奏。
- [ ] 中央白色标识墙使用透明位图贴图显示清晰的金色竖排「培训中心」，WebGL 中可见且方向正确。
- [ ] 培训中心与图书馆侧学生活动中心仍是两个独立体量；旧占位位置保持不存在。
- [ ] 新增显著特征有几何验收守卫，避免后续重建回归。
- [ ] 全部生成制品与元数据重建并保持一致；完整验收与重建漂移检查通过。

## Comments

- Merged `ticket/02-training-centre` at `074f1f3` into `integration/gzwpc-research-photo-refinement` via `--no-ff` merge `be2ebf6` (no conflicts).
- West long face: orange-red full-height vertical ribs on the south half, central blank white sign pier with vertical gold bitmap「培训中心」, and orange horizontal bands with paired square windows on the north half. Signature facade is on the open west long face because the east side abuts the dorm connector.
- `python3 scripts/verify.py`: PASS (127 checks).
- `python3 scripts/rebuild.py --check`: MATCH.
- Rebuilt stats: 720 parts / 2262 insts / 6049 KB GLB / 6.58 MiB page.
