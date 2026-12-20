# Node Editor Architecture (Stage 5-2, v0.5.2)

本文档定义 **SenrenBanka Custom Mode — Web 可视化剧情节点编辑器**（阶段 5-2）的架构、节点目录、运行时映射策略、连线语义矩阵、双文件同步以及撤销/重做模型。

> 目录约定说明：与阶段 5-1 保持一致，UI 组件位于 `editor/frontend/components/`（包括 `components/node_workspace.js`、`components/property_panel.js`、`components/diagnostics_panel.js`、`components/toolbar.js` 与 `components/asset_browser.js`），无 DOM 的核心数据模型与状态管理位于 `editor/frontend/js/`（`graph_model.js`、`history.js`、`store.js`、`api.js`、`app.js`）。

---

## 1. 设计目标与硬性约束

1. **零污染双文件架构**：
   - `story.json` 严格保持 `schemaVersion: 1`、UTF-8 BOM (`\xEF\xBB\xBF`)，不包含任何坐标、连线、折叠、颜色或 `next` 字段。
   - `story.editor.json` 存储 `editorSchemaVersion: 1`、`editorVersion: "0.5.2"`、`viewport`、`nodeOrder`、`nodes`、`edges`。
2. **严格对齐 `StoryEngine.tjs` 语义**：
   - 普通指令严格按 `script[]` 数组顺序执行，不发明引擎不支持的 `next` 字段。
   - 显式分支仅通过 `label` 名称（`label` 节点或带 `node.label` 的节点）跳转。
   - 在编辑器层拦截所有非法连线，不生成无法运行的 JSON。
3. **无 DOM 可测试核心**：
   - `graph_model.js` 和 `history.js` 不依赖浏览器 DOM，可直接用 `node --test` 执行单元测试。

---

## 2. 16 类剧情指令节点目录

| 指令类型 | 中文标题 | 分类 | 强调色 | 输入端口 | 输出端口 | 顺序流 (`flow`) |
| --- | --- | --- | --- | --- | --- | --- |
| `label` | 标签入口 | 流程控制 | `#e8d278` | `in` | `flow` | 是 |
| `choice` | 分支选择 | 流程控制 | `#e8b86a` | `in` | `opt:0..N`, 可选 `cancel` | 否（由各选项决定） |
| `if` | 条件分支 | 流程控制 | `#f0945c` | `in` | `branch:0..N` + `default` 或 `then` + `else` | 否（未设目标时回退 `idx+1`） |
| `jump` | 跳转 | 流程控制 | `#e0a96d` | `in` | `target` | 否 |
| `set` | 变量赋值 | 流程控制 | `#77c2c4` | `in` | `flow` | 是 |
| `end` | 剧情结局 | 流程控制 | `#e86b6b` | `in` | 无 | 否（终止节点） |
| `say` | 角色对话 | 对话演出 | `#62b1f6` | `in` | `flow` | 是 |
| `narrate` | 旁白叙述 | 对话演出 | `#8896c8` | `in` | `flow` | 是 |
| `wait` | 等待 | 对话演出 | `#9e9e9e` | `in` | `flow` | 是 |
| `transition` | 转场效果 | 对话演出 | `#c49878` | `in` | `flow` | 是 |
| `background` | 背景 / CG | 画面角色 | `#5ec28f` | `in` | `flow` | 是 |
| `character` | 角色立绘 | 画面角色 | `#d982c6` | `in` | `flow` | 是 |
| `expression` | 表情切换 | 画面角色 | `#c772e0` | `in` | `flow` | 是 |
| `audio` | 背景音乐 | 音频 | `#68b5a0` | `in` | `flow` | 是 |
| `sound` | 音效 SE | 音频 | `#7ac49a` | `in` | `flow` | 是 |
| `voice` | 角色语音 | 音频 | `#93b0e8` | `in` | `flow` | 是 |

所有节点卡片均显示：类型徽章、中文标题、节点 ID（显式 `node.id` 或 `#idx`）、折叠按钮、参数摘要、输入/输出端口圆点。

---

## 3. Runtime ↔ Editor 节点映射机制（4 级对账）

为了在不向既有 `story.json` 节点强行注入 `id` 的前提下，确保外部调整 `script[]` 顺序时节点坐标不丢失，`reconcileEditorMeta(story, rawEditor)` 采用四级对账：

1. **Tier 1 — 显式 `node.id` 精确匹配**：若节点带有非空 `node.id`，优先使用 `node.id` 作为稳定布局键；新创建/复制的节点默认生成唯一 `node.id`（如 `node_say_001`）。
2. **Tier 2 — `nodeOrder[i]` + 内容指纹匹配**：对于无 `node.id` 的旧节点（如 `demo/story.json`），若 `rawEditor.nodeOrder[i]` 存在且其 `nodes[uid].fingerprint` 与当前节点指纹一致，则直接复用该 UID。
3. **Tier 3 — 跨下标指纹匹配（抗重排）**：若外部修改打乱了 `script[]` 顺序，则按未占用 UID 池中 `fingerprint` 相同的条目匹配并恢复其 `(x, y)` 坐标与折叠/颜色状态。
4. **Tier 4 — Stage 5-1 `idx_<i>` 回退 / 自动生成新 UID**：若仍未匹配（如加载 Stage 5-1 生成的旧 `story.editor.json`），优先尝试 `idx_<i>`，否则生成新的稳定 UID 并赋予默认不重叠坐标。

对账过程**绝不修改 `story.script`**；输出的 `editor.nodeOrder.length === story.script.length` 始终成立。

