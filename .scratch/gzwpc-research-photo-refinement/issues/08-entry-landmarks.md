# 08: 入口地标：圆展厅体量与图书馆塔架

**What to build:** 收口入口组团的两个地标：圆形展厅降低到照片中的 10–12 m 体量并在檐下补深色带窗；图书馆屋顶楼梯塔从实心块改成开敞白色框架。改动同步镜像到北门与图书馆特写场景。

**Blocked by:** 01: 验收基线：本地贴图 URL 与第一轮对账

**Status:** resolved

- [ ] 圆展厅中心位置不变，总高从当前约 14 m 降到约 10–12 m，纵向分层比例接近航拍照片。
- [ ] 圆展厅檐口下方出现连续深色带窗/玻璃环带，白檐口、红蓝腰带、柱廊与绿色穹顶关系保持清晰。
- [ ] 图书馆屋顶楼梯塔改为四柱开敞白色框架并带顶梁/顶盖，不再读作实心方块。
- [ ] 共享几何变化同步镜像到主场景、北门特写与图书馆特写；对应图集重建后与几何一致。
- [ ] 圆展厅高度/环带与图书馆框架塔有验收守卫；全部生成制品与元数据重建并保持一致。
- [ ] 完整验收与重建漂移检查通过，真实浏览器中复核入口组团与图书馆。

## Comments

- Merged `ticket/08-entry-landmarks` at `577c108` into `integration/gzwpc-research-photo-refinement` via `--no-ff` merge `fd8bee7` (no conflicts).
- Round hall centre fixed at (104,204); upper stack lowered to 11.93 m total / dome top 11.60 m above body base; dark glass `hall_ribbon` at z 7.35–8.10 directly under white cornice; white upper band, maroon-blue belts, colonnade and green ribbed dome preserved; lamp/downpipe/coping heights adjusted; mirrored in `gate.sculta`.
- Library solid roof tower replaced by open 4-post white frame + top perimeter beams + separate cap in the old 5×5×4.2 m envelope; rear louver kept as `library_c_roof_tower_louver`; mirrored in `library.sculta`.
- Guards: `hall_entry_signature` / `library_tower_signature`, `model.entry_landmarks` wired into main + gate + library closeup checks.
- `python3 scripts/verify.py`: PASS (133 checks).
- `python3 scripts/rebuild.py --check`: MATCH.
- Rebuilt stats: 757 parts / 2262 insts / 6541 KB GLB / 3247 KB compressed / 6.77 MiB page.
- Deferred note: pre-existing library entrance steps 0.2 m above ground preserved.
- Open tower visually confirmed in `library.png`.
