# Changelog

本项目遵循基于阶段迭代的变更记录规范。所有条目均以实际源码、配置与测试日志为依据。

### [2026-12-25] 游戏内官方 UI 1:1 像素级复刻重构（流程图、8 页系统设置、语音收藏夹、快捷读档/弹窗、按钮自定义与状态角标）
### Changed & Fixed
- **`SenrenBankaCustomMod/engine/OriginalUiRenderer.tjs`**：
  - 修复 `_scmPsdBuildIndex()` 原点偏移计算（纳入全部 `layerType == 0` 图层包围盒，`originX`/`originY` 精确对齐 `PSDLayer` 原生坐标系），并为 `_scmPsdExtractByIndex()` 引入**严格同级图层隔离**（开启祖先分组后显式隐藏同组兄弟层，彻底根除 `_slider_s/100`、`_num/000`、`@data:none`、`@chapter_bg:defo` 等残影透出）。
  - 新增 `_scmPsdExtractCanvasRect` / `_scmPsdExtractCanvasMulti` / `_scmPsdExtractTriState(..., swapDefoOn)` / `_scmCompositeSpriteOn` 与可复用 `_SCMOfficialSlider`（支持横向/纵向原版樱花滑块）。
  - 状态角标改为真实 `image/sys/autoskipmark.png`（`96×144`，锚点 `(1544, 975)`，按 `autoskipmark.asd` 精确切帧）；`sl_qlod_cn.pimg` 快速读档面板移除手绘橙条与 `Q/A` 徽章；新增 `showQuickSavePopup()` 复用 `uipsd/qload_popup.pimg`（`252×228`）。
- **`SenrenBankaCustomMod/engine/FlowchartOverlay.tjs`**：按 `uipsd/cn/flowchart_cn.pimg` + `flowchart.func` 1:1 重构为**官方纵向流程图**（深梅麻叶底纹、左侧朱红洒金详情框 `@cont_bg/data_bg`、中央 `scroll:rect (480,121,960×863)` 章节条/`@chapter_bg`/`@c_select`/`@c_special`/`@break`/`@new`、右侧 7 路线标签与实时缩略图、纵向樱花滚动条与底部 `@backlog`/`@back`），修复 `@new` 徽章误入 `nodeBtns` 导致 `Member "nodeData" does not exist` 的问题。
- **`SenrenBankaCustomMod/engine/SystemOverlays.tjs`**：
  - `SystemConfigOverlayClass`：1:1 复刻 `sys_base_cn.pimg` 顶栏 8 枚六边形标签与 `sys_page0..7_cn.pimg` 全部 8 页官方控件（`.func` 极性反转 `swapDefoOn=true`、`_SCMOfficialSlider` + 深褐色 `0x442200` `@num_bg` 数值、Page 3 实时透明对话框预览、Page 4 12 位角色立绘与音频滑块并修复 `_bt_mid` 键名、Page 5 全部 18 对确认弹窗开关、Page 6 鼠标手势 20 图标与精准槽位 `(334,314)`、Page 7 `_key_cont_bg` 与 25 组键位显示）。
  - `FavVoiceOverlayClass`：1:1 复刻 `sl_fvoice_cn.pimg`（补齐 `data_l` 左侧紫金框、顶栏翻页与 `@delete`、左下 4 键播放控制、悬停不丢字的子层卡片覆盖与角色水印、`@save/@load/@qload/@back` 底栏）。
  - `QuickMenuCustomOverlayClass`：1:1 复刻 `touchuiconf_cn.pimg` + `image/sys/touchicon_*.png`（深梅外框底色、顶部 20 格预览栏、10×2 图标开关网格与底部帮助提示）。
  - `VolumePopupClass`：1:1 复刻 `uipsd/quickmenu.pimg` `_volume/@slider:*` 垂直樱花滑块（`48×115`，零黑框）。
- **`SenrenBankaCustomMod/engine/UserSettingsManager.tjs` & `SenrenBankaCustomMod/scripts/main.tjs`**：补齐 `showSpeakerFace`、`showSaveThumbs`、`showUnreadFlowchart` 与 18 项 `confirmPrefs`；接线 `onOpenBacklog`、`onStopVoice`、`showQuickSavePopup` 及存取档二次确认开关。
### Tested
- **Steam 实机 KiriKiriZ 15 张 `1920×1080` 截图逐帧对比官方 `.pimg` 蓝图全部通过**（`quickmenu`+音量+`SKIP>>`、`flowchart`、`sys_page0..7` 全部 8 页、`fav_voice`、`quick_load`、`qload_popup`、`touchuiconf`、`backlog`；零 `[ERROR]`/`[UNCAUGHT]`/`[WARN]`；关闭后 `alloc=21 free=21 active=0`；`senrenbanka.cfu` SHA-256 精确还原）。
- **自动化测试套件**：**85/85 PASS**（Python `53/53 OK` + Node.js `32/32 PASS`）。
- **干净交付包审计**：`python tools/build_release_package.py --version 0.7.0` → `ok: true`（`106` 文件、`2.862 MB`，零违禁/私密/硬编码路径命中）。

