# sculta demo

sculta-3d 0.4.6（纯 Rust / WASM 无头 3D 建模引擎）在本机的演示与建模工程。

## 广东女子职业技术学院 · 番禺主校区校园沙盘

番禺主校区的低模彩色示意沙盘（示意布局，非测绘）。模型按学校官方总平面图与公开资料校正：**正门为北门**（市莲路，正对地铁 4 号线石碁站），入口序列是**扇形放射广场 → 弧形综合楼 + 圆形展厅**；图书馆在入口东南侧，5 层；宿舍为 **3 组 U 形双栋 + 2 栋条形**，位于东/东南；体育馆、泳池、操场与球场在南侧/西南角；艺术楼、实训楼与停车场在西侧；教学区居中。

### 展示页

| 文件 | 说明 |
|---|---|
| `gzwpc-showcase.html` | **单文件、完全离线的展示页**（约 2.3 MB）：内嵌 GLB、查看器（three.js 打包）、4 张图集、7 个热点、项目说明与「示意 · 非测绘」声明；响应式，桌面/手机可用。 |

展示页由 `scripts/build-showcase.py` 从模板、`gzwpc.glb`、`assets/campus-viewer.bundle.js` 与 `assets/gallery/*.webp` 组装；不要手改生成的 HTML。

### 模型与产物

| 文件 | 说明 |
|---|---|
| `gzwpc.sculta` | 参数化源脚本（128 个命名部件 + 180 个实例） |
| `gzwpc.glb` | glTF 2.0 模型（约 545 KB） |
| `gzwpc-iso.png` | ISO 主渲染（2000 px；南侧/运动区视角） |
| `gzwpc-quad.png` | 四视图（2000 px） |
| `gzwpc-top.png` | 顶视图（1800 px） |
| `gzwpc.svg` | 三视图矢量蓝图 |
| `gate.sculta` / `gate.glb` / `gate.png` | 北门特写（白墙红字、彩色钢架塔、扇形广场与弧形综合楼） |
| `library.sculta` / `library.glb` / `library.png` | 图书馆特写（5 层、红横带、橙色端墙、玻璃竖槽、屋顶花架） |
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

## 运行环境

- **MCP**：opencode 全局配置 `~/.config/opencode/opencode.jsonc` 的 `mcp.servers.sculta`（`npx -y -p sculta-3d sculta-mcp`），Code Mode 工具 `eval` / `inspect` / `tx` / `export`。
- **中文文档站**：http://127.0.0.1:8088/（Playground 在 `/playground`）。运行副本在 `/root/sculta-cn`，`serve-start.sh` / `serve-stop.sh` 管起停；因 `/mnt/sdcard` 不支持符号链接，带 pnpm `node_modules` 的构建树保留在 `/root`。
- **限制**：`/mnt/sdcard` 不能执行二进制；模型/渲染/网页等数据文件不受影响。无头浏览器的 SwiftShader 在截图时会丢 WebGL 上下文，展示页的 3D 效果需在真实浏览器中走查。

## 已知限制

- 沙盘是示意布局，不承诺真实朝向、间距与比例；不能作为测绘总平面使用。
- 模型内中文无法直接刻字（text3d 仅支持 ASCII），校门用英文校名 + 红色字符块示意。
- 渲染器使用固定棚拍光，无昼夜与天气变化。
- 调研参考图仅作建模参考，不随展示页分发；展示页只用自渲染图与自建模型。
