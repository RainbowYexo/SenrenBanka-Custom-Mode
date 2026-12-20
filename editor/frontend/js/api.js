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
  getCustomAssets: () => requestJson("/api/assets/custom"),
};
