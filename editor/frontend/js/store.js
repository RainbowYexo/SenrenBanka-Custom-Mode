// Centralized reactive state store for Stage 5-1 editor

export function nodeLayoutKey(node, idx) {
  if (node && typeof node.id === "string" && node.id.trim() !== "") return node.id.trim();
  return `idx_${idx}`;
}

export function createStore() {
  const listeners = new Set();

  const state = {
    stories: [],
    storyId: "",
    story: null,
    editor: null,
    hasBom: true,
    editorExists: false,
    validation: null,
    selectedIndex: null,
    dirtyStory: false,
    dirtyEditor: false,
    zoom: 1.0,
    canvasSearch: "",
    diagTab: "diagnostics", // diagnostics | json | vars | assets
    jsonView: "node",       // node | story | editor
    catalog: { total: 0, filtered: 0, countsByType: {}, countsByStatus: {}, characters: [], items: [] },
    customAssets: { total: 0, items: [] },
    assetFilter: { type: "", status: "", q: "" },
  };

  function emit(reason = "update") {
    for (const fn of listeners) fn(state, reason);
  }

  return {
    state,
    subscribe(fn) {
      listeners.add(fn);
      return () => listeners.delete(fn);
    },
    emit,
    getSelectedNode() {
      if (!state.story || !Array.isArray(state.story.script)) return null;
      if (state.selectedIndex === null || state.selectedIndex < 0 || state.selectedIndex >= state.story.script.length) {
        return null;
      }
      return state.story.script[state.selectedIndex];
    },
    selectNode(idx, reason = "selection") {
      if (!state.story || !Array.isArray(state.story.script)) return;
      if (idx !== null && (idx < 0 || idx >= state.story.script.length)) return;
      state.selectedIndex = idx;
      emit(reason);
    },
    updateNode(idx, patchFn, reason = "nodeEdit") {
      if (!state.story || !Array.isArray(state.story.script)) return;
      const node = state.story.script[idx];
      if (!node) return;
      patchFn(node);
      state.dirtyStory = true;
      emit(reason);
    },
    updateNodePosition(idx, x, y, silent = false) {
      if (!state.story || !state.editor) return;
      const node = state.story.script[idx];
      if (!node) return;
      const key = nodeLayoutKey(node, idx);
      if (!state.editor.nodes) state.editor.nodes = {};
      state.editor.nodes[key] = {
        ...(state.editor.nodes[key] || { collapsed: false }),
        x: Math.round(x),
        y: Math.round(y),
      };
      state.dirtyEditor = true;
      if (!silent) emit("layout");
    },
    autoArrange() {
      if (!state.story || !state.editor) return;
      const script = state.story.script || [];
      const nodesMeta = {};
      let colX = 80;
      let curY = 60;
      const colW = 340;
      const rowH = 112;
      script.forEach((node, idx) => {
        if (node.type === "label" && idx > 0 && curY > 680) {
          colX += colW;
          curY = 60;
        }
        nodesMeta[nodeLayoutKey(node, idx)] = {
          ...(state.editor.nodes?.[nodeLayoutKey(node, idx)] || { collapsed: false }),
          x: colX,
          y: curY,
        };
        curY += rowH;
      });
      state.editor.nodes = nodesMeta;
      state.dirtyEditor = true;
      emit("layout");
    },
  };
}
