# SenrenBanka Custom Mode — 阶段 4-5 交付报告 (`STAGE4_STEP5_REPORT.md`)

> **版本**：`0.4.5`  
> **测试环境**：Steam 正版 `SenrenBanka`（AppID `1144400`），`Kirikiri Z 1.2.0.3` / `TJS2/2.4.28` / `1920×1080`  
> **安全保护**：原版游戏目录 `D:\Steam\steamapps\common\SenrenBanka` 与原版 `savedata\` 保持零修改（85/85 项与 `baseline_files.json` 0 差异）；已通过 `enable_mod.ps1` 恢复静默启用状态。

---

## 一、阶段 4-5 前置 TJS2 实机写盘探针结论

在编写 `SaveManager.tjs` 前，通过独立双启动探针（[`save_io_probe.log`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/save_io_probe.log)、[`save_io_probe_restart.log`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/save_io_probe_restart.log)）与 Python 原始字节核验，确认以下真实运行时行为：

| 项目 | 实机结论 | 工程决策 |
| :--- | :--- | :--- |
| `Array.save(path)` / `"utf8"` / `"utf-8"` / `"u8"` | 全部写入 **UTF-16LE with BOM (`FF FE`)**，中文无损；`Array.load()` 与 Python `encoding="utf-16"` 均直接读取 | 正式存档统一使用 `[jsonStr].save(path)` |
| `Array.save(path, "o")` | 报 `Cannot open storage` | 禁用 |
| `Array.save2(path, "utf8")` | 写入系统 ANSI/GBK（`c4 ba c9 ab`），非 UTF-8 | 禁用 |
| `"\ufeff"` TJS2 字面量 | 被解释为字面字符串 `"ufeff"` | 禁用；由 `Array.save` 自动写入 BOM |
| 外部 UTF-8 with BOM 读取 | `Array.load()` 实测无损解析（`RESTART-EXT-UTF8-BOM titleMatch=1 dlgMatch=1`） | 兼容未来 Web 编辑器导出 |
| `(Dictionary.saveStruct incontextof d)(path)` | 可用（`(%[]).saveStruct` 不存在，且写为 TJS2 struct） | 正式存档选用 JSON 以便跨工具互通 |
| `Storages.deleteFile` / `copyFile` | 均可用（`ret=1`）；`Storages.renameFile` 为 `undefined` | 原子替换采用 `.tmp` 校验 → `copyFile` → 复验 → `deleteFile(.tmp)` |
| 不存在目录写入 | `Array.save()` 自动创建父目录（仍保留 `try/catch` 兜底） | 不依赖 `System.createDirectory` |
| `Layer.saveLayerImage(path, "bmp")` | `1920×1080` 与 `320×180` 缩略图均可保存并重启精确读回（`pGold=0xe8b86a pRose=0x9c3852`） | 默认采用 `320×180` BMP 缩略图 |

---

## 二、核心开发与模块升级

1. **版本管理与交接文档**：建立 [`PROJECT_HANDOFF.md`](file:///d:/Projects/Senrenbanka/PROJECT_HANDOFF.md)、[`CHANGELOG.md`](file:///d:/Projects/Senrenbanka/CHANGELOG.md)、[`README.md`](file:///d:/Projects/Senrenbanka/README.md) 与 `.gitignore`，完成阶段 4-4 Git 基线提交（204 个干净文件，不含官方资源、`.cfu` 备份、`.bmp`、`__pycache__`）。
2. **模块状态导出/恢复接口（向后兼容，全 UTF-16LE BOM）**：
   - [`RenderAdapter.tjs`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/engine/RenderAdapter.tjs)：`_compositeChildren` 支持 `excludeSet` 排除浮层；新增 `captureStageThumbnailBmp(outPath, 320, 180, excludeIds)`。
   - [`StoryEngine.tjs`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/engine/StoryEngine.tjs)：修复 `importState()`（清空残留选择/等待/爆发状态、校验游标范围、消除 `globalVars` 重复导入），`exportState()` 新增 `storyBaseDir`，新增 `restoreWaitNodeIfNeeded()`。
   - [`SceneManager.tjs`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/engine/SceneManager.tjs)：追踪 `currentSource` / `currentDiff` / `currentFit` / `currentColor` / `fxVisible` / `fxOpacity` / `fxColor`；新增 `exportState()` / `restoreState()`。
   - [`CharacterManager.tjs`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/engine/CharacterManager.tjs)：整理双倍空行；追踪 `source` / `diff` / `explicitSrc`；新增 `exportState()` / `restoreState()`。
   - [`AudioManager.tjs`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/engine/AudioManager.tjs)：修复 `bgmSource` 未更新问题并追踪 `bgmRawSrc` 与语音 `source`/`rawSrc`；新增 `exportState()` / `restoreState()`。
   - [`DialogueManager.tjs`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/engine/DialogueManager.tjs)：`history` 记录 `charId` / `voice` / `voiceSource`；新增 `exportHistory()` / `importHistory()` / `exportState()` / `restoreState()`（**不重复向 Backlog 插入当前对白**）。
3. **[`SaveManager.tjs`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/engine/SaveManager.tjs)**：
   - 内置 `global._SCMJsonStringify`（严格按 `instanceof "Array"` / `"Dictionary"` 序列化）。
   - 独立目录 `SenrenBankaCustomMod/saves/<storyId>/`：`slot_01.json`..`slot_12.json`、`quick.json`、`auto.json`、`thumbnails/<slotId>.bmp`（`saveSchemaVersion: 1`）。
   - 安全写入管线：`.tmp` 写入 → 读回校验 → `copyFile` 替换正式槽 → 复验 → 删除 `.tmp`（支持 `simulateWriteFailure` 故障注入）；缩略图捕获失败自动降级无缩略图，不中断存档。
   - 安全读档管线：先完整解析与校验（区分 `not_found` / `corrupt` / `incompatible_version` / `story_mismatch` / `invalid_cursor`），失败时零副作用保护当前剧情状态。
   - 提供 `isLoading` 锁防止读取分支存档时误触发覆盖 `auto` 存档。
4. **原版风格 UI 接线**：
   - [`OriginalUiRenderer.tjs`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/engine/OriginalUiRenderer.tjs)：新增 `__save_panel__`（3×4 共 12 个常规槽 + `Q.SAVE`/`AUTO` 卡片、保存/读取模式切换、缩略图/时间/标题/摘要/损坏与版本不兼容提示）与 `__save_confirm__`（覆盖/读取确认框）；修复 `Layer` 子类中 `new Layer(...)` 误解析为自身构造函数导致 `Called method is not implemented` 的 TJS2 陷阱（改为 `new global.Layer(...)`）。
   - [`main.tjs`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/scripts/main.tjs)（升级至 `v0.4.5`）：接线 `Q.SAVE`、`Q.LOAD`、`SAVE`、`LOAD`、进入选项自动存档及 `ESC`/右键分层关闭优先级。

---

## 三、全部测试验证结果（24 + 19 + 19 + 4 = 66 PASS / 0 FAIL）

| 测试套件 | 日志文件 | 结果 |
| :--- | :--- | :--- |
| 原有引擎回归测试（解耦） | [`engine_regression_test.log`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/engine_regression_test.log) | **PASS=24 FAIL=0** |
| 原有阶段 4-4 项目集成测试 | [`stage4_step4_integration.log`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/stage4_step4_integration.log) | **PASS=19 FAIL=0** |
| **阶段 4-5 独立存档实机测试（Run 1：T01–T17, T19–T20）** | [`stage4_step5_save_test.log`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/stage4_step5_save_test.log) | **PASS=19 FAIL=0** |
| **阶段 4-5 重启恢复测试（Run 2：T18a–T18d）** | [`stage4_step5_restart_test.log`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/stage4_step5_restart_test.log) | **PASS=4 FAIL=0** |

### 关键实机指标
- **全要素恢复**：双路线（`yoshino` / `murasame`）、CG（`ev101a.pimg` diff `Aa`）、双角色与表情（`yoshino=blush` / `murasame=smug`）、BGM 切回（`BGM04.opus` → `BGM01.opus`, `vol=65%`）、Backlog（`history=6`，含 `yos001_001.ogg` 语音元数据且零重复）、选项等待态恢复并顺利选入 `murasame` 路线。
- **数据安全**：损坏存档（`corrupt`）、不兼容版本（`incompatible_version`, `got=999`）、中断写入保护（`write_failed`，原 `slot_02` 完整保留）、跨 Steam 重启恢复（`slot_01` 丛雨路线 + `quick` 芳乃 CG）全部通过。
- **缩略图排除浮层**：存档面板打开状态下保存 `slot_08`，采样 `pixel(160,10)=0xab7d53`（为底层 CG 暖色调，成功排除暗色存档面板 `#171117`）。
- **压测与零泄漏清理**：连续 10 次存读档 `alloc=13->13`；退出清理 `alloc=13 free=13 active=0`、`baseChildren=10->10`、`bgmVol=100000`；重启测试退出 `alloc=6 free=6 active=0`。

