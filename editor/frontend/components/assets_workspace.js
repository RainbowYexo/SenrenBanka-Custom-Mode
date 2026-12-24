// LetsGal Studio Assets Workspace (3-Column Resource Overview, Visual Custom Asset Importer & Character Manager)
// Strictly uses read-only original_asset_catalog.json + controlled KiriKiriZ preview bridge.
import { computeAssetUsageMap, getAssetUsage } from "../js/script_model.js";
import { canBindAssetToNode } from "../js/graph_model.js";
import { charColor, clampScale, esc, sanitizeCharId as sanitizeCharIdClient } from "../js/utils.js";

const TYPE_ICON = {
  background: "🖼",
  cg: "🎨",
  character_stand: "🧍",
  bgm: "🎵",
  se: "🔊",
  voice: "🎤",
  ui_font: "Aa",
};

const CUSTOM_CAT_LABELS = {
  all: "全部",
  backgrounds: "背景",
  characters: "立绘",
  cg: "CG",
  bgm: "BGM",
  se: "SE",
  voice: "语音",
  ui: "UI",
};

const SUBVIEW_CUSTOM_CAT = {
  scenes: "backgrounds",
  cg: "cg",
  bgm: "bgm",
  se: "se",
  voice: "voice",
};

const STATUS_LABELS = {
  render_verified: "已渲染/播放",
  load_verified: "已加载",
  path_verified: "路径验证",
  official_verified: "原版可用",
  metadata_only: "仅索引",
};

function fmtBytes(n) {
  const num = Number(n || 0);
  if (num < 1024) return `${num} B`;
  if (num < 1024 * 1024) return `${(num / 1024).toFixed(1)} KB`;
  return `${(num / (1024 * 1024)).toFixed(2)} MB`;
}

function readFileAsBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const res = String(reader.result || "");
      const idx = res.indexOf(",");
      resolve(idx >= 0 ? res.slice(idx + 1) : res);
    };
    reader.onerror = () => reject(new Error(`读取文件失败: ${file.name}`));
    reader.readAsDataURL(file);
  });
}

function inferClientCompat(file, autoConvert) {
  const dot = file.name.lastIndexOf(".");
  const ext = dot >= 0 ? file.name.slice(dot).toLowerCase() : "";
  if ([".png", ".jpg", ".jpeg"].includes(ext)) return { ok: true, kind: "image", badge: "原生支持", cls: "ok", ext };
  if ([".ogg", ".opus", ".wav"].includes(ext)) return { ok: true, kind: "audio", badge: "原生支持", cls: "ok", ext };
  if (ext === ".webp") {
    return autoConvert
      ? { ok: true, kind: "image", badge: "将自动转 PNG", cls: "warn", ext }
      : { ok: false, kind: "unsupported", badge: "需转 PNG", cls: "err", ext };
  }
  if (ext === ".mp3") return { ok: false, kind: "unsupported", badge: "不支持 MP3，请转 OGG", cls: "err", ext };
  return { ok: false, kind: "unsupported", badge: `不支持 ${ext || "无扩展名"}`, cls: "err", ext };
}

