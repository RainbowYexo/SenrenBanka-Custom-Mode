# Changelog

本项目遵循基于阶段迭代的变更记录规范。所有条目均以实际源码、配置与测试日志为依据。

## [Unreleased] - 2026-12-22（消除加载期间 cmd 闪窗）
### Fixed
- **彻底消除后台服务运行期间的 cmd / conhost 闪窗**：
  - `editor/server/official_assets.py`：新增 `hidden_subprocess_kwargs()`（`CREATE_NO_WINDOW` + `STARTF_USESHOWWINDOW`/`SW_HIDE`）；将 `is_game_process_running()` 改写为纯 Win32 `ctypes` `CreateToolhelp32Snapshot` 进程快照（零子进程、`<1ms`，彻底移除高频 `tasklist.exe` 闪窗），并将 PowerShell 调用统一加上 `-NoProfile -WindowStyle Hidden` 与 `hidden_subprocess_kwargs()`。
  - `editor/server/preview_bridge.py`：仅在心跳离线时才调用 `is_game_process_running()`；所有 PowerShell `subprocess.run(...)` 统一传入 `-NoProfile -WindowStyle Hidden` 与 `hidden_subprocess_kwargs()`。
  - `editor/server/steam_test_runner.py`：复用 `is_game_process_running()` 并在 `taskkill` 及全部 PowerShell 调用上传入 `hidden_subprocess_kwargs()`。
  - `editor/tests/test_official_engine.py`：新增 `test_09_no_console_flash_helpers` 回归检查，并隔离 `test_07` 的 `ensure_ipc_dir` 防止单元测试干扰用户正在运行的游戏。
### Tested
- 自动化测试套件：**68/68 PASS**（Python `40/40 OK` + Node.js `28/28 PASS`，含零硬编码路径与交付包审计通过）。

## [Unreleased] - 2026-12-21（桥接上线全量解锁 623 项原版素材与自动缩略图）
### Changed
- **后端全量解锁（桥接在线零拦截）**：
  - `editor/server/preview_bridge.py`：在 `request_image_preview()` 与 `request_audio_preview()` 中改为优先检查桥接在线状态，只要桥接上线即**无条件开放全部 623 项原版素材**（图像、背景、CG、立绘、BGM、SE、语音，不再抛出 `metadata_only` HTTP `422`）；新增 `MAX_CACHED_FRAMES = 256` 与 `_image_key_cache` LRU 缓存；`get_bridge_status()` 改为纯只读，避免瞬态进程/单元测试覆写 `config/preview_ipc_dir.txt`。
  - `editor/server/official_assets.py`：新增 `get_fallback_stand_spec()`（同步完成前亦可通过候选元数据直出立绘）与 `get_verified_path_set()`。
  - `editor/server/validator.py` & `editor/server/server.py`：`validate_story()` 支持 `unlock_all_original` / `verified_paths`，桥接在线或已验证素材不再产生 `ASSET_METADATA_ONLY` 警告（离线默认行为与向后兼容测试保留）。
- **前端移除全部「禁止假预览」限制 & 自动填充缩略图**：
  - `editor/frontend/components/assets_workspace.js`：桥接在线后全部原版素材显示绿色 **`原版可用`**（移除「该素材为 `metadata_only`，禁止假预览」与「仅索引 (禁预览)」），项目概况显示 `全部 623 项原版素材已解锁可用`；列表默认每页 `60` 项，进入背景/CG/总览页签即后台顺序自动填充真实 KiriKiriZ 缩略图；进入「角色」、切换角色或点击服装/表情即自动渲染对应透明立绘。
  - `editor/frontend/js/preview/preview_bridge.js` & `editor/frontend/components/asset_browser.js`：桥接在线时放开全部原版场景、立绘与 BGM/SE/语音调用。
  - `editor/tests/test_official_engine.py` 新增 `test_08_fallback_stand_spec_and_validator_unlock`。
### Tested
- 自动化测试套件：**67/67 PASS**（Python `39/39 OK` + Node.js `28/28 PASS`）。
- 实机 API 直连验证（不传 `officialVerified`）：`bg_001`（`ヒロイン_芦花の部屋A.png`、`1280×720`）、`cg_010`（`1280×720`）与 `se_002`（`durationMs=364`）全部直接返回 `200`/`official_verified`。
- 真实浏览器 QA（`http://127.0.0.1:18457/`，`0` 控制台错误、`0` HTTP ≥ 400 / `422`）：`场景 / 背景` 自动填充 `50` 张真实缩略图（`原版可用`），`事件 CG` 自动填充 `8` 张可见缩略图（`END_normal.PNG`、`SD/SD001AA.PNG`、`SD/SD002AA.PNG`、`ev101a.pimg` 等），`常陆茉子 (mako)` 点击即出图且切换 `私服 → 制服` 自动更新，`se_002` `▶ 试听` 按钮可点击。

