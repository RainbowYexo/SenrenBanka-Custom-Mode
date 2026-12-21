# SenrenBanka Story Editor（阶段 5-5，v0.5.5）

基于 Python 3.12 标准库 + 原生 HTML/CSS/ES Modules 的本地可视化剧情节点编辑器、原版素材浏览器与实时预览调试器，直接读写 `SenrenBankaCustomMod/stories/<id>/story.json`（保留 **UTF-8 with BOM**），并将画布布局、断点与收藏偏好严格隔离。

## 启动与停止

推荐使用项目根目录统一脚本：

```powershell
.\start_editor.ps1           # 检查 Python、探测 Steam 目录、后台启动并打开浏览器
.\stop_editor.ps1            # 仅停止自身启动的编辑器进程并清理临时 IPC
```

如需在素材库中实时预览原版 XP3 立绘/背景/CG 与音频，可运行：

```powershell
.\start_game.ps1 -Mode PreviewBridge
```

也可直接调用服务端（默认仅允许回环地址 `127.0.0.1`）：

```powershell
python editor/server/server.py --host 127.0.0.1 --port 18450
```

### 可选环境变量（零硬编码支持）

- `SENRENBANKA_WORKSPACE`：覆盖工作区根目录（默认自动取项目根目录）
- `SENRENBANKA_GAME_DIR`：覆盖 Steam《千恋＊万花》目录（默认自动从注册表与 `libraryfolders.vdf` 探测，也可在 `editor/data/settings.json` 配置 `steamGameDir`）
- `SENRENBANKA_PREVIEW_IPC_DIR`：覆盖临时 IPC 通信目录（默认按工作区哈希与 PID 自动隔离）

## 功能概览

- **后台游戏自动无感连接 & 设置开关**：在 **「设置 → 引擎与 MOD」** 中提供 **实机渲染桥接开关**、`后台未运行时自动拉起引擎` 与 **MOD 启用/禁用开关**（安全调用 `enable_mod.ps1` / `disable_mod.ps1` 并校验 SHA-256）；只要已启用 MOD 的《千恋＊万花》在后台运行，编辑器无需重启或重拉 Steam 即可自动以 `mode=embedded` 连接（关闭桥接仅断开连接，不会关闭运行中的游戏）。
- **自动后台 KiriKiriZ 实机渲染**：打开编辑器后自动只读校验 Steam 正版《千恋＊万花》安装，若游戏未运行且开启自动拉起，则在后台拉起 `run_preview_bridge.tjs`（静音标题页 BGM、离屏挂起，并在首个心跳后自动将 `senrenbanka.cfu` 还原为启动前状态），16:9 实时预览直接显示真实游戏舞台（离线或启动中诚实回退模拟占位）。
- **正版官方素材自动引入**：验证通过后自动同步 **617/617** 条官方虚拟路径与 **10/10** 名官方角色（含完整服装与表情差分 `standSpec`），缓存仅写入 Git 忽略的 `editor/data/official_verified_assets.json`（零提取/零拷贝官方 XP3 二进制）。
- 点击顶栏 **「运行」** 或画布 **「从此预览」** 即可对内存中尚未保存的剧情运行预览与断点调试。
- 在预览窗口内点击 **「Steam 实机测试」** 会自动创建独立副本、通过 Steam 协议实机跑完剧情、抓取截图并自动清理还原配置。
- 关闭编辑服务时自动关闭后台渲染引擎并清理临时 IPC 与提示文件。

## 目录结构

```text
editor/
├── server/
│   ├── config.py             # 可移植路径探测、目录白名单、唯一 IPC 配置与回环校验
│   ├── validator.py          # 全 16 类指令与污染字段校验器
│   ├── asset_api.py          # 原版素材分页检索、四级角色、收藏/最近与自定义扫描
│   ├── official_assets.py    # 正版只读校验、617 路径与 10 角色官方元数据自动同步缓存
│   ├── preview_bridge.py     # 自动后台 KiriKiriZ 桥接、CFU 自动还原、整帧实机渲染 LRU 缓存与 RGBA PNG 内存流
│   ├── steam_test_runner.py  # 受控 Steam 实机测试运行器（独立副本 + 自动清理）
│   ├── story_api.py          # 双文件原子读写与安全副本克隆
│   └── server.py             # ThreadingHTTPServer REST API（含 /api/official/* 与 /api/preview/stage）
├── frontend/
│   ├── index.html            # LetsGal Studio 风格单行顶栏 + 多工作台壳层
│   ├── css/editor.css        # 明暗双模式 × 5 套界面配色设计系统
│   ├── js/
│   │   ├── {api.js, asset_browser.js, graph_model.js, script_model.js, history.js, store.js, app.js}
│   │   └── preview/{preview_state, preview_engine, preview_bridge, preview_renderer, preview_controls}.js
│   └── components/{top_nav, script_workspace, inspector_drawer, assets_workspace, narrative_map, debug_workspace, settings_workspace, command_palette, toolbar, asset_browser, node_workspace, property_panel, diagnostics_panel}.js
├── schemas/
│   ├── story.schema.json
│   └── story_editor.schema.json
└── tests/
    ├── test_preview_engine.mjs
    ├── test_asset_binding.mjs
    ├── test_node_editor_model.mjs
    ├── test_letsgal_ui_models.mjs
    └── test_stage5_step{1,2,3,4,5}.py
```

## 运行单元测试

```powershell
node --test editor/tests/test_preview_engine.mjs editor/tests/test_asset_binding.mjs editor/tests/test_node_editor_model.mjs editor/tests/test_letsgal_ui_models.mjs
python -m unittest discover -s editor/tests -v
```

完整架构与最终交付说明请参阅 [`../docs/STAGE5_STEP5_REPORT.md`](../docs/STAGE5_STEP5_REPORT.md) 与 [`../docs/PREVIEW_DEBUGGER_ARCHITECTURE.md`](../docs/PREVIEW_DEBUGGER_ARCHITECTURE.md)。
