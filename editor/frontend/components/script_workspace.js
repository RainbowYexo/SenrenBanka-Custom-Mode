// LetsGal Studio WYSIWYG Script Workspace
// 3-Column Layout: Left Chapter/Label Outline | Center Multi-View Block Editor | Right Live 16:9 Preview + Provenance Tools
import { NODE_TYPE_META, canBindAssetToNode, getNodeLabels } from "../js/graph_model.js";
import { buildScriptOutline, computeStageSnapshotAt, findSectionForIndex } from "../js/script_model.js";
import { createPreviewBridge } from "../js/preview/preview_bridge.js";
import { createPreviewRenderer } from "../js/preview/preview_renderer.js";
import { charColor, clampScale, esc } from "../js/utils.js";

const TAB_COLUMNS = [
  {
    title: "基础",
    items: [
      { type: "say", label: "角色对白", icon: "💬" },
      { type: "narrate", label: "旁白段落", icon: "≡" },
      { type: "choice", label: "选项分支", icon: "⑂" },
      { type: "wait", label: "等待", icon: "⏱" },
      { type: "label", label: "标签 / 片段", icon: "🏷" },
    ],
  },
  {
    title: "演出与音画",
    items: [
      { type: "background", label: "背景 / CG", icon: "🖼" },
      { type: "transition", label: "转场效果", icon: "✨" },
      { type: "character", label: "角色立绘", icon: "🧍" },
      { type: "expression", label: "切换表情", icon: "😊" },
      { type: "audio", label: "背景音乐 BGM", icon: "♪" },
      { type: "sound", label: "音效 SE", icon: "🔊" },
      { type: "voice", label: "角色语音", icon: "🎤" },
    ],
  },
  {
    title: "逻辑与流程",
    items: [
      { type: "set", label: "变量赋值", icon: "(x)" },
      { type: "if", label: "条件分支", icon: "⑁" },
      { type: "jump", label: "跳转标签", icon: "↪" },
      { type: "end", label: "剧情结局", icon: "◎" },
    ],
  },
];

