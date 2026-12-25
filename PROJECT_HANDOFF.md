# SenrenBanka Custom Mode — 项目交接文档 (`PROJECT_HANDOFF.md`)

> **最后更新**：2026-12-25  
> **当前版本**：`0.7.0`（已完成游戏内官方 UI **1:1 像素级复刻重构与 Steam 实机 15 屏对比验证**［流程图、`sys_base` + `sys_page0..7` 全部 8 页系统设置、语音收藏夹、快速读档与弹窗、按钮自定义、垂直音量滑块与 `autoskipmark` 状态角标、`PSDLayer` 严格同级图层隔离，关闭后 `alloc=21 free=21 active=0`］、删除剧本 UI 工作流、实机 `manifest.json` 多剧本选择菜单、代码全面审查、死代码清理、前后端性能优化、检查器交互逻辑重构与角色缩放全链路 Bug 修复；此前成果包括 LetsGal Studio 风格 Web 可视化编辑器重构 + 检查器输入/叙事地图拖动修复 + 自动后台/内嵌 KiriKiriZ 实机整帧渲染 + 正版校验与全量 623 项官方素材解锁 + 设置页桥接/MOD 开关 + 消除 cmd 闪窗 + 规范化自定义素材导入/角色服装拆分管理与分区同步 + 批量缩略图加速管线 + 素材库滚动/顺序稳定修复 + `*_censored.pimg` 修复 + 检查器全量同步与内联角色编辑 + 纯文本稿纸双击编辑与双色高亮）  
> **目标游戏**：Steam 正版《千恋＊万花》（AppID `1144400`，含官方补丁）  
> **新对话接手顺序**：先读本文件与 [`CHANGELOG.md`](./CHANGELOG.md)，再核对实际源码、测试日志与 `git status`。

---

## 1. 运行环境与启动机制

- **引擎**：`Kirikiri Z 1.2.0.3` / `TJS2/2.4.28` / `x86-32` / 原生分辨率 `1920×1080`
- **Steam 游戏目录**（**严格只读**）：`D:\Steam\steamapps\common\SenrenBanka`
- **项目工作区**：`D:\Projects\Senrenbanka`
- **官方启动入口机制**：通过用户配置 `%APPDATA%\YuzuSoft\SenrenBanka\senrenbanka.cfu` 中的 `startup=` 选项加载外部 `SenrenBankaCustomMod/bootstrap/startup.tjs`，再由其链式执行 `Scripts.execStorage("startup.tjs")` 拉起原版游戏。
- **启动方式**：必须经 Steam（`steam://rungameid/1144400`）启动（直启 `SenrenBanka.exe` 退出码 `53`）。
- **已确认失败路径**（无需重研）：`patch2.xp3` 与松散 `patch/`（原版硬编码归档挂载清单）、`*.tpm` 自动扫描（商业版构建已关闭）、`content-data\`（未选用）。

## 2. 当前配置与备份状态

- **MOD 启用状态**：静默启用（`senrenbanka.cfu` 中 `startup=` 指向 `SenrenBankaCustomMod/bootstrap/startup.tjs`，未开启 `forcelog`/`logerror`）。
- **原始配置备份**：
  - `SenrenBankaCustomMod/config/senrenbanka.cfu.orig`（SHA-256：`C1E924F89CFDB91EE242E02C02B9DCB97B6B5AF37C1FC597D3B78A02CD40D028`）
  - `SenrenBankaCustomMod/config/senrenbanka.cfu.orig.sha256`
  - `diagnostics/backup/senrenbanka.cfu.bak`（SHA-256 与 `.orig` 一致）
- **统一脚本**：`start_editor.ps1`、`stop_editor.ps1`、`start_game.ps1`（`Normal`/`PreviewBridge`）、`enable_mod.ps1`（启用）、`disable_mod.ps1`（还原 `.orig` 并校验 SHA-256）。
- **MOD 配置文件**：`SenrenBankaCustomMod/config/mod.json`（`hotkey: F9`、`enableTitleButton: true`、`mods[0].entry: scripts/main.tjs`、`version: "0.7.0"`）。

## 3. 禁止修改的原版文件与目录

- `D:\Steam\steamapps\common\SenrenBanka\` 下的**全部文件**（`SenrenBanka.exe`、`steam_api.dll`、`SenrenBanka.cf`、`*.xp3`、`*.xp3.sig`、`plugin\*.dll`、`savedata\` 等）。
- 原版存档目录 `file://./c/users/yexo/appdata/roaming/yuzusoft/senrenbanka/` 中的原版存档数据与 `steam:///` 云存档。
- **版权规范**：严禁提取、复制或重打包官方 XP3 资源到公开 MOD；运行时仅通过 KiriKiriZ 调用已挂载原版资源。

