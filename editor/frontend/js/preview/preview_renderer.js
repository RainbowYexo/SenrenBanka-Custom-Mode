// 16:9 (1920x1080 proportional) Real KiriKiriZ Live Stage Renderer + Honest Simulation Fallback
import { api } from "../api.js";
import { clampScale, esc } from "../utils.js";

function posPercent(pos) {
  if (pos === "left") return "22%";
  if (pos === "right") return "78%";
  return "50%";
}

function buildStagePayload(state, storyCharacters = {}) {
  const scene = state.currentScene || {};
  const chars = Object.values(state.currentCharacterStates || {}).sort((a, b) => (a.z ?? 20) - (b.z ?? 20));
  const chapterNum = Number(state.localVars?.chapter ?? state.globalVars?.chapter ?? 1) || 1;
  return {
    scene: {
      source: scene.source || "original",
      src: scene.src || "",
      isCg: Boolean(scene.isCg),
      diff: scene.diff || "",
      fit: scene.fit || "cover",
      color: scene.color || "0xFF141116",
    },
    characters: chars.map((c) => ({
      charId: c.charId,
      pos: c.pos || "center",
      dress: c.dress || "default",
      expression: c.expression || "normal",
      scale: clampScale(c.scale, 1),
      opacity: Number(c.opacity ?? 255),
      z: Number(c.z ?? 20),
      source: c.source || "original",
      src: c.src || "",
    })),
    charactersMeta: storyCharacters || {},
    dialogue: state.currentDialogue ? {
      mode: state.currentDialogue.mode || "say",
      charId: state.currentDialogue.charId || "",
      speaker: state.currentDialogue.speaker || "",
      text: state.currentDialogue.text || "",
    } : null,
    choices: state.currentChoices ? {
      prompt: state.currentChoices.prompt || "",
      options: (state.currentChoices.options || []).map((o) => ({
        text: o.text || "",
        lockedText: o.lockedText || "",
        enabled: o.enabled !== false,
      })),
    } : null,
    ending: state.endingInfo ? {
      endingId: state.endingInfo.endingId || "",
      title: state.endingInfo.title || "",
    } : null,
    chapterNum,
    outW: 960,
    outH: 540,
  };
}

