// Stage 5-4: Preview & Debugger Studio Modal (16:9 Stage + Variable Watcher + Trace + Breakpoints + Errors & Steam Runner)
import { createPreviewEngine } from "./preview_engine.js";
import { createPreviewBridge } from "./preview_bridge.js";
import { createPreviewRenderer } from "./preview_renderer.js";
import { getNodeUid } from "../graph_model.js";

function esc(s) {
  return String(s ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

const STATUS_BADGES = {
  idle:       ["空闲", "badge-muted"],
  loaded:     ["已就绪", "badge-info"],
  running:    ["运行中", "badge-ok"],
  waiting:    ["等待输入", "badge-warn"],
  paused:     ["已暂停", "badge-warn"],
  breakpoint: ["断点暂停", "badge-err"],
  ended:      ["已结束", "badge-ok"],
  error:      ["错误", "badge-err"],
};

export function mountPreviewDebugger(store, actions) {
  let backdrop = document.getElementById("preview-debugger-backdrop");
  if (!backdrop) {
    backdrop = document.createElement("div");
    backdrop.id = "preview-debugger-backdrop";
    backdrop.className = "pv-backdrop hidden";
    backdrop.innerHTML = `<div id="preview-debugger-modal" class="pv-modal"></div>`;
    document.body.appendChild(backdrop);
  }
  const modal = backdrop.querySelector("#preview-debugger-modal");
  let activeTab = "vars"; // vars | trace | breakpoints | errors
  let isOpen = false;
  let lastSteamReport = null;
  let steamRunning = false;

  const bridge = createPreviewBridge(store);
  const engine = createPreviewEngine({
    maxSyncSteps: 200,
    resolveNodeUid: (idx) => getNodeUid(store.state.editor, idx),
  });
  let renderer = null;

  function _getCurrentBreakpoints() {
    return Array.isArray(store.state.editor?.breakpoints) ? store.state.editor.breakpoints : [];
  }

  function _syncDebugHighlight() {
    const idx = engine.state.currentNodeIndex;
    store.state.activeDebugIndex = isOpen ? idx : null;
    store.emit("debugCursor");
  }

  function open(startNodeIdx = null) {
    if (!store.state.story) {
      actions.toast("请先打开一个剧情项目", "warn");
      return;
    }
    isOpen = true;
    backdrop.classList.remove("hidden");
    bridge.clearCache();
    // Always load LIVE UNSAVED in-memory editor state!
    engine.loadStory(store.state.story, {}, _getCurrentBreakpoints());
    renderShell();
    if (startNodeIdx !== null && startNodeIdx >= 0) {
      engine.startFromNode(startNodeIdx);
    } else {
      engine.start();
    }
    _syncDebugHighlight();
    renderAll();
  }

  function close() {
    isOpen = false;
    backdrop.classList.add("hidden");
    store.state.activeDebugIndex = null;
    store.emit("debugCursor");
  }

  function renderShell() {
    modal.innerHTML = `
      <div class="pv-header">
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
          <span style="color:var(--gold);font-weight:700;font-size:14px;">剧情预览与调试器</span>
          <span id="pv-status-badge" class="badge badge-muted">空闲</span>
          <span id="pv-cursor-label" style="font-family:var(--font-mono);font-size:11px;color:var(--text-muted);">节点 #0</span>
          <span class="badge badge-warn">Web 模拟预览（非实机渲染）</span>
        </div>
        <div style="display:flex;gap:5px;align-items:center;">
          <button id="pv-steam-run" class="btn btn-sm btn-primary" ${steamRunning ? "disabled" : ""}>Steam 实机测试</button>
          <button id="pv-close" class="btn btn-sm">关闭 (ESC)</button>
        </div>
      </div>
      <div class="pv-controls-bar">
        <button id="pv-btn-start" class="btn btn-sm">从头开始</button>
        <button id="pv-btn-from-cur" class="btn btn-sm">从选中节点开始</button>
        <button id="pv-btn-step" class="btn btn-sm btn-primary">单步 (Step)</button>
        <button id="pv-btn-cont" class="btn btn-sm">继续</button>
        <button id="pv-btn-pause" class="btn btn-sm">暂停</button>
        <button id="pv-btn-back" class="btn btn-sm">回退一步</button>
        <button id="pv-btn-restart" class="btn btn-sm">重开</button>
        <button id="pv-btn-stop" class="btn btn-sm btn-danger">停止</button>
        <span class="tb-sep"></span>
        <button id="pv-btn-shot" class="btn btn-sm">截图 PNG</button>
        <label style="font-size:11px;display:inline-flex;align-items:center;gap:4px;margin-left:auto;color:var(--text-muted);">
          <input type="checkbox" id="pv-audio-sync" ${bridge.audioSyncEnabled ? "checked" : ""} />同步桥接音频
        </label>
      </div>
      <div class="pv-workspace">
        <div class="pv-stage-col">
          <div id="pv-stage-host" class="pv-stage-host"></div>
          <div id="pv-audio-bar" class="pv-audio-bar"></div>
        </div>
        <div class="pv-debug-col">
          <div id="pv-debug-tabs" class="diag-tabs"></div>
          <div id="pv-debug-body" class="pv-debug-body"></div>
        </div>
      </div>
    `;

    renderer = createPreviewRenderer(modal.querySelector("#pv-stage-host"), bridge, {
      onAdvance: () => { engine.advance(); _syncDebugHighlight(); },
      onSelectChoice: (oi) => { engine.selectChoice(oi); _syncDebugHighlight(); },
      onCancelChoice: () => { engine.cancelChoice(); _syncDebugHighlight(); },
      onRestart: () => { engine.restart(); _syncDebugHighlight(); },
    });

    modal.querySelector("#pv-close").addEventListener("click", close);
    modal.querySelector("#pv-btn-start").addEventListener("click", () => {
      engine.loadStory(store.state.story, {}, _getCurrentBreakpoints());
      engine.start();
      _syncDebugHighlight();
    });
    modal.querySelector("#pv-btn-from-cur").addEventListener("click", () => {
      const idx = store.state.selectedIndex ?? 0;
      engine.loadStory(store.state.story, {}, _getCurrentBreakpoints());
      engine.startFromNode(idx);
      _syncDebugHighlight();
    });
    modal.querySelector("#pv-btn-step").addEventListener("click", () => { engine.stepOne(); _syncDebugHighlight(); });
    modal.querySelector("#pv-btn-cont").addEventListener("click", () => { engine.continueRun(); _syncDebugHighlight(); });
    modal.querySelector("#pv-btn-pause").addEventListener("click", () => engine.pause());
    modal.querySelector("#pv-btn-back").addEventListener("click", () => { engine.stepBack(); _syncDebugHighlight(); });
    modal.querySelector("#pv-btn-restart").addEventListener("click", () => { engine.restart(); _syncDebugHighlight(); });
    modal.querySelector("#pv-btn-stop").addEventListener("click", () => { engine.stop(); _syncDebugHighlight(); });
    modal.querySelector("#pv-btn-shot").addEventListener("click", () => renderer.captureStagePng(engine.state));
    modal.querySelector("#pv-audio-sync").addEventListener("change", (e) => bridge.setAudioSync(e.target.checked));
    modal.querySelector("#pv-steam-run").addEventListener("click", runSteamTest);
  }

  async function runSteamTest() {
    if (steamRunning || !store.state.story) return;
    steamRunning = true;
    activeTab = "errors";
    renderDebugTabs();
    renderDebugBody();
    actions.toast("正在生成独立副本并启动 Steam 实机测试...", "info");
    try {
      const res = await bridge.runSteamTest(store.state.story, store.state.storyId || "demo", [0, 0]);
      lastSteamReport = res;
      actions.toast(res.ok ? `Steam 实机测试完成 (${res.exitStatus})` : `Steam 实机测试异常：${res.error || res.exitStatus}`, res.ok ? "ok" : "error");
    } catch (err) {
      lastSteamReport = { ok: false, error: err.message };
      actions.toast(`Steam 实机测试失败：${err.message}`, "error");
    } finally {
      steamRunning = false;
      renderDebugTabs();
      renderDebugBody();
    }
  }

  function renderDebugTabs() {
    const tabsEl = modal.querySelector("#pv-debug-tabs");
    if (!tabsEl) return;
    const st = engine.state;
    const tabs = [
      { key: "vars", label: "变量监视" },
      { key: "trace", label: `轨迹 (${st.executionTrace.length})` },
      { key: "breakpoints", label: `断点 (${_getCurrentBreakpoints().length})` },
      { key: "errors", label: `错误/实机 (${st.errors.length})` },
    ];
    tabsEl.innerHTML = tabs
      .map((t) => `<button class="diag-tab ${activeTab === t.key ? "active" : ""}" data-pvtab="${t.key}">${esc(t.label)}</button>`)
      .join("");
    tabsEl.querySelectorAll("button").forEach((b) => {
      b.addEventListener("click", () => {
        activeTab = b.dataset.pvtab;
        renderDebugTabs();
        renderDebugBody();
      });
    });
  }

  function renderDebugBody() {
    const body = modal.querySelector("#pv-debug-body");
    if (!body) return;
    const st = engine.state;

    if (activeTab === "vars") {
      const locals = Object.entries(st.variables.local || {});
      const globals = Object.entries(st.variables.global || {});
      body.innerHTML = `
        <div class="studio-sec-title">局部变量 (local · ${locals.length})</div>
        <table class="data-table" style="font-size:11px;margin-bottom:8px;">
          <thead><tr><th>变量</th><th>值</th></tr></thead>
          <tbody>
            ${locals.map(([k, v]) => `<tr><td style="font-family:var(--font-mono);color:var(--gold);">${esc(k)}</td><td>${esc(JSON.stringify(v))}</td></tr>`).join("") || '<tr><td colspan="2" style="color:var(--text-dim);">无</td></tr>'}
          </tbody>
        </table>
        <div class="studio-sec-title">全局变量 (global · ${globals.length})</div>
        <table class="data-table" style="font-size:11px;margin-bottom:8px;">
          <tbody>
            ${globals.map(([k, v]) => `<tr><td style="font-family:var(--font-mono);">${esc(k)}</td><td>${esc(JSON.stringify(v))}</td></tr>`).join("") || '<tr><td colspan="2" style="color:var(--text-dim);">无</td></tr>'}
          </tbody>
        </table>
        <div class="studio-sec-title">最近变化 (${st.variableChanges.length})</div>
        <div class="pv-mini-list">
          ${st.variableChanges.slice(0, 15).map((c) => `
            <div>#${c.step} <code>${esc(c.scope)}.${esc(c.var)}</code> ${esc(c.op)}: ${esc(JSON.stringify(c.before))} → <strong>${esc(JSON.stringify(c.after))}</strong></div>
          `).join("") || '<div style="color:var(--text-dim);">暂无变化</div>'}
        </div>
      `;
    } else if (activeTab === "trace") {
      const list = [...st.executionTrace].reverse();
      body.innerHTML = `
        <div class="pv-trace-list">
          ${list.map((tr) => `
            <div class="pv-trace-row ${tr.error ? "has-err" : ""}" data-tr-idx="${tr.nodeIndex}">
              <span class="badge badge-muted">#${tr.step}</span>
              <span style="font-family:var(--font-mono);color:var(--gold);">${esc(tr.type)}</span>
              <span>${esc(tr.nodeId)}</span>
              <span class="badge ${tr.result === "error_skip" ? "badge-err" : tr.result === "wait" ? "badge-warn" : "badge-ok"}">${esc(tr.result)}</span>
              ${tr.target ? `<span style="font-family:var(--font-mono);font-size:10px;">→ ${esc(tr.target)}</span>` : ""}
              <span style="margin-left:auto;color:var(--text-dim);font-size:10px;">${tr.durationMs}ms</span>
            </div>
          `).join("") || '<div class="empty-hint">暂无执行记录</div>'}
        </div>
      `;
      body.querySelectorAll("[data-tr-idx]").forEach((row) => {
        row.addEventListener("click", () => {
          store.selectNode(Number(row.dataset.trIdx), "focusNode");
          actions.toast(`已定位画布节点 #${row.dataset.trIdx}`, "info");
        });
      });
    } else if (activeTab === "breakpoints") {
      const bps = _getCurrentBreakpoints();
      const ch = st.currentChoices;
      body.innerHTML = `
        ${ch ? `
          <div class="studio-sec-title">当前等待选项分支</div>
          <div style="display:flex;flex-direction:column;gap:4px;margin-bottom:10px;">
            ${ch.options.map((o, oi) => `<button class="btn btn-sm" data-dbg-opt="${oi}" ${o.enabled ? "" : "disabled"}>${oi + 1}. ${esc(o.text)} → ${esc(o.target || "顺序")}</button>`).join("")}
          </div>
        ` : ""}
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
          <span class="studio-sec-title" style="margin:0;">断点列表（仅存 story.editor.json）</span>
          <button id="dbg-bp-clear" class="btn btn-xs btn-danger" ${bps.length === 0 ? "disabled" : ""}>清空</button>
        </div>
        <button id="dbg-bp-toggle-cur" class="btn btn-sm" style="width:100%;margin-bottom:8px;">切换当前节点 #${st.currentNodeIndex} 断点</button>
        <div class="pv-mini-list">
          ${bps.map((uid) => `<div style="display:flex;justify-content:space-between;align-items:center;"><span>● <code>${esc(uid)}</code></span><button class="btn btn-xs" data-bp-del="${esc(uid)}">移除</button></div>`).join("") || '<div style="color:var(--text-dim);">尚未设置断点（点击节点卡片左上角圆点可设置）。</div>'}
        </div>
      `;
      body.querySelectorAll("[data-dbg-opt]").forEach((b) => {
        b.addEventListener("click", () => { engine.selectChoice(Number(b.dataset.dbgOpt)); _syncDebugHighlight(); });
      });
      body.querySelector("#dbg-bp-toggle-cur")?.addEventListener("click", () => {
        store.toggleBreakpoint(st.currentNodeIndex);
        engine.setBreakpoints(_getCurrentBreakpoints());
        renderDebugTabs();
        renderDebugBody();
      });
      body.querySelector("#dbg-bp-clear")?.addEventListener("click", () => {
        store.clearBreakpoints();
        engine.setBreakpoints([]);
        renderDebugTabs();
        renderDebugBody();
      });
      body.querySelectorAll("[data-bp-del]").forEach((b) => {
        b.addEventListener("click", () => {
          store.removeBreakpointUid(b.dataset.bpDel);
          engine.setBreakpoints(_getCurrentBreakpoints());
          renderDebugTabs();
          renderDebugBody();
        });
      });
    } else if (activeTab === "errors") {
      body.innerHTML = `
        <div class="studio-sec-title">模拟运行错误 (${st.errors.length})</div>
        <div class="pv-mini-list" style="margin-bottom:10px;">
          ${st.errors.map((er) => `
            <div style="border:1px solid var(--err);border-radius:4px;padding:5px 7px;margin-bottom:4px;">
              <div style="color:var(--err);font-weight:600;">${esc(er.code)} — ${esc(er.nodeId)} (${esc(er.nodeType)})</div>
              <div style="font-size:11px;">${esc(er.message)} ${er.field ? `<code>字段: ${esc(er.field)}</code>` : ""}</div>
              <button class="btn btn-xs" style="margin-top:4px;" data-err-loc="${er.nodeIndex}" data-err-field="${esc(er.field)}">定位错误节点与参数</button>
            </div>
          `).join("") || '<div style="color:var(--ok);">✓ 无模拟运行错误。</div>'}
        </div>
        <div class="studio-sec-title">Steam 实机测试报告</div>
        ${steamRunning
          ? `<div class="empty-hint">正在运行独立副本 Steam 实机测试，请稍候...</div>`
          : lastSteamReport
            ? `<div class="pv-steam-report">
                <div><strong>状态：</strong><span class="badge ${lastSteamReport.ok ? "badge-ok" : "badge-err"}">${lastSteamReport.ok ? "通过" : "异常"}</span> ${esc(lastSteamReport.exitStatus || "")}</div>
                <div><strong>副本 ID：</strong><code>${esc(lastSteamReport.testStoryId || "")}</code></div>
                <div><strong>耗时：</strong>${esc(lastSteamReport.durationSec ?? 0)}s</div>
                ${lastSteamReport.cleanupStatus ? `<div><strong>清理状态：</strong>副本已删=${lastSteamReport.cleanupStatus.tempStoryDeleted} / 配置已恢复=${lastSteamReport.cleanupStatus.cfuRestored} / 临时目录=${lastSteamReport.cleanupStatus.tempIpcCleaned}</div>` : ""}
                ${lastSteamReport.screenshotUrl ? `<img src="${esc(lastSteamReport.screenshotUrl)}" style="width:100%;border-radius:4px;margin-top:6px;border:1px solid var(--border-strong);" alt="Steam 实机截图" />` : ""}
                ${lastSteamReport.error ? `<div style="color:var(--err);margin-top:4px;">${esc(lastSteamReport.error)}</div>` : ""}
                <pre class="json-preview" style="max-height:140px;overflow:auto;margin-top:6px;background:var(--bg-input);padding:6px;border-radius:4px;">${esc((lastSteamReport.executionLog || []).slice(-30).join("\n"))}</pre>
              </div>`
            : `<div class="empty-hint">点击右上角「Steam 实机测试」运行独立副本验证。</div>`}
      `;
      body.querySelectorAll("[data-err-loc]").forEach((b) => {
        b.addEventListener("click", () => {
          const idx = Number(b.dataset.errLoc);
          const field = b.dataset.errField || "";
          store.state.highlightErrorField = { nodeIndex: idx, field };
          close();
          store.selectNode(idx, "focusNode");
          actions.toast(`已定位错误节点 #${idx}${field ? ` 字段 ${field}` : ""}`, "warn");
        });
      });
    }
  }

  function renderAll() {
    if (!isOpen) return;
    const st = engine.state;
    const [sText, sCls] = STATUS_BADGES[st.executionStatus] || [st.executionStatus, "badge-muted"];
    const sb = modal.querySelector("#pv-status-badge");
    if (sb) { sb.textContent = sText; sb.className = `badge ${sCls}`; }
    const cl = modal.querySelector("#pv-cursor-label");
    if (cl) cl.textContent = `节点 #${st.currentNodeIndex} (${st.currentNode?.type || "eof"}) · 步数 ${st.stepCount}`;

    const au = modal.querySelector("#pv-audio-bar");
    if (au) {
      au.innerHTML = `
        <span>BGM: <code>${esc(st.bgmState.src || "无")}</code> (${esc(st.bgmState.state)} ${st.bgmState.volume}%)</span>
        <span>Voice: <code>${esc(st.voiceState.src || "无")}</code> (${esc(st.voiceState.state)})</span>
        <span>SE: <code>${esc(st.seState.lastSrc || "无")}</code></span>
      `;
    }

    renderer?.render(st);
    bridge.syncAudioIfEnabled(st.bgmState);
    renderDebugTabs();
    renderDebugBody();
  }

  engine.subscribe(() => renderAll());
  window.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && isOpen) close();
  });

  return { open, close, engine, runSteamTest };
}
