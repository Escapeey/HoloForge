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

## 目标结构（viewer 在解耦阶段实现）

```text
demo/
├── index.html            # 唯一页面：模型选择 + 特效选择 + 卡片舞台
├── src/
│   ├── main.js           # viewer：加载 models/<id>，指针/触摸倾斜，视差
│   └── effects/
│       └── compile.js    # effect.json → shader（特效包的校验与编译都在这里）
├── server.mjs            # 已就绪
├── package.json          # 已就绪
└── certs/                # 本地 HTTPS 证书（gitignored）
```

当前状态：服务器与索引已就绪；`index.html` 存在之前，`/` 显示一个状态页，
列出可访问的模型与特效。旧版单卡 viewer 已移入仓库根的 `_archive/`（仅本地保留）。