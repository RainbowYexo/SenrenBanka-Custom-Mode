// Right sidebar: Context-sensitive property editor for all 16 STORY_SCHEMA commands

function esc(s) {
  return String(s ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function fieldInput(label, prop, value, type = "text", placeholder = "") {
  return `
    <div class="form-row">
      <label>${esc(label)}</label>
      <input type="${type}" data-prop="${esc(prop)}" value="${esc(value ?? "")}" placeholder="${esc(placeholder)}" />
    </div>
  `;
}

function fieldTextarea(label, prop, value, placeholder = "") {
  return `
    <div class="form-row">
      <label>${esc(label)}</label>
      <textarea data-prop="${esc(prop)}" placeholder="${esc(placeholder)}">${esc(value ?? "")}</textarea>
    </div>
  `;
}

function fieldSelect(label, prop, value, options) {
  const opts = options
    .map((o) => {
      const val = typeof o === "string" ? o : o.value;
      const lbl = typeof o === "string" ? o : o.label;
      return `<option value="${esc(val)}" ${String(value ?? "") === String(val) ? "selected" : ""}>${esc(lbl)}</option>`;
    })
    .join("");
  return `
    <div class="form-row">
      <label>${esc(label)}</label>
      <select data-prop="${esc(prop)}">${opts}</select>
    </div>
  `;
}

function fieldCheckbox(label, prop, checked) {
  return `
    <label class="form-check">
      <input type="checkbox" data-prop="${esc(prop)}" data-bool="1" ${checked ? "checked" : ""} />
      <span>${esc(label)}</span>
    </label>
  `;
}

export function mountPropertyPanel(bodyEl, badgeEl, store) {
  function renderSpecific(node, charIds) {
    const charOpts = [{ value: "", label: "(无)" }, ...charIds.map((id) => ({ value: id, label: `${id} (${store.state.story?.characters?.[id]?.name || id})` }))];
    switch (node.type) {
      case "say":
        return `
          ${fieldSelect("角色 ID (charId)", "charId", node.charId, charOpts)}
          ${fieldInput("发言姓名 (speaker)", "speaker", node.speaker, "text", "朝武芳乃")}
          ${fieldTextarea("对话正文 (text)", "text", node.text, "输入对话...")}
          ${fieldInput("语音路径 (voice)", "voice", node.voice, "text", "yos001_001.ogg")}
          <div class="form-row-inline">
            ${fieldSelect("语音来源", "voiceSource", node.voiceSource || "original", ["original", "custom"])}
            ${fieldInput("语速 ms (可选)", "speed", node.speed, "number", "28")}
          </div>
        `;
      case "narrate":
        return `
          ${fieldTextarea("旁白正文 (text)", "text", node.text, "输入旁白...")}
          ${fieldInput("逐字间隔 ms (可选)", "speed", node.speed, "number", "28")}
        `;
      case "label":
        return fieldInput("标签名称 (name)", "name", node.name, "text", "route_yoshino");
      case "jump":
        return fieldInput("目标标签 (target)", "target", node.target, "text", "yoshino_ending");
      case "end":
        return `
          ${fieldInput("结局 ID (endingId)", "endingId", node.endingId, "text", "ending_yoshino_shrine")}
          ${fieldInput("结局标题 (title)", "title", node.title, "text", "暮色神社之约")}
        `;
      case "background":
        return `
          ${fieldSelect("素材来源 (source)", "source", node.source || "original", ["original", "custom"])}
          ${fieldInput("图片路径 (src)", "src", node.src, "text", "神社_境内B.png")}
          ${fieldCheckbox("作为事件 CG 显示 (isCg)", "isCg", !!node.isCg)}
          <div class="form-row-inline">
            ${fieldInput("CG 差分 (diff)", "diff", node.diff, "text", "Aa")}
            ${fieldSelect("适配模式 (fit)", "fit", node.fit || "cover", ["cover", "contain"])}
          </div>
          ${fieldInput("纯色背景 (color, 可选)", "color", node.color, "text", "0xFF000000")}
          ${fieldInput("过渡时长 ms (可选)", "duration", node.duration, "number", "0")}
        `;
      case "character":
        return `
          ${fieldSelect("动作 (action)", "action", node.action || "show", ["show", "hide", "move", "clearAll"])}
          ${fieldSelect("角色 ID (charId)", "charId", node.charId, charOpts)}
          <div class="form-row-inline">
            ${fieldInput("服装 (dress)", "dress", node.dress, "text", "miko")}
            ${fieldInput("表情 (expression)", "expression", node.expression, "text", "normal")}
          </div>
          <div class="form-row-inline">
            ${fieldSelect("站位 (pos)", "pos", node.pos || "", ["", "left", "center", "right"])}
            ${fieldInput("缩放 (scale)", "scale", node.scale, "number", "1.0")}
          </div>
          <div class="form-row-inline">
            ${fieldInput("透明度 (0-255)", "opacity", node.opacity, "number", "255")}
            ${fieldInput("层级 (z)", "z", node.z, "number", "20")}
          </div>
        `;
      case "expression":
        return `
          ${fieldSelect("角色 ID (charId)", "charId", node.charId, charOpts)}
          <div class="form-row-inline">
            ${fieldInput("服装 (dress, 可选)", "dress", node.dress, "text", "")}
            ${fieldInput("表情 (expression)", "expression", node.expression, "text", "smile")}
          </div>
        `;
      case "audio":
        return `
          <div class="form-row-inline">
            ${fieldSelect("动作 (action)", "action", node.action || "play", ["play", "stop", "pause", "resume", "volume", "fade"])}
            ${fieldSelect("来源 (source)", "source", node.source || "original", ["original", "custom"])}
          </div>
          ${fieldInput("BGM 路径 (src)", "src", node.src, "text", "BGM01.opus")}
          <div class="form-row-inline">
            ${fieldInput("音量 0-100", "volume", node.volume, "number", "65")}
            ${fieldInput("淡入 fadeIn ms", "fadeIn", node.fadeIn, "number", "800")}
            ${fieldInput("淡出 fadeOut ms", "fadeOut", node.fadeOut, "number", "700")}
          </div>
          ${fieldCheckbox("循环播放 (loop)", "loop", node.loop !== false)}
        `;
      case "sound":
        return `
          <div class="form-row-inline">
            ${fieldSelect("动作 (action)", "action", node.action || "play", ["play", "stop", "stopAll"])}
            ${fieldSelect("来源 (source)", "source", node.source || "original", ["original", "custom"])}
          </div>
          ${fieldInput("SE 路径 (src)", "src", node.src, "text", "sound/★刀／抜く.ogg")}
          <div class="form-row-inline">
            ${fieldInput("音量 0-100", "volume", node.volume, "number", "85")}
            ${fieldInput("通道 ID (可选)", "id", node.id, "text", "")}
          </div>
        `;
      case "voice":
        return `
          <div class="form-row-inline">
            ${fieldSelect("动作 (action)", "action", node.action || "play", ["play", "stop", "skip"])}
            ${fieldSelect("来源 (source)", "source", node.source || "original", ["original", "custom"])}
          </div>
          ${fieldSelect("角色 (character)", "character", node.character, charOpts)}
          ${fieldInput("语音路径 (src)", "src", node.src, "text", "yos001_001.ogg")}
          ${fieldCheckbox("等待播完 (waitForEnd)", "waitForEnd", !!node.waitForEnd)}
        `;
      case "wait":
        return `
          ${fieldSelect("等待模式 (mode)", "mode", node.mode || "timeout", ["timeout", "click", "dialogue", "audio", "animation", "event"])}
          ${fieldInput("时长 ms (duration)", "duration", node.duration ?? node.ms, "number", "800")}
          ${fieldCheckbox("可跳过 (skippable)", "skippable", node.skippable !== false)}
          ${fieldCheckbox("可暂停 (pausable)", "pausable", node.pausable !== false)}
        `;
      case "transition":
        return `
          <div class="form-row-inline">
            ${fieldSelect("效果 (effect)", "effect", node.effect || "fade_in", ["fade_in", "fade_out", "crossfade", "dissolve", "flash", "shake"])}
            ${fieldSelect("缓动 (easing)", "easing", node.easing || "easeInOut", ["linear", "easeIn", "easeOut", "easeInOut"])}
          </div>
          <div class="form-row-inline">
            ${fieldSelect("来源 (source)", "source", node.source || "original", ["original", "custom"])}
            ${fieldInput("时长 ms", "duration", node.duration, "number", "600")}
          </div>
          ${fieldInput("目标图片 (src, 可选)", "src", node.src, "text", "街_甘味処A.png")}
          ${fieldCheckbox("作为 CG (isCg)", "isCg", !!node.isCg)}
          ${fieldInput("CG 差分 (diff, 可选)", "diff", node.diff, "text", "Aa")}
        `;
      case "set":
        return `
          <div class="form-row-inline">
            ${fieldSelect("作用域 (scope)", "scope", node.scope || "local", ["local", "global"])}
            ${fieldSelect("运算 (op)", "op", node.op || "=", ["=", "+=", "-=", "*=", "/=", "toggle"])}
          </div>
          ${fieldInput("变量名 (var)", "var", node.var, "text", "affection_yoshino")}
          ${fieldInput("值 (value, 支持 JSON)", "value", typeof node.value === "string" ? node.value : JSON.stringify(node.value ?? ""), "text", "1")}
        `;
      case "choice": {
        const opts = Array.isArray(node.options) ? node.options : [];
        const optHtml = opts
          .map((o, oi) => `
            <div class="option-item">
              <div class="form-row">
                <label>选项 ${oi + 1} 文本</label>
                <input type="text" data-opt-idx="${oi}" data-opt-prop="text" value="${esc(o.text || "")}" />
              </div>
              <div class="form-row-inline">
                <input type="text" data-opt-idx="${oi}" data-opt-prop="target" value="${esc(o.target || "")}" placeholder="目标标签" />
                <input type="text" data-opt-idx="${oi}" data-opt-prop="lockedText" value="${esc(o.lockedText || "")}" placeholder="锁定提示(可选)" />
              </div>
            </div>
          `)
          .join("");
        return `
          ${fieldInput("提示文本 (prompt)", "prompt", node.prompt, "text", "要陪谁度过傍晚？")}
          ${fieldCheckbox("允许 ESC 取消 (allowCancel)", "allowCancel", !!node.allowCancel)}
          <div class="prop-section-title" style="margin-top:8px;">分支选项 (${opts.length})</div>
          ${optHtml}
          <button id="btn-add-opt" class="btn btn-sm">+ 添加选项</button>
        `;
      }
      case "if":
        return `
          ${fieldInput("默认目标 (defaultTarget)", "defaultTarget", node.defaultTarget || node.elseTarget, "text", "fallback")}
          <div class="form-row">
            <label>分支 / 条件 JSON（完整可视化编辑将在阶段 5-2 增强）</label>
            <textarea id="if-raw-json" style="font-family:var(--font-mono);min-height:110px;">${esc(JSON.stringify(node.branches || node.condition || {}, null, 2))}</textarea>
          </div>
        `;
      default:
        return `<div class="empty-hint">指令 "${esc(node.type)}" 请通过底部 JSON 预览查看。</div>`;
    }
  }

  function render() {
    const idx = store.state.selectedIndex;
    const node = store.getSelectedNode();
    if (!node) {
      badgeEl.textContent = "未选中";
      bodyEl.innerHTML = `<div class="empty-hint">点击中央画布上的任意剧情节点以查看或编辑其属性。</div>`;
      return;
    }

    badgeEl.textContent = `#${idx} ${node.type}`;
    const charIds = Object.keys(store.state.story?.characters || {});
    bodyEl.innerHTML = `
      <div class="prop-section">
        <div class="prop-section-title">基础元数据</div>
        <div class="form-row-inline">
          <div class="form-row">
            <label>指令类型</label>
            <input type="text" value="${esc(node.type)}" disabled />
          </div>
          ${fieldInput("节点 ID (可选)", "id", node.id, "text", "n_intro")}
        </div>
        ${node.type !== "label" ? fieldInput("快捷标签 (label, 可选)", "label", node.label, "text", "") : ""}
      </div>
      <div class="prop-section">
        <div class="prop-section-title">指令参数</div>
        ${renderSpecific(node, charIds)}
      </div>
    `;

    // Bind standard property inputs
    bodyEl.querySelectorAll("[data-prop]").forEach((inp) => {
      const evName = inp.tagName === "SELECT" || inp.dataset.bool === "1" ? "change" : "input";
      inp.addEventListener(evName, () => {
        const prop = inp.dataset.prop;
        store.updateNode(idx, (n) => {
          if (inp.dataset.bool === "1") {
            n[prop] = inp.checked;
          } else if (inp.type === "number") {
            if (inp.value === "") delete n[prop];
            else n[prop] = Number(inp.value);
          } else if (n.type === "set" && prop === "value") {
            const raw = inp.value;
            try {
              n[prop] = JSON.parse(raw);
            } catch {
              n[prop] = raw;
            }
          } else if (inp.value === "" && ["id", "label", "voice", "diff", "color", "dress", "pos"].includes(prop)) {
            delete n[prop];
          } else {
            n[prop] = inp.value;
          }
        }, "nodeEdit");
      });
    });

    // Bind choice option editors
    bodyEl.querySelectorAll("[data-opt-idx]").forEach((inp) => {
      inp.addEventListener("input", () => {
        const oi = Number(inp.dataset.optIdx);
        const prop = inp.dataset.optProp;
        store.updateNode(idx, (n) => {
          if (!Array.isArray(n.options)) return;
          if (!n.options[oi]) return;
          n.options[oi][prop] = inp.value;
        }, "nodeEdit");
      });
    });

    bodyEl.querySelector("#btn-add-opt")?.addEventListener("click", () => {
      store.updateNode(idx, (n) => {
        if (!Array.isArray(n.options)) n.options = [];
        n.options.push({ text: "新选项", target: "" });
      }, "selection");
    });

    const ifArea = bodyEl.querySelector("#if-raw-json");
    ifArea?.addEventListener("change", () => {
      try {
        const parsed = JSON.parse(ifArea.value);
        store.updateNode(idx, (n) => {
          if (Array.isArray(parsed)) n.branches = parsed;
          else n.condition = parsed;
        }, "nodeEdit");
      } catch {
        // Keep invalid draft visible until user fixes JSON
      }
    });
  }

  // Only re-render property form on selection/storyLoaded (NEVER clobber active input during typing!)
  store.subscribe((_s, reason) => {
    if (reason === "selection" || reason === "storyLoaded" || reason === "focusNode" || reason === "assetApplied") {
      render();
    }
  });
  render();
}
