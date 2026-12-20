# 运行时 API 测绘报告 (RUNTIME_API_REPORT)

> **所属阶段**：阶段 3 — 任务 1（运行时 API 测绘）  
> **测试环境**：Steam 正版《千恋＊万花》（`Kirikiri Z 1.2.0.3` / `TJS2/2.4.28` / `x86-32` / 原生分辨率 `1920×1080`）  
> **测绘入口**：官方用户配置 `senrenbanka.cfu` `startup=` → [api_mapper.tjs](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/api_mapper.tjs)  
> **原始证据**：[api_map_runtime.log](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/api_map_runtime.log)（102,192 字节）及 `SenrenBankaCustomMod/diagnostics/inspected/` 明文脚本导出  
> **回滚状态**：测绘后已通过 [disable_mod.ps1](file:///d:/Projects/Senrenbanka/disable_mod.ps1) 立即还原 `senrenbanka.cfu`（SHA-256 校验一致）。

---

## 一、`global.kag` 真实成员与生命周期

- **对象确认**：`typeof global.kag == "Object"`，共枚举出 **1,452 个成员**。
- **窗口与画布尺寸**：
  - `kag.scWidth = 1920`, `kag.scHeight = 1080`
  - `kag.innerWidth = 1920`, `kag.innerHeight = 1080`
  - `kag.fore.base` 实际尺寸为 **`1920×1440`**，其中 `SquareMaskLayer1` 遮罩 `y = 1080..1440`（`abs = 999996`），实际可见区域为 **`1920×1080`**。
- **关键运行状态字段**（已验证存在）：
  - `kag.currentStorage` / `kag.currentLabel`（例：启动约 10 秒时为 `custom.ks` / `*caution`）
  - `kag.conductor`（`Object`），`kag.conductor.curStorage` / `kag.conductor.curLabel`
  - `kag.currentPageName`（`_currentPageName`，由 `[syscurrent name="title"]` 等指令设置）
  - `kag.caption`（注意：`custom.tjs` L334–336 对其进行了 Hook 并会在 `title.loop` 刷新）
- **输入与事件钩子**（已验证存在）：
  - `kag.keyDownHook`（`Array`，启动时 `count=1`）— **官方安全按键钩子数组**，可用 `.add(fn)` 追加回调而不覆盖原版 `kag.onKeyDown`。
  - `kag.leftClickHook`（`Array`，`count=0`）
  - `kag.rightClickHook`（`Array`，`count=1`）
  - `kag.mouseMoveHook`（`Object`）
  - `kag.registerHotKey`（`Object`）
- **KAG 标签系统**：
  - `kag.tagHandlers` 共注册 **271 个标签**，覆盖演出/音频/UI/存档全能力：`playbgm`, `fadeinbgm`, `fadeoutbgm`, `pausebgm`, `resumebgm`, `stopbgm`, `xchgbgm`, `playse`, `fadeinse`, `fadeoutse`, `stopse`, `playvoice`, `fadevoice`, `stopvoice`, `trans`, `wt`, `quake`, `wq`, `dispname`, `msgoff`, `msgon`, `hidemessage`, `select`, `selinit`, `seladd`, `seldone`, `mselect`, `mselinit`, `mseladd`, `mselbutton`, `save`, `load`, `store`, `uiload`, `sysbutton`, `syshook`, `syscurrent`, `sysjump`, `sysse`, `sysvoice` 等。
- **菜单对象**：`kag.menu` 存在（`children.count = 13`）。

> **重要避坑**：`kag.env`、`kag.world`、`kag.voice`、`kag.numCharacterLayers` 在本版本中 **均不存在**（已实测抛 `Member ... does not exist`）。

---

## 二、原版舞台、角色立绘与环境对象（`global.world_object`）

原版 KAGEX / WorldEx 舞台环境对象**并非**挂在 `kag.env`，而是挂在 **`global.world_object`**（`Object`，共 **364 个成员**）。

| 类别 | 已验证真实成员 / 接口 |
| :--- | :--- |
| 核心容器 | `world_object.env`, `world_object.envobjects`, `world_object.envlayerList`, `world_object.envinfo`, `world_object.camera` |
| 环境与舞台控制 | `envInit`, `envReset`, `envClear`, `envClearImage`, `envCommand`, `envUpdate`, `envStop`, `envWait`, `refresh`, `refreshEnv`, `loadEnvinfo` |
| 转场接口 | `beginEnvTrans`, `doEnvTrans`, `prepareTransition`, `startTransition`, `stopTransition`, `inTransition`, `addTransLayer`, `clearTransLayers`, `translayers` |
| 角色立绘 / 差分 | `getStandFileInfo`, `getStandPose`, `getImageSource`, `getImageData`, `getImageDiffInfo`, `getImageName`, `getImageFlags`, `convDressName`, `convertDress`, `updateDiff`, `updateFace`, `faceMaskLayer`, `faceMode` |
| 图层与绝对定位 | `createLayer`, `getBaseLayer`, `addAbsoluteAdapter`, `removeAbsoluteAdapter`, `forceUpdateAbsolute`, `absLayers`, `basePlane` |
| 逻辑坐标体系 | `main/envinit.tjs` L27–28 明文确认：`envWidth = 1280`, `envHeight = 720`（缩放映射至 `1920×1080` 视口，比例 `1.5×`）；`levels = [100, 150, 180, 200, 240, 280]` |
| 标准角色定义 | `main/charlist.csv`（21 行明文）列出 16 条角色映射（对应 `fgimage.xp3` 中的 `.stand`）：`芳乃`, `茉子`, `茉子裏`, `ムラサメ`, `レナ`, `レナ叢雲`, `小春`, `芦花`, `みづは`, `廉太郎`, `玄十郎`, `安晴`, `心子`, `比奈実`, `白狛`, `祟り神` |
| 存档联动 | `onStore`, `onRestore`, `restoreEnvFlag`, `restoreSystemVariables` |
| 场景回想 | `scenestart`, `sceneplay`, `scenerestart`, `scenecheck`, `sceneList`, `scenehistory` |

> **说明**：`system/world.tjs`、`system/KAGEnvironment.tjs`、`system/StandLayer.tjs`、`system/MessageLayer.tjs`、`system/BGM.tjs`、`system/SE.tjs`、`system/Voice.tjs`、`sysscn/dirutil.tjs` 在 `data.xp3` 中均为 `TJS2100` 编译字节码（`Array.load` 仅返回 1 行头部）；但其运行时方法签名已通过 `world_object` 与 `kag` 对象成员枚举得到确认。

---

## 三、对话框、姓名栏与文本显示对象

- **消息图层**：`kag.fore.messages`（`Array`，`count=2`，`kag.numMessageLayers = 2`）：
  - `msg[0]`：`name='表メッセージレイヤ0'`, `576,896`, `768×168`, `abs=1000000`（标题时 `vis=0`）
  - `msg[1]`：`name='表メッセージレイヤ1'`, `576,896`, `768×168`, `abs=1001000`（标题时 `vis=0`）
- **标题阶段子图层**（`kag.fore.base.children`，`count=10`）：
  - `[0]` `BgmIndicatorBlack:fore` (`416×132`, `abs=0`)
  - `[1]` `行クリック待ち記号` (`32×32`, `abs=0`)
  - `[2]` `ページ末クリック待ち記号` (`32×32`, `abs=1`)
  - `[3]` `ShowDateLayer` (`32×32`, `abs=2`)
  - `[4]` `ev` (`1920×1080`, `vis=1`, `abs=4`)
  - `[5]` `SquareMaskLayer1` (`0,1080`, `1920×360`, `vis=1`, `abs=999996`)
  - `[6]` `表メッセージレイヤ0` (`abs=1000000`)
  - `[7]` `表メッセージレイヤ0:テキスト` (`768×168`, `vis=1`, `abs=1`)
  - `[8]` `SysBackgroundFaderFore` (`1920×1440`, `abs=1000999`)
  - `[9]` `表メッセージレイヤ1` (`abs=1001000`)
- **姓名栏 / 对话框辅助接口**：`kag.drawName`, `kag.drawFace`, `kag.drawFaceLayer`, `kag.clearFace`, `kag.current`, `kag.renderMsgwinPlugin`, `kag.messageFrameChanger`, `kag.historyLayer`。
- **自定义覆盖层推荐层级**：独立 `new Layer(kag, kag.fore.base)` 并设置 `absolute = 2000000`（高于 `SysBackgroundFaderFore` `1000999` 和 `表メッセージレイヤ1` `1001000`，确保不会遮挡或污染原版 UI 图层树；销毁时调用 `invalidate`）。

---

## 四、背景、CG 与音频播放接口

### 背景与 CG
- 原版背景/CG 均通过 `world_object`（舞台/事件层）或 `kag.fore.base` 下 `Layer` 显示。
- 独立外部背景/CG 可直接创建 `new Layer(kag, parent)` 并调用 `loadImages(path)`（实际格式解码能力见 `docs/ASSET_COMPATIBILITY_REPORT.md`）。

### 音频接口
- **BGM (`kag.bgm`)**：双缓冲（`buf1`, `buf2`），`volume = 100000`，支持 `play`, `stop`, `pause`, `resume`, `fade`, `fadeIn`, `fadeOut`, `fadePause`, `fadeResume`, `setVolume`, `setLoop`, `setGain`, `currentStorage`, `playingStorage`, `inPlaying`, `inFading`。
- **SE (`kag.se`)**：`Array`（`count=12`, `kag.numSEBuffers=9`）。
- **语音**：`kag.playVoice`, `kag.playLineVoice`, `kag.playAllVoice`, `kag.pauseVoice`, `kag.resumeVoice`, `kag.stopVoice`, `kag.stopAllVoice`, `kag.fadeVoice`, `kag.voices`（无 `kag.voice` 单数属性）。
- **独立外部音频**：`global.WaveSoundBuffer` 已验证存在，MOD 可创建独立 `new WaveSoundBuffer(kag)` 实例播放外部 BGM/SE/语音，打开自定义画面时仅临时调整原版 `kag.bgm.volume` 或调用 `pause()`/`resume()`，退出时完全还原，绝不破坏原版播放状态。

---

## 五、存档与读档接口

已验证在 `global.kag` 上存在以下官方方法（阶段 3 最小加载器**不调用**这些接口修改原版存档，仅记录备查）：
- `saveBookMark`, `loadBookMark`, `saveBookMarkToFile`, `loadBookMarkFromFile`, `readBookMark`, `storeBookMark`, `restoreBookMark`, `eraseBookMark`, `copyBookMark`
- `storeFlags`, `restoreFlags`, `saveSystemVariables`, `loadSystemVariables`
- `isExistentBookMark`, `getBookMarkFileName`, `getBookMarkInfo`, `getBookMarkStorage`
- **存档位置**：`file://./c/users/yexo/appdata/roaming/yuzusoft/senrenbanka/` 与 `steam:///`。

---

## 六、原版标题界面（`sysscn/title.ks`）执行流程与安全挂载点

根据导出的明文 `sysscn/title.ks`（75 行）、`uipsd/_func/title.func`（76 行）与 `main/custom.tjs`（L610–675）：

1. **执行序列**：
   - `*init|タイトル` → `tf.recollect = 0` → `*start` → `[sysinit]` → `[store enabled=false storeonly]`
   - **`[syscurrent name="title"]`**（设置当前页面名为 `"title"`）
   - **`[syshook name="title.init"]`** → `[clearlayers page=fore]` → `[stopbgm]` → `[stopvideo]`
   - `*restore` → **`[syshook name="title.start"]`** → **`[syshook name="title.logo"]`** → **`[syshook name="title.movie"]`** → **`[syshook name="title.loop"]`** → `*wait`（`[s]` 等待点击）
2. **原版标题按钮**（来自 `title.func`）：
   - `start` (`*game`), `load` (`*load`), `continue` (`custom.ks:*continue`), `flowchart` (`custom.ks:*flowchart`), `extra` (`custom.ks:*extra`), `after` (`custom.ks:*after`), `system` (`*option`), `exit` (`kag.close()`)。
   - **标题类定义**：`Dialog.add(%[ name:"title", layer:"message0", start:CustomTitle ])`。
3. **非破坏性挂载策略（阶段 3 采用）**：
   - **首要入口（最安全）**：通过 `kag.keyDownHook.add(handler)` 监听 `VK_F9`（`0x78`），按 `F9` 启动/关闭独立覆盖层 Demo，按 `ESC`（`0x1B`）关闭。
   - **标题生命周期感知**：使用 `global.SystemHook.add("title.loop", ...)`（已在 `custom.tjs` L336 验证原版自身即如此使用）或检查 `kag.currentPageName == "title"` 与 `kag.conductor.curStorage`，仅当确实处于标题界面且标题已稳定就绪时才显示非破坏性独立悬浮入口按钮「自定义模式 (F9)」，离开标题界面（例如进入游戏、CG 模式、读档、设置）立即隐藏。
   - 绝对不修改原版 `title.ks`、`title.func`、`title_cn.pimg` 或原版按钮对象。

---

## 七、外部文本编码与 `Storages` 接口实测结果

在原版内嵌参数 `-readencoding=Shift_JIS` 环境下，使用 `Array.load()` 读取包含中文字符 `"千恋＊万花 自定义模式 测试123"` 的测试文件，实测结果如下：

| 编码格式 | `Array.load()` 结果 | 说明 |
| :--- | :---: | :--- |
| **UTF-8（无 BOM）** | ❌ 失败 | 报错：`Cannot convert given narrow string to wide string` |
| **UTF-8（带 BOM `\xEF\xBB\xBF`）** | ✅ **完全一致** | `match=1 got=[千恋＊万花 自定义模式 测试123]` |
| **UTF-16LE（带 BOM `\xFF\xFE`）** | ✅ **完全一致** | `match=1 got=[千恋＊万花 自定义模式 测试123]` |

**工程规范结论**：
- 所有 `.tjs` 脚本统一保存为 **UTF-16LE with BOM**。
- `config/mod.json` 等外部配置文件统一保存为 **UTF-8 with BOM**（同时兼顾 Python/Web/编辑器通用读写与 KiriKiriZ 原生读取）。

`Storages` 与底层类可用性确认：
- `Storages.addAutoPath`：`Object`（可用）
- `Storages.removeAutoPath`：`Object`（可用）
- `Storages.isExistentStorage`：`Object`（可用）
- `Storages.isExistentDirectory`：`Object`（可用）
- `Storages.getLocalName` / `getPlacedPath` / `searchPath`：`Object`（可用）
- `System.getArgument`：`Object`（可用）
- `System.createDirectory`：`undefined`（不可用）
- `global.WaveSoundBuffer` / `global.Layer`：`Object`（可用）
