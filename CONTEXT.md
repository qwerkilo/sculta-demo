# CONTEXT

本仓库的领域上下文。术语定义在 `GLOSSARY.md`，决策与证据在 `docs/adr/`，当前计数只在
`docs/current-state.md`（本文件不复述计数）。

## 建模政策

沙盘只建有**官方平面图**或**实景照片**支撑的体块。证据不足时记等级（`[V]` 已核实 / `[I]` 推断 /
`[?]` 未核实，见 `GLOSSARY.md` 证据等级），**绝不臆造**。无据的体块可以有（装饰级），但等级必须
如实留在低档，等有平面或专照再上抛。

布局权威是官方平面图（北向上，ADR 0005）；实景照片只用来定形态、条带数、色序与文字，**不重新定位置**。

## 依据实景照片的修订（ADR 0012）

`research/gdfs-campus-2026/`（官方 2026 校园实景集）驱动的修订，五项改动：塔楼横档色序、入口
综合体的标语东翼、创新创业玻璃楼、入口广场草坪的小提琴雕像、宿舍每层双条带。每项的实景依据、
证据等级、两处声明的近似项与全部门禁证据见 ADR 0012。

**镜像规则**：sculta 无 include，共享构件库的改动必须同时落到 `gzwpc.sculta` 与受影响的近景文件
（`gate.sculta` 镜像塔楼色序与东翼/出挑）。屋顶标语招牌只留在主场景——它是 22.5 m 宽的入口综合体
屋顶标志，校门近景框不住，放进去只会得到尺度错误的贴皮。

**证据渲染**：每个改动主体有一组 jolteon 特写（入口综合体 / 宿舍 / 小提琴雕像），与日/暮/夜全景参考、
hullyeah 校门 AO/ORM 一起由 `scripts/bake-evidence.py` 的 planner DAG 复现，落在 `docs/bake/`
（目录内说明见其 README）。证据渲染是参考/证据，不进 CI、无字节门槛。

## 交付约束

- 展示页是单文件、离线、0 外部请求、≤10 MiB；参考照片不进交付页。
- 生成产物（GLB、压缩 GLB、静态渲染 PNG、SVG、近景产物、图集 WebP、展示页、`index.html`、
  `docs/browser-evidence/`）一律由脚本重建，**不手改**。
- 源文件（`.py`/`.js`/文档 `.md`/ADR/本文件/`GLOSSARY.md`）行尾 LF；规范的页面与 meta 产物是
  CRLF。`scripts/check-eol.py` 是门。
- 单一来源纪律：已在别处拥有的数字不再重复声明（如 `scripts/plan_readings.py`、
  `scripts/showcase-meta.json`、`scripts/engine_pin.py`）。