// Top Single-Line Navigation Bar & Bottom Status Bar (LetsGal Studio layout)
import { esc } from "../js/utils.js";

export function mountTopNav(headerEl, statusBarEl, store, actions) {
  const dropdown = document.getElementById("dropdown-portal");

  function closeDropdown() {
    if (dropdown) {
      dropdown.classList.add("hidden");
      dropdown.innerHTML = "";
    }
  }

  function showDropdown(anchorEl, html, onBind) {
    if (!dropdown) return;
    dropdown.innerHTML = html;
    dropdown.classList.remove("hidden");
    const rect = anchorEl.getBoundingClientRect();
    const dw = dropdown.offsetWidth || 220;
    const left = Math.max(8, Math.min(window.innerWidth - dw - 8, rect.left));
    dropdown.style.left = `${left}px`;
    dropdown.style.top = `${rect.bottom + 4}px`;
    onBind?.(dropdown);
  }

  document.addEventListener("click", (e) => {
    if (dropdown && !dropdown.classList.contains("hidden")) {
      if (!dropdown.contains(e.target) && !e.target.closest("#lg-proj-menu-btn") && !e.target.closest("#lg-run-caret")) {
        closeDropdown();
      }
    }
  });

  function renderTopNav() {
    const st = store.state;
    const curTitle = st.story ? `${st.story.title || st.storyId}` : "未打开项目";
    const dirty = st.dirtyStory || st.dirtyEditor;
    const canBack = st.navCursor > 0;
    const canFwd = st.navCursor < st.navHistory.length - 1;
    const canUndo = store.history.canUndo();
    const canRedo = store.history.canRedo();
    const errCount = st.validation?.errorCount ?? 0;

    const isDebug = st.activeModule === "debug";
    const navItems = [
      { id: "script", label: isDebug ? "调试" : "剧本", icon: isDebug ? "🐞" : "📝", live: isDebug },
      { id: "assets", label: "资产", icon: "🗂" },
      { id: "map", label: "叙事地图", icon: "🗺" },
      { id: "settings", label: "设置", icon: "⚙" },
    ];

    headerEl.innerHTML = `
      <div class="lg-tb-left">
        <button id="lg-nav-back" class="lg-icon-btn" title="后退" ${canBack ? "" : "disabled"}>‹</button>
        <button id="lg-nav-fwd" class="lg-icon-btn" title="前进" ${canFwd ? "" : "disabled"}>›</button>
        <span class="tb-sep"></span>
        <button id="lg-proj-menu-btn" class="lg-project-btn" title="切换或管理项目">
          <span class="lg-project-dot"></span>
          <span class="lg-project-name">${esc(curTitle)}</span>
          <span style="color:var(--text-dim);font-size:10px;">▾</span>
        </button>
      </div>

      <nav class="lg-tb-center" aria-label="主创作模块">
        ${navItems.map((it) => `
          <button class="lg-nav-tab ${(st.activeModule === it.id || (it.id === "script" && isDebug)) ? "active" : ""} ${it.live ? "is-debug-live" : ""}" data-nav-mod="${it.id}">
            <span>${it.icon}</span><span>${esc(it.label)}</span>
          </button>
        `).join("")}
      </nav>

      <div class="lg-tb-right">
        <button id="lg-global-search-btn" class="btn btn-sm" title="全局搜索 (Ctrl+K)">🔍 <span style="color:var(--text-dim);font-size:10.5px;">Ctrl+K</span></button>
        <button id="lg-tb-undo" class="lg-icon-btn" title="${canUndo ? `撤销：${esc(store.history.getUndoLabel())} (Ctrl+Z)` : "无可撤销"}" ${canUndo ? "" : "disabled"}>↶</button>
        <button id="lg-tb-redo" class="lg-icon-btn" title="${canRedo ? `重做：${esc(store.history.getRedoLabel())} (Ctrl+Y)` : "无可重做"}" ${canRedo ? "" : "disabled"}>↷</button>
        ${errCount > 0 ? `<button id="lg-tb-errs" class="badge badge-err" style="cursor:pointer;" title="点击查看错误">${errCount} 错误</button>` : ""}
        ${dirty ? `<span id="dirty-badge" class="badge badge-dirty">${st.dirtyStory ? "未保存" : "布局已改"}</span>` : `<span id="dirty-badge" class="badge badge-ok">已同步</span>`}
        <button id="lg-tb-save" class="btn btn-sm" ${st.story ? "" : "disabled"} title="保存剧情 (Ctrl+S)">保存</button>
        <div class="lg-split-btn">
          <button id="lg-run-btn" title="进入调试工作台 (F5)" ${st.story ? "" : "disabled"}>▶ 运行</button>
          <button id="lg-run-caret" class="lg-split-caret" title="更多运行选项" ${st.story ? "" : "disabled"}>▾</button>
        </div>
      </div>
    `;

    headerEl.querySelector("#lg-nav-back")?.addEventListener("click", () => store.navBack());
    headerEl.querySelector("#lg-nav-fwd")?.addEventListener("click", () => store.navForward());
    headerEl.querySelectorAll("[data-nav-mod]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const target = btn.dataset.navMod;
        if (target === "script" && st.activeModule === "debug") {
          store.setModule("script");
        } else {
          store.setModule(target);
        }
      });
    });

    headerEl.querySelector("#lg-global-search-btn")?.addEventListener("click", () => actions.openCommandPalette?.());
    headerEl.querySelector("#lg-tb-undo")?.addEventListener("click", () => actions.undo());
    headerEl.querySelector("#lg-tb-redo")?.addEventListener("click", () => actions.redo());
    headerEl.querySelector("#lg-tb-save")?.addEventListener("click", () => actions.saveCurrent());
    headerEl.querySelector("#lg-tb-errs")?.addEventListener("click", () => {
      st.mapSubView = "check";
      store.setModule("map");
    });
    headerEl.querySelector("#lg-run-btn")?.addEventListener("click", () => actions.openPreview?.(null));

    headerEl.querySelector("#lg-run-caret")?.addEventListener("click", (e) => {
      e.stopPropagation();
      showDropdown(e.currentTarget, `
        <button class="lg-dd-item" data-run-act="start"><span>▶ 调试运行（从头开始）</span><span style="color:var(--text-dim);font-size:10px;">F5</span></button>
        <button class="lg-dd-item" data-run-act="current"><span>⌖ 从当前选中行调试</span></button>
        <div class="lg-dd-sep"></div>
        <button class="lg-dd-item" data-run-act="steam"><span>🎮 Steam 实机测试指南</span></button>
      `, (dd) => {
        dd.querySelectorAll("[data-run-act]").forEach((item) => {
          item.addEventListener("click", () => {
            closeDropdown();
            const act = item.dataset.runAct;
            if (act === "start") actions.openPreview?.(null);
            else if (act === "current") actions.openPreview?.(st.selectedIndex ?? 0);
            else if (act === "steam") actions.showGameTestModal();
          });
        });
      });
    });

    headerEl.querySelector("#lg-proj-menu-btn")?.addEventListener("click", (e) => {
      e.stopPropagation();
      const storiesHtml = (st.stories || []).map((s) => `
        <div class="lg-dd-row">
          <button class="lg-dd-item" data-open-sid="${esc(s.id)}">
            <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${s.id === st.storyId ? "● " : ""}${esc(s.id)} — ${esc(s.title)}</span>
          </button>
          ${s.id !== "demo"
            ? `<button class="lg-dd-del" data-del-sid="${esc(s.id)}" title="删除剧情 ${esc(s.id)}">🗑</button>`
            : `<span class="lg-dd-lock" title="内置演示剧本受保护">锁</span>`}
        </div>
      `).join("");
      const canDelCur = Boolean(st.storyId && st.storyId !== "demo");
      showDropdown(e.currentTarget, `
        <div class="lg-dd-title">切换剧情项目</div>
        ${storiesHtml || '<div style="padding:6px 9px;font-size:11px;color:var(--text-dim);">无可用剧情</div>'}
        <div class="lg-dd-sep"></div>
        <button class="lg-dd-item" data-pm-act="new"><span>＋ 新建剧情项目</span></button>
        <button class="lg-dd-item" data-pm-act="dup"><span>⧉ 复制为独立副本</span></button>
        <button class="lg-dd-item" data-pm-act="reload"><span>↻ 重新加载当前项目</span></button>
        <button class="lg-dd-item lg-dd-item-danger" data-pm-act="delete" ${canDelCur ? "" : 'disabled title="内置演示剧本 demo 受保护，不可删除"'}><span>🗑 删除当前剧情项目</span></button>
        <div class="lg-dd-sep"></div>
        <button class="lg-dd-item" data-pm-act="import"><span>↓ 导入 JSON</span></button>
        <button class="lg-dd-item" data-pm-act="export"><span>↑ 导出纯运行时 UTF-8 BOM JSON</span></button>
        <button class="lg-dd-item" data-pm-act="validate"><span>✓ 校验剧情结构</span></button>
      `, (dd) => {
        dd.querySelectorAll("[data-open-sid]").forEach((b) => {
          b.addEventListener("click", () => {
            closeDropdown();
            actions.openStory(b.dataset.openSid);
          });
        });
        dd.querySelectorAll("[data-del-sid]").forEach((b) => {
          b.addEventListener("click", (ev) => {
            ev.stopPropagation();
            closeDropdown();
            actions.showDeleteStoryModal?.(b.dataset.delSid);
          });
        });
        dd.querySelectorAll("[data-pm-act]").forEach((b) => {
          b.addEventListener("click", () => {
            if (b.disabled) return;
            closeDropdown();
            const a = b.dataset.pmAct;
            if (a === "new") actions.showNewStoryModal();
            else if (a === "dup") actions.showDuplicateStoryModal();
            else if (a === "reload") actions.reloadCurrent();
            else if (a === "delete") actions.showDeleteStoryModal?.(st.storyId);
            else if (a === "import") actions.triggerImport();
            else if (a === "export") actions.exportStoryJson();
            else if (a === "validate") actions.runValidate();
          });
        });
      });
    });
  }

  function renderStatusBar() {
    const st = store.state;
    const dirty = st.dirtyStory || st.dirtyEditor;
    const nodeCnt = st.story?.script?.length || 0;
    const bridgeAllowed = st.uiPrefs?.bridgeEnabled !== false;
    const bridgeOn = Boolean(bridgeAllowed && st.previewBridge?.online);
    const bridgeMode = st.previewBridge?.mode || "";
    const bomTxt = st.story ? (st.hasBom ? "UTF-8 BOM" : "无 BOM") : "--";
    const bridgeDotCls = !bridgeAllowed ? "off" : bridgeOn ? "ok" : (st.previewBridge?.state === "starting" || st.previewBridge?.gameRunning) ? "warn" : "off";
    const bridgeLabel = !bridgeAllowed
      ? "桥接已关闭（模拟预览）"
      : bridgeOn
        ? (bridgeMode === "embedded" ? "已连接后台游戏 · 实机渲染" : "KiriKiriZ 实机渲染就绪")
        : st.previewBridge?.state === "starting"
          ? "实机渲染引擎启动中..."
          : st.previewBridge?.gameRunning
            ? "检测到游戏运行，等待桥接..."
            : st.previewBridge?.state === "waiting_game"
              ? "等待后台游戏自动连接"
              : "实机渲染离线（模拟占位）";

    statusBarEl.innerHTML = `
      <div class="lg-sb-group">
        <span><span class="lg-sb-dot ${dirty ? "warn" : "ok"}"></span>${dirty ? (st.dirtyStory ? "剧情有未保存修改" : "仅布局有未保存修改") : "所有更改已保存"}</span>
        <span style="color:var(--border-strong);">|</span>
        <span>${nodeCnt} 个指令块</span>
        <span>${esc(bomTxt)}</span>
      </div>
      <div class="lg-sb-group">
        <button id="sb-btn-engine" class="lg-sb-btn" title="${esc(st.previewBridge?.reason || "点击打开引擎与 MOD 设置")}"><span class="lg-sb-dot ${bridgeDotCls}"></span>${esc(bridgeLabel)}${st.officialStatus?.synced ? ` · 官方素材 ${st.officialStatus.verifiedPathCount}` : ""}</button>
        <button id="sb-btn-settings" class="lg-sb-btn">外观: ${st.uiPrefs?.themeMode === "light" ? "浅色" : st.uiPrefs?.themeMode === "system" ? "跟随系统" : "深色"}</button>
        <button id="sb-btn-test" class="lg-sb-btn">Steam 实机测试</button>
        <span style="font-family:var(--font-mono);color:var(--text-dim);">v0.7.0</span>
      </div>
    `;
    statusBarEl.querySelector("#sb-btn-engine")?.addEventListener("click", () => {
      st.settingsSubView = "engine";
      store.setModule("settings");
    });
    statusBarEl.querySelector("#sb-btn-settings")?.addEventListener("click", () => {
      st.settingsSubView = "display";
      store.setModule("settings");
    });
    statusBarEl.querySelector("#sb-btn-test")?.addEventListener("click", () => actions.showGameTestModal());
  }

  function updateDirtyBadgeFast() {
    const badge = headerEl.querySelector("#dirty-badge");
    const st = store.state;
    if (badge) {
      const dirty = st.dirtyStory || st.dirtyEditor;
      badge.className = `badge ${dirty ? "badge-dirty" : "badge-ok"}`;
      badge.textContent = dirty ? (st.dirtyStory ? "未保存" : "布局已改") : "已同步";
    }
    renderStatusBar();
  }

  const IGNORED_REASONS = new Set([
    "layoutDrag", "viewportPan", "selection", "edgeSelection",
    "progressChange", "catalog", "assets", "favorites", "recent", "characterDetail",
  ]);
  store.subscribe((_s, reason) => {
    if (IGNORED_REASONS.has(reason)) return;
    if (reason === "inlineEdit") {
      updateDirtyBadgeFast();
      return;
    }
    renderTopNav();
    renderStatusBar();
  });

  renderTopNav();
  renderStatusBar();
}
