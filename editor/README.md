# SenrenBanka Story Editor（阶段 5-3，v0.5.3）

基于 Python 3.12 标准库 + 原生 HTML/CSS/ES Modules 的本地可视化剧情节点编辑器与原版素材浏览器，直接读写 `SenrenBankaCustomMod/stories/<id>/story.json`（保留 **UTF-8 with BOM**），并将画布布局与收藏偏好严格隔离。

## 启动方式

```powershell
python editor/server/server.py --port 18450
```

随后在浏览器打开：

```text
http://127.0.0.1:18450/
```

如需启用原版 XP3 立绘/背景/CG 实时透明预览与 BGM/SE/Voice 试听，可启动 Steam 预览桥接：

```powershell
.\enable_mod.ps1 -StartupScript "D:\Projects\Senrenbanka\SenrenBankaCustomMod\diagnostics\run_preview_bridge.tjs"
```

服务默认仅监听 `127.0.0.1`，且只允许访问白名单目录（`stories/`、`assets/original_asset_catalog.json`、`assets/custom/`、`editor/frontend/`）。

## 目录结构

```text
editor/
├── server/
│   ├── config.py          # 路径白名单、用户偏好与 IPC 配置
│   ├── validator.py       # 全 16 类指令与跳转/循环/素材校验器
│   ├── asset_api.py       # 原版素材分页检索、四级角色、收藏/最近与自定义扫描
│   ├── preview_bridge.py  # 受控 KiriKiriZ 预览桥接与 RGBA PNG 内存流
│   ├── story_api.py       # 双文件原子读写与安全副本克隆
│   └── server.py          # ThreadingHTTPServer REST API 与静态托管
├── frontend/
│   ├── index.html
│   ├── css/editor.css
│   ├── js/{api.js, asset_browser.js, graph_model.js, history.js, store.js, app.js}
│   └── components/{toolbar.js, asset_browser.js, node_workspace.js, property_panel.js, diagnostics_panel.js}
├── schemas/
│   ├── story.schema.json
│   └── story_editor.schema.json
└── tests/
    ├── test_asset_binding.mjs
    ├── test_node_editor_model.mjs
    ├── test_stage5_step1.py
    ├── test_stage5_step2.py
    └── test_stage5_step3.py
```

## 运行单元测试

```powershell
node --test editor/tests/test_asset_binding.mjs editor/tests/test_node_editor_model.mjs
python -m unittest discover -s editor/tests -v
```

完整架构说明请参阅 [`../docs/EDITOR_ARCHITECTURE.md`](../docs/EDITOR_ARCHITECTURE.md)、[`../docs/NODE_EDITOR_ARCHITECTURE.md`](../docs/NODE_EDITOR_ARCHITECTURE.md) 与 [`../docs/ASSET_BROWSER_ARCHITECTURE.md`](../docs/ASSET_BROWSER_ARCHITECTURE.md)。
