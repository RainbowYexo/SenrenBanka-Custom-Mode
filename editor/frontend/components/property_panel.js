// Right sidebar: Bidirectional property editor with structured choice & if builders (Stage 5-2)
import { getNodeLabels } from "../js/graph_model.js";

const COND_OPS = ["==", "!=", ">", ">=", "<", "<=", "contains", "exists", "truthy", "falsy"];
const SET_OPS = ["=", "+=", "-=", "*=", "/=", "toggle"];

function esc(s) {
  return String(s ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function parseSmartValue(raw) {
  const trimmed = String(raw ?? "").trim();
  if (trimmed === "") return "";
  try {
    return JSON.parse(trimmed);
  } catch {
    return raw;
  }
}

function formatSmartValue(val) {
  if (typeof val === "string") return val;
  if (val === undefined || val === null) return "";
  return JSON.stringify(val);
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
      <textarea data-prop="${esc(prop)}" rows="4" placeholder="${esc(placeholder)}">${esc(value ?? "")}</textarea>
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

function buildLabelOptionsHtml(labels, currentVal, allowEmpty = true) {
  const cur = String(currentVal ?? "");
  const known = new Set(labels.map((l) => l.label));
  const items = [];
  if (allowEmpty) items.push(`<option value="" ${cur === "" ? "selected" : ""}>(未指定 / 顺序继续)</option>`);
  for (const l of labels) {
    items.push(`<option value="${esc(l.label)}" ${cur === l.label ? "selected" : ""}>*${esc(l.label)} (#${l.index})</option>`);
  }
  if (cur && !known.has(cur)) {
    items.push(`<option value="${esc(cur)}" selected class="broken-opt">⚠ ${esc(cur)} (失效标签)</option>`);
  }
  return items.join("");
}

function renderAtomicCondRow(cond, pathPrefix) {
  const c = cond && typeof cond === "object" ? cond : { scope: "local", var: "", op: "==", value: "" };
  const opOpts = COND_OPS.map((op) => `<option value="${op}" ${(c.op || "==") === op ? "selected" : ""}>${op}</option>`).join("");
  return `
    <div class="cond-row" data-cond-path="${esc(pathPrefix)}">
      <select data-cfield="scope" title="变量作用域">
        <option value="local" ${(c.scope || "local") === "local" ? "selected" : ""}>local</option>
        <option value="global" ${c.scope === "global" ? "selected" : ""}>global</option>
      </select>
      <input type="text" data-cfield="var" value="${esc(c.var || "")}" placeholder="变量名" />
      <select data-cfield="op">${opOpts}</select>
      <input type="text" data-cfield="value" value="${esc(formatSmartValue(c.value))}" placeholder="值" />
      <button class="btn btn-xs btn-danger" data-cremove="${esc(pathPrefix)}" title="移除子条件">×</button>
    </div>
  `;
}

function renderConditionEditor(cond, pathKey, title = "条件") {
  if (!cond || typeof cond !== "object") {
    return `
      <div class="cond-box">
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <span style="font-size:11px;color:var(--text-muted);">${esc(title)}：无</span>
          <button class="btn btn-xs" data-cenable="${esc(pathKey)}">+ 启用条件</button>
        </div>
      </div>
    `;
  }
  const negated = Boolean(cond.not && typeof cond.not === "object");
  const inner = negated ? cond.not : cond;
  const mode = Array.isArray(inner.all) ? "all" : Array.isArray(inner.any) ? "any" : "single";
  const rowsHtml = mode === "single"
    ? renderAtomicCondRow(inner, `${pathKey}${negated ? ".not" : ""}`)
    : inner[mode].map((sub, si) => renderAtomicCondRow(sub, `${pathKey}${negated ? ".not" : ""}.${mode}.${si}`)).join("");

  return `
    <div class="cond-box">
      <div style="display:flex;gap:4px;align-items:center;margin-bottom:4px;flex-wrap:wrap;">
        <span style="font-size:10px;color:var(--gold);font-weight:600;">${esc(title)}</span>
        <select data-cmode="${esc(pathKey)}" style="padding:1px 4px;font-size:10px;">
          <option value="single" ${mode === "single" ? "selected" : ""}>单条件</option>
          <option value="all" ${mode === "all" ? "selected" : ""}>ALL (全部满足)</option>
          <option value="any" ${mode === "any" ? "selected" : ""}>ANY (任一满足)</option>
        </select>
        <label style="font-size:10px;display:inline-flex;align-items:center;gap:2px;margin-left:auto;">
          <input type="checkbox" data-cnot="${esc(pathKey)}" ${negated ? "checked" : ""} />NOT
        </label>
        <button class="btn btn-xs btn-danger" data-cclear="${esc(pathKey)}" title="清除整个条件">清除</button>
      </div>
      ${rowsHtml}
      ${mode !== "single" ? `<button class="btn btn-xs" data-cadd="${esc(pathKey)}">+ 添加子条件</button>` : ""}
    </div>
  `;
}

function getAtPath(rootObj, pathStr) {
  const parts = pathStr.split(".");
  let cur = rootObj;
  for (const p of parts) {
    if (cur == null) return undefined;
    cur = cur[p];
  }
  return cur;
}

function setAtPath(rootObj, pathStr, value) {
  const parts = pathStr.split(".");
  let cur = rootObj;
  for (let i = 0; i < parts.length - 1; i++) {
    const p = parts[i];
    if (cur[p] === undefined || cur[p] === null) cur[p] = {};
    cur = cur[p];
  }
  if (value === undefined) delete cur[parts[parts.length - 1]];
  else cur[parts[parts.length - 1]] = value;
}

function pickPresetForNode(node) {
  if (!node) return "";
  if (node.type === "character" || node.type === "expression") return "character_stand";
  if (node.type === "background" || node.type === "transition") return node.isCg ? "cg" : "background";
  if (node.type === "audio") return "bgm";
  if (node.type === "sound") return "se";
  if (node.type === "voice" || node.type === "say") return "voice";
  return "";
}

function buildDatalist(id, items) {
  if (!items || items.length === 0) return "";
  return `<datalist id="${esc(id)}">${items.map((x) => `<option value="${esc(x)}"></option>`).join("")}</datalist>`;
}

function sanitizeCharIdClient(raw) {
  return String(raw || "").trim().replace(/[^a-zA-Z0-9_-]/g, "_").replace(/^[_-]+|[_-]+$/g, "");
}

function getMergedCharMap(state, extraId = "") {
  const map = new Map();
  const storyChars = state?.story?.characters || {};
  const customChars = state?.customCharacters || state?.customAssets?.characters || [];
  const offChars = state?.officialCharacters || [];

  for (const [id, c] of Object.entries(storyChars)) {
    if (!id) continue;
    const cm = customChars.find((x) => x.id === id) || null;
    const om = offChars.find((x) => x.characterId === id) || null;
    const isCustom = Boolean(c?.source === "custom" || cm);
    map.set(id, {
      id,
      name: c?.name || cm?.name || om?.characterName || id,
      source: isCustom ? "custom" : (c?.source || "original"),
      inStory: true,
      meta: c,
      customMeta: cm,
      officialMeta: om,
    });
  }
  for (const cm of customChars) {
    if (!cm?.id || map.has(cm.id)) continue;
    map.set(cm.id, {
      id: cm.id,
      name: cm.name || cm.id,
      source: "custom",
      inStory: false,
      meta: null,
      customMeta: cm,
      officialMeta: null,
    });
  }
  for (const om of offChars) {
    const id = om?.characterId;
    if (!id || map.has(id)) continue;
    map.set(id, {
      id,
      name: om.characterName || id,
      source: "original",
      inStory: false,
      meta: null,
      customMeta: null,
      officialMeta: om,
    });
  }
  if (extraId && !map.has(extraId)) {
    map.set(extraId, {
      id: extraId,
      name: extraId,
      source: "custom",
      inStory: false,
      meta: null,
      customMeta: null,
      officialMeta: null,
    });
  }
  return map;
}

function getSyncedAssetPaths(state, kind, source = "original") {
  if (source === "custom") {
    const items = state?.customAssets?.items || [];
    if (kind === "background" || kind === "bg_or_cg") {
      return items.filter((x) => x.kind === "image" && ["backgrounds", "cg", "ui"].includes(x.category)).map((x) => x.relPath);
    }
    if (kind === "character") {
      return items.filter((x) => x.kind === "image" && x.category === "characters").map((x) => x.relPath);
    }
    if (kind === "bgm") return items.filter((x) => x.kind === "audio" && x.category === "bgm").map((x) => x.relPath);
    if (kind === "se") return items.filter((x) => x.kind === "audio" && x.category === "se").map((x) => x.relPath);
    if (kind === "voice") return items.filter((x) => x.kind === "audio" && x.category === "voice").map((x) => x.relPath);
    return items.map((x) => x.relPath);
  }
  const cat = state?.catalog?.items || [];
  if (kind === "bg_or_cg" || kind === "background") {
    return cat.filter((x) => x.assetType === "background" || x.assetType === "cg").map((x) => x.storagePath);
  }
  if (kind === "bgm") return cat.filter((x) => x.assetType === "bgm").map((x) => x.storagePath);
  if (kind === "se") return cat.filter((x) => x.assetType === "se").map((x) => x.storagePath);
  if (kind === "voice") return cat.filter((x) => x.assetType === "voice").map((x) => x.storagePath);
  return [];
}

function getCharDressAndExprLists(charInfo, selectedDress = "") {
  if (!charInfo) return { dresses: [], expressions: [], dressesMap: null };
  if (charInfo.source === "custom") {
    const mergedDresses = {};
    for (const srcObj of [charInfo.customMeta?.dresses, charInfo.meta?.dresses]) {
      if (srcObj && typeof srcObj === "object") {
        for (const [dk, emap] of Object.entries(srcObj)) {
          if (!mergedDresses[dk]) mergedDresses[dk] = {};
          if (emap && typeof emap === "object") Object.assign(mergedDresses[dk], emap);
        }
      }
    }
    const dresses = Object.keys(mergedDresses);
    const dk = selectedDress || charInfo.meta?.defaultDress || charInfo.customMeta?.defaultDress || dresses[0] || "default";
    const exprs = Object.keys(mergedDresses[dk] || {});
    return { dresses, expressions: exprs, dressesMap: mergedDresses };
  }
  const stand = charInfo.meta?.stand || charInfo.officialMeta?.standSpec;
  const dresses = Array.from(new Set([
    ...(stand?.dresses ? Object.keys(stand.dresses) : []),
    ...(charInfo.officialMeta?.dresses || []),
  ]));
  const expressions = Array.from(new Set([
    ...(stand?.expressions ? Object.keys(stand.expressions) : []),
    ...(charInfo.officialMeta?.faces || []),
  ]));
  return { dresses, expressions, dressesMap: null };
}

export function mountPropertyPanel(bodyEl, badgeEl, store, actions) {
  let showInlineNewChar = false;

  function renderSpecific(node, charMap, labels) {
    const charOpts = [
      { value: "", label: "(无)" },
      ...Array.from(charMap.values()).map((c) => ({
        value: c.id,
        label: `${c.id} (${c.name})${c.source === "custom" ? " [自定义]" : (c.inStory ? "" : " [原版]")}`,
      })),
    ];
    const st = store.state;

    switch (node.type) {
      case "say": {
        const vSrc = node.voiceSource || "original";
        const voicePaths = getSyncedAssetPaths(st, "voice", vSrc);
        return `
          ${fieldSelect("角色 ID (charId)", "charId", node.charId, charOpts)}
          ${fieldInput("发言姓名 (speaker)", "speaker", node.speaker, "text", "朝武芳乃")}
          ${fieldTextarea("对话正文 (text)", "text", node.text, "输入对话...")}
          <div class="form-row">
            <label>语音路径 (voice)</label>
            <input type="text" data-prop="voice" list="say-voice-list" value="${esc(node.voice ?? "")}" placeholder="yos001_001.ogg" />
          </div>
          ${buildDatalist("say-voice-list", voicePaths)}
          <div class="form-row-inline">
            ${fieldSelect("语音来源", "voiceSource", vSrc, ["original", "custom"])}
            ${fieldInput("语速 ms (可选)", "speed", node.speed, "number", "28")}
          </div>
        `;
      }
      case "narrate":
        return `
          ${fieldTextarea("旁白正文 (text)", "text", node.text, "输入旁白...")}
          ${fieldInput("逐字间隔 ms (可选)", "speed", node.speed, "number", "28")}
        `;
      case "label":
        return fieldInput("标签名称 (name)", "name", node.name, "text", "route_yoshino");
      case "jump":
        return `
          <div class="form-row">
            <label>目标标签 (target)</label>
            <select data-prop="target">${buildLabelOptionsHtml(labels, node.target, false)}</select>
          </div>
        `;
      case "end":
        return `
          ${fieldInput("结局 ID (endingId)", "endingId", node.endingId, "text", "ending_yoshino_shrine")}
          ${fieldInput("结局标题 (title)", "title", node.title, "text", "暮色神社之约")}
        `;
      case "background": {
        const bgSrc = node.source || "original";
        const bgPaths = getSyncedAssetPaths(st, "bg_or_cg", bgSrc);
        return `
          ${fieldSelect("素材来源 (source)", "source", bgSrc, ["original", "custom"])}
          <div class="form-row">
            <label>图片路径 (src)</label>
            <input type="text" data-prop="src" list="bg-src-list" value="${esc(node.src ?? "")}" placeholder="神社_境内B.png" />
          </div>
          ${buildDatalist("bg-src-list", bgPaths)}
          ${fieldCheckbox("作为事件 CG 显示 (isCg)", "isCg", !!node.isCg)}
          <div class="form-row-inline">
            ${fieldInput("CG 差分 (diff)", "diff", node.diff, "text", "Aa")}
            ${fieldSelect("适配模式 (fit)", "fit", node.fit || "cover", ["cover", "contain"])}
          </div>
          ${fieldInput("纯色背景 (color, 可选)", "color", node.color, "text", "0xFF000000")}
          ${fieldInput("过渡时长 ms (可选)", "duration", node.duration, "number", "0")}
        `;
      }
      case "character": {
        const cInfo = charMap.get(node.charId || "");
        const effSource = node.source || cInfo?.source || "original";
        const { dresses: dressKeys, expressions: exprKeys } = getCharDressAndExprLists(cInfo, node.dress);
        const customCharPaths = getSyncedAssetPaths(st, "character", "custom");
        return `
          <div class="form-row-inline">
            ${fieldSelect("动作 (action)", "action", node.action || "show", ["show", "hide", "move", "clearAll"])}
            ${fieldSelect("素材来源 (source)", "source", effSource, ["original", "custom"])}
          </div>
          ${fieldSelect("角色 ID (charId)", "charId", node.charId, charOpts)}
          <div class="form-row-inline">
            <div class="form-row"><label>服装 (dress)</label><input type="text" data-prop="dress" list="char-dress-list" value="${esc(node.dress ?? "")}" placeholder="default" /></div>
            <div class="form-row"><label>表情/拆分 (expression)</label><input type="text" data-prop="expression" list="char-expr-list" value="${esc(node.expression ?? "")}" placeholder="normal" /></div>
          </div>
          ${buildDatalist("char-dress-list", dressKeys)}
          ${buildDatalist("char-expr-list", exprKeys)}
          ${(effSource === "custom" || node.src) ? `
            <div class="form-row">
              <label>自定义立绘路径 (src)</label>
              <input type="text" data-prop="src" list="char-custom-src-list" value="${esc(node.src ?? "")}" placeholder="characters/pyz.png" />
            </div>
            ${buildDatalist("char-custom-src-list", customCharPaths)}
          ` : ""}
          <div class="form-row-inline">
            ${fieldSelect("站位 (pos)", "pos", node.pos || "", ["", "left", "center", "right"])}
            ${fieldInput("缩放 (scale)", "scale", node.scale, "number", "1.0")}
          </div>
          <div class="form-row-inline">
            ${fieldInput("透明度 (0-255)", "opacity", node.opacity, "number", "255")}
            ${fieldInput("层级 (z)", "z", node.z, "number", "20")}
          </div>
        `;
      }
      case "expression": {
        const cInfo = charMap.get(node.charId || "");
        const effSource = node.source || cInfo?.source || "original";
        const { dresses: dressKeys, expressions: exprKeys } = getCharDressAndExprLists(cInfo, node.dress);
        const customCharPaths = getSyncedAssetPaths(st, "character", "custom");
        return `
          ${fieldSelect("角色 ID (charId)", "charId", node.charId, charOpts)}
          <div class="form-row-inline">
            <div class="form-row"><label>服装 (dress, 可选)</label><input type="text" data-prop="dress" list="expr-dress-list" value="${esc(node.dress ?? "")}" placeholder="" /></div>
            <div class="form-row"><label>表情/拆分 (expression)</label><input type="text" data-prop="expression" list="expr-face-list" value="${esc(node.expression ?? "")}" placeholder="smile" /></div>
          </div>
          ${buildDatalist("expr-dress-list", dressKeys)}
          ${buildDatalist("expr-face-list", exprKeys)}
          ${(effSource === "custom" || node.src) ? `
            <div class="form-row">
              <label>自定义立绘路径 (src, 可选)</label>
              <input type="text" data-prop="src" list="expr-custom-src-list" value="${esc(node.src ?? "")}" placeholder="characters/pyz.png" />
            </div>
            ${buildDatalist("expr-custom-src-list", customCharPaths)}
          ` : ""}
        `;
      }
      case "audio": {
        const aSrc = node.source || "original";
        const bgmPaths = getSyncedAssetPaths(st, "bgm", aSrc);
        return `
          <div class="form-row-inline">
            ${fieldSelect("动作 (action)", "action", node.action || "play", ["play", "stop", "pause", "resume", "volume", "fade"])}
            ${fieldSelect("来源 (source)", "source", aSrc, ["original", "custom"])}
          </div>
          <div class="form-row">
            <label>BGM 路径 (src)</label>
            <input type="text" data-prop="src" list="bgm-src-list" value="${esc(node.src ?? "")}" placeholder="BGM01.opus" />
          </div>
          ${buildDatalist("bgm-src-list", bgmPaths)}
          <div class="form-row-inline">
            ${fieldInput("音量 0-100", "volume", node.volume, "number", "65")}
            ${fieldInput("淡入 fadeIn ms", "fadeIn", node.fadeIn, "number", "800")}
            ${fieldInput("淡出 fadeOut ms", "fadeOut", node.fadeOut, "number", "700")}
          </div>
          ${fieldCheckbox("循环播放 (loop)", "loop", node.loop !== false)}
        `;
      }
      case "sound": {
        const sSrc = node.source || "original";
        const sePaths = getSyncedAssetPaths(st, "se", sSrc);
        return `
          <div class="form-row-inline">
            ${fieldSelect("动作 (action)", "action", node.action || "play", ["play", "stop", "stopAll"])}
            ${fieldSelect("来源 (source)", "source", sSrc, ["original", "custom"])}
          </div>
          <div class="form-row">
            <label>SE 路径 (src)</label>
            <input type="text" data-prop="src" list="se-src-list" value="${esc(node.src ?? "")}" placeholder="sound/★刀／抜く.ogg" />
          </div>
          ${buildDatalist("se-src-list", sePaths)}
          <div class="form-row-inline">
            ${fieldInput("音量 0-100", "volume", node.volume, "number", "85")}
            ${fieldInput("通道 ID (可选)", "id", node.id, "text", "")}
          </div>
        `;
      }
      case "voice": {
        const voSrc = node.source || "original";
        const voPaths = getSyncedAssetPaths(st, "voice", voSrc);
        return `
          <div class="form-row-inline">
            ${fieldSelect("动作 (action)", "action", node.action || "play", ["play", "stop", "skip"])}
            ${fieldSelect("来源 (source)", "source", voSrc, ["original", "custom"])}
          </div>
          ${fieldSelect("角色 (character)", "character", node.character, charOpts)}
          <div class="form-row">
            <label>语音路径 (src)</label>
            <input type="text" data-prop="src" list="vo-src-list" value="${esc(node.src ?? "")}" placeholder="yos001_001.ogg" />
          </div>
          ${buildDatalist("vo-src-list", voPaths)}
          ${fieldCheckbox("等待播完 (waitForEnd)", "waitForEnd", !!node.waitForEnd)}
        `;
      }
      case "wait":
        return `
          ${fieldSelect("等待模式 (mode)", "mode", node.mode || "timeout", ["timeout", "click", "dialogue", "audio", "animation", "event"])}
          ${fieldInput("时长 ms (duration)", "duration", node.duration ?? node.ms, "number", "800")}
          ${fieldCheckbox("可跳过 (skippable)", "skippable", node.skippable !== false)}
          ${fieldCheckbox("可暂停 (pausable)", "pausable", node.pausable !== false)}
        `;
      case "transition": {
        const trSrc = node.source || "original";
        const trPaths = getSyncedAssetPaths(st, "bg_or_cg", trSrc);
        return `
          <div class="form-row-inline">
            ${fieldSelect("效果 (effect)", "effect", node.effect || "fade_in", ["fade_in", "fade_out", "crossfade", "dissolve", "flash", "shake"])}
            ${fieldSelect("缓动 (easing)", "easing", node.easing || "easeInOut", ["linear", "easeIn", "easeOut", "easeInOut"])}
          </div>
          <div class="form-row-inline">
            ${fieldSelect("来源 (source)", "source", trSrc, ["original", "custom"])}
            ${fieldInput("时长 ms", "duration", node.duration, "number", "600")}
          </div>
          <div class="form-row">
            <label>目标图片 (src, 可选)</label>
            <input type="text" data-prop="src" list="tr-src-list" value="${esc(node.src ?? "")}" placeholder="街_甘味処A.png" />
          </div>
          ${buildDatalist("tr-src-list", trPaths)}
          ${fieldCheckbox("作为 CG (isCg)", "isCg", !!node.isCg)}
          ${fieldInput("CG 差分 (diff, 可选)", "diff", node.diff, "text", "Aa")}
        `;
      }
      case "set":
        return `
          <div class="form-row-inline">
            ${fieldSelect("作用域 (scope)", "scope", node.scope || "local", ["local", "global"])}
            ${fieldSelect("运算 (op)", "op", node.op || "=", SET_OPS)}
          </div>
          ${fieldInput("变量名 (var)", "var", node.var, "text", "affection_yoshino")}
          ${fieldInput("值 (value, 支持 JSON)", "value", formatSmartValue(node.value), "text", "1")}
        `;
      case "choice": {
        const opts = Array.isArray(node.options) ? node.options : [];
        const optHtml = opts.map((o, oi) => {
          const muts = Array.isArray(o.set) ? o.set : [];
          const mutHtml = muts.map((m, mi) => `
            <div class="mut-row" data-opt-mut="${oi}:${mi}">
              <input type="text" data-mfield="var" value="${esc(m.var || "")}" placeholder="变量名" />
              <select data-mfield="op">${SET_OPS.map((op) => `<option value="${op}" ${(m.op || "=") === op ? "selected" : ""}>${op}</option>`).join("")}</select>
              <input type="text" data-mfield="value" value="${esc(formatSmartValue(m.value))}" placeholder="值" />
              <button class="btn btn-xs btn-danger" data-del-mut="${oi}:${mi}">×</button>
            </div>
          `).join("");
          return `
            <div class="option-item">
              <div class="option-item-head">
                <span>选项 ${oi + 1}</span>
                <span style="display:flex;gap:3px;">
                  <button class="btn btn-xs" data-opt-move="${oi}:-1" ${oi === 0 ? "disabled" : ""}>↑</button>
                  <button class="btn btn-xs" data-opt-move="${oi}:1" ${oi === opts.length - 1 ? "disabled" : ""}>↓</button>
                  <button class="btn btn-xs btn-danger" data-opt-del="${oi}" ${opts.length <= 1 ? "disabled" : ""}>删除</button>
                </span>
              </div>
              <div class="form-row">
                <label>显示文本</label>
                <input type="text" data-opt-idx="${oi}" data-opt-prop="text" value="${esc(o.text || "")}" />
              </div>
              <div class="form-row">
                <label>跳转目标标签 (target)</label>
                <select data-opt-idx="${oi}" data-opt-prop="target">${buildLabelOptionsHtml(labels, o.target, true)}</select>
              </div>
              <div class="form-row-inline">
                <input type="text" data-opt-idx="${oi}" data-opt-prop="lockedText" value="${esc(o.lockedText || "")}" placeholder="锁定提示文本(可选)" />
                <label class="form-check" style="margin:0;flex:0 0 auto;font-size:11px;">
                  <input type="checkbox" data-opt-idx="${oi}" data-opt-prop="showWhenLocked" data-bool="1" ${o.showWhenLocked ? "checked" : ""} />锁定可见
                </label>
                <label class="form-check" style="margin:0;flex:0 0 auto;font-size:11px;">
                  <input type="checkbox" data-opt-idx="${oi}" data-opt-prop="disabled" data-bool="1" ${o.disabled ? "checked" : ""} />禁用
                </label>
              </div>
              ${renderConditionEditor(o.condition, `options.${oi}.condition`, "显示/可用条件")}
              <div class="cond-box">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:3px;">
                  <span style="font-size:10px;color:var(--gold);font-weight:600;">选中后变量修改 (set)</span>
                  <button class="btn btn-xs" data-add-mut="${oi}">+ 添加变量</button>
                </div>
                ${mutHtml || '<div style="font-size:10px;color:var(--text-dim);">无变量修改</div>'}
              </div>
            </div>
          `;
        }).join("");

        return `
          ${fieldInput("提示文本 (prompt)", "prompt", node.prompt, "text", "要陪谁度过傍晚？")}
          <div class="form-row-inline">
            ${fieldInput("默认高亮下标", "defaultIndex", node.defaultIndex ?? 0, "number", "0")}
            ${fieldCheckbox("允许 ESC 取消", "allowCancel", !!node.allowCancel)}
          </div>
          ${node.allowCancel ? `
            <div class="form-row">
              <label>取消跳转标签 (cancelTarget)</label>
              <select data-prop="cancelTarget">${buildLabelOptionsHtml(labels, node.cancelTarget, true)}</select>
            </div>
          ` : ""}
          <div class="prop-section-title" style="margin-top:8px;">分支选项 (${opts.length})</div>
          ${optHtml}
          <button id="btn-add-opt" class="btn btn-sm">+ 添加选项</button>
        `;
      }
      case "if": {
        const isMulti = Array.isArray(node.branches);
        if (isMulti) {
          const brs = node.branches;
          const brHtml = brs.map((br, bi) => `
            <div class="option-item">
              <div class="option-item-head">
                <span>条件分支 ${bi + 1}</span>
                <span style="display:flex;gap:3px;">
                  <button class="btn btn-xs" data-br-move="${bi}:-1" ${bi === 0 ? "disabled" : ""}>↑</button>
                  <button class="btn btn-xs" data-br-move="${bi}:1" ${bi === brs.length - 1 ? "disabled" : ""}>↓</button>
                  <button class="btn btn-xs btn-danger" data-br-del="${bi}" ${brs.length <= 1 ? "disabled" : ""}>删除</button>
                </span>
              </div>
              <div class="form-row">
                <label>命中目标标签 (target)</label>
                <select data-br-target="${bi}">${buildLabelOptionsHtml(labels, br.target, true)}</select>
              </div>
              ${renderConditionEditor(br.condition || br, `branches.${bi}.condition`, "分支条件")}
            </div>
          `).join("");
          return `
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
              <span style="font-size:11px;color:var(--text-muted);">多分支模式 (${brs.length} 条)</span>
              <button id="btn-add-branch" class="btn btn-xs">+ 添加分支</button>
            </div>
            ${brHtml}
            <div class="form-row">
              <label>默认目标 (defaultTarget)</label>
              <select data-prop="defaultTarget">${buildLabelOptionsHtml(labels, node.defaultTarget || node.elseTarget, true)}</select>
            </div>
          `;
        }
        return `
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
            <span style="font-size:11px;color:var(--text-muted);">单条件模式 (then/else)</span>
            <button id="btn-convert-multi-if" class="btn btn-xs">升级为多分支</button>
          </div>
          ${renderConditionEditor(node.condition, "condition", "判断条件")}
          <div class="form-row" style="margin-top:6px;">
            <label>成立跳转 (thenTarget)</label>
            <select data-prop="thenTarget">${buildLabelOptionsHtml(labels, node.thenTarget, true)}</select>
          </div>
          <div class="form-row">
            <label>否则跳转 (elseTarget)</label>
            <select data-prop="elseTarget">${buildLabelOptionsHtml(labels, node.elseTarget || node.defaultTarget, true)}</select>
          </div>
        `;
      }
      default:
        return `<div class="empty-hint">指令 "${esc(node.type)}" 请通过底部 JSON 编辑器查看。</div>`;
    }
  }

  function renderInlineCharEditor(node, charMap) {
    if (!["say", "character", "expression", "voice"].includes(node.type)) return "";
    const cid = node.charId || node.character || "";
    const cInfo = cid ? charMap.get(cid) : null;
    const customCharPaths = getSyncedAssetPaths(store.state, "character", "custom");
    const isCustom = cInfo?.source === "custom";
    const { dressesMap } = getCharDressAndExprLists(cInfo, node.dress);
    const splitRows = [];
    if (dressesMap) {
      for (const [dk, emap] of Object.entries(dressesMap)) {
        for (const [ek, pv] of Object.entries(emap || {})) {
          splitRows.push({ dk, ek, pv });
        }
      }
    }
    const meta = cInfo?.meta || cInfo?.customMeta || {};

    return `
      <div class="prop-section">
        <div class="prop-section-title" style="display:flex;justify-content:space-between;align-items:center;">
          <span>自定义角色参数</span>
          <button id="pp-toggle-new-char" class="btn btn-xs btn-primary">+ 新建角色</button>
        </div>
        ${showInlineNewChar ? `
          <div class="cond-box" style="margin-bottom:8px;">
            <div class="form-row-inline">
              <div class="form-row"><label>角色 ID</label><input id="pp-nc-id" type="text" placeholder="alice" /></div>
              <div class="form-row"><label>显示名</label><input id="pp-nc-name" type="text" placeholder="爱丽丝" /></div>
            </div>
            <div class="form-row">
              <label>立绘图片</label>
              <select id="pp-nc-img">
                <option value="">(暂不绑定)</option>
                ${customCharPaths.map((p) => `<option value="${esc(p)}">${esc(p)}</option>`).join("")}
              </select>
            </div>
            <div class="form-row-inline">
              <div class="form-row"><label>服装名</label><input id="pp-nc-dress" type="text" value="default" /></div>
              <div class="form-row"><label>表情/拆分</label><input id="pp-nc-expr" type="text" value="normal" /></div>
            </div>
            <div style="display:flex;gap:4px;">
              <button id="pp-nc-create" class="btn btn-xs btn-primary" style="flex:1;">创建并绑定</button>
              <button id="pp-nc-cancel" class="btn btn-xs">取消</button>
            </div>
          </div>
        ` : ""}
        ${cInfo ? `
          <div class="form-row-inline">
            <div class="form-row"><label>显示名 (${esc(cid)})</label><input id="pp-ch-name" type="text" value="${esc(cInfo.name)}" /></div>
            <div class="form-row">
              <label>来源</label>
              <select id="pp-ch-source">
                <option value="custom" ${isCustom ? "selected" : ""}>custom</option>
                <option value="original" ${!isCustom ? "selected" : ""}>original</option>
              </select>
            </div>
          </div>
          <div class="form-row-inline">
            <div class="form-row">
              <label>默认站位</label>
              <select id="pp-ch-pos">
                <option value="left" ${(meta.defaultPos || "center") === "left" ? "selected" : ""}>left</option>
                <option value="center" ${(meta.defaultPos || "center") === "center" ? "selected" : ""}>center</option>
                <option value="right" ${(meta.defaultPos || "center") === "right" ? "selected" : ""}>right</option>
              </select>
            </div>
            <div class="form-row"><label>缩放</label><input id="pp-ch-scale" type="number" step="0.05" value="${esc(meta.defaultScale ?? 1)}" /></div>
          </div>
          <div class="form-row-inline">
            <div class="form-row"><label>层级 Z</label><input id="pp-ch-z" type="number" value="${esc(meta.defaultZ ?? 20)}" /></div>
            <div class="form-row"><label>垂直偏移 offsetY</label><input id="pp-ch-offsety" type="number" value="${esc(meta.offsetY ?? "")}" placeholder="24" /></div>
          </div>
          <button id="pp-ch-save" class="btn btn-xs btn-primary" style="width:100%;margin-bottom:6px;">保存角色参数并同步</button>
          ${isCustom ? `
            <div class="cond-box">
              <div style="font-size:10px;color:var(--gold);font-weight:600;margin-bottom:4px;">服装 / 拆分映射 (${splitRows.length})</div>
              ${splitRows.map((sr) => `
                <div style="display:flex;align-items:center;gap:4px;font-size:10.5px;margin-bottom:3px;">
                  <button class="lg-expr-pill" data-pp-apply-split="${esc(sr.dk)}|${esc(sr.ek)}|${esc(sr.pv)}" title="应用到当前节点" style="padding:1px 6px;font-size:10px;">${esc(sr.dk)}/${esc(sr.ek)}</button>
                  <span style="flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-family:var(--font-mono);color:var(--text-dim);" title="${esc(sr.pv)}">${esc(sr.pv)}</span>
                  <button class="btn btn-xs btn-danger" data-pp-del-split="${esc(sr.dk)}|${esc(sr.ek)}" style="padding:0 5px;">×</button>
                </div>
              `).join("") || '<div style="font-size:10px;color:var(--text-dim);">暂无拆分</div>'}
              <div style="display:grid;grid-template-columns:1fr 1fr;gap:4px;margin-top:6px;">
                <input id="pp-sp-dress" type="text" placeholder="服装 (default)" value="${esc(node.dress || "default")}" style="font-size:10.5px;padding:2px 5px;" />
                <input id="pp-sp-expr" type="text" placeholder="拆分 (smile)" style="font-size:10.5px;padding:2px 5px;" />
              </div>
              <div style="display:flex;gap:4px;margin-top:4px;">
                <select id="pp-sp-img" style="flex:1;font-size:10.5px;padding:2px 4px;">
                  ${customCharPaths.map((p) => `<option value="${esc(p)}">${esc(p)}</option>`).join("") || '<option value="">无自定义立绘</option>'}
                </select>
                <button id="pp-sp-add" class="btn btn-xs">+ 添加拆分</button>
              </div>
            </div>
          ` : ""}
        ` : `<div style="font-size:11px;color:var(--text-dim);">选择角色或点击「+ 新建角色」即可编辑参数与服装拆分。</div>`}
      </div>
    `;
  }

  function render() {
    const selList = store.state.selectedIndices || [];
    if (selList.length > 1) {
      badgeEl.textContent = `已选 ${selList.length} 个`;
      bodyEl.innerHTML = `
        <div class="prop-section">
          <div class="prop-section-title">批量操作 (${selList.length} 个节点)</div>
          <div style="display:flex;flex-direction:column;gap:6px;">
            <button id="batch-dup" class="btn">批量复制选中节点 (Ctrl+D)</button>
            <button id="batch-align-x" class="btn">按首个节点左对齐 (X)</button>
            <button id="batch-dist-y" class="btn">垂直均匀分布 (Y)</button>
            <button id="batch-del" class="btn btn-danger">批量删除选中节点 (Delete)</button>
          </div>
        </div>
        <div class="empty-hint">按住 Ctrl 点击或拖动框选可增减选区；单选节点即可编辑具体属性。</div>
      `;
      bodyEl.querySelector("#batch-dup")?.addEventListener("click", () => actions.duplicateSelected());
      bodyEl.querySelector("#batch-align-x")?.addEventListener("click", () => store.alignSelectedX());
      bodyEl.querySelector("#batch-dist-y")?.addEventListener("click", () => store.distributeSelectedY());
      bodyEl.querySelector("#batch-del")?.addEventListener("click", () => actions.requestDeleteSelection());
      return;
    }

    if (store.state.selectedEdge) {
      const e = store.state.selectedEdge;
      badgeEl.textContent = "已选连线";
      bodyEl.innerHTML = `
        <div class="prop-section">
          <div class="prop-section-title">连线信息</div>
          <div class="form-row"><label>类型</label><input type="text" value="${e.kind === "branch" ? "显式分支跳转" : "隐式顺序流 (script 顺序)"}" disabled /></div>
          <div class="form-row"><label>起点 → 终点</label><input type="text" value="#${e.srcIdx} (${esc(e.srcPort)}) → ${e.dstIdx >= 0 ? `#${e.dstIdx}` : "失效"}" disabled /></div>
          ${e.targetLabel ? `<div class="form-row"><label>目标标签</label><input type="text" value="${esc(e.targetLabel)}" disabled /></div>` : ""}
          ${e.kind === "branch" ? `<button id="btn-prop-disconnect" class="btn btn-danger" style="width:100%;">断开此分支连线</button>` : `<div class="empty-hint">顺序流由数组顺序决定；如需调整请拖动目标节点或使用「上移/下移」。</div>`}
        </div>
      `;
      bodyEl.querySelector("#btn-prop-disconnect")?.addEventListener("click", () => {
        const res = store.disconnectSelectedEdge();
        actions.toast(res.message, res.ok ? "ok" : "warn");
      });
      return;
    }

    const idx = store.state.selectedIndex;
    const node = store.getSelectedNode();
    if (!node) {
      badgeEl.textContent = "未选中";
      bodyEl.innerHTML = `<div class="empty-hint">点击中央画布上的任意剧情节点或连线以查看和编辑其属性。</div>`;
      return;
    }

    const total = store.state.story?.script?.length || 0;
    badgeEl.textContent = `#${idx} ${node.type}`;
    const charMap = getMergedCharMap(store.state, node.charId || node.character || "");
    const { labels } = getNodeLabels(store.state.story);

    bodyEl.innerHTML = `
      <div class="prop-section">
        <div class="prop-section-title">基础元数据</div>
        <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:4px;margin-bottom:6px;">
          <span style="font-size:11px;color:var(--text-muted);white-space:nowrap;">顺序 #${idx} / ${Math.max(0, total - 1)}</span>
          <span style="display:flex;gap:3px;justify-content:flex-end;flex:0 0 auto;">
            <button id="prop-move-up" class="btn btn-xs" ${idx <= 0 ? "disabled" : ""}>上移</button>
            <button id="prop-move-down" class="btn btn-xs" ${idx >= total - 1 ? "disabled" : ""}>下移</button>
            <button id="prop-dup" class="btn btn-xs">复制</button>
            <button id="prop-del" class="btn btn-xs btn-danger">删除</button>
          </span>
        </div>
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
        <div class="prop-section-title" style="display:flex;justify-content:space-between;align-items:center;">
          <span>指令参数</span>
          ${pickPresetForNode(node) !== "" || node.type === "background" ? `<button id="prop-pick-asset" class="btn btn-xs">从素材库选择</button>` : ""}
        </div>
        ${renderSpecific(node, charMap, labels)}
      </div>
      ${renderInlineCharEditor(node, charMap)}
    `;

    bindEvents(idx, charMap);

    // Highlight specific parameter field when jumped from Debugger Error Locator
    const hf = store.state.highlightErrorField;
    if (hf && hf.nodeIndex === idx && hf.field) {
      const targetInp = bodyEl.querySelector(`[data-prop="${CSS.escape(hf.field)}"]`);
      if (targetInp) {
        targetInp.classList.add("field-error-highlight");
        targetInp.scrollIntoView({ behavior: "smooth", block: "center" });
        setTimeout(() => targetInp.classList.remove("field-error-highlight"), 2800);
      }
      store.state.highlightErrorField = null;
    }
  }

  function bindEvents(idx, charMap = new Map()) {
    bodyEl.querySelector("#prop-move-up")?.addEventListener("click", () => store.moveNodeOrder(idx, -1));
    bodyEl.querySelector("#prop-move-down")?.addEventListener("click", () => store.moveNodeOrder(idx, 1));
    bodyEl.querySelector("#prop-dup")?.addEventListener("click", () => actions.duplicateSelected());
    bodyEl.querySelector("#prop-del")?.addEventListener("click", () => actions.requestDeleteSelection());
    bodyEl.querySelector("#prop-pick-asset")?.addEventListener("click", () => {
      const n = store.getSelectedNode();
      actions.openAssetStudio?.(pickPresetForNode(n));
    });

    // Inline custom character parameter editor events
    bodyEl.querySelector("#pp-toggle-new-char")?.addEventListener("click", () => {
      showInlineNewChar = !showInlineNewChar;
      render();
    });
    bodyEl.querySelector("#pp-nc-cancel")?.addEventListener("click", () => {
      showInlineNewChar = false;
      render();
    });
    bodyEl.querySelector("#pp-nc-create")?.addEventListener("click", async () => {
      const cid = sanitizeCharIdClient(bodyEl.querySelector("#pp-nc-id")?.value || "");
      const cname = bodyEl.querySelector("#pp-nc-name")?.value?.trim() || cid;
      const img = bodyEl.querySelector("#pp-nc-img")?.value || "";
      const dress = bodyEl.querySelector("#pp-nc-dress")?.value?.trim() || "default";
      const expr = bodyEl.querySelector("#pp-nc-expr")?.value?.trim() || "normal";
      if (!cid) { actions.toast("请输入有效的角色 ID", "warn"); return; }
      try {
        const res = await actions.upsertCustomCharacter?.({
          id: cid,
          name: cname,
          source: "custom",
          defaultPos: "center",
          defaultScale: 1,
          defaultZ: 20,
          defaultDress: dress,
          defaultExpression: expr,
          image: img,
          dresses: { [dress]: img ? { [expr]: img } : {} },
        });
        if (res?.character) actions.syncCharToStory?.(res.character);
        store.updateNode(idx, (n) => {
          if (n.type === "voice") n.character = cid;
          else n.charId = cid;
          if (n.type === "say") n.speaker = cname;
          if (n.type === "character" || n.type === "expression") {
            n.source = "custom";
            n.dress = dress;
            n.expression = expr;
            if (img) n.src = img;
          }
        }, "structureChange", null, "创建并绑定角色");
        showInlineNewChar = false;
        actions.toast(`已创建并绑定自定义角色 ${cname} (${cid})`, "ok");
      } catch (err) {
        actions.toast(`创建角色失败：${err.message}`, "error");
      }
    });

    const curNodeRef = store.getSelectedNode();
    const activeCid = curNodeRef?.charId || curNodeRef?.character || "";
    const activeInfo = activeCid ? charMap.get(activeCid) : null;

    const persistCustomCharPatch = async (mutator, toastMsg) => {
      if (!activeCid) return;
      const base = activeInfo?.customMeta || activeInfo?.meta || {
        id: activeCid,
        name: activeInfo?.name || activeCid,
        source: "custom",
        defaultPos: "center",
        defaultScale: 1,
        defaultZ: 20,
        defaultDress: "default",
        defaultExpression: "normal",
        image: "",
        dresses: { default: {} },
      };
      const next = JSON.parse(JSON.stringify({ ...base, id: activeCid }));
      if (!next.dresses || typeof next.dresses !== "object") next.dresses = {};
      mutator(next);
      if (next.source === "custom") {
        try {
          const res = await actions.upsertCustomCharacter?.(next);
          if (res?.character) actions.syncCharToStory?.(res.character);
        } catch (err) {
          actions.toast(`保存自定义角色失败：${err.message}`, "error");
          return;
        }
      } else {
        actions.syncCharToStory?.(next);
      }
      actions.toast(toastMsg, "ok");
      render();
    };

    bodyEl.querySelector("#pp-ch-save")?.addEventListener("click", () => {
      const nm = bodyEl.querySelector("#pp-ch-name")?.value?.trim() || activeCid;
      const src = bodyEl.querySelector("#pp-ch-source")?.value || "custom";
      const pos = bodyEl.querySelector("#pp-ch-pos")?.value || "center";
      const scale = Number(bodyEl.querySelector("#pp-ch-scale")?.value) || 1;
      const z = Number(bodyEl.querySelector("#pp-ch-z")?.value) || 20;
      const offYRaw = bodyEl.querySelector("#pp-ch-offsety")?.value;
      persistCustomCharPatch((ch) => {
        ch.name = nm;
        ch.source = src;
        ch.defaultPos = pos;
        ch.defaultScale = scale;
        ch.defaultZ = z;
        if (offYRaw !== undefined && offYRaw !== "") ch.offsetY = Number(offYRaw);
        else delete ch.offsetY;
      }, `已保存角色 ${nm} 参数`);
    });

    bodyEl.querySelector("#pp-sp-add")?.addEventListener("click", () => {
      const dk = bodyEl.querySelector("#pp-sp-dress")?.value?.trim() || "default";
      const ek = bodyEl.querySelector("#pp-sp-expr")?.value?.trim() || "normal";
      const img = bodyEl.querySelector("#pp-sp-img")?.value || "";
      if (!img) { actions.toast("请先在资产中心导入自定义立绘图片", "warn"); return; }
      persistCustomCharPatch((ch) => {
        ch.source = "custom";
        if (!ch.dresses[dk]) ch.dresses[dk] = {};
        ch.dresses[dk][ek] = img;
        if (!ch.image) ch.image = img;
      }, `已添加拆分 ${dk}/${ek}`);
    });

    bodyEl.querySelectorAll("[data-pp-del-split]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const [dk, ek] = btn.dataset.ppDelSplit.split("|");
        persistCustomCharPatch((ch) => {
          if (ch.dresses?.[dk]) delete ch.dresses[dk][ek];
        }, `已删除拆分 ${dk}/${ek}`);
      });
    });

    bodyEl.querySelectorAll("[data-pp-apply-split]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const [dk, ek, pv] = btn.dataset.ppApplySplit.split("|");
        store.updateNode(idx, (n) => {
          n.dress = dk;
          n.expression = ek;
          n.source = "custom";
          if (pv) n.src = pv;
        }, "structureChange", null, "应用服装拆分");
      });
    });

    // Standard property inputs (IME-safe, never triggers panel re-render)
    let isPropIme = false;
    bodyEl.querySelectorAll("[data-prop]").forEach((inp) => {
      const prop = inp.dataset.prop;
      const isStruct = (inp.dataset.bool === "1" && prop === "allowCancel")
        || ["charId", "character", "source", "voiceSource", "dress"].includes(prop);
      const applyProp = () => {
        store.updateNode(idx, (n) => {
          if (inp.dataset.bool === "1") {
            n[prop] = inp.checked;
          } else if (inp.type === "number") {
            if (inp.value === "") delete n[prop];
            else n[prop] = Number(inp.value);
          } else if (n.type === "set" && prop === "value") {
            n[prop] = parseSmartValue(inp.value);
          } else if (inp.value === "" && ["id", "label", "voice", "diff", "color", "dress", "pos", "src", "cancelTarget", "defaultTarget", "elseTarget", "thenTarget"].includes(prop)) {
            delete n[prop];
          } else {
            const oldVal = n[prop];
            n[prop] = inp.value;
            if (prop === "charId" && inp.value) {
              const info = charMap.get(inp.value);
              const oldInfo = oldVal ? charMap.get(oldVal) : null;
              if (info && !info.inStory && (info.customMeta || info.officialMeta)) {
                const payload = info.customMeta || {
                  id: info.id,
                  name: info.name,
                  source: "original",
                  defaultPos: "center",
                  defaultScale: 1,
                  defaultZ: 20,
                  ...(info.officialMeta?.standSpec ? { stand: info.officialMeta.standSpec } : {}),
                };
                actions.syncCharToStory?.(payload);
              }
              if (info && n.type === "say" && (!n.speaker || (oldInfo && n.speaker === oldInfo.name))) {
                n.speaker = info.name;
              }
              if (info && (n.type === "character" || n.type === "expression")) {
                n.source = info.source;
                if (info.source === "custom") {
                  const dk = n.dress || info.customMeta?.defaultDress || "default";
                  const ek = n.expression || info.customMeta?.defaultExpression || "normal";
                  const mapped = info.customMeta?.dresses?.[dk]?.[ek] || info.customMeta?.image || "";
                  if (mapped) n.src = mapped;
                } else {
                  delete n.src;
                }
              }
            }
          }
        }, isStruct ? "structureChange" : "nodeEdit", `${idx}:${prop}`, `修改 ${prop}`);
      };
      if (inp.tagName === "SELECT" || inp.dataset.bool === "1") {
        inp.addEventListener("change", applyProp);
      } else {
        inp.addEventListener("compositionstart", () => { isPropIme = true; });
        inp.addEventListener("compositionend", () => {
          isPropIme = false;
          applyProp();
        });
        inp.addEventListener("input", () => {
          if (isPropIme) return;
          applyProp();
        });
      }
    });

    // Choice option fields
    bodyEl.querySelectorAll("[data-opt-idx]").forEach((inp) => {
      const evName = inp.tagName === "SELECT" || inp.dataset.bool === "1" ? "change" : "input";
      inp.addEventListener(evName, () => {
        const oi = Number(inp.dataset.optIdx);
        const prop = inp.dataset.optProp;
        store.updateNode(idx, (n) => {
          if (!n.options?.[oi]) return;
          if (inp.dataset.bool === "1") n.options[oi][prop] = inp.checked;
          else n.options[oi][prop] = inp.value;
        }, "nodeEdit", `${idx}:opt:${oi}:${prop}`, "修改选项");
      });
    });

    bodyEl.querySelector("#btn-add-opt")?.addEventListener("click", () => {
      store.updateNode(idx, (n) => {
        if (!Array.isArray(n.options)) n.options = [];
        n.options.push({ text: "新选项", target: "" });
      }, "structureChange", null, "添加选项");
    });

    bodyEl.querySelectorAll("[data-opt-del]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const oi = Number(btn.dataset.optDel);
        store.updateNode(idx, (n) => {
          if (Array.isArray(n.options) && n.options.length > 1) n.options.splice(oi, 1);
        }, "structureChange", null, "删除选项");
      });
    });

    bodyEl.querySelectorAll("[data-opt-move]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const [oi, delta] = btn.dataset.optMove.split(":").map(Number);
        store.updateNode(idx, (n) => {
          const dst = oi + delta;
          if (!Array.isArray(n.options) || dst < 0 || dst >= n.options.length) return;
          const [it] = n.options.splice(oi, 1);
          n.options.splice(dst, 0, it);
        }, "structureChange", null, "排序选项");
      });
    });

    // Choice option set mutations
    bodyEl.querySelectorAll("[data-add-mut]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const oi = Number(btn.dataset.addMut);
        store.updateNode(idx, (n) => {
          if (!n.options?.[oi]) return;
          if (!Array.isArray(n.options[oi].set)) n.options[oi].set = [];
          n.options[oi].set.push({ var: "affection_yoshino", op: "+=", value: 1 });
        }, "structureChange", null, "添加选项变量修改");
      });
    });

    bodyEl.querySelectorAll("[data-del-mut]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const [oi, mi] = btn.dataset.delMut.split(":").map(Number);
        store.updateNode(idx, (n) => {
          if (Array.isArray(n.options?.[oi]?.set)) n.options[oi].set.splice(mi, 1);
        }, "structureChange", null, "移除选项变量修改");
      });
    });

    bodyEl.querySelectorAll("[data-opt-mut]").forEach((row) => {
      const [oi, mi] = row.dataset.optMut.split(":").map(Number);
      row.querySelectorAll("[data-mfield]").forEach((inp) => {
        const ev = inp.tagName === "SELECT" ? "change" : "input";
        inp.addEventListener(ev, () => {
          const mf = inp.dataset.mfield;
          store.updateNode(idx, (n) => {
            const mut = n.options?.[oi]?.set?.[mi];
            if (!mut) return;
            mut[mf] = mf === "value" ? parseSmartValue(inp.value) : inp.value;
          }, "nodeEdit", `${idx}:mut:${oi}:${mi}:${mf}`, "编辑变量修改");
        });
      });
    });

    // If branches
    bodyEl.querySelector("#btn-add-branch")?.addEventListener("click", () => {
      store.updateNode(idx, (n) => {
        if (!Array.isArray(n.branches)) n.branches = [];
        n.branches.push({ condition: { var: "chapter", op: ">=", value: 1 }, target: "" });
      }, "structureChange", null, "添加条件分支");
    });

    bodyEl.querySelector("#btn-convert-multi-if")?.addEventListener("click", () => {
      store.updateNode(idx, (n) => {
        const cond = n.condition || { var: "chapter", op: ">=", value: 1 };
        n.branches = [{ condition: cond, target: n.thenTarget || "" }];
        if (n.elseTarget) n.defaultTarget = n.elseTarget;
        delete n.condition;
        delete n.thenTarget;
        delete n.elseTarget;
      }, "structureChange", null, "升级为多分支 if");
    });

    bodyEl.querySelectorAll("[data-br-target]").forEach((sel) => {
      sel.addEventListener("change", () => {
        const bi = Number(sel.dataset.brTarget);
        store.updateNode(idx, (n) => {
          if (n.branches?.[bi]) n.branches[bi].target = sel.value;
        }, "nodeEdit", `${idx}:brt:${bi}`, "修改分支目标");
      });
    });

    bodyEl.querySelectorAll("[data-br-del]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const bi = Number(btn.dataset.brDel);
        store.updateNode(idx, (n) => {
          if (Array.isArray(n.branches) && n.branches.length > 1) n.branches.splice(bi, 1);
        }, "structureChange", null, "删除条件分支");
      });
    });

    bodyEl.querySelectorAll("[data-br-move]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const [bi, delta] = btn.dataset.brMove.split(":").map(Number);
        store.updateNode(idx, (n) => {
          const dst = bi + delta;
          if (!Array.isArray(n.branches) || dst < 0 || dst >= n.branches.length) return;
          const [it] = n.branches.splice(bi, 1);
          n.branches.splice(dst, 0, it);
        }, "structureChange", null, "排序条件分支");
      });
    });

    // Structured condition builder handlers
    bodyEl.querySelectorAll("[data-cenable]").forEach((btn) => {
      btn.addEventListener("click", () => {
        store.updateNode(idx, (n) => {
          setAtPath(n, btn.dataset.cenable, { scope: "local", var: "flag", op: "==", value: true });
        }, "structureChange", null, "启用条件");
      });
    });

    bodyEl.querySelectorAll("[data-cclear]").forEach((btn) => {
      btn.addEventListener("click", () => {
        store.updateNode(idx, (n) => {
          setAtPath(n, btn.dataset.cclear, undefined);
        }, "structureChange", null, "清除条件");
      });
    });

    bodyEl.querySelectorAll("[data-cmode]").forEach((sel) => {
      sel.addEventListener("change", () => {
        const pk = sel.dataset.cmode;
        const newMode = sel.value;
        store.updateNode(idx, (n) => {
          const cur = getAtPath(n, pk);
          const isNot = Boolean(cur?.not);
          const inner = isNot ? cur.not : (cur || { scope: "local", var: "flag", op: "==", value: true });
          const existingList = Array.isArray(inner.all) ? inner.all : Array.isArray(inner.any) ? inner.any : [inner];
          const rebuilt = newMode === "single" ? (existingList[0] || { scope: "local", var: "flag", op: "==", value: true }) : { [newMode]: existingList };
          setAtPath(n, pk, isNot ? { not: rebuilt } : rebuilt);
        }, "structureChange", null, "切换条件逻辑");
      });
    });

    bodyEl.querySelectorAll("[data-cnot]").forEach((chk) => {
      chk.addEventListener("change", () => {
        const pk = chk.dataset.cnot;
        store.updateNode(idx, (n) => {
          const cur = getAtPath(n, pk);
          if (!cur) return;
          if (chk.checked && !cur.not) setAtPath(n, pk, { not: cur });
          else if (!chk.checked && cur.not) setAtPath(n, pk, cur.not);
        }, "structureChange", null, "切换条件取反");
      });
    });

    bodyEl.querySelectorAll("[data-cadd]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const pk = btn.dataset.cadd;
        store.updateNode(idx, (n) => {
          const cur = getAtPath(n, pk);
          const inner = cur?.not ? cur.not : cur;
          if (Array.isArray(inner?.all)) inner.all.push({ scope: "local", var: "flag", op: "==", value: true });
          else if (Array.isArray(inner?.any)) inner.any.push({ scope: "local", var: "flag", op: "==", value: true });
        }, "structureChange", null, "添加子条件");
      });
    });

    bodyEl.querySelectorAll("[data-cremove]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const pathStr = btn.dataset.cremove;
        const parts = pathStr.split(".");
        const last = parts[parts.length - 1];
        store.updateNode(idx, (n) => {
          if (/^\d+$/.test(last)) {
            const arr = getAtPath(n, parts.slice(0, -1).join("."));
            if (Array.isArray(arr) && arr.length > 1) arr.splice(Number(last), 1);
          } else {
            setAtPath(n, pathStr, undefined);
          }
        }, "structureChange", null, "移除子条件");
      });
    });

    bodyEl.querySelectorAll(".cond-row").forEach((row) => {
      const pathStr = row.dataset.condPath;
      row.querySelectorAll("[data-cfield]").forEach((inp) => {
        const ev = inp.tagName === "SELECT" ? "change" : "input";
        inp.addEventListener(ev, () => {
          const cf = inp.dataset.cfield;
          store.updateNode(idx, (n) => {
            const obj = getAtPath(n, pathStr);
            if (!obj) return;
            obj[cf] = cf === "value" ? parseSmartValue(inp.value) : inp.value;
          }, "nodeEdit", `${idx}:${pathStr}:${cf}`, "编辑条件");
        });
      });
    });
  }

  // NEVER re-render on `nodeEdit` / `inlineEdit` so active text inputs keep cursor focus!
  const unsubscribe = store.subscribe((_s, reason) => {
    if (
      reason === "selection" ||
      reason === "edgeSelection" ||
      reason === "storyLoaded" ||
      reason === "focusNode" ||
      reason === "assetApplied" ||
      reason === "structureChange" ||
      reason === "history" ||
      reason === "jsonApplied"
    ) {
      render();
      return;
    }
    if ((reason === "storyMeta" || reason === "customAssets" || reason === "officialStatus") && !bodyEl.contains(document.activeElement)) {
      render();
    }
  });
  render();
  return {
    render,
    dispose() {
      unsubscribe();
    },
  };
}