### [2026-12-25] 补齐游戏内官方快捷栏全部 21 项功能、流程图、系统设置与语音收藏夹
### Added
- **新增 5 个实机引擎模块**（UTF-16LE BOM、零官方资源提取、零硬编码路径，用户数据独立存于 `SenrenBankaCustomMod/saves/`）：
  - `SenrenBankaCustomMod/engine/UserSettingsManager.tjs`：持久化用户设置（主/BGM/SE/语音音量、静音、文字速度、自动间隔、快进未读、已读变色、对话框透明度、章节角标、自动/快进标识、快捷栏锁定及按钮显隐），原子写入 `saves/user_settings.json`。
  - `SenrenBankaCustomMod/engine/FavVoiceManager.tjs`：语音/台词收藏夹管理（最多 120 条 = 10 页 × 12 格，自动去重），原子写入 `saves/fav_voices.json`。
  - `SenrenBankaCustomMod/engine/JumpHistoryManager.tjs`：200 帧内存快照栈 + 持久化 `saves/<storyId>/flowchart_progress.json` 流程图进度；驱动 **`|<` 上一句**、**`|<<` 上一场景**、**`<|` 上一选项**、**`<<` 快速回退**、**`>>|` 下一场景**、**`|>` 下一选项** 与 Backlog `@jump`。
  - `SenrenBankaCustomMod/engine/FlowchartOverlay.tjs`：官方和风横向剧情流程图（运行时动态解析 `uipsd/cn/flowchart_cn.pimg`）；自动从 `story.script[]` 构建章节/分支/结局拓扑与状态（当前/已读/未解锁），支持拖拽平移、方向键/滚轮浏览、`100%`/`75%` 缩放、`定位当前`、底部详情条及点击已读节点二次确认跳转。
  - `SenrenBankaCustomMod/engine/SystemOverlays.tjs`：含 `SystemConfigOverlayClass`（`uipsd/cn/sys_base_cn.pimg` 四标签设置面板：声音/文本与播放/画面与界面/系统与剧本，含实时滑块与切换剧本/回标题/恢复默认二次确认）、`FavVoiceOverlayClass`（`uipsd/cn/sl_fvoice_cn.pimg` 4×3 分页语音收藏夹）、`QuickMenuCustomOverlayClass`（19 项底部按钮实时显隐自定义）与 `VolumePopupClass`（底部音量图标上方垂直滑块弹窗）。
- **新增自动化回归测试** `editor/tests/test_ingame_ui_completeness.py`（5 项）：审计全部 `.tjs` 编码/语法/括号平衡/零硬编码路径、`21` 项快捷栏按钮零占位全接线、新模块加载释放与存档缩略图排除列表。
### Changed & Fixed
- `SenrenBankaCustomMod/engine/OriginalUiRenderer.tjs`：
  - 新增全局动态 `PSBFile` 索引与提取辅助函数（`_scmPsdBuildIndex` / `_scmPsdFindLayer` / `_scmPsdExtractByIndex`）。
  - 补齐并激活底部官方快捷栏**全部 21 项按钮**（移除全部 `(未接入)` / `noop_prev` / `noop_next` / `noop_flow` 占位），支持锁定/移至底部自动隐藏、自定义显隐并右对齐重排、动态对话框透明度、章节角标开关与 `AUTO`/`SKIP >>`/`<< BACK` 状态角标。
  - 补齐 Backlog 每条记录的 `@jump`、`@fav`（收藏高亮切换）与底部 `@flowchart` 按钮及滚轮/键盘滚动；支持 `sl_qlod_cn.pimg` 与存读档底栏跳转语音收藏夹；将 `openConfirm()` 泛化支持自定义回调并将层级提升至 `850` 覆盖全部模态面板。