## 4. 实际目录架构

```text
D:\Projects\Senrenbanka/
├── README.md
├── PROJECT_HANDOFF.md
├── CHANGELOG.md
├── .gitignore
├── start_editor.ps1 / stop_editor.ps1 / start_game.ps1
├── enable_mod.ps1 / disable_mod.ps1
├── tools/
│   └── build_release_package.py             # 干净可交付包构建与安全审计 (SenrenBankaCustomMod_0.7.0/)
├── docs/                                    # 阶段报告与 STORY_SCHEMA.md
│   ├── COMPATIBILITY_REPORT.md
│   ├── RUNTIME_API_REPORT.md
│   ├── ASSET_COMPATIBILITY_REPORT.md
│   ├── ORIGINAL_ASSET_CATALOG.md
│   ├── ORIGINAL_ASSET_COMPATIBILITY_REPORT.md
│   ├── STORY_SCHEMA.md
│   ├── STAGE4_STEP2_REPORT.md
│   ├── STAGE4_STEP3_REPORT.md
│   ├── STAGE4_STEP4_REPORT.md
│   ├── STAGE4_STEP5_REPORT.md
│   ├── EDITOR_ARCHITECTURE.md
│   ├── NODE_EDITOR_ARCHITECTURE.md
│   ├── ASSET_BROWSER_ARCHITECTURE.md
│   ├── PREVIEW_DEBUGGER_ARCHITECTURE.md
│   ├── STAGE5_STEP1_REPORT.md
│   ├── STAGE5_STEP2_REPORT.md
│   ├── STAGE5_STEP3_REPORT.md
│   ├── STAGE5_STEP4_REPORT.md
│   └── STAGE5_STEP5_REPORT.md
├── editor/                                  # 阶段 5+ Web 可视化剧情编辑器 (v0.7.0)
│   ├── server/                              # 本地服务 + KiriKiriZ 预览桥接 + Steam 实机测试运行器
│   ├── frontend/                            # 节点画布 + 三栏素材工作室 + 16:9 模拟预览与调试器
│   ├── schemas/                             # story.schema.json / story_editor.schema.json
│   └── tests/                               # JS/Python 测试套件与实机截图
├── SenrenBankaCustomMod/
│   ├── bootstrap/
│   │   ├── startup.tjs                      # _SCMRoot 引导入口 (0.3.0-phase3)
│   │   ├── compatibility.tjs                # _SCMCompat 环境与标题状态检测
│   │   └── loader.tjs                       # _SCMJsonParser 与 _SCMLoader 多 MOD 加载器
│   ├── engine/
│   │   ├── CommandRegistry.tjs              # 指令注册、分发、异常隔离
│   │   ├── VariableManager.tjs              # local/global 变量、算术与复合条件
│   │   ├── StoryEngine.tjs                  # 剧情核心、标签索引、分支/锁定/取消、死循环保护
│   │   ├── WaitManager.tjs                  # 单共享 16ms Timer 异步等待调度
│   │   ├── RenderAdapter.tjs                # 1920x1080 舞台根层、图层生命周期追踪、抓图
│   │   ├── OriginalAssetAdapter.tjs         # 原版立绘合成、PSDLayer .pimg CG、背景裁边、PreRenderFontEx 内嵌字体读取
│   │   ├── SceneManager.tjs                 # 背景/CG 与 6 种转场（3 复用层）
│   │   ├── CharacterManager.tjs             # 单角色单层复用、原版立绘与外部图双轨
│   │   ├── DialogueManager.tjs              # 打字机、禁则换行、已读状态追踪、say.voice、500 条 history
│   │   ├── ChoiceManager.tjs                # 复用原版 1002×146 select_normal/on.png（无小标题）、2-6 选项交互 UI
│   │   ├── AudioManager.tjs                 # BGM/16 并发 SE/Voice、原版 kag.bgm setVolume+pause 彻底静音与还原
│   │   ├── OriginalUiRenderer.tjs           # 全官方 .pimg UI 复刻 + EdgeShadowDrawText + 左下角说话人头像 + 和纸存读档面板
│   │   ├── SaveManager.tjs                  # 独立 JSON 存档（12+Q+AUTO、320x180 缩略图、原子校验）
│   │   └── OriginalAudioPreview.tjs         # [遗留/未加载] 阶段 4-2 临时音频预览模块
│   ├── scripts/
│   │   └── main.tjs                         # _SCMStoryApp (v0.4.5) 主入口
│   ├── stories/
│   │   ├── manifest.json                    # 注册正式 demo (v4.0.0)
│   │   └── demo/
│   │       ├── story.json                   # 6 幕双路线原创 Demo (68 节点, 10 标签)
│   │       └── assets/                      # 历史残留占位图 (akane/shiori)
│   ├── assets/
│   │   ├── original_asset_catalog.json      # 623 条原版虚拟索引
│   │   ├── original/ custom/ test/          # 三类素材隔离目录
│   │   └── audio/ backgrounds/ characters/ cg/ ui/ # 阶段 3 兼容测试样本
│   ├── config/                              # mod.json 与 cfu 备份
│   ├── saves/                               # 独立存档目录（阶段 4-5 启用）
│   ├── logs/                                # 运行日志 mod.log
│   └── diagnostics/                         # 测试/探测脚本、日志、fixtures/、shots*/
├── diagnostics/                             # 阶段 1-2 实验脚本、结果与 cfu 备份
├── build/ native/ tools/                    # 早期 TPM / XP3 探测遗留产物
```

