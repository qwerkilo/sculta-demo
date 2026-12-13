# 01: 验收脊梁：模型 + 页面双缝验证

**What to build:** 一条可重复运行的验证入口：先对校园沙盘做场景 lint 与 strict 求值并重出关键渲染，再对构建好的单文件展示页以 `file://` 方式跑无头浏览器冒烟。命令结束给出绿/红结论，并报告模型部件数、实例数与页面体积。当前 v1 应直接为绿；故意移除一个热点或加入一个外部请求时，命令必须变红。

**Blocked by:** None (can start immediately).

**Status:** resolved

- [ ] 场景 lint 与 strict 求值退出码为 0，无错误；导出的 GLB 可解析，包围盒在校园尺度内，无失控部件。
- [ ] 必需的地标命名部件存在；命令报告部件数/实例数（当前 v1 为 128/180，允许后续变化但必须报告）。
- [ ] 重出顶视图与至少一张 3/4 或立面图；北门与图书馆特写可重出。
- [ ] 页面冒烟在 `file://` 下打开构建产物：零页面报错、7 个热点、4 张图集图片自然尺寸非零。
- [ ] 热点点击更新地标面板；图例点击更新面板；灯箱可开可关；热点显隐与重置可用。
- [ ] 无外部网络请求；页面体积 ≤ 10 MB。
- [ ] 命令一条入口运行两侧检查；移除一个热点或加入外部请求时失败（用临时副本验证后恢复）。
- [ ] 命令可在当前环境运行；浏览器依赖可放在模型卷之外。

## Comments

- **Merged:** `ticket/01-verification-harness` (`d4fa42e`) → `integration/gzwpc-showcase-delivery` via merge commit `18c9a27a8c95e2933701a7e879314398ede0b5af`; no conflicts.
- **Verified:** `python3 scripts/verify.py` in the main repo (`/mnt/sdcard/Download/sculta-demo`) → **PASS (26 checks)**.
  - model: parts=128, insts=180, glb=545 KB, bbox 420.0 × 31.1 × 320.0; lint exit 0 (0 errors), strict eval ok; 43 landmark parts; iso/top/gate/library renders regenerated.
  - page: 2.25 MiB (limit 10 MiB), 7 hotspots, 4 gallery images 1793×915 / 1621×1251 / 1793×1083 / 1793×935, viewer ready, 0 page errors, 0 console errors, 0 external requests.
  - repo: tracked artifacts untouched.
- No canonical model/gallery artifacts (`gzwpc.*`, `gate.*`, `library.*`) were changed by ticket 01; harness output stays in gitignored `.verify/`.
