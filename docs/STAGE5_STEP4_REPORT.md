# 阶段 5-4 报告：实时剧情预览、模拟运行与调试器 (`v0.5.4`)

- **完成日期**：2026-12-20
- **当前版本**：`0.5.4`（由阶段 5-3 `0.5.3` / 提交 `7c010f8` 升级）
- **目标游戏**：Steam 正版《千恋＊万花》（AppID `1144400`，目录保持只读、零修改）
- **架构设计**：[`PREVIEW_DEBUGGER_ARCHITECTURE.md`](./PREVIEW_DEBUGGER_ARCHITECTURE.md)

---

## 1. 本阶段核心交付

| 模块 / 文件 | 说明 |
| --- | --- |
| [`docs/PREVIEW_DEBUGGER_ARCHITECTURE.md`](./PREVIEW_DEBUGGER_ARCHITECTURE.md) | `StoryEngine.tjs`/`VariableManager.tjs` 执行规则审计、双预览架构、断点隔离与受控 Steam 实机测试流程 |
| [`editor/frontend/js/preview/preview_state.js`](../editor/frontend/js/preview/preview_state.js) | 无 DOM 运行态快照模型与深拷贝回退支持 |
| [`editor/frontend/js/preview/preview_engine.js`](../editor/frontend/js/preview/preview_engine.js) | 1:1 对齐原版引擎语义的 16 指令模拟执行器：任意节点启动、单步、继续、暂停、回退一步（200 帧快照）、断点命中暂停、死循环保护（`maxSyncSteps = 200`）、结构化错误定位 |
| [`editor/frontend/js/preview/preview_bridge.js`](../editor/frontend/js/preview/preview_bridge.js) | 复用阶段 5-3 受控素材预览桥接（离线或 `metadata_only` 时诚实显示模拟占位，绝不伪造实机渲染） |
| [`editor/frontend/js/preview/preview_renderer.js`](../editor/frontend/js/preview/preview_renderer.js) | 16:9（1920×1080 等比）舞台渲染器：常驻模拟标识、背景/CG、多角色透明立绘层、6 类近似转场、对话框/姓名栏、2–6 选项 Box、结局遮罩与 PNG 截图导出 |
| [`editor/frontend/js/preview/preview_controls.js`](../editor/frontend/js/preview/preview_controls.js) | 预览与调试器工作室弹窗：控制栏 + 16:9 舞台 + 四标签调试器（变量监视 / 执行轨迹点击定位 / 断点与选项 / 错误字段定位与 Steam 实机报告） |
| [`editor/server/steam_test_runner.py`](../editor/server/steam_test_runner.py) | 受控 Steam 实机测试运行器：校验 → 独立副本 `_steam_preview_<stamp>`（UTF-8 BOM）→ `steam://rungameid/1144400` 启动 → 抓取日志与截图 → `finally` 强制删除副本、清理临时文件并恢复 `senrenbanka.cfu` |
| `editor/schemas/story_editor.schema.json` & `validator.py` & `story_api.py` | `breakpoints` 严格隔离保存至 `story.editor.json`；`validator.py` 拦截写入 `story.json`（HTTP `400`） |
| `editor/frontend/components/{node_workspace,property_panel,toolbar}.js` & `store.js` & `app.js` & `editor.css` | 启用顶栏「运行预览」、画布「从此预览」、节点红点断点开关与执行绿框高亮、错误字段参数高亮 |

---

## 2. 20 项测试要求核验矩阵

| # | 测试项 | 验证方式 | 结果 |
| --- | --- | --- | --- |
| 1 | 从第一节点开始模拟 | `test_preview_engine.mjs` + 浏览器 | **PASS** |
| 2 | 从任意节点开始模拟 | `test_preview_engine.mjs` | **PASS** |
| 3 | 普通对话推进与回退一步 | `test_preview_engine.mjs` + 浏览器 | **PASS** |
| 4 | 多角色同屏（芳乃 + 丛雨） | `test_preview_engine.mjs` + 浏览器 | **PASS** |
| 5 | 表情切换与隐藏 | `test_preview_engine.mjs` + 浏览器 | **PASS** |
| 6 | 背景与 CG 切换 | `test_preview_engine.mjs` + 浏览器 | **PASS** |
| 7 | 两选项分支（正式 Demo） | `test_preview_engine.mjs` + 浏览器 | **PASS** |
| 8 | 六选项分支、锁定拦截与取消 | `test_preview_engine.mjs` | **PASS** |
| 9 | `if` 复合条件判断（`all`/`any`/`not`） | `test_preview_engine.mjs` | **PASS** |
| 10 | 好感度变化与实时差值 | `test_preview_engine.mjs` + 浏览器 | **PASS** |
| 11 | `jump` 和 `label` 路由 | `test_preview_engine.mjs` | **PASS** |
| 12 | 两个独立结局（`ending_yoshino_shrine` / `ending_murasame_sweets`） | `test_preview_engine.mjs` + Steam 实机 | **PASS** |
| 13 | 变量监视器 | 浏览器 16 步实测 | **PASS** |
| 14 | 断点暂停与继续（`idx_7`） | `test_preview_engine.mjs` + 浏览器 | **PASS** |
| 15 | 单步执行 (`Step`) | `test_preview_engine.mjs` + 浏览器 | **PASS** |
| 16 | 暂停与继续 | `test_preview_engine.mjs` + 浏览器 | **PASS** |
| 17 | 错误节点与字段定位 | `test_preview_engine.mjs` | **PASS**（`MISSING_TARGET_LABEL` -> `n_jmp.target`） |
| 18 | 超过最大执行步数保护 (`200`) | `test_preview_engine.mjs` | **PASS**（`LOOP_GUARD_TRIGGERED`） |
| 19 | 正式剧情与布局文件零污染 | `test_stage5_step4.py` + 浏览器 | **PASS**（未保存内存编辑实时生效，`breakpoints` 写入 `story.json` 被拒 HTTP `400`） |
| 20 | Steam 实机测试副本完整运行与清理 | `stage5_step4_steam_runner.log` | **PASS**（双路线均 `EXITED_CLEANLY`，`cleanupStatus` 全 `True`） |

