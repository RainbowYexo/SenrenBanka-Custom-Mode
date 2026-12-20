# Steam 版《千恋＊万花》(Senren＊Banka) KiriKiriZ 扩展能力分析与兼容性技术路线报告

> **报告阶段**：阶段 1（环境与引擎扩展能力分析）+ 阶段 2（兼容性报告与可执行技术路线）  
> **目标版本**：Steam 正版 Senren＊Banka（AppID `1144400`，已安装官方 18+ 补丁 `adult.xp3` / `adult2.xp3`）  
> **游戏目录**：`D:\Steam\steamapps\common\SenrenBanka`  
> **测试日期**：2026-12-20  
> **合规说明**：全部实验均未修改原版 EXE、DLL、官方 XP3 或 `SenrenBanka.cf`；未破解 Steam DRM、未绕过签名校验、未进行 DLL 劫持。

---

## 一、核心结论（Executive Summary）

本次通过**真实运行日志 + 32 位进程模块表 + 官方配置探测 + 二进制与档案静态取证**取得了决定性突破：

1. **已找到 100% 官方合法、零修改游戏目录的扩展入口（重大发现）**：  
   Steam 正版 `SenrenBanka.exe` 完整保留并执行 `%APPDATA%\YuzuSoft\SenrenBanka\senrenbanka.cfu` 中的官方 KiriKiriZ 配置项 **`startup=`** 与 **`forcelog=` / `logerror=`**。
   - **实验 3B-4b 已实测验证**：将 `senrenbanka.cfu` 中的 `startup=` 指向独立工作目录下的外部 `.tjs` 启动脚本，再在脚本内调用相对路径 `Scripts.execStorage("startup.tjs")` 链式引导原版后，**原版游戏完整启动至标题界面 `千恋＊万花`**，全部官方资源包（`data.xp3`、`patch.xp3`、`steam.xp3`、`adult.xp3`、`patch_extra.xp3`）正常挂载，`global.kag` 对象正常创建（原生分辨率 **`1920×1080`**），全程 **0 异常**、**0 文件改动**于游戏目录。
2. **前期 `patch2.xp3`、`patch/` 与 `.tpm` 全部失败的真实原因已查清**：  
   - `patch2.xp3` 和松散 `patch/` 不是因为「签名校验拦截」，而是因为**原版启动脚本与引擎仅按硬编码清单挂载 `data.xp3`、`patch.xp3`、`steam.xp3`、`adult.xp3`、`patch_extra.xp3` 与媒体包**，从未扫描 `patch2.xp3` 或松散 `patch/`。
   - `.tpm` 插件不是因为「ABI/依赖错误」，而是因为**本商业版构建彻底关闭了 `*.tpm` 自动扫描**（实验 2 在根目录、`plugin\`、`system\` 三处均未触发 `DllMain`，也未出现在 32 位模块表与 `krkr.console.log` 中）。
   - `content-data\` 优先级目录同样被商业版构建屏蔽（实验 3A 中 `Selected project directory` 仍固定为 `data.xp3>`）。
3. **关键惊喜**：通过官方 `startup=` 合法运行在引擎内部的 TJS2 代码，可直接通过 KiriKiriZ 存储系统读取明文原版脚本与数据表（如 `main/Config.tjs`、`sysscn/title.ks`、`main/custom.tjs`、`main/charlist.csv`、`main/cglist.csv`、`uipsd/bgmtitle.csv`、`main/soundlist_cn.csv`），且**可与用户自备的外部图片/音频素材无缝共存**。

---

## 二、实验证据汇总（阶段 1 实测记录）

### 2.1 运行时环境实测数据

| 项目 | 实测值 | 证据来源 |
| :--- | :--- | :--- |
| 引擎核心 | `Kirikiri Z Executable core /1.2.0.3 (Compiled on Nov 30 2017 20:15:25)` | `exp1_console_cfu.log` L21 |
| 脚本引擎 | `TJS2/2.4.28` | `exp1_console_cfu.log` L21 |
| 柚子社定制引擎 | `Revision 2096`（运行期显示 `*** Revision: 2131`） | `exp1_console_cfu.log` L97, L1429 |
| PE 架构 | `x86-32` (`machine = 0x14c`)，含 `.bind` 节区（170,240 bytes） | `exp4_static_analysis.json` |
| 主窗口分辨率 | **`1920×1080`**（`kag.scWidth=1920, kag.scHeight=1080`） | `exp3b4b_chain.txt` |
| 启动方式 | 直启 `SenrenBanka.exe` 退出码 `53`；经 `steam://rungameid/1144400` 正常启动 | 前期实测 & 实验 1–3 |
| 内嵌启动参数 | `-datapath=$(appdatapath)/YuzuSoft/SenrenBanka -vomstyle=layer -wheel=message -readencoding=Shift_JIS -debugwin=no -wsfreq=48000 -wsrecreate=yes -ghcompact=yes -bitmapallocator=separateheap -bitmapheapsize=0 -steam=yes` | `exp1_console_cfu.log` L44 |
| 参数优先级 | **更靠前项优先级更高**：`senrenbanka.cfu` > `SenrenBanka.cf` > EXE 内嵌选项 | `exp1_console_cfu.log` L43–44 |
| 数据保存路径 | `file://./c/users/yexo/appdata/roaming/yuzusoft/senrenbanka/` 及 `steam:///` | `exp1_console_cfu.log` L589–590 |

