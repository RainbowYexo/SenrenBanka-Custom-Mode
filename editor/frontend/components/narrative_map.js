// LetsGal Studio Narrative Map & Blueprint Workspace
// 5 Sub-views: Story Map | Blueprint (node_workspace.js) | Variables | Route Analysis | Static Check
import { analyzeNarrative } from "../js/script_model.js";
import { mountNodeWorkspace } from "./node_workspace.js";

function esc(s) {
  return String(s ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function edgeColor(kind) {
  if (kind === "choice") return "#a78bfa";
  if (kind === "if_true") return "#10b981";
  if (kind === "if_false") return "#f43f5e";
  if (kind === "jump") return "#38bdf8";
  return "#64748b";
}

export function mountNarrativeMap(rootEl, store, actions) {
  let bpMounted = false;
  let bpShell = null;
  let mapPan = { x: 40, y: 40, zoom: 1.0 };
  const sectionOffsets = new Map(); // sec.id -> { x, y } user-dragged custom coordinates

  function ensureShell() {
    rootEl.innerHTML = `
      <div class="nm-shell">
        <nav class="nm-rail" id="nm-rail"></nav>
        <div class="nm-body" id="nm-body">
          <div id="nm-content" style="flex:1;min-height:0;display:flex;flex-direction:column;overflow:hidden;"></div>
          <div id="nm-bp-host" class="bp-host hidden">
            <div id="canvas-toolbar" class="canvas-toolbar"></div>
            <div id="canvas-viewport" class="canvas-viewport">
              <div id="canvas-stage" class="canvas-world">
                <svg id="canvas-edges-svg" class="canvas-edges-svg" xmlns="http://www.w3.org/2000/svg"></svg>
                <div id="canvas-nodes-layer" class="canvas-nodes-layer"></div>
              </div>
              <div id="canvas-marquee" class="canvas-marquee hidden"></div>
              <div id="canvas-minimap" class="canvas-minimap" title="点击或拖动以快速导航画布">
                <svg id="minimap-svg" xmlns="http://www.w3.org/2000/svg"></svg>
              </div>
              <div id="canvas-hint" class="canvas-hint">滚轮缩放 · 中键/空白拖动平移 · Shift+拖动框选 · 右侧圆点拖至左侧圆点连线</div>
            </div>
          </div>
        </div>
      </div>
    `;
    bpShell = rootEl.querySelector("#nm-bp-host");
  }

  ensureShell();
  const railEl = rootEl.querySelector("#nm-rail");
  const contentEl = rootEl.querySelector("#nm-content");

  function renderRail() {
    const sv = store.state.mapSubView || "story_map";
    const errCnt = store.state.validation?.errorCount ?? 0;
    const tabs = [
      { id: "story_map", icon: "🗺", label: "故事地图" },
      { id: "blueprint", icon: "⑂", label: "节点蓝图" },
      { id: "variables", icon: "(x)", label: "变量管理" },
      { id: "analysis", icon: "📊", label: "路线分析" },
      { id: "check", icon: errCnt > 0 ? "⚠" : "✓", label: errCnt > 0 ? `检查(${errCnt})` : "剧情检查" },
    ];
    railEl.innerHTML = tabs.map((t) => `
      <button class="nm-rail-btn ${sv === t.id ? "active" : ""}" data-nmv="${t.id}">
        <span style="font-size:16px;">${t.icon}</span>
        <span>${esc(t.label)}</span>
      </button>
    `).join("");
    railEl.querySelectorAll("[data-nmv]").forEach((b) => {
      b.addEventListener("click", () => {
        store.state.mapSubView = b.dataset.nmv;
        render();
      });
    });
  }

  function renderStoryMap(analysis) {
    const { sections, sectionEdges, stats } = analysis;
    const colW = 248;
    const rowH = 128;
    // Simple layered BFS layout
    const depth = new Map();
    const entry = sections.find((s) => s.isEntry) || sections[0];
    if (entry) {
      depth.set(entry.id, 0);
      const q = [entry.id];
      while (q.length > 0) {
        const cid = q.shift();
        const d = depth.get(cid);
        for (const e of sectionEdges.filter((x) => x.from === cid)) {
          if (!depth.has(e.to)) {
            depth.set(e.to, d + 1);
            q.push(e.to);
          }
        }
      }
    }
    const layers = new Map();
    sections.forEach((s, si) => {
      const d = depth.has(s.id) ? depth.get(s.id) : si;
      if (!layers.has(d)) layers.set(d, []);
      layers.get(d).push(s);
    });
    const coords = new Map();
    const sortedDepths = Array.from(layers.keys()).sort((a, b) => a - b);
    sortedDepths.forEach((d, li) => {
      const group = layers.get(d);
      group.forEach((s, gi) => {
        const custom = sectionOffsets.get(s.id);
        coords.set(s.id, custom ? { x: custom.x, y: custom.y } : { x: 40 + li * colW, y: 40 + gi * rowH });
      });
    });

    const nodeW = 192;
    const nodeH = 82;
    const buildEdgesSvg = () => sectionEdges.map((e) => {
      const a = coords.get(e.from);
      const b = coords.get(e.to);
      if (!a || !b) return "";
      const x1 = a.x + nodeW;
      const y1 = a.y + nodeH / 2;
      const x2 = b.x;
      const y2 = b.y + nodeH / 2;
      const dx = Math.max(40, Math.abs(x2 - x1) * 0.5);
      const dash = e.kind === "flow" ? "" : e.kind === "choice" ? "6 4" : "4 3";
      const col = edgeColor(e.kind);
      return `<path d="M ${x1} ${y1} C ${x1 + dx} ${y1}, ${x2 - dx} ${y2}, ${x2} ${y2}" fill="none" stroke="${col}" stroke-width="${e.kind === "flow" ? 2.4 : 2}" stroke-dasharray="${dash}" opacity="0.88" />`;
    }).join("");
    const edgesSvg = buildEdgesSvg();

    const cardsHtml = sections.map((s) => {
      const p = coords.get(s.id) || { x: 40, y: 40 };
      const borderCol = s.endingTitles.length > 0 ? "var(--err)" : s.isEntry ? "var(--accent)" : s.hasChoice ? "var(--purple)" : "var(--border-strong)";
      return `
        <div class="node-card" data-sm-id="${esc(s.id)}" data-sm-start="${s.startIndex}" style="left:${p.x}px;top:${p.y}px;width:${nodeW}px;border-left-color:${borderCol};cursor:grab;" title="拖动移动卡片 · 双击跳转至剧本编辑">
          <div class="node-head">
            <span class="node-type" style="color:${borderCol};">${s.isEntry ? "入口" : s.endingTitles.length > 0 ? "结局" : s.hasChoice ? "分支" : "段落"}</span>
            <span class="node-idx">${s.nodeCount} 块</span>
          </div>
          <div style="font-size:12.5px;font-weight:700;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">*${esc(s.title)}</div>
          <div style="font-size:10.5px;color:var(--text-muted);margin-top:4px;display:flex;gap:5px;flex-wrap:wrap;">
            <span>${s.wordCount} 字</span>
            ${!s.reachable ? `<span style="color:var(--warn);">不可达</span>` : ""}
            ${s.endingTitles.length > 0 ? `<span style="color:var(--err);">${esc(s.endingTitles[0])}</span>` : ""}
          </div>
        </div>
      `;
    }).join("");

    contentEl.innerHTML = `
      <div class="canvas-toolbar">
        <span class="canvas-title">故事地图（${stats.sectionCount} 段 · ${stats.endingCount} 结局 · ${stats.totalWords} 字）</span>
        <span style="font-size:11px;color:var(--text-muted);">拖动空白平移 · 滚轮缩放 · 拖动卡片重排 · 双击直达剧本</span>
        <div style="margin-left:auto;display:flex;gap:4px;">
          <button id="sm-zoom-out" class="btn btn-xs">－</button>
          <span id="sm-zoom-lbl" class="badge badge-muted">${Math.round(mapPan.zoom * 100)}%</span>
          <button id="sm-zoom-in" class="btn btn-xs">＋</button>
          <button id="sm-fit" class="btn btn-xs">适应全部</button>
          <button id="sm-reset" class="btn btn-xs">复位布局</button>
        </div>
      </div>
      <div class="nm-canvas-wrap" id="sm-viewport">
        <div id="sm-world" style="position:absolute;top:0;left:0;transform:translate(${mapPan.x}px,${mapPan.y}px) scale(${mapPan.zoom});transform-origin:0 0;">
          <svg id="sm-edges-svg" style="position:absolute;top:0;left:0;width:1px;height:1px;overflow:visible;pointer-events:none;">${edgesSvg}</svg>
          ${cardsHtml}
        </div>
        <div class="nm-legend">
          <div class="nm-leg-row"><span class="nm-leg-line" style="background:#64748b;"></span>顺序主干</div>
          <div class="nm-leg-row"><span class="nm-leg-line" style="border-top:2px dashed #a78bfa;"></span>选项分支</div>
          <div class="nm-leg-row"><span class="nm-leg-line" style="border-top:2px dashed #10b981;"></span>条件 True</div>
          <div class="nm-leg-row"><span class="nm-leg-line" style="border-top:2px dashed #f43f5e;"></span>条件 False / 默认</div>
          <div class="nm-leg-row"><span class="nm-leg-line" style="border-top:2px dashed #38bdf8;"></span>跳转 Jump</div>
        </div>
      </div>
    `;

    const vp = contentEl.querySelector("#sm-viewport");
    const world = contentEl.querySelector("#sm-world");
    const edgesSvgEl = contentEl.querySelector("#sm-edges-svg");
    const apply = () => {
      world.style.transform = `translate(${mapPan.x}px,${mapPan.y}px) scale(${mapPan.zoom})`;
      const zl = contentEl.querySelector("#sm-zoom-lbl");
      if (zl) zl.textContent = `${Math.round(mapPan.zoom * 100)}%`;
    };
    const fitAll = () => {
      if (!vp || coords.size === 0) return;
      let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
      for (const p of coords.values()) {
        if (p.x < minX) minX = p.x;
        if (p.y < minY) minY = p.y;
        if (p.x + nodeW > maxX) maxX = p.x + nodeW;
        if (p.y + nodeH > maxY) maxY = p.y + nodeH;
      }
      const pad = 44;
      const bw = Math.max(100, maxX - minX + pad * 2);
      const bh = Math.max(100, maxY - minY + pad * 2);
      const vw = vp.clientWidth || 900;
      const vh = vp.clientHeight || 540;
      const z = Math.max(0.3, Math.min(1.3, Math.min(vw / bw, vh / bh)));
      mapPan.zoom = Number(z.toFixed(3));
      mapPan.x = Math.round((vw - bw * z) / 2 - (minX - pad) * z);
      mapPan.y = Math.round((vh - bh * z) / 2 - (minY - pad) * z);
      apply();
    };

    contentEl.querySelector("#sm-zoom-in")?.addEventListener("click", () => { mapPan.zoom = Math.min(2.0, Number((mapPan.zoom + 0.15).toFixed(3))); apply(); });
    contentEl.querySelector("#sm-zoom-out")?.addEventListener("click", () => { mapPan.zoom = Math.max(0.3, Number((mapPan.zoom - 0.15).toFixed(3))); apply(); });
    contentEl.querySelector("#sm-fit")?.addEventListener("click", fitAll);
    contentEl.querySelector("#sm-reset")?.addEventListener("click", () => {
      sectionOffsets.clear();
      mapPan = { x: 40, y: 40, zoom: 1.0 };
      render();
    });

    // Wheel zoom centered on cursor
    vp?.addEventListener("wheel", (e) => {
      e.preventDefault();
      const rect = vp.getBoundingClientRect();
      const mx = e.clientX - rect.left;
      const my = e.clientY - rect.top;
      const oldZ = mapPan.zoom;
      const factor = e.deltaY < 0 ? 1.12 : 0.89;
      const newZ = Math.max(0.3, Math.min(2.0, Number((oldZ * factor).toFixed(3))));
      if (newZ === oldZ) return;
      mapPan.x = Math.round(mx - ((mx - mapPan.x) / oldZ) * newZ);
      mapPan.y = Math.round(my - ((my - mapPan.y) / oldZ) * newZ);
      mapPan.zoom = newZ;
      apply();
    }, { passive: false });

    // Background drag pan (left or middle button)
    vp?.addEventListener("pointerdown", (e) => {
      if (e.target.closest(".node-card") && e.button !== 1) return;
      if (e.button !== 0 && e.button !== 1) return;
      e.preventDefault();
      const sx = e.clientX, sy = e.clientY, ox = mapPan.x, oy = mapPan.y;
      vp.classList.add("is-panning");
      const onMove = (ev) => {
        mapPan.x = Math.round(ox + ev.clientX - sx);
        mapPan.y = Math.round(oy + ev.clientY - sy);
        apply();
      };
      const onUp = () => {
        vp.classList.remove("is-panning");
        window.removeEventListener("pointermove", onMove);
        window.removeEventListener("pointerup", onUp);
      };
      window.addEventListener("pointermove", onMove);
      window.addEventListener("pointerup", onUp);
    });

    // Card drag move + double-click jump
    contentEl.querySelectorAll("[data-sm-id]").forEach((c) => {
      const sid = c.dataset.smId;
      c.addEventListener("pointerdown", (e) => {
        if (e.button !== 0) return;
        e.stopPropagation();
        e.preventDefault();
        const orig = coords.get(sid) || { x: 40, y: 40 };
        const sx = e.clientX, sy = e.clientY;
        let dragged = false;
        c.style.cursor = "grabbing";
        const onMove = (ev) => {
          const dx = (ev.clientX - sx) / mapPan.zoom;
          const dy = (ev.clientY - sy) / mapPan.zoom;
          if (!dragged && Math.hypot(ev.clientX - sx, ev.clientY - sy) > 4) dragged = true;
          if (!dragged) return;
          const nx = Math.round(orig.x + dx);
          const ny = Math.round(orig.y + dy);
          coords.set(sid, { x: nx, y: ny });
          sectionOffsets.set(sid, { x: nx, y: ny });
          c.style.left = `${nx}px`;
          c.style.top = `${ny}px`;
          if (edgesSvgEl) edgesSvgEl.innerHTML = buildEdgesSvg();
        };
        const onUp = () => {
          c.style.cursor = "grab";
          window.removeEventListener("pointermove", onMove);
          window.removeEventListener("pointerup", onUp);
        };
        window.addEventListener("pointermove", onMove);
        window.addEventListener("pointerup", onUp);
      });
      c.addEventListener("dblclick", () => {
        store.selectNode(Number(c.dataset.smStart), "focusNode");
        store.setModule("script");
      });
    });
  }

  function renderVariables(analysis) {
    const vars = analysis.variables;
    contentEl.innerHTML = `
      <div style="padding:18px 24px;overflow-y:auto;flex:1;">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
          <h3 style="margin:0;">变量管理 (${vars.length})</h3>
          <button id="vm-add-var" class="btn btn-sm btn-primary">+ 新增初始变量</button>
        </div>
        <div class="st-card" style="padding:0;overflow:hidden;">
          <table class="data-table">
            <thead><tr><th>作用域</th><th>变量名</th><th>初始值</th><th>写入处</th><th>读取处</th><th>操作</th></tr></thead>
            <tbody>
              ${vars.map((v) => `
                <tr>
                  <td><span class="badge badge-muted">${esc(v.scope)}</span></td>
                  <td style="font-family:var(--font-mono);color:var(--accent);font-weight:600;">${esc(v.name)}</td>
                  <td style="font-family:var(--font-mono);">${v.defined ? esc(JSON.stringify(v.initialValue)) : '<span style="color:var(--text-dim);">未初始化</span>'}</td>
                  <td>${v.writers.map((idx) => `<span class="lg-pill clickable" data-vm-jump="${idx}">#${idx + 1}</span>`).join(" ") || "-"}</td>
                  <td>${v.readers.map((idx) => `<span class="lg-pill clickable" data-vm-jump="${idx}">#${idx + 1}</span>`).join(" ") || "-"}</td>
                  <td>
                    ${v.scope === "local" && v.defined ? `<button class="btn btn-xs btn-danger" data-vm-del="${esc(v.name)}">删除</button>` : ""}
                  </td>
                </tr>
              `).join("") || '<tr><td colspan="6" style="text-align:center;color:var(--text-dim);padding:18px;">暂无变量</td></tr>'}
            </tbody>
          </table>
        </div>
      </div>
    `;
    contentEl.querySelectorAll("[data-vm-jump]").forEach((p) => {
      p.addEventListener("click", () => {
        store.selectNode(Number(p.dataset.vmJump), "focusNode");
        store.setModule("script");
      });
    });
    contentEl.querySelectorAll("[data-vm-del]").forEach((b) => {
      b.addEventListener("click", () => {
        const name = b.dataset.vmDel;
        store.updateStoryVariables((bag) => { delete bag[name]; }, `删除变量 ${name}`);
        actions.toast(`已删除变量 ${name}`, "info");
        render();
      });
    });
    contentEl.querySelector("#vm-add-var")?.addEventListener("click", () => {
      const name = window.prompt("输入新变量名（英文/数字/下划线）:");
      if (!name || !name.trim()) return;
      const rawVal = window.prompt("输入初始值（JSON 字面量，如 0、false、\"text\"）:", "0");
      let val = 0;
      try { val = JSON.parse(rawVal ?? "0"); } catch { val = rawVal ?? ""; }
      store.updateStoryVariables((bag) => { bag[name.trim()] = val; }, `新增变量 ${name.trim()}`);
      actions.toast(`已添加变量 ${name.trim()}`, "ok");
      render();
    });
  }

  function renderAnalysis(analysis) {
    const { branches, endings, stats } = analysis;
    contentEl.innerHTML = `
      <div style="padding:18px 24px;overflow-y:auto;flex:1;">
        <h3 style="margin:0 0 12px;">路线与结局分析</h3>
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin-bottom:16px;">
          <div class="st-card" style="margin:0;"><div style="font-size:11px;color:var(--text-dim);">总字数</div><div style="font-size:20px;font-weight:700;">${stats.totalWords}</div></div>
          <div class="st-card" style="margin:0;"><div style="font-size:11px;color:var(--text-dim);">章节/段落</div><div style="font-size:20px;font-weight:700;">${stats.reachableCount} / ${stats.sectionCount}</div></div>
          <div class="st-card" style="margin:0;"><div style="font-size:11px;color:var(--text-dim);">分支节点</div><div style="font-size:20px;font-weight:700;color:var(--purple);">${stats.branchCount}</div></div>
          <div class="st-card" style="margin:0;"><div style="font-size:11px;color:var(--text-dim);">结局数</div><div style="font-size:20px;font-weight:700;color:var(--err);">${stats.endingCount}</div></div>
        </div>

        <div class="st-card">
          <div style="font-weight:700;margin-bottom:8px;">结局追踪 (${endings.length})</div>
          ${endings.map((e) => `
            <div class="lg-prov-row">
              <div>
                <strong>${esc(e.title)}</strong> <span class="badge badge-muted">${esc(e.endingId)}</span>
                <span class="badge ${e.reachable ? "badge-ok" : "badge-warn"}">${e.reachable ? "入口可达" : "未连接"}</span>
                <div class="lg-prov-meta">所在段: *${esc(e.sectionLabel)} · 节点 #${e.nodeIndex + 1}</div>
              </div>
              <button class="btn btn-xs" data-an-jump="${e.nodeIndex}">定位</button>
            </div>
          `).join("") || '<div class="empty-hint">暂无结局节点</div>'}
        </div>

        <div class="st-card">
          <div style="font-weight:700;margin-bottom:8px;">分支索引 (${branches.length})</div>
          <table class="data-table">
            <thead><tr><th>块</th><th>类型</th><th>所属段</th><th>摘要</th><th>目标</th></tr></thead>
            <tbody>
              ${branches.map((b) => `
                <tr>
                  <td><span class="lg-pill clickable" data-an-jump="${b.nodeIndex}">#${b.nodeIndex + 1}</span></td>
                  <td><span class="badge ${b.type === "choice" ? "badge-purple" : "badge-warn"}">${esc(b.type)}</span></td>
                  <td>*${esc(b.sectionLabel)}</td>
                  <td>${esc(b.summary)}</td>
                  <td>${b.options.map((o) => `<span class="badge badge-muted" style="margin-right:3px;">${esc(o.text)}→${esc(o.target || "顺序")}</span>`).join("")}</td>
                </tr>
              `).join("") || '<tr><td colspan="5" style="text-align:center;color:var(--text-dim);">无分支</td></tr>'}
            </tbody>
          </table>
        </div>
      </div>
    `;
    contentEl.querySelectorAll("[data-an-jump]").forEach((b) => {
      b.addEventListener("click", () => {
        store.selectNode(Number(b.dataset.anJump), "focusNode");
        store.setModule("script");
      });
    });
  }

  function renderCheck() {
    const val = store.state.validation;
    const items = [...(val?.errors || []), ...(val?.warnings || [])];
    contentEl.innerHTML = `
      <div style="padding:18px 24px;overflow-y:auto;flex:1;">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
          <h3 style="margin:0;">剧情检查 (${val?.errorCount ?? 0} 错误 / ${val?.warningCount ?? 0} 警告)</h3>
          <button id="nm-btn-check" class="btn btn-sm btn-primary">重新运行校验</button>
        </div>
        <div class="st-card" style="padding:0;overflow:hidden;">
          ${items.length === 0
            ? `<div style="padding:26px;text-align:center;color:var(--ok);font-weight:600;">✓ 校验通过：0 错误，0 警告。</div>`
            : items.map((d) => `
                <div class="diag-item" data-chk-jump="${d.nodeIndex ?? ""}">
                  <span class="badge ${d.severity === "error" ? "badge-err" : "badge-warn"}">${esc(d.severity.toUpperCase())}</span>
                  <span style="font-family:var(--font-mono);color:var(--gold);">${esc(d.code)}</span>
                  <span style="flex:1;">${esc(d.message)}</span>
                  ${d.nodeIndex !== null && d.nodeIndex !== undefined ? `<span class="badge badge-muted">#${d.nodeIndex + 1}</span>` : ""}
                </div>
              `).join("")}
        </div>
      </div>
    `;
    contentEl.querySelector("#nm-btn-check")?.addEventListener("click", () => actions.runValidate());
    contentEl.querySelectorAll("[data-chk-jump]").forEach((el) => {
      el.addEventListener("click", () => {
        if (el.dataset.chkJump !== "") {
          store.selectNode(Number(el.dataset.chkJump), "focusNode");
          store.setModule("script");
        }
      });
    });
  }

  function render() {
    renderRail();
    const sv = store.state.mapSubView || "story_map";
    const isBp = sv === "blueprint";
    contentEl.classList.toggle("hidden", isBp);
    bpShell.classList.toggle("hidden", !isBp);

    if (isBp) {
      if (!bpMounted) {
        bpMounted = true;
        mountNodeWorkspace(
          bpShell.querySelector("#canvas-toolbar"),
          bpShell.querySelector("#canvas-viewport"),
          bpShell.querySelector("#canvas-stage"),
          store,
          actions
        );
      } else {
        requestAnimationFrame(() => store.emit("layout"));
      }
      return;
    }

    const analysis = analyzeNarrative(store.state.story);
    if (sv === "story_map") renderStoryMap(analysis);
    else if (sv === "variables") renderVariables(analysis);
    else if (sv === "analysis") renderAnalysis(analysis);
    else if (sv === "check") renderCheck();
  }

  store.subscribe((_s, reason) => {
    if (reason === "layoutDrag" || reason === "viewportPan" || reason === "inlineEdit" || reason === "catalog" || reason === "assets" || reason === "favorites" || reason === "recent") return;
    if (store.state.activeModule !== "map" && reason !== "moduleChange") return;
    if (store.state.mapSubView === "blueprint" && bpMounted && reason !== "moduleChange") return;
    render();
  });

  render();
}