---

## 3. 测试日志与截图证据

- 自动化综合日志（**49/49 PASS**）：[`editor/tests/stage5_step4_test.log`](../editor/tests/stage5_step4_test.log)
  - `test_preview_engine.mjs`：**6/6 PASS**
  - `test_asset_binding.mjs`：**4/4 PASS**
  - `test_node_editor_model.mjs`：**13/13 PASS**
  - `test_stage5_step4.py`：**4/4 OK**
  - `test_stage5_step3.py`：**8/8 OK**
  - `test_stage5_step2.py`：**4/4 OK**
  - `test_stage5_step1.py`：**10/10 OK**
- 受控 Steam 实机测试运行器日志：[`stage5_step4_steam_runner.log`](../SenrenBankaCustomMod/diagnostics/stage5_step4_steam_runner.log)
  - `yoshino_route` (`[0, 0]`): **`EXITED_CLEANLY`**, `ending_yoshino_shrine`, `11.55s`, `stand=7 cgBg=3 bgm=1 se=1`, `errors=[]`, `cleanup={tempStoryDeleted:true, tempIpcCleaned:true, cfuRestored:true}`
  - `murasame_route` (`[1, 0]`): **`EXITED_CLEANLY`**, `ending_murasame_sweets`, `12.28s`, `stand=8 cgBg=3 bgm=2 se=2`, `errors=[]`, `cleanup={tempStoryDeleted:true, tempIpcCleaned:true, cfuRestored:true}`
- Steam 回归测试：
  - [`engine_regression_test.log`](../SenrenBankaCustomMod/diagnostics/engine_regression_test.log)：**PASS=24 FAIL=0**
  - [`stage4_step4_integration.log`](../SenrenBankaCustomMod/diagnostics/stage4_step4_integration.log)：**PASS=19 FAIL=0**
- 真实浏览器截图（0 控制台错误）：
  - 断点命中 + 未保存内存对白实时生效：[`editor_stage5_4_breakpoint.png`](../editor/tests/shots_step4/editor_stage5_4_breakpoint.png)
  - 双角色同屏 + 二选项分支 + 音频状态栏：[`editor_stage5_4_dual_choice.png`](../editor/tests/shots_step4/editor_stage5_4_dual_choice.png)
  - 结局达成 + 变量监视完整变化轨迹：[`editor_stage5_4_ending_vars.png`](../editor/tests/shots_step4/editor_stage5_4_ending_vars.png)

---

## 4. 关键问题与当场修复

1. **`stepBack()` 回退落点**：修正 `preview_engine.js` 回退到 `"running"` 快照时自动收敛为 `"waiting"` 或 `"paused"`，确保单步/对话回退体验稳定。
2. **Steam 启动退出码 `53`**：直启 `SenrenBanka.exe` 会触发 `SteamAPI_RestartAppIfNecessary`（父进程返回 `53` 并重启子进程）。已将 `steam_test_runner.py` 改为通过 `os.startfile("steam://rungameid/1144400")` 官方协议启动并轮询进程与日志，实测双路线均稳稳 `EXITED_CLEANLY`。
3. **预览 UI 细节优化**：修正右侧调试器标签单行不换行、选项浮层避让对话框姓名栏、结局遮罩不透明度提高至 `0.95` 避免 CG 占位字样透出。

---

## 5. 原版保护与清理核验

- 残留 `_steam_preview_*` 目录：`0` 个。
- 正式 `SenrenBankaCustomMod/stories/demo/story.json` 保留 **UTF-8 BOM** 且未被修改（`13985` 字节）。
- `%APPDATA%\YuzuSoft\SenrenBanka\senrenbanka.cfu` 已通过 `enable_mod.ps1` 恢复静默 MOD 引导。
- `D:\Steam\steamapps\common\SenrenBanka` 核对 `baseline_files.json`：**85/85 文件全部存在且大小零差异**，无 `SenrenBanka.exe` 残留进程。

---

## 6. 下一阶段（5-5 / 阶段 6）

- **阶段 5-5**：编辑器全流程整合测试、文档完善与一键 Steam 联动打包。
- **阶段 6**：使用可视化编辑器制作包含多场景、多角色、分支、存档与多结局的完整原创剧情 Demo。