## [Unreleased] - 2026-12-21（设置页桥接/MOD 开关与后台运行中游戏自动连接）
### Added
- **嵌入式被动桥接（后台游戏在运行即可自动连接）**：
  - `SenrenBankaCustomMod/engine/AssetPreviewBridge.tjs` 新增 `embeddedMode`、`ipcHintPath` 与 `setIpcDir()` / `_syncIpcDirFromHint()`；内嵌模式下 `rootLayer.visible = false` 且 `hitThreshold = 256`（不遮挡游戏画面与点击）、不静音玩家 BGM，收到 `shutdown` 时仅释放离屏渲染层并断开而不关闭游戏。
  - `SenrenBankaCustomMod/scripts/main.tjs` 新增轻量 `_SCMAutoBridgeWatcher`（1.5s 轮询 `config/preview_ipc_dir.txt`，平时零模块加载/零开销，检测到编辑器启动即自动挂载内嵌桥接）。
  - `SenrenBankaCustomMod/diagnostics/run_preview_bridge.tjs` 传入 `hintPath` 以支持编辑器重启后自动重连。
- **后端 MOD 启停与防重复拉起接口**：
  - `editor/server/official_assets.py` 新增 `_decode_krkr_escaped()`、`is_game_process_running()`、`get_mod_status()` 与 `set_mod_enabled()`（安全调用 `enable_mod.ps1` / `disable_mod.ps1` 并校验 SHA-256）。
  - `editor/server/preview_bridge.py` 更新 `ensure_bridge_running(allow_launch=True)`：若游戏已在后台运行则自动等待内嵌桥接上线，绝不重复拉起 Steam；记录 `preBridgeModEnabled` 确保临时桥接退出后严格还原用户原有 MOD 开关状态。
  - `editor/server/server.py` 启动即发布 `preview_ipc_dir.txt`，新增 `GET /api/mod/status`、`POST /api/mod/toggle`，并在 `GET /api/official/status` 中附带 `mod` 字段。
- **设置页「引擎与 MOD」开关面板**：
  - `editor/frontend/components/settings_workspace.js` 新增 **引擎与 MOD** 页签，提供 **启用实机渲染桥接**、`后台未运行时自动拉起引擎`、`检测并连接` / `启动后台引擎` / `断开连接` / `重新同步官方素材` 及 **启用自定义剧情 MOD** 开关与 `.orig` 备份/进程状态展示。
  - `editor/frontend/js/app.js` 新增每 3s 的轻量被动连接监听（游戏在后台启动即自动切至真实 KiriKiriZ 渲染，关闭桥接绝不杀掉玩家游戏）；`top_nav.js` 底部状态栏桥接指示器支持一键直达 `设置 → 引擎与 MOD`。
- `editor/tests/test_official_engine.py` 新增 `test_06_decode_krkr_escaped_and_mod_status` 与 `test_07_ensure_allow_launch_false_waits_cleanly`（共 7 项）。
### Tested
- 自动化测试套件：**66/66 PASS**（Python `38/38 OK` + Node.js `28/28 PASS`，零硬编码路径审计通过）。
- **Steam 实机先启后连验证**：先通过 Steam 正常启动已启用 MOD 的《千恋＊万花》（PID `32028`），再启动编辑器服务（未调用 `ensure`），`< 1s` 内自动以 `mode=embedded` 连接成功并渲染真实 960×540 舞台帧（目检确认清晰无遮挡）。
- **真实浏览器 QA**（`http://127.0.0.1:18457/`，`0` 控制台错误、`0` HTTP ≥ 400）：验证状态栏显示 `已连接后台游戏 · 实机渲染`、舞台显示 `● KiriKiriZ 实机渲染（运行中游戏）`；桥接开关 OFF→ON 切换模拟与自动重连正常；MOD 开关 OFF→ON 正确调用 `disable_mod.ps1`（SHA-256 校验通过）与 `enable_mod.ps1`。

## [Unreleased] - 2026-12-21（Phase 2：检查器输入/叙事地图拖动修复、自动 KiriKiriZ 实机渲染与正版素材自动引入）
### Added
- **后台零手动 KiriKiriZ 实机整帧渲染**：
  - `AssetPreviewBridge.tjs`（v0.5.6）新增 `_SCMPreviewMiniEngine` 与惰性 1920×1080 官方舞台栈（`RenderAdapter` + `SceneManager` + `CharacterManager` + `OriginalUiRenderer` + `ChoiceManager`），支持 `render_stage` 与 `scan_official_assets` 指令；`run_preview_bridge.tjs` 静音标题页 BGM 并离屏挂起窗口。
  - `preview_bridge.py` 新增 `ensure_bridge_running()`（启动后首个心跳自动将 `senrenbanka.cfu` 还原为 `bootstrap/startup.tjs`）、`request_stage_preview()`（SHA-1 64 帧 LRU 缓存）与 `request_scan_official_assets()`；保留未传 `officialVerified` 时对 `metadata_only` 素材的 HTTP `422` 拦截。
  - `preview_renderer.js` 在引擎在线且 `stageCapable` 时自动请求 `POST /api/preview/stage` 显示真实游戏画面（绿色 `● KiriKiriZ 实机渲染` 角标 + 透明点击热区），离线或启动中诚实回退模拟占位。