### 2.2 原版完整启动序列（来自官方 `krkr.console.log`）

依据 `diagnostics/results/exp1_console_cfu.log` 真实日志还原：

1. `Selected project directory : file://./d/steam/steamapps/common/senrenbanka/data.xp3>`
2. 加载 `startup.tjs` → 挂载 `data.xp3`（1,278 文件，重建 AutoPath，激活 48,205 项）
3. `append_init.tjs`
4. `AppConfig.tjs` → **挂载 `patch.xp3`**（94 文件）→ `hotfix.tjs` → `Config.tjs`
5. 加载 KAG / KAGEX 系统脚本（`MainWindow.tjs`、`KAGEnvironment.tjs`、`StandLayer.tjs`、`world.tjs` 等）
6. **挂载 `steam.xp3`**（4 文件）→ `steam_r18hack.tjs` → `steam.tjs`
7. `AppendSetup, append_setup_0.tjs` → **挂载 `adult.xp3`**（861 文件）→ `append_setup_0.tjs`
8. `custom.tjs` → `embFontLoader.tjs` → `Override.tjs`
9. 创建 `KAGMainWindow` → `envinit.tjs` → `UILoader.tjs` → `AfterInit.tjs`
10. `(info) Startup script ended.`
11. **挂载 `patch_extra.xp3`**（27 文件）→ 初始化 Direct3D / DirectSound → 挂载 `voice.xp3`（43,520 文件）

> **重要观察**：`patch2.xp3` 在整个启动日志中**从未出现任何读取记录**。

### 2.3 各实验明细与结果

