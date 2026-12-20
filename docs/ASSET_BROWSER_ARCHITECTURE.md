# Asset Browser & Preview Bridge Architecture (Stage 5-3, v0.5.3)

本文档定义 **SenrenBanka Custom Mode — 原版素材浏览器与剧情节点素材绑定系统**（阶段 5-3）的真实数据库结构、API 契约、受控 KiriKiriZ 运行时预览桥接机制、收藏/最近使用隔离存储以及节点拖拽绑定规则。

---

## 1. 原版素材数据库实测审计 (`original_asset_catalog.json`)

- **文件路径**：`SenrenBankaCustomMod/assets/original_asset_catalog.json`（只读）
- **总记录数**：**623 条**（`schemaVersion: 1`，Steam AppID `1144400`）
- **按类型分布**：
  - `se`: `388` (`data.xp3`, `ogg`)
  - `background`: `97` (`bgimage.xp3`, `png`)
  - `bgm`: `55` (`bgm.xp3`, `opus`)
  - `cg`: `53` (`evimage.xp3`, `pimg`: 50 / `png`: 3)
  - `character_stand`: `23` (`fgimage.xp3`, `stand+tlg`: 15 / `tlg+stand`: 8)
  - `voice`: `6` (`voice.xp3`, `ogg` — `yoshino`: 3 / `murasame`: 3)
  - `ui_font`: `1` (`data.xp3`, `otf`)
- **按验证状态分布**：
  - `render_verified`: `29`
  - `load_verified`: `9`
  - `path_verified`: `4`
  - `metadata_only`: `581`
- **实际记录字段**：
  `assetId`, `assetType`, `characterId`, `characterName`, `expression`, `costume`, `storagePath`, `sourceArchive`, `width`, `height`, `format`, `audioDuration`, `verificationStatus`, `usedInDemo`。
- **实际记录角色（15 名）**：
  - 已验证立绘与表情拆分：`yoshino`（朝武芳乃，`巫女服` / `01`,`02`,`04`,`08h`）、`murasame`（丛雨，`私服` / `01`,`02`,`04`,`08h`）
  - 仅索引（`metadata_only`）：`mako`、`roka`、`lena`、`mizuha`、`yasuharu`、`koharu`、`rentaro`、`genjuro`、`心子`、`比奈実`、`白狛`、`face白狛`、`祟り神`

> **严格准则**：不得凭空编造数据库或 `story.characters` 中不存在的表情/服装名称；所有原版素材均保持只读引用，绝不解包、复制或重打包至 `editor/` 或 Git 仓库。

---

## 2. 角色四级关联浏览结构

```text
角色 (characterId / characterName)
  └── 服装 (costume / story.characters[id].stand.dresses)
        └── 表情 (expression / story.characters[id].stand.expressions)
              └── 资源记录 (catalog assetId + verificationStatus + storagePath)
```

- 除 `original_asset_catalog.json` 中真实存在的记录外，当选中剧情项目（`storyId`）且 `story.characters[cid].stand` 定义了 `infoFile`/`layoutFile`/`partPrefix`/`dresses`/`expressions` 时，接口同时返回对应的真实运行时服装/表情映射（明确标注 `source: "catalog"` 或 `"story_stand"`），并附带该角色关联的 `voice` 语音记录。

---

## 3. 受控 KiriKiriZ 运行时预览桥接（`AssetPreviewBridge.tjs` + `preview_bridge.py`）

普通浏览器无法直接读取 KiriKiriZ 虚拟路径（`fgimage.xp3` / `bgimage.xp3` / `evimage.xp3` / `bgm.xp3` / `voice.xp3`），因此严禁伪造本地文件 URL。阶段 5-3 采用 **临时 IPC 目录 + 内存 PNG 流** 的受控桥接：

