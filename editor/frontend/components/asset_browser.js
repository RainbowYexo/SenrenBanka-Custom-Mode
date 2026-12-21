// Stage 5-3: Full Original Asset Browser (Left Dock + 3-Column Studio Modal + Live Preview Bridge + Drag-and-Drop)

function esc(s) {
  return String(s ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function fmtMs(ms) {
  const n = Math.max(0, Math.floor(Number(ms || 0) / 1000));
  const m = Math.floor(n / 60);
  const s = n % 60;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

const CATEGORIES = [
  { key: "", label: "全部" },
  { key: "character_stand", label: "角色" },
  { key: "expression", label: "表情" },
  { key: "costume", label: "服装" },
  { key: "background", label: "背景" },
  { key: "cg", label: "CG" },
  { key: "bgm", label: "BGM" },
  { key: "se", label: "SE" },
  { key: "voice", label: "语音" },
  { key: "__custom__", label: "自定义" },
  { key: "__favorites__", label: "收藏" },
  { key: "__recent__", label: "最近" },
];

const STATUS_LABELS = {
  render_verified: "已渲染/播放",
  load_verified: "已加载验证",
  path_verified: "路径已验证",
  metadata_only: "仅索引",
};

const IMAGE_TYPES = new Set(["character_stand", "background", "cg"]);
const AUDIO_TYPES = new Set(["bgm", "se", "voice"]);

function attachDragPayload(el, assetObj) {
  el.setAttribute("draggable", "true");
  el.addEventListener("dragstart", (e) => {
    const payload = JSON.stringify(assetObj);
    e.dataTransfer.setData("application/x-senren-asset", payload);
    e.dataTransfer.setData("text/plain", assetObj.storagePath || assetObj.relPath || assetObj.assetId || "");
    e.dataTransfer.effectAllowed = "copy";
    window.__scmDraggedAsset = assetObj;
  });
  el.addEventListener("dragend", () => {
    window.__scmDraggedAsset = null;
  });
}

export function mountAssetBrowser(bodyEl, countBadgeEl, store, actions) {
  let studioBackdrop = document.getElementById("asset-studio-backdrop");
  if (!studioBackdrop) {
    studioBackdrop = document.createElement("div");
    studioBackdrop.id = "asset-studio-backdrop";
    studioBackdrop.className = "asset-studio-backdrop hidden";
    studioBackdrop.innerHTML = `<div id="asset-studio-modal" class="asset-studio-modal"></div>`;
    document.body.appendChild(studioBackdrop);
  }
  const studioModal = studioBackdrop.querySelector("#asset-studio-modal");
  studioBackdrop.addEventListener("click", (e) => {
    if (e.target === studioBackdrop) closeStudio();
  });

  // Preview inspector transient UI state (never written into story.json!)
  let previewState = {
    assetId: "",
    loading: false,
    url: "",
    width: 0,
    height: 0,
    origWidth: 0,
    origHeight: 0,
    hasAlpha: false,
    transparentRatio: 0,
    error: "",
    code: "",
    zoom: "fit",       // fit | 0.5 | 1 | 1.5
    alphaMode: false,
    checkerBg: true,
    selCostume: "",
    selFace: "",
    cgDiff: "Aa",
  };
  let audioTimer = null;
  let audioInfo = { state: "idle", positionMs: 0, durationMs: 0, volume: 75, assetId: "", error: "" };
  let activeCharId = "yoshino";
  let activeCostume = "";
  let renderedDockShell = false;

  function openStudio(presetType = null) {
    if (presetType !== null) {
      store.state.assetFilter.type = presetType;
      store.state.assetFilter.page = 1;
    }
    store.state.assetStudioOpen = true;
    studioBackdrop.classList.remove("hidden");
    actions.refreshPreviewStatus?.();
    if (store.state.assetFilter.type === "character_stand") {
      actions.loadCharacterDetail?.(activeCharId);
    } else if (store.state.assetFilter.type === "__custom__") {
      actions.refreshCustomAssets?.();
    } else if (store.state.assetFilter.type === "__recent__") {
      actions.refreshRecent?.();
    } else {
      actions.refreshAssets?.();
    }
    renderStudio();
  }

  function closeStudio() {
    store.state.assetStudioOpen = false;
    studioBackdrop.classList.add("hidden");
    stopAudioPoll();
  }

  // Expose helper so toolbar & property_panel can open studio pre-filtered
  actions.openAssetStudio = openStudio;
  actions.closeAssetStudio = closeStudio;

  function startAudioPoll() {
    stopAudioPoll();
    audioTimer = setInterval(async () => {
      if (!store.state.assetStudioOpen && audioInfo.state !== "playing") {
        stopAudioPoll();
        return;
      }
      if (audioInfo.state === "playing" && previewState.assetId === audioInfo.assetId) {
        const res = await actions.audioPreview?.("status", {});
        if (res && res.ok) {
          audioInfo.state = res.state || audioInfo.state;
          audioInfo.positionMs = res.positionMs || 0;
          audioInfo.durationMs = res.durationMs || audioInfo.durationMs;
          const bar = studioModal.querySelector("#audio-seek-bar");
          const tm = studioModal.querySelector("#audio-time-label");
          if (bar && audioInfo.durationMs > 0) bar.value = String(Math.min(audioInfo.durationMs, audioInfo.positionMs));
          if (tm) tm.textContent = `${fmtMs(audioInfo.positionMs)} / ${fmtMs(audioInfo.durationMs)}`;
          if (audioInfo.state !== "playing") stopAudioPoll();
        }
      }
    }, 400);
  }

  function stopAudioPoll() {
    if (audioTimer) {
      clearInterval(audioTimer);
      audioTimer = null;
    }
  }

  async function selectAssetForPreview(asset) {
    if (!asset) return;
    store.state.selectedAsset = asset;
    previewState = {
      ...previewState,
      assetId: asset.assetId,
      loading: false,
      url: "",
      width: asset.width || 0,
      height: asset.height || 0,
      origWidth: asset.width || 0,
      origHeight: asset.height || 0,
      hasAlpha: false,
      transparentRatio: 0,
      error: "",
      code: "",
      selCostume: asset.costume && asset.costume !== "all_info_txt" ? asset.costume : (asset.standSpec?.defaultDress || ""),
      selFace: asset.expression && asset.expression !== "all_info_txt" ? asset.expression : (asset.standSpec?.defaultFace || "01"),
      cgDiff: asset.diff || (asset.format === "pimg" ? "Aa" : ""),
    };

    if (asset.source !== "custom" && asset.assetType !== "custom") {
      actions.recordRecentAsset?.("asset", {
        assetId: asset.assetId,
        assetType: asset.assetType,
        storagePath: asset.storagePath,
        characterName: asset.characterName || "",
        verificationStatus: asset.verificationStatus || "metadata_only",
      });
    }

    renderStudio();

    // Auto-trigger image preview only for verified assets or custom native images
    if (asset.source === "custom" || asset.assetType === "custom") {
      if (asset.kind === "image" && asset.supported) {
        previewState.url = `/api/assets/custom/file?path=${encodeURIComponent(asset.relPath || asset.storagePath)}`;
        renderStudioRight();
      }
      return;
    }
    if (IMAGE_TYPES.has(asset.assetType)) {
      const bridgeUnlocked = Boolean(store.state.previewBridge?.online || store.state.officialStatus?.synced);
      if (!bridgeUnlocked && (asset.verificationStatus || "metadata_only") === "metadata_only") {
        previewState.code = "METADATA_ONLY_PREVIEW_BLOCKED";
        previewState.error = "桥接未连接，请连接 KiriKiriZ 后解锁全部原版素材预览。";
        renderStudioRight();
        return;
      }
      await loadBridgeImage(asset);
    }
  }

  async function loadBridgeImage(asset) {
    previewState.loading = true;
    previewState.error = "";
    previewState.code = "";
    renderStudioRight();
    const opts = {};
    if (asset.assetType === "character_stand") {
      opts.costume = previewState.selCostume;
      opts.face = previewState.selFace;
      if (asset.standSpec) opts.standSpec = asset.standSpec;
    } else if (asset.format === "pimg") {
      opts.diff = previewState.cgDiff;
    }
    try {
      const res = await actions.imagePreview?.(asset.assetId, opts);
      previewState.loading = false;
      if (res && res.ok) {
        previewState.url = res.url;
        previewState.width = res.width;
        previewState.height = res.height;
        previewState.origWidth = res.origWidth;
        previewState.origHeight = res.origHeight;
        previewState.hasAlpha = Boolean(res.hasAlpha);
        previewState.transparentRatio = Number(res.transparentRatio || 0);
      } else {
        previewState.url = "";
        previewState.code = res?.code || "ERROR";
        previewState.error = res?.reason || res?.error || "预览失败";
      }
    } catch (err) {
      previewState.loading = false;
      previewState.url = "";
      previewState.code = err.payload?.code || "ERROR";
      previewState.error = err.message;
    }
    renderStudioRight();
  }

  function getCategoryCount(key) {
    const cats = store.state.assetCategories?.categories;
    if (!cats) {
      if (key === "") return store.state.catalog.total || 0;
      if (key === "__custom__") return store.state.customAssets.total || 0;
      return store.state.catalog.countsByType?.[key] ?? 0;
    }
    if (key === "") return cats.all ?? 0;
    if (key === "__custom__") return cats.custom ?? 0;
    if (key === "__favorites__") return store.state.favorites?.count ?? cats.favorites ?? 0;
    if (key === "__recent__") return store.state.recent?.assets?.length ?? cats.recent ?? 0;
    return cats[key] ?? 0;
  }

  // ==================== LEFT DOCK PANEL ====================
  function ensureDockShell() {
    if (renderedDockShell) return;
    renderedDockShell = true;
    bodyEl.innerHTML = `
      <div class="asset-controls">
        <div style="display:flex;gap:4px;align-items:center;">
          <button id="btn-open-asset-studio" class="btn btn-sm btn-primary" style="flex:1;">打开三栏素材库</button>
          <span id="dock-bridge-pill" class="badge badge-muted" title="KiriKiriZ 预览桥接状态">桥接离线</span>
        </div>
        <div class="asset-pills" id="asset-pills"></div>
        <input id="asset-search" type="text" placeholder="搜索中/日文名 / 角色 / ID..." />
        <div class="form-row-inline">
          <select id="asset-status" title="验证状态筛选">
            <option value="">全部状态</option>
            <option value="render_verified">已渲染/播放</option>
            <option value="load_verified">已加载验证</option>
            <option value="path_verified">路径已验证</option>
            <option value="metadata_only">仅索引</option>
          </select>
          <select id="asset-sort" title="排序字段">
            <option value="id">按 ID</option>
            <option value="name">按名称</option>
            <option value="character">按角色</option>
            <option value="type">按类型</option>
            <option value="status">按验证等级</option>
          </select>
        </div>
      </div>
      <div id="asset-list" class="asset-list"></div>
      <div id="asset-pager" class="asset-pager"></div>
    `;

    bodyEl.querySelector("#btn-open-asset-studio").addEventListener("click", () => openStudio());
    const si = bodyEl.querySelector("#asset-search");
    let t = null;
    si.addEventListener("input", () => {
      clearTimeout(t);
      t = setTimeout(() => {
        store.state.assetFilter.q = si.value;
        store.state.assetFilter.page = 1;
        actions.refreshAssets?.();
      }, 180);
    });
    bodyEl.querySelector("#asset-status").addEventListener("change", (e) => {
      store.state.assetFilter.status = e.target.value;
      store.state.assetFilter.page = 1;
      actions.refreshAssets?.();
    });
    bodyEl.querySelector("#asset-sort").addEventListener("change", (e) => {
      store.state.assetFilter.sort = e.target.value;
      store.state.assetFilter.page = 1;
      actions.refreshAssets?.();
    });
  }

  function renderDock() {
    ensureDockShell();
    const st = store.state;
    const f = st.assetFilter;

    const pillEl = bodyEl.querySelector("#dock-bridge-pill");
    if (pillEl) {
      const online = Boolean(st.previewBridge?.online);
      pillEl.className = `badge ${online ? "badge-ok" : "badge-muted"}`;
      pillEl.textContent = online ? "桥接在线" : "桥接离线";
    }

    const pillsEl = bodyEl.querySelector("#asset-pills");
    pillsEl.innerHTML = CATEGORIES.map((c) => `
      <button class="btn btn-xs ${f.type === c.key ? "btn-active" : ""}" data-cat="${esc(c.key)}">${esc(c.label)}(${getCategoryCount(c.key)})</button>
    `).join("");
    pillsEl.querySelectorAll("button").forEach((b) => {
      b.addEventListener("click", () => {
        f.type = b.dataset.cat;
        f.page = 1;
        if (f.type === "__custom__") actions.refreshCustomAssets?.();
        else if (f.type === "__recent__") actions.refreshRecent?.();
        else actions.refreshAssets?.();
        renderDock();
      });
    });

    const listEl = bodyEl.querySelector("#asset-list");
    const pagerEl = bodyEl.querySelector("#asset-pager");
    const favSet = new Set(st.favorites?.assetIds || []);

    let items = [];
    if (f.type === "__custom__") {
      items = st.customAssets.items || [];
      countBadgeEl.textContent = `${items.length} 自定义`;
      pagerEl.innerHTML = "";
    } else if (f.type === "__recent__") {
      items = st.recent?.assets || [];
      countBadgeEl.textContent = `${items.length} 最近`;
      pagerEl.innerHTML = "";
    } else {
      const qr = st.assetQueryResult;
      items = qr.items || [];
      countBadgeEl.textContent = `${qr.filtered} / ${qr.total}`;
      pagerEl.innerHTML = `
        <button id="dock-prev" class="btn btn-xs" ${qr.page <= 1 ? "disabled" : ""}>上一页</button>
        <span style="font-size:11px;color:var(--text-muted);">${qr.page} / ${qr.totalPages}</span>
        <button id="dock-next" class="btn btn-xs" ${qr.page >= qr.totalPages ? "disabled" : ""}>下一页</button>
      `;
      pagerEl.querySelector("#dock-prev")?.addEventListener("click", () => {
        if (qr.page > 1) { f.page = qr.page - 1; actions.refreshAssets?.(); }
      });
      pagerEl.querySelector("#dock-next")?.addEventListener("click", () => {
        if (qr.page < qr.totalPages) { f.page = qr.page + 1; actions.refreshAssets?.(); }
      });
    }

    if (items.length === 0) {
      listEl.innerHTML = `<div class="empty-hint">${f.type === "__custom__" ? "assets/custom/ 暂无素材。<br/>支持 PNG/JPEG/WAV/OGG/OPUS。" : f.type === "__favorites__" ? "暂无收藏素材。" : "没有匹配的素材记录。"}</div>`;
      return;
    }

    listEl.innerHTML = items.map((it, i) => {
      const isCustom = it.source === "custom" || it.assetType === "custom";
      const vs = isCustom ? (it.supported ? "render_verified" : "metadata_only") : (it.verificationStatus || "metadata_only");
      const label = isCustom ? (it.supported ? "原生支持" : "需转换") : (STATUS_LABELS[vs] || vs);
      const isFav = !isCustom && favSet.has(it.assetId);
      const metaLine = [it.characterName, it.costume !== "all_info_txt" ? it.costume : "", it.expression !== "all_info_txt" ? it.expression : "", it.sourceArchive].filter(Boolean).join(" · ");
      return `
        <div class="asset-card" data-card-idx="${i}" title="拖动到中央画布节点以绑定，或拖动到空白处新建节点">
          <div class="asset-card-top">
            <span class="badge badge-muted">${esc(it.assetType || it.kind)}</span>
            <span style="display:inline-flex;align-items:center;gap:3px;">
              ${!isCustom ? `<button class="fav-btn ${isFav ? "fav-on" : ""}" data-fav="${esc(it.assetId)}" title="${isFav ? "取消收藏" : "收藏"}">${isFav ? "★" : "☆"}</button>` : ""}
              <span class="badge badge-${esc(vs)}">${esc(label)}</span>
            </span>
          </div>
          <div class="asset-path">${esc(it.storagePath || it.relPath)}</div>
          <div class="asset-meta">
            <span>${esc(metaLine || it.assetId)}</span>
            ${it.usedInDemo ? '<span class="badge badge-ok">Demo</span>' : ""}
          </div>
          <div class="asset-actions">
            <button class="btn btn-xs" data-preview="${i}">预览</button>
            <button class="btn btn-xs" data-apply="${i}">绑定节点</button>
            <button class="btn btn-xs" data-copy="${esc(it.storagePath || it.relPath)}">复制</button>
          </div>
        </div>
      `;
    }).join("");

    listEl.querySelectorAll(".asset-card").forEach((card) => {
      const it = items[Number(card.dataset.cardIdx)];
      attachDragPayload(card, it);
    });
    listEl.querySelectorAll("[data-fav]").forEach((b) => {
      b.addEventListener("click", (e) => {
        e.stopPropagation();
        actions.toggleFavorite?.(b.dataset.fav);
      });
    });
    listEl.querySelectorAll("[data-copy]").forEach((b) => {
      b.addEventListener("click", () => actions.copyText(b.dataset.copy));
    });
    listEl.querySelectorAll("[data-preview]").forEach((b) => {
      b.addEventListener("click", () => {
        const it = items[Number(b.dataset.preview)];
        openStudio();
        selectAssetForPreview(it);
      });
    });
    listEl.querySelectorAll("[data-apply]").forEach((b) => {
      b.addEventListener("click", () => {
        const it = items[Number(b.dataset.apply)];
        actions.bindAssetInteractive?.(it);
      });
    });
  }

  // ==================== 3-COLUMN STUDIO MODAL ====================
  function renderStudio() {
    if (!store.state.assetStudioOpen) return;
    const st = store.state;
    const f = st.assetFilter;
    const online = Boolean(st.previewBridge?.online);
    const cats = st.assetCategories;
    const formats = cats?.formats || [];
    const archives = cats?.archives || [];

    studioModal.innerHTML = `
      <div class="studio-header">
        <div style="display:flex;align-items:center;gap:8px;">
          <span style="color:var(--gold);font-weight:700;font-size:14px;">原版素材浏览器（三栏工作室）</span>
          <span class="badge ${online ? "badge-ok" : "badge-warn"}">${online ? `KiriKiriZ 桥接在线 (${esc(st.previewBridge.engineVersion || "")})` : "KiriKiriZ 桥接离线"}</span>
          <button id="studio-refresh-bridge" class="btn btn-xs">刷新桥接状态</button>
        </div>
        <button id="studio-close" class="btn btn-sm">关闭 (ESC)</button>
      </div>
      <div class="studio-body">
        <div class="studio-col studio-col-left">
          <div class="studio-sec-title">素材分类</div>
          <div id="studio-cats" class="studio-cat-list">
            ${CATEGORIES.map((c) => `
              <button class="studio-cat-btn ${f.type === c.key ? "active" : ""}" data-scat="${esc(c.key)}">
                <span>${esc(c.label)}</span>
                <span class="badge badge-muted">${getCategoryCount(c.key)}</span>
              </button>
            `).join("")}
          </div>
          <div class="studio-sec-title" style="margin-top:10px;">高级筛选与排序</div>
          <div class="form-row">
            <label>验证等级</label>
            <select id="studio-status">
              <option value="">全部</option>
              <option value="render_verified" ${f.status === "render_verified" ? "selected" : ""}>已渲染/播放 (render_verified)</option>
              <option value="load_verified" ${f.status === "load_verified" ? "selected" : ""}>已加载 (load_verified)</option>
              <option value="path_verified" ${f.status === "path_verified" ? "selected" : ""}>路径已验证 (path_verified)</option>
              <option value="metadata_only" ${f.status === "metadata_only" ? "selected" : ""}>仅索引 (metadata_only)</option>
            </select>
          </div>
          <div class="form-row">
            <label>资源格式</label>
            <select id="studio-format">
              <option value="">全部格式</option>
              ${formats.map((x) => `<option value="${esc(x)}" ${f.format === x ? "selected" : ""}>${esc(x)}</option>`).join("")}
            </select>
          </div>
          <div class="form-row">
            <label>来源归档包</label>
            <select id="studio-archive">
              <option value="">全部归档包</option>
              ${archives.map((x) => `<option value="${esc(x)}" ${f.archive === x ? "selected" : ""}>${esc(x)}</option>`).join("")}
            </select>
          </div>
          <div class="form-row">
            <label>排序方式</label>
            <select id="studio-sort">
              <option value="id" ${f.sort === "id" ? "selected" : ""}>资源 ID</option>
              <option value="name" ${f.sort === "name" ? "selected" : ""}>资源名称/路径</option>
              <option value="character" ${f.sort === "character" ? "selected" : ""}>角色</option>
              <option value="type" ${f.sort === "type" ? "selected" : ""}>类型</option>
              <option value="status" ${f.sort === "status" ? "selected" : ""}>验证等级</option>
            </select>
          </div>
          <div class="bridge-tip">
            ${online
              ? `临时帧仅通过内存流传输并即时销毁，不复制任何官方资源。`
              : `普通浏览器不能读取 XP3 虚拟路径。请使用 <code>run_preview_bridge.tjs</code> 启动 Steam 游戏以启用实时图像/音频预览。`}
          </div>
        </div>
        <div id="studio-center" class="studio-col studio-col-center"></div>
        <div id="studio-right" class="studio-col studio-col-right"></div>
      </div>
    `;

    studioModal.querySelector("#studio-close").addEventListener("click", closeStudio);
    studioModal.querySelector("#studio-refresh-bridge").addEventListener("click", () => actions.refreshPreviewStatus?.());
    studioModal.querySelectorAll("[data-scat]").forEach((b) => {
      b.addEventListener("click", () => {
        f.type = b.dataset.scat;
        f.page = 1;
        if (f.type === "character_stand") {
          actions.loadCharacterDetail?.(activeCharId);
        } else if (f.type === "__custom__") {
          actions.refreshCustomAssets?.();
        } else if (f.type === "__recent__") {
          actions.refreshRecent?.();
        } else {
          actions.refreshAssets?.();
        }
        renderStudio();
      });
    });
    studioModal.querySelector("#studio-status").addEventListener("change", (e) => { f.status = e.target.value; f.page = 1; actions.refreshAssets?.(); });
    studioModal.querySelector("#studio-format").addEventListener("change", (e) => { f.format = e.target.value; f.page = 1; actions.refreshAssets?.(); });
    studioModal.querySelector("#studio-archive").addEventListener("change", (e) => { f.archive = e.target.value; f.page = 1; actions.refreshAssets?.(); });
    studioModal.querySelector("#studio-sort").addEventListener("change", (e) => { f.sort = e.target.value; f.page = 1; actions.refreshAssets?.(); });

    renderStudioCenter();
    renderStudioRight();
  }

  function renderStudioCenter() {
    const centerEl = studioModal.querySelector("#studio-center");
    if (!centerEl) return;
    const st = store.state;
    const f = st.assetFilter;
    const favSet = new Set(st.favorites?.assetIds || []);

    if (f.type === "character_stand") {
      // 4-Level Character Browser: Character -> Costume -> Expression -> Asset (+ Voice)
      const chars = st.assetCategories?.characters || [];
      const detail = st.selectedCharacterDetail;
      const costumes = detail?.costumes || [];
      if (costumes.length > 0 && !costumes.some((c) => c.costume === activeCostume)) {
        activeCostume = costumes[0].costume;
      }
      const curCostObj = costumes.find((c) => c.costume === activeCostume) || costumes[0];
      const exprs = curCostObj?.expressions || [];
      const voices = detail?.voices || [];
      const baseStands = detail?.baseStandAssets || [];

      centerEl.innerHTML = `
        <div class="studio-sec-title">角色列表 (${chars.length}) — 四级关联：角色 → 服装 → 表情 → 资源</div>
        <div class="char-pill-grid">
          ${chars.map((c) => `
            <button class="char-pill ${activeCharId === c.id ? "active" : ""}" data-chid="${esc(c.id)}">
              <span>${esc(c.name)}</span>
              <span class="badge badge-${esc(c.verificationStatus)}">${c.verificationStatus === "metadata_only" ? "仅索引" : "已验证"}</span>
            </button>
          `).join("")}
        </div>
        ${!detail ? `<div class="empty-hint">请选择一个角色查看服装、表情与语音差分。</div>` : `
          <div class="studio-sec-title" style="margin-top:10px;">${esc(detail.characterName)} (${esc(detail.characterId)}) — 服装差分</div>
          ${costumes.length > 0 ? `
            <div class="asset-pills" style="margin-bottom:8px;">
              ${costumes.map((c) => `<button class="btn btn-sm ${c.costume === activeCostume ? "btn-active" : ""}" data-costume="${esc(c.costume)}">${esc(c.costume)} (${c.expressions.length} 表情)</button>`).join("")}
            </div>
            <div class="studio-sec-title">表情差分资源 (${exprs.length})</div>
            <div class="studio-grid">
              ${exprs.map((ex) => {
                const a = ex.assets[0];
                const isFav = favSet.has(a.assetId);
                return `
                  <div class="studio-card ${st.selectedAsset?.assetId === a.assetId ? "selected" : ""}" data-sel-asset-id="${esc(a.assetId)}">
                    <div class="asset-card-top">
                      <span class="badge badge-muted">表情 ${esc(ex.expression)}</span>
                      <button class="fav-btn ${isFav ? "fav-on" : ""}" data-sfav="${esc(a.assetId)}">${isFav ? "★" : "☆"}</button>
                    </div>
                    <div style="font-size:12px;font-weight:600;color:var(--gold);margin:2px 0;">${esc(detail.characterName)} · ${esc(curCostObj.costume)} · ${esc(ex.expression)}</div>
                    <div class="asset-path">${esc(a.storagePath)}</div>
                    <span class="badge badge-${esc(a.verificationStatus)}">${esc(STATUS_LABELS[a.verificationStatus] || a.verificationStatus)}</span>
                  </div>
                `;
              }).join("")}
            </div>
          ` : `
            <div class="empty-hint">数据库尚未拆分该角色的独立服装/表情记录；仅含基础立绘索引。</div>
          `}
          ${baseStands.length > 0 ? `
            <div class="studio-sec-title" style="margin-top:10px;">基础立绘索引 (${baseStands.length})</div>
            <div class="studio-grid">
              ${baseStands.map((a) => `
                <div class="studio-card ${st.selectedAsset?.assetId === a.assetId ? "selected" : ""}" data-sel-asset-id="${esc(a.assetId)}">
                  <div class="asset-path">${esc(a.storagePath)}</div>
                  <span class="badge badge-${esc(a.verificationStatus)}">${esc(STATUS_LABELS[a.verificationStatus] || a.verificationStatus)}</span>
                </div>
              `).join("")}
            </div>
          ` : ""}
          ${voices.length > 0 ? `
            <div class="studio-sec-title" style="margin-top:10px;">关联语音 (${voices.length})</div>
            <div class="studio-grid">
              ${voices.map((v) => `
                <div class="studio-card ${st.selectedAsset?.assetId === v.assetId ? "selected" : ""}" data-sel-asset-id="${esc(v.assetId)}">
                  <div class="asset-card-top">
                    <span class="badge badge-muted">voice</span>
                    <span class="badge badge-${esc(v.verificationStatus)}">${esc(STATUS_LABELS[v.verificationStatus] || v.verificationStatus)}</span>
                  </div>
                  <div class="asset-path">${esc(v.storagePath)}</div>
                  ${v.audioDuration ? `<div style="font-size:10px;color:var(--text-muted);">${fmtMs(v.audioDuration)}</div>` : ""}
                </div>
              `).join("")}
            </div>
          ` : ""}
        `}
      `;

      const byId = new Map();
      for (const a of [...baseStands, ...voices]) byId.set(a.assetId, a);
      for (const c of costumes) for (const ex of c.expressions) for (const a of ex.assets) byId.set(a.assetId, a);

      centerEl.querySelectorAll("[data-chid]").forEach((b) => {
        b.addEventListener("click", () => {
          activeCharId = b.dataset.chid;
          activeCostume = "";
          actions.loadCharacterDetail?.(activeCharId);
          actions.recordRecentAsset?.("character", { characterId: activeCharId, name: b.textContent.trim() });
        });
      });
      centerEl.querySelectorAll("[data-costume]").forEach((b) => {
        b.addEventListener("click", () => {
          activeCostume = b.dataset.costume;
          renderStudioCenter();
        });
      });
      centerEl.querySelectorAll("[data-sel-asset-id]").forEach((card) => {
        const a = byId.get(card.dataset.selAssetId);
        if (!a) return;
        attachDragPayload(card, a);
        card.addEventListener("click", (e) => {
          if (e.target.closest(".fav-btn")) return;
          selectAssetForPreview(a);
        });
      });
      centerEl.querySelectorAll("[data-sfav]").forEach((b) => {
        b.addEventListener("click", (e) => {
          e.stopPropagation();
          actions.toggleFavorite?.(b.dataset.sfav);
        });
      });
      return;
    }

    // Standard paginated list for all other categories
    const qr = st.assetQueryResult;
    let items = [];
    if (f.type === "__custom__") items = st.customAssets.items || [];
    else if (f.type === "__recent__") items = st.recent?.assets || [];
    else items = qr.items || [];

    centerEl.innerHTML = `
      <div style="display:flex;gap:6px;margin-bottom:8px;align-items:center;">
        <input id="studio-search" type="text" style="flex:1;" placeholder="输入中文 / 日文 / 资源 ID / 角色 搜索..." value="${esc(f.q)}" />
        <span class="badge badge-muted">${f.type === "__custom__" ? `${items.length} 自定义` : f.type === "__recent__" ? `${items.length} 最近` : `${qr.filtered} / ${qr.total}`}</span>
      </div>
      <div class="studio-grid">
        ${items.length === 0 ? `<div class="empty-hint" style="grid-column:1/-1;">无匹配素材记录。</div>` : items.map((it, i) => {
          const isCustom = it.source === "custom" || it.assetType === "custom";
          const vs = isCustom ? (it.supported ? "render_verified" : "metadata_only") : (it.verificationStatus || "metadata_only");
          const isFav = !isCustom && favSet.has(it.assetId);
          return `
            <div class="studio-card ${st.selectedAsset?.assetId === it.assetId ? "selected" : ""}" data-sidx="${i}">
              <div class="asset-card-top">
                <span class="badge badge-muted">${esc(it.assetType || it.kind)}</span>
                <span style="display:inline-flex;gap:3px;align-items:center;">
                  ${!isCustom ? `<button class="fav-btn ${isFav ? "fav-on" : ""}" data-sfav="${esc(it.assetId)}">${isFav ? "★" : "☆"}</button>` : ""}
                  <span class="badge badge-${esc(vs)}">${esc(isCustom ? (it.supported ? "支持" : "需转换") : (STATUS_LABELS[vs] || vs))}</span>
                </span>
              </div>
              <div class="asset-path">${esc(it.storagePath || it.relPath)}</div>
              <div class="asset-meta">
                <span>${esc([it.characterName, it.format, it.sourceArchive].filter(Boolean).join(" · "))}</span>
                ${it.usedInDemo ? '<span class="badge badge-ok">Demo</span>' : ""}
              </div>
            </div>
          `;
        }).join("")}
      </div>
      ${f.type !== "__custom__" && f.type !== "__recent__" ? `
        <div class="asset-pager" style="margin-top:8px;">
          <button id="studio-prev" class="btn btn-sm" ${qr.page <= 1 ? "disabled" : ""}>← 上一页</button>
          <span style="font-size:12px;color:var(--text-muted);">第 ${qr.page} / ${qr.totalPages} 页（共 ${qr.filtered} 条）</span>
          <button id="studio-next" class="btn btn-sm" ${qr.page >= qr.totalPages ? "disabled" : ""}>下一页 →</button>
        </div>
      ` : ""}
    `;

    const si = centerEl.querySelector("#studio-search");
    let timer = null;
    si?.addEventListener("input", () => {
      clearTimeout(timer);
      timer = setTimeout(() => {
        f.q = si.value;
        f.page = 1;
        actions.refreshAssets?.();
      }, 180);
    });
    centerEl.querySelector("#studio-prev")?.addEventListener("click", () => {
      if (qr.page > 1) { f.page = qr.page - 1; actions.refreshAssets?.(); }
    });
    centerEl.querySelector("#studio-next")?.addEventListener("click", () => {
      if (qr.page < qr.totalPages) { f.page = qr.page + 1; actions.refreshAssets?.(); }
    });
    centerEl.querySelectorAll("[data-sidx]").forEach((card) => {
      const it = items[Number(card.dataset.sidx)];
      attachDragPayload(card, it);
      card.addEventListener("click", (e) => {
        if (e.target.closest(".fav-btn")) return;
        selectAssetForPreview(it);
      });
    });
    centerEl.querySelectorAll("[data-sfav]").forEach((b) => {
      b.addEventListener("click", (e) => {
        e.stopPropagation();
        actions.toggleFavorite?.(b.dataset.sfav);
      });
    });
  }

  function renderStudioRight() {
    const rightEl = studioModal.querySelector("#studio-right");
    if (!rightEl) return;
    const asset = store.state.selectedAsset;
    if (!asset) {
      rightEl.innerHTML = `<div class="empty-hint" style="padding:40px 12px;">点击中间列表中的任意素材查看元数据、实时预览、试听或绑定至剧情节点。</div>`;
      return;
    }

    const isCustom = asset.source === "custom" || asset.assetType === "custom";
    const vs = isCustom ? (asset.supported ? "render_verified" : "metadata_only") : (asset.verificationStatus || "metadata_only");
    const isFav = !isCustom && new Set(store.state.favorites?.assetIds || []).has(asset.assetId);
    const isImg = isCustom ? asset.kind === "image" : IMAGE_TYPES.has(asset.assetType);
    const isAudio = isCustom ? asset.kind === "audio" : AUDIO_TYPES.has(asset.assetType);

    let previewHtml = "";
    if (isImg) {
      const zStyle = previewState.zoom === "fit"
        ? "max-width:100%;max-height:100%;object-fit:contain;"
        : `width:${Math.round((previewState.width || 480) * Number(previewState.zoom))}px;max-width:none;`;
      previewHtml = `
        <div class="preview-toolbar">
          <button class="btn btn-xs ${previewState.checkerBg ? "btn-active" : ""}" id="pv-checker">透明底</button>
          <button class="btn btn-xs ${previewState.alphaMode ? "btn-active" : ""}" id="pv-alpha">Alpha检查</button>
          <select id="pv-zoom" style="padding:1px 4px;font-size:10px;">
            <option value="fit" ${previewState.zoom === "fit" ? "selected" : ""}>适应</option>
            <option value="0.5" ${previewState.zoom === "0.5" ? "selected" : ""}>50%</option>
            <option value="1" ${previewState.zoom === "1" ? "selected" : ""}>100%</option>
            <option value="1.5" ${previewState.zoom === "1.5" ? "selected" : ""}>150%</option>
          </select>
          ${!isCustom && (vs !== "metadata_only" || store.state.previewBridge?.online) ? `<button class="btn btn-xs" id="pv-reload">重新渲染</button>` : ""}
        </div>
        ${asset.assetType === "character_stand" && asset.standSpec ? `
          <div class="form-row-inline" style="margin-bottom:5px;">
            <input id="pv-costume" type="text" value="${esc(previewState.selCostume)}" placeholder="服装名 (如 巫女服)" style="padding:3px 5px;font-size:11px;" />
            <input id="pv-face" type="text" value="${esc(previewState.selFace)}" placeholder="表情码 (如 01/02/08h)" style="padding:3px 5px;font-size:11px;" />
            <button class="btn btn-xs btn-primary" id="pv-apply-diff">切换</button>
          </div>
        ` : ""}
        ${asset.format === "pimg" ? `
          <div class="form-row-inline" style="margin-bottom:5px;">
            <input id="pv-cg-diff" type="text" value="${esc(previewState.cgDiff)}" placeholder="CG 差分 (如 Aa)" style="padding:3px 5px;font-size:11px;" />
            <button class="btn btn-xs btn-primary" id="pv-apply-diff">加载差分</button>
          </div>
        ` : ""}
        <div class="preview-stage ${previewState.checkerBg ? "checker-bg" : ""} ${previewState.alphaMode ? "alpha-inspect" : ""}">
          ${previewState.loading
            ? `<div class="empty-hint">正在通过 KiriKiriZ 桥接渲染...</div>`
            : previewState.url
              ? `<img src="${esc(previewState.url)}" alt="${esc(asset.storagePath)}" style="${zStyle}" />`
              : `<div class="preview-blocked">
                  <div style="color:${previewState.code === "METADATA_ONLY_PREVIEW_BLOCKED" ? "var(--err)" : "var(--warn)"};font-weight:600;margin-bottom:4px;">
                    ${esc(previewState.code === "METADATA_ONLY_PREVIEW_BLOCKED" ? "等待桥接连接以解锁预览" : "预览不可用")}
                  </div>
                  <div style="font-size:11px;color:var(--text-muted);line-height:1.4;">${esc(previewState.error || "请点击「重新渲染」尝试通过 Steam 预览桥接加载。")}</div>
                </div>`}
        </div>
        ${previewState.url ? `
          <div style="font-size:10px;color:var(--text-muted);margin-top:4px;display:flex;justify-content:space-between;flex-wrap:wrap;gap:4px;">
            <span>渲染: ${previewState.width}×${previewState.height} / 原始: ${previewState.origWidth}×${previewState.origHeight}</span>
            <span>Alpha: ${previewState.hasAlpha ? `有 (${Math.round(previewState.transparentRatio * 100)}% 透明)` : "无"}</span>
          </div>
        ` : ""}
      `;
    } else if (isAudio) {
      if (isCustom && asset.supported) {
        previewHtml = `
          <div class="audio-box">
            <audio controls style="width:100%;" src="/api/assets/custom/file?path=${encodeURIComponent(asset.relPath || asset.storagePath)}"></audio>
          </div>
        `;
      } else if (vs === "metadata_only" && !store.state.previewBridge?.online && !store.state.officialStatus?.synced) {
        previewHtml = `
          <div class="preview-stage">
            <div class="preview-blocked">
              <div style="color:var(--warn);font-weight:600;margin-bottom:4px;">等待桥接连接</div>
              <div style="font-size:11px;color:var(--text-muted);">连接 KiriKiriZ 桥接后将自动解锁全部原版音频试听。</div>
            </div>
          </div>
        `;
      } else {
        const online = Boolean(store.state.previewBridge?.online);
        previewHtml = `
          <div class="audio-box">
            <div style="display:flex;gap:5px;margin-bottom:6px;">
              <button class="btn btn-sm btn-primary" id="au-play" ${!online ? "disabled" : ""}>播放</button>
              <button class="btn btn-sm" id="au-pause" ${!online ? "disabled" : ""}>暂停</button>
              <button class="btn btn-sm" id="au-stop" ${!online ? "disabled" : ""}>停止</button>
              <span id="audio-time-label" style="margin-left:auto;font-family:var(--font-mono);font-size:11px;color:var(--gold);align-self:center;">
                ${fmtMs(audioInfo.positionMs)} / ${fmtMs(audioInfo.durationMs || asset.audioDuration || 0)}
              </span>
            </div>
            <input id="audio-seek-bar" type="range" min="0" max="${Math.max(1000, audioInfo.durationMs || asset.audioDuration || 1000)}" value="${audioInfo.positionMs}" style="width:100%;" ${!online ? "disabled" : ""} />
            <div style="display:flex;align-items:center;gap:6px;margin-top:5px;">
              <span style="font-size:11px;color:var(--text-muted);">音量</span>
              <input id="audio-vol" type="range" min="0" max="100" value="${audioInfo.volume}" style="flex:1;" ${!online ? "disabled" : ""} />
              <span id="audio-vol-label" style="font-family:var(--font-mono);font-size:11px;width:34px;">${audioInfo.volume}%</span>
            </div>
            ${!online ? `<div class="asset-note-warn" style="margin-top:6px;">KiriKiriZ 预览桥接离线，无法试听原版 XP3 音频。</div>` : ""}
            ${audioInfo.error ? `<div style="color:var(--err);font-size:11px;margin-top:4px;">${esc(audioInfo.error)}</div>` : ""}
          </div>
        `;
      }
    }

    rightEl.innerHTML = `
      <div class="studio-sec-title">素材详情与预览</div>
      <div class="asset-card-top" style="margin-bottom:6px;">
        <span class="badge badge-muted">${esc(asset.assetType || asset.kind)}</span>
        <span class="badge badge-${esc(vs)}">${esc(STATUS_LABELS[vs] || vs)}</span>
      </div>
      ${previewHtml}
      <table class="data-table" style="margin-top:8px;font-size:11px;">
        <tbody>
          <tr><th>assetId</th><td style="font-family:var(--font-mono);">${esc(asset.assetId)}</td></tr>
          <tr><th>路径</th><td style="font-family:var(--font-mono);word-break:break-all;">${esc(asset.storagePath || asset.relPath)}</td></tr>
          <tr><th>来源归档</th><td>${esc(asset.sourceArchive || "assets/custom/")}</td></tr>
          <tr><th>格式</th><td>${esc(asset.format || asset.ext || "")}</td></tr>
          ${asset.characterName ? `<tr><th>角色</th><td>${esc(asset.characterName)} (${esc(asset.characterId || "")})</td></tr>` : ""}
          ${asset.costume ? `<tr><th>服装</th><td>${esc(asset.costume)}</td></tr>` : ""}
          ${asset.expression ? `<tr><th>表情</th><td>${esc(asset.expression)}</td></tr>` : ""}
          ${asset.audioDuration ? `<tr><th>时长</th><td>${fmtMs(asset.audioDuration)} (${asset.audioDuration} ms)</td></tr>` : ""}
        </tbody>
      </table>
      <div style="display:flex;flex-direction:column;gap:5px;margin-top:10px;">
        <button id="sr-apply" class="btn btn-primary">应用到当前选中节点</button>
        <button id="sr-create" class="btn">新建绑定节点</button>
        <div style="display:flex;gap:5px;">
          ${!isCustom ? `<button id="sr-fav" class="btn btn-sm" style="flex:1;">${isFav ? "★ 取消收藏" : "☆ 收藏"}</button>` : ""}
          <button id="sr-copy" class="btn btn-sm" style="flex:1;">复制路径</button>
        </div>
      </div>
    `;

    // Bind image preview controls
    rightEl.querySelector("#pv-checker")?.addEventListener("click", () => { previewState.checkerBg = !previewState.checkerBg; renderStudioRight(); });
    rightEl.querySelector("#pv-alpha")?.addEventListener("click", () => { previewState.alphaMode = !previewState.alphaMode; renderStudioRight(); });
    rightEl.querySelector("#pv-zoom")?.addEventListener("change", (e) => { previewState.zoom = e.target.value; renderStudioRight(); });
    rightEl.querySelector("#pv-reload")?.addEventListener("click", () => loadBridgeImage(asset));
    rightEl.querySelector("#pv-apply-diff")?.addEventListener("click", () => {
      const c = rightEl.querySelector("#pv-costume");
      const f = rightEl.querySelector("#pv-face");
      const d = rightEl.querySelector("#pv-cg-diff");
      if (c) previewState.selCostume = c.value.trim();
      if (f) previewState.selFace = f.value.trim();
      if (d) previewState.cgDiff = d.value.trim();
      loadBridgeImage(asset);
    });

    // Bind audio preview controls
    rightEl.querySelector("#au-play")?.addEventListener("click", async () => {
      audioInfo.error = "";
      const res = await actions.audioPreview?.("play", { assetId: asset.assetId, volume: audioInfo.volume, loop: false });
      if (res && res.ok) {
        audioInfo.assetId = asset.assetId;
        audioInfo.state = res.state || "playing";
        audioInfo.durationMs = res.durationMs || asset.audioDuration || 0;
        audioInfo.positionMs = res.positionMs || 0;
        actions.recordRecentAsset?.("audio", {
          assetId: asset.assetId,
          assetType: asset.assetType,
          storagePath: asset.storagePath,
          audioDuration: audioInfo.durationMs,
        });
        startAudioPoll();
      } else {
        audioInfo.error = res?.reason || res?.error || "播放失败";
      }
      renderStudioRight();
    });
    rightEl.querySelector("#au-pause")?.addEventListener("click", async () => {
      const res = await actions.audioPreview?.(audioInfo.state === "paused" ? "resume" : "pause", {});
      if (res?.ok) audioInfo.state = res.state;
      renderStudioRight();
    });
    rightEl.querySelector("#au-stop")?.addEventListener("click", async () => {
      const res = await actions.audioPreview?.("stop", {});
      stopAudioPoll();
      if (res?.ok) { audioInfo.state = "stopped"; audioInfo.positionMs = 0; }
      renderStudioRight();
    });
    rightEl.querySelector("#audio-vol")?.addEventListener("input", async (e) => {
      audioInfo.volume = Number(e.target.value);
      rightEl.querySelector("#audio-vol-label").textContent = `${audioInfo.volume}%`;
      await actions.audioPreview?.("volume", { volume: audioInfo.volume });
    });
    rightEl.querySelector("#audio-seek-bar")?.addEventListener("change", async (e) => {
      const ms = Number(e.target.value);
      await actions.audioPreview?.("seek", { positionMs: ms });
      audioInfo.positionMs = ms;
    });

    // Bind actions
    rightEl.querySelector("#sr-apply")?.addEventListener("click", () => {
      const targetAsset = asset.assetType === "character_stand"
        ? { ...asset, costume: previewState.selCostume || asset.costume, expression: previewState.selFace || asset.expression }
        : asset.format === "pimg"
          ? { ...asset, diff: previewState.cgDiff || asset.diff }
          : asset;
      actions.bindAssetInteractive?.(targetAsset);
    });
    rightEl.querySelector("#sr-create")?.addEventListener("click", () => {
      const res = store.createNodeFromAsset(asset);
      actions.toast(res.message, res.ok ? "ok" : "error");
      if (res.ok) closeStudio();
    });
    rightEl.querySelector("#sr-fav")?.addEventListener("click", () => actions.toggleFavorite?.(asset.assetId));
    rightEl.querySelector("#sr-copy")?.addEventListener("click", () => actions.copyText(asset.storagePath || asset.relPath));
  }

  window.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && store.state.assetStudioOpen) closeStudio();
  });

  store.subscribe((_s, reason) => {
    if (reason === "catalog" || reason === "assets" || reason === "customAssets" || reason === "favorites" || reason === "recent" || reason === "bridgeStatus" || reason === "characterDetail" || reason === "storyLoaded") {
      renderDock();
      if (store.state.assetStudioOpen) {
        if (reason === "bridgeStatus" || reason === "favorites") renderStudio();
        else if (reason === "characterDetail") renderStudioCenter();
        else renderStudioCenter();
      }
    }
  });

  renderDock();
}
