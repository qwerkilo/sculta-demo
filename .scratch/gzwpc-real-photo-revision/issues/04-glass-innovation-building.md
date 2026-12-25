# 04: ① 创新创业玻璃楼 + 横幅

**What to build:** 入口附近加最小玻璃体块（玻璃幕墙材质）+「大众创业 万众创新」横幅文字 PNG（隔离烘焙）；**不入碰撞清单**（装饰级）；位置近似并在文档标注 `[?]`。

**Blocked by:** 01 字体子集扩展 + 隔离标语烘焙

**Status:** resolved

- [x] 玻璃体块（玻璃幕墙材质）+ 横幅文字 PNG（隔离烘焙，只烘新增）。
- [x] 不入 `walkthrough-collision.json`（碰撞清单不含该体块）。
- [x] 几何守卫（玻璃楼 + 横幅；删节点即红）。
- [x] 楼体块/位置/横幅记 `[?]` 待证（无平面依据，仅照片 11 背景可见）；文档标注近似。
- [x] `rebuild.py` 重建 + `rebuild.py --check` MATCH + `verify.py` 通过。

## Answer

新增最小创新创业玻璃楼（Q9=A），沿用共享 `glass` 玻璃幕墙材质（`color=(0.34,0.48,0.54), metallic=0.2, roughness=0.4`），正面贴「大众创业 万众创新」红底白字横幅 PNG。

**几何**（`gzwpc.sculta`，小提琴雕像之后）：`glass_innov_base/body/cornice/mullion/transom/banner` 6 节点，20×14 m、高 15.7 m（0.5 m 基座 + 0.6–15.0 m 玻璃体 + 0.7 m 白檐口），北立面（y=150）竖挺 5 道 + 横档 3 道，横幅 18×2.4 m 置于幕墙网格之前。

**近似位置**：模型世界坐标 **(38, 143)**——小提琴雕像（12,156）东侧、zong 综合体南缘（y≥157.8）以南、扇形广场台阶（step_first，y≤131.3）以北、图书馆/bust 绿篱（x≥71.3）以西的空白草坪；与 zong 综合体（含东翼）、入口广场/台阶、雕像、绿篱、树带均不重叠。照片 11 只见背景幕墙与横幅，无平面/专照定位依据，位置、体量与横幅均记 `[?]` 近似（`docs/building-model-revision-design.md` ① 已补「近似位置（实现）」条目）。

**隔离烘焙**：`python scripts/texture-glb.py --regen-signs --only sign_innov_cn`，只产出 `assets/signs/tex_sign_innov_cn.png`；其余 5 张既有标语 PNG 未重烘、字节不变。横幅为红底白字实心底（`BANNER_SIGNS`），与其余标语的透明底约定区分；`make_sign` 新增 `background` 形参，缺省仍透明。

**不碰撞**：装饰级，不进 `walkthrough-collision.json`（仍为 253 盒，无 `glass_innov*` 条目）。

**守卫**：`scripts/verify.py` 新增 `model.glass-innovation-building`（`glass_innovation_signature`）——断言 6 节点齐备、`glass_innov_body` 带 `glass` 材质、`glass_innov_banner` 带 `sign_innov_cn` 材质、体块 20×14 m 落在入口草坪槽内、横幅在立面上。删节点即红（已用端到端探针验证：剥离 ticket-04 代码块重出 GLB 后签名返回 `ok=False: glass innovation building missing: ...`）；`scripts/test_verify_guards.py` 新增 `GlassInnovationTest`（5 例）固定该契约。

**纹理契约**：`MAIN_TEXTURE_CONTRACT` textures 13→14、sign_textures 5→6、uv_primitives 313→317（基座/檐口/竖挺/横档/横幅各得 UV 基元）；`SIGN_MATERIAL_NAMES` 补 `sign_innov_cn`。验收总项 234→235。