## 5. 已完成开发阶段

- **阶段 1-2（环境与兼容性路线）**：确认 `senrenbanka.cfu` `startup=` 官方引导方案；排查 `patch2.xp3` / `*.tpm` / `content-data\`；形成 `docs/COMPATIBILITY_REPORT.md`。
- **阶段 3（运行时 API 与外部素材兼容）**：完成 `global.kag`（1,452 成员）与 `global.world_object`（364 成员）测绘、独立最小加载器与 `enable_mod.ps1`/`disable_mod.ps1`、图片/音频兼容性矩阵（推荐 PNG/JPEG、OGG/OPUS/WAV）。
- **阶段 4-1（剧情核心）**：`CommandRegistry.tjs`、`StoryEngine.tjs`、JSON 规范（`STORY_SCHEMA.md`）、标签索引、错误隔离与 200 步死循环防护。
- **阶段 4-2（渲染与角色系统）**：`RenderAdapter.tjs`、`SceneManager.tjs`、`CharacterManager.tjs`、`DialogueManager.tjs`。
- **原版素材集成**：`OriginalAssetAdapter.tjs`、`assets/original_asset_catalog.json`（623 条：`background` 97 / `cg` 53 / `character_stand` 23 / `bgm` 55 / `se` 388 / `voice` 6 / `ui_font` 1；验证状态：`render_verified` 29 / `load_verified` 9 / `path_verified` 4 / `metadata_only` 581）。
- **阶段 4-3（音频、转场与原版 UI）**：`AudioManager.tjs`、`WaitManager.tjs`、6 种转场（`fade_in`/`fade_out`/`crossfade`/`dissolve`/`flash`/`shake`）、`OriginalUiRenderer.tjs`（官方 `window_cn.pimg`、`backlog_cn.pimg`、`clickglyph.png` 与底栏 11 快捷按钮）。
- **阶段 4-4（剧情交互与双路线 Demo）**：`VariableManager.tjs`、`ChoiceManager.tjs`（官方 `select_normal.png`/`select_on.png`）、解耦引擎回归测试与阶段 4-4 项目集成测试、正式 6 幕双路线原创 Demo。
- **阶段 4-5（独立存档系统）**：建立 Git 基线仓库与交接文档；完成 TJS2 实机写盘探针（确认 `Array.save` 写 UTF-16LE BOM、`copyFile`/`deleteFile` 可用）；补齐 6 个核心模块 `exportState`/`restoreState`；实现 `SaveManager.tjs`（12 常规 + `quick` + `auto`、`320×180` 缩略图、原子写入校验、坏档与版本不兼容隔离）及原版风格存取档面板与确认框。
- **阶段 5-1（Web 编辑器基础框架）**：建成 `editor/` 本地服务（Python 3.12 标准库，仅监听 `127.0.0.1:18450`，白名单目录沙盒）、全 16 类指令 `validator.py`、双文件隔离读写（`story.json` UTF-8 BOM + 原子备份 / `story.editor.json` 布局元数据）、只读原版素材索引浏览（623 条）及深色五区前端。
- **阶段 5-2（Web 可视化剧情节点编辑器，`0.5.2`）**：建立无 DOM 纯 JS `graph_model.js` 与 `history.js`（4 级 Runtime↔Editor 对账、抗重排、拖动事务合并与双文件脏状态追踪）；升级 SVG 贝塞尔连线画布（16 类节点卡片、端口吸附校验、框选多选、缩放平移、适应全部、自动排列、Minimap、引用影响删除保护）；升级全结构化 `choice`/`if` 条件与变量编辑器及双向 JSON 编辑器；新增 `duplicate`/`delete` API（保护 `demo`）；通过 27 项自动测试、20 步真实浏览器验证及 Steam 实机 24+19+4 测试。
- **阶段 5-3（原版素材浏览器与节点绑定系统，`0.5.3`）**：完成 623 条原版数据库审计与分页/排序/中/日/ID 别名检索 API、15 名角色四级关联浏览、隔离收藏与最近使用存储（`editor/data/` gitignore）；实现受控 KiriKiriZ 运行时预览桥接（`AssetPreviewBridge.tjs` + `preview_bridge.py`，支持真实 32-bit RGBA 透明立绘/背景/CG 渲染与 BGM/SE/Voice 试听，严格 HTTP `422` 拦截 `metadata_only`）；上线三栏素材工作室模态框与画布拖拽绑定；通过 39 项自动测试、18 步真实浏览器实测（0 控制台错误）及 Steam 实机 `7+24+19` 验证。
- **阶段 5-4（实时剧情预览、模拟运行与调试器，`0.5.4`）**：建立无 DOM `preview_state.js`/`preview_engine.js`（1:1 对齐 `StoryEngine.tjs`/`VariableManager.tjs`，支持 16 指令、任意节点启动、单步/回退/断点/循环防护与错误字段定位）；实现 16:9 模拟舞台渲染器、四标签调试器（变量/轨迹/断点/错误与 Steam 报告）及受控 Steam 实机测试运行器（`steam_test_runner.py`，独立 `_steam_preview_*` 副本、`steam://rungameid/1144400` 启动、强制清理与配置还原）；断点隔离存 `story.editor.json`；通过 49 项自动测试、16 步真实浏览器验证及 Steam 双路线实机与 `24+19` 回归测试。
- **阶段 5-5（最终整合、全面 QA 与正式交付，`0.5.5`）**：消除全部运行时/后端/脚本硬编码个人路径（`System.getArgument("-startup")` 动态 `modRoot` + 注册表/`libraryfolders.vdf` 只读探测 + 按工作区哈希与 PID 隔离唯一 IPC 目录 + 陈旧 IPC 与 `atexit` 自动清理 + 强制回环监听）；上线 `start_editor.ps1` / `stop_editor.ps1` / `start_game.ps1` 与 `tools/build_release_package.py`（产出经自检的干净 `SenrenBankaCustomMod_0.5.5/`）；完成 54 项自动化测试、在线桥接浏览器全流程 QA（19/20 PASS + 宿主机代删 QA 副本，0 控制台错误）、Steam 存档/重启/回归/集成（66/66 PASS）、Steam 测试运行器双路线与正常 `startup.tjs` 启动验证。