- **正版《千恋＊万花》只读校验与官方素材自动引入**：
  - 新增 `editor/server/official_assets.py`：只读核验 `SenrenBanka.exe`、`.sig`、6 个官方 `.xp3`/`.sig` 及 `senrenbanka.cfu`，缓存虚拟路径与纯文本立绘元数据至 Git 忽略的 `editor/data/official_verified_assets.json`（零提取/零拷贝官方二进制）。
  - 扩展 `server.py`（`GET /api/official/status|assets|characters|characters/<id>`、`POST /api/assets/preview/ensure`、`POST /api/official/sync`、`POST /api/preview/stage`）。
  - 确定性排序并优选默认服装与表情（芳乃 `巫女服 / 01`、其余主流角色 `私服 / 01`、瑞羽 `白衣 / 01`）。
- 新增后端单元测试 `editor/tests/test_official_engine.py`（5 项）。
### Fixed
- **修复检查器文本框无法正常输入与多行首行裁切**：`property_panel.js` 增加 IME 安全 `compositionstart/compositionend` guards、`rows="4"` 与 `dispose()`；`inspector_drawer.js` 持久化 `#lg-inspector-pane` 容器且跳过 `nodeEdit`/`officialStatus` 重绘；`editor.css` 补充 `.form-row textarea { min-height: 76px; }`；`script_workspace.js` 在 `nodeEdit` 时轻量同步内联卡片并防抖刷新实机预览。
- **修复叙事地图无法拖动**：`narrative_map.js` 支持空白背景拖拽平移（左键/中键）、光标居中滚轮缩放（`0.3–2.0×`）、单张段落卡片拖拽并实时重绘 SVG 贝塞尔连线、`适应全部` 与 `复位布局`；`editor.css` 补充 `.nm-canvas-wrap` 抓手光标与 `touch-action: none`。
- **修复非 Demo 角色立绘预览与子视图切换残留**：`query_official_assets` 与 `preview_bridge.py` 补齐 `officialVerified` 场景下从缓存读取 `standSpec` 的兜底；`assets_workspace.js` 切换子视图时清空旧预览帧并优先选中 `standSpec.defaultDress`/`defaultFace`。
### Tested
- 自动化测试套件：**64/64 PASS**（Python `36/36 OK` + Node.js `28/28 PASS`）。
- 实机与浏览器冷启动端到端 QA（`http://127.0.0.1:18457/`，清空官方缓存、临时副本 `_qa_phase2_copy`）：
  - **后台自动拉起实机渲染**：冷启动 12s 内上线 `KiriKiriZ 1.2.0.3`（`stageCapable: true`），`senrenbanka.cfu` 自动还原为 `bootstrap/startup.tjs`；编辑器预览显示 `● KiriKiriZ 实机渲染` 真实舞台帧。
  - **官方素材自动引入**：**617/617** 条索引虚拟路径实机校验通过、**10/10** 名官方角色完整同步（含 `mako`/`lena` 等非 Demo 角色 `dresses`/`faces`/`standSpec`）；`仅索引` 事件 CG `ev105a.pimg` 与 `常陆茉子 (mako)` 透明立绘均自动实机出图并成功导入副本。
  - **检查器输入 & 叙事地图拖动**：连续中文多行输入不失焦、无首行裁切、实时同步中心卡片与 KiriKiriZ 画面；故事地图平移、缩放至 `112%`、拖卡与蓝图节点拖拽全部通过；控制台错误 `0`、HTTP ≥ 400 为 `0`；正式 `demo/story.json` 与原版目录零改动，退出后零残留进程。

