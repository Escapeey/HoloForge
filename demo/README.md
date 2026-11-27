# demo — 唯一的演示入口

一个 demo，两件事可选：**切换模型**（`models/<id>/`）与**切换渲染特效**（`effects/<id>/effect.json`）。
模型本身不含任何特效信息；特效在运行时由 viewer 编译、绑定到模型的表面角色与图层上。

## 运行

```bash
cd demo
npm install
npm start          # http://127.0.0.1:4173
```

`server.mjs` 做三件事：

- 静态服务本目录（viewer 页面与 `node_modules/` 里的 three.js）；
- 把仓库的 `models/`、`effects/` 挂到 `/models/*`、`/effects/*`；
- 实时生成 `/models/index.json` 与 `/effects/index.json`（规则与 `pipeline/manifest.py` 一致），
  新构建的模型、新放入的特效包无需手动重建索引即可出现。

`certs/key.pem` + `certs/cert.pem` 存在时自动启用 HTTPS（手机陀螺仪需要安全上下文）。
证书仅本地保留、不入库；新克隆默认 HTTP。本地生成自签证书：

```bash
openssl req -x509 -newkey rsa:2048 -nodes -keyout certs/key.pem -out certs/cert.pem -days 365 -subj "/CN=localhost"
```

## 结构

```text
demo/
├── index.html            # 唯一页面：模型选择 + 特效选择 + 卡片舞台 + 控制面板
├── style.css             # 白底画廊视觉
├── src/
│   ├── main.js           # viewer：加载 models/<id>，绑定编译产物，全部交互
│   └── effects/
│       └── compile.js    # effect.json → shader（校验与编译都在这里；纯 JS，Node 可测）
├── server.mjs            # 静态服务 + 实时索引
├── package.json          # three 0.180（importmap 指向 node_modules/）
└── certs/                # 本地 HTTPS 证书（gitignored）
```

## viewer 怎么用

- **选模型 × 选特效**：两个下拉框来自实时索引；URL `#<model>/<effect>` 直达组合。
- **交互**：拖拽旋转、滚轮缩放、方向键微调、`F` 翻面、`R` 复位；
  AUTO 自动摇摆、FLIP 看背面、SAVE 存 PNG、FULL 全屏。
- **GYRO**：手机陀螺仪驱动虚拟视角（需 HTTPS 安全上下文，iOS 会弹运动权限）。
- **滑杆**：强度（由特效包定义 label/范围/默认值）、主体缩放/深度、背景深度、视角 yaw/pitch。
  视差与安全区初值来自 model.json —— 它们属于"这张卡是什么"，不属于"怎么闪"。
- 特效包校验失败时拒绝切换并在页面列出逐条原因；模型/特效契约见
  [docs/card-json.md](../docs/card-json.md)、[docs/effect-json.md](../docs/effect-json.md)。

测试（仓库根运行）：

- 编译测试（不依赖浏览器）：`node tests/effects-compile.test.mjs`；
- 切换回归（v0.1.2 起）：`node tests/viewer-switch.test.mjs` —— 自起服务与无头 Chrome，
  真实切换 3 模型 × 5 特效并断言绑定成功；需要系统 Chrome 与 Node ≥ 22，找不到 Chrome 自动跳过。
旧版单卡 viewer 已移入仓库根的 `_archive/`（仅本地保留），其 shader 数学被移植进
compile.js，classic-holo 包与原版逐像素对齐。