## 6. 核心模块与真实公共接口

| 模块 | 类名（挂载于 `global.SenrenCustomMod`） | 核心接口 |
| :--- | :--- | :--- |
| `bootstrap/loader.tjs` | `global._SCMJsonParser` / `_SCMLoader` | `parseVal()`, `registerMod()`, `loadConfig()`, `installHooks()` |
| `engine/CommandRegistry.tjs` | `CommandRegistryClass` | `register(cmdType, handlerFn, meta)`, `unregister()`, `has()`, `list()`, `dispatch(cmdType, engine, node)` |
| `engine/VariableManager.tjs` | `VariableManagerClass` | `resetLocal()`, `hasVar()`, `getVar()`, `setVar(name, val, scope, op)`, `evalCondition(cond)`, `exportState()`, `importState(snap)` |
| `engine/StoryEngine.tjs` | `StoryEngineClass` | `attachWaitManager()`, `loadManifest()`, `loadStoryFromFile()`, `loadStoryFromData()`, `start()`, `step()`, `continueRun()`, `advance()`, `notifyCommandComplete()`, `selectChoice()`, `cancelChoice()`, `pause()`, `resume()`, `stop()`, `resolveAssetPath()`, `resolveOriginalStorage()`, `exportState()`, `importState()`, `restoreWaitNodeIfNeeded()` |
| `engine/WaitManager.tjs` | `WaitManagerClass` / `WaitStoryBridgeClass` | `waitTimeout()`, `waitClick()`, `waitDialogue()`, `waitAnimation()`, `waitAudio()`, `waitEvent()`, `notify*()`, `emitEvent()`, `skip()`, `skipActiveSkippable()`, `cancel()`, `cancelAll()`, `pause()`, `resume()`, `registerCommands()`, `dispose()` |
| `engine/RenderAdapter.tjs` | `RenderAdapterClass` | `init()`, `ensureReady()`, `createLayer()`, `hasLayer()`, `getLayer()`, `loadLayerImage()`, `setLayerPos/Visible/Opacity/Z()`, `destroyLayer()`, `clearAll()`, `captureStageBmp()`, `captureStageThumbnailBmp()`, `getStats()`, `dispose()` |
| `engine/OriginalAssetAdapter.tjs` | `OriginalAssetAdapterClass` | `resolveOriginalStorage()`, `getNativeUiFontFace()`, `parseInfoFile()`, `parseLayoutFile()`, `renderStandToLayer()`, `loadCgToLayer()`, `clearCache()`, `dispose()` |
| `engine/SceneManager.tjs` | `SceneManagerClass` | `attachWaitManager()`, `attachCharacterManager()`, `startTransition()`, `stepTransitionManual()`, `interruptTransition()`, `setBackgroundColor()`, `pause()`, `resume()`, `getState()`, `exportState()`, `restoreState()`, `registerCommands()`, `clear()`, `dispose()` |
| `engine/CharacterManager.tjs` | `CharacterManagerClass` | `registerCommands()`, `hideAll()`, `getCharacterState()`, `getAllCharacterStates()`, `exportState()`, `restoreState()`, `getActiveCount()`, `clear()`, `dispose()` |
| `engine/AudioManager.tjs` | `AudioManagerClass` | `muteOriginalGameBgm()`, `restoreOriginalGameBgm()`, `playBgm()`, `switchBgm()`, `stopBgm()`, `setBgmVolume()`, `pauseBgm()`, `resumeBgm()`, `playSe()`, `stopSe()`, `stopAllSe()`, `playVoice()`, `replayLastVoice()`, `skipVoice()`, `stopVoice()`, `pauseAll()`, `resumeAll()`, `exportState()`, `restoreState()`, `registerCommands()`, `stopAll()`, `dispose()` |
| `engine/DialogueManager.tjs` | `DialogueManagerClass` / `DialogueRendererOverlayClass` | `attachAudioManager()`, `setRenderer()`, `registerCommands()`, `fastComplete()`, `onUserAdvance()`, `pause()`, `resume()`, `hide()`, `getState()`, `exportHistory()`, `importHistory()`, `exportState()`, `restoreState()`, `clear()`, `dispose()` |
| `engine/ChoiceManager.tjs` | `ChoiceManagerClass` / `ChoicePromptBridgeClass` | `showChoices()`, `setSelectedIndex()`, `moveSelection()`, `clickOption()`, `confirmSelected()`, `tryCancel()`, `pause()`, `resume()`, `close()`, `clear()`, `dispose()` |
| `engine/OriginalUiRenderer.tjs` | `OriginalUiDialogueRendererClass` | `setActionCallback()`, `setQuickButtonActive()`, `ensureCreated()`, `render()`, `showToast()`, `openBacklog()`, `closeBacklog()`, `openSavePanel()`, `refreshSavePanel()`, `closeSavePanel()`, `openConfirm()`, `closeConfirm()`, `setHidden()`, `hide()`, `clear()` |
| `engine/SaveManager.tjs` | `SaveManagerClass` / `global._SCMJsonStringify` | `attach()`, `saveSlot()`, `loadSlot()`, `quickSave()`, `quickLoad()`, `autoSave()`, `getSlotMeta()`, `listSlots()`, `listAllSlots()`, `deleteSlot()`, `getStats()`, `dispose()` |
| `scripts/main.tjs` | `_SCMStoryApp` (`global.SenrenCustomMod.demo`) | `open()`, `close()`, `togglePause()`, `onTitleState()`, `onKeyDown()` |

