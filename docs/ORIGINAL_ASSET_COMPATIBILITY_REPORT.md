# 《千恋＊万花》原版素材兼容性与实机验证报告 (`ORIGINAL_ASSET_COMPATIBILITY_REPORT.md`)

> **测试环境**：Steam 正版 `SenrenBanka`（AppID `1144400`，含官方 18+ 补丁），`Kirikiri Z 1.2.0.3`，`1920×1080`，官方 `senrenbanka.cfu` `startup=` 链式引导。  
> **安全验证**：原版游戏目录 `D:\Steam\steamapps\common\SenrenBanka` **保持零修改**（已运行 `baseline_check.py` 与 `enable_mod.ps1` 恢复静默启用状态）。

---

## 一、原版资源格式与调用机制兼容性矩阵

| 资源类别 | 来源包 | 格式 | 直接 `Layer.loadImages` / `WaveSoundBuffer` | 最终验证方案 | 实机结论 |
| :--- | :--- | :--- | :---: | :--- | :---: |
| **背景图片** | `bgimage.xp3` | `.png` (`2220×1280`) | ✅ 可直接加载 | 检测到左右各 50px 透明边距（`alphaBorder L=50 R=50 T=0 B=0`），由 `OriginalAssetAdapter` 自动裁切后等比 `cover` 铺满 `1920×1080` | ✅ `render_verified` |
| **SD / 结局 CG** | `evimage.xp3` | `.PNG` (`1125×675` / `1920×1080`) | ✅ 可直接加载 | 直接 `Layer.loadImages` | ✅ `load_verified` |
| **全屏事件 CG** | `evimage.xp3` | `.pimg` (`1920×1080` 多层) | ❌ `Unknown graphic format` | 使用引擎原生 **`new global.PSDLayer(global.kag, parent)`** → `loadImages()` → `hideAll()` / `setVisible()` / `setDiff()` → **`updateDisp()`** | ✅ `render_verified` (`ev101a.pimg`) |
| **角色立绘差分** | `fgimage.xp3` | `.stand` + `*_info.txt` + `*_0.txt` + `.tlg` | ✅ 单个 `.tlg` 可直接加载（含 Alpha） | 解析 `*_info.txt` 服装/表情映射与 `*_0.txt` (`1800×2550` 1:1 坐标表)，按逆序（底→顶）在单张复用图层上合成；混合模式 `13`=`omAlpha`、`16`=`omPsMultiplicative`（`頬` 腮红） | ✅ `render_verified` |
| **BGM** | `bgm.xp3` | `.opus` (`48000 Hz`) | ✅ `new WaveSoundBuffer(null)` | `buf.open(name)` → `play()`；**注意**：`totalTime` 需在 `play()` 后读取方返回真实毫秒时长 | ✅ `render_verified` |
| **SE 音效** | `data.xp3>sound/` | `.ogg` (`44100 Hz`) | ✅ `new WaveSoundBuffer(null)` | 路径带 `sound/` 或裸名均可解析至 `archive://data.xp3/sound/...` | ✅ `render_verified` |
| **角色语音** | `voice.xp3` | `.ogg` (`48000 Hz`) | ✅ `new WaveSoundBuffer(null)` | 直接传 `yos001_001.ogg` / `mur001_001.ogg` 即可定位播放 | ✅ `render_verified` |
| **UI 字体** | `data.xp3>font/` | `.otf` | ✅ `Font.getList(0)` 共 389 项字体 | 原版 `kag.chDefaultFace='思源黑体B'`；对话渲染器采用已验证 `思源黑体 Medium` | ✅ `render_verified` |

---

## 二、关键技术发现与踩坑记录