## [Unreleased] - 2026-12-21（LetsGal Studio 风格 Web 可视化编辑器重构）
### Added
- 新增无 DOM 纯 JS 剧本与分析核心 `editor/frontend/js/script_model.js`：`buildScriptOutline`（章节/片段大纲与引用统计）、`computeStageSnapshotAt`（所见即所得舞台快照与背景/立绘/BGM/章节「状态来源」溯源）、`analyzeNarrative`（宏观拓扑、变量读写、分支索引与结局可达性）及 `computeAssetUsageMap`/`getAssetUsage`（资产引用计数）。
- 新增 LetsGal Studio (v4.0.x) 风格前端模块（零构建依赖、纯 ES Modules）：
  - `top_nav.js`（单行顶栏、前进/后退导航、项目菜单下拉、剧本/资产/叙事地图/设置标签、`▶ 运行` 分裂按钮与底部状态栏）。
  - `script_workspace.js`（三栏所见即所得剧本工作台：左大纲树、中「卡片/纯文本稿纸/JSON」三视图与 IME 安全内联编辑 + `Enter` 连续对白 + `Tab` 多列指令与角色表情菜单、右常驻 16:9 实时预览 + OP 进度条 + 状态来源靶心定位 + 可拖动纯净画中画浮窗）。
  - `inspector_drawer.js`（最右侧停靠抽屉与 32px 竖排停靠条：检查器 / 诊断 / 双向 JSON）。
  - `assets_workspace.js`（三栏资产中心：资源总览带绿色 `已引用 N` / 黄色 `未引用` 角标与项目概况、以及三栏角色管理工作台）。
  - `narrative_map.js`（5 视角叙事地图：故事地图宏观拓扑、节点蓝图［复用 `node_workspace.js`］、变量管理、路线与结局分析、剧情检查）。
  - `debug_workspace.js`（四向调试工作台：执行流、大 16:9 舞台、运行变量实时改写、决策、断点、错误/Steam 实机报告、内存快照保存/恢复与可筛选 OP 时间轴）。
  - `settings_workspace.js`（画面与主题：浅色/深色/跟随系统、5 套界面配色［白学家/砂耶之歌/雾蓝档案/樱色恋歌/暮色绘恋］、高级/基础布局、卡片/平铺样式、界面缩放与项目元信息设置）。
  - `command_palette.js`（`Ctrl+K` 全局搜索台词/标签/素材/模块）。
- 新增纯 JS 单元测试 `editor/tests/test_letsgal_ui_models.mjs`（5 项）。
### Changed
- 重构 `editor/frontend/index.html`、`editor/frontend/css/editor.css`、`editor/frontend/js/store.js` 与 `editor/frontend/js/app.js`：全面对齐 LetsGal Studio 视觉 Token 与布局体系，所有 UI 偏好仅存 `localStorage`，保持 `story.json` 双文件隔离与 `EDITOR_VERSION = "0.5.5"` 向后兼容。
### Fixed
- 修复 `script_model.js` 中 `getAssetUsage` 对 `character_stand` 未合并 `char:<id>` 引用数的问题。
- 修复浏览器 QA 发现的资产中心「资源总览 → 已引用」分页截断、角色管理「服装方案」读取 `.costume` 字段、`debug_workspace.js`「继续」按钮在 `say` 等待节点上原地重复执行、模拟水印遮挡左上角章节丝带、以及 `node-bp-btn` 断点圆点按钮样式问题。
### Tested
- 自动化测试套件：**59/59 PASS**（Node.js `28/28` + Python `31/31`）。
- 真实浏览器端到端 QA（`http://127.0.0.1:18457/`，1440×900）：全 5 大工作台与 `_qa_letsgal_copy` 副本流程实测通过（0 条 HTTP ≥ 400 请求、0 条控制台 JS 错误）；复测确认资产「已引用 21 项」、角色服装「巫女服」、故事地图展开、调试「继续」推进与水印分离均已修复；正式 `demo/story.json`（`13985` 字节 UTF-8 BOM）零改动。

