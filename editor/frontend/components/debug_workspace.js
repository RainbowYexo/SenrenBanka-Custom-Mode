// LetsGal Studio 4-Way Debug Workbench
// Reuses preview_engine.js, preview_bridge.js, preview_renderer.js verbatim.
import { createPreviewEngine } from "../js/preview/preview_engine.js";
import { createPreviewBridge } from "../js/preview/preview_bridge.js";
import { createPreviewRenderer } from "../js/preview/preview_renderer.js";
import { clonePreviewState } from "../js/preview/preview_state.js";
import { getNodeUid } from "../js/graph_model.js";

function esc(s) {
  return String(s ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

const STATUS_BADGES = {
  idle:       ["空闲", "badge-muted"],
  loaded:     ["就绪", "badge-info"],
  running:    ["运行中", "badge-ok"],
  waiting:    ["等待输入", "badge-warn"],
  paused:     ["已暂停", "badge-warn"],
  breakpoint: ["断点暂停", "badge-err"],
  ended:      ["已结束", "badge-ok"],
  error:      ["错误", "badge-err"],
};

export function mountDebugWorkspace(rootEl, store, actions) {
  const bridge = createPreviewBridge(store);
  const engine = createPreviewEngine({
    maxSyncSteps: 200,
    resolveNodeUid: (idx) => getNodeUid(store.state.editor, idx),
  });

  let activeRightTab = "vars"; // vars | decisions | breakpoints | errors
  let tlFilter = "all";        // all | dialogue | visual | logic
  let focusMode = false;
  let steamRunning = false;
  let lastSteamReport = null;
  let snapshots = [];          // { id, label, snap }
  let renderer = null;

  rootEl.innerHTML = `
    <div class="dw-shell" id="dw-shell">
      <div class="dw-topbar" id="dw-topbar"></div>
      <div class="dw-body">
        <aside class="dw-flow-col">
          <div class="lg-drawer-tabs"><strong style="font-size:12px;">执行流</strong><span style="margin-left:auto;font-size:10px;color:var(--text-dim);">点行号设断点</span></div>
          <div class="dw-flow-list" id="dw-flow-list"></div>
        </aside>
        <main class="dw-stage-col">
          <div class="dw-stage-box" id="dw-stage-host"></div>
          <div class="pv-audio-bar" id="dw-audio-bar"></div>
        </main>
        <aside class="dw-right-col">
          <div class="diag-tabs" id="dw-right-tabs"></div>
          <div class="lg-drawer-body" id="dw-right-body"></div>
        </aside>
      </div>
      <div class="dw-timeline">
        <div class="dw-tl-head" id="dw-tl-head"></div>
        <div class="dw-tl-track" id="dw-tl-track"></div>
      </div>
    </div>
  `;

  const shellEl = rootEl.querySelector("#dw-shell");
  const topbarEl = rootEl.querySelector("#dw-topbar");
  const flowListEl = rootEl.querySelector("#dw-flow-list");
  const stageHostEl = rootEl.querySelector("#dw-stage-host");
  const audioBarEl = rootEl.querySelector("#dw-audio-bar");
  const rightTabsEl = rootEl.querySelector("#dw-right-tabs");
  const rightBodyEl = rootEl.querySelector("#dw-right-body");
  const tlHeadEl = rootEl.querySelector("#dw-tl-head");
  const tlTrackEl = rootEl.querySelector("#dw-tl-track");

  renderer = createPreviewRenderer(stageHostEl, bridge, {
    onAdvance: () => { engine.advance(); syncDebugCursor(); },
    onSelectChoice: (oi) => { engine.selectChoice(oi); syncDebugCursor(); },
    onCancelChoice: () => { engine.cancelChoice(); syncDebugCursor(); },
    onRestart: () => { engine.restart(); syncDebugCursor(); },
  }, store);

  function currentBps() {
    return Array.isArray(store.state.editor?.breakpoints) ? store.state.editor.breakpoints : [];
  }

  function syncDebugCursor() {
    const idx = engine.state.currentNodeIndex;
    store.state.activeDebugIndex = store.state.activeModule === "debug" ? idx : null;
    if (typeof idx === "number" && idx >= 0) {
      store.state.previewProgressIndex = idx;
    }
  }

  function open(startNodeIdx = null) {
    if (!store.state.story) {
      actions.toast("请先打开一个剧情项目", "warn");
      return;
    }
    bridge.clearCache();
    engine.loadStory(store.state.story, {}, currentBps());
    store.setModule("debug");
    if (startNodeIdx !== null && startNodeIdx >= 0) engine.startFromNode(startNodeIdx);
    else engine.start();
    syncDebugCursor();
    renderAll();
  }

  function renderTopbar() {
    const st = engine.state;
    const [sTxt, sCls] = STATUS_BADGES[st.executionStatus] || [st.executionStatus, "badge-muted"];
    topbarEl.innerHTML = `
      <button id="dw-back-script" class="btn btn-sm">← 返回剧本</button>
      <span class="tb-sep"></span>
      <select id="dw-snap-select" style="max-width:150px;font-size:11.5px;">
        <option value="">快照 (${snapshots.length})</option>
        ${snapshots.map((sn, i) => `<option value="${i}">${esc(sn.label)}</option>`).join("")}
      </select>
      <button id="dw-snap-save" class="btn btn-xs" title="保存当前调试状态快照">存快照</button>
      <button id="dw-snap-restore" class="btn btn-xs" ${snapshots.length === 0 ? "disabled" : ""}>恢复</button>
      <span class="tb-sep"></span>
      <button id="dw-start" class="btn btn-sm">从头</button>
      <button id="dw-from-sel" class="btn btn-sm">从选中行</button>
      <button id="dw-step" class="btn btn-sm btn-primary">单步</button>
      <button id="dw-cont" class="btn btn-sm">继续</button>
      <button id="dw-pause" class="btn btn-sm">暂停</button>
      <button id="dw-back" class="btn btn-sm">回退</button>
      <button id="dw-stop" class="btn btn-sm btn-danger">停止</button>
      <span class="badge ${sCls}">${esc(sTxt)}</span>
      <div style="margin-left:auto;display:flex;align-items:center;gap:5px;">
        <label style="font-size:11px;color:var(--text-muted);display:inline-flex;align-items:center;gap:3px;">
          <input type="checkbox" id="dw-audio-sync" ${bridge.audioSyncEnabled ? "checked" : ""} />桥接音频
        </label>
        <button id="dw-shot" class="btn btn-sm">截图</button>
        <button id="dw-focus" class="btn btn-sm ${focusMode ? "btn-active" : ""}">专注画面</button>
        <button id="dw-steam-run" class="btn btn-sm btn-primary" ${steamRunning ? "disabled" : ""}>${steamRunning ? "实机运行中..." : "Steam 实机测试"}</button>
      </div>
    `;

    topbarEl.querySelector("#dw-back-script")?.addEventListener("click", () => store.setModule("script"));
    topbarEl.querySelector("#dw-snap-save")?.addEventListener("click", () => {
      const label = `#${engine.state.currentNodeIndex + 1} ${engine.state.currentNode?.type || ""} (步 ${engine.state.stepCount})`;
      snapshots.push({ label, snap: clonePreviewState(engine.state) });
      actions.toast(`已保存调试快照：${label}`, "ok");
      renderTopbar();
    });
    topbarEl.querySelector("#dw-snap-restore")?.addEventListener("click", () => {
      const sel = topbarEl.querySelector("#dw-snap-select");
      const idx = sel?.value !== "" ? Number(sel.value) : snapshots.length - 1;
      const item = snapshots[idx];
      if (!item) return;
      // Restore snapshot fields onto engine.state cleanly
      const target = clonePreviewState(item.snap);
      Object.keys(engine.state).forEach((k) => { delete engine.state[k]; });
      Object.assign(engine.state, target);
      if (engine.state.executionStatus === "running") engine.state.executionStatus = "paused";
      actions.toast(`已恢复快照：${item.label}`, "ok");
      renderAll();
    });
    topbarEl.querySelector("#dw-start")?.addEventListener("click", () => {
      engine.loadStory(store.state.story, {}, currentBps());
      engine.start();
      syncDebugCursor();
    });
    topbarEl.querySelector("#dw-from-sel")?.addEventListener("click", () => {
      engine.loadStory(store.state.story, {}, currentBps());
      engine.startFromNode(store.state.selectedIndex ?? 0);
      syncDebugCursor();
    });
    topbarEl.querySelector("#dw-step")?.addEventListener("click", () => { engine.stepOne(); syncDebugCursor(); });
    topbarEl.querySelector("#dw-cont")?.addEventListener("click", () => {
      if (engine.state.executionStatus === "waiting" && !engine.state.currentChoices) {
        engine.advance();
      } else {
        engine.continueRun();
      }
      syncDebugCursor();
    });
    topbarEl.querySelector("#dw-pause")?.addEventListener("click", () => engine.pause());
    topbarEl.querySelector("#dw-back")?.addEventListener("click", () => { engine.stepBack(); syncDebugCursor(); });
    topbarEl.querySelector("#dw-stop")?.addEventListener("click", () => { engine.stop(); syncDebugCursor(); });
    topbarEl.querySelector("#dw-shot")?.addEventListener("click", () => renderer.captureStagePng(engine.state));
    topbarEl.querySelector("#dw-audio-sync")?.addEventListener("change", (e) => bridge.setAudioSync(e.target.checked));
    topbarEl.querySelector("#dw-focus")?.addEventListener("click", () => {
      focusMode = !focusMode;
      shellEl.classList.toggle("focus-mode", focusMode);
      renderTopbar();
    });
    topbarEl.querySelector("#dw-steam-run")?.addEventListener("click", runSteamTest);
  }

  async function runSteamTest() {
    if (steamRunning || !store.state.story) return;
    steamRunning = true;
    activeRightTab = "errors";
    renderAll();
    actions.toast("正在生成独立副本并启动 Steam 实机测试...", "info");
    try {
      lastSteamReport = await bridge.runSteamTest(store.state.story, store.state.storyId || "demo", [0, 0]);
      actions.toast(lastSteamReport.ok ? `Steam 实机测试通过 (${lastSteamReport.exitStatus})` : `Steam 实机异常：${lastSteamReport.error || lastSteamReport.exitStatus}`, lastSteamReport.ok ? "ok" : "error");
    } catch (err) {
      lastSteamReport = { ok: false, error: err.message };
      actions.toast(`Steam 实机失败：${err.message}`, "error");
    } finally {
      steamRunning = false;
      renderAll();
    }
  }

  function renderFlowList() {
    const script = store.state.story?.script || [];
    const curIdx = engine.state.currentNodeIndex;
    flowListEl.innerHTML = script.map((n, i) => {
      const bp = store.hasBreakpoint(i);
      const summary = n.type === "say" ? `${n.speaker || ""}: ${(n.text || "").slice(0, 14)}`
        : n.type === "narrate" ? (n.text || "").slice(0, 18)
          : n.type === "label" ? `*${n.name}` : (n.src || n.target || n.var || n.title || n.effect || "");
      return `
        <div class="dw-flow-row ${i === curIdx ? "active" : ""} ${bp ? "bp" : ""}" data-dw-row="${i}">
          <span class="dw-flow-num" data-dw-bp="${i}" title="切换断点">${bp ? "●" : ""}${i + 1}</span>
          <span style="font-family:var(--font-mono);font-size:10px;color:var(--text-dim);">${esc(n.type)}</span>
          <span style="flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${esc(summary)}</span>
        </div>
      `;
    }).join("");
    flowListEl.querySelectorAll("[data-dw-bp]").forEach((el) => {
      el.addEventListener("click", (e) => {
        e.stopPropagation();
        store.toggleBreakpoint(Number(el.dataset.dwBp));
        engine.setBreakpoints(currentBps());
        renderFlowList();
        renderRightPanel();
      });
    });
    flowListEl.querySelectorAll("[data-dw-row]").forEach((el) => {
      el.addEventListener("click", () => {
        const idx = Number(el.dataset.dwRow);
        engine.loadStory(store.state.story, {}, currentBps());
        engine.startFromNode(idx);
        syncDebugCursor();
      });
    });
    flowListEl.querySelector(".dw-flow-row.active")?.scrollIntoView({ block: "nearest" });
  }

  function renderRightPanel() {
    const st = engine.state;
    const tabs = [
      { key: "vars", label: "变量" },
      { key: "decisions", label: "决策" },
      { key: "breakpoints", label: `断点(${currentBps().length})` },
      { key: "errors", label: `错误/实机(${st.errors.length})` },
    ];
    rightTabsEl.innerHTML = tabs.map((t) => `<button class="diag-tab ${activeRightTab === t.key ? "active" : ""}" data-dw-rtab="${t.key}">${esc(t.label)}</button>`).join("");
    rightTabsEl.querySelectorAll("[data-dw-rtab]").forEach((b) => {
      b.addEventListener("click", () => {
        activeRightTab = b.dataset.dwRtab;
        renderRightPanel();
      });
    });

    if (activeRightTab === "vars") {
      const locals = Object.entries(st.variables?.local || {});
      rightBodyEl.innerHTML = `
        <div style="font-size:11px;color:var(--text-dim);margin-bottom:6px;">可直接修改运行中变量值并回车生效：</div>
        <table class="data-table">
          <thead><tr><th>变量</th><th>运行值</th></tr></thead>
          <tbody>
            ${locals.map(([k, v]) => `
              <tr>
                <td style="font-family:var(--font-mono);color:var(--accent);">${esc(k)}</td>
                <td><input type="text" data-dw-var-edit="${esc(k)}" value="${esc(typeof v === "string" ? v : JSON.stringify(v))}" style="width:100%;padding:2px 5px;font-size:11px;font-family:var(--font-mono);" /></td>
              </tr>
            `).join("") || '<tr><td colspan="2" style="color:var(--text-dim);">无变量</td></tr>'}
          </tbody>
        </table>
        <div class="prop-group-title" style="margin-top:12px;">最近变量变化 (${st.variableChanges.length})</div>
        <div class="pv-mini-list">
          ${st.variableChanges.slice(0, 12).map((c) => `<div>#${c.step} <code>${esc(c.var)}</code>: ${esc(JSON.stringify(c.before))} → <strong>${esc(JSON.stringify(c.after))}</strong></div>`).join("") || '<span style="color:var(--text-dim);">暂无</span>'}
        </div>
      `;
      rightBodyEl.querySelectorAll("[data-dw-var-edit]").forEach((inp) => {
        inp.addEventListener("change", () => {
          const name = inp.dataset.dwVarEdit;
          let val = inp.value;
          try { val = JSON.parse(inp.value); } catch {}
          st.variables.local[name] = val;
          actions.toast(`运行变量 ${name} 已设为 ${JSON.stringify(val)}`, "ok");
        });
      });
    } else if (activeRightTab === "decisions") {
      const ch = st.currentChoices;
      rightBodyEl.innerHTML = ch ? `
        <div class="prop-group-title">当前等待选择</div>
        <div style="font-size:12px;margin-bottom:8px;">${esc(ch.prompt || "")}</div>
        <div style="display:flex;flex-direction:column;gap:5px;">
          ${ch.options.map((o, oi) => `<button class="btn btn-sm" data-dw-opt="${oi}" ${o.enabled ? "" : "disabled"}>${oi + 1}. ${esc(o.text)} → *${esc(o.target || "顺序")}</button>`).join("")}
        </div>
      ` : `<div class="empty-hint">当前未停在选项分支处。</div>`;
      rightBodyEl.querySelectorAll("[data-dw-opt]").forEach((b) => {
        b.addEventListener("click", () => { engine.selectChoice(Number(b.dataset.dwOpt)); syncDebugCursor(); });
      });
    } else if (activeRightTab === "breakpoints") {
      const bps = currentBps();
      rightBodyEl.innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
          <span style="font-size:11.5px;color:var(--text-muted);">仅保存于 story.editor.json</span>
          <button id="dw-bp-clear" class="btn btn-xs btn-danger" ${bps.length === 0 ? "disabled" : ""}>清空</button>
        </div>
        <div class="pv-mini-list">
          ${bps.map((uid) => `<div style="display:flex;justify-content:space-between;align-items:center;padding:3px 0;"><span>● <code>${esc(uid)}</code></span><button class="btn btn-xs" data-dw-bp-del="${esc(uid)}">移除</button></div>`).join("") || '<div class="empty-hint">暂无断点</div>'}
        </div>
      `;
      rightBodyEl.querySelector("#dw-bp-clear")?.addEventListener("click", () => {
        store.clearBreakpoints(); engine.setBreakpoints([]); renderAll();
      });
      rightBodyEl.querySelectorAll("[data-dw-bp-del]").forEach((b) => {
        b.addEventListener("click", () => {
          store.removeBreakpointUid(b.dataset.dwBpDel); engine.setBreakpoints(currentBps()); renderAll();
        });
      });
    } else {
      rightBodyEl.innerHTML = `
        <div class="prop-group-title">模拟运行错误 (${st.errors.length})</div>
        <div class="pv-mini-list" style="margin-bottom:10px;">
          ${st.errors.map((er) => `
            <div style="border:1px solid var(--err);border-radius:6px;padding:6px 8px;margin-bottom:5px;">
              <div style="color:var(--err);font-weight:600;">${esc(er.code)} (#${er.nodeIndex + 1})</div>
              <div>${esc(er.message)}</div>
              <button class="btn btn-xs" style="margin-top:4px;" data-dw-err-jump="${er.nodeIndex}" data-dw-err-field="${esc(er.field)}">定位并修复</button>
            </div>
          `).join("") || '<div style="color:var(--ok);">✓ 无模拟运行错误</div>'}
        </div>
        <div class="prop-group-title">Steam 实机报告</div>
        ${steamRunning
          ? `<div class="empty-hint">正在运行独立副本 Steam 实机测试...</div>`
          : lastSteamReport
            ? `<div class="pv-steam-report">
                <div>状态：<span class="badge ${lastSteamReport.ok ? "badge-ok" : "badge-err"}">${lastSteamReport.ok ? "通过" : "异常"}</span> ${esc(lastSteamReport.exitStatus || "")}</div>
                <div>耗时：${esc(lastSteamReport.durationSec ?? 0)}s</div>
                ${lastSteamReport.error ? `<div style="color:var(--err);">${esc(lastSteamReport.error)}</div>` : ""}
                <pre class="json-preview" style="max-height:140px;overflow:auto;background:var(--bg-input);padding:6px;border-radius:5px;margin-top:6px;">${esc((lastSteamReport.executionLog || []).slice(-25).join("\n"))}</pre>
              </div>`
            : `<div class="empty-hint">点击顶栏「Steam 实机测试」运行独立副本验证。</div>`}
      `;
      rightBodyEl.querySelectorAll("[data-dw-err-jump]").forEach((b) => {
        b.addEventListener("click", () => {
          store.state.highlightErrorField = { nodeIndex: Number(b.dataset.dwErrJump), field: b.dataset.dwErrField || "" };
          store.selectNode(Number(b.dataset.dwErrJump), "focusNode");
          store.setModule("script");
        });
      });
    }
  }

  function renderTimeline() {
    const trace = engine.state.executionTrace || [];
    const dialogueTypes = new Set(["say", "narrate", "choice"]);
    const visualTypes = new Set(["background", "transition", "character", "expression", "audio", "sound", "voice"]);
    const filtered = trace.filter((tr) => {
      if (tlFilter === "dialogue") return dialogueTypes.has(tr.type);
      if (tlFilter === "visual") return visualTypes.has(tr.type);
      if (tlFilter === "logic") return !dialogueTypes.has(tr.type) && !visualTypes.has(tr.type);
      return true;
    });

    tlHeadEl.innerHTML = `
      <strong>OP 时间轴 (${filtered.length} / ${trace.length})</strong>
      <div class="lg-seg">
        <button data-tlf="all" class="${tlFilter === "all" ? "active" : ""}">全部</button>
        <button data-tlf="dialogue" class="${tlFilter === "dialogue" ? "active" : ""}">对话</button>
        <button data-tlf="visual" class="${tlFilter === "visual" ? "active" : ""}">演出音画</button>
        <button data-tlf="logic" class="${tlFilter === "logic" ? "active" : ""}">逻辑</button>
      </div>
    `;
    tlHeadEl.querySelectorAll("[data-tlf]").forEach((b) => {
      b.addEventListener("click", () => { tlFilter = b.dataset.tlf; renderTimeline(); });
    });

    tlTrackEl.innerHTML = filtered.slice(-80).map((tr) => `
      <div class="dw-tl-chip ${tr.error ? "has-err" : ""}" data-tl-idx="${tr.nodeIndex}" title="点击跳回剧本编辑该行">
        <div style="display:flex;justify-content:space-between;gap:4px;">
          <strong style="font-family:var(--font-mono);color:var(--accent);font-size:10px;">${esc(tr.type)}</strong>
          <span style="font-size:9.5px;color:var(--text-dim);">#${tr.nodeIndex + 1}</span>
        </div>
        <span style="font-size:10px;color:var(--text-muted);">${esc(tr.target || tr.result)}</span>
      </div>
    `).join("") || '<span style="font-size:11px;color:var(--text-dim);">尚无执行轨迹</span>';

    tlTrackEl.querySelectorAll("[data-tl-idx]").forEach((el) => {
      el.addEventListener("click", () => {
        store.selectNode(Number(el.dataset.tlIdx), "focusNode");
        store.setModule("script");
      });
    });
    tlTrackEl.scrollLeft = tlTrackEl.scrollWidth;
  }

  function renderAll() {
    renderTopbar();
    renderFlowList();
    renderRightPanel();
    renderTimeline();
    const st = engine.state;
    audioBarEl.innerHTML = `
      <span>BGM: <code>${esc(st.bgmState.src || "无")}</code> (${esc(st.bgmState.state)} ${st.bgmState.volume}%)</span>
      <span>Voice: <code>${esc(st.voiceState.src || "无")}</code></span>
      <span>SE: <code>${esc(st.seState.lastSrc || "无")}</code></span>
    `;
    renderer?.render(st);
    bridge.syncAudioIfEnabled(st.bgmState);
  }

  engine.subscribe(() => {
    if (store.state.activeModule === "debug") renderAll();
  });

  return { open, engine, runSteamTest };
}
