# SenrenBanka Story Editor（阶段 5-4，v0.5.4）

基于 Python 3.12 标准库 + 原生 HTML/CSS/ES Modules 的本地可视化剧情节点编辑器、原版素材浏览器与实时预览调试器，直接读写 `SenrenBankaCustomMod/stories/<id>/story.json`（保留 **UTF-8 with BOM**），并将画布布局、断点与收藏偏好严格隔离。

## 启动方式

```powershell
python editor/server/server.py --port 18450
```

随后在浏览器打开 `http://127.0.0.1:18450/`。

- 点击顶栏 **「运行预览」** 或画布 **「从此预览」** 即可对内存中尚未保存的剧情运行 16:9 Web 模拟预览与断点调试。
- 在预览窗口内点击 **「Steam 实机测试」** 会自动创建独立副本、通过 Steam 协议实机跑完剧情、抓取截图并自动清理还原配置。
- 如需在素材库中实时预览原版 XP3 立绘/背景/CG 与音频，可运行：

```powershell
.\enable_mod.ps1 -StartupScript "D:\Projects\Senrenbanka\SenrenBankaCustomMod\diagnostics\run_preview_bridge.tjs"
```

## 目录结构

```text
editor/
├── server/
│   ├── config.py             # 路径白名单、用户偏好与 IPC 配置
│   ├── validator.py          # 全 16 类指令与污染字段校验器
│   ├── asset_api.py          # 原版素材分页检索、四级角色、收藏/最近与自定义扫描
│   ├── preview_bridge.py     # 受控 KiriKiriZ 预览桥接与 RGBA PNG 内存流
│   ├── steam_test_runner.py  # 受控 Steam 实机测试运行器（独立副本 + 自动清理）
│   ├── story_api.py          # 双文件原子读写与安全副本克隆
│   └── server.py             # ThreadingHTTPServer REST API 与静态托管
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
    └── test_stage5_step{1,2,3,4}.py
```

## 运行单元测试

```powershell
node --test editor/tests/test_preview_engine.mjs editor/tests/test_asset_binding.mjs editor/tests/test_node_editor_model.mjs
python -m unittest discover -s editor/tests -v
```

完整架构说明请参阅 [`../docs/PREVIEW_DEBUGGER_ARCHITECTURE.md`](../docs/PREVIEW_DEBUGGER_ARCHITECTURE.md)。
