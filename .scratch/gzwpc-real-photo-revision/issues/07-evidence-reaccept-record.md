# 07: 证据渲染 + 全量重新接受 + 记录

**What to build:** 每改动建筑加 jolteon 特写证据节点（入口组/宿舍/雕像）并入 `bake-evidence` planner DAG；全量重新接受（verify.py + rebuild --check + check:viewer + real-browser review --both + 全守卫）；ADR 0012 + CONTEXT.md + GLOSSARY.md + 本票 Answer。

**Blocked by:** 02 塔楼色序、03 标语东翼、04 创新创业玻璃楼、05 小提琴雕像、06 宿舍双条带

**Status:** resolved

- [x] bake-evidence DAG 加 3 组特写节点（hero 按命名节点框选：入口组/宿舍/雕像），staging → 复制/校验进 `docs/bake/`；`--check` 校验不复制。
- [x] 全量重新接受：`verify.py` PASS、`rebuild.py --check` MATCH、`npm run check:viewer`、real-browser review `--both`、check-eol/tickets/evidence-paths/counts、unittest、npm test。
- [x] ADR 0012（决策 + 证据等级 + 近似项 + 镜像规则）+ `CONTEXT.md` + `GLOSSARY.md`（标语东翼、玻璃创新创业楼、小提琴雕像、宿舍双条带、塔楼色序）。
- [x] 本票 `Status: resolved` + `## Answer`（记录决策、证据等级、近似项、门禁证据）。
- [x] 推送至用户 `合并推送`（integration → main fast-forward + 在线 Pages 字节比对，2026-12-28）。

## Answer

### 决策

五项改动（01–06 已合入 integration）本票只做**证据渲染 + 全量重新接受 + 记录**。锁定的决策集见
`docs/building-model-revision-design.md`（grill 9 问全答）：Q1=C 应用全部 4 项 delta、Q2=C 全量重新接受
+ 每个改动主体加 jolteon 特写、Q3=A 记录到 ADR/CONTEXT/GLOSSARY/本票、Q4=B 入口综合体东翼 + 屋顶标语
+ 创新创业玻璃楼、Q6=A 宿舍每层两条红橙带、Q7=A 塔楼横档底→顶蓝/黄/红/绿、Q8=A 特写并入
`scripts/bake-evidence.py` 的 planner DAG、Q9=A 加最小玻璃体块 + 横幅、Q5=A 入口广场草坪加站立小提琴像。

证据等级（`[V]` 已核实 / `[I]` 推断 / `[?]` 未核实，见 `GLOSSARY.md` 证据等级；完整表在 ADR 0012）：

| 改动 | 实景依据 | 等级 |
|------|---------|------|
| 塔楼横档色序 | 照片 03（近景） | 色序 `[V]`；照片 06 全景低分辨率冲突，以近景为准 |
| 标语东翼 | 照片 06（全景，明确） | 东翼形态与标语文字 `[V]`；出挑标高与横幅宽度按照片 06 比例读定 `[I]` |
| 创新创业玻璃楼 | 照片 11（仅背景幕墙 + 横幅） | 位置与体量 `[?]`、横幅 `[?]` |
| 小提琴雕像 | 照片 11（定形，官方） | 存在性 `[V]`、位置 `[I]`（近似） |
| 宿舍双条带 | 照片 01 | 层级与条带数 `[V]` |

### 声明的近似项（两处）

1. **创新创业玻璃楼的位置与横幅等级保持 `[?]`**：照片 11 只有背景里的一块玻璃幕墙和一行横幅，无平面或专照
   定位依据；体块落在小提琴雕像东侧、zong 综合体南缘以南、扇形广场台阶以北、图书馆绿篱以西的空旷草坪，
   属选点近似。装饰级，**不进** `walkthrough-collision.json`；几何守卫只证节点与材质，不硬编码坐标窗口。
2. **宿舍条带只加倍了 8 栋 `dorm_body_*`**：C 形 `dorm_c_band_seam_*` 一族保持单条缝——它是 C 形体量的
   立面接缝，不是照片中那种双层红橙条带的宿舍立面，无证据加倍。这是验收标准「每层两条」的**明确偏离**，
   记录在 ADR 0012 而非默默缩小范围。

### 镜像规则

sculta 无 include，共享构件库改动必须同时落到 `gzwpc.sculta` 与受影响的近景文件：塔楼色序镜像进
`gate.sculta`；标语东翼与其屋顶出挑也镜像进 `gate.sculta`（近景要看得到东翼体量）。屋顶标语招牌
**只留主场景**——它是 22.5 m 宽的入口综合体屋顶标志，校门近景框不住，硬放进 `gate.sculta` 只会得到
尺度错误的贴皮。

