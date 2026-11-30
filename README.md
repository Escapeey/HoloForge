# HoloForge

给一套图片资产，生成一张**与炫彩特效完全解耦**的收藏卡 3D 模型；一个 demo 里随意切换模型与渲染特效。

- **资产集 → 模型**：`assets/<id>/`（`card.json` + 图片）经流水线构建为 `models/<id>/`
  （`card.glb` 几何 + 注册图层 + `model.json`）。模型里没有任何“怎么闪”的信息。
- **特效是纯数据**：`effects/<id>/effect.json` 描述箔面、闪光、卡边、背面与泛光，
  运行时由 viewer 编译绑定。同一模型可配任意特效，同一特效可用于任意模型。
- **一个 demo**：`demo/` 是唯一的演示入口，选模型 × 选特效。

## 目录结构

```text
holoforge/
├── assets/           # 输入：资产集（card.json + source/）；build/ 为本地构建临时产物
│   ├── cyber-cat/    #   赛博猫咪 — 中文文件名资产直接识别的示例
│   ├── mecha-koi/    #   机械锦鲤
│   └── mega-diancie/ #   超级蒂安希
├── pipeline/         # 构建器：prepare → validate → model → index →（可选）Blender
├── models/           # 输出：无特效模型 + index.json（已构建，随仓库分发）
├── effects/          # 特效包：经典镭射 / 粉钻 / 赛博霓虹 / 翡翠极光 / 古金 / 镭射晶格 + index.json
├── demo/             # 唯一演示入口：统一 viewer（选模型 × 选特效）+ 静态服务 + 实时索引
├── docs/             # 契约（card-json / effect-json）与架构 + archive/（版本回溯）
├── tests/            # 特效编译测试（纯 Node）+ 切换/调参回归（无头 Chrome，自动跳过无 Chrome 环境）
└── tools/            # 本地便携 Blender（自动下载，不入库）
```

## 快速开始

构建一张卡（Python 3.12+，Pillow；模型阶段不需要 Blender）：

```bash
python pipeline/build.py assets/cyber-cat --no-blender
```

完整流程（含 `card.blend` 与渲染图；没有 Blender 时自动下载官方便携版，SHA-256 校验）：

```bash
python pipeline/build.py assets/cyber-cat --download-blender
python pipeline/build.py                     # 构建 assets/ 下所有资产集
```

运行 demo（Node 18+）：

```bash
cd demo
npm install
npm start                # http://127.0.0.1:4173
```

服务器把 `models/`、`effects/` 挂到 `/models/*`、`/effects/*`，并实时生成两个索引 ——
新构建的模型、新放入的特效包立即出现在菜单里。页面里选模型 × 选特效，
拖拽旋转、滚轮缩放、F 翻面、R 复位，支持 AUTO / GYRO（手机陀螺仪，需 HTTPS）/ SAVE / FULL。
URL `#<model>/<effect>` 可直达组合。

> Windows 注意：若 `python` 打开的是 Microsoft Store 别名，请用完整安装路径，例如
> `%LOCALAPPDATA%\Programs\Python\Python312\python.exe`。

## 给一套资产，得到一张卡

```text
assets/my-card/
├── card.json        # 至少一个 title；其余全部可选
└── source/          # 主体（带 alpha 抠图）、背景必需；线稿、文字、背面可缺省由流水线生成
                     # 边框可选、从不生成。中文文件名（主体/背景/线稿/边框…）自动识别
```

字段与图层契约见 [docs/card-json.md](docs/card-json.md)，特效包契约见
[docs/effect-json.md](docs/effect-json.md)，数据流与解耦边界见
[docs/architecture.md](docs/architecture.md)。

## 仓库说明

- `models/` 已提交：克隆后 demo 开箱即用，无需先构建。
- 本地生成、不入库：`assets/*/build/`（card.blend、渲染图）、`tools/`（约 1.3 GB Blender）、
  `demo/certs/`（本地 HTTPS 证书）、`demo/node_modules/`。
- `_archive/`（若存在）是整改前的旧版单卡 demo 与一次性脚本，仅本地保留。

## 状态

- ✅ 资产集 → 无特效模型的流水线（含 Blender 场景与渲染）
- ✅ 特效包与两个实时索引
- ✅ 统一 viewer（模型/特效切换、effect.json → shader 运行时编译），见 `demo/README.md`
- ✅ 特效调参面板（v0.3.0：voronoi 场滑条实时重编译，仅内存生效 + 参数 JSON 导出；v0.3.1 单屏布局）
- ✅ 「镭射晶格」观感定稿（v0.3.2：用户滑条调参回传 JSON 烘焙为包默认）