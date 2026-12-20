# SenrenBanka Custom Mode — 阶段 4 第三步交付报告 (`STAGE4_STEP3_REPORT.md`)

> **测试环境**：Steam 正版 `SenrenBanka`（AppID `1144400`，含官方 18+ 补丁），`Kirikiri Z 1.2.0.3`，`1920×1080`。  
> **安全保护**：原版游戏目录 `D:\Steam\steamapps\common\SenrenBanka` 保持只读零修改（已通过 `baseline_check.py` 与 `enable_mod.ps1` 恢复静默启用状态）。未解包、未复制、未重新打包任何官方资源。

---

## 一、架构与异步调度设计

```mermaid
flowchart LR
    SE["StoryEngine"] <-->|"continue / wait / jumped / ended"| WM["WaitManager"]
    SE --> AM["AudioManager (BGM/SE/Voice)"]
    SE --> SM["SceneManager (Transitions)"]
    SE --> CM["CharacterManager (Original Stands)"]
    SE --> DM["DialogueManager"]
    DM --> OUI["OriginalUiRenderer (window_cn.pimg / backlog_cn.pimg)"]
    AM -->|"notifyAudioComplete"| WM
    SM -->|"notifyAnimationComplete"| WM
    DM -->|"say.voice"| AM
    OUI -->|"VOICE replay"| AM
```

1. **严格保留返回值契约**：`StoryEngine` 继续使用 `continue` / `wait` / `jumped` / `ended` / `error_skip`。新增可选 `attachWaitManager(wm)` 钩子，同步协调 `pause()` / `resume()` / `stop()`。
2. **非阻塞异步等待（`WaitManager.tjs`）**：单共享 16ms `Timer`（仅存在定时任务时启用，空闲自动停表，退出时销毁）；支持独立 `taskId`、`timeout`/`click`/`dialogue`/`animation`/`audio`/`event` 6 类等待、严格单次触发幂等保护、`pause()` 冻结 `remainingMs`、`skip()` 仅触发一次、`cancel()` 绝不触发 `onComplete`、`_SCMWaitStoryBridge` 校验 `expectedCursor` 防止重复执行当前节点。
3. **音频系统（`AudioManager.tjs`）**：基于已验证的 `WaveSoundBuffer(null)` 子类 `_SCMManagedSoundBuf`（实测 `onStatusChanged` 与 `paused` 属性均 100% 正常工作），严格区分 `loaded` / `playing` / `completed` / `skipped` / `stopped` 状态；支持 BGM 淡入淡出、平滑交叉切换、音量调整、暂停恢复、避免重复实例与原版 `kag.bgm.volume` 自动静音/恢复；SE 支持最高 16 通道并发与按 ID 精确停止；语音支持与 `say` 节点绑定、完成回调、提前跳过与 UI 重播。
4. **转场系统（`SceneManager.tjs`）**：复用固定 3 个图层（`__bg_back__`、`__bg_front__`、`__fx_overlay__`），实现 `fade_in` / `fade_out` / `crossfade` / `dissolve` / `flash` / `shake`、`linear`/`easeIn`/`easeOut`/`easeInOut` 缓动、中断快照、暂停恢复与 `shake` 结束精确归零 `(0, 0)`。
5. **原版 UI 复用（`OriginalUiRenderer.tjs`）**：直接通过 `PSDLayer` 加载官方 `uipsd/cn/window_cn.pimg`（仅显示 `@window` 与 `@logo`，隐藏全部 `:rect` 辅助框）与 `uipsd/cn/backlog_cn.pimg`（官方历史记录界面），复用 `思源黑体 Medium` 字体与 `image/sys/clickglyph.png` 点击图标，并在官方底栏 `_bt:rect` `(631,1044,1193,25)` 对齐挂载可交互快捷菜单（`Q.SAVE` / `Q.LOAD` / `SAVE` / `LOAD` / `AUTO` / `SKIP` / `LOG` / `VOICE` / `HIDE` / `SYS` / `TITLE`），完全不修改原版 `kag.fore.messages[0]` 或原版存档。

---

## 二、分阶段实机测试汇总

