// REST API client for SenrenBanka Story Editor local server (127.0.0.1)

async function requestJson(url, opts = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
    ...opts,
  });
  let data = null;
  try {
    data = await res.json();
  } catch {
    data = { error: `HTTP ${res.status}` };
  }
  if (!res.ok) {
    const err = new Error(data.error || `HTTP ${res.status}`);
    err.status = res.status;
    err.payload = data;
    throw err;
  }
  return data;
}

export const api = {
  health: () => requestJson("/api/health"),
  listStories: () => requestJson("/api/stories"),
  createStory: (payload) =>
    requestJson("/api/stories", { method: "POST", body: JSON.stringify(payload) }),
  duplicateStory: (storyId, newId, title = "") =>
    requestJson(`/api/stories/${encodeURIComponent(storyId)}/duplicate`, {
      method: "POST",
      body: JSON.stringify({ newId, title }),
    }),
  deleteStory: (storyId) =>
    requestJson(`/api/stories/${encodeURIComponent(storyId)}`, { method: "DELETE" }),
  loadStory: (storyId) => requestJson(`/api/stories/${encodeURIComponent(storyId)}`),
  saveStory: (storyId, story, editor) =>
    requestJson(`/api/stories/${encodeURIComponent(storyId)}`, {
      method: "PUT",
      body: JSON.stringify({ story, editor }),
    }),
  saveEditorMeta: (storyId, editor) =>
    requestJson(`/api/stories/${encodeURIComponent(storyId)}/editor`, {
      method: "PUT",
      body: JSON.stringify({ editor }),
    }),
  validateStory: (storyId, story) =>
    requestJson(`/api/stories/${encodeURIComponent(storyId)}/validate`, {
      method: "POST",
      body: JSON.stringify({ story }),
    }),
  getCatalog: (params = {}) => {
    const sp = new URLSearchParams();
    for (const [k, v] of Object.entries(params)) {
      if (v !== undefined && v !== null && v !== "") sp.set(k, v);
    }
    const qs = sp.toString();
    return requestJson(`/api/assets/catalog${qs ? `?${qs}` : ""}`);
  },
  queryAssets: (params = {}) => {
    const sp = new URLSearchParams();
    for (const [k, v] of Object.entries(params)) {
      if (v !== undefined && v !== null && v !== "") sp.set(k, String(v));
    }
    const qs = sp.toString();
    return requestJson(`/api/assets${qs ? `?${qs}` : ""}`);
  },
  getAssetCategories: (storyId = "") =>
    requestJson(`/api/assets/categories${storyId ? `?storyId=${encodeURIComponent(storyId)}` : ""}`),
  getAssetById: (assetId, storyId = "") =>
    requestJson(`/api/assets/${encodeURIComponent(assetId)}${storyId ? `?storyId=${encodeURIComponent(storyId)}` : ""}`),
  listCharacters: (storyId = "") =>
    requestJson(`/api/assets/characters${storyId ? `?storyId=${encodeURIComponent(storyId)}` : ""}`),
  getCharacterDetail: (characterId, storyId = "") =>
    requestJson(`/api/assets/characters/${encodeURIComponent(characterId)}${storyId ? `?storyId=${encodeURIComponent(storyId)}` : ""}`),
  getFavorites: (storyId = "") =>
    requestJson(`/api/assets/favorites${storyId ? `?storyId=${encodeURIComponent(storyId)}` : ""}`),
  addFavorite: (assetId, storyId = "") =>
    requestJson("/api/assets/favorites", { method: "POST", body: JSON.stringify({ assetId, storyId }) }),
  removeFavorite: (assetId, storyId = "") =>
    requestJson(`/api/assets/favorites/${encodeURIComponent(assetId)}${storyId ? `?storyId=${encodeURIComponent(storyId)}` : ""}`, { method: "DELETE" }),
  getRecent: () => requestJson("/api/assets/recent"),
  recordRecent: (kind, item) =>
    requestJson("/api/assets/recent", { method: "POST", body: JSON.stringify({ kind, item }) }),
  getPreviewStatus: () => requestJson("/api/assets/preview/status"),
  getOfficialStatus: () => requestJson("/api/official/status"),
  getModStatus: () => requestJson("/api/mod/status"),
  setModEnabled: (enabled) =>
    requestJson("/api/mod/toggle", { method: "POST", body: JSON.stringify({ enabled: Boolean(enabled) }) }),
  ensurePreviewBridge: (allowLaunch = true) =>
    requestJson("/api/assets/preview/ensure", { method: "POST", body: JSON.stringify({ allowLaunch: Boolean(allowLaunch) }) }),
  shutdownPreviewBridge: () =>
    requestJson("/api/assets/preview/shutdown", { method: "POST", body: "{}" }),
  syncOfficialAssets: () => requestJson("/api/official/sync", { method: "POST", body: "{}" }),
  queryOfficialAssets: (params = {}) => {
    const sp = new URLSearchParams();
    for (const [k, v] of Object.entries(params)) {
      if (v !== undefined && v !== null && v !== "") sp.set(k, String(v));
    }
    const qs = sp.toString();
    return requestJson(`/api/official/assets${qs ? `?${qs}` : ""}`);
  },
  listOfficialCharacters: () => requestJson("/api/official/characters"),
  getOfficialCharacterDetail: (characterId) =>
    requestJson(`/api/official/characters/${encodeURIComponent(characterId)}`),
  requestStagePreview: (stage) =>
    requestJson("/api/preview/stage", {
      method: "POST",
      body: JSON.stringify({ stage }),
    }),
  requestImagePreview: (assetId, storyId = "", options = {}, officialVerified = false) =>
    requestJson("/api/assets/preview/image", {
      method: "POST",
      body: JSON.stringify({ assetId, storyId, options, officialVerified }),
    }),
  requestThumbnailsBatch: (assetIds, options = {}, storyId = "") =>
    requestJson("/api/assets/preview/thumbs", {
      method: "POST",
      body: JSON.stringify({ assetIds, options, storyId }),
    }),
  requestAudioPreview: (action, payload = {}) =>
    requestJson("/api/assets/preview/audio", {
      method: "POST",
      body: JSON.stringify({ action, ...payload }),
    }),
  runSteamPreviewTest: (payload) =>
    requestJson("/api/preview/steam/run", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getLastSteamPreviewReport: () => requestJson("/api/preview/steam/last-report"),
  getCustomAssetSpec: () => requestJson("/api/assets/custom/spec"),
  getCustomAssets: (params = {}) => {
    const sp = new URLSearchParams();
    for (const [k, v] of Object.entries(params)) {
      if (v !== undefined && v !== null && v !== "") sp.set(k, String(v));
    }
    const qs = sp.toString();
    return requestJson(`/api/assets/custom${qs ? `?${qs}` : ""}`);
  },
  importCustomAssets: (payload) =>
    requestJson("/api/assets/custom/import", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateCustomAssetMeta: (payload) =>
    requestJson("/api/assets/custom/meta", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteCustomAsset: (relPath) =>
    requestJson(`/api/assets/custom/file?path=${encodeURIComponent(relPath)}`, {
      method: "DELETE",
    }),
  listCustomCharacters: () => requestJson("/api/assets/custom/characters"),
  upsertCustomCharacter: (payload) =>
    requestJson("/api/assets/custom/characters", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteCustomCharacter: (charId) =>
    requestJson(`/api/assets/custom/characters/${encodeURIComponent(charId)}`, {
      method: "DELETE",
    }),
};
