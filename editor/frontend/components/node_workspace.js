// Center workspace: Dot-grid story node canvas with drag positioning (persisted in story.editor.json)
import { nodeLayoutKey } from "../js/store.js";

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
    case "if": return Array.isArray(node.branches) ? `多分支 (${node.branches.length} 条)` : `条件分支`;
    case "choice": return `${node.prompt || "分支选择"} (${(node.options || []).length} 项)`;
    case "jump": return `跳转 → ${node.target || ""}`;
    case "end": return `结局：${node.title || node.endingId || ""}`;
    default: return JSON.stringify(node);
  }
}

function collectTargets(node) {
  const out = [];
  if (node.type === "jump" && node.target) out.push(node.target);
  if (node.type === "choice") {
    for (const o of node.options || []) if (o?.target) out.push(o.target);
    if (node.allowCancel && node.cancelTarget) out.push(`cancel:${node.cancelTarget}`);
  }
  if (node.type === "if") {
    for (const br of node.branches || []) if (br?.target) out.push(br.target);
    if (node.thenTarget) out.push(node.thenTarget);
    if (node.elseTarget) out.push(node.elseTarget);
    if (node.defaultTarget) out.push(node.defaultTarget);
  }
  return out;
}

export function mountNodeWorkspace(toolbarEl, viewportEl, stageEl, store, actions) {
  let dragState = null;

  function renderToolbar() {
    const st = store.state;
    const count = st.story?.script?.length || 0;
    toolbarEl.innerHTML = `
      <span style="color:var(--gold);font-weight:600;font-size:12px;">剧情节点画布 (${count})</span>
      <input id="canvas-search" type="text" placeholder="搜索节点文本 / 标签 / 类型..." value="${esc(st.canvasSearch)}" />
      <button id="btn-arrange" class="btn btn-sm" ${!st.story ? "disabled" : ""}>自动排列</button>
      <div style="margin-left:auto;display:flex;align-items:center;gap:4px;">
        <button id="btn-zoom-out" class="btn btn-sm">-</button>
        <span id="zoom-label" style="width:46px;text-align:center;font-family:var(--font-mono);font-size:11px;">${Math.round(st.zoom * 100)}%</span>
        <button id="btn-zoom-in" class="btn btn-sm">+</button>
        <button id="btn-zoom-reset" class="btn btn-sm">100%</button>
      </div>
    `;
    const si = toolbarEl.querySelector("#canvas-search");
    si?.addEventListener("input", () => {
      st.canvasSearch = si.value;
      renderStage();
    });
    toolbarEl.querySelector("#btn-arrange")?.addEventListener("click", () => {
      store.autoArrange();
      actions.toast("已重新排列节点（仅修改 story.editor.json 布局）", "ok");
    });
    const setZoom = (z) => {
      st.zoom = Math.max(0.4, Math.min(1.6, Number(z.toFixed(2))));
      if (st.editor?.viewport) st.editor.viewport.zoom = st.zoom;
      stageEl.style.transform = `scale(${st.zoom})`;
      toolbarEl.querySelector("#zoom-label").textContent = `${Math.round(st.zoom * 100)}%`;
    };
    toolbarEl.querySelector("#btn-zoom-out")?.addEventListener("click", () => setZoom(st.zoom - 0.1));
    toolbarEl.querySelector("#btn-zoom-in")?.addEventListener("click", () => setZoom(st.zoom + 0.1));
    toolbarEl.querySelector("#btn-zoom-reset")?.addEventListener("click", () => setZoom(1.0));
  }

  function renderStage() {
    const st = store.state;
    stageEl.style.transform = `scale(${st.zoom})`;
    if (!st.story || !Array.isArray(st.story.script)) {
      stageEl.innerHTML = `<div class="empty-hint" style="padding:60px;">请先打开或创建一个剧情项目。</div>`;
      return;
    }

    const errSet = new Set();
    for (const er of st.validation?.errors || []) {
      if (er.nodeIndex !== null && er.nodeIndex !== undefined) errSet.add(er.nodeIndex);
    }

    const q = (st.canvasSearch || "").trim().toLowerCase();
    const nodesMeta = st.editor?.nodes || {};
    let maxX = 1200;
    let maxY = 900;

    const html = st.story.script.map((node, idx) => {
      const key = nodeLayoutKey(node, idx);
      const pos = nodesMeta[key] || { x: 80, y: 60 + idx * 112 };
      if (pos.x + 360 > maxX) maxX = pos.x + 360;
      if (pos.y + 180 > maxY) maxY = pos.y + 180;

      const summary = summarizeNode(node);
      const targets = collectTargets(node);
      const hay = `${idx} ${node.type} ${node.id || ""} ${node.label || ""} ${summary} ${targets.join(" ")}`.toLowerCase();
      const dimmed = q && !hay.includes(q);

      const labelPill = node.label ? `<span class="badge badge-warn">label:${esc(node.label)}</span>` : "";
      const targetChips = targets
        .slice(0, 4)
        .map((t) => `<span class="target-chip">→ ${esc(t)}</span>`)
        .join("");

      return `
        <div class="node-card node-type-${esc(node.type)} ${st.selectedIndex === idx ? "selected" : ""} ${dimmed ? "dimmed" : ""} ${errSet.has(idx) ? "has-error" : ""}"
             data-idx="${idx}"
             style="left:${pos.x}px;top:${pos.y}px;">
          <div class="node-head">
            <span class="node-type-pill">${esc(node.type)}</span>
            <span>${labelPill} <span class="node-idx">#${idx}</span></span>
          </div>
          <div class="node-summary">${esc(summary)}</div>
          ${targetChips ? `<div class="node-targets">${targetChips}</div>` : ""}
        </div>
      `;
    }).join("");

    stageEl.style.width = `${maxX}px`;
    stageEl.style.height = `${maxY}px`;
    stageEl.innerHTML = html;

    stageEl.querySelectorAll(".node-card").forEach((card) => {
      const idx = Number(card.dataset.idx);
      card.addEventListener("pointerdown", (e) => {
        if (e.button !== 0) return;
        e.stopPropagation();
        const node = st.story.script[idx];
        const key = nodeLayoutKey(node, idx);
        const curPos = st.editor?.nodes?.[key] || { x: 80, y: 60 + idx * 112 };
        dragState = {
          idx,
          card,
          startX: e.clientX,
          startY: e.clientY,
          origX: curPos.x,
          origY: curPos.y,
          moved: false,
        };
        card.setPointerCapture(e.pointerId);
      });
      card.addEventListener("pointermove", (e) => {
        if (!dragState || dragState.idx !== idx) return;
        const dx = (e.clientX - dragState.startX) / st.zoom;
        const dy = (e.clientY - dragState.startY) / st.zoom;
        if (Math.abs(dx) > 3 || Math.abs(dy) > 3) dragState.moved = true;
        if (dragState.moved) {
          const nx = Math.max(12, Math.round(dragState.origX + dx));
          const ny = Math.max(12, Math.round(dragState.origY + dy));
          dragState.card.style.left = `${nx}px`;
          dragState.card.style.top = `${ny}px`;
          store.updateNodePosition(idx, nx, ny, true);
        }
      });
      card.addEventListener("pointerup", () => {
        if (!dragState || dragState.idx !== idx) return;
        const moved = dragState.moved;
        dragState = null;
        if (moved) {
          store.emit("layout");
        } else {
          store.selectNode(idx);
        }
      });
    });
  }

  function focusNode(idx) {
    const st = store.state;
    const node = st.story?.script?.[idx];
    if (!node) return;
    const pos = st.editor?.nodes?.[nodeLayoutKey(node, idx)];
    if (pos) {
      viewportEl.scrollTo({
        left: Math.max(0, pos.x * st.zoom - viewportEl.clientWidth / 2 + 145),
        top: Math.max(0, pos.y * st.zoom - viewportEl.clientHeight / 2 + 50),
        behavior: "smooth",
      });
    }
  }

  store.subscribe((_s, reason) => {
    if (reason === "catalog" || reason === "customAssets") return;
    if (reason === "nodeEdit" || reason === "selection" || reason === "validation" || reason === "layout" || reason === "storyLoaded" || reason === "diagTab" || reason === "focusNode") {
      if (reason === "storyLoaded") renderToolbar();
      renderStage();
      if (reason === "focusNode") focusNode(store.state.selectedIndex);
    }
  });

  renderToolbar();
  renderStage();
}
