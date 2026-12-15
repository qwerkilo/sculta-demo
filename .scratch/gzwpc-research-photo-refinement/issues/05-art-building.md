# 05: 艺术楼：附楼、玻璃桁架桥与楼梯塔

**What to build:** 让艺术楼呈现照片中的双体量特征：橙色主体旁的白色附楼、连接两栋的二至三层玻璃桁架桥，以及突出屋面的白色交通塔。所有新增体量必须待在现有用地包络内；若用地空间不允许完整附楼，则只做可行部分并在文档明确记录延后原因。

**Blocked by:** 01: 验收基线：本地贴图 URL 与第一轮对账

**Status:** resolved

- [ ] 先核对艺术楼周边可用用地包络；新增体量不与道路、树木、路灯、车辆、相邻建筑或边界碰撞。
- [ ] 橙色主体补突出屋面的白色楼梯/交通塔，屋顶轮廓与照片一致。
- [ ] 用地允许时增加白色附楼与玻璃桁架桥，连接位置与层高清晰可读；用地不足时记录具体受阻边界与替代立面深化。
- [ ] 主体橙墙、白色竖向窗带与灰色/玻璃桥材质分层清楚，WebGL 与静态渲染中均可辨认。
- [ ] 新增体量或决策有验收守卫/文档记录；全部生成制品与元数据重建并保持一致。
- [ ] 完整验收与重建漂移检查通过，真实浏览器中点检艺术楼。

## Comments

- Merged `ticket/05-art-building` at `8272ff2` into `integration/gzwpc-research-photo-refinement` via `--no-ff` merge `a2dd91e` (no conflicts).
- Built projecting white circulation tower rising +2.8 m above the roof coping with blue glass slots and white bands; deepened orange facade rhythm with 7 south ribs, 7 east ribs and 5 east floor seams.
- Guard: `model.art_tower`.
- Deferred: white annex + glazed bridge. Photo-supported east side has only a 9.0 m clear strip from art trim x=-65.0 to road_ns x=-56.0, closed north by tree row y 77..83 x -93..-57 and flanked by lamps at (-59,40)/(59,80); west has only 4 m to road_w x=-114..-122 plus canopies; south has entry canopy/steps/tower. No buildings moved.
- Note: pre-existing `tree_round_111`/`tree_round_112` centers sit inside the art body footprint x[-110,-66] y[47,73]; left untouched, and the guard ignores existing-overlap obstacles.
- `python3 scripts/verify.py`: PASS (130 checks).
- `python3 scripts/rebuild.py --check`: MATCH.
- Rebuilt stats: 746 parts / 2262 insts / 6469 KB GLB / 3221 KB compressed / 6.73 MiB page.
