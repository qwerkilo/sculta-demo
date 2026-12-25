# 07: 证据渲染 + 全量重新接受 + 记录

**What to build:** 每改动建筑加 jolteon 特写证据节点（入口组/宿舍/雕像）并入 `bake-evidence` planner DAG；全量重新接受（verify.py + rebuild --check + check:viewer + real-browser review --both + 全守卫）；ADR 0012 + CONTEXT.md + GLOSSARY.md + 本票 Answer。

**Blocked by:** 02 塔楼色序、03 标语东翼、04 创新创业玻璃楼、05 小提琴雕像、06 宿舍双条带

**Status:** ready-for-agent

- [ ] bake-evidence DAG 加 3 组特写节点（hero 按命名节点框选：入口组/宿舍/雕像），staging → 复制/校验进 `docs/bake/`；`--check` 校验不复制。
- [ ] 全量重新接受：`verify.py` PASS、`rebuild.py --check` MATCH、`npm run check:viewer`、real-browser review `--both`、check-eol/tickets/evidence-paths/counts、unittest、npm test。
- [ ] ADR 0012（决策 + 证据等级 + 近似项 + 镜像规则）+ `CONTEXT.md` + `GLOSSARY.md`（标语东翼、玻璃创新创业楼、小提琴雕像、宿舍双条带、塔楼色序）。
- [ ] 本票 `Status: resolved` + `## Answer`（记录决策、证据等级、近似项、门禁证据）。
- [ ] 推送等用户 `合并推送`（主分支 fast-forward + 在线 Pages 字节比对）。