**返回值契约**（`CommandRegistry` / `StoryEngine`）：`"continue"` | `"wait"` | `"jumped"` | `"ended"` | `"error_skip"`。

## 7. 当前正式 Demo

- **入口**：`SenrenBankaCustomMod/stories/manifest.json` -> `SenrenBankaCustomMod/stories/demo/story.json`
- **标题**：`暮色中的约定（双路线原创分支 Demo）`（`version: 4.0.0`，`68` 节点，`10` 标签）
- **角色**：朝武芳乃（`yoshino`）、丛雨（`murasame`）
- **分支与结局**：
  - 芳乃路线：`route="yoshino"`，`affection_yoshino` 达 `3` 触发 `yoshino_special`（`ev101a.pimg` CG）-> `ending_yoshino_shrine`（暮色神社之约）
  - 丛雨路线：`route="murasame"`，`affection_murasame` 达 `3` 触发 `murasame_special`（`朝武_リビングA.png` + 害羞表情）-> `ending_murasame_sweets`（甘味处的微笑）
  - 锁定选项演示：隐藏御守选项（依赖 `secret_charm == true`）

## 8. 编码规范与 TJS2 运行时约束

- **脚本编码**：所有 `.tjs` 文件必须使用 **UTF-16LE with BOM**（`\xFF\xFE`）。
- **JSON 编码**：所有被 KiriKiriZ 读取的 `.json` 文件必须使用 **UTF-8 with BOM**（`\xEF\xBB\xBF`）；原版 `-readencoding=Shift_JIS` 下无 BOM UTF-8 会报宽字符转换错误。
- **TJS2 语法与引擎坑点**：
  - 禁用 `finally` 块。
  - 使用 `String.substring(start, length)`（第二参数为长度而非结束下标）。
  - `Layer.drawText` 颜色参数为 **24 位 `0xRRGGBB`**（传 `0xAARRGGBB` 会变黑）。
  - `WaveSoundBuffer` 构造须传 `null`（`new WaveSoundBuffer(null)`），`totalTime` 须在 `play()` 后读取。
  - `PSDLayer` 切换图层后必须调用 `updateDisp()` 才能合成真实像素。
  - `System.createDirectory` 在此引擎构建中为 `undefined`；但 `Array.save()` 实测会自动创建缺失父目录，且默认写入 **UTF-16LE with BOM**（`"utf8"`/`"utf-8"` 亦然），`Array.save2` 写 ANSI/GBK 勿用，`"\ufeff"` 在 TJS2 中无效勿用；`Storages.deleteFile`/`copyFile` 可用，`Storages.renameFile` 为 `undefined`。
  - 在 `Layer` 子类方法内部实例化临时图层须使用 `new global.Layer(...)`，否则 `new Layer(...)` 会解析为自身构造函数并报 `Called method is not implemented`。
  - TJS2 中 `true`/`false` 的 `typeof` 为 `Integer`（`1`/`0`）；区分容器类型请用 `instanceof "Array"` / `instanceof "Dictionary"`。
  - **推荐外部素材格式**：图片 `PNG`/`JPEG`（勿直接用 `WebP`）；音频 `OGG`/`OPUS`/`WAV`（勿直接用 `MP3`）。

