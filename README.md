# sculta demo

sculta-3d 0.4.6（纯 Rust / WASM 无头 3D 建模引擎）在本机的演示与建模工程。

## 广东女子职业技术学院 · 番禺主校区校园沙盘

番禺主校区的彩色示意沙盘（示意布局，非测绘；保留低模配色与体量，图书馆、圆形展厅及宿舍/食堂/体育馆/艺术楼/实训楼/培训中心/东西校门已按 A 级立面或屋顶细节升级，行政楼与教学组团已按 C 级近景细节升级）。模型按学校官方总平面图与公开资料校正：**正门为北门**（市莲路，正对地铁 4 号线石碁站），入口序列是**扇形放射广场 → 弧形综合楼 + 圆形展厅**；图书馆在入口东南侧，5 层；宿舍为 **3 组 U 形双栋 + 2 栋条形**，位于东/东南；体育馆、泳池、操场与球场在南侧/西南角；艺术楼、实训楼与停车场在西侧；教学区居中，行政楼与三栋教学楼由五段连廊连接。

配景补齐了入口、图书馆、宿舍与运动区的多层绿化（乔木、棕榈、绿篱），以及图书馆前庭的白色半身像（低模示意，身份/位置待核实）、吹笛女铜像与水景牌坊（位置示意）；校园内另有人物与车辆点缀。

### 交付状态

- **ticket 01–06**：模型 P0/P1/P2、北门/图书馆特写、图集与主模型重建已完成。
- **ticket 07**：页面内容、响应式与无 WebGL 回退 QA 已完成（2026-12-13）。
- **ticket 08**：真实桌面/手机浏览器走查仍待人工执行；高模版页面已就绪（gzwpc-hi-detail ticket 01–05 完成），按 [`docs/gzwpc-walkthrough-08.md`](docs/gzwpc-walkthrough-08.md) 走查，08 仍为 ready-for-human。
- **高模升级（gzwpc-hi-detail）ticket 01**：A 级立面细节基础（窗框/竖梃/窗台/栏杆/雨棚/屋顶设备）已落在图书馆与圆形展厅。
- **高模升级（gzwpc-hi-detail）ticket 02**：A 级细节已铺到其余校园——宿舍屋顶太阳能阵列/蓝色水塔/矩形花架/机房与立面窗、食堂推断立面与屋顶设备、体育馆斜梃幕墙/百叶/檐口桁架/屋面肋、艺术楼窗带/女儿墙、实训楼细百叶/砖墙带/连桥圆柱、培训中心橙肋/金字/屋顶水箱、东西门压顶与板缝、广场/道路灯具与石球。
- **高模升级（gzwpc-hi-detail）ticket 03**：行政楼、三栋教学楼、五段连廊、学术报告厅/阶梯课室升级为 C 近景细节——窗框/玻璃分格/窗台、白瓷砖方柱、不锈钢栏杆、水磨石双深色条带、实体屋面、楼梯端墙红色竖板与 2×4 校训字符块、屋顶白色花架与圆形构件、门廊/雨棚/台阶/灯具/屋顶设备。教学楼立面已改为**红色檐口带 + 红色楼梯间端墙 + 红色竖排校训**，不再每层连续红横带；行政楼→第三教学楼为 8 m + 31.6 m 的 L 形连廊（6×6 m 转折平台），其余四段按总平面连接关系落位。C 切片为页面放大查看重点。
- **高模升级（gzwpc-hi-detail）ticket 04**：单文件页面装入 A 全校 + C 教学切片。北门特写按主模型重建圆形展厅（平顶环、绿色穹顶与径向肋、白柱廊、红/蓝腰带、白檐口）；新增 `teach-closeup.sculta` C 切片近景并生成三联图集（东南侧近景 + 顶视五段连廊 + 楼梯端墙/校训/连廊柱细节）。图集扩为 5 张，页面 6.19 MiB；07 桌面/手机/无 WebGL 检查重跑通过。
- **高模升级（gzwpc-hi-detail）ticket 05**：最终模型/页面验证与文档完成（2026-12-13）。`python3 scripts/verify.py` → **PASS（72 项）**；A 总览/顶视、C 切片近景/顶视与北门/图书馆特写重出后与正式产物逐字节一致，5 张图集与单文件页面同样可由当前源码逐字节重建；README、需求设计文档与 ADR 0003 更新到最终状态。高模 ticket 01–05 至此全部完成，08 是最后一项人工验收。

