# 阶段 5-3 报告：原版素材浏览器与剧情节点素材绑定系统 (`v0.5.3`)

- **完成日期**：2026-12-20
- **当前版本**：`0.5.3`（由阶段 5-2 `0.5.2` / 提交 `bfdaf83` 升级）
- **目标游戏**：Steam 正版《千恋＊万花》（AppID `1144400`，目录保持只读、零修改）
- **架构设计**：[`ASSET_BROWSER_ARCHITECTURE.md`](./ASSET_BROWSER_ARCHITECTURE.md)

---

## 1. 本阶段核心交付

| 模块 / 文件 | 说明 |
| --- | --- |
| [`docs/ASSET_BROWSER_ARCHITECTURE.md`](./ASSET_BROWSER_ARCHITECTURE.md) | 623 条原版数据库实测审计、四级角色浏览结构、受控 KiriKiriZ 预览桥接、收藏数据隔离与节点绑定规则 |
| [`SenrenBankaCustomMod/engine/AssetPreviewBridge.tjs`](../SenrenBankaCustomMod/engine/AssetPreviewBridge.tjs) | 进程内受控预览桥接（复用 `OriginalAssetAdapter.tjs` 与独立 `WaveSoundBuffer(null)`），支持立绘合成/背景/CG 渲染与 BGM/SE/Voice 试听、暂停/恢复/停止/音量/进度 |
| [`SenrenBankaCustomMod/diagnostics/run_preview_bridge.tjs`](../SenrenBankaCustomMod/diagnostics/run_preview_bridge.tjs) | 轻量级 Steam 预览桥接启动脚本（仅监听 `%TEMP%\SenrenBankaEditorPreview\`） |
| [`editor/server/preview_bridge.py`](../editor/server/preview_bridge.py) | 临时 IPC 桥接、32-bit BGRA BMP 原生 **RGBA 透明解码**、纯内存 PNG 帧缓存（立即删除临时 BMP）、重试防抖心跳与 `metadata_only` **HTTP `422` 硬拦截** |
| [`editor/server/asset_api.py`](../editor/server/asset_api.py) & [`server.py`](../editor/server/server.py) | 升级至 `0.5.3`；新增分页/筛选/排序、中/日/ID 别名检索、15 名角色四级关联详情、全局与按剧情隔离收藏/最近使用（`editor/data/user_preferences.json`，已 gitignore）、自定义素材安全流 |
| [`editor/frontend/js/graph_model.js`](../editor/frontend/js/graph_model.js) & `store.js` & `api.js` | 新增 `canBindAssetToNode` / `bindAssetToNode` / `createBoundNodeFromAsset`（严格遵循 `STORY_SCHEMA.md` 并接入撤销/重做栈；导出剥离全部临时预览字段） |
| [`editor/frontend/components/asset_browser.js`](../editor/frontend/components/asset_browser.js)（及 `js/asset_browser.js` 重导出） | 左侧停靠快选栏（分页 + 收藏星标 + 桥接状态）+ 全三栏素材工作室模态框（分类/筛选、15 角色四级关联、真实透明底/Alpha 检查/缩放/差分切换图像预览、音频试听播放器） |
| `editor/frontend/components/{node_workspace,property_panel,toolbar}.js` & `editor.css` & `app.js` | 画布卡片与空白区 HTML5 拖拽绑定（绿/红兼容提示）、属性面板「从素材库选择」与 `dress`/`expression` 数据提示、顶栏 `素材库` 入口 |

---

## 2. 22 项测试核验结果

| # | 测试项 | 验证方式 | 结果 |
| --- | --- | --- | --- |
| 1 | 加载 623 条原版素材记录 | `test_stage5_step3.py` + 浏览器 | **PASS**（623 条，7 类分布一致） |
| 2 | 按素材类型筛选 | API + 浏览器 | **PASS**（SE 388 分 13 页） |
| 3 | 按角色筛选 | API + 浏览器 | **PASS**（15 名数据库角色） |
| 4 | 中文关键词搜索（如 `朝武芳乃`） | `test_stage5_step3.py` | **PASS** |
| 5 | 日文关键词搜索（如 `ムラサメ`、`刀`） | `test_stage5_step3.py` + 浏览器 | **PASS** |
| 6 | 资源 ID 搜索（如 `bg_059`、`ev101a`） | `test_stage5_step3.py` + 浏览器 | **PASS** |
| 7 | 验证等级筛选 | `test_stage5_step3.py` | **PASS**（`render_verified: 29`） |
| 8 | 芳乃立绘预览 | Steam 桥接 + 浏览器 | **PASS**（`743×1273`，真实 RGBA **54% 透明**） |
| 9 | 丛雨立绘预览 | Steam 桥接 + 浏览器 | **PASS**（`622×1137`，真实 RGBA **59% 透明**） |
| 10 | 表情差分切换（`01` → `08h`） | Steam 桥接 + 浏览器 | **PASS**（新帧实时渲染返回） |
| 11 | 原版背景预览（`神社_境内B.png`） | Steam 桥接 + 浏览器 | **PASS**（`1280×720` / 原始 `2220×1280`） |
| 12 | 原版 CG 预览（`ev101a.pimg`, `Aa`） | Steam 桥接 + 浏览器 | **PASS**（`1280×720` / 原始 `1920×1080`） |
| 13 | BGM 试听（`BGM01.opus`） | Steam 桥接 + 浏览器 | **PASS**（`03:33` 播放/暂停/停止） |
| 14 | SE 试听（`sound/★刀／抜く.ogg`） | Steam 桥接 + 浏览器 | **PASS**（`00:01` 播放/停止） |
| 15 | 角色语音试听（`yos001_001.ogg`） | Steam 桥接 + 浏览器 | **PASS**（`00:03` 播放/停止） |
| 16 | 收藏与取消收藏 | `test_stage5_step3.py` + 浏览器 | **PASS**（`editor/data/` 持久化隔离） |
| 17 | 最近使用记录 | `test_stage5_step3.py` + 浏览器 | **PASS**（重刷页面后保留） |
| 18 | `character` 节点绑定与素材库跳转 | `test_asset_binding.mjs` + 浏览器 | **PASS** |
| 19 | `background` 节点绑定（`街_甘味処A.png`） | `test_asset_binding.mjs` + 浏览器 | **PASS** |
| 20 | `audio`/`sound`/`voice`/`say` 节点绑定 | `test_asset_binding.mjs` | **PASS**（含不兼容类型拦截） |
| 21 | 保存并重新打开项目（UTF-8 BOM） | 浏览器 18 步实测 | **PASS**（节点 `#2`、收藏、最近均保留，0 控制台错误） |
| 22 | Steam 正版游戏验证已绑定资源 | `stage5_step3_steam_verify.log` | **PASS=7 FAIL=0** |