1. **`WaveSoundBuffer` 构造参数**：传入 `void` 会触发 `Cannot convert the variable type ((void) to Object)`，必须传入 `null`（`new WaveSoundBuffer(null)`）；且 `buf.totalTime` 须在 `buf.play()` 后读取（例如 `BGM01.opus=213333ms`、`BGM04.opus=312000ms`、`yos001_001.ogg=3042ms`、`mur001_001.ogg=3872ms`）。
2. **`PSDLayer` 必须调用 `updateDisp()`**：`ev101a.pimg` 在 `loadImages()`、`refreshImage()`、`setDiff("Aa")` 后内部像素仍为 `midMask=0`，必须调用 `srcLay.updateDisp()` 后方才实际合成出 `midMain=0x00ecb190, midMask=255` 的真实图像。首次截图检查及时捕获纯黑画面并完成修复。
3. **背景左右 50px 透明边距**：`神社_境内B.png` 与 `街_甘味処A.png` 原始尺寸均为 `2220×1280`，左右各带 50px 透明预留边（供镜头平移/震屏），直接缩放会导致屏幕左右出现约 43px 黑边。`OriginalAssetAdapter.loadCgToLayer` 已加入自动水平透明边裁切逻辑，实现无缝全屏铺满。
4. **立绘分层坐标与腮红混合**：`１芳乃/芳乃a_0.txt` 与 `３ムラサメ/ムラサメa_0.txt` 与 `.tlg` 散件严格 1:1 像素对齐（`1800×2550` 画布），`髪かぶせ` 头发前景遮罩与 `頬`（`blendType=16` 正片叠底 `omPsMultiplicative`）均精准贴合。
5. **原版 UI 复用边界**：原版对话框 `uipsd/cn/dialog_cn.pimg`（`1920×1080`，33 图层）已确认可通过 `PSBFile` 读取，但原版 `kag.fore.messages[0]` 与 `CustomTitle` 深度耦合。为确保零破坏性，当前保留可插拔 `DialogueRenderer` 覆盖层并复用原版 `思源黑体 Medium` 字体；后续可按需接入原版对话框纹理。

---

## 三、实机测试结果与截图人工复核

测试脚本：[`test_original_demo.tjs`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/test_original_demo.tjs)  
执行日志：[`original_demo_test.log`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/original_demo_test.log)  
**汇总：`SUMMARY: PASS=16 FAIL=0`**

- **图层复用与零泄漏**：`Test3.YoshinoExprReuseLayer` 切换 `normal → smile → blush` 期间 `alloc=3->3->3`；退出清理 `alloc=5 free=5 active=0`，`baseChildren=10->10`，`bgmVol=100000`。
- **音频实测**：
  - `BGM01.opus`：`status=play`, `totalMs=213333`, `freq=48000`
  - `BGM04.opus`：`status=play`, `totalMs=312000`, `freq=48000`
  - `sound/▽ドア開ける／玄関（引き戸）.ogg`：`status=play`, `totalMs=2519`, `freq=44100`
  - `sound/★刀／抜く.ogg`：`status=play`, `totalMs=1001`, `freq=44100`
  - `yos001_001.ogg`：`status=play`, `totalMs=3042`, `freq=48000`
  - `mur001_001.ogg`：`status=play`, `totalMs=3872`, `freq=48000`
- **全部 6 张最终截图人工像素复核**：
  - [`shot_orig_01_bg.png`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/shots_original/shot_orig_01_bg.png)：夕照神社无缝铺满 `1920×1080`，无黑边。
  - [`shot_orig_02_yoshino.png`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/shots_original/shot_orig_02_yoshino.png)：朝武芳乃巫女服正常表情，抠图边缘干净，五官与头发遮罩严丝合缝。
  - [`shot_orig_03_expr.png`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/shots_original/shot_orig_03_expr.png)：朝武芳乃害羞表情（`08h`），位置零抖动，腮红 `omPsMultiplicative` 自然融合。
  - [`shot_orig_04_dual.png`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/shots_original/shot_orig_04_dual.png)：甘味处背景 + 朝武芳乃（惊讶）与丛雨（微笑）双人同台，身高差符合原版比例，对话框文字清晰。
  - [`shot_orig_05_cg.png`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/shots_original/shot_orig_05_cg.png)：全年龄原版事件 CG `ev101a.pimg`（`Aa`）完整清晰渲染，无黑屏/错位。
  - [`shot_orig_06_dialogue.png`](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/shots_original/shot_orig_06_dialogue.png)：丛雨害羞表情（`08h`）+ 朝武芳乃台词，中文字体 `思源黑体 Medium` 排版锐利清晰。

---

## 四、后续衔接建议

原版素材调用链路已 100% 打通并经实机验证。现已具备进入 **阶段 4 第三步** 的条件：
- 使用完整的 `AudioManager.tjs` 替代临时验证用 `OriginalAudioPreview.tjs`（补充淡入淡出、平滑切换、暂停恢复、多 SE 池、语音完成回调与跳过）。
- 实现非阻塞 `WaitManager.tjs` 与增强型 `SceneManager.tjs` 转场（`fade_in` / `fade_out` / `crossfade` / `dissolve` / `flash` / `shake`）。
- 基于已验证的原版素材扩展 5 幕完整 Demo 与 16 项异步测试。
