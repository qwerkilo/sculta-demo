# 06: ③ 宿舍双条带（每层两条红橙带）

**What to build:** dorm 每层两条红橙横向条带（照片 01）；带体在 `_dorm_body` 内，dorm 包围盒与碰撞清单不变；条带计数守卫红/绿双向。

**Blocked by:** None (can start immediately)

**Status:** resolved

- [x] 每层两条红橙带（约 6 层 × 2/栋）。
- [x] 条带计数守卫（每栋 2×层数；删带即红）。
- [x] dorm 包围盒与 `walkthrough-collision.json` 不变（断言）。
- [x] `rebuild.py` 重建 + `rebuild.py --check` MATCH + `verify.py` 通过。

## Answer

在 `gzwpc.sculta` 新增 `_dorm_bands_b`（与既有 `_dorm_bands` 同材质 `dorm_red`、同尺寸 45.8×12.8×0.62 m、同 3.6 m 层距、同 8 栋实例），置于每层下缘条带上方 0.18 m（z0=4.4，相对下层 z0=3.6；净间隙 0.18 m，不共面、不入窗头/屋面），两带均在 `_dorm_body` z 范围内（最高带顶 23.02 m < 体顶 23.5 m），故 dorm 包围盒与 `dorm_body_*` 碰撞盒不变。

- 守卫：`scripts/verify.py` 新增 `model.dorm_band_count` —— 8 栋 × 2 条带族 × 6 层，按命名节点顶点数推导 slab 数（144/24=6）、带高（0.62 m）、层距、条带对偏移（0.18 m）与「带在 body z 范围内」。红/绿双向：改前 GLB（无上带）与内存删除上带、压缩条带间隙均判 RED；重建后 GLB 判 GREEN。
- 碰撞：`walkthrough-collision.json` 重建前后 dorm 8 盒逐字节相同（整体清单也逐字节相同——条带不入清单），`git status` 无该文件改动。
- 验收：`rebuild.py` → REBUILT (644 parts, 1680 insts)；`rebuild.py --check` → MATCH；`verify.py` → PASS (232 checks，含 `model.dorm_band_count` 与 `review.showcase-contract` 48 项 / `review.walkthrough-contract` 53 项)；`npm test` 12/12；`python -m unittest` 80/80；`npm run check:viewer` MATCH (674739 B, sha256=d51eb1e1…)；`browser-review.js --both` → showcase 48/48、walkthrough 35/35；`check-counts.py` OK (verify 232=232)；`check-eol.py` OK；`check-evidence-paths.py` OK。
- 环境说明：本机 npm 的 `make-fetch-happen/lib/cache/*.js` 缺失（`npx` 报 MODULE_NOT_FOUND），已从 registry 同版本 tarball 恢复 5 个文件（`entry.js/errors.js/index.js/key.js/policy.js`）到 `npm` 两处安装；`npx -y sculta-3d@0.5.0` 与 `@gltf-transform/cli@4.5.1` 恢复正常。此为机器级修复，非仓库改动。
- 未改：spec、其他 ticket；未 push。

Deviation from ACs: none on the mechanics; the ticket's「10 栋」is an approximation of the modeled count. `gzwpc.sculta` has exactly 8 `dorm_body_*` (4 U-pairs) carrying the per-floor red band family `dorm_bands_*` — my change doubles exactly those to 8 × 2 families × 6 floors = 96 slabs. The C-shaped dorm is a different family (`dorm_c_band_seam_*`, 8 seam bands) and is not part of the per-floor double-band change; total dorm buildings is 9 (8 U-pair bodies + 1 C-body), not 10.
