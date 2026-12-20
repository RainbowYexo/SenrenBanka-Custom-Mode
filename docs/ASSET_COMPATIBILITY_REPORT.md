# 外部素材兼容性实测报告 (ASSET_COMPATIBILITY_REPORT)

> **所属阶段**：阶段 3 — 任务 2（外部素材兼容性实测）  
> **测试环境**：Steam 正版《千恋＊万花》（`Kirikiri Z 1.2.0.3` / `wuvorbis.dll` + `wuopus.dll` 已加载）  
> **测试脚本**：[gen_test_assets.py](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/gen_test_assets.py) → [asset_compat_test.tjs](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/asset_compat_test.tjs)  
> **原始证据**：[asset_compat_runtime.log](file:///d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/asset_compat_runtime.log)  
> **回滚状态**：测试结束后已通过 [disable_mod.ps1](file:///d:/Projects/Senrenbanka/disable_mod.ps1) 还原 `senrenbanka.cfu`（SHA-256 校验一致）。

---

## 一、图片格式实测矩阵（`Layer.loadImages`）

全部图片均存放于独立工作目录 `d:/Projects/Senrenbanka/SenrenBankaCustomMod/assets/` 下（**游戏目录之外**），严格区分「文件识别」「解码」「尺寸/显示」「透明通道」四个维度：

| 测试文件 | 格式与规格 | `isExistentStorage` | 实际解码 (`loadImages`) | 实测尺寸 / `hasImage` | 透明通道 (`getMaskPixel`) | 结论 |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `test_rgb.png` | PNG 24-bit RGB 256×256 | ✅ | ✅ `OK` | `256×256` / `1` | N/A | **原生支持** |
| `test_rgba.png` | PNG 32-bit RGBA 256×256 | ✅ | ✅ `OK` | `256×256` / `1` | `(10,10)=0`, `(140,10)=128`, `(10,140)=255` (`rgb`: `ff0000`, `00ff00`) | **完整支持 Alpha 透明与半透明** |
| `test_hd_1920x1080.png` | PNG 24-bit RGB 1920×1080 | ✅ | ✅ `OK` | `1920×1080` / `1` | N/A | **原生全高清背景支持** |
| `test_baseline.jpg` | JPEG Baseline 4:2:0 256×256 | ✅ | ✅ `OK` | `256×256` / `1` | 不支持 Alpha | **原生支持** |
| `test_progressive.jpg` | JPEG Progressive 4:2:0 256×256 | ✅ | ✅ `OK` | `256×256` / `1` | 不支持 Alpha | **原生支持** |
| `test_lossy.webp` | WebP Lossy 256×256 | ✅ | ❌ `Unknown graphic format` | — | — | **不支持** |
| `test_lossless_rgba.webp` | WebP Lossless RGBA 256×256 | ✅ | ❌ `Unknown graphic format` | — | — | **不支持** |
| `demo_bg.png` | Demo 背景 PNG 1920×1080 | ✅ | ✅ `OK` | `1920×1080` / `1` | N/A | **Demo 就绪** |
| `demo_chara.png` | Demo 立绘 PNG RGBA 640×960 | ✅ | ✅ `OK` | `640×960` / `1` | 角落 `(10,10)=0`（`type=2` / `ltAlpha`） | **Demo 就绪** |

> **关键区别说明**：`Storages.isExistentStorage` 对 WebP 返回 `1`（引擎能识别并定位磁盘文件），但解码器层报错 `Unknown graphic format`，证明本构建（2017 年 KiriKiriZ 1.2.0.3）**未内置 WebP 解码器**。

---

## 二、音频格式实测矩阵（`WaveSoundBuffer.open` + `play()`）

| 测试文件 | 格式与规格 | `isExistentStorage` | `open()` 解码 | 实测 `freq` | 状态流转 (`status`) | 结论 |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `test_pcm16_44k.wav` | WAV PCM 16-bit 44.1kHz Stereo | ✅ | ✅ `OK` | `44100 Hz` | `stop → play → stop` | **原生支持** |
| `test_pcm16_48k.wav` | WAV PCM 16-bit 48kHz Stereo | ✅ | ✅ `OK` | `48000 Hz` | `stop → play → stop` | **原生支持** |
| `test_pcm24_48k.wav` | WAV PCM 24-bit 48kHz Stereo | ✅ | ✅ `OK` | `48000 Hz` | `stop → play → stop` | **原生支持** |
| `test_vorbis_44k.ogg` | Ogg Vorbis 44.1kHz Stereo | ✅ | ✅ `OK` | `44100 Hz` | `stop → play → stop` | **原生支持 (`wuvorbis.dll`)** |
| `test_vorbis_48k.ogg` | Ogg Vorbis 48kHz Stereo | ✅ | ✅ `OK` | `48000 Hz` | `stop → play → stop` | **原生支持 (`wuvorbis.dll`)** |
| `test_opus_48k.opus` | Ogg Opus 48kHz Stereo | ✅ | ✅ `OK` | `48000 Hz` | `stop → play → stop` | **原生支持 (`wuopus.dll`)** |
| `test_mp3_44k.mp3` | MP3 44.1kHz Stereo | ✅ | ❌ `Unknown wave format` | — | — | **不支持** |
| `test_mp3_48k.mp3` | MP3 48kHz Stereo | ✅ | ❌ `Unknown wave format` | — | — | **不支持** |
| `demo_bgm.ogg` | Demo BGM Ogg Vorbis 48kHz | ✅ | ✅ `OK` | `48000 Hz` | `stop → play → stop` | **Demo 就绪** |
| `demo_se.wav` | Demo SE WAV PCM16 48kHz | ✅ | ✅ `OK` | `48000 Hz` | `stop → play → stop` | **Demo 就绪** |

> **实测属性备注**：在当前构建 `WaveSoundBuffer` 上，`freq` 正常返回实际采样率（`44100` / `48000`），`totalTime` / `channels` / `bitsPerSample` 在部分实现下返回 `-1`/`0`（或需依赖播放期/媒体插件查询），因此 MOD 运行时逻辑**不应强依赖 `totalTime` 判断播放结束**，而应使用 `status` 或 `onStatusChanged` 事件。
>
> **关键区别说明**：`Storages.isExistentStorage` 对 MP3 返回 `1`，但 `WaveSoundBuffer.open()` 报错 `Unknown wave format`，证明引擎未装载 MP3 解码插件。

---

## 三、采样率、编码与工程推荐规范

1. **外部路径支持确认**：KiriKiriZ 可直接通过绝对路径 `d:/Projects/Senrenbanka/SenrenBankaCustomMod/assets/...` 定位、解码并播放**游戏目录以外**的外部图片与音频，无需拷入游戏目录，也无需打包 `.xp3`。
2. **推荐素材格式**：
   - **背景 / CG**：`PNG`（推荐 `1920×1080`）或 `JPEG`（Baseline / Progressive 均可）。
   - **角色立绘 / UI / 透明贴图**：`PNG 32-bit RGBA`（已精确验证 `0` / `128` / `255` 三级 Alpha 无损保留）。
   - **BGM**：`Ogg Vorbis (.ogg)` 或 `Ogg Opus (.opus)`（优先 `48kHz`，与游戏 DirectSound 主缓冲 `48000Hz` 一致，免重采样）。
   - **SE / 语音**：`WAV PCM 16/24-bit` 或 `Ogg Vorbis (.ogg)`（`44.1kHz` 与 `48kHz` 均实测通过）。
3. **后续 Web 编辑器转码策略（阶段 6）**：
   - 用户上传 **WebP** 图片时 → 自动用 `Pillow` 转为 **PNG（保留 RGBA）**；
   - 用户上传 **MP3** 音频时 → 自动用 `FFmpeg` 转为 **48kHz Ogg Vorbis (`.ogg`)**。
4. **未测试项标记**：
   - 极超大分辨率图片（如 4K/8K）的内存上限尚未测试；
   - 文本/外部 JSON 编解码限制见 `docs/RUNTIME_API_REPORT.md` 第七节（必须带 BOM）。