> **诚实记录不可预览项**：581 条 `metadata_only` 原版素材在服务端被严格拦截（**HTTP `422` `METADATA_ONLY_PREVIEW_BLOCKED`**），浏览器界面明确显示「禁止预览 (metadata_only)」且不渲染任何 `<img>`；其余 42 条已验证素材仅在 KiriKiriZ 预览桥接在线时启用实时预览。

---

## 3. 测试日志与实机截图

- 自动化综合测试日志：[`editor/tests/stage5_step3_test.log`](../editor/tests/stage5_step3_test.log)（`test_asset_binding.mjs` **4/4** + `test_node_editor_model.mjs` **13/13** + `test_stage5_step3.py` **8/8** + `test_stage5_step2.py` **4/4** + `test_stage5_step1.py` **10/10** = **39/39 PASS**）
- Steam 实机绑定验证日志：[`stage5_step3_steam_verify.log`](../SenrenBankaCustomMod/diagnostics/stage5_step3_steam_verify.log)（**PASS=7 FAIL=0**，`alloc=5 free=5 active=0`）
- Steam 回归测试日志：[`engine_regression_test.log`](../SenrenBankaCustomMod/diagnostics/engine_regression_test.log)（**PASS=24 FAIL=0**）、[`stage4_step4_integration.log`](../SenrenBankaCustomMod/diagnostics/stage4_step4_integration.log)（**PASS=19 FAIL=0**）
- 真实浏览器截图：
  - 朝武芳乃真实透明立绘预览（54% Alpha）：[`editor_stage5_3_yoshino_preview.png`](../editor/tests/shots_step3/editor_stage5_3_yoshino_preview.png)
  - 原版事件 CG `ev101a.pimg` 实时预览：[`editor_stage5_3_cg_preview.png`](../editor/tests/shots_step3/editor_stage5_3_cg_preview.png)
  - 绑定保存刷新后状态（`街_甘味処A.png`、`收藏(1)`、`最近(9)`、0 控制台错误）：[`editor_stage5_3_bound_reload.png`](../editor/tests/shots_step3/editor_stage5_3_bound_reload.png)

---

## 4. 关键技术修复记录

1. **真实 32-bit RGBA 透明通道解码**：实测 KiriKiriZ `saveLayerImage(..., "bmp32")` 输出原始 32 位 BGRA BMP，但 Pillow 默认 BMP 读取会忽略 Alpha。已在 `preview_bridge.py` 新增 `_decode_bmp32_rgba()`，直接提取真 Alpha 通道生成内存 PNG。
2. **心跳切换防抖**：在 `preview_bridge.py` 中对 `bridge_status.json` 增加短暂重试（4×30ms），在 `AssetPreviewBridge.tjs` 中优化 `copyFile` 覆盖并放宽轮询间隔，消除偶发 `BRIDGE_OFFLINE` 闪断。
3. **`audio_stop` 状态复位**：暂停后再停止时重置 `buf.paused = false`，确保正确返回 `"stopped"` 而非 `"paused"`。
4. **三栏工作室窄视口自适应**：优化 `.studio-body` 响应式列宽与右侧信息栏换行，避免徽章和 Alpha 文案贴边。

---

## 5. 原版保护与清理核验

- 临时测试副本 `demo_s5_3_test`、`test_s5_3_bound_steam.tjs`、`preview_ipc_dir.txt` 及 `%TEMP%\SenrenBankaEditorPreview\` 已全部清理。
- 正式 `SenrenBankaCustomMod/stories/demo/story.json` 保留 **UTF-8 BOM** 且未被修改（`13985` 字节）。
- `D:\Steam\steamapps\common\SenrenBanka` 核对 `baseline_files.json`：**85/85 文件全部存在且大小零差异**，无 `SenrenBanka.exe` 或编辑器服务进程残留。
- 未提取、未复制、未重打包任何官方 XP3 资源到仓库或 `editor/`。

---

## 6. 下一阶段（5-4）

- **阶段 5-4**：Web 静态画面预览、剧情逻辑模拟运行器与变量调试器（区分 Web 静态预览与 Steam 游戏真实运行预览）。
