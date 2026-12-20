# Changelog

本项目遵循基于阶段迭代的变更记录规范。所有条目均以实际源码、配置与测试日志为依据。

## [0.5.1] - 2026-12-20（阶段 5-1：Web 编辑器基础框架）
### Added
- 新增 `docs/EDITOR_ARCHITECTURE.md`、`editor/README.md` 与 `editor/schemas/{story,story_editor}.schema.json`。
- 新增 `editor/server/{config,validator,asset_api,story_api,server}.py`：Python 3.12 标准库本地服务（仅绑定 `127.0.0.1:18450`）、白名单路径沙盒、全 16 类指令与编辑器污染拦截校验器、`original_asset_catalog.json` 只读查询、`story.json`（UTF-8 BOM + `.tmp` 复验 + `.backups/`）与 `story.editor.json` 双文件原子读写。
- 新增 `editor/frontend/` 深色五区原生 Web UI（工具栏、素材浏览器、点阵节点画布、全 16 类指令属性面板、底部诊断与双文件 JSON 预览）。
- 新增 `SenrenBankaCustomMod/stories/demo/story.editor.json`（不污染运行时 `story.json`）。
- 新增 `editor/tests/test_stage5_step1.py`、`editor/tests/stage5_step1_test.log`、`editor/tests/shots_step1/editor_stage5_step1.png` 与 `docs/STAGE5_STEP1_REPORT.md`。
### Fixed
- 修复 `server.py` 路径穿越请求返回 `400` 而非 `403` 的问题，统一拦截返回 `403`。
- 优化 `editor/frontend/css/editor.css` 窄视口响应式布局，解决工具栏选择器、画布标题换行及属性面板裁切问题。
### Tested
- `editor/tests/stage5_step1_test.log`: **10/10 OK**
- 真实浏览器端到端验证：0 控制台错误 / 全部 HTTP 200 / 编辑-预览-还原-UTF-8 BOM 保存-校验通过
- `stage4_step4_integration.log`（编辑器保存后 Steam 实机复测）: **PASS=19 FAIL=0**

## [0.4.5] - 2026-12-20（阶段 4-5：独立存档系统）
### Added
- 新增项目管理文档 `PROJECT_HANDOFF.md`、`CHANGELOG.md`、`README.md` 与 `.gitignore`，初始化 Git 仓库并建立阶段 4-4 基线提交。
- 新增 `SenrenBankaCustomMod/diagnostics/probe_save_io_{write,read}.tjs` 完成 TJS2 实机写盘探针，确认 `Array.save` 输出 UTF-16LE BOM、`Array.load` 同时兼容 UTF-16LE BOM 与外部 UTF-8 BOM、`Storages.deleteFile`/`copyFile` 可用、`Layer.saveLayerImage` 支持 `320×180` 缩略图。
- 新增 `SenrenBankaCustomMod/engine/SaveManager.tjs`（含 `global._SCMJsonStringify`）：12 常规槽 + `quick` + `auto`、`saveSchemaVersion: 1`、`320×180` 缩略图捕获与降级、`.tmp` 原子校验写入、`simulateWriteFailure` 故障注入钩子、坏档/版本不兼容/剧情不匹配隔离及 `isLoading` 防误自动存档锁。
- 新增阶段 4-5 实机测试套件 `test_stage4_step5_save.tjs` 与 `test_stage4_step5_restart.tjs` 及报告 `docs/STAGE4_STEP5_REPORT.md`。
### Changed
- `RenderAdapter.tjs`：`_compositeChildren` 支持 `excludeSet`，新增 `captureStageThumbnailBmp()`。
- `StoryEngine.tjs`：修复 `importState()` 清理残留选择/等待态及 `globalVars` 重复导入问题，新增 `restoreWaitNodeIfNeeded()`。
- `SceneManager.tjs`：追踪资源来源/差分/适配模式与特效黑幕状态，新增 `exportState()` / `restoreState()`。
- `CharacterManager.tjs`：清理双倍空行，追踪 `source`/`diff`/`explicitSrc`，新增 `exportState()` / `restoreState()`。
- `AudioManager.tjs`：修复 `bgmSource` 未更新问题并追踪 `bgmRawSrc` 与语音元数据，新增 `exportState()` / `restoreState()`。
- `DialogueManager.tjs`：历史记录保留 `charId`/`voice`/`voiceSource`，新增 `exportHistory()` / `importHistory()` / `exportState()` / `restoreState()`（不重复写入 Backlog）。
- `OriginalUiRenderer.tjs`：新增独立存取档面板（12 槽网格 + `Q.SAVE`/`AUTO`）与覆盖/读取确认弹窗。
- `scripts/main.tjs`（`v0.4.5`）：接线 `Q.SAVE`/`Q.LOAD`/`SAVE`/`LOAD`、选项自动存档与 `ESC`/右键分层关闭。
### Fixed
- 修复 `OriginalUiRenderer.tjs` 的 `Layer` 子类 `_SCMSaveSlotCard` 内 `new Layer(...)` 误解析为自身构造函数导致 `Called method is not implemented` 的问题（改为 `new global.Layer(...)`）。
### Tested
- `engine_regression_test.log`: **PASS=24 FAIL=0**
- `stage4_step4_integration.log`: **PASS=19 FAIL=0**
- `stage4_step5_save_test.log`: **PASS=19 FAIL=0**
- `stage4_step5_restart_test.log`: **PASS=4 FAIL=0**

