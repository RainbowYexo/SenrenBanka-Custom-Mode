// 16:9 (1920x1080 proportional) Web Simulation Stage Renderer (Stage 5-4)

function esc(s) {
  return String(s ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function posPercent(pos) {
  if (pos === "left") return "22%";
  if (pos === "right") return "78%";
  return "50%";
}

export function createPreviewRenderer(stageEl, bridge, callbacks) {
  let lastRenderSeq = 0;

  async function render(state) {
    const seq = ++lastRenderSeq;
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
      const sc = Number(c.scale ?? 1);
      const style = `left:${posPercent(c.pos)};z-index:${c.z ?? 20};opacity:${op};transform:translateX(-50%) scale(${sc});`;
      if (res.ok) {
        return `<img class="pv-char-img" src="${esc(res.url)}" style="${style}" alt="${esc(c.name)}" title="${esc(`${c.name} · ${c.dress} · ${c.expression}`)}" />`;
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

    const choicesHtml = ch ? `
      <div class="pv-choice-overlay">
        ${ch.prompt ? `<div class="pv-choice-prompt">${esc(ch.prompt)}</div>` : ""}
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

    const dlgHtml = dlg && !endInfo ? `
      <div class="pv-dialogue-box" id="pv-dlg-box" title="${state.executionStatus === "waiting" && !ch ? "点击推进下一句" : ""}">
        ${dlg.mode === "say" && dlg.speaker ? `<div class="pv-speaker-pill">${esc(dlg.speaker)}</div>` : ""}
        <div class="pv-dialogue-text ${dlg.mode === "narrate" ? "is-narrate" : ""}">${esc(dlg.text)}</div>
        ${state.executionStatus === "waiting" && !ch ? `<span class="pv-click-glyph">▼</span>` : ""}
        ${dlg.voice ? `<span class="pv-voice-tag">🔊 ${esc(dlg.voice)}</span>` : ""}
      </div>
    ` : "";

    const endHtml = endInfo ? `
      <div class="pv-end-overlay">
        <div class="pv-end-title">结局达成：${esc(endInfo.title || endInfo.endingId)}</div>
        <div class="pv-end-id">${esc(endInfo.endingId)}</div>
        <button id="pv-end-restart" class="btn btn-primary" style="margin-top:10px;">重新开始模拟</button>
      </div>
    ` : "";

    stageEl.innerHTML = `
      <div class="pv-stage-16x9 ${transClass}">
        <div class="pv-sim-watermark">Web 模拟预览（近似模拟，非 KiriKiriZ 实机渲染）</div>
        <div class="pv-scene-layer">${bgHtml}</div>
        <div class="pv-char-layer">${charsHtml}</div>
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
      const chH = 620;
      const chW = (img.naturalWidth / img.naturalHeight) * chH;
      const dx = (pct / 100) * W - chW / 2;
      ctx.drawImage(img, dx, H - chH, chW, chH);
    }

    // Dialogue box snapshot
    if (state.currentDialogue) {
      ctx.fillStyle = "rgba(20, 14, 24, 0.84)";
      ctx.fillRect(70, 505, W - 140, 180);
      ctx.strokeStyle = "#e8b86a";
      ctx.lineWidth = 2;
      ctx.strokeRect(70, 505, W - 140, 180);
      ctx.textAlign = "left";
      if (state.currentDialogue.speaker) {
        ctx.fillStyle = "#e8b86a";
        ctx.font = "bold 24px sans-serif";
        ctx.fillText(state.currentDialogue.speaker, 100, 545);
      }
      ctx.fillStyle = "#f3ece1";
      ctx.font = "22px sans-serif";
      ctx.fillText((state.currentDialogue.text || "").slice(0, 48), 100, 595);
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
