# ADR 0015: 2026-12-29 用户照片——体育馆西立面与实训楼东立面修正

- **Status**: Accepted
- **Date**: 2026-12-29
- **Supersedes**: 无

## Context

2026-12-29 用户提供三张照片：

1. `research/实训楼正门面向行政楼一侧.jpg` —— 实训楼**正门（东立面）**：白瓷砖墙 + 4 根红棕竖条 + 中央玻璃幕墙 + 金字「实训大楼」+ 入口雨棚 + 红色竖牌「服务中心」。
2. `research/体育馆在正面_面向行政楼一面_清晰石头楼梯.jpg` —— 体育馆**西立面（正立面）**：巨大石台阶 + 粉色墙裙 + 3 层玻璃幕墙 + 红字「体育馆」+ 黑横条百叶 + 钢桁架。
3. `research/体育馆侧面_面向饭堂的一面_清晰侧边楼梯.jpg` —— 体育馆侧面（已与 ADR 0013 的弧形桁架/玻璃一致，本轮不改）。

## Decision

### A. 体育馆西立面（x = -6.4）

- `gym_steps_big`：30 级石台阶（x -20..-6.5，y 91..121，z 0..4），替换原 `gym_steps_w`（8 级，且原位置错在 x=-33）。
- `gym_pink_plinth`：粉色墙裙（x -6.7..-6.4，y 76..136，z 4..7）。
- `gym_glass_w` / `gym_ribs_w`：玻璃幕墙 + 白色竖肋调整到 z 7..14（7 m 高）。
- `gym_sign_w`：西侧红字「体育馆」（y 96..110，z 12.8..14.7）。
- `gym_louver_w`：西侧黑横条百叶（y 86..116，z 12.24..13.36，6 条）。

### B. 实训楼东立面（y = 10.1）

- 替换旧 `shixun_louver_slats` / `shixun_louver_mullion` / `shixun_louver_back`。
- `shixun_glass_front`：中央玻璃幕墙（x -92..-84，y 10.1..10.3，z 2..22）。
- `shixun_brick_pillar`：4 根红棕竖条（x -96/-92/-84/-78，y 10.0..10.3，z 2..22）。
- `shixun_sign`：金字「实训大楼」（x -91.4..-84.6，y 10.22..10.38，z 18.05..19.95）。
- `shixun_canopy`：入口雨棚（x -93..-83，y 10.1..12.1，z 3.85..4.15）。
- `shixun_sign_red`：红竖牌「服务中心」（x -80.8..-79.2，y 10.17..10.33，z 3..7）。

### C. 字体与招牌

- `scripts/fonts/DroidSansFallbackFull-subset.ttf` 扩到 95 字形（加「实」），17,296 B，SHA `87ee8f309dfa19d882888a56e363ff720bd93624702f5dba20a06565e0bbbec6`；`glyphs.txt` 加「实训大楼」；`PINNED_FONT_SHA256` 与 fonts README 同步。
- 新招牌 `sign_shixun_cn`（金字）与 `sign_shixun_red`（红底白字），隔离 bake（`--only`），其余 7 张 sign PNG 字节不变。

## Consequences

- `scripts/verify.py`：`MAIN_TEXTURE_CONTRACT` 17 textures / 335 UV（9 sign）；`SIGN_MATERIAL_NAMES` 加 2 个新 sign；`shixun_louver_*` 引用换新节点。
- 模型 697 parts / 5943 KB GLB / 6.72 MiB 页；`walkthrough-collision.json` 由 rebuild 重建。
- 页面/漫游页/图集由 `scripts/rebuild.py` 重新生成；`verify.py` 237 PASS、`rebuild --check` MATCH、browser-review 48+35 PASS。