- `SenrenBankaCustomMod/engine/AudioManager.tjs`、`DialogueManager.tjs`、`RenderAdapter.tjs`、`SaveManager.tjs`：增加实时用户混音器倍率、已读变色开关与 `snapshotId`、根层鼠标移动/滚轮钩子及全部新覆盖层缩略图排除项。
- `SenrenBankaCustomMod/scripts/main.tjs`：完整加载、初始化、接线与释放上述全部模块，打通全部 21 项快捷栏交互、滚轮上打开历史记录、方向键平移流程图与 `Esc`/右键分层关闭优先级链。
### Tested
- 自动化测试套件：**85/85 PASS**（Python `53/53 OK` + Node.js `32/32 PASS`）。
- 干净交付包审计：`python tools/build_release_package.py --version 0.7.0` → `ok: true`（`106` 文件、`2.709 MB`，零违禁/私密/硬编码路径命中）。
- **注意**：需重启一次正在运行的《千恋＊万花》后，全部新增与更新的 `.tjs` 模块才会在实机内存中生效。

## [0.7.0] - 2026-12-25（删除剧本 UI、实机多剧本选择菜单、角色缩放修复、检查器重构与性能优化）

### Added
- **删除自定义剧情项目 UI**（复用已有 `DELETE /api/stories/<id>`）：
  - `editor/frontend/js/app.js`：新增 `showDeleteStoryModal(storyId)` 二次确认弹窗，永久删除 `stories/<id>/` 并从 `manifest.json` 注销；删除当前打开的剧本后自动切换至 `demo`（或剩余首项）；严格保护内置 `demo` 不可删除。
  - `editor/frontend/components/top_nav.js` & `editor/frontend/css/editor.css`：左上角项目菜单的每个非 `demo` 项目右侧新增删除图标按钮，下方管理区新增「删除当前剧情项目」入口（`demo` 显示「锁」并禁用）。
  - `editor/frontend/components/settings_workspace.js`：「项目设置」页签新增「危险操作 · 删除当前剧情项目」卡片（`demo` 只读保护禁用）。
- **实机自定义模式多剧本选择菜单**（此前提交 `84fe0c5`）：`SenrenBankaCustomMod/scripts/main.tjs` 新增 `_SCMStoryPickerBtnLayer` / `_SCMStoryPickerOverlay`，改为通过 `manifest.json` 加载全部启用剧本，支持键盘选择/翻页、鼠标悬停/点击及 `Esc`/右键返回标题。

### Changed & Fixed
- **角色缩放全链路修复、检查器重构、死代码清理与前后端性能优化**（此前提交 `04f6d6e`）：
  - 自定义立绘按舞台高度 `86%` 归一化并夹紧缩放、`offsetY` 等比缩放、隐藏重置临时覆盖；
  - 检查器升级为紧凑头栏 + 分段按钮 + 滑块/数字/预设缩放控件 + 服装/表情快捷胶囊 + 可折叠高级区，修复 `say` 节点误污染；
  - 删除 5 个零引用早期前端文件、新增 `editor/frontend/js/utils.js`、清理死状态；
  - 前端缓存大纲与增量刷新、后端 `asset_api.py` 增加 `mtime_ns` 与图片宽高缓存。
- **全仓版本号统一升级至 `0.7.0`**：同步 `EDITOR_VERSION`（前后端）、`config/mod.json`、`startup.tjs`、`main.tjs`、`AssetPreviewBridge.tjs`、`run_preview_bridge.tjs`、`build_release_package.py`、前端标题/底栏/设置页、测试断言与文档。

### Tested
- 自动化测试套件：**80/80 PASS**（Node.js `32/32` + Python `48/48`）。
- 干净交付包审计：`python tools/build_release_package.py --version 0.7.0` → `ok: true`。
- 真实浏览器 E2E QA（`http://127.0.0.1:18450/`，`0` 控制台错误、`0` HTTP ≥ 400）：验证项目菜单与设置页 `demo` 保护、复制并删除临时剧本 `_qa_del_v070` 二次确认与自动切回 `demo`。

## [0.6.0] - 2026-12-23（LetsGal Studio 重构、自动内嵌桥接、全量官方素材解锁、自定义素材/角色拆分、`<1s` 缩略图管线与稿纸双色高亮）

> 本次版本汇总自 `0.5.5` 以来全部演进内容，并统一将引擎、编辑器、测试与交付包版本号升级至 `0.6.0`。