### 证据渲染（DAG 5 → 8 节点）

三组 jolteon 特写并入 `scripts/bake-evidence.py` 的 planner DAG，落在 `docs/bake/`：

| 文件 | 大小 | sha256（前 16） | 证据内容 |
|------|------|----------------|---------|
| `jolteon-closeup-entrance.png` | 854536 B | `12beb801fe61d3b0` | 入口综合体作为一个整体：月牙 12 段 + 东翼 + 出挑 + 屋顶标语 |
| `jolteon-closeup-dorm.png` | 1006184 B | `9229a45f3f2a8429` | 一栋宿舍体块与加倍后的红橙条带（下线 z0 3.6 + 上线 4.4 m） |
| `jolteon-closeup-statue.png` | 847412 B | `feb87cb6677712ea` | 站立小提琴像 9 个命名节点与其广场草坪位置 |

取景方式（README 已记录）：`import(..., as="campus")` → `closeup = a + b + c`（DSL 无按名过滤，`+` 把
命名节点并成一个变量）→ `closeup | hero(true)` → `frame(closeup, fill=0.8, az=32, el=25)`。`fill` 仍须高于
0.75 的平帧下限（ADR 0011），0.8 是三个主体都实测过的值（直方图非平：雕像 stdev 0.10、宿舍 0.14、入口
综合体 0.26）；落成 PNG 的 8 位灰度 stdev 为 82.7 / 74.9 / 65.8，非平帧。

`bake-evidence.py --check`：三个特写 **MATCH**（字节稳定、可往返）；原有 5 张参考渲染仍报漂移并以非零退出
（hullyeah `bake_maps` 运行间非确定 + 工具链漂移）——ADR 0011 明确**不设字节门槛**，漂移只记录不改门，
故不把已提交的 5 张参考渲染重烘进本次提交。

### 门禁证据（全量重新接受，2026-12-25）

- `python scripts/verify.py` → `RESULT: PASS (236 checks)`
- `python scripts/rebuild.py --check` → `RESULT: MATCH (canonical rebuild is byte-identical to tracked artifacts)`
- `npm run check:viewer` → `viewer bundle MATCH: 674739 bytes sha256=d51eb1e1c81060ce0a0ce52eb9d8f16e73ac6a1a53047bbabf0d054648ed847c`
- `node scripts/browser-review.js --both --shots=docs/browser-evidence` → showcase `report.json` **48/48 ok**（`gzwpc-showcase.html`）、walkthrough `walkthrough-report.json` **35/35 ok**（`walkthrough.html`）
- `check-eol.py` → `EOL check OK`（工作区文本文件全 LF、0 canonical CRLF）
- `check-tickets.py` → `Ticket check OK`
- `check-evidence-paths.py` → `Evidence path check OK: 2 JSON files`
- `check-counts.py` → `Count check OK: showcase 48 checks / 10 shots, walkthrough review 35 checks / 7 shots, contract 53 checks (28 review-required, 43 smoke), verify 236`
- `git diff --check` → exit 0
- `python -m unittest discover -s scripts -p "test_*.py"` → `Ran 100 tests … OK`
- `npm test` → 12 pass / 0 fail

verify 总数 **未变**（236）：本票不新增 verify 检查项，5 条几何守卫是 01–06 加的并已记入
`docs/current-state.md`；`check-counts.py` 因此无需改动。

**browser-evidence 漂移说明**：重跑 `browser-review --both` 后 `docs/browser-evidence/` 下 14 个文件字节漂移
（2 份 report + 12 张截图）。比对已提交版本确认**非结构性**：check 名与 ok 标志完全一致（48/48、35/35），
仅计时与截图像素等工具链噪声变化；页面与 GLB 字节未变（rebuild MATCH）。按仓库纪律恢复已提交的规范证据文件、
不把本次漂移提交——本次改动是证据渲染与文档，与展示页无关。

**未做**：`research/正门 3.jpg`（含零宽字符的历史遗留未跟踪文件）留在磁盘上，不 stage、不提交。

**推送完成（2026-12-28）**：`合并推送` 已执行——integration 推送 `dab8509..783f243`，CI 3 作业全绿
（verify 236 / rebuild-drift MATCH / browser-review 48+35），`main` fast-forward 到 `783f243`，
线上 `https://qwerkilo.github.io/sculta-demo/index.html` 字节比对 **MATCH**（6,907,311 B，
sha256 `4BA96A0D…` 与本地 `index.html` 一致）。