## 9. 已通过的测试及日志位置

| 测试套 | 日志路径 | 结果 |
| :--- | :--- | :--- |
| 自动化综合测试（`v0.7.0` + 游戏内全套官方 UI：4 JS + 7 Python 套） | `editor/tests/` | **85/85 PASS**（Python `53/53` + Node.js `32/32`） |
| 自动化综合测试（`v0.7.0`：4 JS + 6 Python 套） | `editor/tests/` | **80/80 PASS**（Python `48/48` + Node.js `32/32`） |
| 自动化综合测试（`v0.6.0`：4 JS + 6 Python 套） | `editor/tests/` | **77/77 PASS**（Python `47/47` + Node.js `30/30`） |
| 阶段 5-5 自动化综合测试（3 JS + 5 Python 套） | `editor/tests/stage5_step5_test.log` | **54/54 PASS** |
| 阶段 5-5 受控 Steam 实机测试运行器（双路线） | `SenrenBankaCustomMod/diagnostics/stage5_step5_steam_runner.log` | **2/2 `EXITED_CLEANLY`**（全自动清理） |
| 阶段 5-4 自动化综合测试（3 JS + 4 Python 套） | `editor/tests/stage5_step4_test.log` | **49/49 PASS** |
| 阶段 5-4 受控 Steam 实机测试运行器（双路线） | `SenrenBankaCustomMod/diagnostics/stage5_step4_steam_runner.log` | **2/2 EXITED_CLEANLY**（全自动清理） |
| 阶段 5-3 Node.js 素材绑定单元测试 | `editor/tests/stage5_step3_test.log` | **4/4 PASS** |
| 阶段 5-3 Python 后端测试（分页/搜索/四级角色/收藏/422 拦截） | `editor/tests/stage5_step3_test.log` | **8/8 OK** |
| 阶段 5-3 绑定剧情 Steam 实机渲染验证 | `SenrenBankaCustomMod/diagnostics/stage5_step3_steam_verify.log` | **PASS=7 FAIL=0** |
| 阶段 5-2 Node.js 图模型与历史单元测试 | `editor/tests/stage5_step3_test.log` | **13/13 PASS** |
| 阶段 5-2 Python 后端测试（副本/保护/布局/重载） | `editor/tests/stage5_step2_test.log` | **4/4 OK** |
| 阶段 5-2 编辑器改动副本 Steam 冒烟测试 | `SenrenBankaCustomMod/diagnostics/stage5_step2_copy_smoke.log` | **PASS=4 FAIL=0** |
| 阶段 5-1 编辑器后端单元与安全测试 | `editor/tests/stage5_step1_test.log` | **10/10 OK** |
| 阶段 5-2 / 5-1 Steam 实机项目集成测试 | `SenrenBankaCustomMod/diagnostics/stage4_step4_integration.log` | **PASS=19 FAIL=0** |
| 阶段 4-5 独立存档实机测试（T01–T17, T19–T20） | `SenrenBankaCustomMod/diagnostics/stage4_step5_save_test.log` | **PASS=19 FAIL=0** |
| 阶段 4-5 重启恢复测试（T18a–T18d） | `SenrenBankaCustomMod/diagnostics/stage4_step5_restart_test.log` | **PASS=4 FAIL=0** |
| 阶段 4-5 TJS2 写盘探针（Run 1/2） | `SenrenBankaCustomMod/diagnostics/save_io_probe.log` / `save_io_probe_restart.log` | 已验证 |
| 阶段 4-4 解耦引擎回归测试 | `SenrenBankaCustomMod/diagnostics/engine_regression_test.log` | **PASS=24 FAIL=0** |
| 阶段 4-4 项目集成测试（实机） | `SenrenBankaCustomMod/diagnostics/stage4_step4_integration.log` | **PASS=19 FAIL=0** |
| 阶段 4-3 音频/转场/UI 测试 | `SenrenBankaCustomMod/diagnostics/stage4_step3_test.log` | **PASS=18 FAIL=0** |
| `WaitManager` 独立实机测试 | `SenrenBankaCustomMod/diagnostics/wait_manager_test.log` | **PASS=14 FAIL=0** |
| `AudioManager` 独立实机测试 | `SenrenBankaCustomMod/diagnostics/audio_manager_test.log` | **PASS=10 FAIL=0** |
| 原版素材 Demo 验证 | `SenrenBankaCustomMod/diagnostics/original_demo_test.log` | **PASS=16 FAIL=0** |
| 阶段 4-2 渲染与角色测试 | `SenrenBankaCustomMod/diagnostics/stage4_step2_test.log` | **PASS=14 FAIL=0** |
| 实机手动体验日志 | `SenrenBankaCustomMod/logs/mod.log` | 完整走通结局、Backlog、语音重播与退出 |

