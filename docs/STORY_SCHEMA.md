# 自定义剧情 JSON 数据结构规范 (`schemaVersion: 1`)

> **适用阶段**：阶段 4 — 第一步（剧情 JSON 规范与 `StoryEngine` 核心）  
> **编码规范**：所有 `.json` 文件（含 `manifest.json` 与 `story.json`）**必须使用 UTF-8 with BOM (`\xEF\xBB\xBF`)**（阶段 3 实测在原版 `-readencoding=Shift_JIS` 环境下无 BOM UTF-8 会报转换错误）。  
> **路径规范**：所有素材引用必须使用**相对于当前 `story.json` 所在目录的相对路径**（如 `"assets/bg_shrine.png"`），严禁包含 `..` 越界路径或硬编码盘符绝对路径。

---

## 一、剧情清单文件：`stories/manifest.json`

用于向 MOD 注册一个或多个自定义剧情包，同时预留 `"format": "kag"` 以便后续支持 KAG 风格剧本。

```json
{
  "schemaVersion": 1,
  "stories": [
    {
      "id": "demo",
      "title": "阶段4里程碑示范剧情",
      "author": "CustomMod",
      "version": "1.0.0",
      "format": "json",
      "entry": "demo/story.json",
      "baseDir": "demo/",
      "cover": "demo/assets/cover.png",
      "description": "多角色、表情切换、BGM/SE 与双分支结局示范",
      "enabled": true
    }
  ]
}
```

| 字段 | 类型 | 必填 | 说明 |
| :--- | :--- | :---: | :--- |
| `schemaVersion` | `int` | ✅ | 固定为 `1` |
| `stories` | `array` | ✅ | 剧情包清单数组 |
| `stories[].id` | `string` | ✅ | 剧情唯一标识（不可重复） |
| `stories[].title` | `string` | ✅ | 剧情显示标题 |
| `stories[].format` | `string` | ✅ | `"json"`（当前支持）或 `"kag"`（预留） |
| `stories[].entry` | `string` | ✅ | 相对于 `stories/` 的入口脚本路径 |
| `stories[].baseDir` | `string` | ✅ | 相对于 `stories/` 的剧情根目录（用于解析相对素材路径） |
| `stories[].enabled` | `bool` | 否 | 默认 `true` |

---

## 二、剧情主文件：`story.json` 顶层结构

```json
{
  "schemaVersion": 1,
  "id": "demo",
  "title": "夕照神社的约定",
  "author": "CustomMod",
  "version": "1.0.0",
  "startLabel": "start",
  "variables": {
    "route": "",
    "affection_akane": 0,
    "affection_shiori": 0
  },
  "characters": {
    "akane": {
      "id": "akane",
      "name": "茜",
      "defaultPos": "left",
      "defaultScale": 1.0,
      "defaultZ": 20,
      "dresses": {
        "default": {
          "normal": "assets/akane_normal.png",
          "smile": "assets/akane_smile.png"
        }
      }
    }
  },
  "script": [ ... ]
}
```

| 顶层字段 | 类型 | 必填 | 说明 |
| :--- | :--- | :---: | :--- |
| `schemaVersion` | `int` | ✅ | 固定为 `1` |
| `id` | `string` | ✅ | 剧情唯一 ID（也用于独立存档分区） |
| `title` | `string` | 否 | 剧情标题 |
| `author` | `string` | 否 | 作者名 |
| `version` | `string` | 否 | 剧情版本 |
| `startLabel` | `string` | 否 | 起始标签名；省略时从 `script[0]` 开始执行 |
| `variables` | `object` | 否 | 剧情局部变量初始值（仅作用于本剧情，重启时重置） |
| `characters` | `object` | 否 | 角色元数据定义（显示名、服装差分、表情差分、默认位置/缩放/层级） |
| `script` | `array` | ✅ | 有序指令节点数组 |

---

## 三、指令节点通用约定

每个节点为一个 JSON 对象，通用字段：
- `type` (`string`, **必填**)：指令类型名（由 `CommandRegistry` 分发）。
- `id` (`string`, 可选)：节点唯一标识（方便日志追踪与存档定位）。
- `label` (`string`, 可选)：在节点上直接声明标签（等价于先放一条 `{ "type": "label", "name": "..." }`，引擎加载时自动建索引）。

### 指令处理器返回值约定（引擎内部契约）

| 返回值 | 含义 | 引擎行为 |
| :--- | :--- | :--- |
| `"continue"` | 同步完成 | `cursor++`，继续执行下一节点 |
| `"wait"` | 挂起等待（如点击推进、定时、选项） | 状态切为 `"waiting"`，等待 `advance()` / `notifyCommandComplete()` / `selectChoice(i)` |
| `"jumped"` | 处理器已修改 `engine.cursor` | 保持新 `cursor` 继续执行 |
| `"ended"` | 剧情结束 | 状态切为 `"ended"`，触发 `onStoryEnd` |
| `"error_skip"` | 节点执行失败但已捕获记录日志 | `cursor++`，安全跳过并继续，不崩溃 |