### [2026-12-24] 实机自定义模式多剧本选择菜单（接入 `manifest.json`）
### Added
- `SenrenBankaCustomMod/scripts/main.tjs`：新增 `_SCMStoryPickerBtnLayer` 与 `_SCMStoryPickerOverlay` 原版和风剧本选择界面（复用 `image/select_normal.png` / `select_on.png` 与内嵌 SC Bold 字体，`hitThreshold = 256` 透传右键返回标题）；`_SCMStoryApp.open(targetStoryId = void)` 改为通过 `engine.loadManifest()` 读取 `stories/manifest.json` 中全部启用且非 `_steam_preview_*` 的剧本——单剧本直启、多剧本弹出选择菜单（支持 `↑↓` 选择、`←→`/按钮翻页、鼠标悬停/点击、`Enter`/左键启动、`Esc`/右键返回标题）；关闭或进入剧本时完整释放选择器图层与纹理，零泄漏。
### Fixed
- 修复实机进入自定义模式时硬编码加载 `stories/demo/story.json`、无法选择新建自定义剧本的问题。
### Tested
- `main.tjs` TJS2 静态与编码审计通过（UTF-16LE BOM `fffe`，无 `finally`/`\ufeff`/`lastIndexOf`/裸 `new Layer(`）；全量自动化测试 **80/80 PASS**（Node.js `32/32` + Python `48/48`）；干净交付包审计 `python tools/build_release_package.py --version 0.6.0` → `ok: true`（`100` 文件、`2.379 MB`）。
- **注意**：需重启一次正在运行的《千恋＊万花》后生效。

### [2026-12-24] 全面代码审查、去冗余、性能优化、检查器重构与角色缩放 Bug 修复
### Fixed
- **彻底修复角色缩放全链路 Bug**：
  - `SenrenBankaCustomMod/engine/RenderAdapter.tjs`：`loadLayerImage()` 新增 `targetBaseHeight = 0` 归一化参数（默认 `0` 向后兼容）；自定义立绘按舞台高度 `86%`（1080p 下 `929px`）基准归一化，彻底解决高分辨率立绘在实机中放大至 `200%` 裁头及不同差分尺寸跳变问题；缩放路径显式重置 `face = dfAuto; holdAlpha = false;` 并将 `new Layer` 改为 `new global.Layer`；缩放值夹紧 `[0.05, 5.0]`。
  - `SenrenBankaCustomMod/engine/OriginalAssetAdapter.tjs`：`renderStandToLayer()` 夹紧 `scaleX`/`scaleY` 至 `[0.05, 5.0]`，防止 `<= 0` 生成 `1×1` 不可见图层。
  - `SenrenBankaCustomMod/engine/CharacterManager.tjs`：新增 `_clampScale()` 与 `_getCustomBaseHeight()`；**先解析缩放再计算 `positionY`**（`offsetY` 随 `scaleY` 等比缩放）；引入 `hasExplicitScale` 标志并在 `hide`/`clearAll` 中重置，避免隐藏后重新登场沿用旧缩放覆盖 `meta.defaultScale`。
  - `SenrenBankaCustomMod/engine/AssetPreviewBridge.tjs`：`_handleRenderStage()` 夹紧传入的 `cd.scale`。
  - `editor/frontend/js/script_model.js`、`preview/preview_engine.js`、`preview/preview_renderer.js`、`editor/frontend/css/editor.css`：统一使用 `clampScale()` 与 `hasExplicitScale`；补齐 `preview_engine.js` 自定义角色 `expression` 的 `dresses[dress][expression]` 图片解析；`captureStagePng()` 按角色实际 `scale` 与 `opacity` 绘制；`.pv-char-card` 补充 `transform-origin: bottom center`。
- 修复 `property_panel.js` 对 `say` 节点点击服装/拆分胶囊会污染写入 `dress`/`expression`/`src` 的问题（改为在当前对白前安全插入 `expression` 节点）。
- 修复 `editor.css` `.mut-row` 网格列数错位（`1fr 56px 1fr auto`）以及 `assets_workspace.js` 角色管理页 `表情 / 差分拆分` 下拉框溢出重叠 `+ 添加/绑定` 按钮的问题。
### Changed
- **特别重构检查器交互逻辑**（`editor/frontend/components/property_panel.js` + `editor/frontend/css/editor.css`）：
  - 对齐失效样式类为 `.prop-group` / `.prop-group-title` / `.choice-opt-card` / `.choice-opt-head` / `.error-field-highlight`。
  - 顶部改为紧凑单行头栏（类型徽章 + `#序号/总数` + 图标快捷操作）；低频项（节点 ID/标签、角色全局默认设置、语音/高级立绘/取消高亮选项）收入可折叠 `<details class="pp-details">`。
  - `action`、`pos`、`source`/`voiceSource`、`scope` 改为分段按钮并按动作动态显隐无关字段（`hide`/`clearAll`/`stop`/`pause` 等）。
  - 立绘缩放升级为滑块 (`0.2`–`2.0`) + 小数输入 (`step="0.05"`, 忽略 `"0"`/`"0."` 中间态) + 百分比 + 快捷预设 (`0.5×`/`0.75×`/`1×`/`1.25×`/`跟随默认`) 与独立覆盖提示；透明度与音量同步升级为滑块联动控件；`character`/`expression` 节点新增服装与表情快捷胶囊。
  - 全输入框补齐 IME 组合保护并在重绘时保留检查器滚动位置；`assets_workspace.js` 角色管理默认缩放同步升级为滑块联动控件。
