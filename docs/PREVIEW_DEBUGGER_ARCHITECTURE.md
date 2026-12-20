# Preview & Debugger Architecture (Stage 5-4, v0.5.4)

本文档定义 **SenrenBanka Custom Mode — 实时剧情预览、模拟运行与调试器**（阶段 5-4）的执行语义审计、双预览架构、调试器数据模型与受控 Steam 实机测试流程。

---

## 1. `StoryEngine.tjs` 与 `VariableManager.tjs` 实测语义审计

通过直接核对源码（`StoryEngine.tjs`、`VariableManager.tjs`）确认以下运行规则，Web 模拟执行器（`preview_engine.js`）严格 1:1 对齐：

1. **生命周期状态**：`idle` | `loaded` | `running` | `waiting` | `paused` | `ended` | `error`（调试器扩展 `breakpoint` 表示断点命中暂停）。
2. **标签索引**：同时收集 `{"type": "label", "name": "..."}` 与任意节点的快捷 `node.label`。
3. **入口规则**：`start()` 优先跳转 `storyData.startLabel`（存在则设为初始 `cursor`），否则从 `0` 开始；调试器支持从任意节点下标 `startFromNode(idx)` 启动。
4. **单步推进与返回值契约**：
   - `"continue"` / `"error_skip"`：`cursor++`
   - `"jumped"`：保持处理器写入的新 `cursor`
   - `"wait"`：停留于当前节点并进入 `waiting`（等待用户点击推进或选择分支）
   - `"ended"`：写入 `endingInfo` 并停止
5. **死循环防护**：单次连续同步执行上限 `maxSyncStepsPerBurst = 200`，超限自动记录错误并暂停（`paused`）。
6. **变量与复合条件**：
   - 作用域：`local`（加载剧情时浅拷贝 `story.variables`）/ `global`。
   - 赋值运算：`=`、`+=`、`-=`、`*=`、`/=`（除零抛异常并记录错误）、`toggle`，支持 `valueVar` / `valueScope`。
   - 条件求值：支持 `all` (AND)、`any` (OR)、`not` (NOT) 任意嵌套；比较符支持 `==`、`!=`、`>`、`>=`、`<`、`<=`、`contains`、`exists`、`truthy`、`falsy`。
7. **分支选择 (`choice`)**：
   - `condition` 不满足时：若 `showWhenLocked` 为真则置 `locked: true`，否则隐藏；另支持 `lockCondition` 与 `disabled`。
   - 默认高亮自动跳过锁定项；`selectChoice` 拒绝越界/锁定项，应用 `chosen.set[]` 后按 `target` 跳转或 `cursor++`。
   - `allowCancel: true` 时允许取消并按 `cancelTarget` 跳转或 `cursor++`。

---

## 2. 双预览架构（明确区分模拟与实机）

### A. Web 模拟预览（`editor/frontend/js/preview/`）

| 模块 | 职责 |
| --- | --- |
| `preview_state.js` | 定义无 DOM 运行态快照与深拷贝回退支持（`currentNode`、`currentCharacterStates`、`currentScene`、`currentDialogue`、`currentChoices`、`variables`、`bgmState`、`seState`、`voiceState`、`executionTrace`、`executionStatus`、`errors`、`breakpoints`） |
| `preview_engine.js` | 纯 JS 16 指令模拟执行器：单步、继续、暂停、回退一步（200 帧快照栈）、任意节点启动、断点暂停与跨越、循环防护、结构化错误字段定位 |
| `preview_bridge.js` | 复用阶段 5-3 受控素材预览桥接解析已验证原版图像/音频（离线或 `metadata_only` 时诚实返回回退原因，不伪造实机渲染） |
| `preview_renderer.js` | 16:9（1920×1080 等比）舞台渲染器：背景/CG、多角色立绘透明层、6 类转场近似动画、对话框/姓名栏、2–6 选项 Box、结局遮罩与 PNG 截图导出 |
| `preview_controls.js` | 预览与调试器工作室弹窗：播放控制栏 + 16:9 舞台 + 四标签调试面板（变量监视 / 执行轨迹 / 断点与选项 / 错误定位与 Steam 报告） |

- **数据来源**：直接读取编辑器内存中**尚未保存**的 `store.state.story` 深拷贝，绝不修改原剧本或磁盘 `story.json`。
- **诚实标记**：舞台顶部常驻标识 **`Web 模拟预览（近似模拟，非 KiriKiriZ 实机渲染）`**。

### B. 受控 Steam 实机测试运行器（`editor/server/steam_test_runner.py`）

只在用户主动发起测试时启动会话，**默认不常驻后台**；绝不修改正式 `stories/demo/story.json`、原版 EXE/DLL/XP3 或 `savedata/`：

1. 先经 `validate_story()` 校验待测剧情（有错误则拒绝启动并返回 HTTP `400`）。
2. 在 `SenrenBankaCustomMod/stories/_steam_preview_<stamp>/` 生成带 UTF-8 BOM 的**独立测试副本**（不写入 `manifest.json`）。
3. 在 `%TEMP%\SenrenBankaSteamTest\` 生成 UTF-16LE BOM 启动脚本，装载 `StoryEngine` + `OriginalAssetAdapter` + `SceneManager` + `CharacterManager` + `AudioManager`。
4. 通过 `enable_mod.ps1` 临时切换启动项并启动 Steam 正版游戏执行指定路线选项，抓取阶段截图 BMP 与完整运行日志。
5. 等待进程正常退出（超时则明确记录 `TIMEOUT_TERMINATED` 并终止进程）。
6. 在 `finally` 中**强制执行清理**：恢复正常 MOD 配置（`enable_mod.ps1`）、删除 `_steam_preview_<stamp>` 并确认不存在、清理临时 IPC/TJS 文件、将截图转存为内存 PNG 并返回完整测试报告（含 `cleanupStatus`）。

---

## 3. 断点与污染隔离

- **断点存储位置**：仅保存在 `story.editor.json` 顶层的 `"breakpoints": ["uid_or_id", ...]` 数组中。
- **硬拦截**：`editor/server/validator.py` 的 `EDITOR_POLLUTION_KEYS` 已加入 `"breakpoints"`、`"previewUrl"`、`"previewToken"`，任何尝试将断点或临时预览字段写入 `story.json` 的操作都会被后端 HTTP `400` 拦截。
