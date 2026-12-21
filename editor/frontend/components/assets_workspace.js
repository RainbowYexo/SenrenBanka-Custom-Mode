// LetsGal Studio Assets Workspace (3-Column Resource Overview + Character Manager)
// Strictly uses read-only original_asset_catalog.json + controlled KiriKiriZ preview bridge.
import { computeAssetUsageMap, getAssetUsage } from "../js/script_model.js";
import { canBindAssetToNode } from "../js/graph_model.js";

function esc(s) {
  return String(s ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

const CHAR_COLORS = ["#e8799a", "#38bdf8", "#a78bfa", "#10b981", "#f59e0b", "#fb7185", "#2dd4bf"];
function charColor(cid) {
  let h = 0;
  for (let i = 0; i < String(cid).length; i++) h = (h * 31 + String(cid).charCodeAt(i)) >>> 0;
  return CHAR_COLORS[h % CHAR_COLORS.length];
}

const TYPE_ICON = {
  background: "🖼",
  cg: "🎨",
  character_stand: "🧍",
  bgm: "🎵",
  se: "🔊",
  voice: "🎤",
  ui_font: "Aa",
};

const STATUS_LABELS = {
  render_verified: "已渲染/播放",
  load_verified: "已加载",
  path_verified: "路径验证",
  official_verified: "原版可用",
  metadata_only: "仅索引",
};

export function mountAssetsWorkspace(rootEl, store, actions) {
  let refFilter = "all"; // "all" | "used" | "unused"
  let activeCharId = "yoshino";
  let selCostume = "";
  let selFace = "";
  let lastAutoCharKey = "";
  const thumbCache = new Map(); // assetId -> url
  let thumbQueueGen = 0;
  let previewState = {
    assetId: "",
    loading: false,
    url: "",
    width: 0,
    height: 0,
    hasAlpha: false,
    error: "",
    checker: true,
  };
  let audioStatus = { state: "idle", assetId: "", msg: "" };

  function isBridgeLive() {
    return Boolean(store.state.previewBridge?.online && store.state.uiPrefs?.bridgeEnabled !== false);
  }

  function isBridgeUnlocked() {
    return Boolean(isBridgeLive() || store.state.officialStatus?.synced);
  }

  async function hydrateVisibleThumbnails(items) {
    if (!isBridgeLive() || store.state.activeModule !== "assets" || store.state.assetSubView === "characters") return;
    const gen = ++thumbQueueGen;
    const targets = (items || []).filter(
      (it) => it && it.assetId && !it.relPath && ["background", "cg", "character_stand"].includes(it.assetType) && !thumbCache.has(it.assetId)
    );
    for (const it of targets) {
      if (gen !== thumbQueueGen || !isBridgeLive() || store.state.activeModule !== "assets") return;
      try {
        const res = await actions.imagePreview(it.assetId, { maxW: 320, maxH: 180 }, true);
        if (gen !== thumbQueueGen) return;
        if (res?.ok && res.url) {
          thumbCache.set(it.assetId, res.url);
          const cardThumb = Array.from(rootEl.querySelectorAll("[data-aw-item]")).find(
            (el) => el.dataset.awItem === it.assetId
          )?.querySelector(".aw-card-thumb");
          if (cardThumb && !cardThumb.querySelector("img")) {
            const img = document.createElement("img");
            img.src = res.url;
            img.alt = "";
            img.loading = "lazy";
            if (it.assetType === "character_stand") img.className = "is-stand";
            const pill = cardThumb.querySelector(".aw-ref-pill");
            cardThumb.innerHTML = "";
            cardThumb.appendChild(img);
            if (pill) cardThumb.appendChild(pill);
          }
        }
      } catch {
        // Skip failed item quietly so the rest of the grid keeps hydrating
      }
      await new Promise((r) => setTimeout(r, 40));
    }
  }

  function autoPreviewActiveCharacter() {
    if (!isBridgeLive()) return;
    const st = store.state;
    const entry = (st.catalog?.items || []).find((it) => it.assetType === "character_stand" && it.characterId === activeCharId);
    if (!entry) return;
    const offMeta = (st.officialCharacters || []).find((c) => c.characterId === activeCharId);
    const standSpec = st.story?.characters?.[activeCharId]?.stand || offMeta?.standSpec;
    const key = `${activeCharId}|${selCostume}|${selFace}`;
    if (key === lastAutoCharKey && previewState.url) return;
    lastAutoCharKey = key;
    requestImgPreview(entry, { costume: selCostume, face: selFace, standSpec });
  }

  function syncTypeFilter() {
    const sv = store.state.assetSubView || "overview";
    const f = store.state.assetFilter;
    if (sv === "overview") f.type = "";
    else if (sv === "scenes") f.type = "background";
    else if (sv === "cg") f.type = "cg";
    else if (sv === "bgm") f.type = "bgm";
    else if (sv === "se") f.type = "se";
    else if (sv === "voice") f.type = "voice";
    else if (sv === "custom") f.type = "__custom__";
    else if (sv === "favorites") f.type = "__favorites__";
    else if (sv === "recent") f.type = "__recent__";
    else if (sv === "characters") f.type = "character_stand";
    f.page = 1;
  }

  async function requestImgPreview(asset, opts = {}) {
    if (!asset) return;
    previewState = { ...previewState, assetId: asset.assetId, loading: true, url: "", error: "" };
    render();
    if (asset.source === "custom" || asset.relPath) {
      previewState = {
        ...previewState,
        loading: false,
        url: `/api/assets/custom/file?path=${encodeURIComponent(asset.relPath || asset.storagePath)}`,
      };
      render();
      return;
    }
    try {
      const useOfficial = Boolean(asset.officialVerified || isBridgeUnlocked());
      const res = await actions.imagePreview(asset.assetId, opts, useOfficial);
      if (res?.ok && res.url && asset.assetType !== "character_stand" && !opts?.maxW) {
        thumbCache.set(asset.assetId, res.url);
      }
      previewState = {
        ...previewState,
        loading: false,
        url: res.url || "",
        width: res.width || 0,
        height: res.height || 0,
        hasAlpha: Boolean(res.hasAlpha),
        error: res.ok ? "" : (res.reason || "预览失败"),
      };
    } catch (err) {
      previewState = { ...previewState, loading: false, url: "", error: err.message };
    }
    render();
  }

  async function playAudio(asset) {
    audioStatus = { state: "loading", assetId: asset.assetId, msg: "正在请求试听..." };
    render();
    try {
      const useOfficial = Boolean(asset.officialVerified || isBridgeUnlocked());
      const res = await actions.audioPreview("play", { assetId: asset.assetId, volume: 75, officialVerified: useOfficial });
      audioStatus = { state: res.ok ? "playing" : "error", assetId: asset.assetId, msg: res.ok ? "KiriKiriZ 播放中" : (res.reason || "播放失败") };
    } catch (err) {
      audioStatus = { state: "error", assetId: asset.assetId, msg: err.message };
    }
    render();
  }

  async function stopAudio() {
    try { await actions.audioPreview("stop", {}); } catch {}
    audioStatus = { state: "idle", assetId: "", msg: "已停止" };
    render();
  }

  function renderSidebar() {
    const st = store.state;
    const sv = st.assetSubView || "overview";
    const cats = st.catalog?.countsByType || {};
    const favCnt = st.favorites?.count ?? st.favorites?.assetIds?.length ?? 0;
    const bridgeOn = isBridgeLive();
    const unlocked = isBridgeUnlocked();

    const items1 = [
      { id: "characters", label: "角色", icon: "🧍", cnt: cats.character_stand || 0 },
      { id: "scenes", label: "场景 / 背景", icon: "🖼", cnt: cats.background || 0 },
      { id: "cg", label: "事件 CG", icon: "🎨", cnt: cats.cg || 0 },
      { id: "bgm", label: "BGM 音乐", icon: "🎵", cnt: cats.bgm || 0 },
      { id: "se", label: "SE 音效", icon: "🔊", cnt: cats.se || 0 },
      { id: "voice", label: "语音样本", icon: "🎤", cnt: cats.voice || 0 },
    ];
    const items2 = [
      { id: "overview", label: "资源总览", icon: "🗂", cnt: st.catalog?.total || 0 },
      { id: "custom", label: "自定义素材", icon: "📁", cnt: st.customAssets?.total || 0 },
      { id: "favorites", label: "收藏夹", icon: "★", cnt: favCnt },
      { id: "recent", label: "最近使用", icon: "🕒", cnt: st.recent?.assets?.length || 0 },
    ];

    return `
      <aside class="aw-sidebar">
        <div class="aw-nav-group">游戏数据</div>
        ${items1.map((it) => `
          <button class="aw-nav-btn ${sv === it.id ? "active" : ""}" data-asv="${it.id}">
            <span>${it.icon} ${esc(it.label)}</span>
            <span class="badge badge-muted">${it.cnt}</span>
          </button>
        `).join("")}
        <div class="aw-nav-group">资源管理</div>
        ${items2.map((it) => `
          <button class="aw-nav-btn ${sv === it.id ? "active" : ""}" data-asv="${it.id}">
            <span>${it.icon} ${esc(it.label)}</span>
            <span class="badge badge-muted">${it.cnt}</span>
          </button>
        `).join("")}
        <div class="aw-bridge-box">
          <div style="font-weight:600;margin-bottom:3px;">
            <span class="lg-sb-dot ${bridgeOn ? "ok" : st.previewBridge?.state === "starting" ? "warn" : "off"}"></span>${bridgeOn ? "实机渲染已就绪" : st.previewBridge?.state === "starting" ? "渲染引擎启动中" : "渲染引擎离线"}
          </div>
          <div style="color:var(--text-dim);line-height:1.4;">
            ${unlocked
              ? `全部原版素材已解锁可用${st.officialStatus?.synced ? ` · 已同步 ${st.officialStatus.verifiedPathCount} 项路径` : "（桥接直连）"}`
              : st.officialStatus?.install?.verified
                ? `正版已验证 · 等待桥接连接以解锁全部素材`
              : "仅按需读取已验证原版资源；不复制 XP3 文件。"}
          </div>
          <button id="aw-refresh-bridge" class="btn btn-xs" style="width:100%;margin-top:6px;">${bridgeOn ? "重新同步官方素材" : "连接 / 刷新引擎"}</button>
        </div>
      </aside>
    `;
  }

  function renderCharacterManager(usageMap) {
    const st = store.state;
    const origChars = st.assetCharacters || [];
    const officialChars = st.officialCharacters || [];
    const storyChars = st.story?.characters || {};
    const detail = st.selectedCharacterDetail;

    const allCharIds = Array.from(new Set([
      ...Object.keys(storyChars),
      ...officialChars.map((c) => c.characterId),
      ...origChars.map((c) => c.characterId || c.id),
    ]));
    if (!activeCharId && allCharIds.length > 0) activeCharId = allCharIds[0];

    const sc = storyChars[activeCharId];
    const offMeta = officialChars.find((c) => c.characterId === activeCharId);
    const origMeta = origChars.find((c) => (c.characterId || c.id) === activeCharId);
    const displayName = sc?.name || offMeta?.characterName || origMeta?.characterName || activeCharId;
    const dresses = offMeta?.dresses?.length
      ? offMeta.dresses
      : detail?.costumes?.length
        ? detail.costumes.map((d) => (typeof d === "string" ? d : (d.costume || d.name || d.key || "")))
        : Object.values(sc?.stand?.dresses || {});
    const uniqDresses = Array.from(new Set(dresses.filter(Boolean)));
    const faces = offMeta?.faces?.length
      ? offMeta.faces
      : detail?.costumes?.length
        ? Array.from(new Set(
            detail.costumes.flatMap((d) => (Array.isArray(d.expressions) ? d.expressions.map((e) => (typeof e === "string" ? e : (e.expression || e.name || ""))) : []))
              .filter(Boolean)
          ))
        : Object.entries(sc?.stand?.expressions || {}).map(([k, v]) => v || k);

    const prefDress = sc?.stand?.defaultDress || offMeta?.standSpec?.defaultDress || "";
    const prefFace = sc?.stand?.defaultFace || offMeta?.standSpec?.defaultFace || "";
    if (!selCostume && uniqDresses.length > 0) selCostume = (prefDress && uniqDresses.includes(prefDress)) ? prefDress : uniqDresses[0];
    if (!selFace && faces.length > 0) selFace = (prefFace && faces.includes(prefFace)) ? prefFace : faces[0];

    return `
      <div class="cm-shell">
        <div class="cm-list">
          <div style="display:flex;justify-content:space-between;align-items:center;padding:4px 4px 8px;">
            <strong style="font-size:12px;">角色列表 (${allCharIds.length})</strong>
          </div>
          ${allCharIds.map((cid) => {
            const inStory = Boolean(storyChars[cid]);
            const nm = storyChars[cid]?.name || origChars.find((c) => (c.characterId || c.id) === cid)?.characterName || cid;
            const cnt = usageMap.get(`char:${cid}`)?.count || 0;
            return `
              <div class="cm-row ${cid === activeCharId ? "active" : ""}" data-cm-cid="${esc(cid)}">
                <div class="cm-avatar" style="background:${charColor(cid)};">${esc(nm.slice(0, 1))}</div>
                <div style="flex:1;min-width:0;">
                  <div style="font-size:12px;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${esc(nm)}</div>
                  <div style="font-size:10px;color:var(--text-dim);">${inStory ? `已入剧本 · 引用 ${cnt}` : "原版索引角色"}</div>
                </div>
              </div>
            `;
          }).join("")}
        </div>
        <div class="cm-center">
          <div style="display:flex;align-items:center;gap:12px;margin-bottom:14px;">
            <div class="cm-avatar" style="width:46px;height:46px;font-size:20px;background:${charColor(activeCharId)};">${esc(displayName.slice(0, 1))}</div>
            <div>
              <h2 style="margin:0;font-size:18px;">${esc(displayName)}</h2>
              <div style="font-size:11.5px;color:var(--text-muted);font-family:var(--font-mono);">charId: ${esc(activeCharId)} ${sc ? "· 已注册到当前剧本" : "· 未注册到当前剧本"}</div>
            </div>
            ${!sc ? `<button id="cm-add-to-story" class="btn btn-sm btn-primary" style="margin-left:auto;">+ 导入到当前剧本</button>` : ""}
          </div>

          <div class="prop-group">
            <div class="prop-group-title">服装方案 (${uniqDresses.length})</div>
            <div class="lg-pill-grid">
              ${uniqDresses.map((dn) => `<button class="lg-expr-pill ${selCostume === dn ? "active" : ""}" data-cm-dress="${esc(dn)}">${esc(dn)}</button>`).join("") || '<span style="font-size:11.5px;color:var(--text-dim);">无服装元数据</span>'}
            </div>
          </div>

          <div class="prop-group">
            <div class="prop-group-title">表情差分 (${faces.length})</div>
            <div class="lg-pill-grid">
              ${faces.map((fn) => `<button class="lg-expr-pill ${selFace === fn ? "active" : ""}" data-cm-face="${esc(fn)}">${esc(fn)}</button>`).join("") || '<span style="font-size:11.5px;color:var(--text-dim);">无表情元数据</span>'}
            </div>
          </div>

          ${sc ? `
            <div class="prop-group">
              <div class="prop-group-title">舞台默认属性（写入 story.json · characters.${esc(activeCharId)}）</div>
              <div class="form-row-2">
                <div class="form-row"><label>显示名</label><input id="cm-inp-name" type="text" value="${esc(sc.name || "")}" /></div>
                <div class="form-row">
                  <label>默认站位</label>
                  <select id="cm-inp-pos">
                    <option value="left" ${sc.defaultPos === "left" ? "selected" : ""}>left</option>
                    <option value="center" ${sc.defaultPos === "center" ? "selected" : ""}>center</option>
                    <option value="right" ${sc.defaultPos === "right" ? "selected" : ""}>right</option>
                  </select>
                </div>
              </div>
              <div class="form-row-2">
                <div class="form-row"><label>默认缩放</label><input id="cm-inp-scale" type="number" step="0.05" value="${esc(sc.defaultScale ?? 1)}" /></div>
                <div class="form-row"><label>默认 Z 层级</label><input id="cm-inp-z" type="number" value="${esc(sc.defaultZ ?? 20)}" /></div>
              </div>
              <button id="cm-save-meta" class="btn btn-sm btn-primary">应用角色属性</button>
            </div>
          ` : ""}
        </div>

        <div class="cm-preview">
          <div style="font-size:12px;font-weight:600;margin-bottom:8px;">原图预览（KiriKiriZ 桥接）</div>
          <div class="aw-preview-box ${previewState.checker ? "checker" : ""}">
            ${previewState.loading
              ? `<span style="color:var(--text-muted);font-size:12px;">渲染中...</span>`
              : previewState.url
                ? `<img src="${esc(previewState.url)}" alt="${esc(displayName)}" />`
                : `<div style="text-align:center;padding:14px;font-size:11.5px;color:var(--text-dim);">${esc(previewState.error || "点击下方按钮渲染当前服装与表情立绘")}</div>`}
          </div>
          <button id="cm-btn-render" class="btn btn-sm btn-primary" style="width:100%;margin-bottom:8px;">渲染立绘预览 (${esc(selCostume || "默认")} / ${esc(selFace || "01")})</button>
          <div style="display:flex;gap:6px;flex-wrap:wrap;">
            <button id="cm-btn-insert-show" class="btn btn-sm" style="flex:1;">+ 插入立绘登场块</button>
            <button id="cm-btn-insert-expr" class="btn btn-sm" style="flex:1;">+ 插入切表情块</button>
          </div>
        </div>
      </div>
    `;
  }

  function renderOverview(usageMap) {
    const st = store.state;
    const f = st.assetFilter;
    const isCustom = f.type === "__custom__";
    const isRecent = f.type === "__recent__";
    const favSet = new Set(st.favorites?.assetIds || []);

    const unlocked = isBridgeUnlocked();
    const useOffList = Boolean(st.officialStatus?.synced && !isCustom && !isRecent && f.type !== "__favorites__" && f.status === "");
    const activePageObj = useOffList ? st.officialAssetsResult : st.assetQueryResult;

    let items = isCustom
      ? (st.customAssets?.items || [])
      : isRecent
        ? (st.recent?.assets || [])
        : (refFilter !== "all" ? (st.catalog?.items || []).map((it) => (unlocked ? { ...it, officialVerified: true, previewable: true } : it)) : ((activePageObj?.items?.length ? activePageObj.items : st.assetQueryResult?.items) || []));

    if (refFilter !== "all" && !isCustom && !isRecent) {
      if (f.type && !f.type.startsWith("__")) {
        items = items.filter((it) => it.assetType === f.type);
      }
      if (f.status) {
        items = items.filter((it) => it.verificationStatus === f.status);
      }
      if (f.q && f.q.trim()) {
        const ql = f.q.trim().toLowerCase();
        items = items.filter((it) =>
          String(it.storagePath || "").toLowerCase().includes(ql) ||
          String(it.characterName || "").toLowerCase().includes(ql) ||
          String(it.assetId || "").toLowerCase().includes(ql)
        );
      }
    }

    if (refFilter === "used") items = items.filter((it) => getAssetUsage(usageMap, it).count > 0);
    else if (refFilter === "unused") items = items.filter((it) => getAssetUsage(usageMap, it).count === 0);

    const showPaging = !isCustom && !isRecent && refFilter === "all" && (activePageObj?.totalPages || 1) > 1;

    const selAsset = st.selectedAsset;
    const selUsage = selAsset ? getAssetUsage(usageMap, selAsset) : { count: 0, nodeIndices: [] };
    const statusCounts = st.catalog?.countsByStatus || {};
    const total = st.catalog?.total || 1;
    const verifiedSum = (statusCounts.render_verified || 0) + (statusCounts.load_verified || 0) + (statusCounts.path_verified || 0);

    return `
      <div class="aw-main">
        <div class="aw-filterbar">
          <input id="aw-search" type="text" placeholder="搜索中/日文名、角色、ID 或路径..." value="${esc(f.q)}" />
          <select id="aw-status">
            <option value="">全部验证状态</option>
            <option value="render_verified" ${f.status === "render_verified" ? "selected" : ""}>已渲染/播放</option>
            <option value="load_verified" ${f.status === "load_verified" ? "selected" : ""}>已加载</option>
            <option value="path_verified" ${f.status === "path_verified" ? "selected" : ""}>路径验证</option>
            <option value="metadata_only" ${f.status === "metadata_only" ? "selected" : ""}>仅索引</option>
          </select>
          <div class="lg-seg">
            <button data-ref-f="all" class="${refFilter === "all" ? "active" : ""}">全部</button>
            <button data-ref-f="used" class="${refFilter === "used" ? "active" : ""}">已引用</button>
            <button data-ref-f="unused" class="${refFilter === "unused" ? "active" : ""}">未引用</button>
          </div>
          <span style="margin-left:auto;font-size:11px;color:var(--text-dim);">共 ${items.length} 项</span>
        </div>

        <div class="aw-grid-wrap">
          <div class="aw-grid">
            ${items.map((it) => {
              const id = it.assetId || it.relPath;
              const u = getAssetUsage(usageMap, it);
              const isFav = favSet.has(id);
              const isSel = selAsset && (selAsset.assetId || selAsset.relPath) === id;
              const name = it.storagePath || it.relPath || id;
              const rawStKey = it.verificationStatus || "metadata_only";
              const stKey = (unlocked && rawStKey === "metadata_only") ? "official_verified" : rawStKey;
              const badgeCls = stKey === "official_verified" ? "ok" : stKey;
              const cachedThumb = it.relPath ? `/api/assets/custom/file?path=${encodeURIComponent(it.relPath)}` : thumbCache.get(id);
              const showThumbImg = cachedThumb && (it.relPath ? it.kind === "image" : ["background", "cg", "character_stand"].includes(it.assetType));
              return `
                <div class="aw-card ${isSel ? "selected" : ""}" data-aw-item="${esc(id)}" draggable="true">
                  <div class="aw-card-thumb">
                    ${showThumbImg ? `<img src="${esc(cachedThumb)}" class="${it.assetType === "character_stand" ? "is-stand" : ""}" loading="lazy" alt="" />` : `<span>${TYPE_ICON[it.assetType] || "📦"}</span>`}
                    <span class="aw-ref-pill ${u.count > 0 ? "used" : "unused"}">${u.count > 0 ? `已引用 ${u.count}` : "未引用"}</span>
                  </div>
                  <div class="aw-card-name" title="${esc(name)}">${esc(name)}</div>
                  <div class="aw-card-meta">
                    <span class="badge badge-${esc(badgeCls)}" style="font-size:9.5px;padding:0 5px;">${esc(STATUS_LABELS[stKey] || stKey)}</span>
                    ${it.assetId ? `<button class="lg-sb-btn" data-aw-fav="${esc(it.assetId)}" title="收藏">${isFav ? "★" : "☆"}</button>` : ""}
                  </div>
                </div>
              `;
            }).join("") || '<div class="empty-hint" style="grid-column:1/-1;">没有匹配的素材条目</div>'}
          </div>
          ${showPaging ? `
            <div style="display:flex;justify-content:center;align-items:center;gap:8px;margin-top:14px;">
              <button id="aw-page-prev" class="btn btn-sm" ${f.page <= 1 ? "disabled" : ""}>上一页</button>
              <span style="font-size:12px;color:var(--text-muted);">第 ${f.page} / ${activePageObj.totalPages} 页</span>
              <button id="aw-page-next" class="btn btn-sm" ${f.page >= activePageObj.totalPages ? "disabled" : ""}>下一页</button>
            </div>
          ` : ""}
        </div>
      </div>

      <aside class="aw-inspector">
        <div class="lg-drawer-tabs">
          <strong style="font-size:12px;">${selAsset ? "素材详情" : "项目概况"}</strong>
          ${selAsset ? `<button id="aw-clear-sel" class="lg-icon-btn" style="margin-left:auto;">×</button>` : ""}
        </div>
        <div class="lg-drawer-body">
          ${selAsset ? `
            <div style="font-size:12.5px;font-weight:700;word-break:break-all;margin-bottom:4px;">${esc(selAsset.storagePath || selAsset.relPath || selAsset.assetId)}</div>
            <div style="display:flex;gap:4px;flex-wrap:wrap;margin-bottom:10px;">
              <span class="badge badge-muted">${esc(selAsset.assetType || "custom")}</span>
              ${(() => {
                const rawSt = selAsset.verificationStatus || "metadata_only";
                const effSt = (unlocked && rawSt === "metadata_only") ? "official_verified" : rawSt;
                return `<span class="badge badge-${esc(effSt === "official_verified" ? "ok" : effSt)}">${esc(STATUS_LABELS[effSt] || effSt || "自定义")}</span>`;
              })()}
            </div>
            ${["background", "cg", "character_stand"].includes(selAsset.assetType) || selAsset.relPath ? `
              <div class="aw-preview-box ${previewState.checker ? "checker" : ""}">
                ${previewState.loading
                  ? `<span style="color:var(--text-muted);font-size:12px;">渲染中...</span>`
                  : previewState.assetId === (selAsset.assetId || selAsset.relPath) && previewState.url
                    ? `<img src="${esc(previewState.url)}" alt="" />`
                    : `<div style="padding:12px;font-size:11px;color:var(--text-dim);text-align:center;">${esc(previewState.assetId === selAsset.assetId && previewState.error ? previewState.error : (isBridgeLive() ? "点击下方按钮加载实机画面" : "桥接未连接，请先在「设置 → 引擎与 MOD」开启或启动游戏"))}</div>`}
              </div>
              <button id="aw-btn-preview-img" class="btn btn-sm btn-primary" style="width:100%;margin-bottom:8px;" ${(!unlocked && selAsset.verificationStatus === "metadata_only") ? "disabled" : ""}>请求 KiriKiriZ 实时预览</button>
            ` : `
              <div style="display:flex;gap:6px;margin-bottom:8px;">
                <button id="aw-btn-play" class="btn btn-sm btn-primary" style="flex:1;" ${(!unlocked && selAsset.verificationStatus === "metadata_only") ? "disabled" : ""}>▶ 试听</button>
                <button id="aw-btn-stop" class="btn btn-sm">■ 停止</button>
              </div>
              ${audioStatus.msg ? `<div style="font-size:11px;color:var(--text-muted);margin-bottom:8px;">${esc(audioStatus.msg)}</div>` : ""}
            `}
            <div style="display:flex;flex-direction:column;gap:5px;margin-bottom:12px;">
              <button id="aw-btn-bind" class="btn btn-sm">绑定到当前选中块 (#${(st.selectedIndex ?? 0) + 1})</button>
              <button id="aw-btn-create-node" class="btn btn-sm">+ 插入为新剧本块</button>
              <button id="aw-btn-copy" class="btn btn-sm">复制路径</button>
            </div>
            <div class="prop-group">
              <div class="prop-group-title">当前剧本引用 (${selUsage.count})</div>
              ${selUsage.nodeIndices.length > 0
                ? selUsage.nodeIndices.map((idx) => `
                    <div class="diag-item" data-aw-jump="${idx}" style="padding:4px 6px;">
                      <span class="badge badge-ok">#${idx + 1}</span>
                      <span style="font-size:11px;">${esc(st.story?.script?.[idx]?.type || "")}</span>
                    </div>
                  `).join("")
                : `<div style="font-size:11.5px;color:var(--text-dim);">尚未在当前剧本中被引用</div>`}
            </div>
          ` : `
            <div style="font-size:22px;font-weight:700;color:var(--text);">${st.catalog?.total || 0} 项索引</div>
            <div style="font-size:11.5px;color:var(--text-muted);margin-bottom:8px;">${unlocked ? `全部 ${st.catalog?.total || 0} 项原版素材已解锁可用` : `已验证可实机调用：${verifiedSum} 项`}</div>
            <div class="aw-stat-bar"><div style="width:${unlocked ? 100 : Math.round((verifiedSum / total) * 100)}%;"></div></div>
            <table class="data-table">
              <tbody>
                ${unlocked ? `
                  <tr><td>桥接已解锁可用</td><td style="color:var(--ok);font-weight:600;">${st.catalog?.total || 0}</td></tr>
                  <tr><td>实机渲染/播放验证</td><td style="color:var(--ok);">${statusCounts.render_verified || 0}</td></tr>
                  <tr><td>其余原版索引（已直连开放）</td><td style="color:var(--info);">${(st.catalog?.total || 0) - (statusCounts.render_verified || 0)}</td></tr>
                ` : `
                  <tr><td>已渲染/播放</td><td style="color:var(--ok);font-weight:600;">${statusCounts.render_verified || 0}</td></tr>
                  <tr><td>已加载验证</td><td style="color:var(--info);">${statusCounts.load_verified || 0}</td></tr>
                  <tr><td>路径已验证</td><td style="color:var(--warn);">${statusCounts.path_verified || 0}</td></tr>
                  <tr><td>仅索引 (离线未验证)</td><td style="color:var(--meta);">${statusCounts.metadata_only || 0}</td></tr>
                `}
              </tbody>
            </table>
            <div class="prop-group" style="margin-top:12px;">
              <div class="prop-group-title">分类分布</div>
              ${Object.entries(st.catalog?.countsByType || {}).map(([k, v]) => `
                <div style="display:flex;justify-content:space-between;font-size:11.5px;padding:3px 0;">
                  <span>${TYPE_ICON[k] || "·"} ${esc(k)}</span>
                  <span style="font-family:var(--font-mono);color:var(--text-muted);">${v}</span>
                </div>
              `).join("")}
            </div>
          `}
        </div>
      </aside>
    `;
  }

  function render() {
    const st = store.state;
    const usageMap = computeAssetUsageMap(st.story);
    const isCharView = st.assetSubView === "characters";

    rootEl.innerHTML = `
      <div class="aw-shell">
        ${renderSidebar()}
        ${isCharView ? renderCharacterManager(usageMap) : renderOverview(usageMap)}
      </div>
    `;

    rootEl.querySelectorAll("[data-asv]").forEach((btn) => {
      btn.addEventListener("click", () => {
        st.assetSubView = btn.dataset.asv;
        st.selectedAsset = null;
        previewState = { ...previewState, assetId: "", url: "", error: "", loading: false };
        syncTypeFilter();
        if (st.assetSubView === "characters") {
          lastAutoCharKey = "";
          actions.loadCharacterDetail?.(activeCharId);
          render();
          autoPreviewActiveCharacter();
          return;
        }
        else actions.refreshAssets?.();
        render();
      });
    });
    rootEl.querySelector("#aw-refresh-bridge")?.addEventListener("click", async () => {
      if (store.state.previewBridge?.online) await actions.syncOfficialAssets?.();
      else await actions.ensurePreviewBridge?.();
    });

    if (isCharView) {
      rootEl.querySelectorAll("[data-cm-cid]").forEach((row) => {
        row.addEventListener("click", () => {
          activeCharId = row.dataset.cmCid;
          selCostume = "";
          selFace = "";
          lastAutoCharKey = "";
          previewState = { ...previewState, url: "", error: "", loading: false };
          actions.loadCharacterDetail?.(activeCharId);
          render();
          autoPreviewActiveCharacter();
        });
      });
      rootEl.querySelectorAll("[data-cm-dress]").forEach((b) => {
        b.addEventListener("click", () => { selCostume = b.dataset.cmDress; lastAutoCharKey = ""; render(); autoPreviewActiveCharacter(); });
      });
      rootEl.querySelectorAll("[data-cm-face]").forEach((b) => {
        b.addEventListener("click", () => { selFace = b.dataset.cmFace; lastAutoCharKey = ""; render(); autoPreviewActiveCharacter(); });
      });
      rootEl.querySelector("#cm-btn-render")?.addEventListener("click", () => {
        const entry = (st.catalog?.items || []).find((it) => it.assetType === "character_stand" && it.characterId === activeCharId);
        if (!entry) { actions.toast("未找到该角色的立绘索引条目", "warn"); return; }
        const offMeta = (st.officialCharacters || []).find((c) => c.characterId === activeCharId);
        const standSpec = st.story?.characters?.[activeCharId]?.stand || offMeta?.standSpec;
        requestImgPreview(entry, { costume: selCostume, face: selFace, standSpec });
      });
      rootEl.querySelector("#cm-add-to-story")?.addEventListener("click", () => {
        const offMeta = (st.officialCharacters || []).find((c) => c.characterId === activeCharId);
        const meta = (st.assetCharacters || []).find((c) => (c.characterId || c.id) === activeCharId);
        store.updateStoryCharacters((chars) => {
          chars[activeCharId] = {
            id: activeCharId,
            name: offMeta?.characterName || meta?.characterName || activeCharId,
            source: "original",
            defaultPos: "center",
            defaultScale: 1,
            defaultZ: 20,
            ...(offMeta?.standSpec ? { stand: offMeta.standSpec } : {}),
          };
        }, `导入角色 ${activeCharId}`);
        actions.toast(`已将 ${activeCharId} 注册到当前剧本${offMeta?.standSpec ? "（含完整立绘差分配置）" : ""}`, "ok");
        render();
      });
      rootEl.querySelector("#cm-save-meta")?.addEventListener("click", () => {
        store.updateStoryCharacters((chars) => {
          const c = chars[activeCharId];
          if (!c) return;
          c.name = rootEl.querySelector("#cm-inp-name").value.trim() || activeCharId;
          c.defaultPos = rootEl.querySelector("#cm-inp-pos").value;
          c.defaultScale = Number(rootEl.querySelector("#cm-inp-scale").value) || 1;
          c.defaultZ = Number(rootEl.querySelector("#cm-inp-z").value) || 20;
        }, `更新角色 ${activeCharId}`);
        actions.toast("角色默认属性已更新", "ok");
      });
      rootEl.querySelector("#cm-btn-insert-show")?.addEventListener("click", () => {
        const ins = store.insertNodeAt((st.selectedIndex ?? 0) + 1, "character", (n) => {
          n.charId = activeCharId;
          n.action = "show";
          n.pos = "center";
          n.dress = selCostume || "default";
          n.expression = selFace || "normal";
        });
        store.setModule("script");
        actions.toast(`已插入立绘登场块 (#${ins + 1})`, "ok");
      });
      rootEl.querySelector("#cm-btn-insert-expr")?.addEventListener("click", () => {
        const ins = store.insertNodeAt((st.selectedIndex ?? 0) + 1, "expression", (n) => {
          n.charId = activeCharId;
          n.expression = selFace || "smile";
        });
        store.setModule("script");
        actions.toast(`已插入表情切换块 (#${ins + 1})`, "ok");
      });
      return;
    }

    // Overview bindings
    const searchEl = rootEl.querySelector("#aw-search");
    searchEl?.addEventListener("change", () => {
      st.assetFilter.q = searchEl.value.trim();
      st.assetFilter.page = 1;
      actions.refreshAssets?.();
    });
    rootEl.querySelector("#aw-status")?.addEventListener("change", (e) => {
      st.assetFilter.status = e.target.value;
      st.assetFilter.page = 1;
      actions.refreshAssets?.();
    });
    rootEl.querySelectorAll("[data-ref-f]").forEach((b) => {
      b.addEventListener("click", () => { refFilter = b.dataset.refF; render(); });
    });
    rootEl.querySelectorAll("[data-aw-fav]").forEach((b) => {
      b.addEventListener("click", (e) => {
        e.stopPropagation();
        actions.toggleFavorite?.(b.dataset.awFav);
      });
    });
    rootEl.querySelectorAll("[data-aw-item]").forEach((card) => {
      const id = card.dataset.awItem;
      const list = st.assetFilter.type === "__custom__"
        ? (st.customAssets?.items || [])
        : st.assetFilter.type === "__recent__"
          ? (st.recent?.assets || [])
          : (refFilter !== "all" ? (st.catalog?.items || []) : ((st.officialStatus?.synced && st.assetFilter.type !== "__favorites__" ? st.officialAssetsResult?.items : st.assetQueryResult?.items) || []));
      const obj = list.find((x) => (x.assetId || x.relPath) === id);
      card.addEventListener("click", (e) => {
        if (e.target.closest("[data-aw-fav]")) return;
        st.selectedAsset = obj || null;
        render();
        // Auto-render genuine KiriKiriZ preview immediately whenever bridge is online!
        if (obj && isBridgeLive() && (["background", "cg", "character_stand"].includes(obj.assetType) || obj.relPath)) {
          requestImgPreview(obj);
        }
      });
      card.addEventListener("dragstart", (e) => {
        if (obj) e.dataTransfer.setData("application/x-senren-asset", JSON.stringify(obj));
      });
    });
    rootEl.querySelector("#aw-clear-sel")?.addEventListener("click", () => { st.selectedAsset = null; render(); });
    rootEl.querySelector("#aw-btn-preview-img")?.addEventListener("click", () => requestImgPreview(st.selectedAsset));
    rootEl.querySelector("#aw-btn-play")?.addEventListener("click", () => playAudio(st.selectedAsset));
    rootEl.querySelector("#aw-btn-stop")?.addEventListener("click", stopAudio);
    rootEl.querySelector("#aw-btn-bind")?.addEventListener("click", () => {
      if (!st.selectedAsset) return;
      const node = store.getSelectedNode();
      if (node && canBindAssetToNode(st.selectedAsset, node).ok) {
        actions.bindAssetInteractive(st.selectedAsset);
      } else {
        actions.toast("当前选中块类型不兼容该素材，可使用「插入为新剧本块」", "warn");
      }
    });
    rootEl.querySelector("#aw-btn-create-node")?.addEventListener("click", () => {
      if (!st.selectedAsset) return;
      const res = store.createNodeFromAsset(st.selectedAsset);
      actions.toast(res.message || "已创建节点", res.ok ? "ok" : "error");
      if (res.ok) store.setModule("script");
    });
    rootEl.querySelector("#aw-btn-copy")?.addEventListener("click", () => {
      if (st.selectedAsset) actions.copyText(st.selectedAsset.storagePath || st.selectedAsset.relPath || "");
    });
    rootEl.querySelectorAll("[data-aw-jump]").forEach((el) => {
      el.addEventListener("click", () => {
        store.selectNode(Number(el.dataset.awJump), "focusNode");
        store.setModule("script");
      });
    });
    rootEl.querySelector("#aw-page-prev")?.addEventListener("click", () => {
      st.assetFilter.page = Math.max(1, st.assetFilter.page - 1);
      actions.refreshAssets?.();
    });
    rootEl.querySelector("#aw-page-next")?.addEventListener("click", () => {
      st.assetFilter.page += 1;
      actions.refreshAssets?.();
    });

    // Auto-hydrate visible thumbnail cards once bridge is online
    if (isBridgeLive() && !isCharView) {
      const f = st.assetFilter;
      const useOffList = Boolean(st.officialStatus?.synced && f.type !== "__custom__" && f.type !== "__recent__" && f.type !== "__favorites__" && f.status === "");
      const pageItems = f.type === "__custom__"
        ? []
        : f.type === "__recent__"
          ? (st.recent?.assets || [])
          : (refFilter !== "all" ? (st.catalog?.items || []).filter((it) => !f.type || f.type.startsWith("__") || it.assetType === f.type) : (((useOffList ? st.officialAssetsResult?.items : st.assetQueryResult?.items) || st.assetQueryResult?.items) || []));
      hydrateVisibleThumbnails(pageItems);
    }
  }

  store.subscribe((_s, reason) => {
    if (reason === "layoutDrag" || reason === "viewportPan" || reason === "inlineEdit") return;
    if (store.state.activeModule !== "assets" && reason !== "moduleChange") return;
    if (reason === "moduleChange" && store.state.activeModule === "assets") {
      syncTypeFilter();
      if (store.state.assetSubView === "characters") {
        lastAutoCharKey = "";
        actions.loadCharacterDetail?.(activeCharId);
        render();
        autoPreviewActiveCharacter();
        return;
      }
      actions.refreshAssets?.();
    }
    render();
    if (store.state.activeModule === "assets" && store.state.assetSubView === "characters" && (reason === "bridgeStatus" || reason === "officialStatus")) {
      autoPreviewActiveCharacter();
    }
  });

  render();

  return {
    openSubView(sv) {
      store.state.assetSubView = sv || "overview";
      store.state.selectedAsset = null;
      previewState = { ...previewState, assetId: "", url: "", error: "", loading: false };
      syncTypeFilter();
      store.setModule("assets");
      if (store.state.assetSubView === "characters") actions.loadCharacterDetail?.(activeCharId);
      else actions.refreshAssets?.();
      render();
    },
  };
}
