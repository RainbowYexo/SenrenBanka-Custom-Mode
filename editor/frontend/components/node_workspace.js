// Center workspace: Full SVG Bezier Visual Story Node Editor (Stage 5-2)
import {
  ALL_NODE_TYPES,
  NODE_TYPE_META,
  canBindAssetToNode,
  computeEdges,
  getNodeMeta,
  getNodeOutputPorts,
  getNodeUid,
  validateConnection,
} from "../js/graph_model.js";

function esc(s) {
  return String(s ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function summarizeNode(node) {
  if (!node) return "";
  switch (node.type) {
    case "say": return `${node.speaker || node.charId || "？"}：${node.text || ""}`;
    case "narrate": return node.text || "";
    case "label": return `标签 *${node.name || ""}`;
    case "background": return `${node.isCg ? "[CG] " : ""}${node.src || node.color || ""}`;
    case "character": return `${node.action || "show"} ${node.charId || ""} ${node.expression ? `(${node.expression})` : ""}`;
    case "expression": return `${node.charId || ""} → ${node.expression || ""}`;
    case "audio": return `BGM ${node.action || "play"} ${node.src || ""}`;
    case "sound": return `SE ${node.action || "play"} ${node.src || ""}`;
    case "voice": return `VOICE ${node.character || ""} ${node.src || ""}`;
    case "transition": return `${node.effect || ""} ${node.src || ""} (${node.duration ?? 0}ms)`;
    case "wait": return `等待 ${node.mode || "timeout"} ${node.duration ?? node.ms ?? 0}ms`;
    case "set": return `${node.var || ""} ${node.op || "="} ${JSON.stringify(node.value ?? node.valueVar ?? "")}`;
    case "if": return Array.isArray(node.branches) ? `条件分支 (${node.branches.length} 条 + 默认)` : "单条件分支 (then/else)";
    case "choice": return `${node.prompt || "分支选择"} (${(node.options || []).length} 项)`;
    case "jump": return `跳转 → ${node.target || "(未设置)"}`;
    case "end": return `结局：${node.title || node.endingId || ""}`;
    default: return JSON.stringify(node);
  }
}

const CREATE_GROUPS = [
  { label: "流程控制", types: ["label", "choice", "if", "jump", "set", "end"] },
  { label: "对话演出", types: ["say", "narrate", "wait", "transition"] },
  { label: "画面角色", types: ["background", "character", "expression"] },
  { label: "音频",     types: ["audio", "sound", "voice"] },
];

function bezierPath(x1, y1, x2, y2, isBackEdge = false) {
  if (isBackEdge || x2 < x1 - 40) {
    // Route smoothly below/above for back-references or right-to-left jumps
    const arc = Math.min(180, Math.max(70, Math.abs(x1 - x2) * 0.25 + 60));
    return `M ${x1} ${y1} C ${x1 + arc} ${y1 + 24}, ${x2 - arc} ${y2 - 24}, ${x2} ${y2}`;
  }
  const dx = Math.max(48, Math.min(180, Math.abs(x2 - x1) * 0.52));
  return `M ${x1} ${y1} C ${x1 + dx} ${y1}, ${x2 - dx} ${y2}, ${x2} ${y2}`;
}

function getEdgeKey(edge) {
  return edge.id;
}

export function mountNodeWorkspace(toolbarEl, viewportEl, worldEl, store, actions) {
  const svgEl = worldEl.querySelector("#canvas-edges-svg");
  const nodesLayerEl = worldEl.querySelector("#canvas-nodes-layer");
  const marqueeEl = viewportEl.querySelector("#canvas-marquee");
  const minimapEl = viewportEl.querySelector("#canvas-minimap");
  const minimapSvg = viewportEl.querySelector("#minimap-svg");

  let dragState = null;       // dragging 1+ nodes
  let panState = null;        // panning canvas
  let boxState = null;        // marquee box-selecting
  let connectState = null;    // dragging from output port to input port
  let minimapDrag = false;
  let spaceHeld = false;
  let pendingAddType = "say";
  let searchMatches = [];
  let searchCursor = 0;

  function vp() {
    const v = store.state.editor?.viewport;
    return {
      x: Number.isFinite(Number(v?.x)) ? Number(v.x) : 0,
      y: Number.isFinite(Number(v?.y)) ? Number(v.y) : 0,
      zoom: Math.max(0.25, Math.min(2.0, Number(v?.zoom) || store.state.zoom || 1.0)),
    };
  }

  function applyWorldTransform() {
    const v = vp();
    worldEl.style.transform = `translate(${v.x}px, ${v.y}px) scale(${v.zoom})`;
    const zl = toolbarEl.querySelector("#zoom-label");
    if (zl) zl.textContent = `${Math.round(v.zoom * 100)}%`;
  }

  function screenToWorld(clientX, clientY) {
    const rect = viewportEl.getBoundingClientRect();
    const v = vp();
    return {
      x: (clientX - rect.left - v.x) / v.zoom,
      y: (clientY - rect.top - v.y) / v.zoom,
    };
  }

  function getPortWorldCoords(idx, portId, isOut) {
    const card = nodesLayerEl.querySelector(`.node-card[data-idx="${idx}"]`);
    const meta = getNodeMeta(store.state.editor, idx);
    const w = meta.width || 290;
    const h = card ? card.offsetHeight : (meta.height || 96);
    if (!card) {
      return isOut
        ? { x: meta.x + w, y: meta.y + h / 2 }
        : { x: meta.x, y: meta.y + 22 };
    }
    const selector = isOut ? `.port-out[data-port-id="${CSS.escape(portId)}"]` : `.port-in`;
    const dot = card.querySelector(selector);
    if (!dot) {
      return isOut
        ? { x: meta.x + w, y: meta.y + h / 2 }
        : { x: meta.x, y: meta.y + 22 };
    }
    // Offset relative to card inside unscaled world space
    let ox = dot.offsetWidth / 2;
    let oy = dot.offsetHeight / 2;
    let el = dot;
    while (el && el !== card) {
      ox += el.offsetLeft;
      oy += el.offsetTop;
      el = el.offsetParent;
    }
    const left = parseFloat(card.style.left) || meta.x;
    const top = parseFloat(card.style.top) || meta.y;
    return { x: left + ox, y: top + oy };
  }

  function renderToolbar() {
    const st = store.state;
    const count = st.story?.script?.length || 0;
    const selCount = st.selectedIndices.length;
    const primaryIdx = st.selectedIndex;
    const hasBranchEdge = st.selectedEdge && st.selectedEdge.kind === "branch";

    const typeOptions = CREATE_GROUPS.map((g) => `
      <optgroup label="${esc(g.label)}">
        ${g.types.map((t) => `<option value="${t}" ${pendingAddType === t ? "selected" : ""}>${t} — ${esc(NODE_TYPE_META[t].label)}</option>`).join("")}
      </optgroup>
    `).join("");

    toolbarEl.innerHTML = `
      <span class="canvas-title">节点画布 (${count})</span>
      <input id="canvas-search" type="text" placeholder="搜索节点 / 标签 / 类型..." value="${esc(st.canvasSearch)}" />
      <span id="search-count" class="badge badge-muted" style="display:${st.canvasSearch.trim() ? "inline-flex" : "none"};">${searchMatches.length}</span>
      <button id="btn-search-prev" class="btn btn-sm" title="上一个匹配" ${searchMatches.length === 0 ? "disabled" : ""}>↑</button>
      <button id="btn-search-next" class="btn btn-sm" title="下一个匹配" ${searchMatches.length === 0 ? "disabled" : ""}>↓</button>
      <span class="tb-sep"></span>
      <select id="add-node-type" title="选择新建节点类型">${typeOptions}</select>
      <button id="btn-add-node" class="btn btn-sm btn-primary" ${!st.story ? "disabled" : ""}>+ 新建节点</button>
      <button id="btn-dup-node" class="btn btn-sm" ${selCount === 0 ? "disabled" : ""} title="复制选中节点 (Ctrl+D)">复制${selCount > 1 ? `(${selCount})` : ""}</button>
      <button id="btn-del-node" class="btn btn-sm btn-danger" ${selCount === 0 ? "disabled" : ""} title="删除选中节点 (Delete)">删除</button>
      <button id="btn-move-up" class="btn btn-sm" ${selCount !== 1 || primaryIdx <= 0 ? "disabled" : ""} title="在 script[] 中上移">上移</button>
      <button id="btn-move-down" class="btn btn-sm" ${selCount !== 1 || primaryIdx >= count - 1 ? "disabled" : ""} title="在 script[] 中下移">下移</button>
      <button id="btn-disconnect-edge" class="btn btn-sm" ${!hasBranchEdge ? "disabled" : ""} title="断开选中的分支连线">断开连线</button>
      <button id="btn-preview-from" class="btn btn-sm" ${selCount !== 1 ? "disabled" : ""} title="从当前选中节点开始 Web 模拟预览">从此预览</button>
      <span class="tb-sep"></span>
      <button id="btn-box-mode" class="btn btn-sm ${st.interactionMode === "box" ? "btn-active" : ""}" title="切换鼠标左键拖动空白处为框选模式">框选</button>
      <button id="btn-arrange" class="btn btn-sm" ${!st.story ? "disabled" : ""}>自动排列</button>
      <button id="btn-fit-all" class="btn btn-sm" ${count === 0 ? "disabled" : ""}>适应全部</button>
      <div class="zoom-group">
        <button id="btn-zoom-out" class="btn btn-sm">-</button>
        <span id="zoom-label" class="zoom-label">${Math.round(vp().zoom * 100)}%</span>
        <button id="btn-zoom-in" class="btn btn-sm">+</button>
        <button id="btn-zoom-reset" class="btn btn-sm">100%</button>
      </div>
    `;

    const si = toolbarEl.querySelector("#canvas-search");
    si?.addEventListener("input", () => {
      st.canvasSearch = si.value;
      updateSearchMatches();
      updateSearchHighlights();
      const sc = toolbarEl.querySelector("#search-count");
      if (sc) {
        sc.textContent = String(searchMatches.length);
        sc.style.display = st.canvasSearch.trim() ? "inline-flex" : "none";
      }
      toolbarEl.querySelector("#btn-search-prev").disabled = searchMatches.length === 0;
      toolbarEl.querySelector("#btn-search-next").disabled = searchMatches.length === 0;
    });
    si?.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && searchMatches.length > 0) {
        e.preventDefault();
        stepSearch(e.shiftKey ? -1 : 1);
      }
    });
    toolbarEl.querySelector("#btn-search-prev")?.addEventListener("click", () => stepSearch(-1));
    toolbarEl.querySelector("#btn-search-next")?.addEventListener("click", () => stepSearch(1));

    toolbarEl.querySelector("#add-node-type")?.addEventListener("change", (e) => {
      pendingAddType = e.target.value;
    });
    toolbarEl.querySelector("#btn-add-node")?.addEventListener("click", () => {
      const idx = store.addNode(pendingAddType);
      if (idx !== null) {
        actions.toast(`已新建 ${pendingAddType} 节点 (#${idx})`, "ok");
        focusNode(idx);
      }
    });
    toolbarEl.querySelector("#btn-dup-node")?.addEventListener("click", () => actions.duplicateSelected());
    toolbarEl.querySelector("#btn-del-node")?.addEventListener("click", () => actions.requestDeleteSelection());
    toolbarEl.querySelector("#btn-move-up")?.addEventListener("click", () => {
      if (primaryIdx !== null) store.moveNodeOrder(primaryIdx, -1);
    });
    toolbarEl.querySelector("#btn-move-down")?.addEventListener("click", () => {
      if (primaryIdx !== null) store.moveNodeOrder(primaryIdx, 1);
    });
    toolbarEl.querySelector("#btn-disconnect-edge")?.addEventListener("click", () => {
      const res = store.disconnectSelectedEdge();
      actions.toast(res.message, res.ok ? "ok" : "warn");
    });
    toolbarEl.querySelector("#btn-preview-from")?.addEventListener("click", () => {
      if (primaryIdx !== null) actions.openPreview?.(primaryIdx);
    });
    toolbarEl.querySelector("#btn-box-mode")?.addEventListener("click", () => {
      st.interactionMode = st.interactionMode === "box" ? "pan" : "box";
      viewportEl.classList.toggle("box-mode", st.interactionMode === "box");
      renderToolbar();
    });
    toolbarEl.querySelector("#btn-arrange")?.addEventListener("click", () => {
      store.autoArrange();
      fitAll();
      actions.toast("已按分支列重新排列（仅修改 story.editor.json）", "ok");
    });
    toolbarEl.querySelector("#btn-fit-all")?.addEventListener("click", () => fitAll());

    toolbarEl.querySelector("#btn-zoom-out")?.addEventListener("click", () => zoomAroundCenter(vp().zoom - 0.12));
    toolbarEl.querySelector("#btn-zoom-in")?.addEventListener("click", () => zoomAroundCenter(vp().zoom + 0.12));
    toolbarEl.querySelector("#btn-zoom-reset")?.addEventListener("click", () => {
      const v = vp();
      store.updateViewport(v.x, v.y, 1.0, true);
      applyWorldTransform();
      renderMinimap();
    });
  }

  function updateSearchMatches() {
    const st = store.state;
    const q = (st.canvasSearch || "").trim().toLowerCase();
    searchMatches = [];
    if (!q || !st.story?.script) return;
    st.story.script.forEach((node, idx) => {
      const hay = `${idx} ${node.type} ${node.id || ""} ${node.label || ""} ${node.name || ""} ${summarizeNode(node)}`.toLowerCase();
      if (hay.includes(q)) searchMatches.push(idx);
    });
    searchCursor = 0;
  }

  function updateSearchHighlights() {
    const q = (store.state.canvasSearch || "").trim();
    const matchSet = new Set(searchMatches);
    nodesLayerEl.querySelectorAll(".node-card").forEach((card) => {
      const idx = Number(card.dataset.idx);
      card.classList.toggle("dimmed", Boolean(q) && !matchSet.has(idx));
      card.classList.toggle("search-hit", Boolean(q) && matchSet.has(idx));
    });
  }

  function stepSearch(delta) {
    if (searchMatches.length === 0) return;
    searchCursor = (searchCursor + delta + searchMatches.length) % searchMatches.length;
    const idx = searchMatches[searchCursor];
    store.selectNode(idx, "focusNode");
  }

  function zoomAroundPoint(targetZoom, clientX, clientY) {
    const rect = viewportEl.getBoundingClientRect();
    const oldV = vp();
    const newZoom = Math.max(0.25, Math.min(2.0, Number(targetZoom.toFixed(3))));
    const px = clientX - rect.left;
    const py = clientY - rect.top;
    const worldX = (px - oldV.x) / oldV.zoom;
    const worldY = (py - oldV.y) / oldV.zoom;
    const nx = px - worldX * newZoom;
    const ny = py - worldY * newZoom;
    store.updateViewport(nx, ny, newZoom, true);
    applyWorldTransform();
    renderMinimap();
  }

  function zoomAroundCenter(targetZoom) {
    const rect = viewportEl.getBoundingClientRect();
    zoomAroundPoint(targetZoom, rect.left + rect.width / 2, rect.top + rect.height / 2);
  }

  function getWorldBounds() {
    const st = store.state;
    const script = st.story?.script || [];
    if (script.length === 0) return { minX: 0, minY: 0, maxX: 1200, maxY: 800 };
    let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    script.forEach((_, idx) => {
      const m = getNodeMeta(st.editor, idx);
      const w = m.width || 290;
      const h = m.height || 96;
      if (m.x < minX) minX = m.x;
      if (m.y < minY) minY = m.y;
      if (m.x + w > maxX) maxX = m.x + w;
      if (m.y + h > maxY) maxY = m.y + h;
    });
    return { minX, minY, maxX, maxY };
  }

  function fitAll() {
    const st = store.state;
    if (!st.story?.script?.length) return;
    const b = getWorldBounds();
    const pad = 60;
    const bw = Math.max(200, b.maxX - b.minX + pad * 2);
    const bh = Math.max(200, b.maxY - b.minY + pad * 2);
    const vw = Math.max(200, viewportEl.clientWidth);
    const vh = Math.max(200, viewportEl.clientHeight);
    const zoom = Math.max(0.25, Math.min(1.15, Math.min(vw / bw, vh / bh)));
    const nx = (vw - (b.maxX - b.minX) * zoom) / 2 - b.minX * zoom;
    const ny = (vh - (b.maxY - b.minY) * zoom) / 2 - b.minY * zoom;
    store.updateViewport(nx, ny, zoom, true);
    applyWorldTransform();
    renderMinimap();
  }

  function focusNode(idx) {
    const st = store.state;
    if (idx === null || idx === undefined || !st.story?.script?.[idx]) return;
    const m = getNodeMeta(st.editor, idx);
    const v = vp();
    const vw = viewportEl.clientWidth || 800;
    const vh = viewportEl.clientHeight || 500;
    const cx = m.x + (m.width || 290) / 2;
    const cy = m.y + (m.height || 96) / 2;
    store.updateViewport(vw / 2 - cx * v.zoom, vh / 2 - cy * v.zoom, v.zoom, true);
    applyWorldTransform();
    renderMinimap();
  }

  function renderEdgesSvg() {
    const st = store.state;
    if (!st.story?.script) {
      svgEl.innerHTML = "";
      return;
    }
    const edges = computeEdges(st.story);
    const b = getWorldBounds();
    const svgW = Math.max(2400, b.maxX + 600);
    const svgH = Math.max(1800, b.maxY + 600);
    svgEl.setAttribute("width", String(svgW));
    svgEl.setAttribute("height", String(svgH));
    svgEl.setAttribute("viewBox", `0 0 ${svgW} ${svgH}`);

    const selEdgeId = st.selectedEdge?.id || "";

    const defs = `
      <defs>
        <marker id="arrow-flow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#7f728a" />
        </marker>
        <marker id="arrow-choice" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#e8b86a" />
        </marker>
        <marker id="arrow-if" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#f0945c" />
        </marker>
        <marker id="arrow-jump" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#e0a96d" />
        </marker>
        <marker id="arrow-broken" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#e86b6b" />
        </marker>
        <marker id="arrow-selected" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#fff0b8" />
        </marker>
      </defs>
    `;

    const paths = edges.map((edge) => {
      if (edge.broken || edge.dstIdx < 0) return "";
      const p1 = getPortWorldCoords(edge.srcIdx, edge.srcPort, true);
      const p2 = getPortWorldCoords(edge.dstIdx, "in", false);
      const isSel = getEdgeKey(edge) === selEdgeId;
      const d = bezierPath(p1.x, p1.y, p2.x, p2.y, edge.dstIdx < edge.srcIdx);

      let marker = "url(#arrow-flow)";
      if (isSel) marker = "url(#arrow-selected)";
      else if (edge.broken) marker = "url(#arrow-broken)";
      else if (edge.nodeType === "choice") marker = "url(#arrow-choice)";
      else if (edge.nodeType === "if") marker = "url(#arrow-if)";
      else if (edge.nodeType === "jump") marker = "url(#arrow-jump)";

      const stroke = isSel ? "#fff0b8" : edge.color;
      const dash = edge.kind === "flow" ? 'stroke-dasharray="6 5"' : "";
      const width = isSel ? 3.2 : edge.kind === "branch" ? 2.2 : 1.5;
      const opacity = edge.kind === "flow" ? (isSel ? "1" : "0.52") : "0.9";

      return `
        <g class="edge-group ${isSel ? "edge-selected" : ""}" data-edge-id="${esc(edge.id)}">
          <path class="edge-hit" d="${d}" fill="none" stroke="transparent" stroke-width="14" />
          <path class="edge-curve" d="${d}" fill="none" stroke="${stroke}" stroke-width="${width}" ${dash} opacity="${opacity}" marker-end="${marker}" />
        </g>
      `;
    }).join("");

    const tempPath = `<path id="temp-edge-path" d="" fill="none" stroke="#e8b86a" stroke-width="2.5" stroke-dasharray="5 4" style="display:none;pointer-events:none;" />`;
    svgEl.innerHTML = defs + paths + tempPath;

    const edgeById = new Map(edges.map((e) => [e.id, e]));
    svgEl.querySelectorAll(".edge-group").forEach((g) => {
      g.addEventListener("pointerdown", (e) => {
        e.stopPropagation();
        const edge = edgeById.get(g.dataset.edgeId);
        if (edge) {
          store.selectEdge(edge);
          if (edge.kind === "branch") {
            actions.toast(`已选中分支连线（${edge.label} → ${edge.targetLabel}），按 Delete 或点击「断开连线」可移除`, "info");
          }
        }
      });
    });
  }

  function renderMinimap() {
    const st = store.state;
    const script = st.story?.script || [];
    if (script.length === 0) {
      minimapSvg.innerHTML = "";
      return;
    }
    const mw = 176;
    const mh = 112;
    const b = getWorldBounds();
    const pad = 100;
    const bx = b.minX - pad;
    const by = b.minY - pad;
    const bw = Math.max(400, b.maxX - b.minX + pad * 2);
    const bh = Math.max(300, b.maxY - b.minY + pad * 2);
    const scale = Math.min(mw / bw, mh / bh);

    minimapSvg.setAttribute("width", String(mw));
    minimapSvg.setAttribute("height", String(mh));
    minimapSvg.setAttribute("viewBox", `0 0 ${mw} ${mh}`);
    minimapEl.dataset.bx = String(bx);
    minimapEl.dataset.by = String(by);
    minimapEl.dataset.scale = String(scale);

    const selSet = new Set(st.selectedIndices);
    const rects = script.map((node, idx) => {
      const m = getNodeMeta(st.editor, idx);
      const rx = (m.x - bx) * scale;
      const ry = (m.y - by) * scale;
      const rw = Math.max(4, (m.width || 290) * scale);
      const rh = Math.max(3, (m.height || 96) * scale);
      const color = selSet.has(idx) ? "#fff0b8" : (NODE_TYPE_META[node.type]?.color || "#7d7088");
      return `<rect x="${rx.toFixed(1)}" y="${ry.toFixed(1)}" width="${rw.toFixed(1)}" height="${rh.toFixed(1)}" fill="${color}" opacity="${selSet.has(idx) ? "1" : "0.75"}" rx="1" />`;
    }).join("");

    const v = vp();
    const vw = viewportEl.clientWidth || 800;
    const vh = viewportEl.clientHeight || 500;
    const vx = ((-v.x / v.zoom) - bx) * scale;
    const vy = ((-v.y / v.zoom) - by) * scale;
    const vRectW = (vw / v.zoom) * scale;
    const vRectH = (vh / v.zoom) * scale;

    minimapSvg.innerHTML = `
      <rect x="0" y="0" width="${mw}" height="${mh}" fill="rgba(16,13,18,0.85)" />
      ${rects}
      <rect x="${vx.toFixed(1)}" y="${vy.toFixed(1)}" width="${Math.max(8, vRectW).toFixed(1)}" height="${Math.max(8, vRectH).toFixed(1)}" fill="rgba(232,184,106,0.12)" stroke="#e8b86a" stroke-width="1.2" />
    `;
  }

  function renderNodes() {
    const st = store.state;
    applyWorldTransform();
    if (!st.story || !Array.isArray(st.story.script)) {
      nodesLayerEl.innerHTML = `<div class="empty-hint" style="padding:60px;">请先打开或创建一个剧情项目。</div>`;
      svgEl.innerHTML = "";
      minimapSvg.innerHTML = "";
      return;
    }

    const errSet = new Set();
    for (const er of st.validation?.errors || []) {
      if (er.nodeIndex !== null && er.nodeIndex !== undefined) errSet.add(er.nodeIndex);
    }

    const selSet = new Set(st.selectedIndices);
    updateSearchMatches();
    const matchSet = new Set(searchMatches);
    const hasQuery = Boolean((st.canvasSearch || "").trim());

    const html = st.story.script.map((node, idx) => {
      const uid = getNodeUid(st.editor, idx);
      const meta = getNodeMeta(st.editor, idx);
      const tMeta = NODE_TYPE_META[node.type] || { label: node.type, color: "#7d7088", defaultWidth: 290 };
      const collapsed = Boolean(meta.collapsed);
      const hasBp = store.hasBreakpoint(idx);
      const isExec = st.activeDebugIndex === idx;
      const ports = getNodeOutputPorts(node);
      const summary = summarizeNode(node);
      const labelPill = node.label ? `<span class="badge badge-warn">label:${esc(node.label)}</span>` : "";
      const idText = node.id ? node.id : `#${idx}`;

      const portRows = collapsed
        ? ""
        : ports.map((p) => {
            const targetHint = p.kind === "branch"
              ? `<span class="port-target ${p.targetLabel ? "" : "port-target-empty"}">${p.targetLabel ? `→ ${esc(p.targetLabel)}` : "(未连接)"}</span>`
              : "";
            return `
              <div class="node-port-row">
                <span class="port-label">${esc(p.label)} ${targetHint}</span>
                <span class="port-dot port-out ${p.kind === "branch" ? "port-branch" : "port-flow"}"
                      data-idx="${idx}"
                      data-port-id="${esc(p.id)}"
                      style="border-color:${p.color};"
                      title="拖动连接至目标节点左侧圆点"></span>
              </div>
            `;
          }).join("");

      const collapsedOutPort = collapsed && ports.length > 0
        ? `<span class="port-dot port-out port-collapsed-out" data-idx="${idx}" data-port-id="${esc(ports[0].id)}" title="拖动连线"></span>`
        : "";

      return `
        <div class="node-card node-type-${esc(node.type)} ${selSet.has(idx) ? "selected" : ""} ${hasQuery && !matchSet.has(idx) ? "dimmed" : ""} ${hasQuery && matchSet.has(idx) ? "search-hit" : ""} ${errSet.has(idx) ? "has-error" : ""} ${hasBp ? "has-breakpoint" : ""} ${isExec ? "node-executing" : ""} ${collapsed ? "collapsed" : ""}"
             data-idx="${idx}"
             data-uid="${esc(uid)}"
             style="left:${meta.x}px;top:${meta.y}px;width:${meta.width || tMeta.defaultWidth}px;">
          <span class="port-dot port-in" data-idx="${idx}" data-port-in="1" title="输入连接点"></span>
          ${collapsedOutPort}
          <div class="node-head">
            <span class="node-head-left">
              <button class="node-bp-btn ${hasBp ? "active" : ""}" data-bp-idx="${idx}" title="${hasBp ? "移除断点" : "设置断点（仅存 story.editor.json）"}">●</button>
              <span class="node-type-pill" style="color:${tMeta.color};">${esc(node.type)}</span>
              <span class="node-type-cn">${esc(tMeta.label)}</span>
            </span>
            <span class="node-head-right">
              ${labelPill}
              <span class="node-idx" title="节点 ID / 顺序">${esc(idText)}</span>
              <button class="node-collapse-btn" data-collapse-idx="${idx}" title="${collapsed ? "展开" : "折叠"}">${collapsed ? "▸" : "▾"}</button>
            </span>
          </div>
          ${collapsed ? "" : `
            <div class="node-summary">${esc(summary)}</div>
            ${portRows ? `<div class="node-ports">${portRows}</div>` : `<div class="node-terminal-tag">终止节点 (无后继输出)</div>`}
          `}
        </div>
      `;
    }).join("");

    nodesLayerEl.innerHTML = html;
    bindNodeEvents();
    // Measure and draw SVG edges after DOM layout settles
    requestAnimationFrame(() => {
      renderEdgesSvg();
      renderMinimap();
    });
  }

  function safeCapture(el, pointerId) {
    try {
      if (el && pointerId !== undefined) el.setPointerCapture(pointerId);
    } catch {
      // Ignore synthetic pointer events without an active pointerId
    }
  }

  function bindNodeEvents() {
    const st = store.state;

    nodesLayerEl.querySelectorAll(".node-collapse-btn").forEach((btn) => {
      btn.addEventListener("pointerdown", (e) => e.stopPropagation());
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        store.toggleNodeCollapsed(Number(btn.dataset.collapseIdx));
      });
    });

    nodesLayerEl.querySelectorAll(".node-bp-btn").forEach((btn) => {
      btn.addEventListener("pointerdown", (e) => e.stopPropagation());
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        const bidx = Number(btn.dataset.bpIdx);
        const on = store.toggleBreakpoint(bidx);
        actions.toast(on ? `已在节点 #${bidx} 设置断点（仅存 story.editor.json）` : `已移除节点 #${bidx} 断点`, "info");
      });
    });

    nodesLayerEl.querySelectorAll(".port-out").forEach((dot) => {
      dot.addEventListener("pointerdown", (e) => {
        if (e.button !== 0) return;
        e.stopPropagation();
        const srcIdx = Number(dot.dataset.idx);
        const srcPortId = dot.dataset.portId;
        const startPt = getPortWorldCoords(srcIdx, srcPortId, true);
        connectState = { srcIdx, srcPortId, startPt, snapIdx: null, snapValid: false };
        safeCapture(dot, e.pointerId);
      });

      dot.addEventListener("pointermove", (e) => {
        if (!connectState) return;
        const worldPt = screenToWorld(e.clientX, e.clientY);
        const tempPath = svgEl.querySelector("#temp-edge-path");

        // Clear prior snap highlights
        nodesLayerEl.querySelectorAll(".port-in.port-valid, .port-in.port-invalid").forEach((el) => {
          el.classList.remove("port-valid", "port-invalid");
        });

        // Snap to nearest .port-in within 32px screen space
        let bestIdx = null;
        let bestDist = 32;
        nodesLayerEl.querySelectorAll(".port-in").forEach((inDot) => {
          const r = inDot.getBoundingClientRect();
          const cx = r.left + r.width / 2;
          const cy = r.top + r.height / 2;
          const d = Math.hypot(e.clientX - cx, e.clientY - cy);
          if (d < bestDist) {
            bestDist = d;
            bestIdx = Number(inDot.dataset.idx);
          }
        });

        let endPt = worldPt;
        let stroke = "#e8b86a";
        connectState.snapIdx = null;
        connectState.snapValid = false;

        if (bestIdx !== null && bestIdx !== connectState.srcIdx) {
          const check = validateConnection(st.story, connectState.srcIdx, connectState.srcPortId, bestIdx);
          const inDot = nodesLayerEl.querySelector(`.port-in[data-idx="${bestIdx}"]`);
          if (inDot) {
            inDot.classList.add(check.ok ? "port-valid" : "port-invalid");
          }
          endPt = getPortWorldCoords(bestIdx, "in", false);
          stroke = check.ok ? "#5ec28f" : "#e86b6b";
          connectState.snapIdx = bestIdx;
          connectState.snapValid = check.ok;
          connectState.snapMsg = check.message || "";
        }

        if (tempPath) {
          tempPath.style.display = "block";
          tempPath.setAttribute("stroke", stroke);
          tempPath.setAttribute("d", bezierPath(connectState.startPt.x, connectState.startPt.y, endPt.x, endPt.y));
        }
      });

      dot.addEventListener("pointerup", () => {
        if (!connectState) return;
        const cs = connectState;
        connectState = null;
        const tempPath = svgEl.querySelector("#temp-edge-path");
        if (tempPath) tempPath.style.display = "none";
        nodesLayerEl.querySelectorAll(".port-in.port-valid, .port-in.port-invalid").forEach((el) => {
          el.classList.remove("port-valid", "port-invalid");
        });

        if (cs.snapIdx !== null) {
          const res = store.connectPorts(cs.srcIdx, cs.srcPortId, cs.snapIdx);
          if (!res.ok) {
            actions.toast(res.message || "无法建立该连线", "error");
          } else if (res.mode !== "already_connected") {
            actions.toast(res.message || "连线已更新", "ok");
          } else {
            actions.toast(res.message || "已连接", "info");
          }
        }
      });
    });

    nodesLayerEl.querySelectorAll(".node-card").forEach((card) => {
      const idx = Number(card.dataset.idx);
      card.addEventListener("pointerdown", (e) => {
        if (e.button !== 0) return;
        if (e.target.closest(".port-dot") || e.target.closest(".node-collapse-btn") || e.target.closest(".node-bp-btn")) return;
        e.stopPropagation();

        const additive = e.ctrlKey || e.metaKey || e.shiftKey;
        if (additive) {
          store.selectNode(idx, "selection", true);
          return;
        }

        const alreadySelected = st.selectedIndices.includes(idx);
        const dragIndices = alreadySelected ? [...st.selectedIndices] : [idx];
        if (!alreadySelected) {
          store.selectNode(idx, "selection", false);
        }
        store.beginDrag(dragIndices);
        dragState = {
          idx,
          dragIndices,
          startClientX: e.clientX,
          startClientY: e.clientY,
          moved: false,
        };
        safeCapture(card, e.pointerId);
      });

      card.addEventListener("pointermove", (e) => {
        if (!dragState || dragState.idx !== idx) return;
        const z = vp().zoom;
        const dx = (e.clientX - dragState.startClientX) / z;
        const dy = (e.clientY - dragState.startClientY) / z;
        if (!dragState.moved && (Math.abs(dx) > 3 || Math.abs(dy) > 3)) {
          dragState.moved = true;
        }
        if (dragState.moved) {
          const movedList = store.moveDrag(dx, dy);
          for (const item of movedList) {
            const c = nodesLayerEl.querySelector(`.node-card[data-idx="${item.idx}"]`);
            if (c) {
              c.style.left = `${item.x}px`;
              c.style.top = `${item.y}px`;
            }
          }
          renderEdgesSvg();
          renderMinimap();
        }
      });

      card.addEventListener("pointerup", () => {
        if (!dragState || dragState.idx !== idx) return;
        const moved = dragState.moved;
        dragState = null;
        if (moved) {
          store.commitDrag();
        } else {
          store.cancelDrag();
        }
      });

      // Stage 5-3: HTML5 Drag-and-Drop Asset Binding onto existing node cards
      card.addEventListener("dragover", (e) => {
        const asset = window.__scmDraggedAsset;
        if (!asset) return;
        e.preventDefault();
        e.stopPropagation();
        const chk = canBindAssetToNode(asset, st.story.script[idx]);
        card.classList.toggle("drop-valid", chk.ok);
        card.classList.toggle("drop-invalid", !chk.ok);
        e.dataTransfer.dropEffect = chk.ok ? "copy" : "none";
      });
      card.addEventListener("dragleave", () => {
        card.classList.remove("drop-valid", "drop-invalid");
      });
      card.addEventListener("drop", (e) => {
        e.preventDefault();
        e.stopPropagation();
        card.classList.remove("drop-valid", "drop-invalid");
        let asset = window.__scmDraggedAsset;
        if (!asset) {
          try { asset = JSON.parse(e.dataTransfer.getData("application/x-senren-asset")); } catch { asset = null; }
        }
        if (!asset) return;
        const res = store.bindAssetToNode(idx, asset);
        actions.toast(res.message || (res.ok ? "绑定成功" : "绑定失败"), res.ok ? "ok" : "error");
        if (res.ok && asset.source !== "custom" && asset.assetType !== "custom") {
          actions.recordRecentAsset?.("asset", {
            assetId: asset.assetId,
            assetType: asset.assetType,
            storagePath: asset.storagePath,
            characterName: asset.characterName || "",
            verificationStatus: asset.verificationStatus || "metadata_only",
          });
        }
      });
    });
  }

  // Drop asset onto empty canvas space to create a pre-bound node at drop world position
  viewportEl.addEventListener("dragover", (e) => {
    if (e.target.closest(".node-card")) return;
    if (!window.__scmDraggedAsset) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = "copy";
  });
  viewportEl.addEventListener("drop", (e) => {
    if (e.target.closest(".node-card")) return;
    let asset = window.__scmDraggedAsset;
    if (!asset) {
      try { asset = JSON.parse(e.dataTransfer.getData("application/x-senren-asset")); } catch { asset = null; }
    }
    if (!asset) return;
    e.preventDefault();
    const pos = screenToWorld(e.clientX, e.clientY);
    const res = store.createNodeFromAsset(asset, pos);
    actions.toast(res.message || (res.ok ? "已新建绑定节点" : "创建失败"), res.ok ? "ok" : "error");
  });

  // Canvas Pan & Box Select
  viewportEl.addEventListener("pointerdown", (e) => {
    if (e.target.closest(".node-card") || e.target.closest(".canvas-minimap") || e.target.closest(".edge-group")) return;
    const isMiddle = e.button === 1;
    const useBox = !isMiddle && !spaceHeld && (e.shiftKey || store.state.interactionMode === "box") && e.button === 0;

    if (useBox) {
      const rect = viewportEl.getBoundingClientRect();
      boxState = {
        startX: e.clientX - rect.left,
        startY: e.clientY - rect.top,
        curX: e.clientX - rect.left,
        curY: e.clientY - rect.top,
      };
      marqueeEl.classList.remove("hidden");
      marqueeEl.style.left = `${boxState.startX}px`;
      marqueeEl.style.top = `${boxState.startY}px`;
      marqueeEl.style.width = "0px";
      marqueeEl.style.height = "0px";
      safeCapture(viewportEl, e.pointerId);
    } else if (e.button === 0 || isMiddle) {
      const v = vp();
      panState = { startX: e.clientX, startY: e.clientY, origX: v.x, origY: v.y, moved: false };
      viewportEl.classList.add("panning");
      safeCapture(viewportEl, e.pointerId);
    }
  });

  viewportEl.addEventListener("pointermove", (e) => {
    if (boxState) {
      const rect = viewportEl.getBoundingClientRect();
      boxState.curX = e.clientX - rect.left;
      boxState.curY = e.clientY - rect.top;
      const x = Math.min(boxState.startX, boxState.curX);
      const y = Math.min(boxState.startY, boxState.curY);
      const w = Math.abs(boxState.curX - boxState.startX);
      const h = Math.abs(boxState.curY - boxState.startY);
      marqueeEl.style.left = `${x}px`;
      marqueeEl.style.top = `${y}px`;
      marqueeEl.style.width = `${w}px`;
      marqueeEl.style.height = `${h}px`;
    } else if (panState) {
      const dx = e.clientX - panState.startX;
      const dy = e.clientY - panState.startY;
      if (Math.abs(dx) > 3 || Math.abs(dy) > 3) panState.moved = true;
      store.updateViewport(panState.origX + dx, panState.origY + dy, vp().zoom, true);
      applyWorldTransform();
      renderMinimap();
    }
  });

  viewportEl.addEventListener("pointerup", () => {
    if (boxState) {
      const rect = viewportEl.getBoundingClientRect();
      const bx1 = Math.min(boxState.startX, boxState.curX) + rect.left;
      const by1 = Math.min(boxState.startY, boxState.curY) + rect.top;
      const bx2 = Math.max(boxState.startX, boxState.curX) + rect.left;
      const by2 = Math.max(boxState.startY, boxState.curY) + rect.top;
      boxState = null;
      marqueeEl.classList.add("hidden");

      const hits = [];
      nodesLayerEl.querySelectorAll(".node-card").forEach((card) => {
        const cr = card.getBoundingClientRect();
        if (cr.right >= bx1 && cr.left <= bx2 && cr.bottom >= by1 && cr.top <= by2) {
          hits.push(Number(card.dataset.idx));
        }
      });
      if (hits.length > 0) {
        store.selectMultiple(hits);
        actions.toast(`已框选 ${hits.length} 个节点`, "info");
      } else {
        store.selectNode(null);
      }
    } else if (panState) {
      const moved = panState.moved;
      panState = null;
      viewportEl.classList.remove("panning");
      if (!moved) {
        store.selectNode(null);
      } else {
        store.emit("viewportPan");
      }
    }
  });

  // Mouse wheel zoom around cursor
  viewportEl.addEventListener("wheel", (e) => {
    e.preventDefault();
    const factor = e.deltaY < 0 ? 1.1 : 0.9;
    zoomAroundPoint(vp().zoom * factor, e.clientX, e.clientY);
  }, { passive: false });

  // Minimap click/drag navigation
  function panFromMinimap(e) {
    const mr = minimapSvg.getBoundingClientRect();
    const bx = Number(minimapEl.dataset.bx || 0);
    const by = Number(minimapEl.dataset.by || 0);
    const scale = Number(minimapEl.dataset.scale || 1);
    const worldX = bx + (e.clientX - mr.left) / scale;
    const worldY = by + (e.clientY - mr.top) / scale;
    const v = vp();
    const vw = viewportEl.clientWidth || 800;
    const vh = viewportEl.clientHeight || 500;
    store.updateViewport(vw / 2 - worldX * v.zoom, vh / 2 - worldY * v.zoom, v.zoom, true);
    applyWorldTransform();
    renderMinimap();
  }

  minimapEl.addEventListener("pointerdown", (e) => {
    e.stopPropagation();
    minimapDrag = true;
    safeCapture(minimapEl, e.pointerId);
    panFromMinimap(e);
  });
  minimapEl.addEventListener("pointermove", (e) => {
    if (!minimapDrag) return;
    panFromMinimap(e);
  });
  minimapEl.addEventListener("pointerup", () => { minimapDrag = false; });

  // Spacebar temporary pan indicator
  window.addEventListener("keydown", (e) => {
    if (e.code === "Space" && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName || "")) {
      spaceHeld = true;
      viewportEl.classList.add("space-pan");
    }
  });
  window.addEventListener("keyup", (e) => {
    if (e.code === "Space") {
      spaceHeld = false;
      viewportEl.classList.remove("space-pan");
    }
  });

  store.subscribe((_s, reason) => {
    if (reason === "catalog" || reason === "customAssets" || reason === "viewportPan") return;
    if (
      reason === "nodeEdit" ||
      reason === "selection" ||
      reason === "edgeSelection" ||
      reason === "validation" ||
      reason === "layout" ||
      reason === "storyLoaded" ||
      reason === "structureChange" ||
      reason === "history" ||
      reason === "jsonApplied" ||
      reason === "assetApplied" ||
      reason === "focusNode" ||
      reason === "debugCursor"
    ) {
      renderToolbar();
      renderNodes();
      if (reason === "focusNode") focusNode(store.state.selectedIndex);
    }
  });

  renderToolbar();
  renderNodes();
}
