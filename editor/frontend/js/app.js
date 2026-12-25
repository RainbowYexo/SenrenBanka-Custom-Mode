// Main bootstrap for SenrenBanka Studio (LetsGal Studio Workbench UI, v0.7.0)
import { api } from "./api.js";
import { getNodeLabels, sanitizeExportStory } from "./graph_model.js";
import { createStore } from "./store.js";
import { mountTopNav } from "../components/top_nav.js";
import { mountScriptWorkspace } from "../components/script_workspace.js";
import { mountAssetsWorkspace } from "../components/assets_workspace.js";
import { mountNarrativeMap } from "../components/narrative_map.js";
import { mountDebugWorkspace } from "../components/debug_workspace.js";
import { mountSettingsWorkspace } from "../components/settings_workspace.js";
import { mountInspectorDrawer } from "../components/inspector_drawer.js";
import { mountCommandPalette } from "../components/command_palette.js";
import { esc } from "./utils.js";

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

// Theme & UI Scale Applier
function applyUiPrefs() {
  const prefs = store.state.uiPrefs || {};
  const mode = prefs.themeMode || "dark";
  const resolved = mode === "system"
    ? (window.matchMedia?.("(prefers-color-scheme: light)").matches ? "light" : "dark")
    : mode;
  document.documentElement.dataset.theme = resolved;
  document.documentElement.dataset.palette = prefs.palette || "white_album";
  const scale = Number(prefs.uiScale || 100);
  document.documentElement.style.fontSize = `${Math.round((13 * scale) / 100)}px`;
}

try {
  window.matchMedia?.("(prefers-color-scheme: light)").addEventListener("change", applyUiPrefs);
} catch {}

// Module view switcher
const viewEls = {
  script: document.getElementById("view-script"),
  assets: document.getElementById("view-assets"),
  map: document.getElementById("view-map"),
  debug: document.getElementById("view-debug"),
  settings: document.getElementById("view-settings"),
};

function syncActiveView() {
  const mod = store.state.activeModule || "script";
  for (const [k, el] of Object.entries(viewEls)) {
    el?.classList.toggle("hidden", k !== mod);
  }
}

async function refreshStoryList() {
  const res = await api.listStories();
  store.state.stories = res.stories || [];
}

async function openStory(storyId) {
  try {
    const data = await api.loadStory(storyId);
    store.loadStoryPayload(data);
    await Promise.all([
      refreshFavorites(),
      refreshAssetCategories(),
      refreshAssets(),
    ]);
    toast(`已加载剧情：${data.story.title || data.storyId} (${data.story.script.length} 块)`, "ok");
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
      st.rightDockTab = "diagnostics";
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
    st.rightDockTab = "diagnostics";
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
    const res = await api.getCatalog({});
    store.state.catalog = res;
    store.emit("catalog");
  } catch (err) {
    toast(`读取原版素材索引失败：${err.message}`, "error");
  }
}

async function refreshCustomAssets(params = {}) {
  try {
    const res = await api.getCustomAssets(params);
    store.state.customAssets = res;
    store.state.customCharacters = Array.isArray(res?.characters) ? res.characters : [];
    store.emit("customAssets");
  } catch (err) {
    toast(`读取自定义素材失败：${err.message}`, "error");
  }
}

async function refreshAssetCategories() {
  try {
    store.state.assetCategories = await api.getAssetCategories(store.state.storyId || "");
    const charsRes = await api.listCharacters(store.state.storyId || "");
    store.state.assetCharacters = charsRes.characters || charsRes.items || [];
    store.emit("assets");
  } catch (err) {
    toast(`读取素材分类失败：${err.message}`, "error");
  }
}

