// Web Preview Bridge: reuses Stage 5-3 controlled KiriKiriZ preview bridge when online,
// falls back honestly to labeled simulation placeholders when offline or metadata_only.
import { api } from "../api.js";

export function createPreviewBridge(store) {
  const imageCache = new Map(); // cacheKey -> { ok, url, width, height, hasAlpha, fallbackReason }
  let audioSyncEnabled = false;

  function _findCatalogByPath(storagePath) {
    if (!storagePath) return null;
    const norm = String(storagePath).replaceAll("\\", "/");
    return (store.state.catalog?.items || []).find((it) => String(it.storagePath || "").replaceAll("\\", "/") === norm) || null;
  }

  function _findCharStandAsset(charId) {
    if (!charId) return null;
    const items = store.state.catalog?.items || [];
    return items.find((it) => it.assetType === "character_stand" && it.characterId === charId && it.verificationStatus !== "metadata_only")
      || items.find((it) => it.assetType === "character_stand" && it.characterId === charId)
      || null;
  }

  function isBridgeLive() {
    return Boolean(store.state.previewBridge?.online && store.state.uiPrefs?.bridgeEnabled !== false);
  }

  return {
    get audioSyncEnabled() { return audioSyncEnabled; },
    setAudioSync(enabled) { audioSyncEnabled = Boolean(enabled); },
    clearCache() { imageCache.clear(); },

    async resolveSceneImage(scene) {
      if (!scene?.src) return { ok: false, fallbackReason: scene?.color ? "纯色背景" : "未设置背景" };
      if (scene.source === "custom") {
        return { ok: true, url: `/api/assets/custom/file?path=${encodeURIComponent(scene.src)}`, isCustom: true };
      }
      const key = `scene:${scene.src}:${scene.diff || ""}`;
      if (imageCache.has(key)) return imageCache.get(key);

      const entry = _findCatalogByPath(scene.src);
      if (!entry) {
        return { ok: false, fallbackReason: `未索引原版路径: ${scene.src}` };
      }
      if (!isBridgeLive()) {
        if (entry.verificationStatus === "metadata_only") {
          return { ok: false, fallbackReason: `仅索引（桥接连接后自动解锁）` };
        }
        return { ok: false, fallbackReason: `KiriKiriZ 预览桥接离线（模拟占位）` };
      }
      try {
        const res = await api.requestImagePreview(entry.assetId, store.state.storyId || "", {
          diff: scene.diff || "",
          maxW: 1280,
          maxH: 720,
        }, true);
        if (res?.ok) {
          const out = { ok: true, url: res.url, width: res.width, height: res.height };
          imageCache.set(key, out);
          return out;
        }
        return { ok: false, fallbackReason: res?.reason || "桥接渲染失败" };
      } catch (err) {
        return { ok: false, fallbackReason: err.message };
      }
    },

    async resolveCharacterImage(charState) {
      if (!charState?.charId) return { ok: false, fallbackReason: "缺少 charId" };
      const storyChar = store.state.story?.characters?.[charState.charId];
      const customChar = (store.state.customCharacters || []).find((c) => c.id === charState.charId);
      if (charState.source === "custom" || storyChar?.source === "custom" || (!store.state.officialCharacters?.some((c) => c.characterId === charState.charId) && customChar)) {
        const dress = charState.dress || storyChar?.defaultDress || customChar?.defaultDress || "default";
        const expr = charState.expression || storyChar?.defaultExpression || customChar?.defaultExpression || "normal";
        const customSrc = charState.src
          || storyChar?.dresses?.[dress]?.[expr]
          || storyChar?.dresses?.[dress]?.normal
          || storyChar?.dresses?.default?.[expr]
          || storyChar?.dresses?.default?.normal
          || storyChar?.image
          || customChar?.dresses?.[dress]?.[expr]
          || customChar?.dresses?.[dress]?.normal
          || customChar?.image
          || "";
        if (customSrc) {
          return { ok: true, url: `/api/assets/custom/file?path=${encodeURIComponent(customSrc)}`, isCustom: true };
        }
      }
      const offChar = (store.state.officialCharacters || []).find((c) => c.characterId === charState.charId);
      const standSpec = storyChar?.stand || offChar?.standSpec;
      const dressVal = standSpec?.dresses?.[charState.dress] || charState.dress || standSpec?.defaultDress || "";
      const faceVal = standSpec?.expressions?.[charState.expression] || charState.expression || standSpec?.defaultFace || "01";
      const key = `char:${charState.charId}:${dressVal}:${faceVal}`;
      if (imageCache.has(key)) return imageCache.get(key);

      const entry = _findCharStandAsset(charState.charId);
      if (!entry) return { ok: false, fallbackReason: `未索引角色立绘: ${charState.charId}` };
      if (!isBridgeLive()) {
        return { ok: false, fallbackReason: `桥接离线` };
      }

      try {
        const res = await api.requestImagePreview(entry.assetId, store.state.storyId || "", {
          costume: dressVal,
          face: faceVal,
          ...(standSpec ? { standSpec } : {}),
        }, true);
        if (res?.ok) {
          const out = { ok: true, url: res.url, width: res.width, height: res.height, hasAlpha: res.hasAlpha };
          imageCache.set(key, out);
          return out;
        }
        return { ok: false, fallbackReason: res?.reason || "立绘渲染失败" };
      } catch (err) {
        return { ok: false, fallbackReason: err.message };
      }
    },

    async syncAudioIfEnabled(bgmState) {
      if (!audioSyncEnabled || !store.state.previewBridge?.online) return;
      if (bgmState?.state === "stopped") {
        try { await api.requestAudioPreview("stop", {}); } catch {}
        return;
      }
      if (bgmState?.state === "paused") {
        try { await api.requestAudioPreview("pause", {}); } catch {}
        return;
      }
      if (bgmState?.state === "playing" && bgmState.src) {
        const entry = _findCatalogByPath(bgmState.src);
        if (entry) {
          try { await api.requestAudioPreview("play", { assetId: entry.assetId, volume: bgmState.volume ?? 65, loop: bgmState.loop, officialVerified: true }); } catch {}
        }
      }
    },

    async runSteamTest(storyData, sourceStoryId, routeChoices = [0, 0]) {
      return api.runSteamPreviewTest({ story: storyData, sourceStoryId, routeChoices });
    },

    async getLastSteamReport() {
      return api.getLastSteamPreviewReport();
    },
  };
}
