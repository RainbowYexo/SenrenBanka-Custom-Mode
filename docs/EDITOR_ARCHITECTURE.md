# SenrenBanka Story Editor — 架构设计文档 (`EDITOR_ARCHITECTURE.md`)

> **适用范围**：阶段 5（Web 可视化剧情编辑器）  
> **当前实现**：阶段 5-1（基础框架、本地服务、双文件读写、校验与深色五区 UI）  
> **核心原则**：直接操作现有 `stories/<id>/story.json` 与 `assets/original_asset_catalog.json`，**不重写 `StoryEngine`**、**不发明不兼容剧本格式**、**不复制官方 XP3 素材**、**不修改原版游戏 EXE/DLL/XP3/savedata**。

---

## 一、五阶段演进路线

| 子阶段 | 范围 | 状态 |
| :--- | :--- | :---: |
| **5-1** | 本地服务框架、五区深色布局、`story.json` + `story.editor.json` 双文件读写（UTF-8 BOM + 原子写入 + 备份）、Schema Validator、基础节点画布与属性编辑、原版素材索引浏览 | ✅ 当前开发 |
| **5-2** | 可视化节点增删、分支连线绘制（SVG 贝塞尔曲线）、`choice`/`if`/`jump`/`label` 连线同步、完整撤销/重做栈 | ⏳ 计划中 |
| **5-3** | 原版素材浏览器增强（收藏、角色服装/表情联动筛选、自定义外部素材导入与转码提示） | ⏳ 计划中 |
| **5-4** | Web 静态舞台预览、剧情逻辑模拟器、变量调试面板、完整诊断与跳转定位 | ⏳ 计划中 |
| **5-5** | 与 Steam 正版游戏测试工作流深度联动、完整集成测试、交付与归档 | ⏳ 计划中 |

---

## 二、技术选型

- **后端**：Python 3.12 标准库 `http.server.ThreadingHTTPServer`（**零第三方运行时依赖**，开箱即用）。
  - 仅绑定 `127.0.0.1`（默认端口 `18450`），禁止对外暴露。
- **前端**：原生 HTML5 + CSS3 + ES Modules JavaScript（零打包构建步骤、深色专业编辑器主题、本地即开即用）。
- **验证与测试**：Python `unittest` + 真实浏览器实机验证 + Steam `test_stage4_step4_integration.tjs` 兼容性回归。

---

## 三、双文件隔离契约（关键设计）

为防止编辑器元数据污染 KiriKiriZ 运行时剧本，每个剧情目录严格分离两个文件：

```text
SenrenBankaCustomMod/stories/<storyId>/
├── story.json            # 纯运行时剧本（UTF-8 with BOM，严格遵循 STORY_SCHEMA.md）
├── story.editor.json     # 编辑器布局元数据（editorSchemaVersion: 1，坐标/缩放/折叠/颜色）
└── .backups/             # 每次保存自动保留最近 10 份历史备份（Git 忽略）
```

- **`story.json`**：禁止写入 `position`、`connections`、`collapsed`、`editorMeta` 等编辑器字段（后端 `validator.py` 直接报错拦截）。
- **`story.editor.json`**：按 `node.id`（若无则用 `idx_<index>`）记录画布坐标 `{ x, y }`、折叠状态、颜色覆写及画布 `viewport: { x, y, zoom }`。

---

## 四、目录白名单与安全边界

后端 `editor/server/config.py` 强制执行目录沙盒：

| 目录 / 文件 | 权限 | 用途 |
| :--- | :---: | :--- |
| `SenrenBankaCustomMod/stories/` | 读写（仅限校验过的 `storyId`） | 剧情包清单、`story.json`、`story.editor.json`、`.backups/` |
| `SenrenBankaCustomMod/assets/original_asset_catalog.json` | 只读 | 原版素材虚拟路径索引与验证等级 |
| `SenrenBankaCustomMod/assets/custom/` | 只读（阶段 5-1） | 外部自定义素材列表与格式兼容性检查 |
| `editor/frontend/` | 只读 | 静态前端页面与脚本 |