let assetsRefreshGen = 0;
async function refreshAssets() {
  const gen = ++assetsRefreshGen;
  try {
    const f = store.state.assetFilter;
    if (f.type === "__custom__") {
      await refreshCustomAssets({ q: f.q || "" });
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
    if (gen !== assetsRefreshGen) return;
    store.state.assetQueryResult = res;
    store.emit("assets");
  } catch (err) {
    if (gen === assetsRefreshGen) toast(`检索素材失败：${err.message}`, "error");
  }
}

async function refreshFavorites() {
  try {
    store.state.favorites = await api.getFavorites(store.state.storyId || "");
    store.emit("favorites");
  } catch {}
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
  } catch {}
}

async function recordRecentAsset(kind, item) {
  try {
    store.state.recent = await api.recordRecent(kind, item);
  } catch {}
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
    const st = await api.getPreviewStatus();
    store.state.previewBridge = st;
    store.emit("bridgeStatus");
    return st;
  } catch {
    store.state.previewBridge = { online: false, state: "offline", stageCapable: false, reason: "无法查询桥接状态" };
    store.emit("bridgeStatus");
    return store.state.previewBridge;
  }
}

let officialPollTimer = null;
let passiveBridgeTimer = null;

async function refreshModStatus() {
  try {
    const ms = await api.getModStatus();
    store.state.modStatus = ms;
    store.emit("modStatus");
    return ms;
  } catch {
    return store.state.modStatus;
  }
}

async function toggleModEnabled(enabled) {
  try {
    const res = await api.setModEnabled(enabled);
    store.state.modStatus = res;
    store.emit("modStatus");
    toast(res.message || (enabled ? "已启用 MOD" : "已禁用 MOD"), res.ok ? "ok" : "error");
    return res;
  } catch (err) {
    toast(`切换 MOD 状态失败：${err.message}`, "error");
    await refreshModStatus();
    return { ok: false, error: err.message };
  }
}

function stopPassiveBridgeWatcher() {
  if (passiveBridgeTimer) {
    clearInterval(passiveBridgeTimer);
    passiveBridgeTimer = null;
  }
}

function startPassiveBridgeWatcher() {
  if (passiveBridgeTimer) return;
  passiveBridgeTimer = setInterval(async () => {
    if (store.state.uiPrefs?.bridgeEnabled === false) return;
    const prevOnline = Boolean(store.state.previewBridge?.online);
    const prevMode = store.state.previewBridge?.mode || "";
    const prevGameRun = Boolean(store.state.previewBridge?.gameRunning);
    try {
      const st = await api.getPreviewStatus();
      const nowOnline = Boolean(st?.online);
      const nowMode = st?.mode || "";
      const nowGameRun = Boolean(st?.gameRunning);
      const changed = (nowOnline !== prevOnline) || (nowMode !== prevMode) || (nowGameRun !== prevGameRun);
      store.state.previewBridge = {
        ...store.state.previewBridge,
        ...st,
        reason: nowOnline ? "" : (st?.reason || ""),
        state: nowOnline ? "online" : (store.state.previewBridge?.state === "starting" ? "starting" : (nowGameRun ? "game_running_no_bridge" : (store.state.uiPrefs?.bridgeAutoLaunch === false ? "waiting_game" : "offline"))),
      };
      if (store.state.modStatus && store.state.modStatus.gameRunning !== nowGameRun) {
        store.state.modStatus = { ...store.state.modStatus, gameRunning: nowGameRun };
        store.emit("modStatus");
      }
      if (changed) {
        store.emit("bridgeStatus");
        if (!prevOnline && nowOnline) {
          toast(
            nowMode === "embedded"
              ? "已自动连接到后台运行中的《千恋＊万花》"
              : "正版《千恋＊万花》实机渲染引擎已就绪",
            "ok"
          );
          if (!store.state.officialStatus?.synced) {
            await syncOfficialCatalogAndRefresh(true);
          } else {
            await refreshAssets();
          }
        }
      }
    } catch {}
  }, 3000);
}