- **IPC 目录**：`%TEMP%\SenrenBankaEditorPreview\`（位于项目工作区与 `editor/` 之外）
- **通信流程**：
  1. `AssetPreviewBridge.tjs` 在正版《千恋＊万花》进程内以单 `Timer(150ms)` 轮询 `request.json`，每 `500ms` 刷新 `bridge_status.json` 心跳。
  2. Python `preview_bridge.py` 写入 `request.json`（UTF-8 BOM）并等待 `response.json`（超时 8s）。
  3. 图像请求：KiriKiriZ 复用 `OriginalAssetAdapter.tjs`（`renderStandToLayer` / `loadCgToLayer`）将 `.tlg` 合成或 `.png`/`.pimg` 渲染到复用离屏图层，保存临时 BMP（`bmp32` 优先，失败回退 `bmp`）；Python 通过 Pillow 读取尺寸与 **Alpha 通道透明比例**，转为**纯内存 PNG 字节**缓存（LRU 上限 24 帧），并**立即删除临时 BMP 文件**。
  4. 音频请求：KiriKiriZ 复用独立 `WaveSoundBuffer(null)` 槽位支持 `audio_play`、`audio_pause`、`audio_resume`、`audio_stop`、`audio_seek`、`audio_volume`、`audio_status`，返回实时时长（ms）、当前进度与状态。
- **严格安全门禁**：
  - 任何 `verificationStatus === "metadata_only"` 的原版素材请求预览均直接被服务端拦截并返回 **HTTP `422` (`METADATA_ONLY_PREVIEW_BLOCKED`)**，绝不伪造“已预览”状态。
  - 若 KiriKiriZ 桥接进程未启动，服务端诚实返回 `bridgeOnline: false` (`BRIDGE_OFFLINE`) 与启动指引。
  - 外部自定义素材（`SenrenBankaCustomMod/assets/custom/`）通过白名单校验 `/api/assets/custom/file?path=...` 由浏览器原生 `<img>` / `<audio>` 预览。

---

## 4. 收藏与最近使用数据隔离

- **存储路径**：`editor/data/user_preferences.json`（已加入 `.gitignore`，不污染 `story.json` 与 `story.editor.json`）
- **数据结构**：
  - `favorites.global`: 全局收藏 `assetId` 列表
  - `favorites.byStory`: 按 `storyId` 隔离的收藏 `assetId` 列表
  - `recent.assets` / `recent.audio` / `recent.characters`: 最近使用/试听/浏览记录（自动去重并限制上限）

---

## 5. REST API 概览

| 方法与路径 | 说明 |
| --- | --- |
| `GET /api/assets` | 分页、多条件筛选（`type`/`status`/`character`/`format`/`archive`/`favorite`/`storyId`/`usedInDemo`/`q`）与排序（`name`/`character`/`type`/`status`/`id`） |
| `GET /api/assets/search` | 同 `/api/assets` 搜索别名 |
| `GET /api/assets/categories` | 全分类计数、格式列表、归档包列表、验证状态计数与角色摘要 |
| `GET /api/assets/characters` | 角色列表及关联数量 |
| `GET /api/assets/characters/{characterId}` | 角色 → 服装 → 表情 → 资源（含关联语音）四级详情 |
| `GET /api/assets/favorites` / `POST /api/assets/favorites` / `DELETE /api/assets/favorites/{assetId}` | 全局及按剧情项目隔离收藏管理 |
| `GET /api/assets/recent` / `POST /api/assets/recent` | 最近使用素材、试听音频、浏览角色记录 |
| `GET /api/assets/custom` / `GET /api/assets/custom/file?path=...` | 自定义外部素材扫描与白名单只读预览流 |
| `GET /api/assets/preview/status` | KiriKiriZ 预览桥接在线状态与音频遥测 |
| `POST /api/assets/preview/image` / `GET /api/assets/preview/frame/{token}` | 受控原版图像预览请求与内存 PNG 读取 |
| `POST /api/assets/preview/audio` | 受控原版音频播放/暂停/恢复/停止/进度/音量控制 |
| `GET /api/assets/{assetId}` | 单条素材完整元数据详情 |
| `GET /api/assets/catalog` | 保留阶段 5-1 兼容接口 |

---

## 6. 拖拽与节点绑定规则（严格符合 `STORY_SCHEMA.md`）

| 素材类型 (`assetType`) | 允许目标节点 | 写入的运行时字段（绝不写入临时预览 URL） |
| --- | --- | --- |
| `character_stand` | `character` / `expression` | `charId`, `dress`, `expression`（`character` 默认 `action: "show"`） |
| `background` | `background` / `transition` | `source`, `src`, `isCg: false` |
| `cg` | `background` / `transition` | `source`, `src`, `isCg: true`, `diff`（如适用） |
| `bgm` | `audio` | `channel: "bgm"`, `action: "play"`, `source`, `src`, `loop: true` |
| `se` | `sound` | `action: "play"`, `source`, `src` |
| `voice` | `voice` / `say` | `voice`: `character`/`source`/`src`；`say`: `voice`/`voiceSource` |

将素材拖放到画布空白处时，自动在释放坐标创建对应类型的新节点并完成绑定，同时记入 `history.js` 撤销/重做栈。
