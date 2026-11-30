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
| v0.3.2 | 2026-11-30 | bugfix：「镭射晶格」观感定稿——用户滑条调参回传 JSON 烘焙进 effect.json（randomness 0.24 / viewShift 0.89 / 环带加宽 / 满浓度 / bloom 0.3；单环保证有意放宽） | [v0-3-2.md](version/v0-3-2.md) | tag `v0.3.2`（单提交，`git rev-parse v0.3.2^{commit}`） |
| v0.3.1 | 2026-11-30 | bugfix：调参单屏布局——面板可见时整页锁 100vh，滑杆整体变渲染区右侧竖栏（窄屏底栏），拖滑条不再滚页丢渲染区；修复竖栏滚动锚定吞首行 | [v0-3-1.md](version/v0-3-1.md) | tag `v0.3.1`（单提交，`git rev-parse v0.3.1^{commit}`） |
| v0.3.0 | 2026-11-27 | 中版本：特效调参面板（voronoi 场 10 条滑条实时重编译，仅内存生效不写回 effect.json；恢复默认 + 复制参数 JSON；新增 17 项调参回归） | [v0-3-0.md](version/v0-3-0.md) | tag `v0.3.0`（单提交，`git rev-parse v0.3.0^{commit}`） |
| v0.2.2 | 2026-11-27 | bugfix：「镭射晶格」放大为超大单环（frequency 0.3 + viewShift 0.4 几何保证：任何视角只露同一个圈的一段弧；仅 effect.json 调参） | [v0-2-2.md](version/v0-2-2.md) | tag `v0.2.2`（单提交，`git rev-parse v0.2.2^{commit}`） |
| v0.2.1 | 2026-11-27 | bugfix：「镭射晶格」画面泛白 + 镭射圈过小；bloom 阈值 1.0 去白纱、screen→overlay + 中性灰 ramp、宽幅环带（仅 effect.json，旧包逐字节不变） | [v0-2-1.md](version/v0-2-1.md) | tag `v0.2.1`（单提交，`git rev-parse v0.2.1^{commit}`） |
| v0.2.0 | 2026-11-27 | 中版本：新特效「镭射晶格」（移植 Blender 节点图 BV1UuLU6sEnB）；契约扩展 voronoi 场 + addX/knee 后处理（旧包逐字节不变） | [v0-2-0.md](version/v0-2-0.md) | tag `v0.2.0`（单提交，`git rev-parse v0.2.0^{commit}`） |
| v0.1.2 | 2026-11-27 | bugfix：切特效后表面角色丢失（「模型缺少 web_front 材质」）；角色固化到 userData + 失败回滚 + CDP 切换回归测试 | [v0-1-2.md](version/v0-1-2.md) | tag `v0.1.2`（单提交，`git rev-parse v0.1.2^{commit}`） |
| v0.1.1 | 2026-11-27 | bugfix：闪星函数数值字面量 `105.0.` 致全部 shader 编译失败（卡片空白）；补数值字面量回归测试 + 无头 Chrome 视觉验证 | [v0-1-1.md](version/v0-1-1.md) | tag `v0.1.1`（单提交，`git rev-parse v0.1.1^{commit}`） |
| v0.1.0 | 2026-11-27 | 统一 viewer：模型 × 特效运行时解耦（effect.json → shader 编译）+ 契约文档与编译测试 | [v0-1-0.md](version/v0-1-0.md) | tag `v0.1.0`（单提交，`git rev-parse v0.1.0^{commit}`） |
| v0.0.1 | 2026-11-27 | 架构整改：资产集 → 解耦模型流水线 + 唯一 demo；建立版本回溯体系 | [v0-0-1.md](version/v0-0-1.md) | `2f9d129`（架构）+ tag `v0.0.1`（回溯体系） |

## v0.3.2 — bugfix：「镭射晶格」观感定稿（用户调参烘焙）