## [Unreleased] - 2026-12-20（官方 UI 像素级复刻、内嵌原版字体、说话人头像与标题 BGM 静音修复）
### Changed
- **全运行时官方 UI 像素级复刻（零官方素材提取）**：`OriginalUiRenderer.tjs` 直接在运行时复用游戏已挂载的 `uipsd/cn/window_cn.pimg`、`uipsd/quickmenu.pimg`、`uipsd/chapter.pimg`、`uipsd/cn/sl_save_cn.pimg`、`uipsd/cn/sl_load_cn.pimg`、`uipsd/cn/dialog_cn.pimg`、`uipsd/cn/backlog_cn.pimg` 与 `image/sys/clickglyph.png`，像素级还原对话框叠加色（`0x00B75E74`）、章节角标、底部快捷栏、和纸存读档面板（`DATE`/`CHAPTER`/`COMMENT`、`0001-01..12`、`NEW` 角标与坏档红框）、确认弹窗与 Backlog（单滑块与语音重播按钮）。
- **选项界面对齐原版**：`ChoiceManager.tjs` 移除选项上方小标题栏，2–4 选项使用 1:1 未拉伸 `1002×146` 原版 `select_normal/on.png`（垂直居中修正），选项期间底部切换为官方细条快捷栏；Web 16:9 模拟预览同步移除小标题并对齐比例。
- **原版内嵌字体复用**：`OriginalAssetAdapter.tjs` 改从 `PreRenderFontEx.PreRenderFontInfo` 读取真实 `realFace`（中文 `",Source Han Sans SC Bold,ＭＳ ゴシック"`，纯 ASCII 数字/日期/编号 `",源ノ角ゴシック JP Bold,ＭＳ ゴシック"`），全局关闭假粗体（`bold=false`）并开启抗锯齿（`antialiased=true`），存读档详情栏与卡片字号色值严格对齐实机 `FilterDrawTextParam`（详情 `30px`/`28px`、卡片 `15px`）。
- **官方对话文字颜色与描边阴影**：`DialogueManager.tjs` 新增已读行追踪（`readLines` / `currentLineRead`）；`OriginalUiRenderer.tjs` 与 `ChoiceManager.tjs` 直接调用原版 `global.EdgeShadowDrawText` 与 `kag.getCurrentMessageColor(isRead)`（未读 `0x00FFFFFF`、已读 `0x00EFDFFF`、描边/阴影 `0x002D171D`），移除非官方旁白偏黄着色。
- **对话框左下角说话人头像**：`OriginalUiRenderer.tjs` 新增 `attachCharacterManager(...)` 与 `_updateSpeakerFace(...)`，按 alpha 包围盒裁剪头颈肩并底中对齐官方 `@window:face:rect (283, 1077)` 叠放于 `@logo` 上方（旁白/选项/Backlog/存读档/隐藏 UI 时自动隐藏）；Web 16:9 模拟预览同步新增纯 CSS `.pv-speaker-face` 裁剪显示。
- **标题按钮同步字体**：`scripts/main.tjs` 挂载 `uiRenderer.attachCharacterManager(...)` 并更新标题入口按钮字体为原版内嵌 SC Bold。
### Fixed
- **修复进入自定义模式后标题页音乐仍在播放的问题**：`AudioManager.tjs` 的 `muteOriginalGameBgm()` 由仅设置 `kag.bgm.volume = 0`（对实时 `buf1`/`buf2` 无效）改为同时调用 `setVolume(0)`、归零 `buf1`/`buf2` 的 `volume`/`volume2`、调用 `pause()` 并暂停循环中的 `kag.se` 通道；`restoreOriginalGameBgm()` 在退出时完整还原（确保 `kag.bgm.volume == 100000`）。
- 修复 `PSDLayer.hideAll()` 导致的分组图层透明与同组兄弟层（`chapter.pimg` 数字、`backlog_cn.pimg` 静态滑块）重叠问题。
### Tested
- Steam 实机 TJS2 测试：**66/66 PASS**（引擎回归 `24/24` + 双路线集成 `19/19` + 存档 `19/19` + 重启恢复 `4/4`；`alloc == free`、`active == 0`、`baseChildren=10->10`、`bgmVol=100000`）。
- 自动化测试套件：**54/54 PASS**（Node.js `23/23` + Python `31/31`）。
- 实机截图已逐张人工核验（`shot_s5_03_restored_dual.png`、`shot_s5_01_save_panel.png`、`shot_s5_02_load_confirm.png`、`shot_s4_01_choice2.png`、`shot_s5_06_restored_backlog.png`）：字体清晰无假粗，已读文字中位 RGB `[238, 222, 254]` 对齐官方 `[240, 222, 247]`（`0xEFDFFF`），说话人头像居中 `x=291`（官方锚点 `283`，误差 8px）。

## [0.5.5] - 2026-12-20（阶段 5-5：最终整合、全面 QA 与正式交付）
### Added
- 新增统一启动/停止脚本：`start_editor.ps1`（Python 检查、端口冲突检测、独立无句柄继承后台启动、健康轮询、精确 PID 记录与自动打开浏览器）、`stop_editor.ps1`（校验命令行防误杀其他 Python 进程、自动清理临时 IPC 与提示文件）与 `start_game.ps1`（只读 Steam 目录探测、支持 `Normal` 与 `PreviewBridge` 双模式及 `-DryRun`）。
- 新增本地可交付包构建与自检工具 `tools/build_release_package.py`（自动排除官方素材、私密配置、存档、日志、缓存与大体积 BMP，并扫描运行时硬编码个人路径），产出 `SenrenBankaCustomMod_0.5.5/`。
- 新增 `editor/tests/test_stage5_step5.py`、`editor/tests/stage5_step5_test.log`、`SenrenBankaCustomMod/diagnostics/stage5_step5_steam_runner.log`、`editor/tests/shots_step5/` 与最终交付报告 `docs/STAGE5_STEP5_REPORT.md`。
- 新增受控桥接关闭端点 `POST /api/assets/preview/shutdown`。
### Changed
- **全链路可移植性与安全加固**：
  - `SenrenBankaCustomMod/bootstrap/startup.tjs` 与 `diagnostics/run_preview_bridge.tjs` 改用 `System.getArgument("-startup")` 动态推断 `modRoot`，移除全部硬编码个人路径并同步版本至 `0.5.5`。
  - `StoryEngine.tjs` 与 `SaveManager.tjs` 移除默认硬编码路径，`scripts/main.tjs` 与 `config/mod.json` 版本同步至 `0.5.5`。
  - `editor/server/config.py` 新增 `SENRENBANKA_WORKSPACE`、`SENRENBANKA_GAME_DIR`、`SENRENBANKA_PREVIEW_IPC_DIR`、Steam 注册表与 `libraryfolders.vdf` 只读自动探测、按工作区哈希+PID 隔离的唯一 IPC 目录及 `is_loopback_host()`。
  - `editor/server/preview_bridge.py` 新增 `cleanup_stale_ipc_dirs()` 与 `atexit` 自动清理；`server.py` 默认强制拒绝非回环监听（除非显式 `--allow-non-loopback`），`/api/health` 暴露 `workspaceRoot`、`steamGameDir`、`ipcDir` 与 `service`。
  - `editor/server/steam_test_runner.py` 改为动态注入 `mod_root_posix`、自动探测 Steam 目录及独立 per-PID 临时目录并自动收尾清理。
