// Centralized reactive state store for Stage 5-2 Visual Node Editor
import {
  EDITOR_POLLUTION_KEYS,
  EDITOR_VERSION,
  autoArrangeLayout,
  bindAssetToNode as gmBindAssetToNode,
  computeNodeFingerprint,
  connectPorts as gmConnectPorts,
  createBoundNodeFromAsset as gmCreateBoundNodeFromAsset,
  createDefaultNode,
  collectExistingIds,
  collectExistingLabels,
  deleteNodes as gmDeleteNodes,
  disconnectEdge as gmDisconnectEdge,
  duplicateNodes as gmDuplicateNodes,
  estimateNodeHeight,
  findReferencesToIndices,
  getNodeUid,
  insertNode as gmInsertNode,
  moveNodeOrder as gmMoveNodeOrder,
  reconcileEditorMeta,
} from "./graph_model.js";
import { createHistory } from "./history.js";

const UI_PREFS_STORAGE_KEY = "scm_letsgal_prefs_v1";
const DEFAULT_UI_PREFS = {
  themeMode: "dark",       // "dark" | "light" | "system"
  palette: "white_album",  // "white_album" | "saya" | "blue_archive" | "sakura" | "twilight"
  layoutMode: "advanced",  // "advanced" | "basic"
  cardStyle: "card",       // "card" | "flat"
  uiScale: 100,            // 80..150
  bridgeEnabled: true,     // allow KiriKiriZ live preview bridge auto-connect
  bridgeAutoLaunch: true,  // auto-launch background engine via Steam if game isn't running
};

function loadUiPrefs() {
  try {
    if (typeof localStorage === "undefined") return { ...DEFAULT_UI_PREFS };
    const raw = localStorage.getItem(UI_PREFS_STORAGE_KEY);
    if (!raw) return { ...DEFAULT_UI_PREFS };
    const parsed = JSON.parse(raw);
    return { ...DEFAULT_UI_PREFS, ...(parsed && typeof parsed === "object" ? parsed : {}) };
  } catch {
    return { ...DEFAULT_UI_PREFS };
  }
}

function saveUiPrefs(prefs) {
  try {
    if (typeof localStorage !== "undefined") {
      localStorage.setItem(UI_PREFS_STORAGE_KEY, JSON.stringify(prefs));
    }
  } catch {
    // Non-fatal in private browsing or Node unit tests
  }
}

export function nodeLayoutKey(node, idx, editor = null) {
  if (editor?.nodeOrder?.[idx]) return editor.nodeOrder[idx];
  if (node && typeof node.id === "string" && node.id.trim() !== "") return node.id.trim();
  return `idx_${idx}`;
}

