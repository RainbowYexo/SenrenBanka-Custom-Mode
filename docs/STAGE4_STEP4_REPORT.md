# SenrenBanka Custom Mode — 阶段 4-4 交付报告 (`STAGE4_STEP4_REPORT.md`)

> **测试环境**：Steam 正版 `SenrenBanka`（AppID `1144400`，含官方 18+ 补丁），`Kirikiri Z 1.2.0.3`，`1920×1080`。  
> **安全保护**：原版游戏目录 `D:\Steam\steamapps\common\SenrenBanka` 保持只读零修改（已通过 `baseline_check.py` 与 `enable_mod.ps1` 恢复静默启用状态）。

---

## 一、核心新增与升级模块

1. **[`VariableManager.tjs`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/engine/VariableManager.tjs)**：
   - 分离 `localVars` / `globalVars` 作用域，支持 `int` / `real` / `String` / `bool`。
   - 运算符：`=` / `+=` / `-=` / `*=` / `/=`（除零保护） / `toggle`，以及 `valueVar` 跨变量赋值。
   - 条件引擎：支持 `all` (AND) / `any` (OR) / `not` (NOT) 嵌套复合逻辑与 `==`/`!=`/`>`/`>=`/`<`/`<=`/`contains`/`exists`/`truthy`/`falsy`。
   - 提供 `exportState()` / `importState()` 完整快照契约，供后续独立存档系统直接接入。
2. **[`StoryEngine.tjs`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/engine/StoryEngine.tjs)**（向后兼容升级）：
   - 内部委托 `VariableManager`（独立使用时自动回退内置实现）。
   - `handleIf` 扩展支持 `branches` 多分支数组 + `defaultTarget` 兜底。
   - `handleChoice` / `selectChoice` / `cancelChoice` 扩展支持 `disabled`、`lockCondition`、`showWhenLocked`、`lockedText`、`defaultIndex`、`allowCancel`、`cancelTarget`、锁定选项拦截与防重复确认锁（`choiceSelecting`）。
   - 选项挂起期间向 `WaitManager` 注册 `choice_resolved` 事件任务，并在选定/取消/退出时精确清理。
3. **[`ChoiceManager.tjs`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/engine/ChoiceManager.tjs)**：
   - **直接复用《千恋＊万花》官方选项纹理**：[`probe_select_ui.png`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/shots_step4/probe_select_ui.png) 实测 `image/select_normal.png`（`1002×146` 深炭黑市松纹金箔）与 `image/select_on.png`（`1002×146` 绯褐樱花箔），搭配 `思源黑体 Medium`。
   - 支持 2～6 个动态居中选项（严格布局在 `y=48..760`，与底栏 `window_cn.pimg` 零重叠）。
   - 支持鼠标点击/悬停、键盘 `↑`/`↓` 切换（自动跳过锁定项并循环）、`Enter`/`Space` 确认、`ESC` 返回剧情（仅 `allowCancel=true` 时）、选项非阻塞淡入、暂停/恢复、防连击重复确认与全量图层清理。
4. **[`main.tjs`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/scripts/main.tjs)**：完成 `VariableManager`、`ChoiceManager`、`WaitManager`、Auto/Skip 自动挂起与恢复、键盘事件路由及退出清理接线。
5. **[`story.json`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/stories/demo/story.json)**（68 节点，10 个标签，UTF-8 BOM）：全新六幕**原创中文对白**双路线分支 Demo（朝武芳乃「暮色神社之约」& 丛雨「甘味处的微笑」），包含主选项、二次好感度选项、条件锁定隐藏选项（`secret_charm`）、复合条件好感度特殊剧情与双结局。

---

## 二、双套测试架构（彻底消除测试债务）

| 测试套 | 定位与依赖 | 脚本 / 夹具 | 实机结果 |
| :--- | :--- | :--- | :--- |
| **引擎回归测试套** | **完全解耦**，不依赖任何正式 Demo 角色/素材/剧情 | [`test_engine_regression.tjs`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/test_engine_regression.tjs) + [`fixtures/regression_story.json`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/fixtures/regression_story.json)（同步更新 [`test_story_engine.tjs`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/test_story_engine.tjs)） | **[`engine_regression_test.log`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/engine_regression_test.log)：PASS=24 FAIL=0**（覆盖全部 19 项原核心断言 + 5 项新变量/复合条件/锁定/取消断言） |
| **项目集成测试套** | 针对当前**正式六幕原版 Demo** 验证原版立绘、音频、选项 UI、双路线、双结局与清理 | [`test_stage4_step4_integration.tjs`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/test_stage4_step4_integration.tjs) | **[`stage4_step4_integration.log`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/stage4_step4_integration.log)：PASS=19 FAIL=0**（覆盖全部 17 项必测项） |

### 关键实机验证指标
- **双路线与双结局**：
  - 路线 A（芳乃）：`route="yoshino"`，`affection_yoshino=2→3`，命中 `yoshino_special`（展示 `ev101a.pimg` CG）→ **`ending_yoshino_shrine`**（暮色神社之约）
  - 路线 B（丛雨）：`route="murasame"`，`affection_murasame=2→3`，切换 `BGM04.opus` + `街_甘味処A.png` → 命中 `murasame_special`（`朝武_リビングA.png` + 害羞表情）→ **`ending_murasame_sweets`**（甘味处的微笑）
- **交互防抖与锁定**：5 次连续确认仅触发 **1 次**（`confirmDelta=1`）；越界 `clickOption(99)`、锁定项 `clickOption(2)` / `selectChoice(2)` 均被准确拦截。
- **异步等待与退出清理**：选择期间 `WaitManager` 持有 `wait_1`（`event` 任务），确认后自动完成 `DONE wait_1`；退出后 `alloc=12 free=12 active=0`、`baseChildren=10->10`、`bgmVol=100000`。

---

## 三、全部 6 张实机截图人工复核

- [`shot_s4_01_choice2.png`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/shots_step4/shot_s4_01_choice2.png)：原版双选项 UI（绯褐樱花箔高亮项 + 深炭黑金箔默认项），位于朝武芳乃与丛雨之间，与底部原版对话框零重叠。
- [`shot_s4_02_choice6.png`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/shots_step4/shot_s4_02_choice6.png)：六选项 UI 布局，含高亮项与半透明锁定项 `［好感度不足］ 探访隐藏的灵刀祭坛`（因紧接上一结局 `fade_out` 遮罩未再次 `fade_in` 故背景为黑，按钮布局、字体与锁定视觉状态均清晰正确）。
- [`shot_s4_03_route_yoshino.png`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/shots_step4/shot_s4_03_route_yoshino.png)：芳乃路线（`神社_神社内A.png` + 微笑立绘 + 原版对话框）。
- [`shot_s4_04_route_murasame.png`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/shots_step4/shot_s4_04_route_murasame.png)：丛雨路线（`街_甘味処A.png` + 微笑立绘 + 原版对话框）。
- [`shot_s4_05_ending_yoshino.png`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/shots_step4/shot_s4_05_ending_yoshino.png)：结局 1「暮色神社之约」（`ev101a.pimg` CG + 原版对话框）。
- [`shot_s4_06_ending_murasame.png`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/shots_step4/shot_s4_06_ending_murasame.png)：结局 2「甘味处的微笑」（`朝武_リビングA.png` + 丛雨害羞立绘 + 原版对话框）。
