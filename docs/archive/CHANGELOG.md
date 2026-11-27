# 开发者日志 — HoloForge

按版本号记录每次改动：**时间点 · 回溯文档路径 · git commit 信息**。
注意：`docs/archive/`（本目录，入库的版本回溯）≠ 根目录 `_archive/`（gitignored 的整改前旧资料）。

## 约定（版本回溯体系）

- **版本号**：`v大版本.中版本.bugfix`（如 `v0.0.1`）。
  - 大版本：架构级 / 不兼容变更（如 viewer 解耦落地可升 `v0.1.0`，正式形态 `v1.0.0`）；
  - 中版本：新功能（新模型、新特效、新交互）；
  - bugfix：修复与微调。
- **每次改动的流程**：
  1. 改动开始前定版本号，建变更文档 `docs/archive/version/vX-Y-Z.md`（点号写作连字符）；
  2. 变更文档包含六个回溯点：**改动原因 · 改动方案 · 最终改动方案 · 改动结果 · 遗留事项 · 风险点**；
  3. 改动完成后 **commit 一次**，commit 信息带版本号（如 `v0.0.2: 修复 …`）；
  4. 在本日志记录：时间点、变更文档路径、commit 哈希；版本锚点打 tag `vX.Y.Z`（`git rev-parse vX.Y.Z` 可解析到 commit）。
- **产物位置**：变更文档 `docs/archive/version/vX-Y-Z.md`；开发者日志 `docs/archive/CHANGELOG.md`（本文件）。

## 版本索引

| 版本 | 日期 | 摘要 | 变更文档 | commit 位置 |
| --- | --- | --- | --- | --- |
| v0.1.0 | 2026-11-27 | 统一 viewer：模型 × 特效运行时解耦（effect.json → shader 编译）+ 契约文档与编译测试 | [v0-1-0.md](version/v0-1-0.md) | tag `v0.1.0`（单提交，`git rev-parse v0.1.0^{commit}`） |
| v0.0.1 | 2026-11-27 | 架构整改：资产集 → 解耦模型流水线 + 唯一 demo；建立版本回溯体系 | [v0-0-1.md](version/v0-0-1.md) | `2f9d129`（架构）+ tag `v0.0.1`（回溯体系） |

## v0.1.0 — 统一 viewer（模型 × 特效运行时解耦）

- **时间点**：2026-11-27 10:25 +08:00 — v0.1.0 提交（代码 + 文档同 commit，tag `v0.1.0`）。
- **回溯文档**：[docs/archive/version/v0-1-0.md](version/v0-1-0.md)（六回溯点全文）。
- **git commit 信息**：“v0.1.0: 统一 viewer —— 模型 × 特效运行时解耦（effect.json → shader 编译）”；
  单提交版本，commit 位置以 tag 为锚：`git rev-parse v0.1.0^{commit}`。
- **改动关键路径**：`demo/index.html` · `demo/style.css` · `demo/src/main.js` · `demo/src/effects/compile.js` · `tests/effects-compile.test.mjs` · `docs/effect-json.md`（新增）；`README.md` · `demo/README.md` · `docs/architecture.md`（同步）。
- **验证**：编译测试 25/25 通过；`node --check` 通过；HTTPS 冒烟 12 URL 全 200。浏览器视觉验证留待人工（见变更文档遗留事项）。
- **推送**：`origin/main` + tag → https://github.com/Escapeey/HoloForge（需 VPN）。

## v0.0.1 — 架构整改 + 版本回溯体系

- **时间点**：
  - 2026-11-27 09:46 +08:00 — 架构整改首提交（`2f9d129`）；
  - 2026-11-27 09:57 +08:00 — 版本回溯体系建立（本日志 + 变更文档，tag `v0.0.1`）。
- **回溯文档**：[docs/archive/version/v0-0-1.md](version/v0-0-1.md)（六回溯点全文）。
- **git commit 信息**：
  - `2f9d129` — “HoloForge: decoupled asset-set → model pipeline, one demo”（72 文件：assets/ 3 套资产、pipeline/、models/ 3 模型、effects/ 5 特效包、demo/ 服务、docs/ 契约、.gitignore/.gitattributes）；
  - tag `v0.0.1` 所在提交 — “v0.0.1: 建立版本回溯体系（变更文档 + 开发者日志）”（docs/archive/ 新增；README 与 architecture.md 增加指引）。
- **改动关键路径**：`README.md` · `docs/architecture.md` · `docs/card-json.md` · `pipeline/build.py` · `pipeline/card.py` · `pipeline/prepare.py` · `demo/server.mjs` · `.gitignore` · `assets/`（由 `cards/` 改名）。
- **推送**：`origin/main` → https://github.com/Escapeey/HoloForge（推送需 VPN，见遗留/风险）。