export function createStore() {
  const listeners = new Set();
  const history = createHistory(100);
  let dragOrigins = null;

  const state = {
    stories: [],
    storyId: "",
    story: null,
    editor: null,
    hasBom: true,
    editorExists: false,
    validation: null,
    selectedIndices: [],
    selectedEdge: null,
    interactionMode: "pan", // "pan" | "box"
    dirtyStory: false,
    dirtyEditor: false,
    zoom: 1.0,
    canvasSearch: "",
    diagTab: "diagnostics", // diagnostics | json | vars | assets
    jsonView: "node",       // node | story | editor
    catalog: { total: 0, filtered: 0, countsByType: {}, countsByStatus: {}, characters: [], items: [] },
    customAssets: { total: 0, countsByCategory: {}, characters: [], items: [] },
    customCharacters: [],
    assetFilter: { type: "", status: "", character: "", format: "", archive: "", q: "", sort: "id", order: "asc", page: 1, pageSize: 60 },
    assetCategories: null,
    assetQueryResult: { total: 0, filtered: 0, page: 1, pageSize: 60, totalPages: 1, items: [] },
    selectedAsset: null,
    assetCharacters: [],
    selectedCharacterDetail: null,
    favorites: { global: [], story: [], assetIds: [], count: 0 },
    recent: { assets: [], audio: [], characters: [] },
    previewBridge: { online: false, state: "offline", mode: "", gameRunning: false, stageCapable: false, reason: "" },
    modStatus: { cfuExists: false, backupExists: false, enabled: false, mode: "unknown", startupTarget: "", gameRunning: false },
    officialStatus: {
      install: { installed: false, verified: false, gameDir: "", reason: "" },
      synced: false,
      syncedAt: "",
      verifiedPathCount: 0,
      characterCount: 0,
    },
    officialCharacters: [],
    officialAssetsResult: { ok: false, total: 0, filtered: 0, page: 1, pageSize: 40, totalPages: 1, items: [] },
    assetStudioOpen: false,
    activeDebugIndex: null,
    previewProgressIndex: 0,
    highlightErrorField: null,
    // LetsGal Studio Workbench state (UI-only, never written into story.json)
    activeModule: "script",          // "script" | "assets" | "map" | "debug" | "settings"
    scriptViewMode: "cards",         // "cards" | "prose" | "json"
    activeSectionLabel: null,        // null = show all, string = filter section
    rightDockTab: "inspector",       // "inspector" | "diagnostics" | "json" | null
    previewOpts: {
      inheritPrevious: true,
      autoFollow: true,
      pipOpen: false,
      toolTab: "overview",           // "overview" | "vars" | "stage" | "sources" | "inspector"
    },
    mapSubView: "story_map",         // "story_map" | "blueprint" | "variables" | "analysis" | "check"
    assetSubView: "overview",        // "overview" | "characters" | "scenes" | "audio" | "custom" | "favorites" | "recent"
    settingsSubView: "display",      // "display" | "project" | "shortcuts" | "about"
    uiPrefs: loadUiPrefs(),
    navHistory: ["script"],
    navCursor: 0,
    get selectedIndex() {
      return state.selectedIndices.length > 0 ? state.selectedIndices[state.selectedIndices.length - 1] : null;
    },
    set selectedIndex(val) {
      state.selectedIndices = val === null || val === undefined ? [] : [val];
    },
  };

  function snapshot(label = "") {
    return {
      story: state.story,
      editor: state.editor,
      selectedIndices: state.selectedIndices,
      label,
    };
  }

  function syncDirty() {
    if (!state.story || !state.editor) {
      state.dirtyStory = false;
      state.dirtyEditor = false;
      return;
    }
    const d = history.computeDirty(snapshot());
    state.dirtyStory = d.dirtyStory;
    state.dirtyEditor = d.dirtyEditor;
  }

  function refreshFingerprint(idx) {
    const node = state.story?.script?.[idx];
    if (!node || !state.editor) return;
    const uid = getNodeUid(state.editor, idx);
    if (state.editor.nodes?.[uid]) {
      state.editor.nodes[uid].fingerprint = computeNodeFingerprint(node);
      state.editor.nodes[uid].height = estimateNodeHeight(node, Boolean(state.editor.nodes[uid].collapsed));
    }
  }

  function emit(reason = "update") {
    if (reason !== "layoutDrag" && reason !== "viewportPan" && reason !== "catalog" && reason !== "customAssets" && reason !== "moduleChange" && reason !== "uiPrefs") {
      syncDirty();
    }
    for (const fn of listeners) fn(state, reason);
  }

  return {
    state,
    history,
    subscribe(fn) {
      listeners.add(fn);
      return () => listeners.delete(fn);
    },
    emit,

    loadStoryPayload(data) {
      state.storyId = data.storyId;
      state.story = data.story;
      state.editor = reconcileEditorMeta(data.story, data.editor, EDITOR_VERSION);
      state.hasBom = data.hasBom;
      state.editorExists = data.editorExists;
      state.validation = data.validation;
      state.zoom = state.editor.viewport?.zoom || 1.0;
      state.selectedEdge = null;
      state.selectedIndices = state.story?.script?.length > 0 ? [0] : [];
      state.previewProgressIndex = 0;
      history.reset(snapshot("加载剧情"));
      state.dirtyStory = false;
      state.dirtyEditor = false;
      emit("storyLoaded");
    },

    getSelectedNode() {
      const idx = state.selectedIndex;
      if (!state.story || !Array.isArray(state.story.script)) return null;
      if (idx === null || idx < 0 || idx >= state.story.script.length) return null;
      return state.story.script[idx];
    },

    selectNode(idx, reason = "selection", additive = false) {
      if (!state.story || !Array.isArray(state.story.script)) return;
      if (idx === null) {
        state.selectedIndices = [];
        state.selectedEdge = null;
        emit(reason);
        return;
      }
      if (idx < 0 || idx >= state.story.script.length) return;
      state.selectedEdge = null;
      if (additive) {
        if (state.selectedIndices.includes(idx)) {
          state.selectedIndices = state.selectedIndices.filter((i) => i !== idx);
        } else {
          state.selectedIndices = [...state.selectedIndices, idx];
        }
      } else {
        state.selectedIndices = [idx];
      }
      emit(reason);
    },

    selectMultiple(indices, reason = "selection") {
      if (!state.story || !Array.isArray(state.story.script)) return;
      const valid = Array.from(new Set(indices)).filter((i) => i >= 0 && i < state.story.script.length);
      state.selectedEdge = null;
      state.selectedIndices = valid;
      emit(reason);
    },

    selectEdge(edge) {
      state.selectedEdge = edge || null;
      if (edge) state.selectedIndices = [];
      emit("edgeSelection");
    },

    setPreviewProgress(idx, reason = "progressChange") {
      const len = state.story?.script?.length || 0;
      if (len === 0) {
        state.previewProgressIndex = 0;
        return;
      }
      const clamped = Math.max(0, Math.min(len - 1, Number(idx) || 0));
      state.previewProgressIndex = clamped;
      emit(reason);
    },

    updateNode(idx, patchFn, reason = "nodeEdit", coalesceKey = null, label = "修改属性") {
      if (!state.story || !Array.isArray(state.story.script)) return;
      const node = state.story.script[idx];
      if (!node) return;
      patchFn(node);
      refreshFingerprint(idx);
      const key = coalesceKey || `${idx}:${label}`;
      if (reason === "structureChange" || reason === "assetApplied") {
        history.push(snapshot(label), label);
      } else {
        history.pushCoalesced(key, snapshot(label), label, 600);
      }
      emit(reason);
    },

    updateNodePosition(idx, x, y, silent = false) {
      if (!state.story || !state.editor) return;
      const node = state.story.script[idx];
      if (!node) return;
      const uid = getNodeUid(state.editor, idx);
      if (!state.editor.nodes) state.editor.nodes = {};
      state.editor.nodes[uid] = {
        ...(state.editor.nodes[uid] || { collapsed: false }),
        x: Math.round(x),
        y: Math.round(y),
      };
      state.dirtyEditor = true;
      if (!silent) emit("layout");
    },

    beginDrag(indices) {
      if (!state.story || !state.editor) return;
      const targets = indices && indices.length > 0 ? indices : state.selectedIndices;
      dragOrigins = targets.map((idx) => {
        const uid = getNodeUid(state.editor, idx);
        const meta = state.editor.nodes?.[uid] || { x: 80, y: 60 + idx * 128 };
        return { idx, uid, x: meta.x, y: meta.y };
      });
      history.beginTransaction(snapshot("移动节点"), "移动节点");
    },

    moveDrag(dx, dy) {
      if (!dragOrigins || !state.editor) return [];
      const moved = [];
      for (const orig of dragOrigins) {
        const nx = Math.max(12, Math.round(orig.x + dx));
        const ny = Math.max(12, Math.round(orig.y + dy));
        if (!state.editor.nodes[orig.uid]) state.editor.nodes[orig.uid] = { collapsed: false };
        state.editor.nodes[orig.uid].x = nx;
        state.editor.nodes[orig.uid].y = ny;
        moved.push({ idx: orig.idx, uid: orig.uid, x: nx, y: ny });
      }
      state.dirtyEditor = true;
      return moved;
    },

    commitDrag() {
      if (!dragOrigins) return false;
      dragOrigins = null;
      const committed = history.commitTransaction(snapshot("移动节点"));
      if (committed) emit("layout");
      return committed;
    },

    cancelDrag() {
      dragOrigins = null;
      history.cancelTransaction();
    },

    toggleNodeCollapsed(idx) {
      if (!state.story || !state.editor) return;
      const node = state.story.script[idx];
      if (!node) return;
      const uid = getNodeUid(state.editor, idx);
      const prev = state.editor.nodes[uid] || {};
      const nextCollapsed = !prev.collapsed;
      state.editor.nodes[uid] = {
        ...prev,
        collapsed: nextCollapsed,
        height: estimateNodeHeight(node, nextCollapsed),
      };
      history.push(snapshot(nextCollapsed ? "折叠节点" : "展开节点"), "折叠状态");
      emit("layout");
    },

    updateViewport(x, y, zoom, silent = true) {
      if (!state.editor) return;
      const clampedZoom = Math.max(0.25, Math.min(2.0, Number(Number(zoom).toFixed(3))));
      state.zoom = clampedZoom;
      state.editor.viewport = {
        x: Math.round(x),
        y: Math.round(y),
        zoom: clampedZoom,
      };
      state.dirtyEditor = true;
      if (!silent) emit("viewport");
    },

    addNode(type, pos = null) {
      if (!state.story || !state.editor) return null;
      const afterIdx = state.selectedIndex;
      const newIdx = gmInsertNode(state.story, state.editor, type, afterIdx, pos);
      state.selectedEdge = null;
      state.selectedIndices = [newIdx];
      history.push(snapshot(`新建 ${type}`), `新建 ${type}`);
      emit("structureChange");
      return newIdx;
    },

    duplicateSelected() {
      if (!state.story || !state.editor || state.selectedIndices.length === 0) return [];
      const newIndices = gmDuplicateNodes(state.story, state.editor, state.selectedIndices);
      state.selectedEdge = null;
      state.selectedIndices = newIndices;
      history.push(snapshot("复制节点"), "复制节点");
      emit("structureChange");
      return newIndices;
    },

    findReferencesForSelection(indices = null) {
      if (!state.story) return [];
      const target = indices || state.selectedIndices;
      return findReferencesToIndices(state.story, target);
    },

    deleteNodes(indices = null, refAction = { mode: "abort" }) {
      if (!state.story || !state.editor) return { ok: false };
      const targets = indices || state.selectedIndices;
      if (!targets || targets.length === 0) return { ok: true, deletedCount: 0 };
      const res = gmDeleteNodes(state.story, state.editor, targets, refAction);
      if (!res.ok) return res;
      state.selectedEdge = null;
      state.selectedIndices = state.story.script.length > 0 ? [Math.min(targets[0], state.story.script.length - 1)] : [];
      history.push(snapshot("删除节点"), "删除节点");
      emit("structureChange");
      return res;
    },

    moveNodeOrder(idx, delta) {
      if (!state.story || !state.editor) return idx;
      const nextIdx = gmMoveNodeOrder(state.story, state.editor, idx, delta);
      if (nextIdx !== idx) {
        state.selectedIndices = [nextIdx];
        history.push(snapshot("调整顺序"), "调整顺序");
        emit("structureChange");
      }
      return nextIdx;
    },

    connectPorts(srcIdx, portId, dstIdx) {
      if (!state.story || !state.editor) return { ok: false, message: "未加载剧情。" };
      const res = gmConnectPorts(state.story, state.editor, srcIdx, portId, dstIdx);
      if (!res.ok) return res;
      if (res.mode === "already_connected") return res;
      if (res.mode === "reorder" && typeof res.newIndex === "number") {
        state.selectedIndices = [res.newIndex];
      }
      history.push(snapshot("连接节点"), "连接节点");
      emit("structureChange");
      return res;
    },

    disconnectSelectedEdge() {
      if (!state.story || !state.selectedEdge) return { ok: false, message: "请先点击选择一条分支连线。" };
      const res = gmDisconnectEdge(state.story, state.selectedEdge);
      if (!res.ok) return res;
      state.selectedEdge = null;
      history.push(snapshot("断开连线"), "断开连线");
      emit("structureChange");
      return res;
    },

    alignSelectedX() {
      if (!state.editor || state.selectedIndices.length < 2) return;
      const firstUid = getNodeUid(state.editor, state.selectedIndices[0]);
      const targetX = state.editor.nodes[firstUid]?.x ?? 80;
      for (const idx of state.selectedIndices) {
        const uid = getNodeUid(state.editor, idx);
        if (state.editor.nodes[uid]) state.editor.nodes[uid].x = targetX;
      }
      history.push(snapshot("左对齐节点"), "左对齐节点");
      emit("layout");
    },

    distributeSelectedY() {
      if (!state.editor || state.selectedIndices.length < 2) return;
      const items = state.selectedIndices
        .map((idx) => ({ idx, uid: getNodeUid(state.editor, idx), meta: state.editor.nodes[getNodeUid(state.editor, idx)] }))
        .filter((x) => x.meta)
        .sort((a, b) => a.meta.y - b.meta.y);
      let curY = items[0].meta.y;
      for (const it of items) {
        it.meta.y = curY;
        curY += (it.meta.height || 96) + 28;
      }
      history.push(snapshot("垂直分布"), "垂直分布");
      emit("layout");
    },

    autoArrange() {
      if (!state.story || !state.editor) return;
      autoArrangeLayout(state.story, state.editor);
      history.push(snapshot("自动排列"), "自动排列");
      emit("layout");
    },

    applyNodeJson(idx, parsedNode) {
      if (!state.story?.script?.[idx]) throw new Error("目标节点不存在");
      if (!parsedNode || typeof parsedNode !== "object" || Array.isArray(parsedNode)) {
        throw new Error("节点 JSON 必须是对象");
      }
      if (!parsedNode.type || typeof parsedNode.type !== "string") {
        throw new Error("节点 JSON 缺少有效的 type 字段");
      }
      for (const bad of EDITOR_POLLUTION_KEYS) {
        if (bad in parsedNode) {
          throw new Error(`禁止写入编辑器专用或不受支持字段: "${bad}"`);
        }
      }
      state.story.script[idx] = parsedNode;
      refreshFingerprint(idx);
      history.push(snapshot("编辑节点 JSON"), "编辑节点 JSON");
      emit("jsonApplied");
    },

    applyFullStoryJson(parsedStory) {
      if (!parsedStory || typeof parsedStory !== "object" || !Array.isArray(parsedStory.script)) {
        throw new Error("story.json 必须是包含 script 数组的对象");
      }
      if (parsedStory.schemaVersion !== 1) {
        throw new Error("schemaVersion 必须为 1");
      }
      for (let i = 0; i < parsedStory.script.length; i++) {
        const n = parsedStory.script[i];
        if (!n || typeof n !== "object") throw new Error(`节点 #${i} 不是对象`);
        for (const bad of EDITOR_POLLUTION_KEYS) {
          if (bad in n) {
            throw new Error(`节点 #${i} 禁止包含字段: "${bad}"`);
          }
        }
      }
      state.story = parsedStory;
      state.editor = reconcileEditorMeta(parsedStory, state.editor, EDITOR_VERSION);
      state.selectedEdge = null;
      state.selectedIndices = parsedStory.script.length > 0 ? [Math.min(state.selectedIndex ?? 0, parsedStory.script.length - 1)] : [];
      history.push(snapshot("编辑 story.json"), "编辑 story.json");
      emit("jsonApplied");
    },

    bindAssetToNode(nodeIdx, asset) {
      if (!state.story) return { ok: false, message: "未加载剧情项目。" };
      const res = gmBindAssetToNode(state.story, nodeIdx, asset);
      if (!res.ok) return res;
      refreshFingerprint(nodeIdx);
      state.selectedEdge = null;
      state.selectedIndices = [nodeIdx];
      history.push(snapshot("绑定素材"), "绑定素材");
      emit("assetApplied");
      return res;
    },

    createNodeFromAsset(asset, pos = null) {
      if (!state.story || !state.editor) return { ok: false, message: "未加载剧情项目。" };
      const res = gmCreateBoundNodeFromAsset(state.story, state.editor, asset, state.selectedIndex, pos);
      if (!res.ok) return res;
      state.selectedEdge = null;
      state.selectedIndices = [res.index];
      history.push(snapshot("拖入素材新建节点"), "拖入素材新建节点");
      emit("structureChange");
      return res;
    },

    toggleBreakpoint(idx) {
      if (!state.editor) return false;
      if (!Array.isArray(state.editor.breakpoints)) state.editor.breakpoints = [];
      const uid = getNodeUid(state.editor, idx);
      const exists = state.editor.breakpoints.includes(uid);
      if (exists) state.editor.breakpoints = state.editor.breakpoints.filter((x) => x !== uid);
      else state.editor.breakpoints.push(uid);
      state.dirtyEditor = true;
      emit("layout");
      return !exists;
    },

    hasBreakpoint(idx) {
      if (!Array.isArray(state.editor?.breakpoints)) return false;
      const uid = getNodeUid(state.editor, idx);
      return state.editor.breakpoints.includes(uid);
    },

    removeBreakpointUid(uid) {
      if (!Array.isArray(state.editor?.breakpoints)) return;
      state.editor.breakpoints = state.editor.breakpoints.filter((x) => x !== uid);
      state.dirtyEditor = true;
      emit("layout");
    },

    clearBreakpoints() {
      if (!state.editor) return;
      state.editor.breakpoints = [];
      state.dirtyEditor = true;
      emit("layout");
    },

    undo() {
      const snap = history.undo();
      if (!snap) return false;
      state.story = snap.story;
      state.editor = snap.editor;
      state.zoom = state.editor?.viewport?.zoom || 1.0;
      state.selectedEdge = null;
      state.selectedIndices = snap.selectedIndices.filter((i) => i >= 0 && i < (state.story?.script?.length || 0));
      emit("history");
      return true;
    },

    redo() {
      const snap = history.redo();
      if (!snap) return false;
      state.story = snap.story;
      state.editor = snap.editor;
      state.zoom = state.editor?.viewport?.zoom || 1.0;
      state.selectedEdge = null;
      state.selectedIndices = snap.selectedIndices.filter((i) => i >= 0 && i < (state.story?.script?.length || 0));
      emit("history");
      return true;
    },

    markSaved(storySaved, editorSaved) {
      history.markSaved(storySaved, editorSaved, snapshot());
      syncDirty();
    },

    // --- LetsGal Studio Workbench actions ---
    setModule(mod, pushNav = true) {
      const allowed = new Set(["script", "assets", "map", "debug", "settings"]);
      if (!allowed.has(mod)) return;
      if (state.activeModule === mod) return;
      state.activeModule = mod;
      if (pushNav) {
        state.navHistory = state.navHistory.slice(0, state.navCursor + 1);
        state.navHistory.push(mod);
        if (state.navHistory.length > 30) state.navHistory.shift();
        state.navCursor = state.navHistory.length - 1;
      }
      emit("moduleChange");
    },

    navBack() {
      if (state.navCursor <= 0) return false;
      state.navCursor -= 1;
      state.activeModule = state.navHistory[state.navCursor];
      emit("moduleChange");
      return true;
    },

    navForward() {
      if (state.navCursor >= state.navHistory.length - 1) return false;
      state.navCursor += 1;
      state.activeModule = state.navHistory[state.navCursor];
      emit("moduleChange");
      return true;
    },

    setUiPrefs(patch) {
      state.uiPrefs = { ...state.uiPrefs, ...(patch || {}) };
      saveUiPrefs(state.uiPrefs);
      emit("uiPrefs");
    },

    updateStoryMeta(patchFn, label = "修改项目信息") {
      if (!state.story) return;
      patchFn(state.story);
      history.push(snapshot(label), label);
      emit("storyMeta");
    },

    updateStoryVariables(patchFn, label = "修改初始变量") {
      if (!state.story) return;
      if (!state.story.variables || typeof state.story.variables !== "object") {
        state.story.variables = {};
      }
      patchFn(state.story.variables);
      history.push(snapshot(label), label);
      emit("storyMeta");
    },

    updateStoryCharacters(patchFn, label = "修改角色定义") {
      if (!state.story) return;
      if (!state.story.characters || typeof state.story.characters !== "object") {
        state.story.characters = {};
      }
      patchFn(state.story.characters);
      history.push(snapshot(label), label);
      emit("storyMeta");
    },

    insertNodeAt(index, type, initPatch = null) {
      if (!state.story || !state.editor) return null;
      const script = state.story.script;
      const clamped = Math.max(0, Math.min(script.length, Number(index)));
      const existingIds = collectExistingIds(state.story, state.editor);
      const existingLabels = collectExistingLabels(state.story);
      const node = createDefaultNode(type, existingIds, existingLabels, state.story);
      if (typeof initPatch === "function") initPatch(node);
      const uid = node.id;
      script.splice(clamped, 0, node);
      if (!Array.isArray(state.editor.nodeOrder)) state.editor.nodeOrder = [];
      state.editor.nodeOrder.splice(clamped, 0, uid);
      if (!state.editor.nodes) state.editor.nodes = {};
      const prevUid = clamped > 0 ? state.editor.nodeOrder[clamped - 1] : null;
      const prevMeta = prevUid ? state.editor.nodes[prevUid] : null;
      state.editor.nodes[uid] = {
        x: prevMeta ? prevMeta.x : 80,
        y: prevMeta ? prevMeta.y + (prevMeta.height || 96) + 28 : 60,
        width: 290,
        height: estimateNodeHeight(node, false),
        collapsed: false,
        fingerprint: computeNodeFingerprint(node),
      };
      state.selectedEdge = null;
      state.selectedIndices = [clamped];
      history.push(snapshot(`插入 ${type}`), `插入 ${type}`);
      emit("structureChange");
      return clamped;
    },

    convertNodeType(idx, newType, extraPatch = null) {
      if (!state.story?.script?.[idx] || !state.editor) return false;
      const oldNode = state.story.script[idx];
      if (!oldNode) return false;
      const existingIds = collectExistingIds(state.story, state.editor);
      const existingLabels = collectExistingLabels(state.story);
      const fresh = createDefaultNode(newType, existingIds, existingLabels, state.story);
      if (oldNode.id) fresh.id = oldNode.id;
      if (typeof oldNode.text === "string" && (newType === "say" || newType === "narrate")) {
        fresh.text = oldNode.text;
      }
      if (typeof extraPatch === "function") extraPatch(fresh, oldNode);
      state.story.script[idx] = fresh;
      refreshFingerprint(idx);
      history.push(snapshot(`转换为 ${newType}`), `转换为 ${newType}`);
      emit("structureChange");
      return true;
    },
  };
}
