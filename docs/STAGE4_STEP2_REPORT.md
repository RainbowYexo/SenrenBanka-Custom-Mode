# 阶段 4 — 第二步交付报告：剧情渲染与角色管理系统

> **所属阶段**：阶段 4 — 第二步（`say`、`narrate`、`background`、`character`、`expression`）  
> **测试环境**：Steam 正版《千恋＊万花》（`Kirikiri Z 1.2.0.3` / `TJS2/2.4.28` / `1920×1080`）  
> **核心测试脚本**：[test_stage4_step2.tjs](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/test_stage4_step2.tjs)  
> **测试日志**：[stage4_step2_test.log](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/stage4_step2_test.log)  
> **汇总结果**：**14/14 断言 PASS**（覆盖全部 Test 1 ~ Test 12），且已完成真实画面抓图目视核验。

---

## 一、现有代码复查结论与接口对齐

在编写第二步模块前已复查 `CommandRegistry.tjs`、`StoryEngine.tjs`、`story.json`、`STORY_SCHEMA.md`、`RUNTIME_API_REPORT.md`、`bootstrap/*` 与 `scripts/main.tjs`：

1. **核心契约零改动**：`CommandRegistry.tjs` 与 `StoryEngine.tjs` 原封未动，新模块全部通过 `registerCommands(registry)` 挂载，严格遵守返回值契约（`continue` / `wait` / `jumped` / `ended` / `error_skip`）。
2. **原生舞台与 UI 复用边界说明**：
   - `global.world_object`（364 成员）确认存在并在 `RenderAdapter.init()` 中实时探测记录（`world=1`）。
   - 由于 `world.tjs`、`StandLayer.tjs`、`MessageLayer.tjs`、`rendermsgwin.tjs` 在 `data.xp3` 中均为 `TJS2100` 编译字节码，且原版 `message0` 绑定于 `CustomTitle`，**为杜绝破坏原版标题界面和未验证内部调用崩溃**，本步采用：
     - 在 `kag.fore.base` 上挂载独立 `1920×1080` 舞台根层（`absolute = 2000000`），完全不修改 `world_object.envobjects` 或原版 UI；
     - `DialogueManager` 将渲染逻辑抽离为可替换的 `_SCMOverlayDialogueRenderer` 并暴露 `setRenderer(r)`，方便后续安全对接原生对话框。
3. **TJS2 运行时关键约束**（均已在代码中遵守）：
   - 统一使用标准 TJS2 `class` 与 UTF-16LE BOM；
   - 禁用 `finally`、使用 `String.substring(start, length)`、避免双字符串 `String.replace`；
   - **`Layer.drawText` 必须传 24-bit `0xRRGGBB`**（本步目视抓图实测发现传 32-bit `0xAARRGGBB` 会渲染为黑色，已修复并复验）。

---

## 二、新增与更新文件结构

| 模块 | 文件路径 | 职责说明 |
| :--- | :--- | :--- |
| 渲染适配层 | [RenderAdapter.tjs](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/engine/RenderAdapter.tjs) | 封装原版舞台探测、独立根层、`Layer` 生命周期追踪（`alloc`/`free`/`active`/`peak`）、PNG/JPEG 加载与 Alpha 无损缩放、复合画面 BMP 抓图 |
| 场景管理 | [SceneManager.tjs](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/engine/SceneManager.tjs) | 注册 `background` 指令；严格复用 `__bg_back__`/`__bg_front__` 双层，支持纯色、CG 标记、相对路径安全校验与无阻塞 `Timer` 淡入淡出 |
| 角色管理 | [CharacterManager.tjs](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/engine/CharacterManager.tjs) | 注册 `character`/`expression` 指令；每个 `charId` 仅创建 1 个 `Layer` 并在表情/位置/隐藏/重显间全程复用；内置 `left`/`center`/`right` 站位与完整状态查询 |
| 对话管理 | [DialogueManager.tjs](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/engine/DialogueManager.tjs) | 注册 `say`/`narrate` 指令；分离 `_SCMOverlayDialogueRenderer`；支持姓名栏、旁白、逐字显示、快速补全、鼠标/空格/回车推进、中文标点禁则换行、暂停/恢复与 500 条历史记录 |
| 主入口 | [main.tjs](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/scripts/main.tjs) | 连接 `StoryEngine` + 4 个管理模块至 `F9` 与非破坏性标题悬浮按钮；支持左键/空格/回车推进、`P` 暂停/恢复、`ESC`/`F9`/右键/按钮随时退出并清理舞台 |
| 示范剧情 | [story.json](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/stories/demo/story.json) | UTF-8 BOM；更新为真实相对素材路径；`start` 下提供完整可交互线性演示，后部保留 `branch_demo`/`route_dispatch`/`branch_tea`/`branch_shrine` 标签结构 |
| 构建与测试 | [gen_step2_assets.py](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/gen_step2_assets.py) / [build_engine_step2.py](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/build_engine_step2.py) / [test_stage4_step2.tjs](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/test_stage4_step2.tjs) | 占位素材生成校验、模块构建与 12 项 Steam 真机测试 |

### 原创占位 Demo 图片素材（`stories/demo/assets/`）

- 背景（`1920×1080` RGB PNG）：`backgrounds/shrine_evening.png`、`backgrounds/tea_room.png`
- 茜立绘（`640×960` RGBA PNG，四角 Alpha=0）：`characters/akane/{normal,smile,surprised}.png`
- 栞立绘（`640×960` RGBA PNG，四角 Alpha=0）：`characters/shiori/{normal,smile,blush}.png`

---

## 三、全部 12 项实机测试结果

