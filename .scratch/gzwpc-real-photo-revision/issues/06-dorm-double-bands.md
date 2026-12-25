# 06: ③ 宿舍双条带（每层两条红橙带）

**What to build:** dorm 每层两条红橙横向条带（照片 01）；带体在 `_dorm_body` 内，dorm 包围盒与碰撞清单不变；条带计数守卫红/绿双向。

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] 每层两条红橙带（约 6 层 × 2/栋）。
- [ ] 条带计数守卫（每栋 2×层数；删带即红）。
- [ ] dorm 包围盒与 `walkthrough-collision.json` 不变（断言）。
- [ ] `rebuild.py` 重建 + `rebuild.py --check` MATCH + `verify.py` 通过。