| 实验编号 | 测试内容 | 关键结果 | 原始证据文件 |
| :--- | :--- | :--- | :--- |
| **Exp 1A** | 纯净启动采集 32 位进程加载模块 | 成功捕获 `plugin\` 下 **18/26** 个已加载官方 DLL（未在标题界面加载的 8 个：`getLangName`, `kagexopt`, `krmovie`, `lzfs`, `motionplayer_nod3d`, `psd`, `win32ole`, `yuzuex`） | `diagnostics/results/exp1_baseline_modules.txt` |
| **Exp 1B** | `senrenbanka.cfu` 添加 `forcelog`/`logerror` | **成功**，生成 67KB 官方 `krkr.console.log`，验证 `.cfu` 覆盖内嵌参数且优先级更高 | `diagnostics/results/exp1_console_cfu.log` |
| **Exp 2** | 最小 `tpm_diag.tpm`（在 `DllMain` 与 `V2Link` 写日志）同时部署到根目录、`plugin\`、`system\` | **未触发**。`exp2_tpm_diag.log` 未生成、32 位模块表无 `.tpm`、控制台日志无 `.tpm` 记录 | `diagnostics/results/exp2_modules.txt`, `exp2_console.log` |
| **Exp 3A** | 创建 `content-data\startup.tjs` | **未触发**。引擎仍输出 `Selected project directory : .../data.xp3>` | `diagnostics/results/exp3_console.log` |
| **Exp 3B** | `senrenbanka.cfu` 设置 `startup=<外部路径>` | **成功执行**。日志输出 `Loading startup script : d:/Projects/Senrenbanka/diagnostics/exp3b_startup.tjs`，成功读取 `System` 与 `Storages` API | `diagnostics/results/exp3b_cfu_startup.txt`, `exp3b_console.log` |
| **Exp 3B-2** | `startup=` 脚本内执行 `Scripts.execStorage(System.exePath + "data.xp3>startup.tjs")` | 未拉起 `kag`（`data.xp3>` 显式前缀命中了 316B 的 `startup.tjs` 异常/诱饵路径，且未完成原版 AutoPath 挂载） | `diagnostics/results/exp3b2_chain.txt`, `exp3b2_console.log` |
| **Exp 3B-3** | `startup=` 脚本内 `addAutoPath(data.xp3>)` + `Scripts.execStorage("data.xp3>system/Initialize.tjs")` | 成功执行到 `initialize.tjs(1)`，报错 `Member "debugWindowEnabled" does not exist`（因跳过原版 `startup.tjs` 前置环境初始化） | `diagnostics/results/exp3b3_chain.txt`, `exp3b3_console.log` |
| **Exp 3B-4a** | 检测 `k2compat.tjs` 与原版脚本/CSV 可读性 | **全部可读明文**：`Config.tjs`(1013行)、`title.ks`(75行)、`custom.tjs`(2965行)、`charlist.csv`(21行)、`cglist.csv`(90行)、`bgmtitle.csv`(6行)、`soundlist_cn.csv`(55行)；`Override.tjs` 与 `AfterInit.tjs` 为 `TJS2100` 字节码 | `diagnostics/results/exp3b4a_check.txt` |
| **Exp 3B-4b** | **`startup=` 脚本内执行相对路径 `Scripts.execStorage("startup.tjs")`** | **完全成功**。窗口标题 `千恋＊万花` 正常运行，完整挂载 `data.xp3`→`patch.xp3`→`steam.xp3`→`adult.xp3`→`Override.tjs`→`AfterInit.tjs`，`global.kag` 为 `Object`（`1920×1080`），`global.kag.env` 当时为 `undefined`（需阶段 3 探测实际挂载属性名） | `diagnostics/results/exp3b4b_chain.txt`, `exp3b4b_console.log` |
| **Exp 4** | 14 个 XP3 档案、26 个 DLL 与 EXE 静态分析 | 12 个官方 XP3 带 `.sig`，2 个 18+ 补丁 (`adult.xp3`, `adult2.xp3`) 无 `.sig`；所有档案均使用 `sen:`/`hnfn` 结构；`data.xp3` 中除 `startup.tjs` 外其余 1,277 条索引名为 32 位哈希且标 `0x80000000` | `diagnostics/results/exp4_static_analysis.json` |

### 2.4 静态档案清单（`exp4_static_analysis.json`）

| 档案名 | 大小 (Bytes) | `.sig` | 索引条目 | 加密标志 `0x80000000` | `hnfn` 文件名数 | 含子目录 |
| :--- | ---: | :---: | ---: | ---: | ---: | :---: |
| `data.xp3` | 1,007,286,279 | ✅ | 1,278 | 1,277 | 1,276 | ✅ |
| `patch.xp3` | 291,227,767 | ✅ | 94 | 93 | 93 | ❌ |
| `patch_extra.xp3` | 53,781,663 | ✅ | 27 | 26 | 26 | ❌ |
| `steam.xp3` | 15,108 | ✅ | 4 | 3 | 3 | ❌ |
| `adult.xp3` | 850,765,370 | ❌ | 861 | 860 | 860 | ❌ |
| `adult2.xp3` | 1,578,705,631 | ❌ | 75 | 74 | 74 | ❌ |
| `bgimage.xp3` | 303,776,952 | ✅ | 98 | 97 | 97 | ❌ |
| `fgimage.xp3` | 352,931,287 | ✅ | 1,804 | 1,803 | 1,803 | ✅ |
| `evimage.xp3` | 789,239,689 | ✅ | 447 | 446 | 446 | ✅ |
| `bgm.xp3` | 263,189,917 | ✅ | 104 | 103 | 103 | ❌ |
| `scn.xp3` | 149,277,264 | ✅ | 90 | 89 | 89 | ❌ |
| `voice.xp3` | 1,292,964,454 | ✅ | 43,520 | 43,519 | 43,519 | ❌ |
| `video.xp3` | 1,819,550,428 | ✅ | 15 | 14 | 14 | ❌ |
| `video2.xp3` | 1,760,103,913 | ✅ | 15 | 14 | 14 | ❌ |

> 特别取证：`data.xp3` 内唯一明文索引名是 `startup.tjs`（316 字节，`TJS2100\0` 字节码，含 UTF-16LE 字符串 `startup failed: corrupted execution file`），但在经引擎自身挂载的上下文中执行相对路径 `Scripts.execStorage("startup.tjs")` 可以正常拉起原版全部脚本（Exp 3B-4b）。

---

## 三、前期探测失败原因解析与三类因素归因矩阵

### 3.1 为什么之前的 XP3、TJS2 与 TPM 探测全部失败？

1. **标准增量补丁 `patch2.xp3` / 松散 `patch/` 失败**：  
   在官方 `krkr.console.log` 中可以清楚看到，游戏并非按照原版吉里吉里民间教程那样自动扫描 `patch2.xp3` 或松散 `patch/`，而是由原版 `startup.tjs` / `append_init.tjs` / `Config.tjs` 按固定列表显式加载 `patch.xp3`、`steam.xp3`、`adult.xp3`、`patch_extra.xp3`。因此 `patch2.xp3` 里无论放 `AfterInit.tjs`、`Override.tjs`、`hotfix.tjs` 还是 `append_setup_1.tjs`，都**根本没有进入搜索路径**。
2. **TPM 插件失败**：  
   前期曾猜测可能是 `V2Link` ABI、MinGW 动态依赖或目录选错导致静默失败。**实验 2 已排除了全部这些猜测**：`tpm_diag.tpm` 仅依赖 `KERNEL32.dll` + `msvcrt.dll`，在 `DllMain` 首行写日志，且同时放在根目录、`plugin\`、`system\`，但 `LoadLibrary` **根本未被调用**。同时 `SenrenBanka.exe` 静态字符串表中 `*.tpm` 引用数为 `0`（与 `.bind`/定制代码有关），证明商业版构建已关闭该自动扫描入口。
3. **`content-data\` 目录失败**：  
   虽然 `SenrenBanka.exe` 的 `.rdata` 字符串保留了开源 KiriKiriZ 的 `content-data | data.xp3 | data.exe | data`，但实验 3A 实测引擎仍直接选中 `data.xp3>`，未采用 `content-data`。
4. **实验方法缺陷（已在本轮修正）**：
   - 前期未开启 `forcelog`/`logerror`，相当于「盲测」；
   - 前期未在 `DllMain` 打日志、未采集 32 位进程模块表（64 位 PowerShell 无法直接可靠枚举 WOW64 的 32 位模块）；
   - 前期直接测试 `data.xp3>startup.tjs`（显式绝对档案路径）而非相对路径 `"startup.tjs"`；
   - 前期误假设分辨率为 `1280×720`（实测为 **`1920×1080`**），误假设 `kag.env` 必然存在（实测 `startup.tjs` 返回瞬间 `typeof kag.env == "undefined"`）。

### 3.2 三类原因严格归因表

| 现象 | 引擎机制限制 | 官方保护 / 发行定制限制 | 实验方法不正确 | 证据 |
| :--- | :---: | :---: | :---: | :--- |
| 直启 `SenrenBanka.exe` 退出码 `53` | | ✅ SteamStub / `SteamAPI_RestartAppIfNecessary` | 需经 Steam 启动 | 前期实测 & Exp 1–3 |
| `patch2.xp3` 未被加载 | ✅ KiriKiriZ 核心本身不强制自动挂载 `patch2.xp3`，需脚本 `addAutoPath` | ✅ 原版启动脚本未将 `patch2.xp3` 加入列表 | | `exp1_console_cfu.log` 全文无 `patch2` |
| 松散 `patch/` 目录未被加载 | | ✅ 原版启动脚本仅挂载 `sen:` 归档列表 | | `exp1_console_cfu.log` |
| `append_setup_1.tjs` 未执行 | | ✅ `append_init.tjs` 仅在 `adult.xp3` 等匹配时调用 `append_setup_0.tjs` | | `exp1_console_cfu.log` L289–292 |
| `*.tpm` 插件在 3 目录均未加载 | | ✅ 商业版关闭/移除了 `*.tpm` 自动扫描 | ✅ 前期未在 `DllMain` 打日志、未查模块表 | `exp2_tpm_diag.log` 未创建, `exp2_modules.txt` |
| `content-data\` 被忽略 | | ✅ 商业版工程选择固定为 `data.xp3>` | | `exp3_console.log` |
| `exp3b_startup.tjs` 中 `Storages.searchPath` 抛异常 | ✅ KiriKiriZ 2/Z 中 `Storages` 接口差异（需在阶段 3 实测确切成员） | | ✅ 未先验证 API 存在性 | `exp3b_console.log` |
| `exp3b2` 未拉起游戏窗口 | | | ✅ 使用了 `System.exePath + "data.xp3>startup.tjs"` 而非相对 `"startup.tjs"` | `exp3b2` 失败 vs `exp3b4b` 成功 |
| `exp3b3` 报 `debugWindowEnabled` 缺失 | | ✅ 原版 `Initialize.tjs` 依赖 `startup.tjs` 前置环境 | ✅ 跳过了原版 `startup.tjs` | `exp3b3_chain.txt` |
| `plugin\*.dll` 存在 `.sig` 但 `adult.xp3` 无 `.sig` | | ℹ️ 表明 `.sig` 存在于官方文件完整性/发行包中，本次未见针对 `senrenbanka.cfu` `startup=` 的阻断 | | `exp4_static_analysis.json`, `exp3b4b` |

---

## 四、不修改原版可执行文件的合法扩展方式评估

| 扩展方式 | 状态 | 实测说明 |
| :--- | :---: | :--- |
| **`%APPDATA%\YuzuSoft\SenrenBanka\senrenbanka.cfu` 中配置 `startup=` 链式引导 `"startup.tjs"`** | **`[已验证可行]`** | **推荐主入口**。100% 官方 KiriKiriZ 用户配置文件能力，零修改游戏目录任何文件，保留 Steam、18+ 补丁、`patch.xp3` 与原版 `1920×1080` `kag` 环境 |
| **`senrenbanka.cfu` 配置 `forcelog=yes` / `logerror=yes`** | **`[已验证可行]`** | 开发调试阶段可稳定输出完整 `krkr.console.log`，随时可关闭/还原 |
| **在 `startup=` 启动脚本内挂载外部目录 / 外部无加密资源** | **`[部分验证/待阶段3实测]`** | `Storages.addAutoPath` 已验证可调用（Exp 3B-3），待阶段 3 验证外部 PNG/JPEG/WebP/OGG/OPUS/WAV 的实际加载与 `WebP` 解码插件支持情况 |
| **在 `startup=` 后挂载原版 UI / 对话框 / `kag` 钩子** | **`[部分验证/待阶段3实测]`** | 已验证 `global.kag` 创建成功且 `title.ks`、`Config.tjs`、`custom.tjs`、`charlist.csv` 等为可读明文；但 `global.kag.env` 在 `startup.tjs` 返回瞬间为 `undefined`，具体对象名与 `title.ks` 挂载点需阶段 3 实测 |
| **无加密 `patch2.xp3` 自动覆盖** | **`[已验证不可行]`** | 原版启动链不扫描 `patch2.xp3`（但可在 `startup=` 脚本中主动 `Storages.addAutoPath` 挂载自己的 MOD 目录或自建 `.xp3` 包） |
| **松散 `patch/` 目录覆盖** | **`[已验证不可行]`** | 原版启动链不扫描 |
| **官方 `content-data\` 目录覆盖** | **`[已验证不可行]`** | Exp 3A 实测引擎仍选中 `data.xp3>` |
| **`*.tpm` 原生插件自动加载** | **`[已验证不可行]`** | Exp 2 实测三目录均未调用 `DllMain` / `V2Link` |
| **Steam 启动参数 `steam://run/1144400//-startup=...`** | **`[未验证]`** | 因 `senrenbanka.cfu` 已完全可行且更稳定（无需每次带参数或触发 Steam 参数弹窗），暂无需依赖 |
| **WebP 格式外部图片原生解码** | **`[未验证]`** | 日志显示内嵌 `CxImage 7.0.2 (2011)`，早期版本通常不支持 WebP，阶段 5 必须实测或由编辑器自动转码为 PNG |