- **清除冗余代码与死文件**：
  - 删除 5 个零引用的早期前端遗留文件：`editor/frontend/components/asset_browser.js`、`diagnostics_panel.js`、`toolbar.js`、`editor/frontend/js/asset_browser.js`、`editor/frontend/js/preview/preview_controls.js`。
  - 新增零 DOM 共享工具模块 `editor/frontend/js/utils.js`，统一收敛全仓重复的 `esc()`、`charColor()`、`clampScale()`、`parseOptionalScale()`、`sanitizeCharId()`、`parseSmartValue()`、`formatSmartValue()`。
  - 清理 `store.js` 未使用的死状态（`assetStudioOpen`、`officialAssetsResult`、`diagTab`）。
- **前后端性能优化**：
  - `store.js` 仅在数据变更事件上调用 `syncDirty()`；`top_nav.js` 忽略高频选中/素材事件避免无谓重建顶栏底栏；`app.js` 改为并行启动请求消除重复刷新瀑布流。
  - `script_workspace.js` 缓存 `buildScriptOutline()` 并在选中切换时原地切换 `.active`；`nodeEdit` 支持非对白卡片主体原地刷新（含立绘缩放徽章）；`openTabMenu()` 支持自定义角色拆分表情；`演出状态` 页签补充 `⌖` 定位来源按钮。
  - `editor/server/asset_api.py` 为 `get_catalog_path_index()`、`_load_prefs()`、`_load_custom_meta()` 增加基于 `mtime_ns` 的缓存，并为 `list_custom_assets()` 增加 `(relPath, mtime_ns, size)` 图片宽高缓存。
### Tested
- 自动化测试套件：**80/80 PASS**（Python `48/48 OK` + Node.js `32/32 PASS`），新增缩放夹紧/继承/重置、`expression` 自定义立绘切换、`asset_api` mtime 缓存隔离与死文件移除断言。
- 干净交付包审计 `python tools/build_release_package.py --version 0.6.0`：`ok: true`（`100` 文件、`2.338 MB`，零违禁/私密/硬编码路径命中）；TJS2 编码审计 `15/15` UTF-16LE BOM。
- 真实浏览器 E2E QA（`http://127.0.0.1:18450/`，`0` 控制台错误、`0` HTTP ≥ 400）：验证新版检查器紧凑头栏、分段按钮动态显隐、缩放滑块/预设/中间态 `0.` 保护、全局默认折叠区、`say` 节点安全插入 `expression` 提示及角色管理默认缩放滑块全部通过，未改动磁盘 `demo/story.json`。
- **注意**：`RenderAdapter.tjs` / `OriginalAssetAdapter.tjs` / `CharacterManager.tjs` / `AssetPreviewBridge.tjs` 的缩放修复需重启一次正在运行的 `SenrenBanka.exe` 才会在实机内存中生效。

### [2026-12-22] 自定义素材分区同步与角色服装/拆分管理、检查器同步编辑、纯文本稿纸双击编辑与双色高亮
### Added
- **自定义角色注册与服装/拆分 CRUD**：
  - `editor/server/asset_api.py` & `editor/server/server.py`：在 `custom_assets_meta.json` 新增 `characters` 注册表；`import_custom_assets()` 导入 `characters` 类图片时自动注册/更新角色与 `dresses[dress][expression]`；`list_custom_characters()` 自动发现 `assets/custom/characters/` 下未关联的图片（如 `pyz.png`）；新增 `GET / POST /api/assets/custom/characters` 与 `DELETE /api/assets/custom/characters/<charId>`；`delete_custom_asset()` 自动清理引用。
  - `editor/frontend/components/assets_workspace.js`：自定义素材按分类同步合并进对应分区（`资源总览` / `场景 / 背景` / `事件 CG` / `背景音乐` / `音效` / `语音`）并同步更新侧栏计数徽章；`角色` 页签合并自定义角色，提供 `+ 新建` 角色、`服装方案` 增删、`表情 / 差分拆分` 绑定与直传、默认舞台参数（站位/缩放/Z/offsetY）编辑并一键同步至 `story.characters`。
  - `editor/frontend/js/api.js` / `store.js` / `script_model.js` / `preview/preview_bridge.js` / `preview/preview_renderer.js` / `app.js`：支持 `dresses[dress][expression]` 舞台解析、自定义角色预览与 `previewProgressIndex` 独立进度状态。
