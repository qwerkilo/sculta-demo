# 09: 公共小项：活动中心、食堂、侧门、广场环与剩余标识

**What to build:** 在证据支持的范围内完成公共建筑与场地的收尾：学生活动中心、食堂与侧门的克制修正，主场景与北门特写的广场中心环保持一致，并补齐活动中心等剩余中文标识，避免未核实部位被过度发明。

**Blocked by:** 01: 验收基线：本地贴图 URL 与第一轮对账

**Status:** resolved

- [ ] 广场中心环位置在主场景与北门特写中一致，与扇形铺装和综合楼关系合理，不压盖门墙或人物车辆。
- [ ] 侧门按研究证据收窄为克制的服务/人行开口，或在不破坏布局守卫前提下记录保留理由。
- [ ] 学生活动中心与食堂只做证据支持或明确标注推断的克制修正，保持与相邻建筑、道路、树木无碰撞。
- [ ] 活动中心等剩余可读楼名使用透明位图中文标识，方向正确、WebGL 中清晰可读；未核实外观仍保持示意简化。
- [ ] 修改同步主场景与相关特写，守卫与元数据更新；全部生成制品重建并保持一致。
- [ ] 完整验收与重建漂移检查通过，真实浏览器中复核广场与公共建筑。

## Comments

Merged via `--no-ff` at merge commit `b3d6b97fb709494ce85fa15ce8241e41f491887f` (source commit `a90ceb5193465063307869f173c7bc58fed4e973`).

- Plaza ring main moved (48,212)->(48,190), matching `gate.sculta` local (0,30) via x'=48-x, y'=220-y; nearby person moved for clearance.
- Side gate narrowed to 6.0 m clear opening x 107..113, 4.3 m clear height, 6.0 m cap top; piers/road_side adjusted.
- Activity centre abstract gold blocks replaced with transparent vertical CJK bitmap `sign_activity_vertical` 学生活动中心 224×1024 PNG BLEND/UV; massing/facade unchanged (inferred).
- Guards: `model.plaza_ring`, `model.side_gate`, `model.activity_sign`, `model.public_clearance`, plus gate close-up ring consistency.
- Skipped/deferred: canteen sign (no exterior evidence), canteen massing unchanged, activity low-rise/height change skipped (no elevation photo), side gate ornament skipped (unconfirmed photo).
- Verify PASS 137 checks; rebuild `--check` MATCH; stats: 756 parts / 2262 instances / 6550 KB GLB / 3258 KB compressed / 6.79 MiB page.
