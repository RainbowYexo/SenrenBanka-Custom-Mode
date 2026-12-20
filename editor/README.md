# SenrenBanka Story Editor（阶段 5-1）

基于 Python 3.12 标准库 + 原生 HTML/CSS/ES Modules 的本地可视化剧情编辑器，直接读写 `SenrenBankaCustomMod/stories/<id>/story.json`（保留 **UTF-8 with BOM**），并将画布坐标与编辑器状态隔离保存至 `story.editor.json`。

## 启动方式

```powershell
python editor/server/server.py --port 18450
```

随后在浏览器打开：

```text
http://127.0.0.1:18450/
```

服务默认仅监听 `127.0.0.1`，且只允许访问白名单目录（`stories/`、`assets/original_asset_catalog.json`、`assets/custom/`、`editor/frontend/`）。

## 目录结构

```text
editor/
├── server/
│   ├── config.py        # 路径白名单与安全校验
│   ├── validator.py     # 全 16 类指令与跳转/循环/素材校验器
│   ├── asset_api.py     # 原版素材目录只读查询与自定义素材检测
│   ├── story_api.py     # 双文件原子读写（UTF-8 BOM + .tmp + 备份）
│   └── server.py        # ThreadingHTTPServer REST API 与静态托管
├── frontend/
│   ├── index.html
│   ├── css/editor.css
│   ├── js/{api.js, store.js, app.js}
│   └── components/{toolbar.js, asset_browser.js, node_workspace.js, property_panel.js, diagnostics_panel.js}
├── schemas/
│   ├── story.schema.json
│   └── story_editor.schema.json
└── tests/
    └── test_stage5_step1.py
```

## 运行单元测试

```powershell
python -m unittest discover -s editor/tests -v
```

完整架构说明请参阅 [`../docs/EDITOR_ARCHITECTURE.md`](../docs/EDITOR_ARCHITECTURE.md)。