async function setBridgeEnabled(enabled) {
  const on = Boolean(enabled);
  store.setUiPrefs({ bridgeEnabled: on });
  if (!on) {
    if (officialPollTimer) { clearInterval(officialPollTimer); officialPollTimer = null; }
    stopPassiveBridgeWatcher();
    try {
      if (store.state.previewBridge?.online) {
        await api.shutdownPreviewBridge();
      }
    } catch {}
    store.state.previewBridge = {
      ...store.state.previewBridge,
      online: false,
      state: "disabled",
      mode: "",
      stageCapable: false,
      reason: "已在设置中关闭实机渲染桥接（当前使用模拟预览）。",
    };
    store.emit("bridgeStatus");
    toast("已关闭实机渲染桥接（后台运行中的游戏不会被关闭）", "info");
    return;
  }
  startPassiveBridgeWatcher();
  await connectOrEnsureBridge(store.state.uiPrefs?.bridgeAutoLaunch !== false);
}

function setBridgeAutoLaunch(enabled) {
  store.setUiPrefs({ bridgeAutoLaunch: Boolean(enabled) });
  toast(enabled ? "已开启未运行时自动拉起后台渲染引擎" : "已关闭自动拉起（仅在游戏已在后台运行时自动连接）", "info");
}

async function connectOrEnsureBridge(allowLaunch = true) {
  if (store.state.uiPrefs?.bridgeEnabled === false) return { ok: false, state: "disabled" };
  try {
    const ens = await api.ensurePreviewBridge(allowLaunch);
    store.state.previewBridge = {
      ...store.state.previewBridge,
      ...ens,
      reason: ens.online ? "" : (ens.reason || ""),
      state: ens.state || (ens.online ? "online" : "offline"),
      online: Boolean(ens.online),
    };
    store.emit("bridgeStatus");
    if (ens.online) {
      toast(
        ens.mode === "embedded"
          ? "已自动连接到后台运行中的《千恋＊万花》"
          : "正版《千恋＊万花》实机渲染引擎已就绪",
        "ok"
      );
      if (!store.state.officialStatus?.synced) {
        await syncOfficialCatalogAndRefresh(false);
      }
    } else if (ens.state === "starting") {
      toast("检测到正版《千恋＊万花》，正在自动启动后台实机渲染引擎...", "info");
      pollBridgeUntilOnline();
    } else if (ens.state === "game_running_no_bridge") {
      toast(ens.reason || "后台游戏未加载 MOD 桥接", "warn");
    } else if (ens.state === "waiting_game") {
      toast("已开启被动连接：在后台运行游戏后将自动接入", "info");
    }
    return ens;
  } catch (err) {
    return { ok: false, error: err.message };
  }
}

async function disconnectBridgeNow() {
  if (officialPollTimer) { clearInterval(officialPollTimer); officialPollTimer = null; }
  try {
    const res = await api.shutdownPreviewBridge();
    store.state.previewBridge = {
      ...store.state.previewBridge,
      online: false,
      state: "offline",
      mode: "",
      stageCapable: false,
      reason: res?.detached ? "已从后台运行中的游戏断开（游戏保持运行）。" : "后台渲染引擎已停止。",
    };
    store.emit("bridgeStatus");
    toast(res?.detached ? "已断开桥接（运行中的游戏未被关闭）" : "已停止后台渲染引擎", "info");
  } catch (err) {
    toast(`断开失败：${err.message}`, "error");
  }
}

async function syncOfficialCatalogAndRefresh(silent = false) {
  try {
    const res = await api.syncOfficialAssets();
    if (res?.ok) {
      store.state.officialStatus = {
        ...store.state.officialStatus,
        synced: true,
        syncedAt: res.syncedAt || "",
        verifiedPathCount: res.verifiedPathCount || 0,
        characterCount: res.characterCount || 0,
      };
      store.state.officialCharacters = res.characters || [];
      await refreshAssets();
      store.emit("officialStatus");
      if (!silent) {
        toast(`已自动引入正版《千恋＊万花》官方素材：${res.verifiedPathCount} 项路径、${res.characterCount} 名角色`, "ok");
      }
    }
  } catch {}
}

