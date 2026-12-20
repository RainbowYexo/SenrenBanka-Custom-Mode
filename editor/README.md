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

- 点击顶栏 **「运行预览」** 或画布 **「从此预览」** 即可对内存中尚未保存的剧情运行 16:9 Web 模拟预览与断点调试。
- 在预览窗口内点击 **「Steam 实机测试」** 会自动创建独立副本、通过 Steam 协议实机跑完剧情、抓取截图并自动清理还原配置。
- 关闭编辑服务时自动清理临时 IPC 与提示文件。

## 目录结构

```text
editor/
├── server/
│   ├── config.py             # 可移植路径探测、目录白名单、唯一 IPC 配置与回环校验
│   ├── validator.py          # 全 16 类指令与污染字段校验器
│   ├── asset_api.py          # 原版素材分页检索、四级角色、收藏/最近与自定义扫描
│   ├── preview_bridge.py     # 受控 KiriKiriZ 预览桥接、陈旧 IPC 清理与 RGBA PNG 内存流
│   ├── steam_test_runner.py  # 受控 Steam 实机测试运行器（独立副本 + 自动清理）
│   ├── story_api.py          # 双文件原子读写与安全副本克隆
│   └── server.py             # ThreadingHTTPServer REST API（含 /api/assets/preview/shutdown）
├── frontend/
│   ├── index.html
│   ├── css/editor.css
│   ├── js/
│   │   ├── {api.js, asset_browser.js, graph_model.js, history.js, store.js, app.js}
│   │   └── preview/{preview_state, preview_engine, preview_bridge, preview_renderer, preview_controls}.js
│   └── components/{toolbar, asset_browser, node_workspace, property_panel, diagnostics_panel}.js
├── schemas/
│   ├── story.schema.json
│   └── story_editor.schema.json
└── tests/
    ├── test_preview_engine.mjs
    ├── test_asset_binding.mjs
    ├── test_node_editor_model.mjs
    └── test_stage5_step{1,2,3,4,5}.py
```

## 运行单元测试

```powershell
node --test editor/tests/test_preview_engine.mjs editor/tests/test_asset_binding.mjs editor/tests/test_node_editor_model.mjs
python -m unittest discover -s editor/tests -v
```

完整架构与最终交付说明请参阅 [`../docs/STAGE5_STEP5_REPORT.md`](../docs/STAGE5_STEP5_REPORT.md) 与 [`../docs/PREVIEW_DEBUGGER_ARCHITECTURE.md`](../docs/PREVIEW_DEBUGGER_ARCHITECTURE.md)。
