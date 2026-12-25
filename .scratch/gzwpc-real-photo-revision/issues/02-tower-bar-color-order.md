# 02: ④ 塔楼横档色序（蓝/黄/红/绿）

**What to build:** 入口彩色塔楼横档按底→顶 蓝/黄/红/绿 排布（照片 03 近景定序）；`gzwpc.sculta` 与 `gate.sculta` 镜像同一色序；色序守卫红/绿双向。

**Blocked by:** None (can start immediately)

**Status:** resolved

- [x] `gzwpc.sculta` 塔楼横档（tower_bar_1..4）材质色序改为 底→顶 蓝/黄/红/绿。
- [x] `gate.sculta` 镜像同一色序（AGENTS 镜像规则：共享构件/几何改动必须镜像进 close-up）。
- [x] 色序守卫（断言底→顶 蓝/黄/红/绿；改序即红）。
- [x] `rebuild.py` 重建 + `rebuild.py --check` MATCH + `verify.py` 通过。

## Answer

**交付：** `gzwpc.sculta` + `gate.sculta` 塔楼横档 `bar_2` 绿→黄、`bar_3` 黄→红、`bar_4` 红→绿 → 底→顶 蓝/黄/红/绿（两场景镜像同一色序）。守卫 `model.tower_bar_colour_order` 读 GLB 每节点 `baseColorFactor`（线性空间；sculta 把 sRGB 场景值写成线性 glTF factor），按世界空间底序排 `tower_bar_N` 断言 蓝/黄/红/绿，并折入 `gate_closeup_layout` 强制 gate 镜像。

**红/绿验证：** `test_expected_order_passes`（绿）、`test_pre_ticket_order_reddens`（旧 蓝/绿/黄/红 → 红）、`test_missing_bar_reddens`、`test_missing_colours_reddens`、`test_unknown_colour_reddens` 全过；独立探针确认两 GLB z=13.40/15.80/18.20/20.60 → 蓝/黄/红/绿。

**门禁：** verify.py PASS 232（含 `model.tower_bar_colour_order` + `review.evidence`）；rebuild --check MATCH；browser-review --both 48/48 + 35/35；check:viewer MATCH（674,739 B）；unittest 85；check-counts/check-eol/check-tickets/check-evidence-paths/git diff --check 全 OK。提交 `9442fa6`（主体）+ `bf31250`（merge）+ `6739007`（post-merge 页面/证据刷新，因并入 01 字体子集）。

**环境事件（记录，不属本次范围）：** ① nvm 与 nvm4w 的 npm 均丢 `make-fetch-happen/lib/cache/*`，`npx` 报 `MODULE_NOT_FOUND`——用 PATH shim 重指两个已缓存 `_npx` 安装（`sculta-3d@0.5.0`、`@gltf-transform/cli@4.5.1`），仓库无引用，pinned 版本未动；② 外部进程删除 62 个 tracked 文件 + 部分 `node_modules`（esbuild.exe、three/build），从 HEAD 恢复并重装 three+esbuild；③ Playwright 安装 `utilsBundleImpl` 缺失，`pnpm install --force` 修复。