---

## 五、可执行技术路线报告（供阶段 3 决策）

### 5.1 推荐主路线：基于官方 `senrenbanka.cfu` `startup=` 的无损外挂启动器架构

```
Steam (steam://rungameid/1144400)
   │  (原版 SenrenBanka.exe，100% 零修改)
   ▼
%APPDATA%\YuzuSoft\SenrenBanka\senrenbanka.cfu
   │  startup=".../SenrenCustomMod/mod_entry.tjs"  (唯一外部配置项，一键启用/还原)
   ▼
mod_entry.tjs (位于独立工作目录 / custom_mod/ 目录)
   ├─ 1. 记录原版运行环境，准备全局命名空间 global.SenrenCustomMod
   ├─ 2. 链式执行 Scripts.execStorage("startup.tjs")   ← 原版完整启动（含 Steam / patch / adult / patch_extra）
   ├─ 3. 等待标题与 kag 完全就绪后，动态注入「自定义模式」入口（菜单/快捷键/标题按钮）
   └─ 4. 挂载外部剧情目录 custom_stories/<id>/ 及外部素材，调用原版舞台与 UI 播放器
```

**该路线的核心优势**：
- **完全合规**：零 EXE 修改、零 DLL 注入/劫持、零签名/DRM 绕过、零官方 XP3 篡改。
- **零侵入可秒回滚**：游戏目录 `D:\Steam\steamapps\common\SenrenBanka` 可保持 100% 原样；卸载只需恢复 `senrenbanka.cfu`（删掉 `startup=` 一行即可）。
- **真正运行在原版框架内部**：复用原版 `1920×1080` 渲染管线、Direct3D、DirectSound、`kag` 对话框、音频缓冲、字体与已加载的 18 个官方 DLL。
- **开发调试极快**：MOD 脚本全部以独立 `.tjs` / `.json` 文件存在，改完直接重开游戏或热重载，无需反复打包 `.xp3`；还可按需开启 `forcelog=yes` 查看完整 `krkr.console.log`。
- **与官方 18+ 补丁完美共存**：已实测 `adult.xp3` 与 `patch.xp3`、`steam.xp3` 均按原顺序加载。