- **检查器全量素材同步与内联自定义角色参数编辑器**：
  - `editor/frontend/components/property_panel.js`：`charId` 下拉合并剧本/自定义/官方全部角色（带 `[自定义]` / `[原版]` 标识，修复自定义角色如 `pyz` 显示 `(无)`），为背景/立绘/音频/语音路径补充同步 `<datalist>`；新增 `自定义角色参数` 内联编辑区（`+ 新建角色`、参数保存与同步、服装/拆分映射增删改）。
- **纯文本稿纸双击编辑与双色高亮**：
  - `editor/frontend/components/script_workspace.js`、`debug_workspace.js` & `editor/frontend/css/editor.css`：在 `纯文本稿纸` 视图支持双击对白/旁白/标签/结局块内联 IME 安全编辑（`Enter` 保存、`Shift+Enter` 换行、`Esc` 取消还原）；**选中块**（天蓝色 `.selected` / `选中` 徽章）与**进行到**进度块（翠绿色 `.is-progress` / `进行到` 徽章）双色独立高亮，顶部附颜色图例，OP 进度条新增 `▶` 推进与 `📍 进度 #N` 按钮；原地切换高亮类不销毁编辑中的文本框。
- 新增 `editor/tests/test_custom_import_and_perf.py::test_07_custom_character_auto_register_and_costume_crud` 及 `editor/tests/test_letsgal_ui_models.mjs` 自定义角色差分/进度独立追踪测试。
### Fixed
- `editor/frontend/components/assets_workspace.js`：点击自定义角色时跳过官方 `/api/assets/characters/<id>` 请求，消除 `404` 报错与错误提示。
- `editor/frontend/css/editor.css`：为 `.lg-prose-line` 添加 `flex-wrap: wrap` 与响应式内边距，修复较窄视口开启检查器时正文被压窄成单字竖排的布局问题。
### Tested
- 自动化测试套件：**77/77 PASS**（Python `47/47 OK` + Node.js `30/30 PASS`）。
- 交付包自检 `python tools/build_release_package.py --version 0.5.5`：`ok: true`（`104` 文件、`2.369 MB`、`0` 违禁/私密/硬编码路径命中）。
- 真实浏览器端到端 QA（`http://127.0.0.1:18450/`，`1280×800`，`0` 控制台错误、`0` HTTP ≥ 400）：
  - `资产 → 角色 → pyz` 自动发现并直出 PNG 预览（`180.6×209.5 px`）、`服装方案` / `表情 / 差分拆分` 完整显示，零 `404` / 错误弹窗；`资源总览=624`、`角色=24`、`场景 / 背景=97`。
  - `剧本 → 检查器` `charId` 完整列出 `pyz (pyz) [自定义]`、`yoshino`、`murasame` 及官方角色，`自定义角色参数` 内联编辑器正常渲染（切换 `pyz` 时即时出现 `服装 / 拆分映射`）。
  - `剧本 → 纯文本稿纸` 同时呈现天蓝色 `选中`（`#8`）与翠绿色 `进行到`（`#10`）双色高亮与横排换行；双击 `#8` 打开内联 `textarea` 编辑并按 `Esc` 完整还原，无残留修改。

