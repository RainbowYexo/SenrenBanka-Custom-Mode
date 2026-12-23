# SenrenBanka Story Editor — 架构设计文档 (`EDITOR_ARCHITECTURE.md`)

> **适用范围**：阶段 5（Web 可视化剧情编辑器）  
> **当前实现**：`v0.6.0`（LetsGal Studio 重构 + 自动后台/内嵌 KiriKiriZ 整帧渲染 + 全量官方素材解锁 + 自定义素材/角色拆分管理 + `<1s` 缩略图管线 + 检查器全量同步与稿纸双击编辑，`EDITOR_VERSION = "0.6.0"`）  
> **核心原则**：直接操作现有 `stories/<id>/story.json` 与 `assets/original_asset_catalog.json`，**不重写 `StoryEngine`**、**不发明不兼容剧本格式**、**不复制官方 XP3 素材**、**不修改原版游戏 EXE/DLL/XP3/savedata**。

---

## 一、五阶段演进路线

| 子阶段 | 范围 | 状态 |
| :--- | :--- | :---: |
| **5-1** | 本地服务框架、五区深色布局、`story.json` + `story.editor.json` 双文件读写（UTF-8 BOM + 原子写入 + 备份）、Schema Validator、基础节点画布与属性编辑、原版素材索引浏览 | ✅ 已完成 (`4fa91a7`) |
| **5-2** | 可视化节点增删、分支连线绘制（SVG 贝塞尔曲线）、`choice`/`if`/`jump`/`label` 连线同步、完整撤销/重做栈 | ✅ 已完成 (`bfdaf83`) |
| **5-3** | 三栏原版素材浏览器（623 条、四级角色详情、收藏/最近）、受控 KiriKiriZ 预览桥接（真 RGBA 透明预览 + 音频试听 + `422` 拦截）与拖拽节点绑定 | ✅ 已完成 (`7c010f8`) |
| **5-4** | Web 16:9 实时模拟预览、变量监视/轨迹/断点/单步/回退调试器、受控 Steam 实机测试运行器 | ✅ 已完成 (`cb1936a`) |
| **5-5** | 零硬编码可移植加固、唯一 IPC 隔离与陈旧清理、统一启动/停止脚本、全流程 QA 与干净可交付包 `SenrenBankaCustomMod_0.5.5/` | ✅ 已完成 (`0.5.5`) |

---

## 二、技术选型

- **后端**：Python 3.12 标准库 `http.server.ThreadingHTTPServer`（**零第三方运行时依赖**，开箱即用）。
  - 仅绑定 `127.0.0.1`（默认端口 `18450`），禁止对外暴露。
- **前端**：原生 HTML5 + CSS3 + ES Modules JavaScript（零打包构建步骤；已升级为 **LetsGal Studio v4.0.x 风格**多工作台：剧本/资产/叙事地图/调试/设置，支持深色/浅色 × 5 套界面配色、高级/基础布局、右侧停靠抽屉与 `Ctrl+K` 全局搜索，UI 偏好仅存 `localStorage`）。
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

## 八、原版素材预览与可移植安全边界（v0.6.0）

- `original_asset_catalog.json` 仅包含原版虚拟路径元数据与验证等级（`render_verified` / `load_verified` / `path_verified` / `metadata_only`）。
- 编辑器严禁复制官方 XP3 资源到 `editor/` 目录；已验证素材通过临时唯一 IPC（`%TEMP%/SenrenBankaEditorPreview_<hash>_<pid>`）与在线 KiriKiriZ 桥接按需渲染为纯内存 PNG 流，`metadata_only` 由后端严格返回 HTTP `422` 拦截。
- 后端默认仅允许监听回环地址（`127.0.0.1` / `localhost` / `::1`）；Steam 目录与工作区根目录均支持环境变量与注册表/`libraryfolders.vdf` 只读自动探测，无硬编码个人路径。
- `server.py` 启动时自动清理陈旧 IPC 目录，退出时通过 `atexit` 清理当前 IPC 目录与 `preview_ipc_dir.txt`；新增 `POST /api/assets/preview/shutdown` 支持安全关闭桥接进程。
