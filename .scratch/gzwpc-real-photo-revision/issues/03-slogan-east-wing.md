# 03: ① 标语东翼（入口综合体东翼 + 屋顶标语）

**What to build:** 入口综合体**东翼**——在 zong 综合体东端加矩形东翼体块，与中央玻璃大堂、西翼连成一体（非独立体块，照片 06 读定）；屋顶出挑承载「教育要面向现代化 面向世界 面向未来」橙字单行标语 PNG（隔离烘焙，只烘新增）。

**Blocked by:** 01 字体子集扩展 + 隔离标语烘焙

**Status:** resolved

- [x] 东翼体块加入 `gzwpc.sculta`（与综合体连成一体，非独立体块；与西翼对称于中央大堂）。
- [x] 屋顶出挑 + 新标语 PNG（橙字、单行；隔离烘焙，只烘新增，不重烘旧标语）。
- [x] 几何守卫（东翼 + 标语；删节点/删实例即红）。
- [x] `rebuild.py` 重建 + `rebuild.py --check` MATCH + `verify.py` 通过；页面 ≤10 MiB。

## Answer

入口综合体东翼已按照片 06 读定落地，与中央玻璃大堂、西翼连成一体（非独立体块）：

- **几何**：`gzwpc.sculta` 新增 `zong_east_wing`（24.5×26.5 m，高 24.8 m，`wall_white`，位于综合体东端 (105.25, 180.25)），与 `zong_seg` 东臂重叠 3.46 m 成一体；`zong_east_wing_overhang`（24.5×4.5×0.55 m，`roof`，z=24.75）出挑承载标语；`zong_slogan_banner`（22.5 m 宽 × 1.60 m 高，`sign_zong_slogan_cn`）立于出挑上。
- **标语**：`scripts/texture-glb.py` `SIGNS` 注册 `sign_zong_slogan_cn` = 「教育要面向现代化 面向世界 面向未来」，水平单行，(3840×256)，字 200px；`SIGN_COLORS` 橙 #E8720C（照片 06 采样均值 193/121/105，暖橙）。隔离烘焙 `--only sign_zong_slogan_cn` 只烘新增，5 张旧招牌 PNG 与 HEAD 字节全同（`git diff --name-only assets/signs/` 为空）。
- **镜像**：`gate.sculta` 复制综合体 kit（crescent/大堂/圆厅），按镜面规则镜像 `zong_east_wing` + 出挑（主场景 (105.25,180.25) → 局部 (-57.25,39.75)）；标语本身主场景独有（zong-only），不镜像。
- **碰撞**：`walkthrough-collision.json` 注册 `zong_east_wing`（building 42 个；总数 253→250，因移除东翼足迹 4 株乔木/棕榈，加 1 楼体）。`walkthrough-collision-blocks` 仍 PASS（104,-195.6 撞 `hall_body`）。
- **守卫**：`verify.py` 新增 `model.slogan_east_wing`（`slogan_east_wing_signature` 断言 wing 体量/高度、与 crescent 重叠、出挑 z=24.8、标语 22.5×1.6 m；删除 wing 节点即红——`test_verify_guards.py` 单测 `SloganEastWingTest` 绿/红双态验证）。`model.textures` 14（8 tile + 6 sign），`model.sign_wiring` 6 材质 BLEND 单面 TEXCOORD_0。

**验收**：`rebuild.py` REBUILT（647 parts, 1668 insts, 5750 KB GLB, 6.23 MiB 页面 ≤10 MiB）；`rebuild.py --check` **MATCH**；`verify.py` **PASS 233 项**；`verify-page.js`（glb-kb=2851, source-glb-kb=5750）PASS；`npm run check:viewer` MATCH（674739 bytes）；`browser-review.js --both` PASS（showcase 48 checks + walkthrough 35 checks）；`unittest` 90 OK；`npm test` 12 pass；`check-eol`/`check-tickets`/`check-counts`（verify 233）OK。

**备注**：`package.json` 的 `allowScripts` 条目是本地 `npm install-scripts approve esbuild` 机器工件，已 `git checkout` 还原，未提交（esbuild 已装入 gitignored `node_modules`，`check:viewer` 仍 MATCH）。