function makeResizer(resizerEl, getSize, setSize, min, max, invert = false) {
  if (!resizerEl) return;
  resizerEl.addEventListener("pointerdown", (e) => {
    e.preventDefault();
    const startX = e.clientX;
    const orig = getSize();
    resizerEl.classList.add("dragging");
    const onMove = (ev) => {
      const dx = ev.clientX - startX;
      const next = Math.max(min, Math.min(max, orig + (invert ? -dx : dx)));
      setSize(next);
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

export function mountScriptWorkspace(rootEl, store, actions, mountInspectorFn) {
  rootEl.innerHTML = `
    <div class="sw-shell">
      <aside id="sw-outline" class="sw-outline"></aside>
      <div id="sw-resizer-left" class="lg-resizer lg-resizer-v"></div>

      <section class="sw-center">
        <div id="sw-doc-bar" class="sw-doc-bar"></div>
        <div id="sw-editor-toolbar" class="sw-editor-toolbar"></div>
        <div id="sw-block-scroll" class="sw-block-scroll"></div>
        <div id="sw-next-flow" class="sw-next-flow"></div>
      </section>

      <div id="sw-resizer-right" class="lg-resizer lg-resizer-v"></div>

      <aside id="sw-preview-col" class="sw-preview-col">
        <div id="sw-pv-topbar" class="sw-pv-topbar"></div>
        <div class="sw-pv-stage-wrap">
          <div id="sw-pv-stage-host"></div>
          <div id="sw-op-scrubber" class="sw-op-scrubber"></div>
        </div>
        <div class="sw-pv-tools">
          <div id="sw-pv-tool-tabs" class="sw-pv-tool-tabs"></div>
          <div id="sw-pv-tool-body" class="sw-pv-tool-body"></div>
        </div>
      </aside>
    </div>
  `;

  const outlineEl = rootEl.querySelector("#sw-outline");
  const docBarEl = rootEl.querySelector("#sw-doc-bar");
  const toolbarEl = rootEl.querySelector("#sw-editor-toolbar");
  const blockScrollEl = rootEl.querySelector("#sw-block-scroll");
  const nextFlowEl = rootEl.querySelector("#sw-next-flow");
  const pvColEl = rootEl.querySelector("#sw-preview-col");
  const pvTopEl = rootEl.querySelector("#sw-pv-topbar");
  const pvStageHost = rootEl.querySelector("#sw-pv-stage-host");
  const scrubberEl = rootEl.querySelector("#sw-op-scrubber");
  const toolTabsEl = rootEl.querySelector("#sw-pv-tool-tabs");
  const toolBodyEl = rootEl.querySelector("#sw-pv-tool-body");

  const tabMenuEl = document.getElementById("tab-command-menu");
  const pipEl = document.getElementById("pip-preview");
  const pipStageHost = document.getElementById("pip-stage-host");
  const pipCloseBtn = document.getElementById("pip-close-btn");
  const pipDragHandle = document.getElementById("pip-drag-handle");

  const bridge = createPreviewBridge(store);
  const renderer = createPreviewRenderer(pvStageHost, bridge, {
    onAdvance: () => {
      const len = store.state.story?.script?.length || 0;
      const next = Math.min(len - 1, (store.state.selectedIndex ?? 0) + 1);
      store.setPreviewProgress(next);
      focusNode(next);
    },
    onSelectChoice: (oi) => {
      const node = store.getSelectedNode();
      const target = node?.options?.[oi]?.target;
      if (target) jumpToLabel(target);
    },
    onRestart: () => {
      store.setPreviewProgress(0);
      focusNode(0);
    },
  }, store);
  const pipRenderer = createPreviewRenderer(pipStageHost, bridge, {
    onAdvance: () => {
      const len = store.state.story?.script?.length || 0;
      const next = Math.min(len - 1, (store.state.selectedIndex ?? 0) + 1);
      store.setPreviewProgress(next);
      focusNode(next);
    },
    onSelectChoice: (oi) => {
      const target = store.getSelectedNode()?.options?.[oi]?.target;
      if (target) jumpToLabel(target);
    },
    onRestart: () => {
      store.setPreviewProgress(0);
      focusNode(0);
    },
  }, store);

  let outlineSearch = "";
  let outlineCollapsed = false;
  let lastSnapshot = null;
  let previewDebounce = null;
  let isComposingIme = false;
  let tabMenuTargetIdx = null;
  let dragFromIdx = null;
  let editingProseIdx = null;
  let editingProseOriginal = "";
  let proseEditFinished = false;
  let cachedOutlineStory = null;
  let cachedOutline = [];

  function getOutline() {
    const story = store.state.story;
    if (story !== cachedOutlineStory) {
      cachedOutlineStory = story;
      cachedOutline = buildScriptOutline(story);
    }
    return cachedOutline;
  }

  function invalidateOutlineCache() {
    cachedOutlineStory = null;
  }

  function getProgressIndex() {
    const dbg = store.state.activeDebugIndex;
    if (typeof dbg === "number" && dbg >= 0) return dbg;
    const prog = store.state.previewProgressIndex;
    return typeof prog === "number" && prog >= 0 ? prog : 0;
  }

  function getProseEditableField(node) {
    if (!node) return null;
    if (node.type === "say" || node.type === "narrate") return "text";
    if (node.type === "label") return "name";
    if (node.type === "end") return "title";
    return null;
  }

  makeResizer(rootEl.querySelector("#sw-resizer-left"), () => outlineEl.offsetWidth, (w) => {
    outlineEl.style.width = `${w}px`;
  }, 170, 340, false);
  makeResizer(rootEl.querySelector("#sw-resizer-right"), () => pvColEl.offsetWidth, (w) => {
    pvColEl.style.width = `${w}px`;
  }, 290, 740, true);

  // Draggable PiP Window
  if (pipDragHandle && pipEl) {
    pipDragHandle.addEventListener("pointerdown", (e) => {
      if (e.target === pipCloseBtn) return;
      e.preventDefault();
      const rect = pipEl.getBoundingClientRect();
      const ox = e.clientX - rect.left;
      const oy = e.clientY - rect.top;
      const onMove = (ev) => {
        pipEl.style.left = `${Math.max(8, Math.min(window.innerWidth - rect.width - 8, ev.clientX - ox))}px`;
        pipEl.style.top = `${Math.max(8, Math.min(window.innerHeight - rect.height - 8, ev.clientY - oy))}px`;
        pipEl.style.right = "auto";
        pipEl.style.bottom = "auto";
      };
      const onUp = () => {
        window.removeEventListener("pointermove", onMove);
        window.removeEventListener("pointerup", onUp);
      };
      window.addEventListener("pointermove", onMove);
      window.addEventListener("pointerup", onUp);
    });
  }
  pipCloseBtn?.addEventListener("click", () => {
    store.state.previewOpts.pipOpen = false;
    pipEl?.classList.add("hidden");
    renderPreviewTopbar();
  });

  function autoResizeTextarea(ta) {
    if (!ta) return;
    ta.style.height = "auto";
    ta.style.height = `${Math.max(24, ta.scrollHeight)}px`;
  }

  function jumpToLabel(labelName) {
    const { labels } = getNodeLabels(store.state.story);
    const hit = labels.find((l) => l.label === labelName);
    if (!hit) {
      actions.toast(`未找到标签 *${labelName}`, "warn");
      return;
    }
    store.state.activeSectionLabel = null;
    focusNode(hit.index);
  }

  function focusNode(idx, scrollIntoView = true) {
    const script = store.state.story?.script;
    if (!Array.isArray(script) || script.length === 0) return;
    const safe = Math.max(0, Math.min(script.length - 1, Number(idx) || 0));
    store.selectNode(safe, "selection");
    if (scrollIntoView) {
      requestAnimationFrame(() => {
        const row = blockScrollEl.querySelector(`[data-block-idx="${safe}"]`);
        row?.scrollIntoView({ behavior: "smooth", block: "center" });
      });
    }
  }

  function schedulePreviewRender(immediate = false) {
    if (previewDebounce) clearTimeout(previewDebounce);
    const run = () => {
      if (!store.state.story || !store.state.previewOpts.autoFollow) {
        if (!store.state.story) {
          pvStageHost.innerHTML = `<div class="pv-stage-16x9"><div class="pv-bg-fallback"><div class="pv-bg-label">未加载剧情</div></div></div>`;
        }
        return;
      }
      const idx = store.state.selectedIndex ?? 0;
      lastSnapshot = computeStageSnapshotAt(store.state.story, idx, {
        inheritPrevious: store.state.previewOpts.inheritPrevious !== false,
      });
      renderer.render(lastSnapshot);
      if (store.state.previewOpts.pipOpen) {
        pipRenderer.render(lastSnapshot);
      }
      renderScrubber();
      renderPreviewTools();
    };
    if (immediate) run();
    else previewDebounce = setTimeout(run, 80);
  }

  // --- Tab Multi-Column Command & Expression Menu ---
  function closeTabMenu() {
    tabMenuEl?.classList.add("hidden");
    if (tabMenuEl) tabMenuEl.innerHTML = "";
    tabMenuTargetIdx = null;
  }

  function openTabMenu(anchorEl, targetIdx) {
    if (!tabMenuEl || !store.state.story) return;
    tabMenuTargetIdx = targetIdx;
    const curNode = store.state.story.script[targetIdx];
    const chars = Object.values(store.state.story.characters || {});
    const curCharId = curNode?.charId || chars[0]?.id || "";
    const curChar = store.state.story.characters?.[curCharId];
    let exprs = [];
    if (curChar?.source === "custom" && curChar?.dresses) {
      const dk = curNode?.dress || curChar.defaultDress || Object.keys(curChar.dresses)[0] || "default";
      exprs = Object.keys(curChar.dresses[dk] || curChar.dresses.default || {});
    }
    if (exprs.length === 0) {
      exprs = Object.keys(curChar?.stand?.expressions || { normal: "01", smile: "02", blush: "08h", surprised: "04" });
    }

    const renderMenu = (q = "") => {
      const ql = q.trim().toLowerCase();
      tabMenuEl.innerHTML = `
        <div class="lg-tab-menu-head">
          <input id="lg-tab-search" type="text" placeholder="搜索指令、角色或表情..." value="${esc(q)}" />
          <span class="badge badge-muted">插入到 #${targetIdx + 1}</span>
          <button id="lg-tab-close" class="lg-icon-btn">×</button>
        </div>
        <div class="lg-tab-menu-grid">
          <div class="lg-tab-col">
            <div class="lg-tab-col-title">切换说话角色（对白）</div>
            <div class="lg-pill-grid">
              ${chars.map((c) => `
                <button class="lg-expr-pill ${c.id === curCharId ? "active" : ""}" data-tab-char="${esc(c.id)}">
                  <span style="display:inline-block;width:7px;height:7px;border-radius:50%;background:${charColor(c.id)};margin-right:3px;"></span>${esc(c.name || c.id)}
                </button>
              `).join("") || '<span style="font-size:11px;color:var(--text-dim);">暂无角色</span>'}
            </div>
            <div class="lg-tab-col-title">快捷切换表情 (${esc(curChar?.name || curCharId || "角色")})</div>
            <div class="lg-pill-grid">
              ${exprs.map((ex) => `<button class="lg-expr-pill" data-tab-expr="${esc(ex)}">${esc(ex)}</button>`).join("")}
            </div>
            <div class="lg-tab-col-title">立绘站位</div>
            <div class="lg-pill-grid">
              <button class="lg-expr-pill" data-tab-pos="left">左侧</button>
              <button class="lg-expr-pill" data-tab-pos="center">居中</button>
              <button class="lg-expr-pill" data-tab-pos="right">右侧</button>
            </div>
          </div>
          ${TAB_COLUMNS.map((col) => {
            const filtered = col.items.filter((it) => !ql || it.label.toLowerCase().includes(ql) || it.type.toLowerCase().includes(ql));
            return `
              <div class="lg-tab-col">
                <div class="lg-tab-col-title">${esc(col.title)}</div>
                ${filtered.map((it) => `
                  <button class="lg-tab-cmd-btn" data-tab-insert="${it.type}">
                    <span>${it.icon} ${esc(it.label)}</span>
                    <span style="font-family:var(--font-mono);font-size:10px;color:var(--text-dim);">${it.type}</span>
                  </button>
                `).join("")}
              </div>
            `;
          }).join("")}
        </div>
      `;

      const searchEl = tabMenuEl.querySelector("#lg-tab-search");
      searchEl?.addEventListener("input", () => {
        const val = searchEl.value;
        renderMenu(val);
        const again = tabMenuEl.querySelector("#lg-tab-search");
        again?.focus();
        again?.setSelectionRange(val.length, val.length);
      });
      tabMenuEl.querySelector("#lg-tab-close")?.addEventListener("click", closeTabMenu);

      tabMenuEl.querySelectorAll("[data-tab-char]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const cid = btn.dataset.tabChar;
          const cname = store.state.story.characters?.[cid]?.name || cid;
          const node = store.state.story.script[targetIdx];
          if (node && (node.type === "narrate" || node.type === "say") && !node.text?.trim()) {
            store.convertNodeType(targetIdx, "say", (n) => {
              n.charId = cid;
              n.speaker = cname;
              n.text = node.text || "";
            });
            closeTabMenu();
            focusInlineInput(targetIdx);
          } else {
            const ins = store.insertNodeAt(targetIdx + 1, "say", (n) => {
              n.charId = cid;
              n.speaker = cname;
              n.text = "";
            });
            closeTabMenu();
            focusInlineInput(ins);
          }
        });
      });

      tabMenuEl.querySelectorAll("[data-tab-expr]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const ex = btn.dataset.tabExpr;
          const cid = curCharId || Object.keys(store.state.story.characters || {})[0] || "yoshino";
          store.insertNodeAt(targetIdx + 1, "expression", (n) => {
            n.charId = cid;
            n.expression = ex;
          });
          closeTabMenu();
        });
      });

      tabMenuEl.querySelectorAll("[data-tab-pos]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const pos = btn.dataset.tabPos;
          const cid = curCharId || Object.keys(store.state.story.characters || {})[0] || "yoshino";
          store.insertNodeAt(targetIdx + 1, "character", (n) => {
            n.charId = cid;
            n.action = "show";
            n.pos = pos;
          });
          closeTabMenu();
        });
      });

      tabMenuEl.querySelectorAll("[data-tab-insert]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const type = btn.dataset.tabInsert;
          const ins = store.insertNodeAt(targetIdx + 1, type);
          closeTabMenu();
          if (type === "say" || type === "narrate") focusInlineInput(ins);
        });
      });
    };

    renderMenu("");
    tabMenuEl.classList.remove("hidden");
    const rect = anchorEl?.getBoundingClientRect() || { left: 260, bottom: 160 };
    const mw = tabMenuEl.offsetWidth || 720;
    const mh = tabMenuEl.offsetHeight || 360;
    const left = Math.max(12, Math.min(window.innerWidth - mw - 12, rect.left));
    const top = Math.max(52, Math.min(window.innerHeight - mh - 16, rect.bottom + 6));
    tabMenuEl.style.left = `${left}px`;
    tabMenuEl.style.top = `${top}px`;
    tabMenuEl.querySelector("#lg-tab-search")?.focus();
  }

  document.addEventListener("click", (e) => {
    if (tabMenuEl && !tabMenuEl.classList.contains("hidden")) {
      if (!tabMenuEl.contains(e.target) && !e.target.closest(".lg-add-btn") && !e.target.closest("#sw-btn-insert")) {
        closeTabMenu();
      }
    }
  });
  window.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && tabMenuEl && !tabMenuEl.classList.contains("hidden")) {
      closeTabMenu();
    }
  });

  function focusInlineInput(idx) {
    requestAnimationFrame(() => {
      const ta = blockScrollEl.querySelector(`textarea[data-inline-idx="${idx}"]`);
      if (ta) {
        ta.focus();
        const len = ta.value.length;
        ta.setSelectionRange(len, len);
      }
    });
  }

  // --- Render Left Outline ---
  function renderOutline() {
    outlineEl.classList.toggle("collapsed", outlineCollapsed);
    if (outlineCollapsed) return;

    const st = store.state;
    const outline = getOutline();
    const activeSec = findSectionForIndex(outline, st.selectedIndex ?? 0);
    const ql = outlineSearch.trim().toLowerCase();
    const filtered = outline.filter((s) => !ql || s.title.toLowerCase().includes(ql) || s.label.toLowerCase().includes(ql));
    const chars = Object.values(st.story?.characters || {});

    outlineEl.innerHTML = `
      <div class="sw-outline-head">
        <div class="sw-outline-top">
          <strong style="font-size:12.5px;">剧本大纲 (${outline.length})</strong>
          <div style="display:flex;gap:3px;">
            <button id="sw-btn-add-sec" class="lg-icon-btn" title="新建章节标签 (label)">＋</button>
            <button id="sw-btn-toggle-sec-filter" class="lg-icon-btn ${st.activeSectionLabel ? "active" : ""}" title="仅看当前段 / 显示全部">◫</button>
            <button id="sw-btn-collapse-outline" class="lg-icon-btn" title="收起大纲">«</button>
          </div>
        </div>
        <input id="sw-outline-search" type="search" placeholder="搜索章节 / 标签..." value="${esc(outlineSearch)}" />
      </div>
      <div class="sw-outline-list">
        ${st.activeSectionLabel ? `
          <div style="padding:4px 8px 6px;">
            <button id="sw-clear-sec-filter" class="btn btn-xs btn-active" style="width:100%;">筛选：*${esc(st.activeSectionLabel)}（点击显示全部）</button>
          </div>
        ` : ""}
        <div class="sw-sec-group-title"><span>章节与片段</span><span>${st.story?.script?.length || 0} 块</span></div>
        ${filtered.map((s, si) => `
          <div class="sw-sec-item ${activeSec?.id === s.id ? "active" : ""}" data-sec-start="${s.startIndex}" data-sec-label="${esc(s.label)}">
            <span class="sw-sec-idx">${String(si + 1).padStart(2, "0")}</span>
            <span class="sw-sec-title" title="${esc(s.title)} · ${s.nodeCount} 块 · ${s.wordCount} 字">${s.isEntry ? "▸ " : ""}${esc(s.title)}</span>
            ${s.endingTitles.length > 0 ? `<span title="${esc(s.endingTitles.join(", "))}" style="color:var(--err);font-size:10px;">●</span>` : ""}
            ${s.refCount > 0 ? `<span class="sw-sec-ref" title="被引用 ${s.refCount} 次">${s.refCount}</span>` : ""}
            <span class="sw-sec-avatars">
              ${s.charIds.slice(0, 2).map((cid) => {
                const nm = st.story?.characters?.[cid]?.name || cid;
                return `<span class="sw-char-dot" style="background:${charColor(cid)};" title="${esc(nm)}">${esc(nm.slice(0, 1))}</span>`;
              }).join("")}
            </span>
          </div>
        `).join("") || '<div class="empty-hint">无匹配章节</div>'}
      </div>
      <div class="sw-outline-foot">
        <div style="font-size:10.5px;color:var(--text-dim);display:flex;justify-content:space-between;">
          <span>快速插入角色对白</span>
          <button id="sw-goto-chars" class="lg-sb-btn" style="padding:0;">管理 →</button>
        </div>
        <div class="sw-char-chips">
          ${chars.map((c) => `
            <button class="sw-char-chip" data-quick-char="${esc(c.id)}" title="在选中行后插入 ${esc(c.name)} 对白">
              <span style="width:7px;height:7px;border-radius:50%;background:${charColor(c.id)};"></span>${esc(c.name || c.id)}
            </button>
          `).join("") || '<span style="font-size:11px;color:var(--text-dim);">尚未定义角色</span>'}
        </div>
      </div>
    `;

    outlineEl.querySelector("#sw-outline-search")?.addEventListener("input", (e) => {
      outlineSearch = e.target.value;
      renderOutline();
      const inp = outlineEl.querySelector("#sw-outline-search");
      inp?.focus();
      inp?.setSelectionRange(outlineSearch.length, outlineSearch.length);
    });
    outlineEl.querySelector("#sw-btn-collapse-outline")?.addEventListener("click", () => {
      outlineCollapsed = true;
      renderOutline();
      renderDocBar();
    });
    outlineEl.querySelector("#sw-btn-add-sec")?.addEventListener("click", () => {
      const len = st.story?.script?.length || 0;
      const ins = store.insertNodeAt(len, "label");
      focusNode(ins);
      actions.toast("已在末尾添加新标签章节", "ok");
    });
    outlineEl.querySelector("#sw-btn-toggle-sec-filter")?.addEventListener("click", () => {
      if (st.activeSectionLabel) st.activeSectionLabel = null;
      else if (activeSec?.label) st.activeSectionLabel = activeSec.label;
      renderOutline();
      renderBlockArea();
    });
    outlineEl.querySelector("#sw-clear-sec-filter")?.addEventListener("click", () => {
      st.activeSectionLabel = null;
      renderOutline();
      renderBlockArea();
    });
    outlineEl.querySelectorAll("[data-sec-start]").forEach((el) => {
      el.addEventListener("click", () => focusNode(Number(el.dataset.secStart)));
    });
    outlineEl.querySelector("#sw-goto-chars")?.addEventListener("click", () => {
      st.assetSubView = "characters";
      store.setModule("assets");
    });
    outlineEl.querySelectorAll("[data-quick-char]").forEach((b) => {
      b.addEventListener("click", () => {
        const cid = b.dataset.quickChar;
        const cname = st.story?.characters?.[cid]?.name || cid;
        const after = (st.selectedIndex ?? (st.story?.script?.length || 1) - 1) + 1;
        const ins = store.insertNodeAt(after, "say", (n) => {
          n.charId = cid;
          n.speaker = cname;
          n.text = "";
        });
        focusInlineInput(ins);
      });
    });
  }

  // --- Render Center Doc Bar & Toolbar ---
  function renderDocBar() {
    const st = store.state;
    const outline = getOutline();
    const activeSec = findSectionForIndex(outline, st.selectedIndex ?? 0);
    docBarEl.innerHTML = `
      ${outlineCollapsed ? `<button id="sw-btn-expand-outline" class="lg-icon-btn" title="展开大纲">»</button>` : ""}
      <div class="sw-doc-tab" title="${esc(st.story?.title || "")}">
        <span>📄</span>
        <span>${esc(st.story?.title || st.storyId || "未加载")}${activeSec ? ` · ${esc(activeSec.title)}` : ""}</span>
      </div>
      <span style="margin-left:auto;font-size:11px;color:var(--text-dim);">
        选中 #${(st.selectedIndex ?? 0) + 1} / ${st.story?.script?.length || 0}
      </span>
    `;
    docBarEl.querySelector("#sw-btn-expand-outline")?.addEventListener("click", () => {
      outlineCollapsed = false;
      renderOutline();
      renderDocBar();
    });
  }

  function renderEditorToolbar() {
    const st = store.state;
    const vm = st.scriptViewMode || "cards";
    const cardStyle = st.uiPrefs?.cardStyle || "card";
    toolbarEl.innerHTML = `
      <div class="lg-seg">
        <button data-sw-vm="cards" class="${vm === "cards" ? "active" : ""}">卡片</button>
        <button data-sw-vm="prose" class="${vm === "prose" ? "active" : ""}">纯文本稿纸</button>
        <button data-sw-vm="json" class="${vm === "json" ? "active" : ""}">JSON</button>
      </div>
      <span class="tb-sep"></span>
      <button id="sw-btn-insert" class="btn btn-sm btn-primary" ${st.story ? "" : "disabled"}>＋ 插入指令 (Tab)</button>
      <button id="sw-btn-style" class="btn btn-sm" title="切换卡片样式 / 平铺样式">${cardStyle === "flat" ? "平铺样式" : "卡片样式"}</button>
      <span style="margin-left:auto;display:flex;align-items:center;gap:5px;">
        <span style="font-size:11px;color:var(--text-dim);">回车连续对白 · Tab 唤出指令 · 点击行号设断点</span>
      </span>
    `;

    toolbarEl.querySelectorAll("[data-sw-vm]").forEach((b) => {
      b.addEventListener("click", () => {
        st.scriptViewMode = b.dataset.swVm;
        renderEditorToolbar();
        renderBlockArea();
      });
    });
    toolbarEl.querySelector("#sw-btn-insert")?.addEventListener("click", (e) => {
      openTabMenu(e.currentTarget, st.selectedIndex ?? Math.max(0, (st.story?.script?.length || 1) - 1));
    });
    toolbarEl.querySelector("#sw-btn-style")?.addEventListener("click", () => {
      store.setUiPrefs({ cardStyle: cardStyle === "flat" ? "card" : "flat" });
      renderEditorToolbar();
      renderBlockArea();
    });
  }

  // --- Render Center Block / Prose / JSON ---
  function renderCardInnerHtml(node, idx, isCont, st) {
    const meta = NODE_TYPE_META[node.type] || { label: node.type, color: "#888" };
    const cc = charColor(node.charId);
    if (node.type === "say") {
      return `
        ${!isCont ? `
          <div class="lg-say-header">
            <span class="sw-char-dot" style="width:18px;height:18px;font-size:10px;background:${cc};margin:0;">${esc((node.speaker || node.charId || "?").slice(0, 1))}</span>
            <span class="lg-speaker-badge" style="--char-color:${cc};">${esc(node.speaker || node.charId || "未命名角色")}</span>
            ${node.voice ? `<span class="lg-pill">♪ ${esc(node.voice)}</span>` : ""}
          </div>
        ` : ""}
        <textarea class="lg-inline-text" data-inline-idx="${idx}" data-inline-field="text" rows="1" placeholder="输入角色对白...（Enter 连续对白，Tab 插入指令）">${esc(node.text || "")}</textarea>
      `;
    }
    if (node.type === "narrate") {
      return `<textarea class="lg-inline-text" data-inline-idx="${idx}" data-inline-field="text" rows="1" placeholder="输入旁白叙述...（Enter 新建段落，Tab 切换角色/指令）">${esc(node.text || "")}</textarea>`;
    }
    if (node.type === "label") {
      return `
        <div class="lg-block-head" style="margin:0;">
          <span class="lg-block-type-chip" style="color:var(--accent);border-color:var(--accent-border);">🏷 章节标签</span>
          <strong style="font-family:var(--font-mono);font-size:13px;">*${esc(node.name || "")}</strong>
        </div>
      `;
    }
    if (node.type === "background") {
      return `
        <div class="lg-block-head" style="margin:0;">
          <span class="lg-block-type-chip">${node.isCg ? "CG 画面" : "背景"}</span>
          <strong style="font-size:12.5px;">${esc(node.src || node.color || "纯色舞台")}</strong>
          <div class="lg-block-inline-meta">
            ${node.diff ? `<span class="lg-pill">差分 ${esc(node.diff)}</span>` : ""}
            <span class="lg-pill">${esc(node.source || "original")}</span>
          </div>
        </div>
      `;
    }
    if (node.type === "transition") {
      return `
        <div class="lg-block-head" style="margin:0;">
          <span class="lg-block-type-chip">转场</span>
          <strong style="font-size:12.5px;">${esc(node.effect || "fade_in")}</strong>
          ${node.src ? `<span style="font-size:12px;color:var(--text-muted);">${esc(node.src)}</span>` : ""}
          <div class="lg-block-inline-meta">
            <span class="lg-pill">${esc(node.duration ?? 0)}ms</span>
            ${node.easing ? `<span class="lg-pill">${esc(node.easing)}</span>` : ""}
          </div>
        </div>
      `;
    }
    if (node.type === "character" || node.type === "expression") {
      const charDef = st.story?.characters?.[node.charId];
      const cname = charDef?.name || node.charId || "角色";
      const effScale = node.scale !== undefined ? clampScale(node.scale, 1) : null;
      return `
        <div class="lg-block-head" style="margin:0;">
          <span class="lg-block-type-chip">${node.type === "character" ? "立绘" : "表情"}</span>
          <span class="lg-speaker-badge" style="--char-color:${cc};">${esc(cname)}</span>
          <div class="lg-block-inline-meta">
            ${node.action ? `<span class="lg-pill">${esc(node.action)}</span>` : ""}
            ${node.pos ? `<span class="lg-pill">${esc(node.pos)}</span>` : ""}
            ${node.dress ? `<span class="lg-pill">${esc(node.dress)}</span>` : ""}
            ${node.expression ? `<span class="lg-pill" style="color:var(--accent);">${esc(node.expression)}</span>` : ""}
            ${effScale !== null ? `<span class="lg-pill">${effScale}×</span>` : ""}
          </div>
        </div>
      `;
    }
    if (node.type === "audio" || node.type === "sound" || node.type === "voice") {
      return `
        <div class="lg-block-head" style="margin:0;">
          <span class="lg-block-type-chip">${node.type === "audio" ? "BGM" : node.type === "sound" ? "SE" : "语音"}</span>
          <span style="font-family:var(--font-mono);font-size:12px;">${esc(node.action || "play")} ${esc(node.src || "")}</span>
          <div class="lg-block-inline-meta">
            ${node.volume !== undefined ? `<span class="lg-pill">音量 ${node.volume}</span>` : ""}
            ${node.loop ? `<span class="lg-pill">循环</span>` : ""}
          </div>
        </div>
      `;
    }
    if (node.type === "choice") {
      const opts = Array.isArray(node.options) ? node.options : [];
      return `
        <div class="lg-block-head">
          <span class="lg-block-type-chip" style="color:var(--purple);">⑂ 选项分支</span>
          <strong style="font-size:12.5px;">${esc(node.prompt || "请做出选择")}</strong>
        </div>
        <div class="lg-choice-items">
          ${opts.map((o, oi) => `
            <div class="lg-choice-row">
              <span class="lg-choice-letter">${String.fromCharCode(65 + oi)}</span>
              <span style="flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${esc(o.text || "")}</span>
              ${o.condition ? `<span class="badge badge-warn">条件</span>` : ""}
              ${o.target ? `<span class="lg-pill clickable" data-jump-lbl="${esc(o.target)}">→ *${esc(o.target)}</span>` : ""}
            </div>
          `).join("")}
        </div>
      `;
    }
    if (node.type === "if") {
      const brs = Array.isArray(node.branches) ? node.branches : [];
      return `
        <div class="lg-block-head" style="margin:0;">
          <span class="lg-block-type-chip" style="color:var(--warn);">⑁ 条件分支</span>
          <span style="font-size:12px;">${brs.length > 0 ? `${brs.length} 条规则` : "单条件判断"}</span>
          <div class="lg-block-inline-meta">
            ${brs.map((b, bi) => b.target ? `<span class="lg-pill clickable" data-jump-lbl="${esc(b.target)}">分支${bi + 1}→*${esc(b.target)}</span>` : "").join("")}
            ${node.defaultTarget ? `<span class="lg-pill clickable" data-jump-lbl="${esc(node.defaultTarget)}">默认→*${esc(node.defaultTarget)}</span>` : ""}
          </div>
        </div>
      `;
    }
    if (node.type === "set") {
      return `
        <div class="lg-block-head" style="margin:0;">
          <span class="lg-block-type-chip">变量赋值</span>
          <span style="font-family:var(--font-mono);font-size:12px;color:var(--info);">${esc(node.var || "")}</span>
          <span style="font-family:var(--font-mono);font-size:12px;">${esc(node.op || "=")}</span>
          <span style="font-family:var(--font-mono);font-size:12px;color:var(--gold);">${esc(node.valueVar ? `$${node.valueVar}` : JSON.stringify(node.value))}</span>
        </div>
      `;
    }
    if (node.type === "jump") {
      return `
        <div class="lg-block-head" style="margin:0;">
          <span class="lg-block-type-chip">↪ 跳转</span>
          <span class="lg-pill clickable" data-jump-lbl="${esc(node.target || "")}">→ *${esc(node.target || "(未指定)")}</span>
        </div>
      `;
    }
    if (node.type === "wait") {
      return `
        <div class="lg-block-head" style="margin:0;">
          <span class="lg-block-type-chip">⏱ 等待</span>
          <span class="lg-pill">${esc(node.mode || "timeout")}</span>
          <span class="lg-pill">${esc(node.duration ?? node.ms ?? 0)}ms</span>
        </div>
      `;
    }
    if (node.type === "end") {
      return `
        <div class="lg-block-head" style="margin:0;">
          <span class="lg-block-type-chip" style="color:var(--err);border-color:var(--err);">◎ 剧情结局</span>
          <strong style="font-size:12.5px;color:var(--err);">${esc(node.title || node.endingId || "Ending")}</strong>
          <span class="lg-pill" style="margin-left:auto;">${esc(node.endingId || "")}</span>
        </div>
      `;
    }
    return `<div class="lg-block-head" style="margin:0;"><span class="lg-block-type-chip">${esc(meta.label)}</span><span style="font-size:11.5px;color:var(--text-muted);">${esc(JSON.stringify(node).slice(0, 60))}</span></div>`;
  }

  function renderCardHtml(node, idx, prevNode, st) {
    const isSel = st.selectedIndex === idx;
    const isProg = getProgressIndex() === idx;
    const hasBp = store.hasBreakpoint(idx);
    const isDbg = st.activeDebugIndex === idx;
    const isCont = node.type === "say" && prevNode?.type === "say" && prevNode.charId && prevNode.charId === node.charId;
    const cc = charColor(node.charId);
    const cls = [
      "lg-block-row",
      isSel ? "selected" : "",
      isProg ? "is-progress" : "",
      hasBp ? "has-bp" : "",
      isDbg ? "is-debug-active" : "",
      node.type === "say" ? "is-say" : "",
      isCont ? "is-grouped-cont" : "",
      node.type === "label" ? "is-label" : "",
      node.type === "end" ? "is-end" : "",
      node.type === "choice" ? "is-choice" : "",
      node.type === "if" ? "is-if" : "",
      (node.type === "background" || node.type === "transition") ? "is-scene" : "",
      (node.type === "audio" || node.type === "sound" || node.type === "voice") ? "is-audio" : "",
    ].filter(Boolean).join(" ");

    const actionsHtml = `
      <div class="lg-block-actions">
        <button data-bact="up" data-bidx="${idx}" title="上移">↑</button>
        <button data-bact="down" data-bidx="${idx}" title="下移">↓</button>
        <button data-bact="dup" data-bidx="${idx}" title="复制">⧉</button>
        <button data-bact="dbg" data-bidx="${idx}" title="从此行调试">▶</button>
        <button class="del" data-bact="del" data-bidx="${idx}" title="删除">×</button>
      </div>
    `;
    const inner = renderCardInnerHtml(node, idx, isCont, st);
    return `
      <div class="${cls}" data-block-idx="${idx}" draggable="true" style="--char-color:${cc};">
        <div class="lg-block-gutter" data-bp-idx="${idx}" title="点击切换断点">
          <span class="lg-ln">${idx + 1}</span>
          ${hasBp ? '<span class="lg-bp-dot"></span>' : ""}
          <button class="lg-add-btn" data-insert-after="${idx}" title="在此后插入指令 (Tab)">＋</button>
        </div>
        <div class="lg-block-card">
          ${inner}
          ${actionsHtml}
        </div>
      </div>
    `;
  }

  function renderBlockArea() {
    const st = store.state;
    const script = st.story?.script;
    if (!Array.isArray(script) || script.length === 0) {
      blockScrollEl.innerHTML = `<div class="empty-hint">暂无剧本内容，点击上方「＋ 插入指令」开始创作。</div>`;
      nextFlowEl.innerHTML = "";
      return;
    }

    const vm = st.scriptViewMode || "cards";
    if (vm === "json") {
      const view = st.jsonView || "story";
      const content = view === "node"
        ? JSON.stringify(store.getSelectedNode() || {}, null, 2)
        : view === "editor"
          ? JSON.stringify(st.editor || {}, null, 2)
          : JSON.stringify(st.story || {}, null, 2);
      const editable = view !== "editor";
      blockScrollEl.innerHTML = `
        <div style="max-width:860px;margin:0 auto;">
          <div style="display:flex;gap:6px;margin-bottom:8px;align-items:center;flex-wrap:wrap;">
            <button class="btn btn-sm ${view === "node" ? "btn-active" : ""}" data-sw-jv="node">当前块 (#${(st.selectedIndex ?? 0) + 1})</button>
            <button class="btn btn-sm ${view === "story" ? "btn-active" : ""}" data-sw-jv="story">story.json（运行时）</button>
            <button class="btn btn-sm ${view === "editor" ? "btn-active" : ""}" data-sw-jv="editor">story.editor.json（布局只读）</button>
            ${editable ? `<button id="sw-json-apply" class="btn btn-sm btn-primary">应用修改并同步</button>` : ""}
          </div>
          ${editable
            ? `<textarea id="sw-json-area" class="json-editor-area" style="min-height:460px;" spellcheck="false">${esc(content)}</textarea>`
            : `<pre class="json-preview" style="background:var(--bg-card);padding:12px;border-radius:8px;border:1px solid var(--border);">${esc(content)}</pre>`}
        </div>
      `;
      blockScrollEl.querySelectorAll("[data-sw-jv]").forEach((b) => {
        b.addEventListener("click", () => {
          st.jsonView = b.dataset.swJv;
          renderBlockArea();
        });
      });
      blockScrollEl.querySelector("#sw-json-apply")?.addEventListener("click", () => {
        try {
          const parsed = JSON.parse(blockScrollEl.querySelector("#sw-json-area").value);
          if (st.jsonView === "node") store.applyNodeJson(st.selectedIndex, parsed);
          else store.applyFullStoryJson(parsed);
          actions.toast("已应用 JSON 修改并同步", "ok");
        } catch (err) {
          actions.toast(`JSON 应用失败：${err.message}`, "error");
        }
      });
      nextFlowEl.innerHTML = "";
      return;
    }

    if (vm === "prose") {
      const prevScrollTop = blockScrollEl.scrollTop;
      const selIdx = st.selectedIndex ?? 0;
      const progIdx = getProgressIndex();

      const buildProseRowHtml = (n, i) => {
        const isSel = selIdx === i;
        const isProg = progIdx === i;
        const editableField = getProseEditableField(n);
        const isEditing = editingProseIdx === i && Boolean(editableField);
        const rowCls = [
          n.type === "label" ? "lg-prose-label" : "lg-prose-line",
          isSel ? "selected" : "",
          isProg ? "is-progress" : "",
          editableField ? "is-editable" : "",
          isEditing ? "is-editing" : "",
        ].filter(Boolean).join(" ");
        const badges = `<span class="lg-prose-badges">${isSel ? '<span class="lg-prose-badge-sel">选中</span>' : ""}${isProg ? '<span class="lg-prose-badge-prog">进行到</span>' : ""}</span>`;
        const num = `<span class="lg-prose-num">#${i + 1}</span>`;
        const tip = editableField ? ' title="单击选中 · 双击直接编辑"' : ' title="单击选中"';

        if (isEditing) {
          const val = String(n[editableField] ?? "");
          const prefix = n.type === "say"
            ? `<strong class="lg-prose-speaker">【${esc(n.speaker || n.charId || "未命名角色")}】</strong>`
            : n.type === "label"
              ? `<span class="lg-prose-prefix">*</span>`
              : n.type === "end"
                ? `<span class="lg-prose-prefix" style="color:var(--err);">结局：</span>`
                : "";
          return `<div class="${rowCls}" data-prose-idx="${i}">${num}${prefix}<textarea class="lg-prose-edit-ta" data-prose-edit-idx="${i}" data-prose-field="${editableField}" rows="${n.type === "label" || n.type === "end" ? 1 : 2}">${esc(val)}</textarea>${badges}</div>`;
        }

        if (n.type === "label") return `<div class="${rowCls}" data-prose-idx="${i}"${tip}>${num}*${esc(n.name || "")}${badges}</div>`;
        if (n.type === "say") return `<div class="${rowCls}" data-prose-idx="${i}"${tip}>${num}<strong class="lg-prose-speaker">【${esc(n.speaker || n.charId || "未命名角色")}】</strong><span class="lg-prose-text">${esc(n.text || "")}</span>${badges}</div>`;
        if (n.type === "narrate") return `<div class="${rowCls}" data-prose-idx="${i}"${tip}>${num}<span class="lg-prose-text">${esc(n.text || "")}</span>${badges}</div>`;
        if (n.type === "choice") return `<div class="${rowCls}" data-prose-idx="${i}"${tip}>${num}<span class="lg-prose-directive">选项：${(n.options || []).map((o) => esc(o.text)).join(" / ")}</span>${badges}</div>`;
        if (n.type === "end") return `<div class="${rowCls}" data-prose-idx="${i}"${tip}>${num}<span class="lg-prose-directive" style="color:var(--err);">结局：${esc(n.title || n.endingId || "")}</span>${badges}</div>`;
        return `<div class="${rowCls}" data-prose-idx="${i}"${tip}>${num}<span class="lg-prose-directive">[${esc(n.type)}] ${esc(n.src || n.effect || n.expression || n.var || n.target || "")}</span>${badges}</div>`;
      };

      blockScrollEl.innerHTML = `
        <div class="lg-prose-paper">
          <div class="lg-prose-title">${esc(st.story.title || st.storyId)}</div>
          <div class="lg-prose-legend">
            <span class="lg-prose-legend-item"><i class="lg-prose-swatch sel"></i>选中块 #<span id="lg-prose-sel-num">${selIdx + 1}</span></span>
            <span class="lg-prose-legend-item"><i class="lg-prose-swatch prog"></i>进行到 #<span id="lg-prose-prog-num">${progIdx + 1}</span></span>
            <span class="lg-prose-legend-hint">双击对白/旁白/标签/结局块直接编辑（Enter 保存，Shift+Enter 换行，Esc 取消）</span>
          </div>
          ${script.map((n, i) => buildProseRowHtml(n, i)).join("")}
        </div>
      `;
      blockScrollEl.scrollTop = prevScrollTop;

      const finishProseEdit = (commit, idx, field) => {
        if (proseEditFinished || editingProseIdx !== idx) return;
        proseEditFinished = true;
        if (!commit) {
          store.updateNode(idx, (node) => { node[field] = editingProseOriginal; }, "inlineEdit", `prose:${idx}`, "取消编辑");
          const inspEl = document.querySelector(`#lg-drawer-body [data-prop="${field}"]`);
          if (inspEl && store.state.selectedIndex === idx) inspEl.value = editingProseOriginal;
          schedulePreviewRender(false);
        } else {
          const ta = blockScrollEl.querySelector(`textarea[data-prose-edit-idx="${idx}"]`);
          if (ta) {
            const val = ta.value;
            store.updateNode(idx, (node) => { node[field] = val; }, "inlineEdit", `prose:${idx}`, "编辑稿纸");
            const inspEl = document.querySelector(`#lg-drawer-body [data-prop="${field}"]`);
            if (inspEl && store.state.selectedIndex === idx) inspEl.value = val;
            schedulePreviewRender(false);
          }
        }
        editingProseIdx = null;
        editingProseOriginal = "";
        isComposingIme = false;
        renderBlockArea();
      };

      blockScrollEl.querySelectorAll("[data-prose-idx]").forEach((el) => {
        const idx = Number(el.dataset.proseIdx);
        el.addEventListener("click", (e) => {
          if (e.target.closest("textarea.lg-prose-edit-ta")) return;
          focusNode(idx, false);
        });
        el.addEventListener("dblclick", (e) => {
          if (e.target.closest("textarea.lg-prose-edit-ta")) return;
          const node = store.state.story?.script?.[idx];
          const field = getProseEditableField(node);
          if (!field) return;
          e.preventDefault();
          if (editingProseIdx !== null && editingProseIdx !== idx) {
            const prevField = getProseEditableField(store.state.story?.script?.[editingProseIdx]);
            if (prevField) finishProseEdit(true, editingProseIdx, prevField);
          }
          editingProseIdx = idx;
          editingProseOriginal = String(node[field] ?? "");
          proseEditFinished = false;
          store.selectNode(idx, "selection");
          renderBlockArea();
        });
      });

      const activeTa = blockScrollEl.querySelector(`textarea[data-prose-edit-idx="${editingProseIdx}"]`);
      if (activeTa) {
        const idx = Number(activeTa.dataset.proseEditIdx);
        const field = activeTa.dataset.proseField;
        autoResizeTextarea(activeTa);
        activeTa.focus();
        const endPos = activeTa.value.length;
        activeTa.setSelectionRange(endPos, endPos);

        const applyLive = () => {
          autoResizeTextarea(activeTa);
          store.updateNode(idx, (node) => { node[field] = activeTa.value; }, "inlineEdit", `prose:${idx}`, "编辑稿纸");
          const inspEl = document.querySelector(`#lg-drawer-body [data-prop="${field}"]`);
          if (inspEl && inspEl !== activeTa && store.state.selectedIndex === idx) inspEl.value = activeTa.value;
          schedulePreviewRender(false);
        };

        activeTa.addEventListener("compositionstart", () => { isComposingIme = true; });
        activeTa.addEventListener("compositionend", () => {
          isComposingIme = false;
          applyLive();
        });
        activeTa.addEventListener("input", () => {
          if (isComposingIme) {
            autoResizeTextarea(activeTa);
            return;
          }
          applyLive();
        });
        activeTa.addEventListener("keydown", (e) => {
          if (e.isComposing || isComposingIme) return;
          if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            finishProseEdit(true, idx, field);
          } else if (e.key === "Escape") {
            e.preventDefault();
            finishProseEdit(false, idx, field);
          }
        });
        activeTa.addEventListener("blur", () => {
          finishProseEdit(true, idx, field);
        });
      }

      nextFlowEl.innerHTML = "";
      return;
    }

    // Cards view
    const outline = getOutline();
    let indices = script.map((_, i) => i);
    if (st.activeSectionLabel) {
      const targetSec = outline.find((s) => s.label === st.activeSectionLabel);
      if (targetSec) {
        indices = [];
        for (let i = targetSec.startIndex; i <= targetSec.endIndex; i++) indices.push(i);
      }
    }

    const styleCls = st.uiPrefs?.cardStyle === "flat" ? "style-flat" : "";
    blockScrollEl.innerHTML = `
      <div class="lg-block-list ${styleCls}">
        ${indices.map((idx, pos) => renderCardHtml(script[idx], idx, pos > 0 ? script[indices[pos - 1]] : null, st)).join("")}
      </div>
    `;

    // Bind auto-resize & IME-safe inline text editing
    blockScrollEl.querySelectorAll("textarea[data-inline-idx]").forEach((ta) => {
      autoResizeTextarea(ta);
      const idx = Number(ta.dataset.inlineIdx);
      ta.addEventListener("focus", () => {
        if (st.selectedIndex !== idx) {
          store.selectNode(idx, "selection");
        }
      });
      ta.addEventListener("compositionstart", () => { isComposingIme = true; });
      ta.addEventListener("compositionend", () => {
        isComposingIme = false;
        autoResizeTextarea(ta);
        store.updateNode(idx, (n) => { n.text = ta.value; }, "inlineEdit", `say:${idx}`, "编辑台词");
        const inspTa = document.querySelector('#lg-drawer-body [data-prop="text"]');
        if (inspTa && inspTa !== ta && store.state.selectedIndex === idx) inspTa.value = ta.value;
        schedulePreviewRender(false);
      });
      ta.addEventListener("input", () => {
        autoResizeTextarea(ta);
        if (isComposingIme) return;
        store.updateNode(idx, (n) => { n.text = ta.value; }, "inlineEdit", `say:${idx}`, "编辑台词");
        const inspTa = document.querySelector('#lg-drawer-body [data-prop="text"]');
        if (inspTa && inspTa !== ta && store.state.selectedIndex === idx) inspTa.value = ta.value;
        schedulePreviewRender(false);
      });
      ta.addEventListener("keydown", (e) => {
        if (e.isComposing || isComposingIme) return;
        if (e.key === "Enter" && !e.shiftKey) {
          e.preventDefault();
          const cur = store.state.story.script[idx];
          if (cur.type === "say") {
            const ins = store.insertNodeAt(idx + 1, "say", (n) => {
              n.charId = cur.charId || "";
              n.speaker = cur.speaker || "";
              n.text = "";
            });
            focusInlineInput(ins);
          } else {
            const ins = store.insertNodeAt(idx + 1, "narrate", (n) => { n.text = ""; });
            focusInlineInput(ins);
          }
        } else if (e.key === "Tab") {
          e.preventDefault();
          openTabMenu(ta, idx);
        }
      });
    });

    // Row selection, breakpoint toggle, quick actions & drag reorder / asset drop
    blockScrollEl.querySelectorAll(".lg-block-row").forEach((row) => {
      const idx = Number(row.dataset.blockIdx);
      row.addEventListener("click", (e) => {
        if (e.target.closest("button") || e.target.closest(".lg-pill.clickable") || e.target.closest("textarea") || e.target.closest("[data-bp-idx]")) return;
        store.selectNode(idx, "selection");
      });
      row.addEventListener("dragstart", (e) => {
        if (e.target.closest("textarea")) { e.preventDefault(); return; }
        dragFromIdx = idx;
        e.dataTransfer.setData("text/x-scm-block-idx", String(idx));
        e.dataTransfer.effectAllowed = "move";
      });
      row.addEventListener("dragover", (e) => {
        e.preventDefault();
        row.classList.add("drag-over");
      });
      row.addEventListener("dragleave", () => row.classList.remove("drag-over"));
      row.addEventListener("drop", (e) => {
        e.preventDefault();
        row.classList.remove("drag-over");
        const assetRaw = e.dataTransfer.getData("application/x-senren-asset");
        if (assetRaw) {
          try {
            const asset = JSON.parse(assetRaw);
            const node = store.state.story.script[idx];
            if (canBindAssetToNode(asset, node).ok) {
              const res = store.bindAssetToNode(idx, asset);
              actions.toast(res.message || "已绑定素材", res.ok ? "ok" : "error");
            } else {
              const res = store.createNodeFromAsset(asset);
              actions.toast(res.message || "已插入新素材节点", res.ok ? "ok" : "error");
            }
          } catch {}
          return;
        }
        const from = dragFromIdx;
        dragFromIdx = null;
        if (from !== null && from !== idx) {
          store.moveNodeOrder(from, idx - from);
        }
      });
    });

    blockScrollEl.querySelectorAll("[data-bp-idx]").forEach((g) => {
      g.addEventListener("click", (e) => {
        if (e.target.closest(".lg-add-btn")) return;
        const idx = Number(g.dataset.bpIdx);
        const on = store.toggleBreakpoint(idx);
        actions.toast(on ? `已在 #${idx + 1} 设置断点` : `已移除 #${idx + 1} 断点`, "info");
      });
    });

    blockScrollEl.querySelectorAll("[data-insert-after]").forEach((b) => {
      b.addEventListener("click", (e) => {
        e.stopPropagation();
        openTabMenu(b, Number(b.dataset.insertAfter));
      });
    });

    blockScrollEl.querySelectorAll("[data-jump-lbl]").forEach((pill) => {
      pill.addEventListener("click", (e) => {
        e.stopPropagation();
        jumpToLabel(pill.dataset.jumpLbl);
      });
    });

    blockScrollEl.querySelectorAll("[data-bact]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        const act = btn.dataset.bact;
        const idx = Number(btn.dataset.bidx);
        if (act === "up") store.moveNodeOrder(idx, -1);
        else if (act === "down") store.moveNodeOrder(idx, 1);
        else if (act === "dup") { store.selectNode(idx); actions.duplicateSelected(); }
        else if (act === "dbg") actions.openPreview?.(idx);
        else if (act === "del") { store.selectNode(idx); actions.requestDeleteSelection(); }
      });
    });

    // Next-flow footer strip
    const curSec = findSectionForIndex(outline, st.selectedIndex ?? 0);
    if (curSec) {
      const outs = curSec.outgoingTargets || [];
      nextFlowEl.innerHTML = `
        <span>⑂ <strong>后续流程</strong>（${esc(curSec.title)}）：</span>
        ${outs.length > 0
          ? outs.map((t) => `<span class="lg-pill clickable" data-nf-lbl="${esc(t.label)}">→ *${esc(t.label)}</span>`).join("")
          : curSec.endingTitles.length > 0
            ? `<span class="badge badge-err">结局：${esc(curSec.endingTitles.join(" / "))}</span>`
            : `<span style="color:var(--text-dim);">顺序进入下一段</span>`}
        <button id="sw-open-map" class="lg-sb-btn" style="margin-left:auto;color:var(--accent);">在叙事地图查看 ↗</button>
      `;
      nextFlowEl.querySelectorAll("[data-nf-lbl]").forEach((p) => {
        p.addEventListener("click", () => jumpToLabel(p.dataset.nfLbl));
      });
      nextFlowEl.querySelector("#sw-open-map")?.addEventListener("click", () => {
        st.mapSubView = "story_map";
        store.setModule("map");
      });
    } else {
      nextFlowEl.innerHTML = "";
    }
  }

  // --- Render Right Live Preview Pane ---
  function renderPreviewTopbar() {
    const po = store.state.previewOpts;
    pvTopEl.innerHTML = `
      <span style="font-size:12px;font-weight:600;">实时预览</span>
      <button id="sw-pv-scope" class="btn btn-xs ${po.inheritPrevious ? "btn-active" : ""}" title="继承前文路径推演舞台状态 / 仅当前段局部推演">
        ${po.inheritPrevious ? "继承前文" : "局部预览"}
      </button>
      <div style="margin-left:auto;display:flex;gap:3px;align-items:center;">
        <button id="sw-pv-loc" class="lg-icon-btn" title="滚动剧本到当前预览行">⌖</button>
        <button id="sw-pv-reload" class="lg-icon-btn" title="刷新预览">↻</button>
        <button id="sw-pv-shot" class="lg-icon-btn" title="导出 16:9 模拟截图 PNG">📷</button>
        <button id="sw-pv-pip" class="lg-icon-btn ${po.pipOpen ? "active" : ""}" title="画中画浮窗">⧉</button>
      </div>
    `;
    pvTopEl.querySelector("#sw-pv-scope")?.addEventListener("click", () => {
      po.inheritPrevious = !po.inheritPrevious;
      renderPreviewTopbar();
      schedulePreviewRender(true);
    });
    pvTopEl.querySelector("#sw-pv-loc")?.addEventListener("click", () => focusNode(store.state.selectedIndex ?? 0, true));
    pvTopEl.querySelector("#sw-pv-reload")?.addEventListener("click", () => {
      bridge.clearCache();
      schedulePreviewRender(true);
    });
    pvTopEl.querySelector("#sw-pv-shot")?.addEventListener("click", () => {
      if (lastSnapshot) renderer.captureStagePng(lastSnapshot);
    });
    pvTopEl.querySelector("#sw-pv-pip")?.addEventListener("click", () => {
      po.pipOpen = !po.pipOpen;
      pipEl?.classList.toggle("hidden", !po.pipOpen);
      if (po.pipOpen && lastSnapshot) pipRenderer.render(lastSnapshot);
      renderPreviewTopbar();
    });
  }

  function renderScrubber() {
    const len = store.state.story?.script?.length || 0;
    const cur = store.state.selectedIndex ?? 0;
    const progIdx = getProgressIndex();
    if (len === 0) {
      scrubberEl.innerHTML = "";
      return;
    }
    scrubberEl.innerHTML = `
      <span>OP</span>
      <button id="sw-op-adv" class="btn btn-xs" title="推进到下一块并更新进行到进度">▶</button>
      <input id="sw-op-range" type="range" min="0" max="${len - 1}" value="${cur}" />
      <span>${cur + 1}/${len}</span>
      <button id="sw-op-set-prog" class="btn btn-xs" title="将当前选中块设为“进行到”进度">📍 进度 #${progIdx + 1}</button>
    `;
    scrubberEl.querySelector("#sw-op-range")?.addEventListener("input", (e) => {
      const val = Number(e.target.value);
      store.setPreviewProgress(val);
      focusNode(val, true);
    });
    scrubberEl.querySelector("#sw-op-adv")?.addEventListener("click", () => {
      const next = Math.min(len - 1, getProgressIndex() + 1);
      store.setPreviewProgress(next);
      focusNode(next, true);
    });
    scrubberEl.querySelector("#sw-op-set-prog")?.addEventListener("click", () => {
      const sel = store.state.selectedIndex ?? 0;
      store.setPreviewProgress(sel);
      actions.toast(`已将进行到进度设为 #${sel + 1}`, "info");
    });
  }

  function renderPreviewTools() {
    const st = store.state;
    const po = st.previewOpts;
    const isBasic = st.uiPrefs?.layoutMode === "basic";
    const tabs = [
      { key: "overview", label: "概览" },
      { key: "vars", label: "变量" },
      { key: "stage", label: "演出状态" },
      { key: "sources", label: "状态来源" },
      ...(isBasic ? [{ key: "inspector", label: "检查器" }] : []),
    ];
    if (!tabs.some((t) => t.key === po.toolTab)) po.toolTab = "overview";

    toolTabsEl.innerHTML = tabs.map((t) => `
      <button class="diag-tab ${po.toolTab === t.key ? "active" : ""}" data-pv-ttab="${t.key}">${esc(t.label)}</button>
    `).join("");
    toolTabsEl.querySelectorAll("[data-pv-ttab]").forEach((b) => {
      b.addEventListener("click", () => {
        po.toolTab = b.dataset.pvTt || b.dataset.pvTtab;
        renderPreviewTools();
      });
    });

    const snap = lastSnapshot;
    if (po.toolTab === "inspector" && isBasic) {
      mountInspectorFn?.(toolBodyEl);
      return;
    }
    if (!snap) {
      toolBodyEl.innerHTML = `<div class="empty-hint">选择任意剧本块查看状态</div>`;
      return;
    }

    if (po.toolTab === "overview") {
      toolBodyEl.innerHTML = `
        <table class="data-table">
          <tbody>
            <tr><td style="color:var(--text-muted);width:84px;">所属段</td><td><strong>${esc(snap.currentSection?.title || "入口")}</strong></td></tr>
            <tr><td style="color:var(--text-muted);">预览范围</td><td>${snap.inheritPrevious ? "继承前文路径" : "仅当前段局部"}</td></tr>
            <tr><td style="color:var(--text-muted);">定位块</td><td style="font-family:var(--font-mono);">#${snap.currentNodeIndex + 1} / ${st.story?.script?.length || 0} (${esc(snap.currentNode?.type || "")})</td></tr>
            <tr><td style="color:var(--text-muted);">背景/CG</td><td style="font-family:var(--font-mono);">${esc(snap.currentScene?.src || "纯色")}</td></tr>
            <tr><td style="color:var(--text-muted);">BGM</td><td style="font-family:var(--font-mono);">${esc(snap.bgmState?.src || "无")} (${esc(snap.bgmState?.state)})</td></tr>
          </tbody>
        </table>
      `;
    } else if (po.toolTab === "vars") {
      const entries = Object.entries(snap.localVars || {});
      toolBodyEl.innerHTML = `
        <table class="data-table">
          <thead><tr><th>变量</th><th>当前推演值</th></tr></thead>
          <tbody>
            ${entries.map(([k, v]) => `<tr><td style="font-family:var(--font-mono);color:var(--accent);">${esc(k)}</td><td>${esc(JSON.stringify(v))}</td></tr>`).join("") || '<tr><td colspan="2" style="color:var(--text-dim);">无局部变量</td></tr>'}
          </tbody>
        </table>
      `;
    } else if (po.toolTab === "stage") {
      const chars = Object.values(snap.currentCharacterStates || {});
      toolBodyEl.innerHTML = `
        <div style="font-size:11px;color:var(--text-dim);margin-bottom:5px;">在场立绘 (${chars.length})</div>
        ${chars.map((c) => {
          const srcInfo = snap.sources?.characters?.[c.charId];
          return `
            <div class="lg-prov-row">
              <div>
                <strong>${esc(c.name)}</strong> <span class="badge badge-muted">${esc(c.pos)}</span>
                <div class="lg-prov-meta">服装: ${esc(c.dress)} · 表情: ${esc(c.expression)} · 缩放: ${Math.round(clampScale(c.scale, 1) * 100)}%</div>
              </div>
              ${srcInfo ? `<button class="lg-prov-target" data-stage-jump="${srcInfo.nodeIndex}" title="定位到来源块">⌖</button>` : ""}
            </div>
          `;
        }).join("") || '<div class="empty-hint" style="padding:10px;">当前无立绘</div>'}
      `;
      toolBodyEl.querySelectorAll("[data-stage-jump]").forEach((b) => {
        b.addEventListener("click", () => focusNode(Number(b.dataset.stageJump), true));
      });
    } else if (po.toolTab === "sources") {
      const rows = [];
      if (snap.sources.background) {
        rows.push({ kind: "背景/CG", val: snap.sources.background.src, src: snap.sources.background });
      }
      for (const [cid, info] of Object.entries(snap.sources.characters || {})) {
        rows.push({ kind: `立绘 · ${info.name || cid}`, val: `${info.dress} / ${info.expression} (${info.pos})`, src: info });
      }
      if (snap.sources.bgm) {
        rows.push({ kind: "背景音乐 BGM", val: snap.sources.bgm.src || "停止", src: snap.sources.bgm });
      }
      if (snap.sources.chapter) {
        rows.push({ kind: "章节编号", val: `Chapter ${snap.sources.chapter.value}`, src: snap.sources.chapter });
      }
      toolBodyEl.innerHTML = rows.length > 0
        ? rows.map((r) => `
            <div class="lg-prov-row">
              <div style="min-width:0;">
                <div style="font-weight:600;color:var(--text);">${esc(r.kind)}：${esc(r.val)}</div>
                <div class="lg-prov-meta">${esc(r.src.label)} · 第 ${r.src.nodeIndex + 1} 块 · ${esc(r.src.summary)}</div>
              </div>
              <button class="lg-prov-target" data-prov-jump="${r.src.nodeIndex}" title="定位到来源块">⌖</button>
            </div>
          `).join("")
        : `<div class="empty-hint">当前为初始状态，无来源块。</div>`;
      toolBodyEl.querySelectorAll("[data-prov-jump]").forEach((b) => {
        b.addEventListener("click", () => focusNode(Number(b.dataset.provJump), true));
      });
    }
  }

  function renderAll(forceImmediate = false) {
    renderOutline();
    renderDocBar();
    renderEditorToolbar();
    renderBlockArea();
    renderPreviewTopbar();
    schedulePreviewRender(forceImmediate);
  }

  function updateHighlightClassesInPlace() {
    const selIdx = store.state.selectedIndex;
    const progIdx = getProgressIndex();
    blockScrollEl.querySelectorAll(".lg-block-row").forEach((el) => {
      const idx = Number(el.dataset.blockIdx);
      el.classList.toggle("selected", idx === selIdx);
      el.classList.toggle("is-progress", idx === progIdx);
    });
    blockScrollEl.querySelectorAll("[data-prose-idx]").forEach((el) => {
      const idx = Number(el.dataset.proseIdx);
      const isSel = idx === selIdx;
      const isProg = idx === progIdx;
      el.classList.toggle("selected", isSel);
      el.classList.toggle("is-progress", isProg);
      const badgesEl = el.querySelector(".lg-prose-badges");
      if (badgesEl) {
        badgesEl.innerHTML = `${isSel ? '<span class="lg-prose-badge-sel">选中</span>' : ""}${isProg ? '<span class="lg-prose-badge-prog">进行到</span>' : ""}`;
      }
    });
    const selNumEl = blockScrollEl.querySelector("#lg-prose-sel-num");
    if (selNumEl) selNumEl.textContent = String((selIdx ?? 0) + 1);
    const progNumEl = blockScrollEl.querySelector("#lg-prose-prog-num");
    if (progNumEl) progNumEl.textContent = String(progIdx + 1);
  }

  store.subscribe((_s, reason) => {
    if (reason === "layoutDrag" || reason === "viewportPan" || reason === "catalog" || reason === "assets" || reason === "favorites" || reason === "recent") return;
    if (reason === "inlineEdit") return;
    if (reason === "customAssets" || reason === "storyMeta") {
      invalidateOutlineCache();
      if (!outlineEl.contains(document.activeElement)) renderOutline();
      schedulePreviewRender(false);
      return;
    }
    if (reason === "nodeEdit") {
      // Lightweight sync: never clobber focused inspector input!
      const idx = store.state.selectedIndex;
      const curNode = store.getSelectedNode();
      if (idx !== null && curNode) {
        const ta = blockScrollEl.querySelector(`textarea[data-inline-idx="${idx}"]`);
        if (ta && document.activeElement !== ta && typeof curNode.text === "string" && ta.value !== curNode.text) {
          ta.value = curNode.text;
          autoResizeTextarea(ta);
        }
        const row = blockScrollEl.querySelector(`.lg-block-row[data-block-idx="${idx}"]`);
        if (row && curNode.type === "say") {
          const sp = row.querySelector(".lg-speaker-badge");
          if (sp && sp.textContent !== (curNode.speaker || curNode.charId || "未命名角色")) {
            sp.textContent = curNode.speaker || curNode.charId || "未命名角色";
          }
        } else if (row && curNode.type !== "narrate") {
          const cardEl = row.querySelector(".lg-block-card");
          const acts = cardEl?.querySelector(".lg-block-actions");
          if (cardEl && acts) {
            const temp = document.createElement("div");
            temp.innerHTML = renderCardInnerHtml(curNode, idx, false, store.state);
            temp.querySelectorAll("[data-jump-lbl]").forEach((pill) => {
              pill.addEventListener("click", (e) => {
                e.stopPropagation();
                jumpToLabel(pill.dataset.jumpLbl);
              });
            });
            while (cardEl.firstChild && cardEl.firstChild !== acts) cardEl.removeChild(cardEl.firstChild);
            while (temp.firstChild) cardEl.insertBefore(temp.firstChild, acts);
          }
        }
        const proseRow = blockScrollEl.querySelector(`[data-prose-idx="${idx}"]`);
        if (proseRow && editingProseIdx !== idx) {
          if (curNode.type === "say") {
            const sp = proseRow.querySelector(".lg-prose-speaker");
            if (sp) sp.textContent = `【${curNode.speaker || curNode.charId || "未命名角色"}】`;
            const tx = proseRow.querySelector(".lg-prose-text");
            if (tx) tx.textContent = curNode.text || "";
          } else if (curNode.type === "narrate") {
            const tx = proseRow.querySelector(".lg-prose-text");
            if (tx) tx.textContent = curNode.text || "";
          }
        }
      }
      schedulePreviewRender(false);
      return;
    }
    if (reason === "bridgeStatus" || reason === "officialStatus") {
      schedulePreviewRender(true);
      return;
    }
    if (reason === "uiPrefs") {
      renderEditorToolbar();
      renderPreviewTools();
      return;
    }
    if (reason === "progressChange") {
      updateHighlightClassesInPlace();
      renderScrubber();
      return;
    }
    if (reason === "selection") {
      // Update highlight in place without losing textarea focus or rebuilding outline DOM
      updateHighlightClassesInPlace();
      const outline = getOutline();
      const activeSec = findSectionForIndex(outline, store.state.selectedIndex ?? 0);
      outlineEl.querySelectorAll(".sw-sec-item").forEach((el) => {
        el.classList.toggle("active", Boolean(activeSec && Number(el.dataset.secStart) === activeSec.startIndex));
      });
      renderDocBar();
      schedulePreviewRender(false);
      return;
    }
    invalidateOutlineCache();
    editingProseIdx = null;
    editingProseOriginal = "";
    renderAll(reason === "storyLoaded");
  });

  renderAll(true);

  return {
    focusNode,
    refreshPreview: () => schedulePreviewRender(true),
    openTabMenuForCurrent: () => openTabMenu(toolbarEl.querySelector("#sw-btn-insert"), store.state.selectedIndex ?? 0),
  };
}
