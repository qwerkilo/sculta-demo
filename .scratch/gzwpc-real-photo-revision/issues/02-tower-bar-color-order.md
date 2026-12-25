# 02: ④ 塔楼横档色序（蓝/黄/红/绿）

**What to build:** 入口彩色塔楼横档按底→顶 蓝/黄/红/绿 排布（照片 03 近景定序）；`gzwpc.sculta` 与 `gate.sculta` 镜像同一色序；色序守卫红/绿双向。

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] `gzwpc.sculta` 塔楼横档（tower_bar_1..4）材质色序改为 底→顶 蓝/黄/红/绿。
- [ ] `gate.sculta` 镜像同一色序（AGENTS 镜像规则：共享构件/几何改动必须镜像进 close-up）。
- [ ] 色序守卫（断言底→顶 蓝/黄/红/绿；改序即红）。
- [ ] `rebuild.py` 重建 + `rebuild.py --check` MATCH + `verify.py` 通过。
