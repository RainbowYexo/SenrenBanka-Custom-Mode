# 《千恋＊万花》原版素材目录索引 (`ORIGINAL_ASSET_CATALOG.md`)

> **原则声明**：本目录数据库（[`original_asset_catalog.json`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/assets/original_asset_catalog.json)）仅记录已挂载官方资源包的**虚拟路径索引与实机验证状态**，不包含、不解包、不复制、不重打包任何官方二进制素材文件。公开发布 MOD 时严禁夹带官方资源。

---

## 一、资源目录隔离结构

按需求已完成三类素材目录分离：
- `SenrenBankaCustomMod/assets/original/`：仅存放说明文件与虚拟索引约定（运行时直接通过 KiriKiriZ 调用官方已挂载 XP3）。
- `SenrenBankaCustomMod/assets/custom/`：预留给用户自行创作或导入的外部 PNG/JPEG/WAV/OGG/OPUS 素材。
- `SenrenBankaCustomMod/assets/test/`：保存阶段 4 第二步用于管线验证的原创占位素材副本（不再作为正式 Demo 默认素材）。

---

## 二、角色名称映射说明（原占位名 → 原版女主角）

阶段 4 第二步占位测试曾使用原创占位角色名 **「茜」「栞」**。切换至《千恋＊万花》原版资源后，经核实 `charlist.csv` 与 `main/charvoice.csv`，正式 Demo 采用原版两位核心女主角：

| 占位测试名（已停用） | 正式原版角色 ID | 原版角色名 | 立绘定义 (`fgimage.xp3`) | 语音前缀 (`voice.xp3`) |
| :--- | :--- | :--- | :--- | :--- |
| 茜 | `yoshino` | **朝武芳乃** (`芳乃`) | `芳乃.stand` / `芳乃a_info.txt` / `１芳乃/芳乃a_0.txt` | `yos*.ogg` |
| 栞 | `murasame` | **丛雨** (`ムラサメ`) | `ムラサメ.stand` / `ムラサメa_info.txt` / `３ムラサメ/ムラサメa_0.txt` | `mur*.ogg` |

其他已索引原版角色（`charlist.csv`）：`茉子` (`mak`), `レナ` (`len`), `小春` (`koh`), `芦花` (`rok`), `みづは` (`miz`), `廉太郎` (`ren`), `玄十郎` (`gen`), `安晴` (`yas`)。

---

## 三、官方资源包索引统计（`original_asset_catalog.json`）

- **总条目数**：**623**（UTF-8 with BOM，完整包含 `assetId` / `assetType` / `characterId` / `characterName` / `expression` / `costume` / `storagePath` / `sourceArchive` / `width` / `height` / `format` / `audioDuration` / `verificationStatus` / `usedInDemo` 全部 14 个字段）。
- **按类型分布**：
  - `background`（`bgimage.xp3`）：97
  - `cg`（`evimage.xp3`）：53（50 个 `.pimg` 多层事件 CG + 3 个代表性 PNG CG；另有全部 396 张 SD PNG 记录于 `notes.evPngSdTotal`）
  - `character_stand`（`fgimage.xp3`）：23（15 个 `.stand` 定义 + 8 个已实机渲染验证的芳乃/丛雨服装表情组合）
  - `bgm`（`bgm.xp3`）：55（`.opus`，含 `soundlist_cn.csv` 中文曲名映射）
  - `se`（`data.xp3>sound/`）：388（`.ogg`）
  - `voice`（`voice.xp3`）：6（实机探测代表样本；`voice.xp3` 全包共 **43,519** 个条目）
  - `ui_font`（`data.xp3>font/`）：1（`思源黑体 Medium`）
- **按实机验证状态严格分级**：
  - `render_verified`（实机截图人工确认 / 音频 `status=play` + 真实时长）：**29**
  - `load_verified`（引擎成功加载解码）：**9**
  - `path_verified`（`Storages.isExistentStorage` 返回 `true`）：**4**
  - `metadata_only`（仅完成索引，未实机加载）：**581**

---

## 四、正式 Demo 使用的原版素材清单

| assetId | 类型 | 角色 | 服装/表情差分 | 虚拟存储路径 (`storagePath`) | 来源包 | 尺寸 / 时长 | 状态 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `bg` | `background` | — | — | `神社_境内B.png` | `bgimage.xp3` | `2220×1280` (裁切左右 50px 透明边距后铺满 `1920×1080`) | `render_verified` |
| `bg` | `background` | — | — | `街_甘味処A.png` | `bgimage.xp3` | `2220×1280` (同上) | `render_verified` |
| `cg` | `cg` | 朝武芳乃 | `Aa`（全年龄） | `ev101a.pimg` | `evimage.xp3` | `1920×1080` (`PSDLayer`) | `render_verified` |
| `stand_yos_*` | `character_stand` | 朝武芳乃 | `巫女服`：`01`/`02`/`04`/`08h` | `１芳乃/芳乃a_0.txt` + `.tlg` | `fgimage.xp3` | 画布 `1800×2550`（渲染 `743×1273`） | `render_verified` |
| `stand_mur_*` | `character_stand` | 丛雨 | `私服`：`01`/`02`/`04`/`08h` | `３ムラサメ/ムラサメa_0.txt` + `.tlg` | `fgimage.xp3` | 画布 `1800×2550`（渲染 `622×1137`） | `render_verified` |
| `bgm` | `bgm` | — | — | `BGM01.opus` | `bgm.xp3` | `213333 ms` / `48000 Hz` | `render_verified` |
| `bgm` | `bgm` | — | — | `BGM04.opus` | `bgm.xp3` | `312000 ms` / `48000 Hz` | `render_verified` |
| `se` | `se` | — | — | `sound/▽ドア開ける／玄関（引き戸）.ogg` | `data.xp3` | `2519 ms` / `44100 Hz` | `render_verified` |
| `se` | `se` | — | — | `sound/★刀／抜く.ogg` | `data.xp3` | `1001 ms` / `44100 Hz` | `render_verified` |
| `voice` | `voice` | 朝武芳乃 | — | `yos001_001.ogg` | `voice.xp3` | `3042 ms` / `48000 Hz` | `render_verified` |
| `voice` | `voice` | 丛雨 | — | `mur001_001.ogg` | `voice.xp3` | `3872 ms` / `48000 Hz` | `render_verified` |
| `ui_font_001` | `ui_font` | — | — | `font/SourceHanSansSC-Regular.otf` (`思源黑体 Medium`) | `data.xp3` | — | `render_verified` |
