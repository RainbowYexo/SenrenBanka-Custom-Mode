// Left sidebar: Original Asset Catalog browser (read-only virtual paths) + custom assets check

function esc(s) {
  return String(s ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

const CATEGORIES = [
  { key: "", label: "全部" },
  { key: "character_stand", label: "立绘" },
  { key: "background", label: "背景" },
  { key: "cg", label: "CG" },
  { key: "bgm", label: "BGM" },
  { key: "se", label: "SE" },
  { key: "voice", label: "语音" },
  { key: "ui_font", label: "字体" },
  { key: "__custom__", label: "自定义" },
];

const STATUS_LABELS = {
  render_verified: "已渲染验证",
  load_verified: "已加载验证",
  path_verified: "路径已验证",
  metadata_only: "仅索引",
};

export function mountAssetBrowser(bodyEl, countBadgeEl, store, actions) {
  let renderedControls = false;
  let searchInput = null;
  let statusSelect = null;
  let pillsEl = null;
  let listEl = null;

  function ensureControls() {
    if (renderedControls) return;
    renderedControls = true;
    bodyEl.innerHTML = `
      <div class="asset-controls">
        <div class="asset-pills" id="asset-pills"></div>
        <div class="form-row-inline">
          <input id="asset-search" type="text" placeholder="搜索路径 / 角色 / ID..." />
          <select id="asset-status" title="验证状态筛选">
            <option value="">全部状态</option>
            <option value="render_verified">render_verified</option>
            <option value="load_verified">load_verified</option>
            <option value="path_verified">path_verified</option>
            <option value="metadata_only">metadata_only</option>
          </select>
        </div>
      </div>
      <div id="asset-list" class="asset-list"></div>
    `;
    pillsEl = bodyEl.querySelector("#asset-pills");
    searchInput = bodyEl.querySelector("#asset-search");
    statusSelect = bodyEl.querySelector("#asset-status");
    listEl = bodyEl.querySelector("#asset-list");

    let t = null;
    searchInput.addEventListener("input", () => {
      clearTimeout(t);
      t = setTimeout(() => {
        store.state.assetFilter.q = searchInput.value;
        actions.refreshCatalog();
      }, 180);
    });
    statusSelect.addEventListener("change", () => {
      store.state.assetFilter.status = statusSelect.value;
      actions.refreshCatalog();
    });
  }

  function renderPills() {
    const active = store.state.assetFilter.type;
    pillsEl.innerHTML = CATEGORIES.map((c) => {
      const cnt =
        c.key === ""
          ? store.state.catalog.total
          : c.key === "__custom__"
            ? store.state.customAssets.total
            : store.state.catalog.countsByType?.[c.key] ?? 0;
      return `<button class="btn btn-sm ${active === c.key ? "btn-active" : ""}" data-cat="${esc(c.key)}">${esc(c.label)} (${cnt})</button>`;
    }).join("");
    pillsEl.querySelectorAll("button").forEach((btn) => {
      btn.addEventListener("click", () => {
        store.state.assetFilter.type = btn.dataset.cat;
        if (btn.dataset.cat === "__custom__") {
          actions.refreshCustomAssets();
        } else {
          actions.refreshCatalog();
        }
      });
    });
  }

  function renderList() {
    const f = store.state.assetFilter;
    if (f.type === "__custom__") {
      countBadgeEl.textContent = `${store.state.customAssets.total} 自定义`;
      const items = store.state.customAssets.items || [];
      if (items.length === 0) {
        listEl.innerHTML = `<div class="empty-hint">assets/custom/ 暂无外部素材。<br/>支持 PNG/JPEG/WAV/OGG/OPUS。</div>`;
        return;
      }
      listEl.innerHTML = items
        .map((it) => `
          <div class="asset-card">
            <div class="asset-card-top">
              <span class="asset-path">${esc(it.relPath)}</span>
              <span class="badge ${it.supported ? "badge-ok" : "badge-warn"}">${it.supported ? "支持" : "需转换"}</span>
            </div>
            <div class="asset-meta">
              <span>${esc(it.kind)} · ${(it.sizeBytes / 1024).toFixed(1)} KB</span>
              <span>${esc(it.note)}</span>
            </div>
            <div class="asset-actions">
              <button class="btn btn-sm" data-copy="${esc(it.relPath)}">复制路径</button>
              <button class="btn btn-sm" data-apply="${esc(it.relPath)}" data-source="custom">填入节点</button>
            </div>
          </div>
        `).join("");
    } else {
      const cat = store.state.catalog;
      countBadgeEl.textContent = `${cat.filtered} / ${cat.total}`;
      const items = cat.items || [];
      if (items.length === 0) {
        listEl.innerHTML = `<div class="empty-hint">没有匹配的素材记录。</div>`;
        return;
      }
      const cap = 120;
      const shown = items.slice(0, cap);
      listEl.innerHTML =
        shown.map((it) => {
          const vs = it.verificationStatus || "metadata_only";
          const label = STATUS_LABELS[vs] || vs;
          const metaLine = [it.characterName, it.costume, it.expression, it.sourceArchive].filter(Boolean).join(" · ");
          const warnNote =
            vs === "metadata_only"
              ? `<div class="asset-note-warn">仅索引，未实机验证（不可直接预览）</div>`
              : "";
          return `
            <div class="asset-card">
              <div class="asset-card-top">
                <span class="badge badge-muted">${esc(it.assetType)}</span>
                <span class="badge badge-${esc(vs)}" title="${esc(vs)}">${esc(label)}</span>
              </div>
              <div class="asset-path">${esc(it.storagePath)}</div>
              <div class="asset-meta">
                <span>${esc(metaLine || it.assetId)}</span>
                ${it.usedInDemo ? '<span class="badge badge-ok">Demo</span>' : ""}
              </div>
              ${warnNote}
              <div class="asset-actions">
                <button class="btn btn-sm" data-copy="${esc(it.storagePath)}">复制路径</button>
                <button class="btn btn-sm" data-apply="${esc(it.storagePath)}" data-source="original">填入选中节点</button>
              </div>
            </div>
          `;
        }).join("") +
        (items.length > cap
          ? `<div class="empty-hint">已显示前 ${cap} 条（共 ${items.length} 条），请使用搜索缩小范围。</div>`
          : "");
    }

    listEl.querySelectorAll("[data-copy]").forEach((b) => {
      b.addEventListener("click", () => actions.copyText(b.dataset.copy));
    });
    listEl.querySelectorAll("[data-apply]").forEach((b) => {
      b.addEventListener("click", () => actions.applyAssetToNode(b.dataset.apply, b.dataset.source));
    });
  }

  store.subscribe((_s, reason) => {
    if (reason === "catalog" || reason === "customAssets" || reason === "storyLoaded") {
      ensureControls();
      renderPills();
      renderList();
    }
  });
  ensureControls();
  renderPills();
  renderList();
}