- 更新 `.gitignore` 忽略本地交付目录 `SenrenBankaCustomMod_*/`。
- 更新 `editor/frontend/index.html` 与 `editor/frontend/components/toolbar.js` UI 版本标识为 `v0.5.5`。
- 更新 `editor/tests/test_stage5_step4.py` 使用 semver 比较替代硬编码 `0.5.4`。
- 同步更新 `PROJECT_HANDOFF.md`、`README.md`、`editor/README.md` 与 `docs/EDITOR_ARCHITECTURE.md` 至 `0.5.5`。
### Fixed
- 修复 `start_editor.ps1` 使用 `Start-Process -RedirectStandardOutput` 在 Windows 下继承父进程管道句柄导致 `subprocess.run(..., capture_output=True)` / `Tee-Object` 阻塞等待 EOF 的问题，改为 `subprocess.Popen(..., close_fds=True, creationflags=DETACHED_PROCESS|CREATE_NEW_PROCESS_GROUP|CREATE_NO_WINDOW)`。
### Tested
- `editor/tests/stage5_step5_test.log`: Node.js **23/23 PASS**（4+13+6）+ Python **31/31 OK**（5+4+8+4+10）= **54/54 PASS**
- 真实浏览器 + 在线 KiriKiriZ 预览桥接（`1.2.0.3`, `1920×1080`）全流程 QA（Parts A–D）：**19/20 PASS**（仅 `DELETE _s5_5_qa_copy` 由宿主机代执行完成并确认删除），**0 控制台错误**、**0 HTTP >= 400 错误**
- Steam 实机存档测试 `stage4_step5_save_test.log`：**PASS=19 FAIL=0**
- Steam 实机重启恢复测试 `stage4_step5_restart_test.log`：**PASS=4 FAIL=0**
- Steam 实机引擎回归 `engine_regression_test.log`：**PASS=24 FAIL=0**
- Steam 实机双路线集成 `stage4_step4_integration.log`：**PASS=19 FAIL=0**
- Steam 实机测试运行器 `stage5_step5_steam_runner.log`：**2/2 `EXITED_CLEANLY`**（芳乃/丛雨双结局、全自动清理通过）
- `startup.tjs` 动态根目录正常启动验证：`mod.log` 确认 `bootstrap start (0.5.5)` 与动态 `modRoot` 正常挂载
- 官方 Steam 目录 `85/85` 文件零缺失/零改动，正式 `demo/story.json`（`13985` 字节 UTF-8 BOM）字节零修改，零残留 `_steam_preview_*` 与临时 IPC 目录

