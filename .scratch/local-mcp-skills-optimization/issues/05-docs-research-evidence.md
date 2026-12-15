# 05: 文档收口与研究图片入库

**What to build:** 让后续 agent 和协作者读到与当前 Windows 检出、新命令和优化结果一致的文档，同时把 17 张研究图片连同来源/用途说明提交入库，并保留已完成状态、人工走查门禁和静态图集限制的真实表述。

**Blocked by:** 01: Windows 可复现验收与图集字体, 02: Viewer 构建脚本与 CI 门禁, 03: 运行时性能与 WebGL 恢复, 04: 可访问性与浏览器复核扩展

**Status:** resolved

- [x] agent 指南更新为当前 Windows 检出的真实路径、git/远端行为、hooks/exclude 状态、CodeGraph 路径、viewer 构建/验收/浏览器复核命令与固定版本，同时保留既有项目约束。
- [x] 研究精修 spec、README、需求/设计文档状态与统计同步为最终结果；已完成项标为完成，08 人工真实浏览器走查仍保持 `ready-for-human` 并说明自动化不等同于人工判断。
- [x] 文档明确保留：位图贴图与中文标识只在 GLB/WebGL 可见、静态渲染/图集只表现几何与纯色、证据等级 `[V]/[I]/[?]`、模型证据/用地边界与延后项。
- [x] 17 张未跟踪研究图片提交进 `research/`，并补来源/用途说明；不静默改写或删除图片内容。
- [x] 完整验收、重建漂移检查与真实浏览器复核通过；不混入无关文件（如来源未确认的 legacy 文件）。

## Comments

- Merge: `b1cd73d` (`merge: ticket 05 docs closure and research evidence`, `--no-ff`) into `integration/local-mcp-skills-optimization`; source `ticket/05-docs-research-evidence` @ `949bc60`; no conflicts. All 17 untracked research images in the main checkout matched source hashes (`git hash-object` == `git rev-parse`) before being removed and merged.
- Summary: 27 files changed, 148+/87-: AGENTS accurate Windows/temp paths/HTTPS/no hooks/exclude/bundle tracked/CodeGraph/npm viewer commands/font fixture/verify/rebuild/browser-review; README/requirements/modeling design/optimization design/ADR0006/walkthrough08/research spec status + `research/gzwpc-campus` count + new `research/README` provenance + 17 research images committed byte-unchanged; docs stats 160 checks/48 checks/page 6.84 MiB/bundle 661105 B sha256 `4f3c2f3f...`; research spec status completed; 08 remains `ready-for-human` with note automated review does not close it; no geometry/page/code/optimization-spec/ticket changes.
- Evidence: `verify.py` PASS 160 checks; `rebuild.py --check` MATCH; `npm run check:viewer` MATCH (661105 bytes sha256 `4f3c2f3f...`); browser review 48/48, 0 errors.