---

## 四、标准指令集（14 类 + 扩展节点）

> **实现进度标记**：标 `[引擎内置]` 的指令已在第一步 `StoryEngine.tjs` 中实现；标 `[模块待接入]` 的指令将在后续步骤由 `SceneManager`、`CharacterManager`、`DialogueManager`、`AudioManager` 等模块注册进 `CommandRegistry`。

### 1. 流程控制与变量 `[引擎内置]`

- **`label`**（标签锚点）：
  ```json
  { "type": "label", "name": "branch_tea" }
  ```
- **`set`**（设置/修改变量）：
  ```json
  { "type": "set", "scope": "local", "var": "affection_akane", "op": "+=", "value": 1 }
  ```
  - `scope`: `"local"`（默认）或 `"global"`
  - `op`: `"="`（默认）、`"+="`、`"-="`、`"toggle"`
- **`if`**（条件判断与跳转）：
  ```json
  { "type": "if", "scope": "local", "var": "route", "op": "==", "value": "tea", "thenTarget": "branch_tea", "elseTarget": "branch_shrine" }
  ```
  - `op`: `"=="`、`"!="`、`">"`、`">="`、`"<"`、`"<="`
- **`jump`**（无条件跳转）：
  ```json
  { "type": "jump", "target": "ending_tea" }
  ```
- **`choice`**（分支选项，进入 `"waiting"` 等待 `selectChoice(index)`）：
  ```json
  {
    "type": "choice",
    "id": "c_route",
    "prompt": "要陪谁度过这个傍晚？",
    "options": [
      {
        "text": "和茜一起喝茶",
        "target": "after_choice",
        "condition": { "scope": "local", "var": "allow_tea", "op": "==", "value": true },
        "set": [
          { "scope": "local", "var": "route", "op": "=", "value": "tea" },
          { "scope": "local", "var": "affection_akane", "op": "+=", "value": 1 }
        ]
      }
    ]
  }
  ```
- **`end`**（结束剧情并返回）：
  ```json
  { "type": "end", "endingId": "ending_tea", "title": "茶香结局" }
  ```

### 2. 演出与多媒体指令 `[模块待接入]`

- **`background`**（切换背景 / CG）：
  ```json
  { "type": "background", "src": "assets/bg_shrine.png", "mode": "crossfade", "duration": 600, "isCg": false }
  ```
- **`character`**（显示/隐藏/移动角色）：
  ```json
  { "type": "character", "action": "show", "charId": "akane", "dress": "default", "expression": "normal", "pos": "left", "scale": 1.0, "opacity": 255, "z": 20, "anim": "fadeIn", "duration": 350 }
  ```
  - `action`: `"show"` / `"hide"` / `"move"` / `"clearAll"`
- **`expression`**（切换角色表情/服装差分）：
  ```json
  { "type": "expression", "charId": "akane", "expression": "smile", "dress": "default", "duration": 200 }
  ```
- **`say`**（角色对话）：
  ```json
  { "type": "say", "charId": "akane", "speaker": "茜", "text": "你终于来了！", "voice": "assets/v_01.ogg", "speed": 30 }
  ```
- **`narrate`**（旁白）：
  ```json
  { "type": "narrate", "text": "夕阳将鸟居染成了温暖的橙红色。", "speed": 30 }
  ```
- **`audio`**（BGM 控制）：
  ```json
  { "type": "audio", "action": "play", "src": "assets/bgm_dusk.ogg", "loop": true, "volume": 65000, "fadeMs": 800 }
  ```
  - `action`: `"play"` / `"stop"` / `"pause"` / `"resume"` / `"fade"`
- **`sound`**（SE 音效）：
  ```json
  { "type": "sound", "src": "assets/se_bell.wav", "volume": 85000, "channel": 0, "loop": false }
  ```
- **`wait`**（定时等待）：
  ```json
  { "type": "wait", "ms": 800, "skippable": true }
  ```
- **`transition`**（转场 / 震屏 / 镜头缩放）：
  ```json
  { "type": "transition", "effect": "fade", "color": "0x000000", "duration": 500 }
  ```
  - `effect`: `"fade"` / `"crossfade"` / `"quake"` / `"zoom"` / `"flash"`
- **`kag`**（预留：原版 KAGEX 标签透传）：
  ```json
  { "type": "kag", "tag": "quake", "params": { "time": 400, "hmax": 8, "vmax": 8 } }
  ```

---

## 五、错误处理与安全边界