## 10. 已知问题（审计记录）

1. ~~`AudioManager.bgmSource` 未更新~~（已在阶段 4-5 修复）。
2. ~~`StoryEngine.importState()` 状态残留与重复导入~~（已在阶段 4-5 修复）。
3. ~~各模块缺序列化/恢复接口~~（已在阶段 4-5 补齐）。
4. `WaitManager.handleWait` 仅读取 `node.duration`，未兼容 `STORY_SCHEMA.md` 旧示例字段 `node.ms`。
5. `StoryEngine.selectChoice` 中选项 `set` 数组尚未支持 `valueVar`/`valueScope`。
6. ~~`CharacterManager.tjs` 双倍空行~~（已在阶段 4-5 清理）；`action: "move"` 动画未实现。
7. `OriginalAudioPreview.tjs` 为阶段 4-2 遗留模块，主程序不再加载。
8. ~~部分脚本存在硬编码路径~~（已在阶段 5-5 全部清除，改用动态根目录与注册表/环境变量探测）。
9. ~~`config/mod.json` 与 `bootstrap/startup.tjs` 部分版本号仍停留在 `0.3.0`~~（已在阶段 5-5 全部统一至 `0.5.5`）。
10. `diagnostics/results/baseline_files.json` 记录的 `cfu.sha256` 是启用 MOD 态而非原始 `.orig`（还原请以 `disable_mod.ps1` + `senrenbanka.cfu.orig` 为准）。

## 11. 下一阶段任务

- **阶段 6（可选扩展）**：使用现有完整工具链创作更长篇幅的多章节原创剧情包（无需修改底层引擎或编辑器）。