C 切片连廊做法：单层开敞风雨连廊，5 m 宽、3.4 m 净高、4.5 m 柱距、0.55 m 白瓷砖方柱、不锈钢栏杆、水磨石地面双深色条带、实体白屋面。二层玻璃桁架桥只作为调研记录的备选，未默认使用。

最终数字：**422 个命名部件 / 1899 个实例 / GLB 2969 KB**；展示页 **6.19 MiB**，7 个热点、5 张图集，桌面 1440×900 与手机 390×844 均通过自动化布局/触控检查，无 WebGL 时显示明确回退提示且图集仍可用。`python3 scripts/verify.py` 在最终状态 **72 项全部 PASS**（模型 25 + 页面 46 + 产物 1），0 外部请求、0 页面错误。

最终对照（2026-12-13，ticket 05）：重出的 A 总览/顶视、C 教学切片近景/顶视与北门/图书馆特写和仓库正式渲染逐字节一致；5 张图集与单文件页面也可由当前源码逐字节重建。对照调研照片与总平面，北门绿色穹顶/白柱廊/红蓝腰带、图书馆橙色端墙/窗格/屋顶花架、教学楼红色檐口/楼梯端墙/竖排校训、五段连廊及行政楼 L 形折线均可辨认；仍保留的偏差（C 切片沿用低模体量、2 号连廊长度、连廊标高/开敞度、行政楼立面/东西门/食堂外观/连廊立面等调研缺口）见文末「已知限制」。

### 展示页

| 文件 | 说明 |
|---|---|
| `gzwpc-showcase.html` | **单文件、完全离线的展示页**（6.19 MiB）：内嵌 GLB、查看器（three.js 打包）、5 张图集、7 个热点、项目说明与「示意 · 非测绘」声明；桌面 1440×900 / 手机 390×844 响应式，触控目标 ≥44 px，无 WebGL 时显示回退提示而图集仍可用。 |

展示页由 `scripts/build-showcase.py` 从模板、`gzwpc.glb`、`assets/campus-viewer.bundle.js` 与 `assets/gallery/*.webp` 组装；不要手改生成的 HTML。

### 模型与产物

| 文件 | 说明 |
|---|---|
| `gzwpc.sculta` | 参数化源脚本（422 个命名部件 + 1899 个实例；含可复用 A 级立面细节函数与 C 级连廊/教学组团构件） |
| `gzwpc.glb` | glTF 2.0 模型（约 2969 KB） |
| `gzwpc-iso.png` | ISO 主渲染（2000 px；南侧/运动区视角） |
| `gzwpc-quad.png` | 四视图（2000 px） |
| `gzwpc-top.png` | 顶视图（1800 px） |
| `gzwpc.svg` | 三视图矢量蓝图 |
| `gate.sculta` / `gate.glb` / `gate.png` | 北门特写（ticket 04 按主模型重建：白墙红字、彩色钢架塔、扇形广场、弧形综合楼与圆形展厅——平顶环、绿色穹顶/径向肋、白柱廊、红/蓝腰带、白檐口） |
| `library.sculta` / `library.glb` / `library.png` | 图书馆特写（5 层、橙色端墙与窗下墙、四排大窗、顶层小方窗、通高玻璃竖槽、竖排标识、白色屋顶花架与屋顶设备、入口雨棚/台阶与圆形花坛；右侧为培训中心橙红竖肋） |
| `teach-closeup.sculta` / `teach-closeup.glb` / `teach-closeup.png` | C 教学切片近景（三栋教学楼、行政楼、报告厅/阶梯课室、五段连廊；ticket 04）；`teach-closeup-top.png` 为同场景顶视，图集 `teach.webp` 由近景 + 顶视 + 楼梯端墙细节拼成三联图 |
| `gzwpc-design.md` | 最初的需求与设计文档（布局部分已被调研修正，见文首说明） |
| `docs/sculta-demo-requirements-design.md` | 展示版需求设计（grill 产出） |
| `research/gzwpc-campus.md` | 校园资料与实景参考调研（含 28 张参考图清单） |

