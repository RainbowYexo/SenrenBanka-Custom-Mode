# SenrenBanka Story Editor — 阶段 5-1 交付报告 (`STAGE5_STEP1_REPORT.md`)

> **版本**：`0.5.1`（阶段 5-1：Web 编辑器基础框架与双文件读写）  
> **技术栈**：Python 3.12 标准库 `ThreadingHTTPServer`（零第三方运行时依赖，仅监听 `127.0.0.1:18450`） + 原生 HTML5/CSS3/ES Modules  
> **安全状态**：原版游戏目录 `D:\Steam\steamapps\common\SenrenBanka` 与 `savedata\` 保持零修改（85/85 项与 `baseline_files.json` 0 差异）。

---

## 一、核心交付物

1. **架构与规范文档**：
   - [`EDITOR_ARCHITECTURE.md`](file:///d:/Projects/Senrenbanka/docs/EDITOR_ARCHITECTURE.md)
   - [`editor/README.md`](file:///d:/Projects/Senrenbanka/editor/README.md)
   - [`story.schema.json`](file:///d:/Projects/Senrenbanka/editor/schemas/story.schema.json) & [`story_editor.schema.json`](file:///d:/Projects/Senrenbanka/editor/schemas/story_editor.schema.json)
2. **Python 本地后端（`editor/server/`）**：
   - [`config.py`](file:///d:/Projects/Senrenbanka/editor/server/config.py)：白名单目录沙盒（`stories/`、`original_asset_catalog.json`、`assets/custom/`、`editor/frontend/`），严格拦截 `..`/盘符/绝对路径穿越与非法 `storyId`。
   - [`validator.py`](file:///d:/Projects/Senrenbanka/editor/server/validator.py)：覆盖全 16 类剧情指令（+ `kag`）、重复标签/节点 ID、缺失跳转目标、空选项、条件表达式、非法路径、除零、不可达节点、紧循环、原版素材 `metadata_only` 提示及**编辑器字段污染拦截**。
   - [`asset_api.py`](file:///d:/Projects/Senrenbanka/editor/server/asset_api.py)：只读查询 `original_asset_catalog.json`（623 条记录，零复制官方资源）及扫描 `assets/custom/`。
   - [`story_api.py`](file:///d:/Projects/Senrenbanka/editor/server/story_api.py)：`story.json`（强制 **UTF-8 with BOM `\xEF\xBB\xBF`**）与 `story.editor.json` 双文件分离；保存管线为校验 → `.tmp` 写入 → 复读验证 BOM 与 JSON → 自动备份至 `.backups/`（保留最近 10 份） → `os.replace` 原子替换。
   - [`server.py`](file:///d:/Projects/Senrenbanka/editor/server/server.py)：REST API（`/api/health`、`/api/stories*`、`/api/assets/*`）与静态前端托管。
3. **深色五区 Web 前端（`editor/frontend/`）**：
   - 顶部工具栏、左侧素材浏览器（623 条目录 + 分类/状态筛选/搜索/复制路径/填入选中节点）、中央点阵剧情节点画布（色卡/搜索/缩放/拖拽定位/自动排列）、右侧上下文属性面板（全 16 类指令实时编辑）、底部诊断面板（可点击错误定位、三视图双文件 JSON 预览、变量与角色、素材引用）。
   - 已产生并保存 [`stories/demo/story.editor.json`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/stories/demo/story.editor.json)，[`stories/demo/story.json`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/stories/demo/story.json) 保持纯运行时结构与 UTF-8 BOM。

---

## 二、测试与实机验证汇总

| 验证项 | 日志 / 证据 | 结果 |
| :--- | :--- | :--- |
| **后端单元与 HTTP 安全测试（10 项）** | [`stage5_step1_test.log`](file:///d:/Projects/Senrenbanka/editor/tests/stage5_step1_test.log) | **10/10 OK**（含路径穿越拦截 `403`、目录 623 条与状态统计、新建/编辑/双文件隔离/备份、校验器全错误码、`EDITOR_KEY_POLLUTION` 拦截 `400`、`demo` 无损往返） |
| **真实浏览器端到端验证** | `http://127.0.0.1:18450/` | **0 控制台错误 / 全部 HTTP 200**；验证 `623 / 623` 素材筛选（`BGM` → `55`）、节点 `#7` 编辑与实时 JSON 预览、切换 `story.editor.json`、`保存 (Ctrl+S)` 写回 UTF-8 BOM 与备份、`检查错误` 返回 `0 错误，0 警告` |
| **Steam 正版游戏兼容性复测** | [`stage4_step4_integration.log`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/stage4_step4_integration.log) | **PASS=19 FAIL=0**（经编辑器保存后的 `demo/story.json` 与同目录 `story.editor.json` 完全兼容 KiriKiriZ `StoryEngine`） |
| **编辑器实机截图复核** | [`editor_stage5_step1.png`](file:///d:/Projects/Senrenbanka/editor/tests/shots_step1/editor_stage5_step1.png) | 复核首轮截图发现窄视口下工具栏/画布标题换行问题后，已完成响应式 CSS 修复并在 `862×722` 下复验单行显示、属性面板零裁切与 `0 错误，0 警告` |

---

## 三、阶段 5-1 边界与下一步（阶段 5-2）

- **本阶段刻意保留为只读/占位**：`撤销`/`重做` 与 `运行预览` 按钮（将在阶段 5-2 / 5-4 接入）。
- **下一阶段（5-2）**：完整可视化节点编辑（新增/删除/复制节点、SVG 贝塞尔分支连线、`choice`/`if`/`jump`/`label` 连线双向同步、撤销/重做历史栈）。
