# 阶段 5-2 报告：Web 可视化剧情节点编辑器 (`v0.5.2`)

- **完成日期**：2026-12-20
- **当前版本**：`0.5.2`（由阶段 5-1 `0.5.1` / 提交 `4fa91a7` 升级）
- **目标游戏**：Steam 正版《千恋＊万花》（AppID `1144400`，目录保持只读、零修改）
- **架构设计**：[`NODE_EDITOR_ARCHITECTURE.md`](./NODE_EDITOR_ARCHITECTURE.md)

---

## 1. 本阶段核心交付

| 模块 / 文件 | 说明 |
| --- | --- |
| [`docs/NODE_EDITOR_ARCHITECTURE.md`](./NODE_EDITOR_ARCHITECTURE.md) | 16 类指令节点目录、4 级 Runtime↔Editor 对账算法、合法性连线语义矩阵、拖动事务合并与双文件同步设计 |
| [`editor/schemas/story_editor.schema.json`](../editor/schemas/story_editor.schema.json) | 保持 `editorSchemaVersion: 1` 兼容，新增 `editorVersion`、`nodeOrder`、`nodes[*].{width,height,fingerprint}`、`edges` |
| `editor/server/{__init__,story_api,server}.py` | 升级至 `0.5.2`；规范化保存 `nodeOrder`/`viewport`/`edges`；新增 `POST /api/stories/<id>/duplicate` 与 `DELETE /api/stories/<id>`（硬拦截保护 `demo` 返回 `403`） |
| [`editor/frontend/js/graph_model.js`](../editor/frontend/js/graph_model.js) | 无 DOM 纯 JS 图模型：16 类节点工厂、指纹与 4 级对账、端口与边计算、连线语义拦截、引用影响分析、复制/删除/重排、自动分支列排列、UTF-8 BOM 纯净导出 |
| [`editor/frontend/js/history.js`](../editor/frontend/js/history.js) | 统一撤销/重做栈（深度 100）：拖动事务合并、输入防抖合并、双文件独立脏状态精确追踪 |
| `editor/frontend/js/{api,store,app}.js` | 多选状态、`duplicateSelected`/`deleteNodes`/`connectPorts`/`disconnectSelectedEdge`/批量对齐分布、快捷键（`Ctrl+S`/`Ctrl+Z`/`Ctrl+Y`/`Ctrl+D`/`Delete`）、副本弹窗与删除引用影响确认弹窗 |
| [`editor/frontend/components/node_workspace.js`](../editor/frontend/components/node_workspace.js) | SVG 贝塞尔连线层 + 宽透明命中路径 + 端口吸附实时校验 + 16 类深色节点卡片 + 折叠/展开 + 框选与多选拖动 + 光标缩放与平移 + 适应全部 + 可交互小地图（Minimap）+ `setPointerCapture` 容错保护 |
| [`editor/frontend/components/property_panel.js`](../editor/frontend/components/property_panel.js) | 全结构化 `choice` 编辑器（选项增删排序、目标下拉、`condition`/`lockCondition`、`set[]` 变量修改）、全结构化 `if` 多分支/单分支编辑器（`ALL`/`ANY`/`NOT` 条件构建器与目标下拉）、多选批量操作面板、聚焦不失焦更新 |
| [`editor/frontend/components/diagnostics_panel.js`](../editor/frontend/components/diagnostics_panel.js) | 双向 JSON 编辑器（支持直接编辑当前节点与 `story.json` 并一键应用同步画布，自动拦截污染字段；`story.editor.json` 只读） |
| [`editor/frontend/components/toolbar.js`](../editor/frontend/components/toolbar.js) & [`editor.css`](../editor/frontend/css/editor.css) | 接入 `撤销`/`重做`/`复制副本` 按钮及双文件脏状态标签；响应式换行工具栏（零右侧裁切） |
| `SenrenBankaCustomMod/stories/demo/story.editor.json` | 升级至 `0.5.2` 格式（含 68 条 `nodeOrder` 与指纹）；运行时 `demo/story.json` 字节级零修改 |

---

## 2. 自动化测试与实机验证汇总