### [2026-12-22] 自定义素材规范化导入、官方缩略图批量加速、滚动/顺序稳定修复与 censored CG 修复
### Added
- **规范化自定义素材导入接口与可视化导入 UI**：
  - `editor/server/config.py`：新增 `CUSTOM_META_PATH`（`editor/data/custom_assets_meta.json`，Git 忽略）、`MAX_CUSTOM_UPLOAD_BYTES = 32 MB`、`MAX_CUSTOM_FILE_BYTES = 20 MB`。
  - `editor/server/asset_api.py`：新增 7 大标准分类规范（`backgrounds` / `characters` / `cg` / `bgm` / `se` / `voice` / `ui`）、`get_custom_asset_spec()`、文件名净化（防路径穿越/Windows 保留名）、文件头魔数校验、`import_custom_assets()`（原子写入、支持 `rename`/`overwrite`/`reject` 冲突策略、可选 `.webp` 自动转 RGBA `.png`、拒绝 `.mp3` 并给出 OGG 转换建议、侧车元信息存储）、`update_custom_asset_meta()`、`delete_custom_asset()`（保护 `README.md`）。
  - `editor/server/server.py`：新增 `GET /api/assets/custom/spec`、分类/关键词筛选 `GET /api/assets/custom`、`POST /api/assets/custom/import`（支持 JSON 批量 Base64 与 `application/octet-stream`）、`POST /api/assets/custom/meta`、`DELETE /api/assets/custom/file`。
  - `SenrenBankaCustomMod/engine/StoryEngine.tjs` & `AssetPreviewBridge.tjs`：自定义路径解析新增 `assets/custom/` 自动回退查找。
  - `editor/frontend/components/assets_workspace.js` & `editor/frontend/css/editor.css`：上线 **`+ 导入自定义素材`** 可视化拖拽模态框（分类/冲突策略/WebP→PNG 开关/本地缩略图与兼容性徽章/进度条），自定义音频原生 `<audio controls>` 试听、显示名称/标签编辑与二次确认删除；`graph_model.js` 支持按自定义分类智能创建对应节点（`cg` → `background`+`isCg:true`、`se` → `sound`、`voice` → `voice`、`characters` → `character`）。
- **官方素材 `< 1s` 加载加速管线**：
  - `OriginalAssetAdapter.tjs` & `AssetPreviewBridge.tjs`：移除 `_handleRenderImage` 中重复双加载的 `probe` 图层；新增 `drawCgThumbToRect()` 与 `render_thumb_sheet` 批处理接触表指令（单次 IPC 合成最多 12 格 24-bit BMP）；轮询间隔从 `40ms` 降至 `10ms` 且移除逐请求心跳写入。
  - `editor/server/preview_bridge.py` & `server.py`：新增 `POST /api/assets/preview/thumbs`、`MAX_CACHED_FRAMES = 1024`、RAM 级 `_thumb_cache`（含 `dataUrl` 直绘）、`_crop_ephemeral_sheet_to_jpegs()`（切分 JPEG `quality=82` 并在 `finally:` 中立即删除临时接触表 BMP）、5ms IPC 轮询与交互请求优先队列、1s 状态缓存、`Cache-Control: private, max-age=3600` 以及仅在 `server.py:main()` 启动的后台空闲预热线程（优先预热 53 CG + 97 背景）。
  - `editor/server/official_assets.py`：为 `load_official_cache()` 添加 mtime 缓存，为 `verify_official_game_installation()` 添加 10s TTL 缓存。
  - `assets_workspace.js`：改用 `IntersectionObserver` 视口优先批量水合（每批 12 项，移除人工 `40ms` 延时）。
### Fixed
- **修复素材库选中跳页首与浏览时位置漂移**：
  - `assets_workspace.js`：选中素材卡片、清除选中或操作音频改为**原地 `.selected` class 切换 + `renderInspectorOnly()` 局部重绘**（不重建 `.aw-grid-wrap`）；全量 `render()` 自动保留并恢复多面板 `scrollTop`；`store.subscribe` 过滤无关与无变化的 `bridgeStatus`/`officialStatus` 事件。
  - `app.js` / `asset_api.py` / `official_assets.py`：消除 `assetQueryResult` 与 `officialAssetsResult` 双源竞争，统一由 `/api/assets` 返回确定性按 `assetId` 排序并附带 `officialVerified`/`standSpec` 的结果；`assetsRefreshGen` 丢弃过期并发响应；`editor.css` 为 `.aw-grid-wrap` 增加 `scrollbar-gutter: stable` 并固定 `.aw-card-name` 两行高度（`2.6em`）。
- **修复 `*_censored.pimg` 资源仅显示局部悬浮贴图（黑底）**：
  - `OriginalAssetAdapter.tjs`：新增 `_measureOpaqueRatio()`（5×5 透明度采样）、`_enablePsdLayerWithAncestors()`、`_selectPsdFallbackBaseLayer()`（优先启用 `"Aa"`，若不透明率 `< 13/25` 则通过 `PSBFile` 扫描最大底图图层）；改用 `operateStretch(..., omAlpha, 255, stFastLinear)` 合成至不透明黑底；缩略图模式启用单层 `"Aa"` 快解。
  - `preview_bridge.py`：新增 `_effective_pimg_diff()`，在 `request_image_preview()`、`request_thumbnails_batch()` 与 `request_stage_preview()` 中对未显式指定 `diff` 的 `*_censored.pimg` 默认传 `"Aa"`（在未重启游戏前亦即时修复）。