---

## 4. 分支与连线语义矩阵

连线分为两类：
- **隐式顺序流（`kind: "flow"`）**：虚线灰紫色贝塞尔曲线，表示 `StoryEngine.tjs` 默认的 `cursor++`（从 `i` 到 `i + 1`）。
- **显式分支边（`kind: "branch"`）**：实线彩色贝塞尔曲线（`choice` 金色、`if` 橙色、`jump` 琥珀色；失效目标标红虚线），对应 `story.json` 中的标签字符串字段。

### 合法性校验规则（`validateConnection`）

| 源端口 | 目标节点 | 结果 | 说明 |
| --- | --- | --- | --- |
| 任意 | 自身 (`srcIdx === dstIdx`) | **阻止** (`SELF_LOOP_BLOCKED`) | 禁止节点自环 |
| `end` 的任意端口 | 任意 | **阻止** (`END_NO_OUTGOING`) | `end` 为终止节点，无输出端口 |
| 显式分支端口 (`target` / `opt:*` / `cancel` / `branch:*` / `then` / `else` / `default`) | `label` 节点或带非空 `node.label` 的节点 | **允许** (`mode: "branch"`) | 写入目标标签名 |
| 显式分支端口 | 无标签的普通节点 | **阻止** (`TARGET_MUST_BE_LABEL`) | `StoryEngine.tjs` 仅支持跳转至标签 |
| 普通 `flow` 端口 | 被其他节点显式引用的 `label` | **阻止** (`FLOW_TO_LABEL_USE_JUMP`) | 防止拖拽顺序流误将上游节点接到标签入口；请使用 `jump` |
| 普通 `flow` 端口 | 普通节点 | **允许** (`mode: "reorder"`) | 将目标节点移动至 `srcIdx + 1`（保留所有画布坐标） |

### 断开连线（`disconnectEdge`）
- 显式分支边：清空对应 `target` / `options[i].target` / `cancelTarget` / `branches[i].target` / `thenTarget` / `elseTarget` / `defaultTarget` 字段。
- 隐式顺序流边：提示无法直接断开，如需改变顺序请使用 `上移 / 下移` 或插入 `jump / end`。

---

## 5. 双文件同步策略

- `editor/schemas/story_editor.schema.json` 保持 `editorSchemaVersion: 1` 向后兼容，新增可选字段：`editorVersion`、`nodeOrder`、`nodes[*].{width, height, fingerprint}`、`edges`。
- **高频交互零 `story.json` 写盘**：拖动节点、缩放/平移画布、折叠卡片、自动排列仅设置 `dirtyEditor = true`；保存时若 `!dirtyStory && dirtyEditor`，只调用 `PUT /api/stories/<id>/editor`，确保 `story.json` 字节级零变化。
- **后端副本与安全删除**：新增 `POST /api/stories/<id>/duplicate` 与 `DELETE /api/stories/<id>`（硬拦截删除 `demo`，返回 HTTP `403`）。

---

## 6. 统一撤销 / 重做历史模型（`history.js`）

- 栈深度默认 `100`，每个快照深拷贝 `{ story, editor, selectedIndices, label }`。
- **拖动事务合并（Drag Coalescing）**：`pointerdown` 调用 `beginTransaction()`，`pointermove` 直接更新 DOM 与 SVG 边（零全量重绘），`pointerup` 调用 `commitTransaction()`，整段连续拖动仅生成 **1 条** 历史记录。
- **属性输入合并（Typing Coalescing）**：相同 `nodeIdx + field` 在 `600ms` 窗口内的连续键入合并为 1 条历史记录。
- **双文件脏状态精确追踪**：通过与 `savedSnapshot` 分别比对 `story` 与 `editor` 的序列化值，实现：
  - 保存后准确恢复为 `已同步`。
  - `Ctrl+Z` 撤销回已保存状态时自动清除 `未保存` 标记。
- **快捷键**：`Ctrl+Z` 撤销、`Ctrl+Y` / `Ctrl+Shift+Z` 重做、`Ctrl+S` 保存、`Ctrl+D` 复制选中节点、`Delete` 删除选中边或节点（输入框聚焦时禁用节点删除与撤销冲突）。

---

## 7. 画布交互与双向面板

- **SVG 贝塞尔曲线层**：与节点层同处于 `.canvas-world` 的 `translate/scale` 变换内，缩放和平移时零坐标漂移；提供宽透明命中路径便于点击选中与断开。
- **端口吸附**：拖拽连线时以屏幕空间 `28px` 半径吸附最近的 `.port-in`，按 `validateConnection` 实时显示绿色（合法）或红色（拦截）反馈。
- **小地图（Minimap）**：位于画布右下角，按真实比例绘制节点矩形与当前视口框，支持点击/拖动快速导航。
- **结构化属性面板（`property_panel.js`）**：
  - `jump`、`choice`、`if` 的所有目标字段均使用现有标签下拉菜单（失效目标以警告样式保留）。
  - `choice` 提供完整的选项增删排序、`condition` / `lockCondition` 条件构建器、以及 `set[]` 变量修改列表。
  - `if` 提供多分支（`branches[]` + `defaultTarget`）与单分支（`thenTarget` / `elseTarget`）的结构化条件构建器，支持 `all` / `any` / `not` 嵌套组合。
- **JSON 双向编辑（`diagnostics_panel.js`）**：支持在底部 `JSON 预览` 面板直接编辑当前节点或整份 `story.json` 并点击「应用 JSON 修改」，自动拦截编辑器污染字段并记入撤销栈。
