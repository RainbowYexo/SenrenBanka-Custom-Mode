// Main bootstrap for SenrenBanka Story Editor (Stage 5-2, v0.5.2)
import { api } from "./api.js";
import { getNodeLabels, sanitizeExportStory } from "./graph_model.js";
import { createStore } from "./store.js";
import { mountToolbar } from "../components/toolbar.js";
import { mountAssetBrowser } from "../components/asset_browser.js";
import { mountNodeWorkspace } from "../components/node_workspace.js";
import { mountPropertyPanel } from "../components/property_panel.js";
import { mountDiagnosticsPanel } from "../components/diagnostics_panel.js";
import { mountPreviewDebugger } from "./preview/preview_controls.js";

const store = createStore();
const toastContainer = document.getElementById("toast-container");
const modalBackdrop = document.getElementById("modal-backdrop");
const modalDialog = document.getElementById("modal-dialog");
const importInput = document.getElementById("import-json-input");

function esc(s) {
  return String(s ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function toast(msg, kind = "info") {
  const el = document.createElement("div");
  el.className = `toast toast-${kind}`;
  el.textContent = msg;
  toastContainer.appendChild(el);
  setTimeout(() => el.remove(), 3400);
}

function closeModal() {
  modalBackdrop.classList.add("hidden");
  modalDialog.innerHTML = "";
}

function openModal(html) {
  modalDialog.innerHTML = html;
  modalBackdrop.classList.remove("hidden");
}

modalBackdrop.addEventListener("click", (e) => {
  if (e.target === modalBackdrop) closeModal();
});

async function refreshStoryList() {
  const res = await api.listStories();
  store.state.stories = res.stories || [];
}

async function openStory(storyId) {
  try {
    const data = await api.loadStory(storyId);
    store.loadStoryPayload(data);
    await refreshFavorites();
    await refreshAssetCategories();
    await refreshAssets();
    toast(`已加载剧情：${data.story.title || data.storyId} (${data.story.script.length} 节点)`, "ok");
  } catch (err) {
    toast(`加载剧情失败：${err.message}`, "error");
  }
}

async function saveCurrent() {
  const st = store.state;
  if (!st.storyId || !st.story) return;
  try {
    if (!st.dirtyStory && st.dirtyEditor) {
      await api.saveEditorMeta(st.storyId, st.editor);
      store.markSaved(false, true);
      store.emit("validation");
      toast("已保存 story.editor.json（未改动 story.json）", "ok");
      return;
    }
    const res = await api.saveStory(st.storyId, st.story, st.editor);
    st.hasBom = res.hasBom;
    st.editorExists = res.editorSaved;
    st.validation = res.validation;
    store.markSaved(true, res.editorSaved);
    await refreshStoryList();
    store.emit("validation");
    toast(`保存成功：UTF-8 BOM 已校验${res.backupFile ? `（已备份 ${res.backupFile}）` : ""}`, "ok");
  } catch (err) {
    if (err.payload?.validation) {
      st.validation = err.payload.validation;
      st.diagTab = "diagnostics";
      store.emit("validation");
    }
    toast(`保存被拒绝：${err.message}`, "error");
  }
}

async function runValidate() {
  const st = store.state;
  if (!st.storyId || !st.story) return;
  try {
    st.validation = await api.validateStory(st.storyId, st.story);
    st.diagTab = "diagnostics";
    store.emit("validation");
    toast(
      st.validation.ok
        ? `检查完成：0 错误，${st.validation.warningCount} 警告`
        : `检查发现 ${st.validation.errorCount} 个错误，${st.validation.warningCount} 个警告`,
      st.validation.ok ? "ok" : "warn"
    );
  } catch (err) {
    toast(`校验失败：${err.message}`, "error");
  }
}

async function refreshCatalog() {
  try {
    const f = store.state.assetFilter;
    const res = await api.getCatalog({
      type: f.type && f.type !== "__custom__" ? f.type : "",
      status: f.status,
      q: f.q,
    });
    store.state.catalog = res;
    store.emit("catalog");
  } catch (err) {
    toast(`读取原版素材索引失败：${err.message}`, "error");
  }
}

async function refreshCustomAssets() {
  try {
    store.state.customAssets = await api.getCustomAssets();
    store.emit("customAssets");
  } catch (err) {
    toast(`读取自定义素材失败：${err.message}`, "error");
  }
}

async function refreshAssetCategories() {
  try {
    store.state.assetCategories = await api.getAssetCategories(store.state.storyId || "");
    store.emit("assets");
  } catch (err) {
    toast(`读取素材分类失败：${err.message}`, "error");
  }
}

async function refreshAssets() {
  try {
    const f = store.state.assetFilter;
    if (f.type === "__custom__") {
      await refreshCustomAssets();
      return;
    }
    if (f.type === "__recent__") {
      await refreshRecent();
      return;
    }
    const params = {
      type: f.type === "__favorites__" ? "" : f.type,
      favorite: f.type === "__favorites__" ? "true" : "",
      status: f.status,
      character: f.character,
      format: f.format,
      archive: f.archive,
      q: f.q,
      sort: f.sort,
      order: f.order,
      page: f.page,
      pageSize: f.pageSize,
      storyId: store.state.storyId || "",
    };
    const res = await api.queryAssets(params);
    store.state.assetQueryResult = res;
    store.emit("assets");
  } catch (err) {
    toast(`检索素材失败：${err.message}`, "error");
  }
}

async function refreshFavorites() {
  try {
    store.state.favorites = await api.getFavorites(store.state.storyId || "");
    store.emit("favorites");
  } catch (err) {
    toast(`读取收藏失败：${err.message}`, "error");
  }
}

async function toggleFavorite(assetId) {
  try {
    const isFav = new Set(store.state.favorites?.assetIds || []).has(assetId);
    if (isFav) {
      store.state.favorites = await api.removeFavorite(assetId, "");
      toast("已取消收藏", "info");
    } else {
      store.state.favorites = await api.addFavorite(assetId, "");
      toast("已加入收藏", "ok");
    }
    await refreshAssetCategories();
    if (store.state.assetFilter.type === "__favorites__") await refreshAssets();
    store.emit("favorites");
  } catch (err) {
    toast(`收藏操作失败：${err.message}`, "error");
  }
}

async function refreshRecent() {
  try {
    store.state.recent = await api.getRecent();
    store.emit("recent");
  } catch (err) {
    toast(`读取最近记录失败：${err.message}`, "error");
  }
}

async function recordRecentAsset(kind, item) {
  try {
    store.state.recent = await api.recordRecent(kind, item);
  } catch {
    // Non-blocking telemetry
  }
}

async function loadCharacterDetail(characterId) {
  try {
    store.state.selectedCharacterDetail = await api.getCharacterDetail(characterId, store.state.storyId || "");
    store.emit("characterDetail");
  } catch (err) {
    toast(`加载角色详情失败：${err.message}`, "error");
  }
}

async function refreshPreviewStatus() {
  try {
    store.state.previewBridge = await api.getPreviewStatus();
    store.emit("bridgeStatus");
  } catch {
    store.state.previewBridge = { online: false, reason: "无法查询桥接状态" };
    store.emit("bridgeStatus");
  }
}

async function imagePreview(assetId, options = {}) {
  return api.requestImagePreview(assetId, store.state.storyId || "", options);
}

async function audioPreview(action, payload = {}) {
  return api.requestAudioPreview(action, payload);
}

function bindAssetInteractive(asset) {
  const idx = store.state.selectedIndex;
  if (idx === null || idx === undefined || !store.getSelectedNode()) {
    toast("请先在中央画布选中一个目标节点，或直接将素材拖入画布", "warn");
    return;
  }
  const res = store.bindAssetToNode(idx, asset);
  toast(res.message || (res.ok ? "绑定成功" : "绑定失败"), res.ok ? "ok" : "error");
  if (res.ok && asset.source !== "custom" && asset.assetType !== "custom") {
    recordRecentAsset("asset", {
      assetId: asset.assetId,
      assetType: asset.assetType,
      storagePath: asset.storagePath,
      characterName: asset.characterName || "",
      verificationStatus: asset.verificationStatus || "metadata_only",
    });
  }
}

function showNewStoryModal() {
  openModal(`
    <h3 class="modal-title">新建自定义剧情项目</h3>
    <div class="form-row">
      <label>剧情 ID（英文/数字/下划线/短横线）</label>
      <input id="new-id" type="text" placeholder="my_story_01" />
    </div>
    <div class="form-row">
      <label>剧情标题</label>
      <input id="new-title" type="text" placeholder="我的原创故事" />
    </div>
    <div class="form-row">
      <label>作者（可选）</label>
      <input id="new-author" type="text" placeholder="Author" />
    </div>
    <div class="form-row">
      <label>简介（可选）</label>
      <textarea id="new-desc" placeholder="故事简介..."></textarea>
    </div>
    <div class="modal-footer">
      <button id="modal-cancel" class="btn">取消</button>
      <button id="modal-create" class="btn btn-primary">创建</button>
    </div>
  `);
  modalDialog.querySelector("#modal-cancel").addEventListener("click", closeModal);
  modalDialog.querySelector("#modal-create").addEventListener("click", async () => {
    const id = modalDialog.querySelector("#new-id").value.trim();
    const title = modalDialog.querySelector("#new-title").value.trim();
    const author = modalDialog.querySelector("#new-author").value.trim();
    const description = modalDialog.querySelector("#new-desc").value.trim();
    try {
      await api.createStory({ id, title, author, description });
      closeModal();
      await refreshStoryList();
      await openStory(id);
    } catch (err) {
      toast(`创建失败：${err.message}`, "error");
    }
  });
}

function showDuplicateStoryModal() {
  const srcId = store.state.storyId;
  if (!srcId) return;
  openModal(`
    <h3 class="modal-title">复制剧情副本（安全编辑）</h3>
    <p style="font-size:12px;color:var(--text-muted);margin:0 0 10px 0;">
      将当前剧情 <code>${esc(srcId)}</code> 及其布局完整克隆为新项目，避免直接修改正式剧情。
    </p>
    <div class="form-row">
      <label>新剧情 ID</label>
      <input id="dup-id" type="text" value="${esc(srcId)}_copy" />
    </div>
    <div class="form-row">
      <label>新剧情标题</label>
      <input id="dup-title" type="text" value="${esc(store.state.story?.title || srcId)}（副本）" />
    </div>
    <div class="modal-footer">
      <button id="modal-cancel" class="btn">取消</button>
      <button id="modal-dup-ok" class="btn btn-primary">创建副本并打开</button>
    </div>
  `);
  modalDialog.querySelector("#modal-cancel").addEventListener("click", closeModal);
  modalDialog.querySelector("#modal-dup-ok").addEventListener("click", async () => {
    const newId = modalDialog.querySelector("#dup-id").value.trim();
    const title = modalDialog.querySelector("#dup-title").value.trim();
    try {
      await api.duplicateStory(srcId, newId, title);
      closeModal();
      await refreshStoryList();
      await openStory(newId);
    } catch (err) {
      toast(`复制失败：${err.message}`, "error");
    }
  });
}

function showDeleteImpactModal(indices, refs) {
  const { labels } = getNodeLabels(store.state.story);
  const idxSet = new Set(indices);
  const otherLabels = labels.filter((l) => !idxSet.has(l.index));
  const refRows = refs.map((r) => `
    <div>
      ${r.srcIdx >= 0 ? `节点 #${r.srcIdx} (${esc(r.kind)})` : "顶层入口"}
      <code>${esc(r.field)}</code> → <strong>*${esc(r.targetLabel)}</strong>
    </div>
  `).join("");
  const retargetOpts = otherLabels.map((l) => `<option value="${esc(l.label)}">*${esc(l.label)} (#${l.index})</option>`).join("");

  openModal(`
    <h3 class="modal-title">⚠ 删除影响确认（存在 ${refs.length} 处引用）</h3>
    <p style="font-size:12px;color:var(--text-muted);line-height:1.45;margin:0 0 6px 0;">
      选中的节点定义了被以下分支引用的标签。为避免静默留下失效跳转目标，请选择处理方式：
    </p>
    <div class="ref-list">${refRows}</div>
    ${otherLabels.length > 0 ? `
      <div class="form-row">
        <label>重定向目标标签（可选）</label>
        <select id="retarget-label-select">${retargetOpts}</select>
      </div>
    ` : ""}
    <div class="modal-footer">
      <button id="modal-cancel" class="btn">取消</button>
      <button id="modal-clear-del" class="btn btn-danger">清空引用并删除</button>
      ${otherLabels.length > 0 ? `<button id="modal-retarget-del" class="btn btn-primary">重定向引用并删除</button>` : ""}
    </div>
  `);
  modalDialog.querySelector("#modal-cancel").addEventListener("click", closeModal);
  modalDialog.querySelector("#modal-clear-del").addEventListener("click", () => {
    const res = store.deleteNodes(indices, { mode: "clear" });
    closeModal();
    toast(`已删除 ${res.deletedCount} 个节点并清空 ${res.updatedRefs} 处引用`, "warn");
  });
  modalDialog.querySelector("#modal-retarget-del")?.addEventListener("click", () => {
    const target = modalDialog.querySelector("#retarget-label-select").value;
    const res = store.deleteNodes(indices, { mode: "retarget", retargetLabel: target });
    closeModal();
    toast(`已删除 ${res.deletedCount} 个节点并将 ${res.updatedRefs} 处引用重定向至 *${target}`, "ok");
  });
}

function showGameTestModal() {
  const sid = store.state.storyId || "demo";
  openModal(`
    <h3 class="modal-title">Steam 正版游戏测试工作流</h3>
    <p style="font-size:12px;color:var(--text-muted);line-height:1.5;margin:0 0 8px 0;">
      编辑器与 Steam 游戏共享同一份 <code>SenrenBankaCustomMod/stories/${esc(sid)}/story.json</code>（UTF-8 BOM），
      不会修改原版 EXE / DLL / XP3。保存后按以下步骤实机验证：
    </p>
    <div class="code-block">1. 点击工具栏「保存 (Ctrl+S)」并确认 0 错误
2. 确保已启用 MOD：
   .\\enable_mod.ps1
3. 通过 Steam 启动游戏：
   Start-Process "steam://rungameid/1144400"
4. 在标题界面按 F9 或点击「自定义模式 (F9)」</div>
    <div class="modal-footer">
      <button id="modal-ok" class="btn btn-primary">知道了</button>
    </div>
  `);
  modalDialog.querySelector("#modal-ok").addEventListener("click", closeModal);
}

function exportStoryJson() {
  if (!store.state.story) return;
  try {
    const text = sanitizeExportStory(store.state.story);
    const blob = new Blob([text], { type: "application/json;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `${store.state.storyId || "story"}.json`;
    a.click();
    URL.revokeObjectURL(a.href);
    toast("已导出带 UTF-8 BOM 的纯运行时 story.json（零编辑器污染字段）", "ok");
  } catch (err) {
    toast(`导出失败：${err.message}`, "error");
  }
}

function duplicateSelected() {
  const created = store.duplicateSelected();
  if (created.length > 0) {
    toast(`已复制 ${created.length} 个节点（已生成独立 ID 并偏移坐标）`, "ok");
  }
}

function requestDeleteSelection() {
  const indices = store.state.selectedIndices;
  if (!indices || indices.length === 0) return;
  const refs = store.findReferencesForSelection(indices);
  if (refs.length > 0) {
    showDeleteImpactModal(indices, refs);
    return;
  }
  const res = store.deleteNodes(indices, { mode: "abort" });
  if (res.ok) toast(`已删除 ${res.deletedCount} 个节点`, "ok");
}

function undo() {
  if (store.undo()) toast("已撤销", "info");
}

function redo() {
  if (store.redo()) toast("已重做", "info");
}

importInput.addEventListener("change", async () => {
  const file = importInput.files?.[0];
  importInput.value = "";
  if (!file) return;
  try {
    const raw = (await file.text()).replace(/^\uFEFF/, "");
    const parsed = JSON.parse(raw);
    store.applyFullStoryJson(parsed);
    await runValidate();
    toast(`已导入 ${file.name}（尚未写入磁盘，请检查后保存）`, "warn");
  } catch (err) {
    toast(`导入失败：${err.message}`, "error");
  }
});

const actions = {
  toast,
  openStory,
  reloadCurrent: () => (store.state.storyId ? openStory(store.state.storyId) : null),
  saveCurrent,
  runValidate,
  refreshCatalog,
  refreshCustomAssets,
  refreshAssetCategories,
  refreshAssets,
  refreshFavorites,
  toggleFavorite,
  refreshRecent,
  recordRecentAsset,
  loadCharacterDetail,
  refreshPreviewStatus,
  imagePreview,
  audioPreview,
  bindAssetInteractive,
  openPreview: (startIdx = null) => previewDebugger?.open(startIdx),
  showNewStoryModal,
  showDuplicateStoryModal,
  showDeleteImpactModal,
  showGameTestModal,
  exportStoryJson,
  duplicateSelected,
  requestDeleteSelection,
  undo,
  redo,
  triggerImport: () => importInput.click(),
  async copyText(txt) {
    try {
      await navigator.clipboard.writeText(txt);
      toast(`已复制：${txt}`, "ok");
    } catch {
      toast(`路径：${txt}`, "info");
    }
  },
  applyAssetToNode(path, source) {
    const node = store.getSelectedNode();
    if (!node) {
      toast("请先在中央画布选中一个节点", "warn");
      return;
    }
    if (node.type === "say") {
      store.updateNode(store.state.selectedIndex, (n) => {
        n.voice = path;
        n.voiceSource = source;
      }, "assetApplied", null, "填入语音素材");
      toast(`已填入 say.voice：${path}`, "ok");
    } else if (["background", "audio", "sound", "voice", "transition", "character"].includes(node.type)) {
      store.updateNode(store.state.selectedIndex, (n) => {
        n.src = path;
        n.source = source;
      }, "assetApplied", null, "填入素材路径");
      toast(`已填入 ${node.type}.src：${path}`, "ok");
    } else {
      toast(`节点类型 ${node.type} 不接受素材路径`, "warn");
    }
  },
};

// Keyboard shortcuts (Ctrl+S, Ctrl+Z, Ctrl+Y, Ctrl+Shift+Z, Ctrl+D, Delete)
window.addEventListener("keydown", (e) => {
  const tag = document.activeElement?.tagName || "";
  const inText = tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT";
  const mod = e.ctrlKey || e.metaKey;
  const k = e.key.toLowerCase();

  if (mod && k === "s") {
    e.preventDefault();
    saveCurrent();
    return;
  }
  if (!inText && mod && k === "z" && !e.shiftKey) {
    e.preventDefault();
    undo();
    return;
  }
  if (!inText && ((mod && k === "y") || (mod && e.shiftKey && k === "z"))) {
    e.preventDefault();
    redo();
    return;
  }
  if (!inText && mod && k === "d") {
    e.preventDefault();
    duplicateSelected();
    return;
  }
  if (!inText && (e.key === "Delete" || e.key === "Backspace")) {
    if (store.state.selectedEdge && store.state.selectedEdge.kind === "branch") {
      e.preventDefault();
      const res = store.disconnectSelectedEdge();
      toast(res.message, res.ok ? "ok" : "warn");
    } else if (store.state.selectedIndices.length > 0) {
      e.preventDefault();
      requestDeleteSelection();
    }
  }
});

// Mount 5 regions
mountToolbar(document.getElementById("toolbar"), store, actions);
mountAssetBrowser(
  document.getElementById("asset-browser-body"),
  document.getElementById("asset-count-badge"),
  store,
  actions
);
mountNodeWorkspace(
  document.getElementById("canvas-toolbar"),
  document.getElementById("canvas-viewport"),
  document.getElementById("canvas-stage"),
  store,
  actions
);
mountPropertyPanel(
  document.getElementById("property-panel-body"),
  document.getElementById("prop-node-badge"),
  store,
  actions
);
mountDiagnosticsPanel(
  document.getElementById("diag-tabs"),
  document.getElementById("diag-body"),
  store,
  actions
);
const previewDebugger = mountPreviewDebugger(store, actions);

// Initial load
(async () => {
  try {
    await refreshCatalog();
    await refreshCustomAssets();
    await refreshFavorites();
    await refreshRecent();
    await refreshPreviewStatus();
    await refreshAssetCategories();
    await refreshAssets();
    await refreshStoryList();
    if (store.state.stories.length > 0) {
      const preferred = store.state.stories.find((s) => s.id === "demo") || store.state.stories[0];
      await openStory(preferred.id);
    }
  } catch (err) {
    toast(`初始化失败：${err.message}`, "error");
  }
})();