### 5.2 备选方案对比

| 方案 | 合规性 | 原版框架复用度 | 维护难度 | 适用场景 |
| :--- | :---: | :---: | :---: | :--- |
| **路线 A（推荐）：`senrenbanka.cfu` `startup=` 链式引导** | ✅ 完全合规 | ⭐⭐⭐⭐⭐ 100% 原版引擎内运行 | 低（纯 TJS2 外置文件） | **本项目首选方案** |
| **路线 B：Steam 官方启动选项 `-startup=...`** | ✅ 完全合规 | ⭐⭐⭐⭐⭐ 同上 | 中（每次可能需确认参数，且受 Steam 客户端影响） | 若将来游戏更新覆盖 `.cfu` 时作为备用入口 |
| **路线 C：独立开源 KiriKiriZ 引擎运行框架** | ✅ 完全合规 | ⭐⭐ 无法直接调用 Steam 版官方框架实例 | 高（需自行维护 KAGEX 兼容层） | 仅在未来某次官方更新移除 `.cfu` `startup=` 时作为兜底 |

### 5.3 各功能模块依赖接口与当前验证状态

| 需求模块 | 依赖能力 / 接口 | 当前验证状态 | 备注 |
| :--- | :--- | :---: | :--- |
| MOD 启动与注入 | `senrenbanka.cfu` `startup=` + `Scripts.execStorage("startup.tjs")` | **`[已验证可行]`** | Exp 3B-4b 实测成功 |
| 诊断日志 | `senrenbanka.cfu` `forcelog=yes` / `logerror=yes` | **`[已验证可行]`** | Exp 1B 实测成功 |
| 标题界面挂载入口 | 原版标题 UI (`sysscn/title.ks`) / `kag.menu` / 快捷键 | **`[待阶段 3 实测]`** | `title.ks` 已确认明文 75 行，需探测具体按钮层与窗口菜单对象 |
| 原版对话框与姓名栏 | `kag.fore.messages` / 原版 UI PSD (`dialog_cn.pimg`) | **`[待阶段 3 实测]`** | 需探测 `kag` 初始化完毕后的消息层结构 |
| 原版立绘 / 差分 / 舞台控制 | 原版 `world.tjs` / `KAGEnvironment` / `StandLayer` 真实挂载对象 | **`[待阶段 3 实测]`** | `startup.tjs` 返回瞬间 `kag.env` 为 `undefined`，需延时探测 |
| 外部图片（PNG / JPEG） | KiriKiriZ `Layer.loadImages` 加载外部本地文件 | **`[待阶段 3 实测]`** | 引擎内建 CxImage 7.0.2，预计 PNG/JPEG 原生支持 |
| 外部图片（WebP） | WebP 解码器支持 | **`[未验证 — 存疑]`** | 2017 年构建 + CxImage 7.0.2 可能不支持 WebP；建议编辑器自动转 PNG 作为兼容策略 |
| 外部音频（OGG / OPUS / WAV） | `wuvorbis.dll` / `wuopus.dll` / 原生 WAV | **`[待阶段 3 实测]`** | Exp 1A 已确认 `wuvorbis.dll` 与 `wuopus.dll` 均已加载 |
| 本地目录扫描（`custom_stories/`） | TJS `Storages` / `dirutil.tjs` / 外部 `index.json` 索引 | **`[待阶段 3 实测]`** | 即使引擎无原生列目录接口，也可由 Web 编辑器同步生成 `index.json` 彻底解耦 |
| 原版加密资源直接读取 | **不作默认假设** | **`[受限/按原则隔离]`** | 遵照开发原则，MOD 架构不得依赖破解或离线提取官方加密资源；优先支持外部自定义素材与运行时合法公开接口 |
| 独立自定义存档/读档 | JSON 存档写入 `custom_stories/<id>/.saves/` | **`[待阶段 4 实现]`** | 与 Steam 云存档 `savedata/` 完全隔离 |
| Web 可视化剧情编辑器 | Python 3.12 标准库 HTTP 服务 + 现代 Web UI | **`[完全可行]`** | 本机已安装 Python 3.12.5 与 Node v24.18.0 |