### 重建

```bash
cd /mnt/sdcard/Download/sculta-demo

# 主模型：GLB + ISO + SVG
npx -y sculta-3d eval --scene --strict --unit m \
  --out gzwpc.glb --render gzwpc-iso.png --view iso --size 2000 \
  --draw gzwpc.svg gzwpc.sculta

# 四视图 / 顶视
npx -y sculta-3d render --scene --size 2000 --view quad --out gzwpc-quad.png gzwpc.sculta
npx -y sculta-3d render --scene --size 1800 --view top  --out gzwpc-top.png  gzwpc.sculta

# 地标特写
npx -y sculta-3d eval --scene --strict --unit m --out gate.glb --render gate.png --view iso --size 2000 gate.sculta
npx -y sculta-3d eval --scene --strict --unit m --out library.glb --render library.png --view iso --size 2000 library.sculta
npx -y sculta-3d eval --scene --strict --unit m \
  --out teach-closeup.glb --render teach-closeup.png --view iso --size 2000 teach-closeup.sculta
npx -y sculta-3d render --scene --size 2000 --view top --out teach-closeup-top.png teach-closeup.sculta

# 图集 + 单文件展示页
python3 scripts/prepare-images.py
python3 scripts/build-showcase.py
```

查看器源码在 `scripts/campus-viewer.js`（three.js + OrbitControls + GLTFLoader），构建依赖在 `/root/viewer-build`（因 `/mnt/sdcard` 不能放可执行依赖树）。打包：

```bash
cp /mnt/sdcard/Download/sculta-demo/scripts/campus-viewer.js /root/viewer-build/viewer.js
cd /root/viewer-build
./node_modules/.bin/esbuild viewer.js --bundle --minify --format=iife \
  --global-name=CampusViewer \
  --outfile=/mnt/sdcard/Download/sculta-demo/assets/campus-viewer.bundle.js
```

### 验证（模型 + 页面双缝）

```bash
python3 scripts/verify.py
```

一条命令依次检查两侧：

- **模型缝**：`sculta lint` 与 strict `eval` 退出码为 0、无错误；导出 GLB 并解析（GLB 结构、节点包围盒、校园尺度、无失控部件、地标命名部件），重出 ISO 与顶视图，重出北门、图书馆与 C 教学切片特写；报告部件数/实例数。
- **页面缝**：从当前源码重新构建单文件页到 `.verify/`，用 Playwright（headless Chromium）以 `file://` 打开，共 46 项页面检查：
  - **桌面 1440×900**：零页面报错、7 个热点、5 张图集、热点/图例/灯箱/显隐/重置交互、文案与统计（422/1899/2969 KB）、无外部请求。
  - **手机 390×844（touch）**：单栏、导航可见、无横向滚动、26 个可见交互控件均 ≥44 px、7 个热点不出查看器边框、触控交互、图集/关于可读。
  - **无 WebGL**：注入禁用 WebGL 后，查看器显示明确失败提示并禁用 3D 控件，5 张图集/灯箱仍可用，无未捕获页面错误。
