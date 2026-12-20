# Stage 5-5 最终整合、全面 QA 与正式交付报告 (`STAGE5_STEP5_REPORT.md`)

> **项目**：SenrenBanka Custom Mode（Steam 正版《千恋＊万花》，AppID `1144400`）  
> **发布版本**：`0.5.5`  
> **完成日期**：2026-12-20  
> **上一基线提交**：`cb1936a`（`feat(editor): implement Stage 5-4 story preview, simulator and debugger`）

---

## 1. 完成的功能

Stage 5-5 在不重写稳定核心、不破坏 Git 历史、不修改任何官方游戏文件的前提下，完成了全链路整合、可移植性加固、端到端 QA 与干净可交付包构建：

1. **全链路消除硬编码个人路径 & 版本统一至 `0.5.5`**
   - `SenrenBankaCustomMod/bootstrap/startup.tjs` 与 `diagnostics/run_preview_bridge.tjs` 通过 `System.getArgument("-startup")` 动态推断 `modRoot`。
   - `StoryEngine.tjs`、`SaveManager.tjs` 移除默认硬编码路径，`scripts/main.tjs` 与 `config/mod.json` 版本同步至 `0.5.5`。
   - `editor/server/config.py` 新增环境变量覆盖（`SENRENBANKA_WORKSPACE`、`SENRENBANKA_GAME_DIR`、`SENRENBANKA_PREVIEW_IPC_DIR`）以及基于 Windows 注册表 + `libraryfolders.vdf` 的只读 Steam 目录自动探测。
   - `editor/frontend/index.html` 与 `editor/frontend/components/toolbar.js` UI 徽章同步至 `v0.5.5`。
2. **IPC 与服务端安全加固**
   - `PREVIEW_IPC_DIR` 按工作区哈希与进程 PID 唯一隔离（`%TEMP%/SenrenBankaEditorPreview_<hash>_<pid>`）。
   - `preview_bridge.py` 新增 `cleanup_stale_ipc_dirs()` 启动自动清理陈旧目录、`atexit` 退出清理自身 IPC 与提示文件；`server.py` 新增 `POST /api/assets/preview/shutdown`。
   - `server.py` 默认强制拒绝非回环监听地址（`127.0.0.1` / `localhost` / `::1`），除非显式传 `--allow-non-loopback`。
   - `steam_test_runner.py` 改为动态注入 `mod_root_posix`、自动探测 Steam 目录及独立 per-PID 临时目录并自动收尾清理。
3. **统一启动/停止脚本**
   - `start_editor.ps1`：检查 Python、检测端口冲突、采用无句柄继承的 `subprocess.Popen(close_fds=True, DETACHED_PROCESS|CREATE_NEW_PROCESS_GROUP|CREATE_NO_WINDOW)` 启动、轮询 `/api/health`、记录精确 PID 与 IPC 目录元数据并自动打开浏览器。
   - `stop_editor.ps1`：核对目标 PID 的命令行特征后再结束进程，**绝不误杀其他 Python 进程**，并清理记录的临时 IPC 目录与提示文件。
   - `start_game.ps1`：只读探测 Steam 目录、支持 `-Mode Normal|PreviewBridge`、`-DebugLog` 与 `-DryRun`，复用现有 `enable_mod.ps1`。
4. **本地可交付包构建与自检工具**
   - `tools/build_release_package.py` 生成 `SenrenBankaCustomMod_0.5.5/`，自动剔除官方资源、私密配置、存档、日志、缓存及未压缩 BMP，并对输出目录执行扩展名、私密文件与硬编码路径三重审计。

---

## 2. 实际项目架构