- 严禁访问项目根目录以外或未列白名单路径（包括 `D:\Steam\steamapps\common\SenrenBanka\` 与 `%APPDATA%\YuzuSoft\SenrenBanka\`）。
- 严格校验 `storyId`（`^[a-zA-Z0-9_-]{1,64}$`），所有文件路径经过 `Path.resolve().is_relative_to(root.resolve())` 检查，拦截 `..`、盘符与绝对路径穿越。

---

## 五、原子写入与编码保护管线

保存 `story.json` 与 `manifest.json` 时严格执行：

1. **校验**：先运行 `validator.py`（拒绝含致命结构错误或编辑器污染字段的保存请求，返回 HTTP 400）。
2. **写临时文件**：以 `utf-8-sig`（强制写入 `\xEF\xBB\xBF` UTF-8 BOM）写入 `<target>.tmp`。
3. **写后校验**：重新读取 `.tmp` 原始字节确认存在 `\xEF\xBB\xBF` BOM，并执行 `json.loads` 确认结构完整无损。
4. **自动备份**：将现有目标文件备份至 `stories/<id>/.backups/story.<timestamp>.json.bak`（保留最近 10 份）。
5. **原子替换**：使用 `os.replace(tmp, target)` 完成替换；任意步骤失败立即清理 `.tmp`，原文件不受影响。

---

## 六、REST API 清单

| 方法 | 路径 | 说明 |
| :--- | :--- | :--- |
| `GET` | `/api/health` | 服务健康状态、版本与允许目录概要 |
| `GET` | `/api/stories` | 列出 `manifest.json` 中的全部剧情包及状态 |
| `POST` | `/api/stories` | 创建新剧情项目（最小合法脚本 + `story.editor.json` + 更新清单） |
| `GET` | `/api/stories/<id>` | 读取 `story.json`、`story.editor.json`（缺失时自动生成默认布局）、BOM 状态与校验报告 |
| `PUT` | `/api/stories/<id>` | 校验并原子保存 `story.json`（UTF-8 BOM）及可选 `story.editor.json` |
| `PUT` | `/api/stories/<id>/editor` | 仅保存 `story.editor.json`（不触碰 `story.json`） |
| `POST` | `/api/stories/<id>/validate` | 对提交的剧情草稿执行完整校验，不写盘 |
| `GET` | `/api/assets/catalog` | 读取 `original_asset_catalog.json`（支持 `type`/`status`/`character`/`q`/`usedInDemo` 筛选） |
| `GET` | `/api/assets/custom` | 列出 `assets/custom/` 下的外部素材及格式兼容性状态 |

---

## 七、前端五区深色布局

```text
+-------------------------------------------------------------------------+
| 顶部工具栏 (项目切换 / 新建 / 打开 / 保存 / 检查错误 / 导入导出 / 游戏测试) |
+---------------+-----------------------------------+---------------------+
| 左侧素材浏览器 |         中央剧情节点画布            |    右侧属性面板      |
| (分类/验证筛选 |   (点阵画布 / 类型色卡 / 拖拽定位    |  (全 16 类指令表单   |
|  /搜索/应用路径)|    / 缩放 / 自动排列 / 分支芯片)     |   实时同步 store)    |
+---------------+-----------------------------------+---------------------+
| 底部预览与诊断面板 (错误与警告点击定位 / 双文件 JSON 预览 / 变量角色 / 素材引用) |
+-------------------------------------------------------------------------+
```

---

## 八、原版素材预览边界说明

- `original_asset_catalog.json` 仅包含原版虚拟路径元数据与验证等级（`render_verified` / `load_verified` / `path_verified` / `metadata_only`）。
- 编辑器严禁复制官方 XP3 资源到 `editor/` 目录，因此 **Web 端不会伪造 `metadata_only` 为可预览素材**；真实原版立绘、`.pimg` CG、BGM/SE/语音与 UI 效果须通过 Steam 游戏测试工作流验证。
