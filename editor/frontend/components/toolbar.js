// Top toolbar component (Stage 5-2)

function esc(s) {
  return String(s ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

export function mountToolbar(el, store, actions) {
  function render() {
    const st = store.state;
    const opts = st.stories
      .map((s) => `<option value="${esc(s.id)}" ${s.id === st.storyId ? "selected" : ""}>${esc(s.id)} — ${esc(s.title)}</option>`)
      .join("");
    const dirty = st.dirtyStory || st.dirtyEditor;
    const dirtyLabel = st.dirtyStory && st.dirtyEditor
      ? "剧情+布局未保存"
      : st.dirtyStory
        ? "剧情未保存"
        : st.dirtyEditor
          ? "仅布局未保存"
          : "已同步";
    const bomBadge = st.story
      ? `<span class="badge ${st.hasBom ? "badge-ok" : "badge-warn"}" title="story.json 编码状态">${st.hasBom ? "UTF-8 BOM" : "无 BOM"}</span>`
      : "";
    const dirtyBadge = dirty
      ? `<span id="dirty-badge" class="badge badge-dirty">${dirtyLabel}</span>`
      : `<span id="dirty-badge" class="badge badge-ok">已同步</span>`;

    const canUndo = store.history.canUndo();
    const canRedo = store.history.canRedo();
    const undoTip = canUndo ? `撤销：${store.history.getUndoLabel()} (Ctrl+Z)` : "无可撤销操作";
    const redoTip = canRedo ? `重做：${store.history.getRedoLabel()} (Ctrl+Y)` : "无可重做操作";

    el.innerHTML = `
      <div class="brand">
        <span>SenrenBanka Story Editor</span>
        <span class="brand-sub">v0.6.0</span>
      </div>
      <div class="toolbar-group">
        <select id="story-select" title="选择剧情项目">${opts || '<option value="">无可用剧情</option>'}</select>
        <button id="btn-new" class="btn">新建项目</button>
        <button id="btn-dup-story" class="btn" ${!st.story ? "disabled" : ""} title="克隆当前剧情为独立副本">复制副本</button>
        <button id="btn-reload" class="btn">打开/刷新</button>
        <button id="btn-save" class="btn btn-primary" ${!st.story ? "disabled" : ""}>保存 (Ctrl+S)</button>
      </div>
      <div class="toolbar-group">
        <button id="btn-undo" class="btn" ${canUndo ? "" : "disabled"} title="${esc(undoTip)}">撤销</button>
        <button id="btn-redo" class="btn" ${canRedo ? "" : "disabled"} title="${esc(redoTip)}">重做</button>
      </div>
      <div class="toolbar-group">
        <button id="btn-import" class="btn">导入 JSON</button>
        <button id="btn-export" class="btn" ${!st.story ? "disabled" : ""}>导出 JSON</button>
        <button id="btn-validate" class="btn" ${!st.story ? "disabled" : ""}>检查错误</button>
        <button id="btn-asset-studio" class="btn" title="打开原版素材浏览器（三栏工作室）">素材库</button>
        <button id="btn-preview" class="btn btn-primary" ${!st.story ? "disabled" : ""} title="打开 Web 模拟预览与调试器">运行预览</button>
        <button id="btn-gametest" class="btn">游戏测试</button>
      </div>
      <div class="toolbar-group">
        ${bomBadge}
        ${dirtyBadge}
      </div>
    `;

    el.querySelector("#story-select")?.addEventListener("change", (e) => {
      if (e.target.value) actions.openStory(e.target.value);
    });
    el.querySelector("#btn-new")?.addEventListener("click", () => actions.showNewStoryModal());
    el.querySelector("#btn-dup-story")?.addEventListener("click", () => actions.showDuplicateStoryModal());
    el.querySelector("#btn-reload")?.addEventListener("click", () => actions.reloadCurrent());
    el.querySelector("#btn-save")?.addEventListener("click", () => actions.saveCurrent());
    el.querySelector("#btn-undo")?.addEventListener("click", () => actions.undo());
    el.querySelector("#btn-redo")?.addEventListener("click", () => actions.redo());
    el.querySelector("#btn-import")?.addEventListener("click", () => actions.triggerImport());
    el.querySelector("#btn-export")?.addEventListener("click", () => actions.exportStoryJson());
    el.querySelector("#btn-validate")?.addEventListener("click", () => actions.runValidate());
    el.querySelector("#btn-asset-studio")?.addEventListener("click", () => actions.openAssetStudio?.(""));
    el.querySelector("#btn-preview")?.addEventListener("click", () => actions.openPreview?.(null));
    el.querySelector("#btn-gametest")?.addEventListener("click", () => actions.showGameTestModal());
  }

  store.subscribe((_s, reason) => {
    if (reason === "layoutDrag" || reason === "viewportPan") return;
    render();
  });
  render();
}