```text
Senrenbanka/
├── start_editor.ps1 / stop_editor.ps1 / start_game.ps1
├── enable_mod.ps1 / disable_mod.ps1
├── tools/build_release_package.py
├── editor/                               # Python 3.12 标准库后端 + 原生 ES Modules 前端
│   ├── server/
│   │   ├── config.py                     # 可移植路径探测、目录白名单、唯一 IPC 与回环校验
│   │   ├── validator.py                  # 全 16 类指令与污染字段拦截
│   │   ├── story_api.py                  # story.json (UTF-8 BOM) / story.editor.json 双文件原子读写
│   │   ├── asset_api.py                  # 623 条原版索引检索、四级角色、收藏/最近
│   │   ├── preview_bridge.py             # 受控 KiriKiriZ 预览桥接 + 真 RGBA PNG 流 + 422 拦截
│   │   ├── steam_test_runner.py          # 独立副本 Steam 实机测试运行器
│   │   └── server.py                     # ThreadingHTTPServer REST API
│   ├── frontend/
│   │   ├── js/                           # graph_model, history, store, api, asset_browser, app
│   │   ├── js/preview/                   # preview_state, engine, bridge, renderer, controls
│   │   └── components/                   # toolbar, asset_browser, node_workspace, property_panel, diagnostics_panel
│   ├── schemas/                          # story.schema.json / story_editor.schema.json
│   └── tests/                            # JS/Python 测试套件与截图
├── SenrenBankaCustomMod/                 # 游戏运行时 MOD
│   ├── bootstrap/                        # startup.tjs (动态 modRoot), compatibility.tjs, loader.tjs
│   ├── engine/                           # Story/Variable/Wait/Audio/Render/Scene/Char/Dlg/Choice/UI/Save/PreviewBridge
│   ├── scripts/main.tjs                  # 自定义剧情模式主入口 (v0.5.5)
│   ├── stories/manifest.json & demo/     # 6 幕双路线正式 Demo (68 节点, 10 标签)
│   ├── assets/original_asset_catalog.json
│   ├── config/mod.json
│   └── diagnostics/                      # 实机测试与桥接启动器
└── docs/                                 # 架构文档与各阶段报告
```

---

## 3. 模块依赖关系

```mermaid
flowchart LR
    EditorUI["Web 前端 (ES Modules)"] --> Server["editor/server/server.py"]
    Server --> StoryAPI["story_api.py / validator.py"]
    Server --> AssetAPI["asset_api.py"]
    Server --> BridgePy["preview_bridge.py"]
    Server --> Runner["steam_test_runner.py"]
    BridgePy <-->|"唯一 %TEMP% IPC"| BridgeTjs["AssetPreviewBridge.tjs (KiriKiriZ)"]
    BridgeTjs --> OrigAdapter["OriginalAssetAdapter.tjs"]
    Runner -->|"steam://rungameid/1144400"| SteamGame["正版千恋＊万花 (只读)"]
    SteamGame --> Startup["bootstrap/startup.tjs"]
    Startup --> Loader["loader.tjs / compatibility.tjs"]
    Loader --> Main["scripts/main.tjs"]
    Main --> Core["StoryEngine / Variable / Wait / Audio / Scene / Character / Dialogue / Choice / OriginalUi / SaveManager"]
    Core --> OrigAdapter
```

---

## 4. 全部测试结果与可复核证据

| 测试范围 | 证据 / 日志 | 结果 |
| :--- | :--- | :--- |
| **自动化综合测试（Node.js + Python）** | `editor/tests/stage5_step5_test.log` | **54/54 PASS**（JS `23/23` + Python `31/31`） |
| **真实浏览器 + 在线预览桥接 QA（Parts A–D）** | `editor/tests/shots_step5/editor_stage5_5_e2e_final.png`、`editor_stage5_5_preview_ending.png` | **19/20 PASS** + 宿主机代删 `_s5_5_qa_copy` 完成；**0 控制台错误**、**0 HTTP >= 400** |
| **Part E：独立存档系统实机测试** | `SenrenBankaCustomMod/diagnostics/stage4_step5_save_test.log` | **PASS=19 FAIL=0**（`alloc=13 free=13 active=0`, `bgmVol=100000`） |
| **Part E：重启后读档恢复实机测试** | `SenrenBankaCustomMod/diagnostics/stage4_step5_restart_test.log` | **PASS=4 FAIL=0**（`alloc=6 free=6`, `baseChildren=10->10`） |
| **Part F：解耦引擎回归测试** | `SenrenBankaCustomMod/diagnostics/engine_regression_test.log` | **PASS=24 FAIL=0** |
| **Part F：项目双路线集成实机测试** | `SenrenBankaCustomMod/diagnostics/stage4_step4_integration.log` | **PASS=19 FAIL=0**（`alloc=12 free=12 active=0`, `bgmVol=100000`） |
| **Part F：受控 Steam 实机测试运行器（双路线）** | `SenrenBankaCustomMod/diagnostics/stage5_step5_steam_runner.log` | **2/2 `EXITED_CLEANLY`**（芳乃 `10.08s` / 丛雨 `10.65s`，清理全 `True`） |
| **Part F：正常 `startup.tjs` 动态根路径启动** | `SenrenBankaCustomMod/logs/mod.log` | `bootstrap start (0.5.5)`、`modRoot` 动态识别正常 |

### 安全性与完整性核验