---

## 四、实机截图人工复核

- [`shot_s5_01_save_panel.png`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/shots_step5/shot_s5_01_save_panel.png)：独立存档面板整体布局清晰，`Q.SAVE`、`AUTO（只读）`、3×4 常规 12 槽位、16:9 缩略图、时间、中文标题、两行对白摘要、`NO DATA` 空槽及红框 `SLOT 11 已损坏` / `SLOT 12 版本不兼容` 提示均无重叠裁切。
- [`shot_s5_02_load_confirm.png`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/shots_step5/shot_s5_02_load_confirm.png)：居中覆盖/读取确认弹窗（绯褐高亮 `确认` + 深色 `取消`）。
- [`shot_s5_03_restored_dual.png`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/shots_step5/shot_s5_03_restored_dual.png)：读档恢复夕照神社双人立绘（芳乃害羞 + 丛雨得意）与原版对话框。
- [`shot_s5_04_restored_cg.png`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/shots_step5/shot_s5_04_restored_cg.png)：读档恢复原版全屏事件 CG `ev101a.pimg`（`Aa`）。
- [`shot_s5_05_restored_choice.png`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/shots_step5/shot_s5_05_restored_choice.png)：读档恢复分支选择挂起界面（官方市松纹选项按钮）。
- [`shot_s5_06_restored_backlog.png`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/shots_step5/shot_s5_06_restored_backlog.png)：读档恢复原版 `backlog_cn.pimg` 历史记录（6 条完整无重复）。