### 5.4 目录回滚核验结果

已运行 `python d:\Projects\Senrenbanka\diagnostics\baseline_check.py --verify`（记录于 `diagnostics/results/rollback_verify.json`）：
- `senrenbanka.cfu`：**SHA-256 100% 匹配备份**（`cfu_sha256_match: true`）。
- 游戏目录所有文件（85 项基线）：**0 新增、0 删除、0 文件内容修改**。
- 唯一差异项为 `plugin` 文件夹本身的目录 `mtime_ns` 变动（因实验 2 曾临时放入并删除 `diag_plugin.tpm` 所致）。

---

## 六、阶段 3 建议动作（待用户确认后启动）

1. **阶段 3.1（运行时 API 全面测绘）**：通过已验证的 `senrenbanka.cfu` `startup=` 链式启动脚本，在 `kag` 完全进入标题界面后（延时/触发器）导出真实对象拓扑：`global.kag` 成员、实际环境对象名（如 `kag.world` / `global.world` / `global.env`）、`kag.tagHandlers`、`sysscn/title.ks` 全文、以及 `main/envinit.tjs` / `main/charlist.csv` / `main/cglist.csv` / `main/soundlist_cn.csv` 等接口结构。
2. **阶段 3.2（最小可行加载器原型）**：在独立目录 `d:\Projects\Senrenbanka\mod\` 编写 `mod_entry.tjs`、`install_mod.ps1`（仅在 `senrenbanka.cfu` 中安全写入/更新 `startup=`，自动备份原配置）与 `uninstall_mod.ps1`（一键还原），验证游戏标题界面挂载「自定义模式」入口按钮与 `F9` 快捷键。
3. **阶段 3.3（外部素材兼容性实测）**：实测 PNG / JPEG / WebP 与 OGG / OPUS / WAV 在原版引擎内的直接加载表现，确定是否需要编辑器侧自动转码（例如 WebP → PNG）。
4. **确认点**：是否同意按 **路线 A（`senrenbanka.cfu` `startup=` 无损链式引导）** 进入阶段 3？同时请确认对原版素材的调用策略（完全以外部素材为主，还是在运行时合法接口范围内兼容调用）。