export function createPreviewRenderer(stageEl, bridge, callbacks, storeRef = null) {
  let lastRenderSeq = 0;

  async function render(state) {
    const seq = ++lastRenderSeq;
    const bridgeSt = storeRef?.state?.previewBridge;
    const bridgeAllowed = storeRef?.state?.uiPrefs?.bridgeEnabled !== false;
    const canRealStage = Boolean(bridgeAllowed && bridgeSt?.online && bridgeSt?.stageCapable);
    const realBadgeText = bridgeSt?.mode === "embedded" ? "● KiriKiriZ 实机渲染（运行中游戏）" : "● KiriKiriZ 实机渲染";

    // 1. Prefer TRUE KiriKiriZ real-time stage render when background engine is online
    if (canRealStage) {
      const mergedCharsMeta = {};
      for (const cc of (storeRef?.state?.customCharacters || [])) {
        if (cc?.id) mergedCharsMeta[cc.id] = cc;
      }
      Object.assign(mergedCharsMeta, storeRef?.state?.story?.characters || {});
      const payload = buildStagePayload(state, mergedCharsMeta);
      try {
        const res = await api.requestStagePreview(payload);
        if (seq !== lastRenderSeq) return;
        if (res?.ok && res.url) {
          const ch = state.currentChoices;
          const endInfo = state.endingInfo;
          const hotChoices = ch ? `
            <div class="pv-real-choice-hits">
              ${ch.options.map((o, oi) => `
                <button class="pv-real-choice-hit" data-pv-choice="${oi}" title="${esc(o.text)}" ${o.enabled ? "" : "disabled"}></button>
              `).join("")}
            </div>
          ` : "";
          stageEl.innerHTML = `
            <div class="pv-stage-16x9 pv-is-real">
              <img class="pv-real-frame" src="${esc(res.url)}" alt="KiriKiriZ 实机渲染" />
              <div class="pv-real-badge">${esc(realBadgeText)}</div>
              ${!ch && !endInfo && state.executionStatus === "waiting" ? `<div id="pv-real-dlg-hit" class="pv-real-dlg-hit" title="点击推进下一句"></div>` : ""}
              ${hotChoices}
              ${endInfo ? `<button id="pv-end-restart" class="btn btn-sm btn-primary pv-real-restart">重新开始</button>` : ""}
            </div>
          `;
          stageEl.querySelectorAll("[data-pv-choice]").forEach((b) => {
            b.addEventListener("click", () => callbacks.onSelectChoice?.(Number(b.dataset.pvChoice)));
          });
          stageEl.querySelector("#pv-real-dlg-hit")?.addEventListener("click", () => callbacks.onAdvance?.());
          stageEl.querySelector("#pv-end-restart")?.addEventListener("click", () => callbacks.onRestart?.());
          return;
        }
      } catch {
        // Fall through honestly to simulation fallback
      }
    }

    const scene = state.currentScene || {};
    const chars = Object.values(state.currentCharacterStates || {}).sort((a, b) => (a.z ?? 20) - (b.z ?? 20));
    const dlg = state.currentDialogue;
    const ch = state.currentChoices;
    const endInfo = state.endingInfo;

    const transEffect = scene.transition?.effect || "";
    const transClass = transEffect ? `pv-trans-${transEffect}` : "";

    // Resolve images async (with honest placeholders when offline or metadata_only)
    const bgRes = await bridge.resolveSceneImage(scene);
    const charImgs = await Promise.all(
      chars.map(async (c) => ({ c, res: await bridge.resolveCharacterImage(c) }))
    );
    if (seq !== lastRenderSeq) return; // stale render superseded

    const bgHtml = bgRes.ok
      ? `<img class="pv-bg-img" src="${esc(bgRes.url)}" style="object-fit:${scene.fit === "contain" ? "contain" : "cover"};" alt="${esc(scene.src)}" />`
      : `<div class="pv-bg-fallback" style="background:${esc(scene.color || "#1a1420")};">
          <div class="pv-bg-label">${scene.isCg ? "[CG] " : ""}${esc(scene.src || "纯色舞台")}</div>
          <div class="pv-bg-sub">${esc(bgRes.fallbackReason || "模拟占位背景")}</div>
        </div>`;

    const charsHtml = charImgs.map(({ c, res }) => {
      const op = Math.max(0, Math.min(1, Number(c.opacity ?? 255) / 255));
      const sc = clampScale(c.scale, 1);
      const style = `left:${posPercent(c.pos)};z-index:${c.z ?? 20};opacity:${op};transform:translateX(-50%) scale(${sc});`;
      if (res.ok) {
        return `<img class="pv-char-img" src="${esc(res.url)}" data-char-scale="${sc}" data-char-opacity="${op}" style="${style}" alt="${esc(c.name)}" title="${esc(`${c.name} · ${c.dress} · ${c.expression} · ${Math.round(sc * 100)}%`)}" />`;
      }
      return `
        <div class="pv-char-card" style="${style}">
          <div class="pv-char-avatar">${esc((c.name || c.charId).slice(0, 1))}</div>
          <div class="pv-char-name">${esc(c.name)}</div>
          <div class="pv-char-meta">${esc(c.dress)} · ${esc(c.expression)}</div>
          <div class="pv-char-note">${esc(res.fallbackReason || "模拟立绘占位")}</div>
        </div>
      `;
    }).join("");

    const chapterNum = Number(state.localVars?.chapter ?? state.globalVars?.chapter ?? 1) || 1;
    const chapterHtml = !endInfo ? `
      <div class="pv-chapter-ribbon">
        <div class="pv-chapter-main">❀ CHAPTER ${esc(chapterNum)} - 1</div>
        <div class="pv-chapter-sub">SENREN * BANKA</div>
      </div>
    ` : "";

    const choicesHtml = ch ? `
      <div class="pv-choice-overlay">
        <div class="pv-choice-list">
          ${ch.options.map((o, oi) => `
            <button class="pv-choice-btn ${o.locked ? "locked" : ""} ${oi === ch.defaultIndex ? "default-opt" : ""}" data-pv-choice="${oi}" ${o.enabled ? "" : "disabled"}>
              <span>${esc(o.text)}</span>
              ${o.locked && o.lockedText ? `<span class="pv-lock-tag">[${esc(o.lockedText)}]</span>` : ""}
            </button>
          `).join("")}
          ${ch.allowCancel ? `<button class="pv-choice-btn pv-choice-cancel" id="pv-choice-cancel">取消 (ESC)</button>` : ""}
        </div>
      </div>
    ` : "";

    const quickbarHtml = `
      <div class="pv-quickbar" aria-hidden="true">
        <span>🔒</span><span>⚙</span>
        <span class="pv-qb-txt">SAVE</span><span class="pv-qb-txt">LOAD</span>
        <span class="pv-qb-txt">Q.SAVE</span><span class="pv-qb-txt">Q.LOAD</span>
        <span class="pv-qb-txt">SYSTEM</span>
        <span>◀</span><span>|◀◀</span><span>◀◀</span><span>|◀</span><span>▶</span><span>▶▶</span><span>▶▶|</span><span>|▶</span>
        <span>⑂</span><span>🔊</span><span>🎤</span><span>✿</span><span>✕</span>
      </div>
    `;

    const speakerLabel = (dlg && dlg.mode === "say" && dlg.speaker)
      ? (dlg.speaker.startsWith("【") ? dlg.speaker : `【${dlg.speaker}】`)
      : "";
    const speakerRawName = speakerLabel.replace(/^【|】$/g, "").trim();
    const speakerMatch = (dlg && dlg.mode === "say" && !ch && speakerRawName)
      ? charImgs.find(({ c, res }) => res.ok && (
          (dlg.charId && c.charId === dlg.charId) ||
          (c.name && c.name.trim() === speakerRawName)
        ))
      : null;
    const speakerFaceHtml = speakerMatch
      ? `<div class="pv-speaker-face" aria-hidden="true"><img src="${esc(speakerMatch.res.url)}" alt="" /></div>`
      : "";

    const dlgHtml = endInfo ? "" : (ch ? `
      <div class="pv-slim-quickbar-strip">${quickbarHtml}</div>
    ` : (dlg ? `
      <div class="pv-dialogue-box" id="pv-dlg-box" title="${state.executionStatus === "waiting" ? "点击推进下一句" : ""}">
        <div class="pv-dlg-logo" aria-hidden="true">
          <div class="pv-dlg-logo-main">千恋＊万花</div>
          <div class="pv-dlg-logo-sub">a thousand colors of love</div>
        </div>
        ${speakerFaceHtml}
        <div class="pv-dlg-content">
          ${speakerLabel ? `<div class="pv-speaker-pill">${esc(speakerLabel)}</div>` : ""}
          <div class="pv-dialogue-text ${dlg.mode === "narrate" ? "is-narrate" : ""}">${esc(dlg.text)}</div>
        </div>
        ${state.executionStatus === "waiting" ? `<span class="pv-click-glyph" aria-hidden="true">❀</span>` : ""}
        ${dlg.voice ? `<span class="pv-voice-tag">♪ ${esc(dlg.voice)}</span>` : ""}
        ${quickbarHtml}
      </div>
    ` : ""));

    const endHtml = endInfo ? `
      <div class="pv-end-overlay">
        <div class="pv-end-title">结局达成：${esc(endInfo.title || endInfo.endingId)}</div>
        <div class="pv-end-id">${esc(endInfo.endingId)}</div>
        <button id="pv-end-restart" class="btn btn-primary" style="margin-top:10px;">重新开始模拟</button>
      </div>
    ` : "";

    const statusHint = bridgeSt?.state === "starting"
      ? "正在自动连接正版《千恋＊万花》实机渲染引擎..."
      : "Web 模拟预览（近似模拟，非 KiriKiriZ 实机渲染）";

    stageEl.innerHTML = `
      <div class="pv-stage-16x9 ${transClass}">
        <div class="pv-sim-watermark ${bridgeSt?.state === "starting" ? "is-connecting" : ""}">${esc(statusHint)}</div>
        <div class="pv-scene-layer">${bgHtml}</div>
        <div class="pv-char-layer">${charsHtml}</div>
        ${chapterHtml}
        ${choicesHtml}
        ${dlgHtml}
        ${endHtml}
      </div>
    `;

    stageEl.querySelectorAll("[data-pv-choice]").forEach((b) => {
      b.addEventListener("click", () => callbacks.onSelectChoice?.(Number(b.dataset.pvChoice)));
    });
    stageEl.querySelector("#pv-choice-cancel")?.addEventListener("click", () => callbacks.onCancelChoice?.());
    stageEl.querySelector("#pv-dlg-box")?.addEventListener("click", () => {
      if (state.executionStatus === "waiting" && !ch) callbacks.onAdvance?.();
    });
    stageEl.querySelector("#pv-end-restart")?.addEventListener("click", () => callbacks.onRestart?.());
  }

  async function captureStagePng(state) {
    const W = 1280;
    const H = 720;
    const canvas = document.createElement("canvas");
    canvas.width = W;
    canvas.height = H;
    const ctx = canvas.getContext("2d");

    ctx.fillStyle = state.currentScene?.color || "#18121d";
    ctx.fillRect(0, 0, W, H);

    // Draw real loaded background & character images if already rendered in stage
    const bgImg = stageEl.querySelector(".pv-bg-img");
    if (bgImg && bgImg.complete && bgImg.naturalWidth > 0) {
      ctx.drawImage(bgImg, 0, 0, W, H);
    } else {
      ctx.fillStyle = "#a69ba8";
      ctx.font = "24px sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(state.currentScene?.src || "Web 模拟预览", W / 2, H / 2 - 40);
    }

    const charImgs = stageEl.querySelectorAll(".pv-char-img");
    for (const img of charImgs) {
      if (!img.complete || img.naturalWidth === 0) continue;
      const pct = parseFloat(img.style.left) || 50;
      const sc = clampScale(img.dataset.charScale ?? 1, 1);
      const op = Math.max(0, Math.min(1, Number(img.dataset.charOpacity ?? 1)));
      const chH = H * 0.86 * sc;
      const chW = (img.naturalWidth / img.naturalHeight) * chH;
      const dx = (pct / 100) * W - chW / 2;
      ctx.save();
      ctx.globalAlpha = op;
      ctx.drawImage(img, dx, H - chH, chW, chH);
      ctx.restore();
    }

    // Top-left coral chapter ribbon
    const chNum = Number(state.localVars?.chapter ?? state.globalVars?.chapter ?? 1) || 1;
    ctx.fillStyle = "rgba(224, 118, 104, 0.9)";
    ctx.beginPath();
    ctx.moveTo(0, 44);
    ctx.lineTo(255, 44);
    ctx.lineTo(276, 66);
    ctx.lineTo(255, 88);
    ctx.lineTo(0, 88);
    ctx.closePath();
    ctx.fill();
    ctx.fillStyle = "#ffffff";
    ctx.font = 'bold 20px "Source Han Sans SC", "Microsoft YaHei", sans-serif';
    ctx.textAlign = "left";
    ctx.fillText(`❀ CHAPTER ${chNum} - 1`, 24, 70);
    ctx.font = '10px "Source Han Sans SC", "Microsoft YaHei", sans-serif';
    ctx.fillStyle = "rgba(255,245,235,0.85)";
    ctx.fillText("SENREN * BANKA", 48, 84);

    // Authentic rose-pink translucent dialogue box snapshot
    if (state.currentDialogue) {
      const grad = ctx.createLinearGradient(0, 540, 0, H);
      grad.addColorStop(0, "rgba(183, 94, 116, 0.62)");
      grad.addColorStop(1, "rgba(128, 60, 80, 0.80)");
      ctx.fillStyle = grad;
      ctx.fillRect(0, 540, W, H - 540);
      ctx.fillStyle = "rgba(255, 240, 232, 0.45)";
      ctx.fillRect(280, 684, W - 340, 1.5);
      ctx.textAlign = "left";
      ctx.font = 'bold 24px "Source Han Sans SC", "Microsoft YaHei", sans-serif';
      ctx.lineWidth = 4;
      ctx.strokeStyle = "#2d171d";
      if (state.currentDialogue.speaker) {
        const sp = state.currentDialogue.speaker.startsWith("【")
          ? state.currentDialogue.speaker
          : `【${state.currentDialogue.speaker}】`;
        ctx.strokeText(sp, 300, 578);
        ctx.fillStyle = "#ffffff";
        ctx.fillText(sp, 300, 578);
      }
      ctx.font = 'bold 24px "Source Han Sans SC", "Microsoft YaHei", sans-serif';
      const line = (state.currentDialogue.text || "").slice(0, 46);
      ctx.strokeText(line, 312, 622);
      ctx.fillStyle = "#ffffff";
      ctx.fillText(line, 312, 622);
    }

    ctx.fillStyle = "rgba(0,0,0,0.65)";
    ctx.fillRect(14, 14, 410, 30);
    ctx.fillStyle = "#e8b86a";
    ctx.font = "14px sans-serif";
    ctx.textAlign = "left";
    ctx.fillText("Web 模拟预览截图（非 KiriKiriZ 实机渲染）", 24, 34);

    const a = document.createElement("a");
    a.href = canvas.toDataURL("image/png");
    a.download = `preview_${state.storyId || "story"}_step${state.stepCount}.png`;
    a.click();
  }

  return { render, captureStagePng };
}