## [0.5.4] - 2026-12-20（阶段 5-4：实时剧情预览、模拟运行与调试器）
### Added
- 新增 `docs/PREVIEW_DEBUGGER_ARCHITECTURE.md` 与 `docs/STAGE5_STEP4_REPORT.md`。
- 新增 Web 模拟预览与调试器模块 `editor/frontend/js/preview/{preview_state,preview_engine,preview_bridge,preview_renderer,preview_controls}.js`：直接读取未保存内存剧本、1:1 对齐 `StoryEngine.tjs`/`VariableManager.tjs` 语义、支持 16 指令/单步/继续/暂停/回退一步/断点/任意节点启动/循环防护/错误字段定位/16:9 舞台与 PNG 截图导出。
- 新增受控 Steam 实机测试运行器 `editor/server/steam_test_runner.py` 与端点 `POST /api/preview/steam/run`、`GET /api/preview/steam/last-report`（独立 `_steam_preview_*` 副本、官方 `steam://rungameid/1144400` 启动、强制清理并恢复 `senrenbanka.cfu`）。
- 新增 `editor/tests/{test_preview_engine.mjs,test_stage5_step4.py,stage5_step4_test.log}`、`SenrenBankaCustomMod/diagnostics/stage5_step4_steam_runner.log` 与浏览器截图 `editor/tests/shots_step4/`。
### Changed
- 升级 `editor/server/__init__.py`、`story_editor.schema.json`、`story_api.py` 与 `validator.py` 至 `0.5.4`：断点仅保存于 `story.editor.json`，`story.json` 严格拦截 `breakpoints`/`previewUrl`/`previewToken`（HTTP `400`）。
- 升级 `node_workspace.js`、`property_panel.js`、`toolbar.js`、`store.js`、`api.js`、`app.js`、`index.html` 与 `editor.css`：启用「运行预览」与「从此预览」，新增节点断点红点、执行节点绿框与错误参数高亮。
- 更新 `editor/tests/test_stage5_step3.py` 将硬编码 `0.5.3` 断言改为与 `EDITOR_VERSION` 比较。
### Fixed
- 修复 `preview_engine.js` `stepBack()` 回退至 `"running"` 快照时未收敛为 `"waiting"`/`"paused"` 的问题。
- 修复 `steam_test_runner.py` 直启 `SenrenBanka.exe` 触发 `SteamAPI` 退出码 `53` 的问题（改为 `os.startfile("steam://rungameid/1144400")` 并轮询进程与日志）。
- 优化预览选项浮层避让对话框姓名栏、结局遮罩不透明背景及调试器标签不换行。
### Tested
- `editor/tests/stage5_step4_test.log`: JS **23/23 PASS**（6+4+13）+ Python **26/26 OK**（4+8+4+10）= **49/49 PASS**
- 真实浏览器 16 步实测（未保存内存编辑/断点/单步/回退/双角色/锁定选项/变量/轨迹/结局）：**16/16 PASS**，**0 控制台错误**
- `stage5_step4_steam_runner.log`（双路线 Steam 实机副本测试）：**2/2 `EXITED_CLEANLY`**，全自动清理通过
- `engine_regression_test.log`: **PASS=24 FAIL=0**
- `stage4_step4_integration.log`: **PASS=19 FAIL=0**

## [0.5.3] - 2026-12-20（阶段 5-3：原版素材浏览器与节点绑定系统）
### Added
- 新增 `docs/ASSET_BROWSER_ARCHITECTURE.md` 与 `docs/STAGE5_STEP3_REPORT.md`。
- 新增受控 KiriKiriZ 运行时预览桥接：`SenrenBankaCustomMod/engine/AssetPreviewBridge.tjs`、`SenrenBankaCustomMod/diagnostics/run_preview_bridge.tjs` 与 `editor/server/preview_bridge.py`（支持 32-bit BGRA BMP 真 RGBA 透明解码、纯内存 PNG 流缓存与临时 BMP 即时销毁、BGM/SE/Voice 试听控制、以及 `metadata_only` **HTTP `422`** 硬拦截）。
- 新增 `editor/frontend/js/asset_browser.js`（兼容重导出）与 `editor/tests/{test_asset_binding.mjs,test_stage5_step3.py,stage5_step3_test.log}`、`SenrenBankaCustomMod/diagnostics/stage5_step3_steam_verify.log` 及浏览器实测截图 `editor/tests/shots_step3/`。
### Changed
- 升级 `editor/server/{__init__,config,asset_api,server}.py` 至 `0.5.3`：新增分页/筛选/排序、中/日/ID 别名搜索、15 名角色四级关联详情（角色→服装→表情→资源）、隔离收藏与最近使用（`editor/data/user_preferences.json`，已 gitignore）以及白名单自定义素材流。
- 扩展 `editor/frontend/js/{graph_model,api,store,app}.js`：新增 `bindAssetToNode` / `createBoundNodeFromAsset`（严格遵循 `STORY_SCHEMA.md` 并接入撤销/重做栈，导出剥离临时预览字段）。
- 升级 `editor/frontend/components/{asset_browser,node_workspace,property_panel,toolbar}.js`、`index.html` 与 `css/editor.css`：左侧快选停靠栏 + 三栏素材工作室模态框、画布 HTML5 拖拽绑定、属性面板「从素材库选择」与 `dress`/`expression` 提示。
- 更新 `editor/tests/test_stage5_step2.py` 移除硬编码 `0.5.2` 断言，改为对比 `EDITOR_VERSION`。
### Fixed
- 修复 KiriKiriZ `bmp32` 预览 Alpha 通道被 Pillow 默认忽略的问题（新增 `_decode_bmp32_rgba`）。
- 修复 `bridge_status.json` 原子交换瞬间读空引发偶发 `BRIDGE_OFFLINE` 与 `audio_stop` 后 `paused` 未复位的问题。
- 优化三栏素材工作室列宽与右侧详情换行，防止徽章与 Alpha 文本贴边。
### Tested
- `editor/tests/stage5_step3_test.log`: `test_asset_binding.mjs` **4/4 PASS**、Node.js 图模型 **13/13 PASS**、Python 5-3 **8/8 OK**、Python 5-2 **4/4 OK**、Python 5-1 **10/10 OK**
- 真实浏览器 18 步（含在线 KiriKiriZ 预览桥接）实测：**18/18 PASS**，**0 控制台错误**
- `stage5_step3_steam_verify.log`: **PASS=7 FAIL=0**
- `engine_regression_test.log`: **PASS=24 FAIL=0**
- `stage4_step4_integration.log`: **PASS=19 FAIL=0**

