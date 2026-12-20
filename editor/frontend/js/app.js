// Main bootstrap for SenrenBanka Story Editor (Stage 5-1)
import { api } from "./api.js";
import { createStore } from "./store.js";
import { mountToolbar } from "../components/toolbar.js";
import { mountAssetBrowser } from "../components/asset_browser.js";
import { mountNodeWorkspace } from "../components/node_workspace.js";
import { mountPropertyPanel } from "../components/property_panel.js";
import { mountDiagnosticsPanel } from "../components/diagnostics_panel.js";

const store = createStore();
const toastContainer = document.getElementById("toast-container");
const modalBackdrop = document.getElementById("modal-backdrop");
const modalDialog = document.getElementById("modal-dialog");
const importInput = document.getElementById("import-json-input");

function toast(msg, kind = "info") {
  const el = document.createElement("div");
  el.className = `toast toast-${kind}`;
  el.textContent = msg;
  toastContainer.appendChild(el);
  setTimeout(() => el.remove(), 3200);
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
    store.state.storyId = data.storyId;
    store.state.story = data.story;
    store.state.editor = data.editor;
    store.state.hasBom = data.hasBom;
    store.state.editorExists = data.editorExists;
    store.state.validation = data.validation;
    store.state.dirtyStory = false;
    store.state.dirtyEditor = false;
    store.state.zoom = data.editor?.viewport?.zoom || 1.0;
    store.state.selectedIndex = data.story?.script?.length > 0 ? 0 : null;
    store.emit("storyLoaded");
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
      st.dirtyEditor = false;
      store.emit("validation");
      toast("已保存 story.editor.json（未改动 story.json）", "ok");
      return;
    }
    const res = await api.saveStory(st.storyId, st.story, st.editor);
    st.hasBom = res.hasBom;
    st.editorExists = res.editorSaved;
    st.validation = res.validation;
    st.dirtyStory = false;
    st.dirtyEditor = false;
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

function showGameTestModal() {
  const sid = store.state.storyId || "demo";
  openModal(`
    <h3 class="modal-title">Steam 正版游戏测试工作流</h3>
    <p style="font-size:12px;color:var(--text-muted);line-height:1.5;margin:0 0 8px 0;">
      编辑器与 Steam 游戏共享同一份 <code>SenrenBankaCustomMod/stories/${sid}/story.json</code>（UTF-8 BOM），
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
  // Export pure runtime story.json WITH UTF-8 BOM (\uFEFF)
  const text = "\uFEFF" + JSON.stringify(store.state.story, null, 2) + "\n";
  const blob = new Blob([text], { type: "application/json;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `${store.state.storyId || "story"}.json`;
  a.click();
  URL.revokeObjectURL(a.href);
  toast("已导出带 UTF-8 BOM 的纯运行时 story.json", "ok");
}

importInput.addEventListener("change", async () => {
  const file = importInput.files?.[0];
  importInput.value = "";
  if (!file) return;
  try {
    const raw = (await file.text()).replace(/^\uFEFF/, "");
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object" || !Array.isArray(parsed.script)) {
      throw new Error("无效的 story.json（缺少 script 数组）");
    }
    store.state.story = parsed;
    store.state.dirtyStory = true;
    store.state.selectedIndex = parsed.script.length > 0 ? 0 : null;
    await runValidate();
    store.emit("storyLoaded");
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
  showNewStoryModal,
  showGameTestModal,
  exportStoryJson,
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
      }, "assetApplied");
      toast(`已填入 say.voice：${path}`, "ok");
    } else if (["background", "audio", "sound", "voice", "transition", "character"].includes(node.type)) {
      store.updateNode(store.state.selectedIndex, (n) => {
        n.src = path;
        n.source = source;
      }, "assetApplied");
      toast(`已填入 ${node.type}.src：${path}`, "ok");
    } else {
      toast(`节点类型 ${node.type} 不接受素材路径`, "warn");
    }
  },
};

// Keyboard shortcut Ctrl+S
window.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") {
    e.preventDefault();
    saveCurrent();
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
  store
);
mountDiagnosticsPanel(
  document.getElementById("diag-tabs"),
  document.getElementById("diag-body"),
  store
);

// Initial load
(async () => {
  try {
    await refreshCatalog();
    await refreshCustomAssets();
    await refreshStoryList();
    if (store.state.stories.length > 0) {
      const preferred = store.state.stories.find((s) => s.id === "demo") || store.state.stories[0];
      await openStory(preferred.id);
    }
  } catch (err) {
    toast(`初始化失败：${err.message}`, "error");
  }
})();
