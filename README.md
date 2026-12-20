# SenrenBanka Custom Mode

![Version](https://img.shields.io/badge/version-v0.5.5-7c3aed)
![Game](https://img.shields.io/badge/Steam%20AppID-1144400-1b2838)
![Engine](https://img.shields.io/badge/Kirikiri%20Z-1.2.0.3%20%7C%20TJS2%202.4.28-0ea5e9)
![Editor](https://img.shields.io/badge/Editor-Python%203.12%20%2B%20ES%20Modules-10b981)
![License](https://img.shields.io/badge/license-MIT-blue)

面向 Steam 正版《千恋＊万花》（AppID `1144400`）的无损自定义剧情 MOD 运行时与 Web 可视化剧情编辑器。

通过官方用户配置 `%APPDATA%\YuzuSoft\SenrenBanka\senrenbanka.cfu` 的 `startup=` 引导机制挂载自定义模式，**原版游戏目录与原版存档全程只读、零修改**。运行时直接调用游戏已挂载的立绘差分、背景/CG、BGM/SE/语音、对话框与字体资源，**绝不提取、复制或重打包任何官方素材**。

---

## 核心特性

### 1. 运行时 MOD 引擎（`SenrenBankaCustomMod/`）
- **无损动态引导**：通过 `System.getArgument("-startup")` 动态推断 `modRoot`（零硬编码路径），先链式拉起原版游戏，再隔离挂载 MOD；标题界面按 `F9` 或点击右上角按钮即可进入。
- **完整剧情与指令引擎**：支持 **16 类剧情指令**、标签索引、变量系统（`local`/`global`、`int`/`real`/`String`/`bool`、算术与 `toggle` 运算）、嵌套复合条件（`all`/`any`/`not`）、选项分支/锁定/隐藏/取消以及 200 步防死循环保护。
- **视听与原生 UI 复用**：
  - 6 种场景转场（`fade_in` / `fade_out` / `crossfade` / `dissolve` / `flash` / `shake`）与 4 种缓动。
  - 直接复用官方 `.tlg` 立绘合成、`.pimg` 多层 CG、背景与思源黑体字体；复刻官方中文对话框、Backlog、选项按钮与快捷底栏。
  - 独立 BGM 淡入淡出 / 16 并发 SE 池 / Voice 播放与重播，自动静音并在退出时恢复原版 BGM。
- **独立存档系统**：与原版存档完全隔离，支持 **12 个常规槽位 + `quick` + `auto`**、`320×180` 缩略图、原子校验写入，以及坏档/版本不兼容隔离保护。
- **内置双路线 Demo**：6 幕原创分支剧情（68 节点、10 标签，朝武芳乃 & 丛雨双路线双结局），开箱即玩。

### 2. Web 可视化剧情编辑器（`editor/`）
- **节点画布与撤销栈**：Python 3.12 标准库后端（默认仅监听 `127.0.0.1:18450`）+ 原生 HTML/CSS/ES Modules 前端，支持 16 类指令节点 SVG 贝塞尔连线、端口吸附校验、框选多选、缩放平移、自动分支列排列、小地图、引用影响删除保护及深度 100 的撤销/重做栈。
- **双文件隔离契约**：严格区分纯运行时剧本 `story.json`（**UTF-8 with BOM**，校验器拦截任何编辑器污染字段）与画布元数据 `story.editor.json`（坐标、视口、折叠与断点）。
- **三栏原版素材工作室**：内置 623 条原版素材虚拟索引（分页/排序/中·日·ID 别名搜索、15 名角色四级关联浏览、隔离收藏与最近使用），支持画布拖拽绑定与受控 **KiriKiriZ 实时预览桥接**（真 32-bit RGBA 透明合成 PNG 流与音频试听，对 `metadata_only` 记录严格返回 HTTP `422`）。
- **16:9 Web 模拟预览与调试器**：直接运行内存中尚未保存的剧情，1:1 对齐运行时语义，支持从任意节点启动、单步、继续、暂停、回退一步、断点与四标签调试器（变量监视 / 执行轨迹 / 断点 / 错误与 Steam 报告）。
- **受控 Steam 实机测试运行器**：自动生成独立 `_steam_preview_*` 临时副本，经 `steam://rungameid/1144400` 实机跑完剧情、抓图并强制清理与恢复配置。

---

## 界面预览

| Web 可视化剧情编辑器主界面（节点画布 / 素材库 / 属性面板） | 16:9 剧情模拟预览与变量调试器 |
| :---: | :---: |
| ![Web 可视化剧情编辑器主界面](editor/tests/shots_step5/editor_stage5_5_e2e_final.png) | ![16:9 剧情模拟预览与变量调试器](editor/tests/shots_step5/editor_stage5_5_preview_ending.png) |

---

## 环境要求

- **游戏本体**：Steam 正版《千恋＊万花》（AppID `1144400`，含官方补丁）
  - 引擎：`Kirikiri Z 1.2.0.3` / `TJS2/2.4.28` / `x86-32` / `1920×1080`
  - 编辑器与启动脚本会只读读取 Windows 注册表与 Steam `libraryfolders.vdf` 自动探测安装目录，也可通过 `-SteamGameDir` 或 `SENRENBANKA_GAME_DIR` 指定。
- **操作系统**：Windows + PowerShell 5.1
- **Python**：Python 3.12（后端服务仅使用标准库；如需启用 KiriKiriZ 实时预览桥接的 PNG 解码，请安装可选依赖 `Pillow`）
- **Node.js**：可选，仅用于运行前端纯 JS 单元测试

---

## 快速开始

### 1. 克隆仓库

```powershell
git clone https://github.com/RainbowYexo/SenrenBanka-Custom-Mode.git
cd SenrenBanka-Custom-Mode
```

### 2. 方式一：使用统一启动脚本（推荐）

1. **启动 Web 可视化剧情编辑器**（自动检查 Python、探测端口、后台独立启动并打开浏览器 `http://127.0.0.1:18450/`）：
   ```powershell
   .\start_editor.ps1
   ```
   常用参数：
   ```powershell
   .\start_editor.ps1 -Port 18450 -NoBrowser
   .\start_editor.ps1 -SteamGameDir "<你的 Steam 库路径>\steamapps\common\SenrenBanka"
   ```
2. **启动 Steam 正版游戏并自动核验 MOD 配置**：
   ```powershell
   .\start_game.ps1 -Mode Normal
   ```
   - 启用原版素材实时透明预览与音频试听桥接：`.\start_game.ps1 -Mode PreviewBridge`
   - 开启官方调试控制台日志：`.\start_game.ps1 -Mode Normal -DebugLog`
   - 仅检查配置不启动游戏：`.\start_game.ps1 -DryRun`
3. 进入原版标题界面后，按 **`F9`** 或点击右上角 **「自定义模式 (F9)」** 即可进入自定义剧情 Demo。
4. **安全停止 Web 编辑器**（校验命令行防止误杀其他 Python 进程，并自动清理临时 IPC）：
   ```powershell
   .\stop_editor.ps1
   ```

### 3. 方式二：手动启用与启动

```powershell
.\enable_mod.ps1             # 启用静默 MOD 入口（自动备份原始 senrenbanka.cfu）
.\enable_mod.ps1 -DebugLog   # 开启官方调试控制台日志
Start-Process "steam://rungameid/1144400"
```

> **重要**：Steam 启动必须走 `steam://rungameid/1144400` 协议；直接运行 `SenrenBanka.exe` 会因 SteamAPI 重启检查返回退出码 `53`。

### 4. 游戏内常用快捷键

| 按键 / 操作 | 功能 |
| :--- | :--- |
| `F9` / 标题页右上角按钮 | 从原版标题界面进入自定义模式 |
| `左键` / `Space` / `Enter` | 推进对话 / 快速补全 / 确认选项 |
| `↑` / `↓` | 切换分支选项（自动跳过锁定项） |
| `P` | 暂停 / 恢复 |
| `H` | 隐藏 / 显示对话框 UI |
| `ESC` / `右键` | 关闭当前面板或退出自定义模式并返回原版标题界面 |

### 5. 禁用与无损还原

```powershell
.\stop_editor.ps1
.\disable_mod.ps1
```

`disable_mod.ps1` 会从备份恢复原始 `senrenbanka.cfu` 并自动校验 SHA-256。原版游戏目录与 `savedata` 从未被修改。

---

## 架构与目录结构

```mermaid
flowchart LR
    EditorUI["Web 前端 (ES Modules)"] --> Server["editor/server/server.py"]
    Server --> StoryAPI["story_api.py / validator.py"]
    Server --> AssetAPI["asset_api.py"]
    Server --> BridgePy["preview_bridge.py"]
    Server --> Runner["steam_test_runner.py"]
    BridgePy <-->|"唯一 %TEMP% IPC"| BridgeTjs["AssetPreviewBridge.tjs (KiriKiriZ)"]
    BridgeTjs --> OrigAdapter["OriginalAssetAdapter.tjs"]
    Runner -->|"steam://rungameid/1144400"| SteamGame["正版《千恋＊万花》(只读)"]
    SteamGame --> Startup["bootstrap/startup.tjs"]
    Startup --> Loader["loader.tjs / compatibility.tjs"]
    Loader --> Main["scripts/main.tjs"]
    Main --> Core["StoryEngine / Variable / Wait / Audio / Scene / Char / Dlg / Choice / UI / SaveManager"]
    Core --> OrigAdapter
```

```text
SenrenBanka-Custom-Mode/
├── start_editor.ps1 / stop_editor.ps1 / start_game.ps1   # 统一启动、停止与模式切换脚本
├── enable_mod.ps1 / disable_mod.ps1                      # 安全启用与 SHA-256 还原脚本
├── tools/build_release_package.py                        # 干净可交付包构建与安全审计工具
├── editor/                                               # Web 可视化剧情编辑器 (v0.5.5)
│   ├── server/                                           # Python 标准库后端、预览桥接与实机测试运行器
│   ├── frontend/                                         # 原生 HTML/CSS/ES Modules 前端
│   ├── schemas/                                          # story.schema.json / story_editor.schema.json
│   └── tests/                                            # Node.js / Python 自动化测试套件与验证截图
├── SenrenBankaCustomMod/                                 # 游戏运行时 MOD
│   ├── bootstrap/                                        # 动态根目录引导（startup / compatibility / loader）
│   ├── engine/                                           # 剧情、变量、等待、渲染、原版适配、音频、UI、存档与桥接
│   ├── scripts/main.tjs                                  # 自定义模式主入口 (v0.5.5)
│   ├── stories/                                          # manifest.json 与原创剧情包（含正式双路线 demo）
│   ├── assets/                                           # 原版虚拟索引 original_asset_catalog.json 与隔离目录
│   ├── config/                                           # mod.json（个人 cfu 备份已 gitignore）
│   ├── saves/                                            # 独立存档目录（存档文件已 gitignore）
│   └── diagnostics/                                      # 实机测试脚本、日志与桥接启动器
├── docs/                                                 # 架构文档、Schema 规范与各阶段报告
├── PROJECT_HANDOFF.md                                    # 项目交接与技术基线文档
├── CHANGELOG.md                                          # 版本变更记录
└── LICENSE                                               # MIT 开源许可证
```

### 文档导航

| 文档 | 说明 |
| :--- | :--- |
| [`editor/README.md`](./editor/README.md) | Web 编辑器使用说明、可选环境变量与测试命令 |
| [`docs/STORY_SCHEMA.md`](./docs/STORY_SCHEMA.md) | 16 类剧情指令 JSON Schema 规范 |
| [`docs/EDITOR_ARCHITECTURE.md`](./docs/EDITOR_ARCHITECTURE.md) | 编辑器服务端架构、双文件契约与安全沙盒 |
| [`docs/NODE_EDITOR_ARCHITECTURE.md`](./docs/NODE_EDITOR_ARCHITECTURE.md) | 节点画布图模型、对账与撤销/重做设计 |
| [`docs/ASSET_BROWSER_ARCHITECTURE.md`](./docs/ASSET_BROWSER_ARCHITECTURE.md) | 原版素材数据库与 KiriKiriZ 预览桥接架构 |
| [`docs/PREVIEW_DEBUGGER_ARCHITECTURE.md`](./docs/PREVIEW_DEBUGGER_ARCHITECTURE.md) | Web 模拟预览引擎、调试器与 Steam 运行器架构 |
| [`docs/STAGE5_STEP5_REPORT.md`](./docs/STAGE5_STEP5_REPORT.md) | `v0.5.5` 最终整合、全面 QA 与交付报告 |
| [`PROJECT_HANDOFF.md`](./PROJECT_HANDOFF.md) | 完整模块接口表、TJS2 约束与跨会话交接文档 |
| [`CHANGELOG.md`](./CHANGELOG.md) | 全阶段变更历史 |

---

## 测试与本地打包

### 运行自动化测试

```powershell
# Node.js 纯前端模型与预览引擎测试（基线：23/23 PASS）
node --test editor/tests/test_preview_engine.mjs editor/tests/test_asset_binding.mjs editor/tests/test_node_editor_model.mjs

# Python 后端、校验器、素材检索与安全性测试（基线：31/31 OK）
python -m unittest discover -s editor/tests -v
```

### 最新基线验证状态（`v0.5.5`）

- **自动化综合套件**：`54/54 PASS`（Node.js `23/23` + Python `31/31`，日志见 [`editor/tests/stage5_step5_test.log`](./editor/tests/stage5_step5_test.log)）
- **Steam 实机 TJS2 测试**：`66/66 PASS`（独立存档 `19/19` + 重启恢复 `4/4` + 引擎回归 `24/24` + 双路线集成 `19/19`）
- **受控 Steam 实机测试运行器**：双路线 `2/2 EXITED_CLEANLY`（全自动清理与配置还原）
- **真实浏览器 + 在线预览桥接 QA**：`0` 控制台错误、`0` HTTP >= 400 错误

### 构建干净可交付包

```powershell
python tools/build_release_package.py --version 0.5.5
```

会在项目根目录生成通过三重安全审计（禁止扩展名 / 私密配置与存档 / 硬编码个人路径）的干净交付目录 `SenrenBankaCustomMod_0.5.5/`（已加入 `.gitignore`）。

---

## 开发与编码规范

- **`.tjs` 脚本编码**：所有 `.tjs` 文件必须保存为 **UTF-16LE with BOM**（`\xFF\xFE`）；禁止 `finally` 块与 `"\ufeff"`；`Layer.drawText` 颜色为 24 位 `0xRRGGBB`；`Layer` 子类内创建临时层须使用 `new global.Layer(...)`。
- **运行时 `.json` 编码**：所有供 KiriKiriZ 读取的 `.json` 文件（如 `story.json`、`manifest.json`、`mod.json`）必须保存为 **UTF-8 with BOM**（`\xEF\xBB\xBF`）。
- **双文件隔离**：禁止将画布坐标、视口、断点或临时预览 URL 写入 `story.json`；实验与测试请使用「复制副本」功能，勿直接改坏正式 `demo/story.json`。
- **推荐外部自定义素材格式**：图片 `PNG` / `JPEG`（不支持 `WebP`）；音频 `OGG` / `OPUS` / `WAV`（不支持 `MP3`）。
- **零硬编码路径**：运行时 `.tjs`、后端 `.py` 与根目录 `.ps1` 中严禁硬编码个人用户名、盘符或固定工作区路径。

---

## 已知限制

1. **Web 模拟预览 ≠ KiriKiriZ 实机渲染**：Web 预览用于快速验证剧情逻辑、变量与断点；字体排版、转场帧率与官方 UI 像素级效果须以 Steam 实机测试为准。
2. **仅已验证素材允许桥接预览**：数据库 581 条 `metadata_only` 记录保持严格 HTTP `422` 拦截，避免虚假预览。
3. **前端暂无「删除剧情」按钮**：后端已支持 `DELETE /api/stories/<id>`（硬拦截保护 `demo`），前端 UI 待后续按需补齐。
4. **旧字段与遗留模块**：`WaitManager.handleWait` 仅读取 `node.duration`（未兼容旧示例字段 `ms`）；`CharacterManager` `action: "move"` 动画及选项 `set` 的 `valueVar`/`valueScope` 尚未扩充；早期 `OriginalAudioPreview.tjs` 已不再加载且被打包脚本排除。

---

## 版权声明、免责声明与开源许可

- 本项目为非官方粉丝自制技术研究与创作工具，与《千恋＊万花》著作权方 **Yuzusoft（柚子社）**、发行商 **NekoNyan Ltd.** 及 **Steam / Valve** 没有任何隶属或合作关系。
- 本仓库**不包含**任何官方游戏可执行文件、DLL、XP3 归档、立绘、CG、背景、BGM、音效、语音或官方脚本；使用前请自行通过 Steam 购买正版《千恋＊万花》（AppID `1144400`）。
- 运行时仅通过合法安装的本地游戏环境调用已挂载资源，严格保持官方游戏目录与原版存档只读。
- 本仓库中的原创代码、工具与文档基于 [MIT License](./LICENSE) 开源。