## [0.4.4] - 2026-12-20（阶段 4-4：剧情交互与双路线 Demo）
### Added
- 新增 `SenrenBankaCustomMod/engine/VariableManager.tjs`：支持 `local`/`global` 作用域、`int`/`real`/`String`/`bool`、算术与 `toggle` 运算、`valueVar` 及嵌套 `all`/`any`/`not` 复合条件，预留 `exportState()` / `importState()`。
- 新增 `SenrenBankaCustomMod/engine/ChoiceManager.tjs`：复用原版 `image/select_normal.png` 与 `image/select_on.png`，支持 2～6 选项居中布局（`y=48..760`）、鼠标点击/悬停、键盘 `↑`/`↓`/`Enter`/`Space`/`ESC`、锁定项视觉与防连击锁。
- 新增解耦引擎回归测试 `test_engine_regression.tjs` + `fixtures/regression_story.json`（同步更新 `test_story_engine.tjs`）。
- 新增阶段 4-4 项目集成测试 `test_stage4_step4_integration.tjs`。
### Changed
- 升级 `StoryEngine.tjs` 委托 `VariableManager`，支持 `if.branches` + `defaultTarget`、`choice` 锁定/隐藏/默认项/取消与 `WaitManager` 事件联动。
- 更新 `scripts/main.tjs` 接入 `VariableManager`、`ChoiceManager` 与 Auto/Skip 挂起逻辑。
- 重建 `stories/demo/story.json` 为 6 幕双路线原创 Demo（`yoshino` / `murasame`，68 节点，10 标签，双结局）。
### Tested
- `engine_regression_test.log`: **PASS=24 FAIL=0**
- `stage4_step4_integration.log`: **PASS=19 FAIL=0**

## [0.4.3] - 2026-12-20（阶段 4-3：音频、转场与原版 UI）
### Added
- 新增 `SenrenBankaCustomMod/engine/WaitManager.tjs`：单共享 16ms `Timer`、6 类等待、幂等触发、暂停冻结、跳过与取消清理。
- 新增 `SenrenBankaCustomMod/engine/AudioManager.tjs`：基于 `_SCMManagedSoundBuf extends WaveSoundBuffer(null)` 实现 BGM 淡入淡出/平滑切换、16 并发 SE 池、语音完成回调/跳过/重播、原版 `kag.bgm` 静音还原。
- 新增 `SenrenBankaCustomMod/engine/OriginalUiRenderer.tjs`：通过 `PSDLayer` 复用 `uipsd/cn/window_cn.pimg`、`uipsd/cn/backlog_cn.pimg`、`image/sys/clickglyph.png` 与底栏 11 个快捷按钮。
### Changed
- 升级 `SceneManager.tjs` 复用固定 3 图层（`__bg_back__`/`__bg_front__`/`__fx_overlay__`），实现 `fade_in`/`fade_out`/`crossfade`/`dissolve`/`flash`/`shake` 与 4 种缓动。
- 更新 `DialogueManager.tjs` 接入 `say.voice` 并支持可插拔渲染器。
### Tested
- `wait_manager_test.log`: **PASS=14 FAIL=0**
- `audio_manager_test.log`: **PASS=10 FAIL=0**
- `stage4_step3_test.log`: **PASS=18 FAIL=0**（含 100 次转场零泄漏）

## [0.4.2-orig] - 2026-12-20（原版素材兼容与目录索引）
### Added
- 新增 `SenrenBankaCustomMod/engine/OriginalAssetAdapter.tjs`：解析原版 `*_info.txt`/`*_0.txt` 合成 `.tlg` 立绘（含腮红正片叠底）、通过 `PSDLayer.updateDisp()` 加载 `.pimg` 多层 CG、自动裁切背景左右 50px 透明边距、探测 `思源黑体 Medium`。
- 新增 `SenrenBankaCustomMod/engine/OriginalAudioPreview.tjs`（后由 `AudioManager.tjs` 替代，现为遗留未加载模块）。
- 建立 `SenrenBankaCustomMod/assets/original_asset_catalog.json`（623 条虚拟索引），并隔离 `assets/{original,custom,test}/`。
### Tested
- `original_demo_test.log`: **PASS=16 FAIL=0**

## [0.4.2] - 2026-12-20（阶段 4-2：渲染与角色系统）
### Added
- 新增 `RenderAdapter.tjs`、`SceneManager.tjs`、`CharacterManager.tjs`、`DialogueManager.tjs`（含 `_SCMOverlayDialogueRenderer`）。
### Fixed
- 修复 `Layer.drawText` 传入 32 位 `0xAARRGGBB` 导致文字变黑的问题，统一改为 24 位 `0xRRGGBB`。
### Tested
- `stage4_step2_test.log`: **PASS=14 FAIL=0**

## [0.4.1] - 2026-12-20（阶段 4-1：剧情核心）
### Added
- 新增 `CommandRegistry.tjs` 与 `StoryEngine.tjs`。
- 新增 `docs/STORY_SCHEMA.md` 规范。
- 建立标签索引、错误隔离与 200 步死循环防护。

## [0.3.0] - 2026-12-20（阶段 1～3：启动入口、API 测绘与素材兼容）
### Added
- 验证通过官方 `%APPDATA%\YuzuSoft\SenrenBanka\senrenbanka.cfu` `startup=` 链式加载机制（零修改原版游戏目录）。
- 新增 `bootstrap/{startup,compatibility,loader}.tjs`、`config/mod.json`、`enable_mod.ps1`、`disable_mod.ps1`。
- 完成运行时 API 测绘（`docs/RUNTIME_API_REPORT.md`）与外部素材格式兼容矩阵（`docs/ASSET_COMPATIBILITY_REPORT.md`）。
- 归档前期兼容性报告（`docs/COMPATIBILITY_REPORT.md`）。
