// Global Quick Search / Command Palette (Ctrl+K)

function esc(s) {
  return String(s ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

export function mountCommandPalette(store, actions) {
  const backdrop = document.getElementById("cmd-palette-backdrop");
  const dialog = document.getElementById("cmd-palette-dialog");
  let isOpen = false;
  let query = "";
  let activePos = 0;
  let currentResults = [];

  function buildResults(q) {
    const ql = q.trim().toLowerCase();
    const out = [];
    const st = store.state;
    const script = st.story?.script || [];

    // 1. Labels & Script lines
    script.forEach((n, idx) => {
      if (!n || typeof n !== "object") return;
      if (n.type === "label") {
        const title = `*${n.name || ""}`;
        if (!ql || title.toLowerCase().includes(ql)) {
          out.push({ kind: "标签", title, sub: `跳转至第 ${idx + 1} 块`, act: () => { store.selectNode(idx, "focusNode"); store.setModule("script"); } });
        }
      } else if (n.type === "say" || n.type === "narrate") {
        const txt = `${n.speaker || ""} ${n.text || ""}`.trim();
        if (!ql || txt.toLowerCase().includes(ql)) {
          out.push({ kind: "台词", title: txt.slice(0, 48), sub: `#${idx + 1} · ${n.type}`, act: () => { store.selectNode(idx, "focusNode"); store.setModule("script"); } });
        }
      } else if (ql && String(n.src || n.target || n.var || "").toLowerCase().includes(ql)) {
        out.push({ kind: n.type, title: n.src || n.target || n.var, sub: `#${idx + 1}`, act: () => { store.selectNode(idx, "focusNode"); store.setModule("script"); } });
      }
    });

    // 2. Quick module navigation
    const cmds = [
      { kind: "模块", title: "打开剧本工作台", sub: "所见即所得写作", act: () => store.setModule("script") },
      { kind: "模块", title: "打开资产中心（资源总览）", sub: "623 条原版索引", act: () => { st.assetSubView = "overview"; store.setModule("assets"); } },
      { kind: "模块", title: "打开角色管理", sub: "立绘 / 表情 / 站位", act: () => { st.assetSubView = "characters"; store.setModule("assets"); } },
      { kind: "模块", title: "打开故事地图", sub: "宏观章节拓扑", act: () => { st.mapSubView = "story_map"; store.setModule("map"); } },
      { kind: "模块", title: "打开节点蓝图", sub: "16 类节点连线画布", act: () => { st.mapSubView = "blueprint"; store.setModule("map"); } },
      { kind: "模块", title: "运行调试工作台 (F5)", sub: "实时预览 / 快照 / 时间轴", act: () => actions.openPreview?.(null) },
      { kind: "模块", title: "打开画面与主题设置", sub: "深色 / 浅色 / 5 套配色", act: () => { st.settingsSubView = "display"; store.setModule("settings"); } },
    ];
    cmds.forEach((c) => {
      if (!ql || c.title.toLowerCase().includes(ql) || c.sub.toLowerCase().includes(ql)) out.push(c);
    });

    return out.slice(0, 40);
  }

  function render() {
    currentResults = buildResults(query);
    if (activePos >= currentResults.length) activePos = 0;

    dialog.innerHTML = `
      <input id="lg-cp-input" class="lg-palette-input" type="text" placeholder="搜索台词、标签、素材路径或切换模块..." value="${esc(query)}" />
      <div class="lg-palette-list">
        ${currentResults.map((r, i) => `
          <div class="lg-palette-item ${i === activePos ? "active" : ""}" data-cp-i="${i}">
            <div style="display:flex;align-items:center;gap:8px;min-width:0;">
              <span class="badge badge-muted">${esc(r.kind)}</span>
              <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${esc(r.title)}</span>
            </div>
            <span style="font-size:10.5px;color:var(--text-dim);flex-shrink:0;">${esc(r.sub)}</span>
          </div>
        `).join("") || '<div class="empty-hint">无匹配结果</div>'}
      </div>
    `;

    const inp = dialog.querySelector("#lg-cp-input");
    inp?.addEventListener("input", () => {
      query = inp.value;
      activePos = 0;
      render();
      const again = dialog.querySelector("#lg-cp-input");
      again?.focus();
      again?.setSelectionRange(query.length, query.length);
    });
    dialog.querySelectorAll("[data-cp-i]").forEach((el) => {
      el.addEventListener("click", () => {
        const item = currentResults[Number(el.dataset.cpI)];
        close();
        item?.act();
      });
    });
  }

  function open() {
    isOpen = true;
    query = "";
    activePos = 0;
    backdrop.classList.remove("hidden");
    render();
    dialog.querySelector("#lg-cp-input")?.focus();
  }

  function close() {
    isOpen = false;
    backdrop.classList.add("hidden");
  }

  backdrop?.addEventListener("click", (e) => {
    if (e.target === backdrop) close();
  });

  window.addEventListener("keydown", (e) => {
    if (!isOpen) return;
    if (e.key === "Escape") { e.preventDefault(); close(); }
    else if (e.key === "ArrowDown") {
      e.preventDefault();
      activePos = (activePos + 1) % Math.max(1, currentResults.length);
      dialog.querySelectorAll(".lg-palette-item").forEach((el, i) => el.classList.toggle("active", i === activePos));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      activePos = (activePos - 1 + Math.max(1, currentResults.length)) % Math.max(1, currentResults.length);
      dialog.querySelectorAll(".lg-palette-item").forEach((el, i) => el.classList.toggle("active", i === activePos));
    } else if (e.key === "Enter") {
      e.preventDefault();
      const item = currentResults[activePos];
      close();
      item?.act();
    }
  });

  return { open, close };
}