| 测试套 | 日志 / 证据 | 结果 |
| --- | --- | --- |
| Node.js 图模型与历史单元测试（14 项核心断言） | [`editor/tests/stage5_step2_test.log`](../editor/tests/stage5_step2_test.log) | **13/13 tests PASS（0 FAIL）** |
| Python 阶段 5-2 后端测试（版本/保护/副本/重排/删除） | [`editor/tests/stage5_step2_test.log`](../editor/tests/stage5_step2_test.log) | **4/4 OK** |
| Python 阶段 5-1 后端回归测试 | [`editor/tests/stage5_step2_test.log`](../editor/tests/stage5_step2_test.log) | **10/10 OK** |
| 真实浏览器 20 步 Demo 副本全流程实测（`demo_s5_2_test`） | 下述截图 | **20/20 PASS**，修复后 **0 控制台错误** |
| Steam 实机解耦引擎回归测试 | [`engine_regression_test.log`](../SenrenBankaCustomMod/diagnostics/engine_regression_test.log) | **PASS=24 FAIL=0** |
| Steam 实机阶段 4-4 项目集成测试（双路线双结局） | [`stage4_step4_integration.log`](../SenrenBankaCustomMod/diagnostics/stage4_step4_integration.log) | **PASS=19 FAIL=0** |
| Steam 实机编辑器改动副本冒烟测试（`demo_s5_2_test`） | [`stage5_step2_copy_smoke.log`](../SenrenBankaCustomMod/diagnostics/stage5_step2_copy_smoke.log) | **PASS=4 FAIL=0**（69 节点加载、复制节点 `node_say_001` 真实执行、双结局全部到达） |

### 实机浏览器截图证据

- 保存态（`UTF-8 BOM` 校验 + `.bak` 备份 toast + 0 错误 0 警告）：[`editor_stage5_2_saved.png`](../editor/tests/shots_step2/editor_stage5_2_saved.png)
- 刷新恢复态（节点数 69、对白内容与视口缩放 `25%` 持久化恢复）：[`editor_stage5_2_reload.png`](../editor/tests/shots_step2/editor_stage5_2_reload.png)
- 最终布局优化态（工具栏零裁切、SVG 贝塞尔曲线、小地图清晰无遮挡、0 控制台错误）：[`editor_stage5_2_final.png`](../editor/tests/shots_step2/editor_stage5_2_final.png)

---

## 3. 浏览器实测发现与当场修复

1. **`setPointerCapture` 报错**：合成指针事件缺少活跃 `pointerId` 时抛出 `InvalidStateError`。已封装 `safeCapture(el, pointerId)` 防护，复测 **0 控制台错误**。
2. **工具栏窄视口裁切**：1440px 以下宽度时顶栏右侧状态徽章与画布缩放按钮溢出。已调整 `.toolbar` / `.canvas-toolbar` 为自适应换行布局，并缩短 `#story-select` 最大宽度、增加 `.canvas-hint` 右侧避让 `.canvas-minimap`。
3. **Toast 遮挡小地图**：将 `.toast-container` 从右下移至右上（`top: 56px; right: 16px;`），避免遮挡右下角 Minimap。

---

## 4. 项目与原版游戏保护核验

- 临时测试副本 `demo_s5_2_test` 与临时脚本 `test_s5_2_copy_steam.tjs` 已在验证完成后清理，`manifest.json` 仅保留正式 `demo`。
- 正式 `SenrenBankaCustomMod/stories/demo/story.json` 通过 **UTF-8 BOM 与字节级未改动** 校验。
- `%APPDATA%\YuzuSoft\SenrenBanka\senrenbanka.cfu` 已通过 `enable_mod.ps1` 恢复静默 MOD 引导。
- `D:\Steam\steamapps\common\SenrenBanka` 核对 `diagnostics/results/baseline_files.json`：**85/85 文件全部存在且大小零差异**（仅 `savedata/steam_autocloud.vdf` 与官方补丁子目录两文件作为基线平铺键外记录），零 `SenrenBanka.exe` 残留进程。

---

## 5. 已知限制与下一阶段（5-3）

- 当前编辑器画布仍为节点结构编辑，尚未接入原版背景/CG 缩略图与音频试听增强（计划于**阶段 5-3**推进）。
- 当前仅提供静态/JSON 预览，尚未提供 Web 静态舞台模拟预览与变量调试器（计划于**阶段 5-4**推进）。
- 若需从编辑器直接一键触发 Steam 游戏热重载，计划于**阶段 5-5**整合评估。
