// LetsGal Studio Settings Workspace (Display/Theme, Project Info, Shortcuts, Environment)
import { getNodeLabels } from "../js/graph_model.js";
import { esc } from "../js/utils.js";

const PALETTES = [
  { id: "white_album", name: "白学家", light: "#f7f8fa", dark: "#15191f", accent: "#10b981" },
  { id: "saya", name: "砂耶之歌", light: "#f9f5ee", dark: "#1a1512", accent: "#d97736" },
  { id: "blue_archive", name: "雾蓝档案", light: "#f4f7fb", dark: "#131926", accent: "#38bdf8" },
  { id: "sakura", name: "樱色恋歌", light: "#fcf6f8", dark: "#1c151a", accent: "#e8799a" },
  { id: "twilight", name: "暮色绘恋", light: "#f7f5fa", dark: "#191620", accent: "#e5b869" },
];

export function mountSettingsWorkspace(rootEl, store, actions) {
  let healthInfo = null;
  let modBusy = false;

  async function ensureHealth() {
    if (healthInfo) return;
    try {
      const res = await fetch("/api/health");
      healthInfo = await res.json();
      if (store.state.activeModule === "settings") render();
    } catch {}
  }

  function render() {
    const st = store.state;
    const sv = st.settingsSubView || "display";
    const prefs = st.uiPrefs || {};

    const nav = [
      { id: "display", label: "画面与主题", icon: "🖥" },
      { id: "engine", label: "引擎与 MOD", icon: "🔌" },
      { id: "project", label: "项目设置", icon: "📄" },
      { id: "shortcuts", label: "快捷键", icon: "⌘" },
      { id: "about", label: "关于与环境", icon: "ℹ" },
    ];

    let bodyHtml = "";
    if (sv === "display") {
      bodyHtml = `
        <h2 style="margin:0 0 14px;">画面与主题</h2>
        <div class="st-sec-title">工作区布局</div>
        <div class="st-card">
          <div class="st-row">
            <div>
              <div class="st-row-label">布局模式</div>
              <div class="st-row-desc">高级模式将属性检查器停靠在最右侧；基础模式将其合并至实时预览下方。</div>
            </div>
            <div class="lg-seg">
              <button data-set-layout="advanced" class="${prefs.layoutMode !== "basic" ? "active" : ""}">高级模式</button>
              <button data-set-layout="basic" class="${prefs.layoutMode === "basic" ? "active" : ""}">基础模式</button>
            </div>
          </div>
          <div class="st-row">
            <div>
              <div class="st-row-label">剧本块样式</div>
              <div class="st-row-desc">选择经典的圆角卡片排布或清爽的平铺文档排布。</div>
            </div>
            <div class="lg-seg">
              <button data-set-card="card" class="${prefs.cardStyle !== "flat" ? "active" : ""}">卡片样式</button>
              <button data-set-card="flat" class="${prefs.cardStyle === "flat" ? "active" : ""}">平铺样式</button>
            </div>
          </div>
          <div class="st-row">
            <div>
              <div class="st-row-label">界面缩放</div>
              <div class="st-row-desc">当前缩放：${prefs.uiScale || 100}%（仅影响本机浏览器）。</div>
            </div>
            <input id="st-ui-scale" type="range" min="85" max="125" step="5" value="${prefs.uiScale || 100}" style="width:160px;accent-color:var(--accent);" />
          </div>
        </div>

        <div class="st-sec-title">主题外观</div>
        <div class="st-card">
          <div class="st-row">
            <div>
              <div class="st-row-label">明暗模式</div>
              <div class="st-row-desc">切换浅色、深色或跟随操作系统。</div>
            </div>
            <div class="lg-seg">
              <button data-set-theme="light" class="${prefs.themeMode === "light" ? "active" : ""}">浅色</button>
              <button data-set-theme="dark" class="${prefs.themeMode === "dark" || !prefs.themeMode ? "active" : ""}">深色</button>
              <button data-set-theme="system" class="${prefs.themeMode === "system" ? "active" : ""}">跟随系统</button>
            </div>
          </div>
          <div style="padding-top:10px;">
            <div class="st-row-label">界面配色</div>
            <div class="st-row-desc">所有偏好仅保存于本机 localStorage，绝不污染 story.json。</div>
            <div class="st-palette-grid">
              ${PALETTES.map((p) => `
                <button class="st-palette-card ${prefs.palette === p.id ? "active" : ""}" data-set-pal="${p.id}">
                  <div class="st-pal-preview">
                    <div style="background:${p.light};display:flex;align-items:center;justify-content:center;">
                      <span style="width:14px;height:6px;border-radius:3px;background:${p.accent};"></span>
                    </div>
                    <div style="background:${p.dark};display:flex;align-items:center;justify-content:center;">
                      <span style="width:14px;height:6px;border-radius:3px;background:${p.accent};"></span>
                    </div>
                  </div>
                  <div style="display:flex;justify-content:space-between;align-items:center;font-size:12px;color:var(--text);">
                    <span>${esc(p.name)}</span>
                    <span style="width:8px;height:8px;border-radius:50%;background:${p.accent};"></span>
                  </div>
                </button>
              `).join("")}
            </div>
          </div>
        </div>
      `;
    } else if (sv === "engine") {
      const bridgeAllowed = prefs.bridgeEnabled !== false;
      const autoLaunch = prefs.bridgeAutoLaunch !== false;
      const bs = st.previewBridge || {};
      const ms = st.modStatus || {};
      const off = st.officialStatus || {};
      const bridgeStateLabel = !bridgeAllowed
        ? "已关闭（模拟预览）"
        : bs.online
          ? (bs.mode === "embedded" ? "已连接（后台运行中游戏）" : "已连接（后台渲染引擎）")
          : bs.state === "starting"
            ? "正在启动后台引擎..."
            : bs.state === "game_running_no_bridge"
              ? "后台游戏未加载 MOD 桥接"
              : bs.state === "waiting_game"
                ? "等待后台游戏自动连接"
                : "离线（模拟占位）";
      const modModeLabel = ms.mode === "normal"
        ? "已启用（normal · bootstrap/startup.tjs）"
        : ms.mode === "bridge"
          ? "临时桥接引导中（bridge）"
          : ms.mode === "custom"
            ? `自定义引导（${ms.startupTarget || "custom"}）`
            : "已禁用（原版纯净状态）";
      bodyHtml = `
        <h2 style="margin:0 0 14px;">引擎与 MOD</h2>

        <div class="st-sec-title">KiriKiriZ 实机渲染桥接</div>
        <div class="st-card">
          <div class="st-row">
            <div>
              <div class="st-row-label">启用实机渲染桥接</div>
              <div class="st-row-desc">开启后，只要《千恋＊万花》在后台运行即自动连接并渲染真实游戏画面（关闭时不会杀掉正在运行的游戏）。</div>
            </div>
            <label class="lg-switch" title="开关实机渲染桥接">
              <input id="st-bridge-toggle" type="checkbox" ${bridgeAllowed ? "checked" : ""} />
              <span class="lg-switch-slider"></span>
            </label>
          </div>
          <div class="st-row">
            <div>
              <div class="st-row-label">后台未运行时自动拉起引擎</div>
              <div class="st-row-desc">打开编辑器时若游戏未运行，是否自动通过 Steam 拉起离屏静音渲染引擎。关闭后仅在游戏已在后台运行时自动连接。</div>
            </div>
            <label class="lg-switch" title="开关自动拉起渲染引擎">
              <input id="st-bridge-autolaunch" type="checkbox" ${autoLaunch ? "checked" : ""} ${bridgeAllowed ? "" : "disabled"} />
              <span class="lg-switch-slider"></span>
            </label>
          </div>
          <div class="st-row">
            <div>
              <div class="st-row-label">当前连接状态</div>
              <div class="st-row-desc" style="display:flex;align-items:center;gap:6px;margin-top:3px;">
                <span class="lg-sb-dot ${bridgeAllowed && bs.online ? "ok" : (bs.state === "starting" || bs.gameRunning) ? "warn" : "off"}"></span>
                <span>${esc(bridgeStateLabel)}</span>
                ${bs.engineVersion ? `<span class="badge badge-muted">KiriKiriZ ${esc(bs.engineVersion)}</span>` : ""}
              </div>
              ${(!bridgeAllowed || !bs.online) && bs.reason ? `<div class="st-row-desc" style="margin-top:4px;color:var(--text-dim);">${esc(bs.reason)}</div>` : ""}
            </div>
            <div style="display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end;">
              <button id="st-bridge-detect" class="btn btn-sm" ${bridgeAllowed ? "" : "disabled"}>检测并连接</button>
              <button id="st-bridge-launch" class="btn btn-sm btn-primary" ${bridgeAllowed && !bs.online ? "" : "disabled"}>启动后台引擎</button>
              <button id="st-bridge-disconnect" class="btn btn-sm" ${bs.online ? "" : "disabled"}>断开连接</button>
            </div>
          </div>
          <div class="st-row">
            <div>
              <div class="st-row-label">官方素材自动引入</div>
              <div class="st-row-desc">${off.synced ? `已校验 ${off.verifiedPathCount} 条虚拟路径、${off.characterCount} 名官方角色（${esc(off.syncedAt || "")}）` : "尚未完成同步（连接桥接后自动同步）"}</div>
            </div>
            <button id="st-official-resync" class="btn btn-sm" ${bs.online ? "" : "disabled"}>重新同步官方素材</button>
          </div>
        </div>

        <div class="st-sec-title">《千恋＊万花》MOD 启用 / 禁用</div>
        <div class="st-card">
          <div class="st-row">
            <div>
              <div class="st-row-label">启用自定义剧情 MOD</div>
              <div class="st-row-desc">安全切换官方配置 <code>senrenbanka.cfu</code> 的 <code>startup=</code> 引导（等价于运行 <code>enable_mod.ps1</code> / <code>disable_mod.ps1</code>，禁用时自动还原原始备份并校验 SHA-256）。</div>
            </div>
            <label class="lg-switch" title="启用或禁用 MOD">
              <input id="st-mod-toggle" type="checkbox" ${ms.enabled ? "checked" : ""} ${(ms.cfuExists && !modBusy) ? "" : "disabled"} />
              <span class="lg-switch-slider"></span>
            </label>
          </div>
          <div class="st-row">
            <div>
              <div class="st-row-label">配置状态</div>
              <div class="st-row-desc" style="display:flex;align-items:center;gap:6px;margin-top:3px;flex-wrap:wrap;">
                <span class="badge ${ms.enabled ? "badge-ok" : "badge-muted"}">${esc(modModeLabel)}</span>
                <span class="badge ${ms.gameRunning ? "badge-ok" : "badge-muted"}">${ms.gameRunning ? "游戏进程运行中" : "游戏未运行"}</span>
                <span class="badge ${ms.backupExists ? "badge-ok" : "badge-warn"}">${ms.backupExists ? "原始 .orig 备份就绪" : "尚无 .orig 备份"}</span>
              </div>
              <div class="st-row-desc" style="margin-top:4px;font-family:var(--font-mono);font-size:10.5px;word-break:break-all;">${esc(ms.cfuPath || "未探测到 senrenbanka.cfu")}</div>
            </div>
            <button id="st-mod-refresh" class="btn btn-sm">刷新状态</button>
          </div>
          ${ms.gameRunning ? `<div class="st-row-desc" style="padding:8px 0 2px;color:var(--warn);">提示：启用或禁用 MOD 更改的是启动配置，需重启游戏后生效；如启用状态下重启游戏，编辑器将自动无感连接。</div>` : ""}
        </div>
      `;
    } else if (sv === "project") {
      const s = st.story;
      const { labels } = getNodeLabels(s);
      bodyHtml = s ? `
        <h2 style="margin:0 0 14px;">项目设置</h2>
        <div class="st-card">
          <div class="form-row"><label>剧情 ID（只读）</label><input type="text" value="${esc(s.id)}" disabled /></div>
          <div class="form-row"><label>作品标题 (title)</label><input id="st-proj-title" type="text" value="${esc(s.title || "")}" /></div>
          <div class="form-row-2">
            <div class="form-row"><label>作者 (author)</label><input id="st-proj-author" type="text" value="${esc(s.author || "")}" /></div>
            <div class="form-row"><label>版本 (version)</label><input id="st-proj-ver" type="text" value="${esc(s.version || "")}" /></div>
          </div>
          <div class="form-row">
            <label>入口标签 (startLabel)</label>
            <select id="st-proj-start">
              <option value="">(从第 1 块开始)</option>
              ${labels.map((l) => `<option value="${esc(l.label)}" ${s.startLabel === l.label ? "selected" : ""}>*${esc(l.label)} (#${l.index + 1})</option>`).join("")}
            </select>
          </div>
          <button id="st-proj-save" class="btn btn-primary" style="margin-top:6px;">应用项目元信息</button>
        </div>
        <div class="st-sec-title" style="color:var(--err);">危险操作</div>
        <div class="st-card">
          <div class="st-row">
            <div>
              <div class="st-row-label">删除当前剧情项目</div>
              <div class="st-row-desc">${s.id === "demo"
                ? "内置演示剧本 demo 受保护，不可删除。"
                : `永久删除 stories/${esc(s.id)}/ 目录并从 manifest.json 注销，操作不可恢复。`}</div>
            </div>
            <button id="st-proj-delete" class="btn btn-sm btn-danger" ${s.id === "demo" ? "disabled" : ""}>🗑 删除剧本</button>
          </div>
        </div>
      ` : `<div class="empty-hint">未打开剧情项目</div>`;
    } else if (sv === "shortcuts") {
      const rows = [
        ["Ctrl + S", "保存当前剧情（UTF-8 BOM 原子校验）"],
        ["Ctrl + K", "打开全局快速搜索"],
        ["Ctrl + Z / Ctrl + Y", "撤销 / 重做（含布局与文本编辑）"],
        ["F5", "从头启动调试工作台"],
        ["Enter（对白行内）", "插入同角色连续对白"],
        ["Tab（对白/旁白行内）", "唤出多列指令与角色表情菜单"],
        ["Ctrl + D（蓝图视图）", "复制选中节点"],
        ["Delete（蓝图视图）", "删除选中节点或分支连线"],
        ["Escape", "关闭当前弹出菜单或搜索框"],
      ];
      bodyHtml = `
        <h2 style="margin:0 0 14px;">快捷键</h2>
        <div class="st-card" style="padding:0;overflow:hidden;">
          <table class="data-table">
            <thead><tr><th style="width:200px;">按键</th><th>功能</th></tr></thead>
            <tbody>${rows.map(([k, d]) => `<tr><td style="font-family:var(--font-mono);color:var(--accent);">${esc(k)}</td><td>${esc(d)}</td></tr>`).join("")}</tbody>
          </table>
        </div>
      `;
    } else {
      ensureHealth();
      bodyHtml = `
        <h2 style="margin:0 0 14px;">关于与环境</h2>
        <div class="st-card">
          <div style="font-size:15px;font-weight:700;margin-bottom:4px;">SenrenBanka Studio · Web 可视化剧情编辑器</div>
          <div style="color:var(--text-muted);font-size:12px;margin-bottom:10px;">适配 Steam 正版《千恋＊万花》(Kirikiri Z 1.2.0.3 / TJS2 2.4.28) · 双文件隔离 · 零官方素材提取</div>
          <table class="data-table">
            <tbody>
              <tr><td style="width:160px;color:var(--text-muted);">服务版本</td><td style="font-family:var(--font-mono);">${esc(healthInfo?.version || "0.7.0")}</td></tr>
              <tr><td style="color:var(--text-muted);">工作区目录</td><td style="font-family:var(--font-mono);word-break:break-all;">${esc(healthInfo?.workspaceRoot || "--")}</td></tr>
              <tr><td style="color:var(--text-muted);">Steam 游戏目录（只读）</td><td style="font-family:var(--font-mono);word-break:break-all;">${esc(healthInfo?.steamGameDir || "未探测到")}</td></tr>
              <tr><td style="color:var(--text-muted);">临时预览 IPC</td><td style="font-family:var(--font-mono);word-break:break-all;">${esc(healthInfo?.ipcDir || "--")}</td></tr>
            </tbody>
          </table>
        </div>
      `;
    }

    rootEl.innerHTML = `
      <div class="st-shell">
        <nav class="st-sidebar">
          <div style="padding:4px 8px 10px;">
            <strong style="font-size:14px;">设置</strong>
            <div style="font-size:11px;color:var(--text-dim);">工作台偏好与项目</div>
          </div>
          ${nav.map((it) => `
            <button class="aw-nav-btn ${sv === it.id ? "active" : ""}" data-ssv="${it.id}">
              <span>${it.icon} ${esc(it.label)}</span>
            </button>
          `).join("")}
        </nav>
        <div class="st-body"><div class="st-inner">${bodyHtml}</div></div>
      </div>
    `;

    rootEl.querySelectorAll("[data-ssv]").forEach((b) => {
      b.addEventListener("click", () => { st.settingsSubView = b.dataset.ssv; render(); });
    });
    rootEl.querySelectorAll("[data-set-theme]").forEach((b) => {
      b.addEventListener("click", () => store.setUiPrefs({ themeMode: b.dataset.setTheme }));
    });
    rootEl.querySelectorAll("[data-set-pal]").forEach((b) => {
      b.addEventListener("click", () => store.setUiPrefs({ palette: b.dataset.setPal }));
    });
    rootEl.querySelectorAll("[data-set-layout]").forEach((b) => {
      b.addEventListener("click", () => store.setUiPrefs({ layoutMode: b.dataset.setLayout }));
    });
    rootEl.querySelectorAll("[data-set-card]").forEach((b) => {
      b.addEventListener("click", () => store.setUiPrefs({ cardStyle: b.dataset.setCard }));
    });
    rootEl.querySelector("#st-ui-scale")?.addEventListener("input", (e) => {
      store.setUiPrefs({ uiScale: Number(e.target.value) });
    });
    rootEl.querySelector("#st-bridge-toggle")?.addEventListener("change", (e) => {
      actions.setBridgeEnabled?.(e.target.checked);
    });
    rootEl.querySelector("#st-bridge-autolaunch")?.addEventListener("change", (e) => {
      actions.setBridgeAutoLaunch?.(e.target.checked);
    });
    rootEl.querySelector("#st-bridge-detect")?.addEventListener("click", () => {
      actions.connectBridgeNow?.(false);
    });
    rootEl.querySelector("#st-bridge-launch")?.addEventListener("click", () => {
      actions.connectBridgeNow?.(true);
    });
    rootEl.querySelector("#st-bridge-disconnect")?.addEventListener("click", () => {
      actions.disconnectBridgeNow?.();
    });
    rootEl.querySelector("#st-official-resync")?.addEventListener("click", () => {
      actions.syncOfficialAssets?.();
    });
    rootEl.querySelector("#st-mod-toggle")?.addEventListener("change", async (e) => {
      if (modBusy) return;
      modBusy = true;
      const target = e.target.checked;
      render();
      try {
        await actions.toggleModEnabled?.(target);
      } finally {
        modBusy = false;
        render();
      }
    });
    rootEl.querySelector("#st-mod-refresh")?.addEventListener("click", async () => {
      await actions.refreshModStatus?.();
      await actions.refreshPreviewStatus?.();
    });
    rootEl.querySelector("#st-proj-save")?.addEventListener("click", () => {
      store.updateStoryMeta((s) => {
        s.title = rootEl.querySelector("#st-proj-title").value.trim() || s.id;
        s.author = rootEl.querySelector("#st-proj-author").value.trim();
        s.version = rootEl.querySelector("#st-proj-ver").value.trim();
        s.startLabel = rootEl.querySelector("#st-proj-start").value;
      }, "更新项目元信息");
      actions.toast("项目元信息已更新（Ctrl+S 保存到磁盘）", "ok");
    });
    rootEl.querySelector("#st-proj-delete")?.addEventListener("click", () => {
      if (store.state.storyId && store.state.storyId !== "demo") {
        actions.showDeleteStoryModal?.(store.state.storyId);
      }
    });
  }

  store.subscribe((_s, reason) => {
    if (reason === "layoutDrag" || reason === "viewportPan" || reason === "inlineEdit") return;
    if (store.state.activeModule === "settings" || reason === "uiPrefs" || reason === "bridgeStatus" || reason === "modStatus" || reason === "officialStatus") render();
  });
  render();
}