来自 [stage4_step2_test.log](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/stage4_step2_test.log)（复验 `PASS=14 FAIL=0`）：

| 测试项 | 断言 / 关键日志数据 | 引擎执行 | 资源加载 | 实际画面 |
| :--- | :--- | :---: | :---: | :---: |
| Setup | `world=1`, `nodes=26` | ✅ | ✅ | — |
| **Test 1** 单独显示背景 | `active=2`, `shot_t1_bg.bmp` (8.29 MB) | ✅ | ✅ | ✅ 目视确认黄昏鸟居背景完整清晰 |
| **Test 2** 连续切换背景 100 次 | `switches=101`, `alloc=2->2`, `active=2->2`（**0 新增对象累积**） | ✅ | ✅ | — |
| **Test 3** 显示茜立绘 | `akane/normal.png`, `pos=(480,1104)`, `displayName=茜` | ✅ | ✅ | ✅ |
| **Test 4** 显示栞立绘 | `shiori/normal.png`, `pos=(1440,1104)`, `displayName=栞` | ✅ | ✅ | ✅ |
| **Test 5** 同时显示两名角色 | `activeLayers=4`, `shot_t5_two_chars.bmp` | ✅ | ✅ | ✅ 目视确认左右站位与 Alpha 透明边缘无黑边 |
| **Test 6** 切换角色表情 | `akane->smile`, `shiori->blush`, `alloc=4->4`（**0 新建图层**） | ✅ | ✅ | ✅ 目视确认笑眼张嘴与害羞红晕清晰切换 |
| **Test 7** 隐藏并重显角色 | `hide` 后 `visible=0`，重显 `surprised` 后 `visible=1`, `alloc=4` | ✅ | ✅ | ✅ 见 `shot_t8_dialogue.png` 左侧茜 `surprised` |
| **Test 8** 中文姓名与长对话 | `say` + `fastComplete`, `len=56`, `history=1`, `shot_t8_dialogue.bmp` | ✅ | ✅ | ✅ 修复后目视确认纯白文字+阴影+姓名栏 `茜`+两行正确换行 |
| **Test 9** 旁白与推进 | `isNarration=1`, `speaker=""`, `history=2`, `shot_t9_narrate.bmp` | ✅ | ✅ | ✅ 目视确认姓名栏隐藏、米白旁白文字清晰 |
| **Test 10** 混合指令完整流程 | `steps=8`, `ending=step2_demo_end`, `finalBg=tea_room.png` | ✅ | ✅ | ℹ️ 淡入与流程断言通过，未单独抓图茶室终帧 |
| **Test 11** 中途退出与清理 | `alloc=10 free=10 active=0`, `rootAlive=0` | ✅ | — | — |
| **Test 12** 返回原版界面 | `baseChildren=10->10`, `bgmVol=100000` | ✅ | — | — |

---

## 四、实际画面核验发现与修复记录（重要）

首轮运行 14/14 自动化断言虽已通过，但在使用 `read_file` **实际目视检查** `shot_t8_dialogue.png` 与 `shot_t9_narrate.png` 时发现：
- **问题**：对话文字、姓名栏 `茜` 与提示语均被渲染为**黑色**（几乎无法阅读），尽管边框金色与背景紫色完全正常。
- **根因**：`Layer.drawText` 的 `color` 参数接受 **24 位 `0xRRGGBB`** 而非 32 位 `0xAARRGGBB`（先前传了 `0xFFFFFFFF`）。
- **修复**：在 `_SCMOverlayDialogueRenderer.render()` 与 `_SCMTitleButtonLayer.redraw()` 中统一显式设置 `face = dfAuto`、`holdAlpha = false`，将颜色改为 24 位 `0xRRGGBB` 并添加黑色投影描边。
- **复验截图**：[shot_t8_dialogue.png](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/shots/shot_t8_dialogue.png)、[shot_t9_narrate.png](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/shots/shot_t9_narrate.png) 已确认文字锐利清晰、姓名栏/旁白切换准确、换行排版工整。

---

## 五、四维度结果区分评估

| 维度 | 当前状态 | 说明 |
| :--- | :---: | :--- |
| **引擎执行成功** | ✅ 已实证 | 14/14 断言 PASS，100 次背景切换零泄漏，`alloc=10 free=10 active=0` |
| **图像资源加载成功** | ✅ 已实证 | 2 张 `1920×1080` RGB 背景 + 6 张 `640×960` RGBA 立绘全部加载并验证四角透明 |
| **实际画面显示正确** | ✅ 已目视验证（5 帧） | 已目视核验 `shot_t1_bg`、`shot_t5_two_chars`、`shot_t6_expressions`、`shot_t8_dialogue`、`shot_t9_narrate`；`tea_room.png` 淡入终帧与原版标题右上角悬浮按钮待实机目视确认 |
| **用户手动操作体验** | ⏳ 待用户实机体验 | 按 `F9` / 点击右上角按钮启动、逐字打字机速度、左键/空格/回车推进、`P` 键暂停/恢复、`ESC`/右键退出均已接入，请你在游戏内手动点按体验 |

---

## 六、当前配置状态与下一步建议

- **当前状态**：`senrenbanka.cfu` 已恢复常规静默启用模式（指向 `SenrenBankaCustomMod/bootstrap/startup.tjs`，未开启 `forcelog`）；`senrenbanka.cfu.orig` 备份与游戏目录原版文件保持 100% 未改动。
- **下一步（阶段 4 — 第三步 / 第四步）**：接入 `AudioManager.tjs`（BGM/SE 播放与淡入淡出、`wait`、`transition` 基础效果），或按需先接入 `choice` 分支选项 UI 与 `SaveManager.tjs` 独立存档系统。