- **时间点**：2026-11-30 10:18 +08:00 — v0.3.2 提交（仅特效包数据 + 索引文案 + 文档同 commit，tag `v0.3.2`）。
- **回溯文档**：[docs/archive/version/v0-3-2.md](version/v0-3-2.md)（六回溯点全文，含 v0.3.1→v0.3.2 参数 diff 表）。
- **git commit 信息**：“v0.3.2: 『镭射晶格』观感定稿 —— 用户滑条调参烘焙进 effect.json（randomness 0.24 + viewShift 0.89 + 宽环带满浓度，单环保证有意放宽）”；
  单提交版本，commit 位置以 tag 为锚：`git rev-parse v0.3.2^{commit}`。
- **改动关键路径**：`effects/voronoi-laser/effect.json`（field/ramp/opacity/bloom/description）·
  `effects/index.json`（description 逐字同步）· `README.md` · `demo/README.md` ·
  `docs/archive/version/v0-3-2.md`（新增）· 本日志。
  **compile.js / viewer / 测试代码 / models/* 零改动**；旧 5 包 GLSL 逐字节不变。
- **验证**：编译 **33/33**、切换 **22/22**、调参 **18/18**；无头 Chrome 三截图
  （mega-diancie 正面 / yaw45·pitch30 / mecha-koi yaw−25·pitch15）确认烘焙默认观感：
  宽环带随视角明显滑动、无泛白，极限倾角邻环弧段为用户定稿取向。
- **推送**：`origin/main` + tag → https://github.com/Escapeey/HoloForge。

## v0.3.1 — bugfix：调参单屏布局（滑条栏与渲染区恒同屏）

- **时间点**：2026-11-30 09:26 +08:00 — v0.3.1 提交（demo 样式 + 面板显隐逻辑 + 回归断言 + 文档同 commit，tag `v0.3.1`）。
- **回溯文档**：[docs/archive/version/v0-3-1.md](version/v0-3-1.md)（六回溯点全文，含三档窗口截图结论）。
- **git commit 信息**：“v0.3.1: 调参单屏布局 —— 面板可见时滑杆栏与渲染区同屏（右侧竖栏/窄屏底栏，仅栏内滚动），修复滚动锚定吞首行”；
  单提交版本，commit 位置以 tag 为锚：`git rev-parse v0.3.1^{commit}`。
- **改动关键路径**：`demo/style.css`（body.tuning-open 单屏 grid + 竖栏 + ≤900/≤520 分支 + overflow-anchor:none）·
  `demo/src/main.js`（buildTuning 同步 body 类 + details 自动展开）·
  `tests/viewer-tuning.test.mjs`（17→18 项，新增单屏同屏断言）· `demo/README.md` ·
  `docs/archive/version/v0-3-1.md`（新增）· 本日志。
  **compile.js / effects/* / models/* / index.html 零改动**。
- **验证**：编译 **33/33**、切换 **22/22**、调参 **18/18**；整页截图 1200×900（全滑杆同屏）/
  800×900（左身份右卡 + 底栏，FOIL 首行可见）/ 400×850（选择器 + 卡 + 单列滑栏同屏）。
- **推送**：`origin/main` + tag → https://github.com/Escapeey/HoloForge。

## v0.3.0 — 中版本：特效调参面板（滑条实时重编译，仅内存生效）

- **时间点**：2026-11-27 17:57 +08:00 — v0.3.0 提交（demo 调参面板 + 调参回归测试 + 文档同 commit，tag `v0.3.0`）。
- **回溯文档**：[docs/archive/version/v0-3-0.md](version/v0-3-0.md)（六回溯点全文，含 10 条滑条清单与语义）。
- **git commit 信息**：“v0.3.0: 特效调参面板 —— voronoi 场滑条拖动实时重编译（仅内存生效，不写回 effect.json；恢复默认 + 复制参数）”；
  单提交版本，commit 位置以 tag 为锚：`git rev-parse v0.3.0^{commit}`。
- **改动关键路径**：`demo/index.html`（tuning 折叠面板）· `demo/style.css`（面板栅格与样式）·
  `demo/src/main.js`（tuned 深拷贝 + 60ms 防抖重编译 + 环带 ramp 反解 + reset/copy）·
  `tests/viewer-tuning.test.mjs`（新增 17 项）· `README.md` · `demo/README.md` ·
  `docs/archive/version/v0-3-0.md`（新增）· 本日志。
  **compile.js / effects/* / models/* 零改动**；旧 5 包 GLSL 逐字节不变。
- **验证**：编译测试 **33/33**；切换测试 **22/22**；调参测试 **17/17**（面板显隐、shader 字面量
  真实变化、FOIL 不重置、恢复默认、复制参数、无 shader 错误）；无头 Chrome 两截图
  （frequency 1.2 多环对照 / 宽环带 + 大滑移倾斜视角）确认滑条视觉生效。
- **推送**：`origin/main` + tag → https://github.com/Escapeey/HoloForge（超时需 VPN；v0.2.1/v0.2.2 同待推）。

## v0.2.2 — bugfix：「镭射晶格」放大为超大单环（任何视角只露一段弧）

- **时间点**：2026-11-27 17:44 +08:00 — v0.2.2 提交（仅特效包调参 + 索引文案 + 文档同 commit，tag `v0.2.2`）。
- **回溯文档**：[docs/archive/version/v0-2-2.md](version/v0-2-2.md)（六回溯点全文，含单环保证的几何推导）。
- **git commit 信息**：“v0.2.2: 『镭射晶格』放大为超大单环（frequency 0.3 + viewShift 0.4，任何视角只露同一个圈的一段弧）”；
  单提交版本，commit 位置以 tag 为锚：`git rev-parse v0.2.2^{commit}`。
- **改动关键路径**：`effects/voronoi-laser/effect.json`（field/ramp/opacity/edge 调参）·
  `effects/index.json`（description 同步）· `docs/archive/version/v0-2-2.md`（新增）· 本日志。
  **compile.js / viewer / 测试代码零改动**；旧 5 包 GLSL 逐字节不变。
- **验证**：编译测试 **33/33**；切换测试 **22/22**；无头 Chrome 四截图（mega-diancie 正面 / yaw45·pitch30 /
  yaw−45·pitch−30、mecha-koi）均只有一条宽弧，极限倾角不出现第二环。
- **推送**：`origin/main` + tag → https://github.com/Escapeey/HoloForge（超时需 VPN；v0.2.1 同待推）。

## v0.2.1 — bugfix：「镭射晶格」画面泛白 + 镭射圈过小

- **时间点**：2026-11-27 17:22 +08:00 — v0.2.1 提交（仅特效包调参 + 索引文案 + 文档同 commit，tag `v0.2.1`）。
- **回溯文档**：[docs/archive/version/v0-2-1.md](version/v0-2-1.md)（六回溯点全文，含参数 diff 表与节点图偏差更新）。
- **git commit 信息**：“v0.2.1: 修复『镭射晶格』画面泛白与镭射圈过小（bloom 阈值 1.0 + overlay 中性灰 ramp + 宽幅环带）”；
  单提交版本，commit 位置以 tag 为锚：`git rev-parse v0.2.1^{commit}`。
- **改动关键路径**：`effects/voronoi-laser/effect.json`（bloom/blend/ramp/field/opacity/glints 调参）·
  `effects/index.json`（description 同步）· `docs/archive/version/v0-2-1.md`（新增）· 本日志。
  **compile.js / viewer / 测试代码零改动**；旧 5 包 GLSL 逐字节不变。
- **验证**：编译测试 **33/33**；切换测试 **22/22**（3 模型 × 6 特效，无 shader 错误）；
  无头 Chrome 视觉验证 mega-diancie（白纱消失、彩虹环清晰约卡宽 1/4）、cyber-cat 与 mecha-koi（深底环色鲜明，无回归）。
- **推送**：`origin/main` + tag → https://github.com/Escapeey/HoloForge（超时需 VPN）。

## v0.2.0 — 中版本：新特效「镭射晶格」（移植 Blender 节点图 BV1UuLU6sEnB）

- **时间点**：2026-11-27 11:50 +08:00 — v0.2.0 提交（契约扩展 + 新特效包 + 测试 + 文档同 commit，tag `v0.2.0`）。
- **回溯文档**：[docs/archive/version/v0-2-0.md](version/v0-2-0.md)（六回溯点全文，含节点图→参数精确映射表与偏差表）。
- **git commit 信息**：“v0.2.0: 新特效『镭射晶格』—— 移植 Blender 节点图（voronoi 场 + addX/knee 后处理）”；
  单提交版本，commit 位置以 tag 为锚：`git rev-parse v0.2.0^{commit}`。
- **改动关键路径**：`demo/src/effects/compile.js`（FIELD_TYPES + voronoiGLSL + fieldGLSL 后处理 + 4 参数归一化）·
  `effects/voronoi-laser/effect.json`（新增）· `effects/index.json`（order 6）·
  `tests/effects-compile.test.mjs`（25→33 项）· `docs/effect-json.md`（契约同步）·
  `docs/archive/version/v0-2-0.md`（新增）· 本日志。
- **验证**：编译测试 **33/33**；旧 5 包 GLSL 与 v0.1.2 **逐字节一致**；切换测试 **22/22**（3 模型 × 6 特效，无 shader 错误）；
  无头 Chrome 视觉验证 cyber-cat（彩虹镭射环绕、主体可读）与 mega-diancie（正常渲染，浅色底 screen 提白属忠实特性）。
- **推送**：`origin/main` + tag → https://github.com/Escapeey/HoloForge（超时需 VPN）。

## v0.1.2 — bugfix：切特效后表面角色丢失（「模型缺少 web_front 材质」）

- **时间点**：2026-11-27 10:55 +08:00 — v0.1.2 提交（修复 + 切换回归测试 + 文档同 commit，tag `v0.1.2`）。
- **回溯文档**：[docs/archive/version/v0-1-2.md](version/v0-1-2.md)（六回溯点全文）。
- **git commit 信息**：“v0.1.2: 修复切特效后表面角色丢失（『模型缺少 web_front 材质』）”；
  单提交版本，commit 位置以 tag 为锚：`git rev-parse v0.1.2^{commit}`。
- **改动关键路径**：`demo/src/main.js`（userData.surface 固化 + 回滚 + 文案）· `tests/viewer-switch.test.mjs`（新增，CDP 驱动无头 Chrome 的切换矩阵）· `README.md` · `demo/README.md` · `docs/architecture.md`（同步）· `docs/archive/version/v0-1-2.md`（新增）· 本日志。
- **验证**：修复前切换测试复现用户报错（11 失败）；修复后切换测试 **19/19**（3 模型 × 5 特效 + 模型切换，无 shader 错误）、编译测试 25/25、`node --check` 通过。
- **推送**：`origin/main` + tag → https://github.com/Escapeey/HoloForge（超时需 VPN）。

## v0.1.1 — bugfix：闪星函数字面量致 shader 编译失败（卡片空白）

- **时间点**：2026-11-27 10:40 +08:00 — v0.1.1 提交（修复 + 回归测试 + 文档同 commit，tag `v0.1.1`）。
- **回溯文档**：[docs/archive/version/v0-1-1.md](version/v0-1-1.md)（六回溯点全文，含可复用的无头 Chrome 验证命令）。
- **git commit 信息**：“v0.1.1: 修复闪星函数字面量 '105.0.' 致全部 shader 编译失败（卡片渲染空白）”；
  单提交版本，commit 位置以 tag 为锚：`git rev-parse v0.1.1^{commit}`。
- **改动关键路径**：`demo/src/effects/compile.js`（starGLSL 删多余 `.`，1 行）· `tests/effects-compile.test.mjs`（glslSanity 新增数值字面量回归断言）· `docs/archive/version/v0-1-1.md`（新增）· 本日志。
- **验证**：编译测试 25/25；无头 Chrome（SwiftShader）截图 + 控制台日志：修复前空白 → 修复后 5 组模型×特效组合全部完整渲染、shader 错误 0。v0.1.0 的「浏览器视觉验证」遗留就此闭环。
- **推送**：`origin/main` + tag → https://github.com/Escapeey/HoloForge（超时需 VPN）。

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