| 测试套件 | 日志文件 | 结果 |
| :--- | :--- | :--- |
| 官方 UI 与 `WaveSoundBuffer` 探测 | [`step3_ui_audio_probe.log`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/step3_ui_audio_probe.log) | 完成（确认 `window_cn.pimg` 9 图层精确坐标、`backlog_cn.pimg`、`paused`、`onStatusChanged`） |
| `WaitManager` 独立实机测试 | [`wait_manager_test.log`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/wait_manager_test.log) | **PASS=14 FAIL=0** |
| `AudioManager` 独立实机测试 | [`audio_manager_test.log`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/audio_manager_test.log) | **PASS=10 FAIL=0** |
| **阶段 4 第三步完整 16 项 + 100x 压测** | [`stage4_step3_test.log`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/stage4_step3_test.log) | **PASS=18 FAIL=0** |
| `StoryEngine` 核心回归（`test_story_engine.tjs`） | [`step1_engine_test.log`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/step1_engine_test.log) | 引擎核心契约 **10/10 PASS**（其余 9 项因旧测试硬编码了旧占位 Demo 的 `akane`/`shiori` 剧情文本与分支标签，现已由 6 幕原版 Demo 替代，非引擎回归） |

### 关键实测数据
- **BGM**：`BGM01.opus` (`213333 ms` / `48000 Hz`) → 平滑交叉切换 `BGM04.opus` (`312000 ms` / `48000 Hz`)，音量 `40%=40000` / `80%=80000`，暂停/恢复正常。
- **并发 SE**：同时播放 `sound/▽ドア開ける／玄関（引き戸）.ogg` (`2519 ms`)、`sound/★刀／抜く.ogg` (`1001 ms`)、`sound/≪エフェクト10.ogg` (`4728 ms`)，并发计数 `3 → 指定停止后 2`。
- **语音**：`yos001_001.ogg` (`3042 ms`) 播放与提前跳过（`state=skipped cb=skipped`）、`mur001_001.ogg` (`3872 ms`) 播放与重播正常。
- **转场**：`fade_out`/`fade_in` (`midOut=128 endOut=255 endIn=0`)、`crossfade` (`midOpacity=128 finished=1`)、`shake` (`moved=1 restored=(0,0)`)。
- **100 次转场压测与退出清理**：连续 100 次 `fade_in`/`flash` 后 **`alloc=8->8`**（零多余图层分配）；退出清理 **`wm=0 alloc=8 free=8 active=0`**、`baseChildren=10->10`、`bgmVol=100000`。

---

## 三、实机截图人工复核

- [`shot_s3_01_orig_ui.png`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/shots_step3/shot_s3_01_orig_ui.png)：原版 `window_cn.pimg` 麻叶纹对话框 + 左侧官方水印 Logo + 朝武芳乃与丛雨双人同台 + `思源黑体 Medium` 中文对白 + 底部快捷菜单栏，画面与原版高度一致。
- [`shot_s3_02_fade_mid.png`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/shots_step3/shot_s3_02_fade_mid.png)：淡出中帧（50% 暗度遮罩）。
- [`shot_s3_03_crossfade_mid.png`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/shots_step3/shot_s3_03_crossfade_mid.png)：夕照神社 → 甘味处背景交叉溶解中帧（立绘清晰位于前景）。
- [`shot_s3_04_shake_mid.png`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/shots_step3/shot_s3_04_shake_mid.png)：震屏中帧（左侧与底部可见真实位移），结束后严格归零 `(0,0)`。
- [`shot_s3_05_cg_ui.png`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/shots_step3/shot_s3_05_cg_ui.png)：原版全屏事件 CG `ev101a.pimg` 搭配原版对话框。
- [`shot_s3_06_backlog.png`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/shots_step3/shot_s3_06_backlog.png)：原版 `backlog_cn.pimg` 历史记录界面与右下角 `回到游戏 (ESC)` 按钮（人工复核后补充修复了 `_back` 组与清晰返回按钮）。

> **小细节备注**：`clickglyph.png` 图标在静态合成截图捕获时因位于 `clickFrameY` 与透明背景叠加较淡，未影响文字与主 UI 阅读，后续阶段可在主菜单/交互优化时加挂动画帧刷新计时器。

---

## 四、主要交付文件清单

- [`AudioManager.tjs`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/engine/AudioManager.tjs)
- [`WaitManager.tjs`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/engine/WaitManager.tjs)
- [`SceneManager.tjs`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/engine/SceneManager.tjs)
- [`OriginalUiRenderer.tjs`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/engine/OriginalUiRenderer.tjs)
- [`StoryEngine.tjs`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/engine/StoryEngine.tjs)、[`DialogueManager.tjs`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/engine/DialogueManager.tjs)、[`main.tjs`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/scripts/main.tjs)
- [`story.json`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/stories/demo/story.json)（六幕完整原版演出，32 节点，UTF-8 BOM）
- [`STORY_SCHEMA.md`](file:///d:/Projects/Senrenbanka/docs/STORY_SCHEMA.md)
- [`stage4_step3_test.log`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/stage4_step3_test.log)