export function mountAssetsWorkspace(rootEl, store, actions) {
  let refFilter = "all"; // "all" | "used" | "unused"
  let customCatFilter = "all";
  let activeCharId = "yoshino";
  let selCostume = "";
  let selFace = "";
  let showNewCustomCharForm = false;
  let lastAutoCharKey = "";
  let lastBridgeOnline = Boolean(store.state.previewBridge?.online && store.state.uiPrefs?.bridgeEnabled !== false);
  let lastOfficialSynced = Boolean(store.state.officialStatus?.synced);
  let customSpec = null;
  const thumbCache = new Map(); // assetId -> dataUrl or url
  let thumbQueueGen = 0;
  let ioObserver = null;
  let previewReqGen = 0;
  let pendingDeleteRel = "";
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

  function disconnectObserver() {
    if (ioObserver) {
      try { ioObserver.disconnect(); } catch {}
      ioObserver = null;
    }
  }

  function paintThumbInPlace(assetId, srcUrl, assetType) {
    const card = Array.from(rootEl.querySelectorAll("[data-aw-item]")).find(
      (el) => el.dataset.awItem === assetId
    );
    const cardThumb = card?.querySelector(".aw-card-thumb");
    if (!cardThumb) return;
    const existingImg = cardThumb.querySelector("img");
    if (existingImg) {
      if (existingImg.src !== srcUrl) existingImg.src = srcUrl;
      return;
    }
    const img = document.createElement("img");
    img.src = srcUrl;
    img.alt = "";
    img.decoding = "async";
    if (assetType === "character_stand") img.className = "is-stand";
    const pill = cardThumb.querySelector(".aw-ref-pill");
    cardThumb.innerHTML = "";
    cardThumb.appendChild(img);
    if (pill) cardThumb.appendChild(pill);
  }

  function setupViewportHydration(items) {
    disconnectObserver();
    if (!isBridgeLive() || store.state.activeModule !== "assets" || store.state.assetSubView === "characters") return;
    const targets = (items || []).filter(
      (it) => it && it.assetId && !it.relPath && ["background", "cg", "character_stand"].includes(it.assetType) && !thumbCache.has(it.assetId)
    );
    if (targets.length === 0) return;

    const gen = ++thumbQueueGen;
    const byId = new Map(targets.map((it) => [it.assetId, it]));
    const inflight = new Set();
    let batchQueue = [];
    let flushScheduled = false;
    let pumping = false;

    async function pumpQueue() {
      if (pumping) return;
      pumping = true;
      try {
        while (batchQueue.length > 0 && gen === thumbQueueGen && isBridgeLive() && store.state.activeModule === "assets") {
          const chunkIds = [];
          while (batchQueue.length > 0 && chunkIds.length < 12) {
            const cid = batchQueue.shift();
            if (!thumbCache.has(cid) && !inflight.has(cid)) {
              inflight.add(cid);
              chunkIds.push(cid);
            }
          }
          if (chunkIds.length === 0) continue;
          try {
            const res = await actions.thumbsBatch?.(chunkIds, { maxW: 240, maxH: 135 });
            if (gen !== thumbQueueGen) return;
            const map = res?.items || {};
            for (const cid of chunkIds) {
              inflight.delete(cid);
              const hit = map[cid];
              const srcUrl = hit?.dataUrl || hit?.url || "";
              if (hit?.ok && srcUrl) {
                thumbCache.set(cid, srcUrl);
                paintThumbInPlace(cid, srcUrl, byId.get(cid)?.assetType);
              }
            }
          } catch {
            for (const cid of chunkIds) inflight.delete(cid);
          }
        }
      } finally {
        pumping = false;
      }
    }

    function enqueueIds(ids) {
      let added = false;
      for (const id of ids) {
        if (!thumbCache.has(id) && !inflight.has(id) && !batchQueue.includes(id)) {
          batchQueue.push(id);
          added = true;
        }
      }
      if (!added) return;
      if (!flushScheduled) {
        flushScheduled = true;
        requestAnimationFrame(() => {
          flushScheduled = false;
          pumpQueue();
        });
      }
    }

    const wrap = rootEl.querySelector(".aw-grid-wrap");
    if (typeof IntersectionObserver !== "undefined" && wrap) {
      ioObserver = new IntersectionObserver(
        (entries) => {
          if (gen !== thumbQueueGen) return;
          const visible = [];
          for (const en of entries) {
            if (en.isIntersecting) {
              const aid = en.target?.dataset?.awItem;
              if (aid && byId.has(aid)) {
                visible.push(aid);
                ioObserver.unobserve(en.target);
              }
            }
          }
          if (visible.length > 0) enqueueIds(visible);
        },
        { root: wrap, rootMargin: "160px 0px", threshold: 0.01 }
      );
      rootEl.querySelectorAll("[data-aw-item]").forEach((card) => {
        if (byId.has(card.dataset.awItem)) ioObserver.observe(card);
      });
      // Immediately prioritize first viewport + quietly backfill remaining page items
      enqueueIds(targets.slice(0, 12).map((t) => t.assetId));
      setTimeout(() => {
        if (gen !== thumbQueueGen) return;
        enqueueIds(targets.map((t) => t.assetId));
      }, 250);
    } else {
      enqueueIds(targets.map((t) => t.assetId));
    }
  }

  function getCustomCharById(cid) {
    return (store.state.customCharacters || []).find((c) => c.id === cid)
      || (store.state.customAssets?.characters || []).find((c) => c.id === cid)
      || null;
  }

  function autoPreviewActiveCharacter() {
    const st = store.state;
    const customMeta = getCustomCharById(activeCharId);
    const sc = st.story?.characters?.[activeCharId];
    if (customMeta || sc?.source === "custom") return;
    if (!isBridgeLive()) return;
    const entry = (st.catalog?.items || []).find((it) => it.assetType === "character_stand" && it.characterId === activeCharId);
    if (!entry) return;
    const offMeta = (st.officialCharacters || []).find((c) => c.characterId === activeCharId);
    const standSpec = sc?.stand || offMeta?.standSpec;
    const key = `${activeCharId}|${selCostume}|${selFace}`;
    if (key === lastAutoCharKey && previewState.url) return;
    lastAutoCharKey = key;
    requestImgPreview(entry, { costume: selCostume, face: selFace, standSpec }, true);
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

  function getCanonicalItems() {
    const st = store.state;
    const f = st.assetFilter;
    const isCustom = f.type === "__custom__";
    const isRecent = f.type === "__recent__";
    const unlocked = isBridgeUnlocked();

    if (isCustom) {
      let list = [...(st.customAssets?.items || [])];
      if (customCatFilter && customCatFilter !== "all") {
        list = list.filter((it) => it.category === customCatFilter);
      }
      if (f.q && f.q.trim()) {
        const ql = f.q.trim().toLowerCase();
        list = list.filter((it) =>
          String(it.relPath || "").toLowerCase().includes(ql) ||
          String(it.displayName || "").toLowerCase().includes(ql) ||
          String(it.category || "").toLowerCase().includes(ql)
        );
      }
      list.sort((a, b) => String(a.relPath || "").localeCompare(String(b.relPath || "")));
      return list;
    }
    if (isRecent) {
      return [...(st.recent?.assets || [])];
    }
    if (refFilter !== "all") {
      let list = (st.catalog?.items || []).map((it) => (unlocked ? { ...it, officialVerified: true, previewable: true } : it));
      if (f.type && !f.type.startsWith("__")) list = list.filter((it) => it.assetType === f.type);
      if (f.status) list = list.filter((it) => it.verificationStatus === f.status);
      if (f.q && f.q.trim()) {
        const ql = f.q.trim().toLowerCase();
        list = list.filter((it) =>
          String(it.storagePath || "").toLowerCase().includes(ql) ||
          String(it.characterName || "").toLowerCase().includes(ql) ||
          String(it.assetId || "").toLowerCase().includes(ql)
        );
      }
      list.sort((a, b) => String(a.assetId || "").localeCompare(String(b.assetId || "")));
      if (!f.status) {
        const svCat = SUBVIEW_CUSTOM_CAT[st.assetSubView];
        const customAll = (st.customAssets?.items || []).filter((it) => {
          if (st.assetSubView === "overview") return true;
          if (svCat) return it.category === svCat;
          return false;
        }).filter((it) => {
          if (!f.q || !f.q.trim()) return true;
          const ql = f.q.trim().toLowerCase();
          return String(it.relPath || "").toLowerCase().includes(ql) || String(it.displayName || "").toLowerCase().includes(ql);
        });
        customAll.sort((a, b) => String(a.relPath || "").localeCompare(String(b.relPath || "")));
        return [...customAll, ...list];
      }
      return list;
    }
    const baseItems = [...(st.assetQueryResult?.items || [])];
    if (!f.status && (f.page || 1) === 1 && (st.assetSubView === "overview" || SUBVIEW_CUSTOM_CAT[st.assetSubView])) {
      const svCat = SUBVIEW_CUSTOM_CAT[st.assetSubView];
      const customMatches = (st.customAssets?.items || []).filter((it) => {
        if (st.assetSubView === "overview") return true;
        return it.category === svCat;
      }).filter((it) => {
        if (!f.q || !f.q.trim()) return true;
        const ql = f.q.trim().toLowerCase();
        return String(it.relPath || "").toLowerCase().includes(ql) || String(it.displayName || "").toLowerCase().includes(ql);
      });
      customMatches.sort((a, b) => String(a.relPath || "").localeCompare(String(b.relPath || "")));
      return [...customMatches, ...baseItems];
    }
    return baseItems;
  }

  async function requestImgPreview(asset, opts = {}, isCharViewTarget = false) {
    if (!asset) return;
    const reqGen = ++previewReqGen;
    const aid = asset.assetId || asset.relPath;
    const cachedThumb = !isCharViewTarget && !asset.relPath ? (thumbCache.get(aid) || "") : "";
    previewState = {
      ...previewState,
      assetId: aid,
      loading: true,
      url: cachedThumb,
      error: "",
    };
    if (isCharViewTarget) render();
    else renderInspectorOnly();

    if (asset.source === "custom" || asset.relPath) {
      previewState = {
        ...previewState,
        loading: false,
        url: `/api/assets/custom/file?path=${encodeURIComponent(asset.relPath || asset.storagePath)}`,
        width: asset.width || 0,
        height: asset.height || 0,
        error: "",
      };
      if (isCharViewTarget) render();
      else renderInspectorOnly();
      return;
    }
    try {
      const useOfficial = Boolean(asset.officialVerified || isBridgeUnlocked());
      const res = await actions.imagePreview(aid, opts, useOfficial);
      if (reqGen !== previewReqGen) return;
      if (res?.ok && res.url && asset.assetType !== "character_stand" && !opts?.maxW) {
        if (!thumbCache.has(aid)) thumbCache.set(aid, res.url);
      }
      previewState = {
        ...previewState,
        loading: false,
        url: res.url || cachedThumb,
        width: res.width || 0,
        height: res.height || 0,
        hasAlpha: Boolean(res.hasAlpha),
        error: res.ok ? "" : (res.reason || "预览失败"),
      };
    } catch (err) {
      if (reqGen !== previewReqGen) return;
      previewState = { ...previewState, loading: false, url: cachedThumb, error: err.message };
    }
    if (isCharViewTarget) render();
    else renderInspectorOnly();
  }

  async function playAudio(asset) {
    audioStatus = { state: "loading", assetId: asset.assetId, msg: "正在请求试听..." };
    renderInspectorOnly();
    try {
      const useOfficial = Boolean(asset.officialVerified || isBridgeUnlocked());
      const res = await actions.audioPreview("play", { assetId: asset.assetId, volume: 75, officialVerified: useOfficial });
      audioStatus = { state: res.ok ? "playing" : "error", assetId: asset.assetId, msg: res.ok ? "KiriKiriZ 播放中" : (res.reason || "播放失败") };
    } catch (err) {
      audioStatus = { state: "error", assetId: asset.assetId, msg: err.message };
    }
    renderInspectorOnly();
  }

  async function stopAudio() {
    try { await actions.audioPreview("stop", {}); } catch {}
    audioStatus = { state: "idle", assetId: "", msg: "已停止" };
    renderInspectorOnly();
  }

  async function openCustomImportModal(presetCategory = "auto") {
    if (!customSpec) {
      try { customSpec = await actions.getCustomAssetSpec?.(); } catch {}
    }
    const cats = customSpec?.categories || {
      backgrounds: { id: "backgrounds", label: "背景", recommended: "1920×1080 PNG/JPG" },
      characters: { id: "characters", label: "角色立绘", recommended: "透明底 PNG (RGBA)" },
      cg: { id: "cg", label: "事件 CG", recommended: "1920×1080 PNG/JPG" },
      bgm: { id: "bgm", label: "BGM 音乐", recommended: "48kHz Ogg Vorbis/Opus" },
      se: { id: "se", label: "SE 音效", recommended: "44.1/48kHz OGG/WAV" },
      voice: { id: "voice", label: "角色语音", recommended: "48kHz OGG/WAV" },
      ui: { id: "ui", label: "UI 素材", recommended: "透明底 PNG (RGBA)" },
    };

    const backdrop = document.getElementById("modal-backdrop");
    const dialog = document.getElementById("modal-dialog");
    if (!backdrop || !dialog) return;

    const staged = []; // { file, targetName, category, previewUrl, charId, dress, expression }
    let selectedCat = presetCategory || "auto";
    let conflictPolicy = "rename";
    let autoConvert = true;
    let importing = false;
    const existingCustomChars = store.state.customCharacters || [];

    function close() {
      for (const s of staged) {
        if (s.previewUrl) {
          try { URL.revokeObjectURL(s.previewUrl); } catch {}
        }
      }
      dialog.classList.remove("aw-modal-wide");
      backdrop.classList.add("hidden");
      dialog.innerHTML = "";
    }

    function addFiles(fileList) {
      for (const file of Array.from(fileList || [])) {
        const compat = inferClientCompat(file, autoConvert);
        const autoCat = compat.kind === "audio" ? "bgm" : "backgrounds";
        const cat = selectedCat === "auto" ? autoCat : selectedCat;
        const previewUrl = (compat.kind === "image" && file.type.startsWith("image/")) ? URL.createObjectURL(file) : "";
        const stem = sanitizeCharIdClient(file.name.replace(/\.[^.]+$/, "")) || "custom_char";
        staged.push({ file, targetName: file.name, category: cat, previewUrl, charId: stem, dress: "default", expression: "normal" });
      }
      draw();
    }

    function draw(progressPct = 0, resultSummary = "") {
      const catRec = selectedCat !== "auto" && cats[selectedCat] ? cats[selectedCat].recommended : "图片 PNG/JPG（支持自动转 WebP→PNG），音频 OGG/OPUS/WAV";
      const validCount = staged.filter((s) => inferClientCompat(s.file, autoConvert).ok).length;
      dialog.classList.add("aw-modal-wide");
      dialog.innerHTML = `
        <h3 class="modal-title">导入自定义素材</h3>
        <div class="form-row-2" style="margin-bottom:8px;">
          <div class="form-row">
            <label>目标分类</label>
            <select id="imp-cat">
              <option value="auto" ${selectedCat === "auto" ? "selected" : ""}>自动识别（图片→背景 / 音频→BGM）</option>
              ${Object.values(cats).map((c) => `<option value="${esc(c.id)}" ${selectedCat === c.id ? "selected" : ""}>${esc(c.label)} (${esc(c.id)})</option>`).join("")}
            </select>
          </div>
          <div class="form-row">
            <label>同名冲突策略</label>
            <select id="imp-conflict">
              <option value="rename" ${conflictPolicy === "rename" ? "selected" : ""}>自动重命名 (_1, _2...)</option>
              <option value="overwrite" ${conflictPolicy === "overwrite" ? "selected" : ""}>覆盖同名文件</option>
              <option value="reject" ${conflictPolicy === "reject" ? "selected" : ""}>跳过并报错</option>
            </select>
          </div>
        </div>
        <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:8px;font-size:11.5px;color:var(--text-muted);">
          <label class="form-check" style="margin:0;"><input id="imp-autoconv" type="checkbox" ${autoConvert ? "checked" : ""} /> 将 WebP 自动转换为 PNG (RGBA)</label>
          <span>推荐规格：${esc(catRec)}</span>
        </div>

        <div id="imp-dropzone" class="aw-dropzone">
          <div style="font-size:14px;font-weight:600;margin-bottom:4px;">拖拽素材文件到此处，或点击选择</div>
          <div style="font-size:11px;color:var(--text-dim);">保存位置：<code>SenrenBankaCustomMod/assets/custom/&lt;分类&gt;/</code>（单文件 ≤ 20MB）</div>
          <input id="imp-file-input" type="file" multiple accept=".png,.jpg,.jpeg,.webp,.ogg,.opus,.wav" style="display:none;" />
        </div>

        ${staged.length > 0 ? `
          <div class="aw-import-list">
            ${staged.map((s, idx) => {
              const compat = inferClientCompat(s.file, autoConvert);
              return `
                <div class="aw-import-row" data-imp-idx="${idx}">
                  <div class="aw-import-thumb">
                    ${s.previewUrl ? `<img src="${esc(s.previewUrl)}" alt="" />` : (compat.kind === "audio" ? "🎵" : "⚠")}
                  </div>
                  <div style="min-width:0;display:flex;flex-direction:column;gap:3px;">
                    <input type="text" data-imp-name="${idx}" value="${esc(s.targetName)}" style="font-size:11.5px;padding:3px 6px;" />
                    <div style="display:flex;align-items:center;gap:6px;font-size:10.5px;color:var(--text-dim);">
                      <select data-imp-rcat="${idx}" style="font-size:10.5px;padding:1px 4px;">
                        ${Object.values(cats).map((c) => `<option value="${esc(c.id)}" ${s.category === c.id ? "selected" : ""}>${esc(c.label)}</option>`).join("")}
                      </select>
                      <span>${fmtBytes(s.file.size)}</span>
                    </div>
                    ${s.category === "characters" ? `
                      <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:4px;margin-top:2px;">
                        <input type="text" list="imp-char-list" data-imp-cid="${idx}" value="${esc(s.charId || "")}" placeholder="角色 ID" style="font-size:10.5px;padding:2px 5px;" />
                        <input type="text" data-imp-dress="${idx}" value="${esc(s.dress || "default")}" placeholder="服装" style="font-size:10.5px;padding:2px 5px;" />
                        <input type="text" data-imp-expr="${idx}" value="${esc(s.expression || "normal")}" placeholder="表情/拆分" style="font-size:10.5px;padding:2px 5px;" />
                      </div>
                    ` : ""}
                  </div>
                  <span class="badge badge-${compat.cls}" style="font-size:10px;">${esc(compat.badge)}</span>
                  <button class="lg-icon-btn" data-imp-rm="${idx}" title="移除">×</button>
                </div>
              `;
            }).join("")}
          </div>
        ` : `<div style="font-size:11.5px;color:var(--text-dim);text-align:center;padding:8px 0;">暂未选择文件</div>`}

        ${staged.some((s) => s.category === "characters") ? `<datalist id="imp-char-list">${existingCustomChars.map((c) => `<option value="${esc(c.id)}">${esc(c.name)}</option>`).join("")}</datalist>` : ""}
        ${importing ? `<div class="aw-progress-bar"><div style="width:${progressPct}%;"></div></div>` : ""}
        ${resultSummary ? `<div style="font-size:11.5px;color:var(--text-muted);margin:6px 0;white-space:pre-line;">${esc(resultSummary)}</div>` : ""}

        <div class="modal-footer">
          <button id="imp-cancel" class="btn" ${importing ? "disabled" : ""}>关闭</button>
          <button id="imp-submit" class="btn btn-primary" ${(importing || validCount === 0) ? "disabled" : ""}>
            ${importing ? "导入中..." : `开始导入 (${validCount} 项)`}
          </button>
        </div>
      `;

      const drop = dialog.querySelector("#imp-dropzone");
      const fileInp = dialog.querySelector("#imp-file-input");
      drop?.addEventListener("click", () => fileInp?.click());
      drop?.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("drag-over"); });
      drop?.addEventListener("dragleave", () => drop.classList.remove("drag-over"));
      drop?.addEventListener("drop", (e) => {
        e.preventDefault();
        drop.classList.remove("drag-over");
        addFiles(e.dataTransfer?.files);
      });
      fileInp?.addEventListener("change", () => {
        addFiles(fileInp.files);
        fileInp.value = "";
      });
      dialog.querySelector("#imp-cat")?.addEventListener("change", (e) => {
        selectedCat = e.target.value;
        if (selectedCat !== "auto") {
          for (const s of staged) s.category = selectedCat;
        }
        draw();
      });
      dialog.querySelector("#imp-conflict")?.addEventListener("change", (e) => { conflictPolicy = e.target.value; });
      dialog.querySelector("#imp-autoconv")?.addEventListener("change", (e) => { autoConvert = e.target.checked; draw(); });
      dialog.querySelectorAll("[data-imp-name]").forEach((inp) => {
        inp.addEventListener("input", () => { staged[Number(inp.dataset.impName)].targetName = inp.value; });
      });
      dialog.querySelectorAll("[data-imp-rcat]").forEach((sel) => {
        sel.addEventListener("change", () => {
          staged[Number(sel.dataset.impRcat)].category = sel.value;
          draw();
        });
      });
      dialog.querySelectorAll("[data-imp-cid]").forEach((inp) => {
        inp.addEventListener("input", () => { staged[Number(inp.dataset.impCid)].charId = inp.value.trim(); });
      });
      dialog.querySelectorAll("[data-imp-dress]").forEach((inp) => {
        inp.addEventListener("input", () => { staged[Number(inp.dataset.impDress)].dress = inp.value.trim() || "default"; });
      });
      dialog.querySelectorAll("[data-imp-expr]").forEach((inp) => {
        inp.addEventListener("input", () => { staged[Number(inp.dataset.impExpr)].expression = inp.value.trim() || "normal"; });
      });
      dialog.querySelectorAll("[data-imp-rm]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const i = Number(btn.dataset.impRm);
          const rm = staged.splice(i, 1)[0];
          if (rm?.previewUrl) {
            try { URL.revokeObjectURL(rm.previewUrl); } catch {}
          }
          draw();
        });
      });
      dialog.querySelector("#imp-cancel")?.addEventListener("click", close);
      dialog.querySelector("#imp-submit")?.addEventListener("click", async () => {
        const targets = staged.filter((s) => inferClientCompat(s.file, autoConvert).ok);
        if (targets.length === 0) return;
        importing = true;
        draw(15);
        try {
          const payloadFiles = [];
          for (let i = 0; i < targets.length; i++) {
            const s = targets[i];
            const b64 = await readFileAsBase64(s.file);
            payloadFiles.push({
              filename: s.targetName || s.file.name,
              category: s.category,
              contentBase64: b64,
              ...(s.category === "characters" ? {
                charId: s.charId || "",
                dress: s.dress || "default",
                expression: s.expression || "normal",
              } : {}),
            });
            draw(15 + Math.round(((i + 1) / targets.length) * 55));
          }
          const res = await actions.importCustomAssets?.({
            category: selectedCat,
            conflictPolicy,
            autoConvert,
            files: payloadFiles,
          });
          importing = false;
          const okN = res?.imported?.length || 0;
          const errN = res?.errors?.length || 0;
          if (okN > 0) {
            await actions.refreshCustomAssets?.();
            // Auto-register any newly imported characters directly into current story.characters
            for (const item of (res?.imported || [])) {
              if (item.category === "characters" && item.registeredCharacter && store.state.story) {
                actions.syncCharToStory?.(item.registeredCharacter);
              }
            }
            actions.toast(`成功导入 ${okN} 项自定义素材${errN > 0 ? `（${errN} 项失败）` : ""}`, errN > 0 ? "warn" : "ok");
            const firstCat = res?.imported?.[0]?.category;
            if (firstCat === "characters") {
              activeCharId = res.imported[0].characterId || activeCharId;
              store.state.assetSubView = "characters";
            } else if (store.state.assetSubView !== "custom") {
              store.state.assetSubView = "custom";
            }
            syncTypeFilter();
            render({ resetScroll: true });
          }
          if (errN === 0 && okN > 0) {
            close();
            return;
          }
          const errLines = (res?.errors || []).map((er) => `✗ ${er.filename}: ${er.error}`).join("\n");
          draw(100, `已导入 ${okN} 项，失败 ${errN} 项。\n${errLines}`);
        } catch (err) {
          importing = false;
          draw(0, `导入失败：${err.message}`);
          actions.toast(`导入失败：${err.message}`, "error");
        }
      });
    }

    backdrop.classList.remove("hidden");
    draw();
  }

  function renderSidebar() {
    const st = store.state;
    const sv = st.assetSubView || "overview";
    const cats = st.catalog?.countsByType || {};
    const customCatCnt = st.customAssets?.countsByCategory || {};
    const customCharCnt = (st.customCharacters || st.customAssets?.characters || []).length;
    const favCnt = st.favorites?.count ?? st.favorites?.assetIds?.length ?? 0;
    const bridgeOn = isBridgeLive();
    const unlocked = isBridgeUnlocked();

    const items1 = [
      { id: "characters", label: "角色", icon: "🧍", cnt: (cats.character_stand || 0) + customCharCnt },
      { id: "scenes", label: "场景 / 背景", icon: "🖼", cnt: (cats.background || 0) + (customCatCnt.backgrounds || 0) },
      { id: "cg", label: "事件 CG", icon: "🎨", cnt: (cats.cg || 0) + (customCatCnt.cg || 0) },
      { id: "bgm", label: "BGM 音乐", icon: "🎵", cnt: (cats.bgm || 0) + (customCatCnt.bgm || 0) },
      { id: "se", label: "SE 音效", icon: "🔊", cnt: (cats.se || 0) + (customCatCnt.se || 0) },
      { id: "voice", label: "语音样本", icon: "🎤", cnt: (cats.voice || 0) + (customCatCnt.voice || 0) },
    ];
    const items2 = [
      { id: "overview", label: "资源总览", icon: "🗂", cnt: (st.catalog?.total || 0) + (st.customAssets?.total || 0) },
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
        <button id="aw-open-importer" class="btn btn-sm btn-primary" style="width:100%;margin-top:6px;">+ 导入自定义素材</button>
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
    const customChars = st.customCharacters || st.customAssets?.characters || [];
    const customCharImages = (st.customAssets?.items || []).filter((it) => it.category === "characters" && it.kind === "image");
    const storyChars = st.story?.characters || {};
    const detail = st.selectedCharacterDetail;

    const allCharIds = Array.from(new Set([
      ...Object.keys(storyChars),
      ...customChars.map((c) => c.id),
      ...officialChars.map((c) => c.characterId),
      ...origChars.map((c) => c.characterId || c.id),
    ]));
    if (!activeCharId && allCharIds.length > 0) activeCharId = allCharIds[0];

    const sc = storyChars[activeCharId];
    const customMeta = customChars.find((c) => c.id === activeCharId) || null;
    const offMeta = officialChars.find((c) => c.characterId === activeCharId);
    const origMeta = origChars.find((c) => (c.characterId || c.id) === activeCharId);
    const isCustomChar = Boolean(customMeta || sc?.source === "custom");
    const displayName = sc?.name || customMeta?.name || offMeta?.characterName || origMeta?.characterName || activeCharId;

    // Merged costume->expression->image map for custom characters
    const customDressesMap = {};
    if (isCustomChar) {
      for (const srcObj of [customMeta?.dresses, sc?.dresses]) {
        if (srcObj && typeof srcObj === "object") {
          for (const [dk, emap] of Object.entries(srcObj)) {
            if (!customDressesMap[dk]) customDressesMap[dk] = {};
            if (emap && typeof emap === "object") Object.assign(customDressesMap[dk], emap);
          }
        }
      }
      if (Object.keys(customDressesMap).length === 0) {
        const fallbackImg = sc?.image || customMeta?.image || "";
        customDressesMap.default = fallbackImg ? { normal: fallbackImg } : {};
      }
    }

    const dresses = isCustomChar
      ? Object.keys(customDressesMap)
      : offMeta?.dresses?.length
        ? offMeta.dresses
        : detail?.costumes?.length
          ? detail.costumes.map((d) => (typeof d === "string" ? d : (d.costume || d.name || d.key || "")))
          : Object.values(sc?.stand?.dresses || {});
    const uniqDresses = Array.from(new Set(dresses.filter(Boolean)));
    if ((!selCostume || !uniqDresses.includes(selCostume)) && uniqDresses.length > 0) {
      const prefDress = isCustomChar
        ? (sc?.defaultDress || customMeta?.defaultDress || "default")
        : (sc?.stand?.defaultDress || offMeta?.standSpec?.defaultDress || "");
      selCostume = (prefDress && uniqDresses.includes(prefDress)) ? prefDress : uniqDresses[0];
    }

    const faces = isCustomChar
      ? Object.keys(customDressesMap[selCostume] || {})
      : offMeta?.faces?.length
        ? offMeta.faces
        : detail?.costumes?.length
          ? Array.from(new Set(
              detail.costumes.flatMap((d) => (Array.isArray(d.expressions) ? d.expressions.map((e) => (typeof e === "string" ? e : (e.expression || e.name || ""))) : []))
                .filter(Boolean)
            ))
          : Object.entries(sc?.stand?.expressions || {}).map(([k, v]) => v || k);

    if ((!selFace || (faces.length > 0 && !faces.includes(selFace))) && faces.length > 0) {
      const prefFace = isCustomChar
        ? (sc?.defaultExpression || customMeta?.defaultExpression || "normal")
        : (sc?.stand?.defaultFace || offMeta?.standSpec?.defaultFace || "");
      selFace = (prefFace && faces.includes(prefFace)) ? prefFace : faces[0];
    }

    const boundCustomImg = isCustomChar
      ? (customDressesMap[selCostume]?.[selFace] || customDressesMap[selCostume]?.normal || customMeta?.image || sc?.image || "")
      : "";
    const metaPos = sc?.defaultPos || customMeta?.defaultPos || "center";
    const metaScale = sc?.defaultScale ?? customMeta?.defaultScale ?? 1;
    const metaZ = sc?.defaultZ ?? customMeta?.defaultZ ?? 20;
    const metaOffsetY = sc?.offsetY ?? customMeta?.offsetY ?? "";

    return `
      <div class="cm-shell">
        <div class="cm-list">
          <div style="display:flex;justify-content:space-between;align-items:center;padding:4px 4px 8px;gap:4px;">
            <strong style="font-size:12px;">角色列表 (${allCharIds.length})</strong>
            <button id="cm-toggle-new-char" class="btn btn-xs btn-primary" title="新建自定义角色">+ 新建</button>
          </div>
          ${showNewCustomCharForm ? `
            <div class="prop-group" style="padding:7px;margin-bottom:8px;">
              <div class="form-row"><label>角色 ID</label><input id="cm-new-id" type="text" placeholder="alice" /></div>
              <div class="form-row"><label>显示名</label><input id="cm-new-name" type="text" placeholder="爱丽丝" /></div>
              <div class="form-row">
                <label>默认立绘 (可选)</label>
                <select id="cm-new-img">
                  <option value="">(暂不绑定)</option>
                  ${customCharImages.map((im) => `<option value="${esc(im.relPath)}">${esc(im.relPath)}</option>`).join("")}
                </select>
              </div>
              <div style="display:flex;gap:4px;">
                <button id="cm-new-create" class="btn btn-xs btn-primary" style="flex:1;">创建</button>
                <button id="cm-new-cancel" class="btn btn-xs">取消</button>
              </div>
            </div>
          ` : ""}
          ${allCharIds.map((cid) => {
            const inStory = Boolean(storyChars[cid]);
            const cc = customChars.find((c) => c.id === cid);
            const nm = storyChars[cid]?.name || cc?.name || officialChars.find((c) => c.characterId === cid)?.characterName || origChars.find((c) => (c.characterId || c.id) === cid)?.characterName || cid;
            const cnt = usageMap.get(`char:${cid}`)?.count || 0;
            const tag = cc || storyChars[cid]?.source === "custom" ? "自定义" : (inStory ? `引用 ${cnt}` : "原版");
            return `
              <div class="cm-row ${cid === activeCharId ? "active" : ""}" data-cm-cid="${esc(cid)}">
                <div class="cm-avatar" style="background:${charColor(cid)};">${esc(nm.slice(0, 1))}</div>
                <div style="flex:1;min-width:0;">
                  <div style="font-size:12px;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${esc(nm)}</div>
                  <div style="font-size:10px;color:var(--text-dim);">${esc(inStory ? `已入剧本 · ${tag}` : tag)}</div>
                </div>
              </div>
            `;
          }).join("")}
        </div>
        <div class="cm-center">
          <div style="display:flex;align-items:center;gap:12px;margin-bottom:14px;">
            <div class="cm-avatar" style="width:46px;height:46px;font-size:20px;background:${charColor(activeCharId)};">${esc(displayName.slice(0, 1))}</div>
            <div>
              <h2 style="margin:0;font-size:18px;">${esc(displayName)} ${isCustomChar ? `<span class="badge badge-ok" style="font-size:10px;vertical-align:middle;">自定义角色</span>` : ""}</h2>
              <div style="font-size:11.5px;color:var(--text-muted);font-family:var(--font-mono);">charId: ${esc(activeCharId)} ${sc ? "· 已注册到当前剧本" : "· 未注册到当前剧本"}</div>
            </div>
            ${!sc ? `<button id="cm-add-to-story" class="btn btn-sm btn-primary" style="margin-left:auto;">+ 导入到当前剧本</button>` : ""}
          </div>

          <div class="prop-group">
            <div class="prop-group-title">服装方案 (${uniqDresses.length})</div>
            <div class="lg-pill-grid">
              ${uniqDresses.map((dn) => `
                <span style="display:inline-flex;align-items:center;gap:2px;">
                  <button class="lg-expr-pill ${selCostume === dn ? "active" : ""}" data-cm-dress="${esc(dn)}">${esc(dn)}</button>
                  ${isCustomChar && uniqDresses.length > 1 ? `<button class="lg-icon-btn" data-cm-del-dress="${esc(dn)}" title="删除服装" style="width:18px;height:18px;font-size:10px;">×</button>` : ""}
                </span>
              `).join("") || '<span style="font-size:11.5px;color:var(--text-dim);">无服装元数据</span>'}
            </div>
            ${isCustomChar ? `
              <div style="display:flex;gap:6px;margin-top:6px;">
                <input id="cm-add-dress-name" type="text" placeholder="新服装名（如 casual / uniform）" style="flex:1;font-size:11.5px;" />
                <button id="cm-add-dress-btn" class="btn btn-sm">+ 添加服装</button>
              </div>
            ` : ""}
          </div>

          <div class="prop-group">
            <div class="prop-group-title">表情 / 差分拆分（当前服装：${esc(selCostume || "default")} · ${faces.length}）</div>
            <div class="lg-pill-grid">
              ${faces.map((fn) => `
                <span style="display:inline-flex;align-items:center;gap:2px;">
                  <button class="lg-expr-pill ${selFace === fn ? "active" : ""}" data-cm-face="${esc(fn)}">${esc(fn)}</button>
                  ${isCustomChar ? `<button class="lg-icon-btn" data-cm-del-face="${esc(fn)}" title="删除拆分" style="width:18px;height:18px;font-size:10px;">×</button>` : ""}
                </span>
              `).join("") || '<span style="font-size:11.5px;color:var(--text-dim);">无表情元数据</span>'}
            </div>
            ${isCustomChar ? `
              <div style="font-size:11px;color:var(--text-dim);margin:4px 0 8px;font-family:var(--font-mono);">
                当前绑定：${esc(boundCustomImg || "(未绑定图片)")}
              </div>
              <div style="display:grid;grid-template-columns:120px minmax(0,1fr) auto;gap:6px;align-items:center;">
                <input id="cm-add-face-name" type="text" placeholder="拆分名 (smile)" style="font-size:11.5px;min-width:0;" />
                <select id="cm-add-face-img" style="font-size:11.5px;min-width:0;width:100%;">
                  ${customCharImages.map((im) => `<option value="${esc(im.relPath)}" ${im.relPath === boundCustomImg ? "selected" : ""}>${esc(im.relPath)}</option>`).join("") || '<option value="">请先导入立绘图片</option>'}
                </select>
                <button id="cm-add-face-btn" class="btn btn-sm" style="white-space:nowrap;">+ 添加/绑定</button>
              </div>
              <div style="margin-top:8px;display:flex;align-items:center;gap:8px;">
                <button id="cm-upload-split-btn" class="btn btn-xs btn-primary">+ 上传新立绘并绑定到当前服装</button>
                <input id="cm-upload-split-file" type="file" accept=".png,.jpg,.jpeg,.webp" style="display:none;" />
                <span style="font-size:10.5px;color:var(--text-dim);">自动归入 <code>characters/</code> 并同步到剧本</span>
              </div>
            ` : ""}
          </div>

          ${(sc || isCustomChar) ? `
            <div class="prop-group">
              <div class="prop-group-title">舞台默认属性（${isCustomChar ? "同步写入自定义角色库 + story.json" : `写入 story.json · characters.${esc(activeCharId)}`}）</div>
              <div class="form-row-2">
                <div class="form-row"><label>显示名</label><input id="cm-inp-name" type="text" value="${esc(displayName)}" /></div>
                <div class="form-row">
                  <label>默认站位</label>
                  <select id="cm-inp-pos">
                    <option value="left" ${metaPos === "left" ? "selected" : ""}>left</option>
                    <option value="center" ${metaPos === "center" ? "selected" : ""}>center</option>
                    <option value="right" ${metaPos === "right" ? "selected" : ""}>right</option>
                  </select>
                </div>
              </div>
              <div class="form-row">
                <label>默认缩放（1.0 = 舞台标准高度 86%）</label>
                <div class="pp-slider-row">
                  <input id="cm-inp-scale-range" type="range" min="0.2" max="2.0" step="0.05" value="${esc(Math.max(0.2, Math.min(2.0, clampScale(metaScale, 1))))}" />
                  <input id="cm-inp-scale" type="number" min="0.1" max="3.0" step="0.05" value="${esc(clampScale(metaScale, 1))}" />
                  <span id="cm-inp-scale-pct" class="pp-slider-pct">${Math.round(clampScale(metaScale, 1) * 100)}%</span>
                </div>
              </div>
              <div class="form-row-2">
                <div class="form-row"><label>默认 Z 层级</label><input id="cm-inp-z" type="number" value="${esc(metaZ)}" /></div>
                ${isCustomChar ? `<div class="form-row"><label>垂直偏移 offsetY (px)</label><input id="cm-inp-offsety" type="number" value="${esc(metaOffsetY)}" placeholder="24" /></div>` : `<div></div>`}
              </div>
              <button id="cm-save-meta" class="btn btn-sm btn-primary">应用角色属性</button>
            </div>
          ` : ""}
        </div>

        <div class="cm-preview">
          <div style="font-size:12px;font-weight:600;margin-bottom:8px;">原图预览（${isCustomChar ? "自定义立绘" : "KiriKiriZ 桥接"}）</div>
          <div class="aw-preview-box ${previewState.checker ? "checker" : ""}">
            ${isCustomChar
              ? (boundCustomImg
                ? `<img src="/api/assets/custom/file?path=${encodeURIComponent(boundCustomImg)}" alt="${esc(displayName)}" />`
                : `<div style="text-align:center;padding:14px;font-size:11.5px;color:var(--text-dim);">当前拆分尚未绑定图片</div>`)
              : previewState.loading
                ? `<span style="color:var(--text-muted);font-size:12px;">渲染中...</span>`
                : previewState.url
                  ? `<img src="${esc(previewState.url)}" alt="${esc(displayName)}" />`
                  : `<div style="text-align:center;padding:14px;font-size:11.5px;color:var(--text-dim);">${esc(previewState.error || "点击下方按钮渲染当前服装与表情立绘")}</div>`}
          </div>
          ${!isCustomChar ? `<button id="cm-btn-render" class="btn btn-sm btn-primary" style="width:100%;margin-bottom:8px;">渲染立绘预览 (${esc(selCostume || "默认")} / ${esc(selFace || "01")})</button>` : ""}
          <div style="display:flex;gap:6px;flex-wrap:wrap;">
            <button id="cm-btn-insert-show" class="btn btn-sm" style="flex:1;">+ 插入立绘登场块</button>
            <button id="cm-btn-insert-expr" class="btn btn-sm" style="flex:1;">+ 插入切表情块</button>
          </div>
        </div>
      </div>
    `;
  }

  function renderInspectorInner(usageMap) {
    const st = store.state;
    const unlocked = isBridgeUnlocked();
    const selAsset = st.selectedAsset;
    const selUsage = selAsset ? getAssetUsage(usageMap, selAsset) : { count: 0, nodeIndices: [] };
    const statusCounts = st.catalog?.countsByStatus || {};
    const total = st.catalog?.total || 1;
    const verifiedSum = (statusCounts.render_verified || 0) + (statusCounts.load_verified || 0) + (statusCounts.path_verified || 0);
    const selKey = selAsset ? (selAsset.assetId || selAsset.relPath) : "";
    const isCustomItem = Boolean(selAsset && (selAsset.source === "custom" || selAsset.relPath));
    const isCustomAudio = Boolean(isCustomItem && selAsset.kind === "audio");
    const isVisual = Boolean(selAsset && (["background", "cg", "character_stand"].includes(selAsset.assetType) || (isCustomItem && selAsset.kind === "image")));
    const customUrl = isCustomItem ? `/api/assets/custom/file?path=${encodeURIComponent(selAsset.relPath || selAsset.storagePath)}` : "";

    return `
      <div class="lg-drawer-tabs">
        <strong style="font-size:12px;">${selAsset ? "素材详情" : "项目概况"}</strong>
        ${selAsset ? `<button id="aw-clear-sel" class="lg-icon-btn" style="margin-left:auto;">×</button>` : ""}
      </div>
      <div class="lg-drawer-body">
        ${selAsset ? `
          <div style="font-size:12.5px;font-weight:700;word-break:break-all;margin-bottom:4px;">${esc(selAsset.displayName || selAsset.storagePath || selAsset.relPath || selAsset.assetId)}</div>
          ${isCustomItem ? `<div style="font-size:10.5px;color:var(--text-dim);font-family:var(--font-mono);word-break:break-all;margin-bottom:6px;">${esc(selAsset.relPath)}</div>` : ""}
          <div style="display:flex;gap:4px;flex-wrap:wrap;margin-bottom:10px;">
            <span class="badge badge-muted">${esc(isCustomItem ? (CUSTOM_CAT_LABELS[selAsset.category] || selAsset.category || "custom") : (selAsset.assetType || "custom"))}</span>
            ${isCustomItem ? `
              <span class="badge badge-${selAsset.supported ? "ok" : "warn"}">${esc(selAsset.note || "自定义")}</span>
              ${selAsset.width && selAsset.height ? `<span class="badge badge-muted">${selAsset.width}×${selAsset.height}</span>` : ""}
              <span class="badge badge-muted">${fmtBytes(selAsset.sizeBytes)}</span>
            ` : (() => {
              const rawSt = selAsset.verificationStatus || "metadata_only";
              const effSt = (unlocked && rawSt === "metadata_only") ? "official_verified" : rawSt;
              return `<span class="badge badge-${esc(effSt === "official_verified" ? "ok" : effSt)}">${esc(STATUS_LABELS[effSt] || effSt)}</span>`;
            })()}
          </div>
          ${isVisual ? `
            <div class="aw-preview-box ${previewState.checker ? "checker" : ""}">
              ${isCustomItem
                ? `<img src="${esc(customUrl)}" alt="" />`
                : previewState.assetId === selKey && previewState.url
                  ? `<img src="${esc(previewState.url)}" alt="" />`
                  : previewState.loading
                    ? `<span style="color:var(--text-muted);font-size:12px;">渲染中...</span>`
                    : `<div style="padding:12px;font-size:11px;color:var(--text-dim);text-align:center;">${esc(previewState.assetId === selKey && previewState.error ? previewState.error : (isBridgeLive() ? "点击下方按钮加载实机画面" : "桥接未连接，请先在「设置 → 引擎与 MOD」开启或启动游戏"))}</div>`}
            </div>
            ${!isCustomItem ? `<button id="aw-btn-preview-img" class="btn btn-sm btn-primary" style="width:100%;margin-bottom:8px;" ${(!unlocked && selAsset.verificationStatus === "metadata_only") ? "disabled" : ""}>${previewState.loading && previewState.assetId === selKey ? "加载高清图中..." : "请求 KiriKiriZ 实时预览"}</button>` : ""}
          ` : isCustomAudio ? `
            <audio class="aw-audio-player" controls preload="metadata" src="${esc(customUrl)}"></audio>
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
            ${isCustomItem ? (
              pendingDeleteRel === selAsset.relPath
                ? `<div style="display:flex;gap:4px;"><button id="aw-btn-del-confirm" class="btn btn-sm btn-danger" style="flex:1;">确认删除文件</button><button id="aw-btn-del-cancel" class="btn btn-sm">取消</button></div>`
                : `<button id="aw-btn-del" class="btn btn-sm btn-danger">删除自定义素材</button>`
            ) : ""}
          </div>
          ${isCustomItem ? `
            <div class="prop-group">
              <div class="prop-group-title">自定义元信息</div>
              <div class="form-row"><label>显示名称</label><input id="aw-cm-dname" type="text" value="${esc(selAsset.displayName || "")}" /></div>
              <div class="form-row"><label>标签（逗号分隔）</label><input id="aw-cm-tags" type="text" value="${esc((selAsset.tags || []).join(", "))}" /></div>
              <button id="aw-cm-save" class="btn btn-xs btn-primary">保存元信息</button>
            </div>
          ` : ""}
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
    `;
  }

  function bindInspectorEvents() {
    const st = store.state;
    const insp = rootEl.querySelector(".aw-inspector");
    if (!insp) return;
    insp.querySelector("#aw-clear-sel")?.addEventListener("click", () => {
      st.selectedAsset = null;
      pendingDeleteRel = "";
      rootEl.querySelectorAll(".aw-card.selected").forEach((c) => c.classList.remove("selected"));
      renderInspectorOnly();
    });
    insp.querySelector("#aw-btn-preview-img")?.addEventListener("click", () => requestImgPreview(st.selectedAsset));
    insp.querySelector("#aw-btn-play")?.addEventListener("click", () => playAudio(st.selectedAsset));
    insp.querySelector("#aw-btn-stop")?.addEventListener("click", stopAudio);
    insp.querySelector("#aw-btn-bind")?.addEventListener("click", () => {
      if (!st.selectedAsset) return;
      const node = store.getSelectedNode();
      if (node && canBindAssetToNode(st.selectedAsset, node).ok) {
        actions.bindAssetInteractive(st.selectedAsset);
      } else {
        actions.toast("当前选中块类型不兼容该素材，可使用「插入为新剧本块」", "warn");
      }
    });
    insp.querySelector("#aw-btn-create-node")?.addEventListener("click", () => {
      if (!st.selectedAsset) return;
      const res = store.createNodeFromAsset(st.selectedAsset);
      actions.toast(res.message || "已创建节点", res.ok ? "ok" : "error");
      if (res.ok) store.setModule("script");
    });
    insp.querySelector("#aw-btn-copy")?.addEventListener("click", () => {
      if (st.selectedAsset) actions.copyText(st.selectedAsset.storagePath || st.selectedAsset.relPath || "");
    });
    insp.querySelector("#aw-btn-del")?.addEventListener("click", () => {
      pendingDeleteRel = st.selectedAsset?.relPath || "";
      renderInspectorOnly();
    });
    insp.querySelector("#aw-btn-del-cancel")?.addEventListener("click", () => {
      pendingDeleteRel = "";
      renderInspectorOnly();
    });
    insp.querySelector("#aw-btn-del-confirm")?.addEventListener("click", async () => {
      const rel = st.selectedAsset?.relPath;
      if (!rel) return;
      try {
        await actions.deleteCustomAsset?.(rel);
        pendingDeleteRel = "";
        st.selectedAsset = null;
        await actions.refreshCustomAssets?.();
        actions.toast(`已删除自定义素材：${rel}`, "ok");
      } catch (err) {
        actions.toast(`删除失败：${err.message}`, "error");
      }
    });
    insp.querySelector("#aw-cm-save")?.addEventListener("click", async () => {
      const rel = st.selectedAsset?.relPath;
      if (!rel) return;
      const displayName = insp.querySelector("#aw-cm-dname")?.value?.trim() || "";
      const tags = (insp.querySelector("#aw-cm-tags")?.value || "").split(/[,，]/).map((s) => s.trim()).filter(Boolean);
      try {
        await actions.updateCustomAssetMeta?.({ relPath: rel, displayName, tags });
        await actions.refreshCustomAssets?.();
        st.selectedAsset = { ...st.selectedAsset, displayName, tags };
        actions.toast("已更新自定义素材元信息", "ok");
        renderInspectorOnly();
      } catch (err) {
        actions.toast(`保存元信息失败：${err.message}`, "error");
      }
    });
    insp.querySelectorAll("[data-aw-jump]").forEach((el) => {
      el.addEventListener("click", () => {
        store.selectNode(Number(el.dataset.awJump), "focusNode");
        store.setModule("script");
      });
    });
  }

  function renderInspectorOnly() {
    const insp = rootEl.querySelector(".aw-inspector");
    if (!insp) return;
    const bodyScroll = insp.querySelector(".lg-drawer-body")?.scrollTop || 0;
    const usageMap = computeAssetUsageMap(store.state.story);
    insp.innerHTML = renderInspectorInner(usageMap);
    const nextBody = insp.querySelector(".lg-drawer-body");
    if (nextBody) nextBody.scrollTop = bodyScroll;
    bindInspectorEvents();
  }

  function renderOverview(usageMap) {
    const st = store.state;
    const f = st.assetFilter;
    const isCustom = f.type === "__custom__";
    const isRecent = f.type === "__recent__";
    const favSet = new Set(st.favorites?.assetIds || []);
    const unlocked = isBridgeUnlocked();

    let items = getCanonicalItems();
    if (refFilter === "used") items = items.filter((it) => getAssetUsage(usageMap, it).count > 0);
    else if (refFilter === "unused") items = items.filter((it) => getAssetUsage(usageMap, it).count === 0);

    const activePageObj = st.assetQueryResult;
    const showPaging = !isCustom && !isRecent && refFilter === "all" && (activePageObj?.totalPages || 1) > 1;
    const selAsset = st.selectedAsset;

    return `
      <div class="aw-main">
        <div class="aw-filterbar">
          <input id="aw-search" type="text" placeholder="搜索中/日文名、角色、ID 或路径..." value="${esc(f.q)}" />
          ${isCustom ? `
            <div class="aw-cat-pills">
              ${Object.entries(CUSTOM_CAT_LABELS).map(([ck, cl]) => `
                <button class="lg-expr-pill ${customCatFilter === ck ? "active" : ""}" data-custom-cat="${ck}">${esc(cl)}</button>
              `).join("")}
            </div>
            <button id="aw-btn-import-inline" class="btn btn-sm btn-primary">+ 导入素材</button>
          ` : `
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
          `}
          <span style="margin-left:auto;font-size:11px;color:var(--text-dim);">共 ${items.length} 项</span>
        </div>

        <div class="aw-grid-wrap">
          <div class="aw-grid">
            ${items.map((it) => {
              const id = it.assetId || it.relPath;
              const u = getAssetUsage(usageMap, it);
              const isFav = favSet.has(id);
              const isSel = selAsset && (selAsset.assetId || selAsset.relPath) === id;
              const name = it.relPath ? (it.displayName || it.relPath) : (it.storagePath || id);
              const rawStKey = it.verificationStatus || "metadata_only";
              const stKey = (unlocked && rawStKey === "metadata_only") ? "official_verified" : rawStKey;
              const badgeCls = it.relPath ? (it.supported ? "ok" : "warn") : (stKey === "official_verified" ? "ok" : stKey);
              const badgeLabel = it.relPath ? (CUSTOM_CAT_LABELS[it.category] || it.format || "自定义") : (STATUS_LABELS[stKey] || stKey);
              const cachedThumb = it.relPath ? `/api/assets/custom/file?path=${encodeURIComponent(it.relPath)}` : thumbCache.get(id);
              const showThumbImg = cachedThumb && (it.relPath ? it.kind === "image" : ["background", "cg", "character_stand"].includes(it.assetType));
              return `
                <div class="aw-card ${isSel ? "selected" : ""}" data-aw-item="${esc(id)}" draggable="true">
                  <div class="aw-card-thumb">
                    ${showThumbImg ? `<img src="${esc(cachedThumb)}" class="${it.assetType === "character_stand" ? "is-stand" : ""}" decoding="async" alt="" />` : `<span>${it.relPath ? (it.kind === "audio" ? "🎵" : "📦") : (TYPE_ICON[it.assetType] || "📦")}</span>`}
                    <span class="aw-ref-pill ${u.count > 0 ? "used" : "unused"}">${u.count > 0 ? `已引用 ${u.count}` : "未引用"}</span>
                  </div>
                  <div class="aw-card-name" title="${esc(it.storagePath || it.relPath || id)}">${esc(name)}</div>
                  <div class="aw-card-meta">
                    <span class="badge badge-${esc(badgeCls)}" style="font-size:9.5px;padding:0 5px;">${esc(badgeLabel)}</span>
                    ${!it.relPath && it.assetId ? `<button class="lg-sb-btn" data-aw-fav="${esc(it.assetId)}" title="收藏">${isFav ? "★" : "☆"}</button>` : (it.sizeBytes ? `<span>${fmtBytes(it.sizeBytes)}</span>` : "")}
                  </div>
                </div>
              `;
            }).join("") || `<div class="empty-hint" style="grid-column:1/-1;">${isCustom ? "暂无自定义素材，点击「+ 导入素材」开始添加（支持 PNG / JPG / WebP自动转PNG / OGG / OPUS / WAV）" : "没有匹配的素材条目"}</div>`}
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
        ${renderInspectorInner(usageMap)}
      </aside>
    `;
  }

  function render(opts = {}) {
    const resetScroll = Boolean(opts.resetScroll);
    const savedScrolls = resetScroll ? null : {
      grid: rootEl.querySelector(".aw-grid-wrap")?.scrollTop || 0,
      sidebar: rootEl.querySelector(".aw-sidebar")?.scrollTop || 0,
      insp: rootEl.querySelector(".aw-inspector .lg-drawer-body")?.scrollTop || 0,
      cmList: rootEl.querySelector(".cm-list")?.scrollTop || 0,
      cmCenter: rootEl.querySelector(".cm-center")?.scrollTop || 0,
    };

    const st = store.state;
    const usageMap = computeAssetUsageMap(st.story);
    const isCharView = st.assetSubView === "characters";

    rootEl.innerHTML = `
      <div class="aw-shell">
        ${renderSidebar()}
        ${isCharView ? renderCharacterManager(usageMap) : renderOverview(usageMap)}
      </div>
    `;

    if (savedScrolls) {
      const g = rootEl.querySelector(".aw-grid-wrap"); if (g) g.scrollTop = savedScrolls.grid;
      const s = rootEl.querySelector(".aw-sidebar"); if (s) s.scrollTop = savedScrolls.sidebar;
      const ip = rootEl.querySelector(".aw-inspector .lg-drawer-body"); if (ip) ip.scrollTop = savedScrolls.insp;
      const cl = rootEl.querySelector(".cm-list"); if (cl) cl.scrollTop = savedScrolls.cmList;
      const cc = rootEl.querySelector(".cm-center"); if (cc) cc.scrollTop = savedScrolls.cmCenter;
    }

    rootEl.querySelectorAll("[data-asv]").forEach((btn) => {
      btn.addEventListener("click", () => {
        st.assetSubView = btn.dataset.asv;
        st.selectedAsset = null;
        pendingDeleteRel = "";
        previewState = { ...previewState, assetId: "", url: "", error: "", loading: false };
        syncTypeFilter();
        if (st.assetSubView === "characters") {
          lastAutoCharKey = "";
          const isCust = (store.state.customCharacters || []).some((c) => c.id === activeCharId) || store.state.story?.characters?.[activeCharId]?.source === "custom";
          if (!isCust) actions.loadCharacterDetail?.(activeCharId);
          render({ resetScroll: true });
          autoPreviewActiveCharacter();
          return;
        }
        actions.refreshAssets?.();
        render({ resetScroll: true });
      });
    });
    rootEl.querySelector("#aw-open-importer")?.addEventListener("click", () => openCustomImportModal("auto"));
    rootEl.querySelector("#aw-refresh-bridge")?.addEventListener("click", async () => {
      if (store.state.previewBridge?.online) await actions.syncOfficialAssets?.();
      else await actions.ensurePreviewBridge?.();
    });

    if (isCharView) {
      disconnectObserver();
      const saveCustomChar = async (mutator, toastMsg = "已更新自定义角色") => {
        const cur = getCustomCharById(activeCharId) || {
          id: activeCharId,
          name: st.story?.characters?.[activeCharId]?.name || activeCharId,
          source: "custom",
          defaultPos: "center",
          defaultScale: 1,
          defaultZ: 20,
          defaultDress: selCostume || "default",
          defaultExpression: selFace || "normal",
          image: st.story?.characters?.[activeCharId]?.image || "",
          dresses: JSON.parse(JSON.stringify(st.story?.characters?.[activeCharId]?.dresses || { default: {} })),
        };
        const next = JSON.parse(JSON.stringify(cur));
        if (!next.dresses || typeof next.dresses !== "object") next.dresses = {};
        mutator(next);
        try {
          const res = await actions.upsertCustomCharacter?.(next);
          if (res?.character) {
            actions.syncCharToStory?.(res.character);
          }
          actions.toast(toastMsg, "ok");
          render();
        } catch (err) {
          actions.toast(`保存失败：${err.message}`, "error");
        }
      };

      rootEl.querySelector("#cm-toggle-new-char")?.addEventListener("click", () => {
        showNewCustomCharForm = !showNewCustomCharForm;
        render();
      });
      rootEl.querySelector("#cm-new-cancel")?.addEventListener("click", () => {
        showNewCustomCharForm = false;
        render();
      });
      rootEl.querySelector("#cm-new-create")?.addEventListener("click", async () => {
        const cid = sanitizeCharIdClient(rootEl.querySelector("#cm-new-id")?.value || "");
        const cname = rootEl.querySelector("#cm-new-name")?.value?.trim() || cid;
        const img = rootEl.querySelector("#cm-new-img")?.value || "";
        if (!cid) { actions.toast("请输入有效的英文/数字角色 ID", "warn"); return; }
        try {
          const res = await actions.upsertCustomCharacter?.({
            id: cid,
            name: cname,
            source: "custom",
            defaultPos: "center",
            defaultScale: 1,
            defaultZ: 20,
            defaultDress: "default",
            defaultExpression: "normal",
            image: img,
            dresses: { default: img ? { normal: img } : {} },
          });
          if (res?.character) actions.syncCharToStory?.(res.character);
          activeCharId = cid;
          selCostume = "default";
          selFace = "normal";
          showNewCustomCharForm = false;
          actions.toast(`已创建自定义角色 ${cname} (${cid})`, "ok");
          render();
        } catch (err) {
          actions.toast(`创建角色失败：${err.message}`, "error");
        }
      });

      rootEl.querySelectorAll("[data-cm-cid]").forEach((row) => {
        row.addEventListener("click", () => {
          activeCharId = row.dataset.cmCid;
          selCostume = "";
          selFace = "";
          lastAutoCharKey = "";
          previewState = { ...previewState, url: "", error: "", loading: false };
          const isCust = (store.state.customCharacters || []).some((c) => c.id === activeCharId) || store.state.story?.characters?.[activeCharId]?.source === "custom";
          if (!isCust) actions.loadCharacterDetail?.(activeCharId);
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
      rootEl.querySelector("#cm-add-dress-btn")?.addEventListener("click", () => {
        const dname = rootEl.querySelector("#cm-add-dress-name")?.value?.trim();
        if (!dname) { actions.toast("请输入服装方案名称", "warn"); return; }
        selCostume = dname;
        saveCustomChar((ch) => {
          if (!ch.dresses[dname]) ch.dresses[dname] = {};
        }, `已添加服装方案「${dname}」`);
      });
      rootEl.querySelectorAll("[data-cm-del-dress]").forEach((b) => {
        b.addEventListener("click", () => {
          const dk = b.dataset.cmDelDress;
          saveCustomChar((ch) => {
            delete ch.dresses[dk];
            if (selCostume === dk) selCostume = Object.keys(ch.dresses)[0] || "default";
          }, `已删除服装方案「${dk}」`);
        });
      });
      rootEl.querySelector("#cm-add-face-btn")?.addEventListener("click", () => {
        const fname = rootEl.querySelector("#cm-add-face-name")?.value?.trim() || "normal";
        const imgPath = rootEl.querySelector("#cm-add-face-img")?.value || "";
        if (!imgPath) { actions.toast("请先导入立绘图片", "warn"); return; }
        const dk = selCostume || "default";
        selCostume = dk;
        selFace = fname;
        saveCustomChar((ch) => {
          if (!ch.dresses[dk]) ch.dresses[dk] = {};
          ch.dresses[dk][fname] = imgPath;
          if (!ch.image) ch.image = imgPath;
        }, `已绑定拆分 ${dk}/${fname}`);
      });
      rootEl.querySelectorAll("[data-cm-del-face]").forEach((b) => {
        b.addEventListener("click", () => {
          const fk = b.dataset.cmDelFace;
          const dk = selCostume || "default";
          saveCustomChar((ch) => {
            if (ch.dresses[dk]) delete ch.dresses[dk][fk];
            if (selFace === fk) selFace = Object.keys(ch.dresses[dk] || {})[0] || "";
          }, `已删除拆分 ${dk}/${fk}`);
        });
      });
      rootEl.querySelector("#cm-upload-split-btn")?.addEventListener("click", () => {
        rootEl.querySelector("#cm-upload-split-file")?.click();
      });
      rootEl.querySelector("#cm-upload-split-file")?.addEventListener("change", async (e) => {
        const file = e.target.files?.[0];
        e.target.value = "";
        if (!file) return;
        const fname = rootEl.querySelector("#cm-add-face-name")?.value?.trim() || sanitizeCharIdClient(file.name.replace(/\.[^.]+$/, "")) || "normal";
        const dk = selCostume || "default";
        try {
          const b64 = await readFileAsBase64(file);
          const res = await actions.importCustomAssets?.({
            category: "characters",
            conflictPolicy: "rename",
            autoConvert: true,
            files: [{ filename: file.name, category: "characters", charId: activeCharId, dress: dk, expression: fname, contentBase64: b64 }],
          });
          if (res?.imported?.[0]) {
            selCostume = dk;
            selFace = fname;
            await actions.refreshCustomAssets?.();
            if (res.imported[0].registeredCharacter) actions.syncCharToStory?.(res.imported[0].registeredCharacter);
            actions.toast(`已上传并绑定拆分 ${dk}/${fname}`, "ok");
            render();
          } else {
            actions.toast(res?.errors?.[0]?.error || "上传失败", "error");
          }
        } catch (err) {
          actions.toast(`上传失败：${err.message}`, "error");
        }
      });
      rootEl.querySelector("#cm-btn-render")?.addEventListener("click", () => {
        const entry = (st.catalog?.items || []).find((it) => it.assetType === "character_stand" && it.characterId === activeCharId);
        if (!entry) { actions.toast("未找到该角色的立绘索引条目", "warn"); return; }
        const offMeta = (st.officialCharacters || []).find((c) => c.characterId === activeCharId);
        const standSpec = st.story?.characters?.[activeCharId]?.stand || offMeta?.standSpec;
        requestImgPreview(entry, { costume: selCostume, face: selFace, standSpec }, true);
      });
      rootEl.querySelector("#cm-add-to-story")?.addEventListener("click", () => {
        const customMeta = getCustomCharById(activeCharId);
        if (customMeta) {
          actions.syncCharToStory?.(customMeta);
          actions.toast(`已将自定义角色 ${customMeta.name} (${activeCharId}) 导入当前剧本`, "ok");
          render();
          return;
        }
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
      const cmScaleRange = rootEl.querySelector("#cm-inp-scale-range");
      const cmScaleNum = rootEl.querySelector("#cm-inp-scale");
      const cmScalePct = rootEl.querySelector("#cm-inp-scale-pct");
      cmScaleRange?.addEventListener("input", () => {
        const v = clampScale(cmScaleRange.value, 1);
        if (cmScaleNum) cmScaleNum.value = String(v);
        if (cmScalePct) cmScalePct.textContent = `${Math.round(v * 100)}%`;
      });
      cmScaleNum?.addEventListener("input", () => {
        const n = Number(cmScaleNum.value);
        if (!Number.isFinite(n) || n <= 0) return;
        const v = clampScale(n, 1);
        if (cmScaleRange) cmScaleRange.value = String(Math.max(0.2, Math.min(2.0, v)));
        if (cmScalePct) cmScalePct.textContent = `${Math.round(v * 100)}%`;
      });
      rootEl.querySelector("#cm-save-meta")?.addEventListener("click", async () => {
        const newName = rootEl.querySelector("#cm-inp-name")?.value?.trim() || activeCharId;
        const newPos = rootEl.querySelector("#cm-inp-pos")?.value || "center";
        const newScale = clampScale(rootEl.querySelector("#cm-inp-scale")?.value, 1);
        const newZ = Number(rootEl.querySelector("#cm-inp-z")?.value) || 20;
        const offYStr = rootEl.querySelector("#cm-inp-offsety")?.value;
        const customMeta = getCustomCharById(activeCharId);
        if (customMeta || st.story?.characters?.[activeCharId]?.source === "custom") {
          await saveCustomChar((ch) => {
            ch.name = newName;
            ch.defaultPos = newPos;
            ch.defaultScale = newScale;
            ch.defaultZ = newZ;
            if (offYStr !== undefined && offYStr !== "") ch.offsetY = Number(offYStr);
            else delete ch.offsetY;
          }, "自定义角色属性已保存并同步到剧本");
          return;
        }
        store.updateStoryCharacters((chars) => {
          const c = chars[activeCharId];
          if (!c) return;
          c.name = newName;
          c.defaultPos = newPos;
          c.defaultScale = newScale;
          c.defaultZ = newZ;
        }, `更新角色 ${activeCharId}`);
        actions.toast("角色默认属性已更新", "ok");
      });
      rootEl.querySelector("#cm-btn-insert-show")?.addEventListener("click", () => {
        const customMeta = getCustomCharById(activeCharId);
        const isCust = Boolean(customMeta || st.story?.characters?.[activeCharId]?.source === "custom");
        if (isCust && !st.story?.characters?.[activeCharId] && customMeta) {
          actions.syncCharToStory?.(customMeta);
        }
        const dressKey = selCostume || (isCust ? (customMeta?.defaultDress || "default") : "default");
        const exprKey = selFace || (isCust ? (customMeta?.defaultExpression || "normal") : "normal");
        const boundImg = isCust
          ? (customMeta?.dresses?.[dressKey]?.[exprKey] || st.story?.characters?.[activeCharId]?.dresses?.[dressKey]?.[exprKey] || customMeta?.image || "")
          : "";
        const ins = store.insertNodeAt((st.selectedIndex ?? 0) + 1, "character", (n) => {
          n.charId = activeCharId;
          n.action = "show";
          n.pos = "center";
          n.dress = dressKey;
          n.expression = exprKey;
          if (isCust) {
            n.source = "custom";
            if (boundImg) n.src = boundImg;
          }
        });
        store.setModule("script");
        actions.toast(`已插入立绘登场块 (#${ins + 1})`, "ok");
      });
      rootEl.querySelector("#cm-btn-insert-expr")?.addEventListener("click", () => {
        const customMeta = getCustomCharById(activeCharId);
        const isCust = Boolean(customMeta || st.story?.characters?.[activeCharId]?.source === "custom");
        if (isCust && !st.story?.characters?.[activeCharId] && customMeta) {
          actions.syncCharToStory?.(customMeta);
        }
        const dressKey = selCostume || "default";
        const exprKey = selFace || "normal";
        const boundImg = isCust
          ? (customMeta?.dresses?.[dressKey]?.[exprKey] || st.story?.characters?.[activeCharId]?.dresses?.[dressKey]?.[exprKey] || customMeta?.image || "")
          : "";
        const ins = store.insertNodeAt((st.selectedIndex ?? 0) + 1, "expression", (n) => {
          n.charId = activeCharId;
          n.expression = exprKey;
          if (isCust) {
            n.dress = dressKey;
            n.source = "custom";
            if (boundImg) n.src = boundImg;
          }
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
      if (st.assetFilter.type === "__custom__") render({ resetScroll: true });
      else actions.refreshAssets?.();
    });
    rootEl.querySelector("#aw-status")?.addEventListener("change", (e) => {
      st.assetFilter.status = e.target.value;
      st.assetFilter.page = 1;
      actions.refreshAssets?.();
    });
    rootEl.querySelectorAll("[data-custom-cat]").forEach((b) => {
      b.addEventListener("click", () => {
        customCatFilter = b.dataset.customCat;
        render({ resetScroll: true });
      });
    });
    rootEl.querySelector("#aw-btn-import-inline")?.addEventListener("click", () => {
      openCustomImportModal(customCatFilter !== "all" ? customCatFilter : "auto");
    });
    rootEl.querySelectorAll("[data-ref-f]").forEach((b) => {
      b.addEventListener("click", () => { refFilter = b.dataset.refF; render({ resetScroll: true }); });
    });
    rootEl.querySelectorAll("[data-aw-fav]").forEach((b) => {
      b.addEventListener("click", (e) => {
        e.stopPropagation();
        actions.toggleFavorite?.(b.dataset.awFav);
      });
    });

    const canonicalList = getCanonicalItems();
    rootEl.querySelectorAll("[data-aw-item]").forEach((card) => {
      const id = card.dataset.awItem;
      const obj = canonicalList.find((x) => (x.assetId || x.relPath) === id);
      card.addEventListener("click", (e) => {
        if (e.target.closest("[data-aw-fav]")) return;
        st.selectedAsset = obj || null;
        pendingDeleteRel = "";
        // Update selection highlight in-place — NEVER re-render or jump scroll position!
        rootEl.querySelectorAll(".aw-card").forEach((c) => c.classList.toggle("selected", c.dataset.awItem === id));
        renderInspectorOnly();
        if (obj && (["background", "cg", "character_stand"].includes(obj.assetType) || obj.relPath)) {
          if (obj.relPath && obj.kind === "image") {
            requestImgPreview(obj);
          } else if (!obj.relPath && isBridgeLive()) {
            requestImgPreview(obj);
          }
        }
      });
      card.addEventListener("dragstart", (e) => {
        if (obj) e.dataTransfer.setData("application/x-senren-asset", JSON.stringify(obj));
      });
    });

    bindInspectorEvents();

    rootEl.querySelector("#aw-page-prev")?.addEventListener("click", () => {
      st.assetFilter.page = Math.max(1, st.assetFilter.page - 1);
      actions.refreshAssets?.();
      const wrap = rootEl.querySelector(".aw-grid-wrap");
      if (wrap) wrap.scrollTop = 0;
    });
    rootEl.querySelector("#aw-page-next")?.addEventListener("click", () => {
      st.assetFilter.page += 1;
      actions.refreshAssets?.();
      const wrap = rootEl.querySelector(".aw-grid-wrap");
      if (wrap) wrap.scrollTop = 0;
    });

    // Viewport-first batch thumbnail hydration
    let hydrateList = canonicalList;
    if (refFilter === "used") hydrateList = hydrateList.filter((it) => getAssetUsage(usageMap, it).count > 0);
    else if (refFilter === "unused") hydrateList = hydrateList.filter((it) => getAssetUsage(usageMap, it).count === 0);
    setupViewportHydration(hydrateList);
  }

  store.subscribe((_s, reason) => {
    const relevant = new Set([
      "assets", "customAssets", "favorites", "recent", "characterDetail",
      "moduleChange", "storyLoaded", "catalog", "bridgeStatus", "officialStatus",
    ]);
    if (!relevant.has(reason)) return;
    const nowOnline = isBridgeLive();
    const nowSynced = Boolean(store.state.officialStatus?.synced);
    if (reason === "bridgeStatus" && nowOnline === lastBridgeOnline) return;
    if (reason === "officialStatus" && nowSynced === lastOfficialSynced) return;
    lastBridgeOnline = nowOnline;
    lastOfficialSynced = nowSynced;

    if (store.state.activeModule !== "assets" && reason !== "moduleChange") {
      disconnectObserver();
      return;
    }
    if (reason === "moduleChange" && store.state.activeModule === "assets") {
      syncTypeFilter();
      if (store.state.assetSubView === "characters") {
        lastAutoCharKey = "";
        actions.loadCharacterDetail?.(activeCharId);
        render({ resetScroll: true });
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
      pendingDeleteRel = "";
      previewState = { ...previewState, assetId: "", url: "", error: "", loading: false };
      syncTypeFilter();
      store.setModule("assets");
      if (store.state.assetSubView === "characters") actions.loadCharacterDetail?.(activeCharId);
      else actions.refreshAssets?.();
      render({ resetScroll: true });
    },
    openImporter(presetCat = "auto") {
      openCustomImportModal(presetCat);
    },
  };
}
