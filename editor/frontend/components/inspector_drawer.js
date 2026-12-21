// Right Dock Drawer + Narrow Vertical Rail (LetsGal Studio layout)
// Hosts persistent Inspector pane (never destroyed during typing) | Diagnostics | Bidirectional JSON
import { mountPropertyPanel } from "./property_panel.js";

function esc(s) {
  return String(s ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

export function mountInspectorDrawer(drawerEl, railEl, resizerEl, store, actions) {
  drawerEl.innerHTML = `
    <div id="lg-drawer-tabs" class="lg-drawer-tabs"></div>
    <div id="lg-drawer-body" class="lg-drawer-body">
      <div id="lg-inspector-pane"></div>
      <div id="lg-other-pane" class="hidden"></div>
    </div>
  `;
  const tabsEl = drawerEl.querySelector("#lg-drawer-tabs");
  const inspectorPaneEl = drawerEl.querySelector("#lg-inspector-pane");
  const otherPaneEl = drawerEl.querySelector("#lg-other-pane");

  const propBadgeHost = document.createElement("span");

  if (resizerEl) {
    resizerEl.addEventListener("pointerdown", (e) => {
      e.preventDefault();
      const startX = e.clientX;
      const origW = drawerEl.offsetWidth;
      resizerEl.classList.add("dragging");
      const onMove = (ev) => {
        const dx = startX - ev.clientX;
        const w = Math.max(240, Math.min(560, origW + dx));
        drawerEl.style.width = `${w}px`;
      };
      const onUp = () => {
        resizerEl.classList.remove("dragging");
        window.removeEventListener("pointermove", onMove);
        window.removeEventListener("pointerup", onUp);
      };
      window.addEventListener("pointermove", onMove);
      window.addEventListener("pointerup", onUp);
    });
  }

  let drawerPropHandle = null;
  let basicPropHandle = null;
  let basicPropContainer = null;

  function ensureDrawerInspectorMounted() {
    if (basicPropHandle && basicPropContainer) {
      basicPropHandle.dispose();
      basicPropHandle = null;
      basicPropContainer = null;
    }
    if (!drawerPropHandle) {
      drawerPropHandle = mountPropertyPanel(inspectorPaneEl, propBadgeHost, store, actions);
    }
  }

  function renderInspectorInto(container) {
    if (basicPropContainer === container && basicPropHandle) return;
    if (basicPropHandle) {
      basicPropHandle.dispose();
      basicPropHandle = null;
    }
    basicPropContainer = container;
    basicPropHandle = mountPropertyPanel(container, propBadgeHost, store, actions);
  }

  function renderRail() {
    const st = store.state;
    const isBasic = st.uiPrefs?.layoutMode === "basic";
    const errCnt = st.validation?.errorCount ?? 0;
    const railItems = [
      { key: "inspector", label: "检查器", icon: "⚙" },
      { key: "diagnostics", label: errCnt > 0 ? `诊断(${errCnt})` : "诊断", icon: "⚠" },
      { key: "json", label: "JSON", icon: "{}" },
    ];
    railEl.classList.toggle("hidden", isBasic && st.activeModule === "script");
    railEl.innerHTML = railItems.map((it) => `
      <button class="lg-rail-btn ${st.rightDockTab === it.key ? "active" : ""}" data-rail-key="${it.key}" title="${esc(it.label)}">
        <span>${it.icon}</span><span>${esc(it.label)}</span>
      </button>
    `).join("");
    railEl.querySelectorAll("[data-rail-key]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const k = btn.dataset.railKey;
        st.rightDockTab = st.rightDockTab === k ? null : k;
        renderAll();
      });
    });
  }

  function renderOtherPane() {
    const st = store.state;
    const errCnt = st.validation?.errorCount ?? 0;
    const warnCnt = st.validation?.warningCount ?? 0;

    if (st.rightDockTab === "diagnostics") {
      const items = [...(st.validation?.errors || []), ...(st.validation?.warnings || [])];
      if (items.length === 0) {
        otherPaneEl.innerHTML = `
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
            <span class="badge badge-ok">✓ 校验通过</span>
            <button id="dw-revalidate" class="btn btn-xs">重新校验</button>
          </div>
          <div class="empty-hint" style="padding:14px;">0 错误，0 警告。</div>
        `;
      } else {
        otherPaneEl.innerHTML = `
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
            <span style="font-size:11.5px;color:var(--text-muted);">${errCnt} 错误 · ${warnCnt} 警告</span>
            <button id="dw-revalidate" class="btn btn-xs">重新校验</button>
          </div>
          ${items.map((d) => `
            <div class="diag-item" data-diag-jump="${d.nodeIndex ?? ""}" style="flex-wrap:wrap;">
              <span class="badge ${d.severity === "error" ? "badge-err" : "badge-warn"}">${esc(d.severity.toUpperCase())}</span>
              <span style="font-family:var(--font-mono);font-size:10.5px;color:var(--gold);">${esc(d.code)}</span>
              <div style="width:100%;font-size:11.5px;color:var(--text);">${esc(d.message)}</div>
            </div>
          `).join("")}
        `;
      }
      otherPaneEl.querySelector("#dw-revalidate")?.addEventListener("click", () => actions.runValidate());
      otherPaneEl.querySelectorAll("[data-diag-jump]").forEach((row) => {
        row.addEventListener("click", () => {
          if (row.dataset.diagJump !== "") {
            store.selectNode(Number(row.dataset.diagJump), "focusNode");
            store.setModule("script");
          }
        });
      });
    } else if (st.rightDockTab === "json") {
      const view = st.jsonView || "node";
      const content = view === "node"
        ? JSON.stringify(store.getSelectedNode() || {}, null, 2)
        : view === "editor"
          ? JSON.stringify(st.editor || {}, null, 2)
          : JSON.stringify(st.story || {}, null, 2);
      const editable = view !== "editor";
      otherPaneEl.innerHTML = `
        <div style="display:flex;gap:4px;margin-bottom:6px;flex-wrap:wrap;">
          <button class="btn btn-xs ${view === "node" ? "btn-active" : ""}" data-djv="node">当前块</button>
          <button class="btn btn-xs ${view === "story" ? "btn-active" : ""}" data-djv="story">story.json</button>
          <button class="btn btn-xs ${view === "editor" ? "btn-active" : ""}" data-djv="editor">editor.json</button>
          ${editable ? `<button id="djv-apply" class="btn btn-xs btn-primary">应用</button>` : ""}
        </div>
        ${editable
          ? `<textarea id="djv-area" class="json-editor-area" style="min-height:360px;" spellcheck="false">${esc(content)}</textarea>`
          : `<pre class="json-preview">${esc(content)}</pre>`}
      `;
      otherPaneEl.querySelectorAll("[data-djv]").forEach((b) => {
        b.addEventListener("click", () => {
          st.jsonView = b.dataset.djv;
          renderOtherPane();
        });
      });
      otherPaneEl.querySelector("#djv-apply")?.addEventListener("click", () => {
        try {
          const parsed = JSON.parse(otherPaneEl.querySelector("#djv-area").value);
          if (st.jsonView === "node") store.applyNodeJson(st.selectedIndex, parsed);
          else store.applyFullStoryJson(parsed);
          actions.toast("已应用 JSON 修改", "ok");
        } catch (err) {
          actions.toast(`JSON 错误：${err.message}`, "error");
        }
      });
    }
  }

  function renderDrawer() {
    const st = store.state;
    const isBasic = st.uiPrefs?.layoutMode === "basic";
    const shouldHide = !st.rightDockTab
      || (isBasic && st.activeModule === "script")
      || st.activeModule === "settings"
      || st.activeModule === "debug"
      || st.activeModule === "assets"
      || (st.activeModule === "map" && st.mapSubView !== "blueprint");
    drawerEl.classList.toggle("hidden", shouldHide);
    resizerEl?.classList.toggle("hidden", shouldHide);
    if (shouldHide) return;

    const errCnt = st.validation?.errorCount ?? 0;
    const warnCnt = st.validation?.warningCount ?? 0;
    tabsEl.innerHTML = `
      <button class="lg-drawer-tab ${st.rightDockTab === "inspector" ? "active" : ""}" data-dtab="inspector">检查器</button>
      <button class="lg-drawer-tab ${st.rightDockTab === "diagnostics" ? "active" : ""}" data-dtab="diagnostics">诊断 (${errCnt}/${warnCnt})</button>
      <button class="lg-drawer-tab ${st.rightDockTab === "json" ? "active" : ""}" data-dtab="json">JSON</button>
      <button id="lg-drawer-close" class="lg-icon-btn" style="margin-left:auto;" title="收起面板">×</button>
    `;
    tabsEl.querySelectorAll("[data-dtab]").forEach((b) => {
      b.addEventListener("click", () => {
        st.rightDockTab = b.dataset.dtab;
        renderRail();
        renderDrawer();
      });
    });
    tabsEl.querySelector("#lg-drawer-close")?.addEventListener("click", () => {
      st.rightDockTab = null;
      renderRail();
      renderDrawer();
    });

    const showInspector = st.rightDockTab === "inspector";
    inspectorPaneEl.classList.toggle("hidden", !showInspector);
    otherPaneEl.classList.toggle("hidden", showInspector);

    if (showInspector) {
      ensureDrawerInspectorMounted();
      return;
    }
    renderOtherPane();
  }

  function renderAll() {
    renderRail();
    renderDrawer();
  }

  store.subscribe((_s, reason) => {
    if (
      reason === "layoutDrag" ||
      reason === "viewportPan" ||
      reason === "inlineEdit" ||
      reason === "nodeEdit" ||
      reason === "catalog" ||
      reason === "customAssets" ||
      reason === "assets" ||
      reason === "favorites" ||
      reason === "recent" ||
      reason === "bridgeStatus" ||
      reason === "officialStatus"
    ) {
      return;
    }
    if (reason === "selection" && store.state.rightDockTab === "inspector" && drawerPropHandle) {
      return;
    }
    renderAll();
  });

  renderAll();

  return {
    renderInspectorInto,
    refresh: renderAll,
  };
}