function pollBridgeUntilOnline() {
  if (officialPollTimer) clearInterval(officialPollTimer);
  let tries = 0;
  officialPollTimer = setInterval(async () => {
    tries += 1;
    if (tries > 40 || store.state.uiPrefs?.bridgeEnabled === false) {
      clearInterval(officialPollTimer);
      officialPollTimer = null;
      return;
    }
    const st = await refreshPreviewStatus();
    if (st?.online) {
      clearInterval(officialPollTimer);
      officialPollTimer = null;
      toast("正版《千恋＊万花》实机渲染引擎已自动就绪", "ok");
      await syncOfficialCatalogAndRefresh(false);
    }
  }, 1500);
}

async function initOfficialIntegration() {
  try {
    const off = await api.getOfficialStatus();
    store.state.officialStatus = off;
    if (off?.mod) {
      store.state.modStatus = off.mod;
      store.emit("modStatus");
    } else {
      await refreshModStatus();
    }
    if (off?.bridge) {
      store.state.previewBridge = {
        ...store.state.previewBridge,
        ...off.bridge,
      };
    }
    if (off?.synced) {
      const chRes = await api.listOfficialCharacters();
      if (chRes?.ok) store.state.officialCharacters = chRes.characters || [];
    }
    store.emit("officialStatus");

    const bridgeAllowed = store.state.uiPrefs?.bridgeEnabled !== false;
    if (!bridgeAllowed) {
      store.state.previewBridge = {
        ...store.state.previewBridge,
        online: false,
        state: "disabled",
        reason: "已在设置中关闭实机渲染桥接。",
      };
      store.emit("bridgeStatus");
      return;
    }

    startPassiveBridgeWatcher();

    if (off?.install?.verified && off?.install?.cfuExists) {
      if (off?.bridge?.online) {
        if (!off?.synced) {
          await syncOfficialCatalogAndRefresh(false);
        }
      } else {
        const allowLaunch = store.state.uiPrefs?.bridgeAutoLaunch !== false;
        await connectOrEnsureBridge(allowLaunch);
      }
    }
  } catch {
    // Non-fatal fallback to simulation mode
  }
}