1. **未知指令**：`CommandRegistry.dispatch()` 记录 `[ERROR]`（含 `storyId`、`cursor`、`node.id`、`type`），返回 `"error_skip"` 安全跳过。
2. **指令抛异常**：`try/catch` 隔离捕获，写入日志并返回 `"error_skip"`，绝不中断或崩溃原版游戏。
3. **非法相对路径**（含 `..` 或越界）：`StoryEngine.resolveAssetPath()` 拒绝解析并记录错误返回 `void`。
4. **死循环防护**：单次连续同步执行上限 `maxSyncStepsPerBurst = 200`，超限自动置为 `"paused"` 并记录错误日志，防止错误 `label -> jump` 卡死主线程。
5. **推荐支持格式**（依据 `ASSET_COMPATIBILITY_REPORT.md`）：图片用 `PNG`/`JPEG`（勿直接用 `WebP`）；音频用 `OGG`/`OPUS`/`WAV`（勿直接用 `MP3`）。


---

## 七、阶段 4 第三步扩展指令规范（向后兼容 `schemaVersion: 1`）

### 1. `audio`（BGM 播放/淡入淡出/平滑切换/音量/暂停恢复/停止）

```json
{
  "type": "audio",
  "channel": "bgm",
  "action": "play",
  "source": "original",
  "src": "BGM01.opus",
  "volume": 65,
  "fadeIn": 800,
  "loop": true
}
```
支持 `action`：`"play"` | `"stop"` | `"pause"` | `"resume"` | `"volume"` | `"fade"`。停止时可传 `"fadeOut": 800, "waitForEnd": true`。

### 2. `sound`（并发 SE 音效）

```json
{
  "type": "sound",
  "id": "blade_fx",
  "action": "play",
  "source": "original",
  "src": "sound/★刀／抜く.ogg",
  "volume": 80
}
```
支持 `action`：`"play"` | `"stop"` | `"stopAll"`（最大并发 16 通道）。

### 3. `voice` 与 `say.voice`（角色语音）

```json
{
  "type": "voice",
  "action": "play",
  "character": "yoshino",
  "source": "original",
  "src": "yos001_001.ogg",
  "volume": 95,
  "waitForEnd": false
}
```
亦可在 `say` 节点中直接绑定：`"voice": "yos001_001.ogg", "voiceSource": "original"`（推进对话时允许未播完直接跳过）。

### 4. `transition`（背景与舞台转场）

```json
{
  "type": "transition",
  "effect": "crossfade",
  "source": "original",
  "src": "朝武_リビングA.png",
  "duration": 650,
  "easing": "easeInOut",
  "waitForEnd": true
}
```
支持 `effect`：`"fade_in"` | `"fade_out"` | `"crossfade"` | `"dissolve"` | `"flash"` | `"shake"`。`easing` 支持 `"linear"` | `"easeIn"` | `"easeOut"` | `"easeInOut"`。

### 5. `wait`（非阻塞异步等待）

```json
{
  "type": "wait",
  "mode": "timeout",
  "duration": 1200,
  "skippable": true,
  "pausable": true
}
```
支持 `mode`：`"timeout"` | `"click"` | `"dialogue"` | `"audio"` | `"animation"` | `"event"`。


---

## 八、阶段 4-4 扩展规范：变量运算、多重条件与选项 UI

### 1. `set` 扩展（`VariableManager.tjs`）
支持类型：`int` / `real` / `String` / `bool`。
支持运算：`"="` | `"+="` | `"-="` | `"*="` | `"/="`（含除零保护） | `"toggle"`，并支持从另一变量取值：`"valueVar": "other_var", "valueScope": "local"|"global"`。

### 2. `if` 扩展（复合条件与多分支）
```json
{
  "type": "if",
  "branches": [
    {
      "condition": {
        "all": [
          { "var": "route", "op": "==", "value": "yoshino" },
          { "var": "affection_yoshino", "op": ">=", "value": 3 }
        ]
      },
      "target": "yoshino_special"
    }
  ],
  "defaultTarget": "yoshino_ending"
}
```
比较运算：`==` | `!=` | `>` | `>=` | `<` | `<=` | `contains` | `exists` | `truthy` | `falsy`。
复合逻辑：`all` (AND) | `any` (OR) | `not` (NOT)，支持任意嵌套。

### 3. `choice` 扩展（`ChoiceManager.tjs`）
```json
{
  "type": "choice",
  "prompt": "提示文字",
  "defaultIndex": 0,
  "allowCancel": false,
  "cancelTarget": "",
  "options": [
    {
      "text": "选项文本",
      "lockedText": "需持有隐藏信物",
      "condition": { "var": "secret_charm", "op": "==", "value": true },
      "lockCondition": null,
      "showWhenLocked": true,
      "disabled": false,
      "set": [{ "var": "affection_yoshino", "op": "+=", "value": 1 }],
      "target": "next_label"
    }
  ]
}
```