- 新增 `editor/tests/test_custom_import_and_perf.py`（6 项）及 `editor/tests/test_asset_binding.mjs` 分类绑定测试（1 项）。
### Tested
- 自动化测试套件：**75/75 PASS**（Python `46/46 OK` + Node.js `29/29 PASS`）。
- 交付包自检 `python tools/build_release_package.py --version 0.5.5`：`ok: true`（`104` 文件、`2.286 MB`、`0` 违禁/私密/硬编码路径命中）。
- 3 个改动 `.tjs` 文件（`OriginalAssetAdapter.tjs`、`AssetPreviewBridge.tjs`、`StoryEngine.tjs`）均校验保留 UTF-16LE BOM (`fffe`) 且无 `finally` / `\ufeff` / `lastIndexOf`。
- 实机 API 核验（此前旧进程在线时）：确认 `cg_006`/`cg_007`/`cg_012`/`cg_019`/`cg_023`/`cg_029`/`cg_030`/`cg_035`/`cg_052` 在 `diff="Aa"` 下全部由 `1%–4%` 不透明恢复为 `96.6%–100%` 完整画面。
- 真实浏览器 QA（`http://127.0.0.1:18450/`，`0` 控制台错误、`0` HTTP ≥ 400）：
  - `场景 / 背景` 滚动至 `scrollTop=320` 点击 `bg_005` 后，`scrollTop` 立即及 `800ms` 后均严格保持 `320`，前 25 项卡片顺序 `bg_001..bg_025` 100% 不变。
  - `+ 导入自定义素材` 模态框（8 分类、`rename/overwrite/reject`、WebP→PNG 开关、拖拽区）与 `自定义素材` 列表（分类筛选胶囊、缩略图、`16×12` 尺寸徽章、元信息编辑、删除按钮）均目检通过；临时 QA PNG 已清理。
- **说明**：由于宿主已运行的 `SenrenBanka.exe`（PID `25832`）未被强制关闭，其内存仍驻留旧版 `.tjs`；用户重启一次游戏即可激活实机 `render_thumb_sheet` 批量加速、`OriginalAssetAdapter.tjs` 运行时 censored 修复与 `StoryEngine.tjs` 自定义素材回退解析。

### [2026-12-22] 消除加载期间 cmd 闪窗
### Fixed
- **彻底消除后台服务运行期间的 cmd / conhost 闪窗**：
  - `editor/server/official_assets.py`：新增 `hidden_subprocess_kwargs()`（`CREATE_NO_WINDOW` + `STARTF_USESHOWWINDOW`/`SW_HIDE`）；将 `is_game_process_running()` 改写为纯 Win32 `ctypes` `CreateToolhelp32Snapshot` 进程快照（零子进程、`<1ms`，彻底移除高频 `tasklist.exe` 闪窗），并将 PowerShell 调用统一加上 `-NoProfile -WindowStyle Hidden` 与 `hidden_subprocess_kwargs()`。
  - `editor/server/preview_bridge.py`：仅在心跳离线时才调用 `is_game_process_running()`；所有 PowerShell `subprocess.run(...)` 统一传入 `-NoProfile -WindowStyle Hidden` 与 `hidden_subprocess_kwargs()`。
  - `editor/server/steam_test_runner.py`：复用 `is_game_process_running()` 并在 `taskkill` 及全部 PowerShell 调用上传入 `hidden_subprocess_kwargs()`。
  - `editor/tests/test_official_engine.py`：新增 `test_09_no_console_flash_helpers` 回归检查，并隔离 `test_07` 的 `ensure_ipc_dir` 防止单元测试干扰用户正在运行的游戏。
### Tested
- 自动化测试套件：**68/68 PASS**（Python `40/40 OK` + Node.js `28/28 PASS`，含零硬编码路径与交付包审计通过）。

### [2026-12-21] 桥接上线全量解锁 623 项原版素材与自动缩略图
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

### [2026-12-21] 设置页桥接/MOD 开关与后台运行中游戏自动连接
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

### [2026-12-21] Phase 2：检查器输入/叙事地图拖动修复、自动 KiriKiriZ 实机渲染与正版素材自动引入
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

### [2026-12-21] LetsGal Studio 风格 Web 可视化编辑器重构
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

### [2026-12-20] 官方 UI 像素级复刻、内嵌原版字体、说话人头像与标题 BGM 静音修复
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