## [0.5.2] - 2026-12-20（阶段 5-2：Web 可视化剧情节点编辑器）
### Added
- 新增 `docs/NODE_EDITOR_ARCHITECTURE.md` 与 `docs/STAGE5_STEP2_REPORT.md`，更新 `editor/schemas/story_editor.schema.json`（新增 `editorVersion`、`nodeOrder`、`nodes[*].{width,height,fingerprint}`、`edges`）。
- 新增无 DOM 纯 JS 核心模块 `editor/frontend/js/graph_model.js`（16 类指令工厂、4 级 Runtime↔Editor 对账抗重排、端口/边计算、连线语义校验、引用影响分析、复制/删除/重排、自动分支列排列、UTF-8 BOM 纯净导出）与 `editor/frontend/js/history.js`（深度 100 撤销/重做栈、拖动事务与输入防抖合并、双文件独立脏状态追踪）。
- 后端 `editor/server/story_api.py` 与 `server.py` 新增 `POST /api/stories/<id>/duplicate`（安全副本克隆）与 `DELETE /api/stories/<id>`（硬拦截保护 `demo` 返回 `403`），升级 `EDITOR_VERSION = "0.5.2"`。
- 新增 `editor/tests/test_node_editor_model.mjs`、`editor/tests/test_stage5_step2.py`、`editor/tests/stage5_step2_test.log`、`SenrenBankaCustomMod/diagnostics/stage5_step2_copy_smoke.log` 与浏览器截图 `editor/tests/shots_step2/`。
### Changed
- 升级 `editor/frontend/components/node_workspace.js` 与 `css/editor.css`：16 类节点卡片样式、SVG 贝塞尔曲线层与宽透明命中路径、端口吸附与非法连线拦截、折叠/展开、框选/多选批量拖动、光标滚轮缩放与平移、适应全部、可交互小地图（Minimap）。
- 升级 `editor/frontend/components/property_panel.js`：全结构化 `choice` 编辑器（选项排序、目标下拉、`condition`、`set[]` 变量修改）、全结构化 `if` 多/单分支编辑器（`ALL`/`ANY`/`NOT`）、多选批量操作。
- 升级 `editor/frontend/components/diagnostics_panel.js`：支持直接编辑当前节点与 `story.json` 并一键应用同步画布（拦截污染字段；`story.editor.json` 只读）。
- 升级 `editor/frontend/components/toolbar.js` 与 `js/app.js`：接入 `撤销`/`重做`/`复制副本` 按钮、快捷键（`Ctrl+S`/`Ctrl+Z`/`Ctrl+Y`/`Ctrl+D`/`Delete`）、副本弹窗与删除引用影响确认弹窗。
- 将 `SenrenBankaCustomMod/stories/demo/story.editor.json` 升级为 `0.5.2` 格式（`demo/story.json` 字节级零修改）。
### Fixed
- 封装 `safeCapture` 防护 `setPointerCapture` 在合成事件下的 `InvalidStateError`。
- 优化 `.toolbar` 与 `.canvas-toolbar` 自适应换行及 `.canvas-hint` 避让 `.canvas-minimap`，并将 `.toast-container` 移至右上角防止遮挡小地图。
### Tested
- `editor/tests/stage5_step2_test.log`: Node.js 模型测试 **13/13 PASS**、Stage 5-2 后端测试 **4/4 OK**、Stage 5-1 回归 **10/10 OK**
- 真实浏览器 20 步 Demo 副本全流程实测：**20/20 PASS**，修复后 **0 控制台错误**
- `engine_regression_test.log`: **PASS=24 FAIL=0**
- `stage4_step4_integration.log`: **PASS=19 FAIL=0**
- `stage5_step2_copy_smoke.log`（编辑器改动副本 Steam 实机双路线测试）: **PASS=4 FAIL=0**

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
