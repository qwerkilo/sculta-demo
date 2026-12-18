# 08: 全量验收与交付

**What to build:** 对两条链的最终状态做一次全量验收：模型、页面、漫游页、证据、计数与文档一致；提交并推送，核对 GitHub Pages 与本地页面字节一致。

**Blocked by:** 04, 07

**Status:** resolved (2026-12-18)

- [x] 模型验收、重建漂移、展示页与漫游页真实浏览器复核、漫游页页面缝全部通过。
- [x] 计数、证据路径、行尾、票据状态检查通过；文档与当前状态一致。
- [x] 提交并推送；线上 Pages 与本地页面字节一致后才算交付完成。
- [x] 汇总每批修正的关闭项与 PoC 决策，未闭合项写明。

## Answer（2026-12-18）

**交付完成。** `integration/research-plan-webgpu` 与 `main` 均指向 `027fa53`（旧 main `1a6f79d` 之上 25 提交，80 文件 +6834/−698），已双推送。

**验收门禁（提交前全绿）：**
- `verify.py` PASS 229 项；`rebuild.py --check` MATCH；`check:viewer` MATCH。
- 真实浏览器复核 `--both`：展示页 48/48、漫游页 35/35。
- check-counts（229 / 展示 48·10 / 漫游 35·7 / 契约 53）、check-eol、check-tickets、check-evidence-paths、`git diff --check` 全过；unittest 38 OK；npm test 12 通过。

**CI：** main 运行 `50258442416`、integration 运行 `50258412940` 均 `success`（verify + rebuild-drift + browser-review 三作业）。

**线上核对：** GitHub Pages `index.html` 与本地字节一致——6,435,439 B，sha256 `f0e50861ee0c117c407927d0`，MATCH。

**每批关闭项：**
- 批次 1（票 02）：跑道拉伸、球场北移 ~21 m 且东西向收窄至 69.7 m（单格重铺 14.5→12.8 m、围边 14.4→12.4 m、8 篮架）、教学组团间距收窄；`model.plan_overlay` 叠图守卫。
- 批次 2（票 03）：实现集合（图书馆/综合楼/教学组团/艺术/实训/体育馆/宿舍）已匹配照片与图纸规格，零几何改动；5 项立面节奏守卫（`model.facade_*`）读 GLB 节点几何。
- 批次 3（票 04）：扇形广场放射条纹 9×0.7 m @11.25° → 16×0.3 m @6°；`model.sign_geometry`、`model.landscape_detail`、`model.plaza_radial` 守卫。
- PoC 决策（票 07，ADR 0010）：不替换——帧率 0.8706× < 2×（未过），加载 2866 ms < 5 s（过）；交付页继续 three.js/WebGL，PoC 只作记录保留。

**未闭合项（`[?]`，待新证据）：** 校门形式、食堂外观、雕像身份、宿舍栋号、球场单格片数。