- 桌面/手机/回退截图写入 `.verify/screenshots/`；截图前隐藏 3D canvas（无头 SwiftShader 不可靠），仅用于检查布局，不把像素当 3D 验收。
- 验证产物全部写入 `.verify/`（已 gitignore），不覆盖仓库中的正式产物；完整运行共 72 项检查（模型 25 + 页面 46 + 产物 1），失败时以非零码退出。
- `python3 scripts/verify.py --skip-model` 只跑页面缝；`--page <文件>` 可对指定页面副本跑页面缝（用于故障注入验证）。

Playwright 默认从 `/root/pw/node_modules` 加载，可用 `PLAYWRIGHT_PATH` 覆盖。冒烟时通过页面的 `?noshadow` 参数降低 SwiftShader 负载；无头 Chromium 仍不保证 3D 画面质量，3D 观感需在真实桌面/手机浏览器走查。

### 真实浏览器走查（ticket 08）

最终页面：`/mnt/sdcard/Download/sculta-demo/gzwpc-showcase.html`（6.19 MiB 高模版；合并后即仓库根目录的 `gzwpc-showcase.html`）。双击用桌面浏览器打开，另把同一文件发到手机浏览器走查；逐项清单见 [`docs/gzwpc-walkthrough-08.md`](docs/gzwpc-walkthrough-08.md)。该清单是 ticket 08 的输入，不代表 ticket 08 已完成。

## 运行环境

- **MCP**：opencode 全局配置 `~/.config/opencode/opencode.jsonc` 的 `mcp.servers.sculta`（`npx -y -p sculta-3d sculta-mcp`），Code Mode 工具 `eval` / `inspect` / `tx` / `export`。
- **中文文档站**：http://127.0.0.1:8088/（Playground 在 `/playground`）。运行副本在 `/root/sculta-cn`，`serve-start.sh` / `serve-stop.sh` 管起停；因 `/mnt/sdcard` 不支持符号链接，带 pnpm `node_modules` 的构建树保留在 `/root`。
- **限制**：`/mnt/sdcard` 不能执行二进制；模型/渲染/网页等数据文件不受影响。无头浏览器的 SwiftShader 在截图时会丢 WebGL 上下文，展示页的 3D 效果需在真实浏览器中走查。

## 已知限制

- 沙盘是示意布局，不承诺真实朝向、间距与比例；不能作为测绘总平面使用。
- 白色半身像为低模示意：第三方配文称其为宋庆龄，但身份与位置均未获一手确认；吹笛铜像与水景牌坊的位置亦为示意，不代表测绘位置。
- 体育馆已加 A 级幕墙/百叶/檐口桁架/屋面肋细节，但泳池与操场仍为 P0 级近似（池岸、看台与跑道细节未按实测细化）；食堂外观没有近景照片，仍按总平面与室内推断做示意；东/西校门形式未核实，只做门墙压顶与板缝，不虚构门房/道闸/题字。
- C 切片沿用低模体量：教学楼按 60×15 m、行政楼按 34×14 m 做近景细节（调研估算分别约 90×12 m、80×20 m）；连廊 2 号段受三栋楼现有错位影响约 26.5 m（平面图约 15–20 m），其余四段与图面长度接近。教学组团图集为同一 C 切片的三联图（东南侧近景/顶视/楼梯端墙细节），顶视小图用于读清五段连廊与行政楼 L 形折线。
- 连廊通行标高与开敞度没有地面照片可核实，按单层地面开敞廊建模（调研首选方案），并保留「示意」表述。
- 人物与车辆仅作点缀，比例偏大，不用于判断真实尺度。
- 模型内中文无法直接刻字（text3d 仅支持 ASCII），校门用英文校名 + 红色字符块示意。
- 渲染器使用固定棚拍光，无昼夜与天气变化。
- 无头 Chromium/SwiftShader 在截图时会丢 WebGL 上下文，自动化只能验证布局、交互与回退；3D 默认视角、热点贴合度与帧率须按 ticket 08 清单在真实桌面/手机浏览器走查。
- 调研参考图仅作建模参考，不随展示页分发；展示页只用自渲染图与自建模型。