- **官方 Steam 游戏目录**：`85/85` 文件 **0 缺失、0 大小变化、0 多余文件**（注：`baseline_files.json` 中 `plugin` 为目录条目，`size` 反映目录元数据）。
- **正式 Demo**：`SenrenBankaCustomMod/stories/demo/story.json` 字节零修改（`13985` 字节，UTF-8 with BOM `efbbbf`）。
- **残留清理**：`_steam_preview_*` 副本 `0` 个、临时 `SenrenBankaEditorPreview*` IPC 目录 `0` 个、`18450` 端口已关闭、`SenrenBanka.exe` 进程 `0` 个。

---

## 5. 已知限制

1. **Web 模拟预览 ≠ KiriKiriZ 实机渲染**：Web 预览用于快速调试剧情逻辑、变量与断点；字体排版、转场帧率与官方 UI 像素级效果须以 Steam 实机测试为准。
2. **仅 `render_verified` / `load_verified` / `path_verified` 素材允许桥接预览**：数据库 581 条 `metadata_only` 记录保持严格 HTTP `422` 拦截，避免虚假预览。
3. **前端暂无「删除剧情」按钮**：阶段 5-5 已支持后端 `DELETE /api/stories/<id>`（保护 `demo`），前端删除 UI 可在后续迭代按需补齐。
4. **早期遗留文件**：`OriginalAudioPreview.tjs` 仍留在仓库历史中，主程序不加载，且已被 `build_release_package.py` 从交付包中排除。
5. **非目标功能边界**：`WaitManager.handleWait` 旧示例字段 `ms`、`CharacterManager` `action: "move"` 动画以及选项 `set` 数组的 `valueVar`/`valueScope` 未在本阶段扩充。

---

## 6. 启动与使用方法

1. **启动 Web 编辑器**：`.\start_editor.ps1`（浏览器打开 `http://127.0.0.1:18450/`）。
2. **可选启动原版素材实时预览桥接**：`.\start_game.ps1 -Mode PreviewBridge`。
3. **编辑与调试**：在画布编辑节点与分支 → 拖拽素材库已验证资源绑定节点 → `运行预览` 使用断点/单步/回退调试双路线 → `Steam 实机测试` 自动创建副本验证并清理。
4. **游玩正式 MOD**：`.\start_game.ps1 -Mode Normal` → 进入标题界面按 `F9` 或点击「自定义模式 (F9)」。
5. **关闭编辑器**：`.\stop_editor.ps1`。

---

## 7. 禁用与还原方法

```powershell
.\stop_editor.ps1
.\disable_mod.ps1
```

`disable_mod.ps1` 会从 `SenrenBankaCustomMod/config/senrenbanka.cfu.orig` 还原原始用户配置并自动校验 SHA-256（`C1E924F89CFDB91EE242E02C02B9DCB97B6B5AF37C1FC597D3B78A02CD40D028`）。原版游戏目录与 `savedata` 从未被修改，无需验证完整性即可恢复原版行为。

---

## 8. Git 提交记录

- 阶段 5-4 基线：`cb1936a`（`feat(editor): implement Stage 5-4 story preview, simulator and debugger`）
- 阶段 5-5 正式提交：`release(v0.5.5): complete Stage 5-5 integration, QA, launch scripts and delivery package`（提交于本报告写入后，具体短哈希见 `git log -n 1 --oneline`）。

---

## 9. 本地交付包路径

- 目录：`SenrenBankaCustomMod_0.5.5/`（已加入 `.gitignore`，可通过 `python tools/build_release_package.py --version 0.5.5` 随时重建）。
- 审计结果：0 官方游戏二进制/资源（`.xp3`/`.tlg`/`.pimg`/`.opus`/`.exe`/`.dll`）、0 私密配置与存档（`senrenbanka.cfu*`/`saves/*`/`editor/data/*`）、0 临时/缓存/大 BMP 文件、0 硬编码个人路径。

---

## 10. 后续维护建议

1. 制作新原创剧情时优先使用 **「复制副本」** 基于 `demo` 或「新建项目」独立开发，保持 `story.json`（UTF-8 BOM）与 `story.editor.json` 双文件分离。
2. 每次变更后运行 `node --test` 与 `python -m unittest discover -s editor/tests -v`，涉及引擎/素材时补充 Steam 实机回归。
3. 如需打包分享 MOD，仅分发 `SenrenBankaCustomMod_0.5.5/`（或重新运行 `build_release_package.py`），绝不包含任何从官方 XP3 提取的素材。