function bindAssetInteractive(asset) {
  const idx = store.state.selectedIndex;
  if (idx === null || idx === undefined || !store.getSelectedNode()) {
    toast("请先选中一个目标剧本块", "warn");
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
    <div class="form-row"><label>剧情 ID（英文/数字/下划线/短横线）</label><input id="new-id" type="text" placeholder="my_story_01" /></div>
    <div class="form-row"><label>剧情标题</label><input id="new-title" type="text" placeholder="我的原创故事" /></div>
    <div class="form-row"><label>作者（可选）</label><input id="new-author" type="text" placeholder="Author" /></div>
    <div class="form-row"><label>简介（可选）</label><textarea id="new-desc" placeholder="故事简介..."></textarea></div>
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
    <div class="form-row"><label>新剧情 ID</label><input id="dup-id" type="text" value="${esc(srcId)}_copy" /></div>
    <div class="form-row"><label>新剧情标题</label><input id="dup-title" type="text" value="${esc(store.state.story?.title || srcId)}（副本）" /></div>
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

function showDeleteStoryModal(storyId = null) {
  const targetId = String(storyId || store.state.storyId || "").trim();
  if (!targetId) {
    toast("当前没有可删除的剧情项目", "warn");
    return;
  }
  if (targetId === "demo") {
    toast("内置演示剧本 demo 受保护，不可删除", "warn");
    return;
  }
  const meta = (store.state.stories || []).find((s) => s.id === targetId);
  const displayTitle = meta?.title || (store.state.storyId === targetId ? store.state.story?.title : "") || targetId;
  openModal(`
    <h3 class="modal-title" style="color:var(--err);">删除自定义剧情项目</h3>
    <p style="font-size:12.5px;color:var(--text);line-height:1.55;margin:0 0 8px 0;">
      确定要永久删除剧情 <strong>${esc(displayTitle)}</strong>（<code>${esc(targetId)}</code>）吗？
    </p>
    <p style="font-size:11.5px;color:var(--text-muted);line-height:1.5;margin:0;">
      此操作将删除 <code>SenrenBankaCustomMod/stories/${esc(targetId)}/</code> 目录及其中的剧本、布局与备份，并从 <code>manifest.json</code> 注销，<strong>不可恢复</strong>。
    </p>
    <div class="modal-footer">
      <button id="modal-cancel" class="btn">取消</button>
      <button id="modal-del-story-ok" class="btn btn-danger">确认永久删除</button>
    </div>
  `);
  modalDialog.querySelector("#modal-cancel").addEventListener("click", closeModal);
  modalDialog.querySelector("#modal-del-story-ok").addEventListener("click", async () => {
    const okBtn = modalDialog.querySelector("#modal-del-story-ok");
    if (okBtn) okBtn.disabled = true;
    try {
      await api.deleteStory(targetId);
      closeModal();
      const deletingCurrent = store.state.storyId === targetId;
      await refreshStoryList();
      if (deletingCurrent) {
        if (store.state.stories.length > 0) {
          const fallback = store.state.stories.find((s) => s.id === "demo") || store.state.stories[0];
          await openStory(fallback.id);
        } else {
          store.state.storyId = "";
          store.state.story = null;
          store.state.editor = null;
          store.state.validation = null;
          store.state.selectedIndices = [];
          store.emit("storyLoaded");
        }
      } else {
        store.emit("storyMeta");
      }
      toast(`已删除剧情：${targetId}`, "ok");
    } catch (err) {
      if (okBtn) okBtn.disabled = false;
      toast(`删除失败：${err.message}`, "error");
    }
  });
}

function showDeleteImpactModal(indices, refs) {
  const { labels } = getNodeLabels(store.state.story);
  const idxSet = new Set(indices);
  const otherLabels = labels.filter((l) => !idxSet.has(l.index));
  const refRows = refs.map((r) => `
    <div>
      ${r.srcIdx >= 0 ? `块 #${r.srcIdx + 1} (${esc(r.kind)})` : "顶层入口"}
      <code>${esc(r.field)}</code> → <strong>*${esc(r.targetLabel)}</strong>
    </div>
  `).join("");
  const retargetOpts = otherLabels.map((l) => `<option value="${esc(l.label)}">*${esc(l.label)} (#${l.index + 1})</option>`).join("");

  openModal(`
    <h3 class="modal-title">⚠ 删除影响确认（存在 ${refs.length} 处引用）</h3>
    <p style="font-size:12px;color:var(--text-muted);line-height:1.45;margin:0 0 6px 0;">
      选中的节点定义了被以下分支引用的标签。请选择处理方式：
    </p>
    <div class="ref-list">${refRows}</div>
    ${otherLabels.length > 0 ? `<div class="form-row"><label>重定向目标标签（可选）</label><select id="retarget-label-select">${retargetOpts}</select></div>` : ""}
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
    <div class="code-block">1. 点击顶栏「保存 (Ctrl+S)」并确认 0 错误
2. 确保已启用 MOD：
   .\\enable_mod.ps1
3. 通过 Steam 启动游戏：
   Start-Process "steam://rungameid/1144400"
4. 在标题界面按 F9 或点击「自定义模式 (F9)」</div>
    <div class="modal-footer"><button id="modal-ok" class="btn btn-primary">知道了</button></div>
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
    toast("已导出带 UTF-8 BOM 的纯运行时 story.json", "ok");
  } catch (err) {
    toast(`导出失败：${err.message}`, "error");
  }
}

function duplicateSelected() {
  const created = store.duplicateSelected();
  if (created.length > 0) toast(`已复制 ${created.length} 个节点`, "ok");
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

function undo() { if (store.undo()) toast("已撤销", "info"); }
function redo() { if (store.redo()) toast("已重做", "info"); }

importInput.addEventListener("change", async () => {
  const file = importInput.files?.[0];
  importInput.value = "";
  if (!file) return;
  try {
    const raw = (await file.text()).replace(/^\uFEFF/, "");
    store.applyFullStoryJson(JSON.parse(raw));
    await runValidate();
    toast(`已导入 ${file.name}（尚未写入磁盘）`, "warn");
  } catch (err) {
    toast(`导入失败：${err.message}`, "error");
  }
});

let assetsWs = null;
let debugWs = null;
let palette = null;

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
  refreshModStatus,
  toggleModEnabled,
  setBridgeEnabled,
  setBridgeAutoLaunch,
  connectBridgeNow: (allowLaunch = false) => connectOrEnsureBridge(allowLaunch),
  disconnectBridgeNow,
  syncOfficialAssets: () => syncOfficialCatalogAndRefresh(false),
  ensurePreviewBridge: async (allowLaunch = true) => connectOrEnsureBridge(allowLaunch),
  imagePreview: (assetId, options = {}, officialVerified = false) =>
    api.requestImagePreview(assetId, store.state.storyId || "", options, officialVerified),
  thumbsBatch: (assetIds, options = {}) =>
    api.requestThumbnailsBatch(assetIds, options, store.state.storyId || ""),
  getCustomAssetSpec: () => api.getCustomAssetSpec(),
  importCustomAssets: (payload) => api.importCustomAssets(payload),
  updateCustomAssetMeta: (payload) => api.updateCustomAssetMeta(payload),
  deleteCustomAsset: (relPath) => api.deleteCustomAsset(relPath),
  listCustomCharacters: () => api.listCustomCharacters(),
  upsertCustomCharacter: async (payload) => {
    const res = await api.upsertCustomCharacter(payload);
    if (res?.characters) store.state.customCharacters = res.characters;
    await refreshCustomAssets();
    return res;
  },
  deleteCustomCharacter: async (charId) => {
    const res = await api.deleteCustomCharacter(charId);
    if (res?.characters) store.state.customCharacters = res.characters;
    await refreshCustomAssets();
    return res;
  },
  syncCharToStory: (charObj) => {
    if (!charObj?.id) return;
    store.updateStoryCharacters((chars) => {
      const prev = chars[charObj.id] || {};
      chars[charObj.id] = {
        ...prev,
        id: charObj.id,
        name: charObj.name || prev.name || charObj.id,
        source: charObj.source || prev.source || "custom",
        defaultPos: charObj.defaultPos || prev.defaultPos || "center",
        defaultScale: charObj.defaultScale ?? prev.defaultScale ?? 1,
        defaultZ: charObj.defaultZ ?? prev.defaultZ ?? 20,
        ...(charObj.offsetY !== undefined ? { offsetY: Number(charObj.offsetY) } : {}),
        ...(charObj.defaultDress ? { defaultDress: charObj.defaultDress } : {}),
        ...(charObj.defaultExpression ? { defaultExpression: charObj.defaultExpression } : {}),
        ...(charObj.image ? { image: charObj.image } : {}),
        ...(charObj.dresses ? { dresses: JSON.parse(JSON.stringify(charObj.dresses)) } : {}),
        ...(charObj.stand ? { stand: JSON.parse(JSON.stringify(charObj.stand)) } : {}),
      };
    }, `同步角色 ${charObj.id}`);
  },
  audioPreview: (action, payload = {}) => api.requestAudioPreview(action, payload),
  bindAssetInteractive,
  openAssetStudio: (presetType = "") => {
    const map = { character_stand: "characters", background: "scenes", cg: "cg", bgm: "bgm", se: "se", voice: "voice", __custom__: "custom", __favorites__: "favorites", __recent__: "recent" };
    assetsWs?.openSubView(map[presetType] || "overview");
  },
  openPreview: (startIdx = null) => debugWs?.open(startIdx),
  openCommandPalette: () => palette?.open(),
  showNewStoryModal,
  showDuplicateStoryModal,
  showDeleteStoryModal,
  showDeleteImpactModal,
  showGameTestModal,
  exportStoryJson,
  duplicateSelected,
  requestDeleteSelection,
  undo,
  redo,
  triggerImport: () => importInput.click(),
  async copyText(txt) {
    try { await navigator.clipboard.writeText(txt); toast(`已复制：${txt}`, "ok"); }
    catch { toast(`路径：${txt}`, "info"); }
  },
  applyAssetToNode(path, source) {
    const node = store.getSelectedNode();
    if (!node) { toast("请先选中一个节点", "warn"); return; }
    if (node.type === "say") {
      store.updateNode(store.state.selectedIndex, (n) => { n.voice = path; n.voiceSource = source; }, "assetApplied", null, "填入语音素材");
      toast(`已填入 say.voice：${path}`, "ok");
    } else if (["background", "audio", "sound", "voice", "transition", "character"].includes(node.type)) {
      store.updateNode(store.state.selectedIndex, (n) => { n.src = path; n.source = source; }, "assetApplied", null, "填入素材路径");
      toast(`已填入 ${node.type}.src：${path}`, "ok");
    } else {
      toast(`节点类型 ${node.type} 不接受素材路径`, "warn");
    }
  },
};

// Global keyboard shortcuts
window.addEventListener("keydown", (e) => {
  const tag = document.activeElement?.tagName || "";
  const inText = tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT";
  const mod = e.ctrlKey || e.metaKey;
  const k = e.key.toLowerCase();

  if (mod && k === "s") { e.preventDefault(); saveCurrent(); return; }
  if (mod && k === "k") { e.preventDefault(); palette?.open(); return; }
  if (e.key === "F5") { e.preventDefault(); debugWs?.open(null); return; }
  if (!inText && mod && k === "z" && !e.shiftKey) { e.preventDefault(); undo(); return; }
  if (!inText && ((mod && k === "y") || (mod && e.shiftKey && k === "z"))) { e.preventDefault(); redo(); return; }
  if (!inText && mod && k === "d" && store.state.activeModule === "map" && store.state.mapSubView === "blueprint") {
    e.preventDefault(); duplicateSelected(); return;
  }
  if (!inText && (e.key === "Delete" || e.key === "Backspace") && store.state.activeModule === "map" && store.state.mapSubView === "blueprint") {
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

// Mount Workbench Shell
applyUiPrefs();
mountTopNav(document.getElementById("top-nav"), document.getElementById("status-bar"), store, actions);
const drawer = mountInspectorDrawer(
  document.getElementById("right-dock-drawer"),
  document.getElementById("right-dock-rail"),
  document.getElementById("right-drawer-resizer"),
  store,
  actions
);
mountScriptWorkspace(viewEls.script, store, actions, (el) => drawer.renderInspectorInto(el));
assetsWs = mountAssetsWorkspace(viewEls.assets, store, actions);
mountNarrativeMap(viewEls.map, store, actions);
debugWs = mountDebugWorkspace(viewEls.debug, store, actions);
mountSettingsWorkspace(viewEls.settings, store, actions);
palette = mountCommandPalette(store, actions);

store.subscribe((_s, reason) => {
  if (reason === "moduleChange") syncActiveView();
  if (reason === "uiPrefs") applyUiPrefs();
});
syncActiveView();

// Initial data load (parallel independent fetches, story-scoped data loads inside openStory)
(async () => {
  try {
    await Promise.all([
      refreshCatalog(),
      refreshCustomAssets(),
      refreshRecent(),
      refreshPreviewStatus(),
      refreshStoryList(),
    ]);
    if (store.state.stories.length > 0) {
      const preferred = store.state.stories.find((s) => s.id === "demo") || store.state.stories[0];
      await openStory(preferred.id);
    } else {
      await Promise.all([refreshFavorites(), refreshAssetCategories(), refreshAssets()]);
    }
    await initOfficialIntegration();
  } catch (err) {
    toast(`初始化失败：${err.message}`, "error");
  }
})();
