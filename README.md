# SenrenBanka Custom Mode

在 Steam 正版《千恋＊万花》（AppID `1144400`）运行环境中运行的自定义剧情 MOD 系统。原版游戏目录保持**完全只读、零修改**，运行时直接复用原版已挂载的立绘差分、背景/CG、BGM/SE/语音、对话框与字体资源。

## 环境要求

- Steam 正版《千恋＊万花》（`D:\Steam\steamapps\common\SenrenBanka`）
- 引擎：`Kirikiri Z 1.2.0.3` / `TJS2/2.4.28` / `x86-32` / `1920×1080`
- Windows PowerShell 5.1（用于启用/还原脚本）
- Python 3（仅开发/测试辅助脚本需要）

## 快速启用与启动

1. **启用 MOD**（仅修改 `%APPDATA%\YuzuSoft\SenrenBanka\senrenbanka.cfu` 的 `startup=` 项，首次会自动备份原始配置）：
   ```powershell
   .\enable_mod.ps1
   ```
   如需开启官方调试控制台日志：
   ```powershell
   .\enable_mod.ps1 -DebugLog
   ```
2. **通过 Steam 启动游戏**（或运行 `Start-Process "steam://rungameid/1144400"`）。
3. 进入原版标题界面后，按 **`F9`** 或点击右上角 **「自定义模式 (F9)」** 按钮即可进入自定义剧情 Demo。

### 常用快捷键

- `左键` / `Space` / `Enter`：推进对话 / 快速补全 / 确认选项
- `↑` / `↓`：切换分支选项（自动跳过锁定项）
- `P`：暂停 / 恢复
- `H`：隐藏 / 显示对话框 UI
- `ESC` / `右键`：关闭当前面板或退出自定义模式并返回原版标题界面

## Web 可视化剧情编辑器（阶段 5-4，v0.5.4）

```powershell
python editor/server/server.py --port 18450
```

在浏览器打开 `http://127.0.0.1:18450/`。支持 16 类指令可视化节点画布、SVG 贝塞尔分支连线、撤销/重做、**三栏原版素材工作室**、**16:9 Web 实时模拟预览与调试器（变量监视、执行轨迹、断点、单步/回退、错误定位）** 以及 **受控 Steam 实机测试运行器**（独立临时副本，自动清理并还原配置）。

如需在浏览器内启用原版 XP3 立绘/背景/CG 实时透明预览与 BGM/SE/Voice 试听，可用 Steam 预览桥接启动游戏：
```powershell
.\enable_mod.ps1 -StartupScript "D:\Projects\Senrenbanka\SenrenBankaCustomMod\diagnostics\run_preview_bridge.tjs"
```

编辑器严格保持双文件分离：`story.json`（纯运行时 UTF-8 BOM）与 `story.editor.json`（画布布局与断点元数据），绝不复制或重打包任何官方素材。详见 [`editor/README.md`](./editor/README.md)、[`docs/NODE_EDITOR_ARCHITECTURE.md`](./docs/NODE_EDITOR_ARCHITECTURE.md)、[`docs/ASSET_BROWSER_ARCHITECTURE.md`](./docs/ASSET_BROWSER_ARCHITECTURE.md) 与 [`docs/PREVIEW_DEBUGGER_ARCHITECTURE.md`](./docs/PREVIEW_DEBUGGER_ARCHITECTURE.md)。

## 禁用与还原

执行还原脚本，恢复原始 `senrenbanka.cfu` 并自动校验 SHA-256：

```powershell
.\disable_mod.ps1
```

## 目录结构

- `SenrenBankaCustomMod/bootstrap/`：引导脚本（`startup.tjs`、`compatibility.tjs`、`loader.tjs`）
- `SenrenBankaCustomMod/engine/`：核心引擎模块（剧情、变量、异步等待、音频、渲染、原版素材/UI 适配、选项、独立存档）
- `SenrenBankaCustomMod/scripts/main.tjs`：自定义剧情模式主入口
- `SenrenBankaCustomMod/stories/`：`manifest.json` 与原创剧情包（当前正式 Demo：`demo/story.json`）
- `SenrenBankaCustomMod/assets/`：原版虚拟索引 `original_asset_catalog.json` 及隔离目录
- `SenrenBankaCustomMod/saves/`：MOD 独立存档目录（与原版存档完全隔离）
- `SenrenBankaCustomMod/config/`：`mod.json` 与配置备份
- `SenrenBankaCustomMod/diagnostics/`：测试脚本、日志与截图
- `docs/`：各阶段技术报告与 `STORY_SCHEMA.md`
- `PROJECT_HANDOFF.md` / `CHANGELOG.md`：项目交接状态与变更记录

## 开发与编码规范

- 所有 `.tjs` 脚本必须保存为 **UTF-16LE with BOM**。
- 所有供引擎读取的 `.json` 文件必须保存为 **UTF-8 with BOM**。
- 推荐外部素材格式：图片 `PNG` / `JPEG`（不支持 `WebP`），音频 `OGG` / `OPUS` / `WAV`（不支持 `MP3`）。
- 严禁修改 `D:\Steam\steamapps\common\SenrenBanka\` 内任何文件，严禁提取或重打包官方资源。
- 详细架构、API 与运行时约束请参阅 [`PROJECT_HANDOFF.md`](./PROJECT_HANDOFF.md) 和 [`docs/STORY_SCHEMA.md`](./docs/STORY_SCHEMA.md)。
