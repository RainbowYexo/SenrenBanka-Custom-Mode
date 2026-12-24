// Right sidebar: Redesigned concise Inspector / Property Panel
// Features: compact header, segmented toggles, slider+number+preset scale/opacity/volume controls,
// dress/expression quick chips, dynamic field visibility, collapsible advanced sections, IME safety,
// scroll preservation, and zero pollution of `say` nodes.
import { getNodeLabels } from "../js/graph_model.js";
import {
  clampScale,
  esc,
  formatScalePercent,
  formatSmartValue,
  parseOptionalScale,
  parseSmartValue,
  sanitizeCharId,
} from "../js/utils.js";

const COND_OPS = ["==", "!=", ">", ">=", "<", "<=", "contains", "exists", "truthy", "falsy"];
const SET_OPS = ["=", "+=", "-=", "*=", "/=", "toggle"];

const TYPE_LABELS = {
  say: "💬 角色对白",
  narrate: "≡ 旁白",
  label: "🏷 章节标签",
  jump: "↪ 跳转标签",
  end: "◎ 剧情结局",
  background: "🖼 背景 / CG",
  transition: "✨ 转场效果",
  character: "🧍 角色立绘",
  expression: "😊 切换表情",
  audio: "♪ 背景音乐",
  sound: "🔊 音效 SE",
  voice: "🎤 角色语音",
  wait: "⏱ 等待",
  set: "(x) 变量赋值",
  if: "⑁ 条件分支",
  choice: "⑂ 选项分支",
};

function fieldInput(label, prop, value, type = "text", placeholder = "", title = "") {
  const stepAttr = type === "number" ? 'step="any"' : "";
  return `
    <div class="form-row">
      <label${title ? ` title="${esc(title)}"` : ""}>${esc(label)}</label>
      <input type="${type}" ${stepAttr} data-prop="${esc(prop)}" value="${esc(value ?? "")}" placeholder="${esc(placeholder)}" />
    </div>
  `;
}

function fieldTextarea(label, prop, value, placeholder = "", title = "") {
  return `
    <div class="form-row">
      <label${title ? ` title="${esc(title)}"` : ""}>${esc(label)}</label>
      <textarea data-prop="${esc(prop)}" rows="4" placeholder="${esc(placeholder)}">${esc(value ?? "")}</textarea>
    </div>
  `;
}

function fieldSelect(label, prop, value, options, title = "") {
  const opts = options
    .map((o) => {
      const val = typeof o === "string" ? o : o.value;
      const lbl = typeof o === "string" ? o : o.label;
      return `<option value="${esc(val)}" ${String(value ?? "") === String(val) ? "selected" : ""}>${esc(lbl)}</option>`;
    })
    .join("");
  return `
    <div class="form-row">
      <label${title ? ` title="${esc(title)}"` : ""}>${esc(label)}</label>
      <select data-prop="${esc(prop)}">${opts}</select>
    </div>
  `;
}

function fieldCheckbox(label, prop, checked, title = "") {
  return `
    <label class="form-check"${title ? ` title="${esc(title)}"` : ""}>
      <input type="checkbox" data-prop="${esc(prop)}" data-bool="1" ${checked ? "checked" : ""} />
      <span>${esc(label)}</span>
    </label>
  `;
}

function fieldSegmented(label, prop, currentVal, options, title = "") {
  const cur = String(currentVal ?? "");
  return `
    <div class="form-row">
      <label${title ? ` title="${esc(title)}"` : ""}>${esc(label)}</label>
      <div class="pp-seg" role="group">
        ${options.map((o) => `
          <button type="button" data-seg-prop="${esc(prop)}" data-seg-val="${esc(o.value)}" class="${cur === String(o.value) ? "active" : ""}">${esc(o.label)}</button>
        `).join("")}
      </div>
    </div>
  `;
}

function buildLabelOptionsHtml(labels, currentVal, allowEmpty = true) {
  const cur = String(currentVal ?? "");
  const known = new Set(labels.map((l) => l.label));
  const items = [];
  if (allowEmpty) items.push(`<option value="" ${cur === "" ? "selected" : ""}>(顺序继续)</option>`);
  for (const l of labels) {
    items.push(`<option value="${esc(l.label)}" ${cur === l.label ? "selected" : ""}>*${esc(l.label)} (#${l.index + 1})</option>`);
  }
  if (cur && !known.has(cur)) {
    items.push(`<option value="${esc(cur)}" selected>⚠ ${esc(cur)} (失效标签)</option>`);
  }
  return items.join("");
}

function buildDatalist(id, items) {
  if (!items || items.length === 0) return "";
  return `<datalist id="${esc(id)}">${items.map((x) => `<option value="${esc(x)}"></option>`).join("")}</datalist>`;
}

function renderAtomicCondRow(cond, pathPrefix) {
  const c = cond && typeof cond === "object" ? cond : { scope: "local", var: "", op: "==", value: "" };
  const opOpts = COND_OPS.map((op) => `<option value="${op}" ${(c.op || "==") === op ? "selected" : ""}>${op}</option>`).join("");
  return `
    <div class="cond-row" data-cond-path="${esc(pathPrefix)}">
      <select data-cfield="scope" title="变量作用域">
        <option value="local" ${(c.scope || "local") === "local" ? "selected" : ""}>局部</option>
        <option value="global" ${c.scope === "global" ? "selected" : ""}>全局</option>
      </select>
      <input type="text" data-cfield="var" value="${esc(c.var || "")}" placeholder="变量名" />
      <select data-cfield="op">${opOpts}</select>
      <input type="text" data-cfield="value" value="${esc(formatSmartValue(c.value))}" placeholder="值" />
      <button type="button" class="btn btn-xs btn-danger" data-cremove="${esc(pathPrefix)}" title="移除">×</button>
    </div>
  `;
}

function renderConditionEditor(cond, pathKey, title = "条件") {
  if (!cond || typeof cond !== "object") {
    return `
      <div style="display:flex;justify-content:space-between;align-items:center;padding:3px 0;">
        <span style="font-size:11px;color:var(--text-dim);">${esc(title)}：无限制</span>
        <button type="button" class="btn btn-xs" data-cenable="${esc(pathKey)}">+ 添加条件</button>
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
        <span style="font-size:10.5px;color:var(--gold);font-weight:600;">${esc(title)}</span>
        <select data-cmode="${esc(pathKey)}" style="padding:1px 4px;font-size:10px;">
          <option value="single" ${mode === "single" ? "selected" : ""}>单条件</option>
          <option value="all" ${mode === "all" ? "selected" : ""}>全部满足</option>
          <option value="any" ${mode === "any" ? "selected" : ""}>任一满足</option>
        </select>
        <label style="font-size:10px;display:inline-flex;align-items:center;gap:2px;margin-left:auto;">
          <input type="checkbox" data-cnot="${esc(pathKey)}" ${negated ? "checked" : ""} />取反
        </label>
        <button type="button" class="btn btn-xs btn-danger" data-cclear="${esc(pathKey)}">清除</button>
      </div>
      ${rowsHtml}
      ${mode !== "single" ? `<button type="button" class="btn btn-xs" data-cadd="${esc(pathKey)}">+ 子条件</button>` : ""}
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

function renderScaleControl(node, cInfo) {
  const defScale = clampScale(cInfo?.meta?.defaultScale ?? cInfo?.customMeta?.defaultScale, 1);
  const hasOverride = node.scale !== undefined && node.scale !== null && Number(node.scale) > 0;
  const effScale = hasOverride ? clampScale(node.scale, defScale) : defScale;
  const sliderVal = Math.max(0.2, Math.min(2.0, effScale));
  const presets = [0.5, 0.75, 1.0, 1.25];
  return `
    <div class="form-row">
      <div class="pp-scale-header">
        <label title="scale · 1.0 为舞台标准高度 86%">立绘缩放</label>
        <span id="pp-scale-badge" class="pp-scale-status ${hasOverride ? "is-override" : "is-default"}">
          ${hasOverride ? "独立覆盖" : `跟随默认 (${formatScalePercent(defScale)})`}
        </span>
      </div>
      <div class="pp-slider-row">
        <input id="pp-scale-range" type="range" min="0.2" max="2.0" step="0.05" value="${esc(sliderVal)}" />
        <input id="pp-scale-num" type="number" min="0.1" max="3.0" step="0.05" value="${hasOverride ? esc(effScale) : ""}" placeholder="${esc(defScale)}" />
        <span id="pp-scale-pct" class="pp-slider-pct">${esc(formatScalePercent(effScale))}</span>
      </div>
      <div class="pp-chips">
        ${presets.map((p) => `<button type="button" class="pp-chip ${hasOverride && Math.abs(effScale - p) < 0.01 ? "active" : ""}" data-scale-preset="${p}">${p}×</button>`).join("")}
        <button type="button" class="pp-chip ${!hasOverride ? "active" : ""}" data-scale-preset="">跟随默认</button>
      </div>
    </div>
  `;
}

function renderDressExprChips(cInfo, curDress, curExpr, dresses, expressions) {
  const dressHtml = dresses.length > 0 ? `
    <div class="form-row">
      <label title="dress">服装快捷选择</label>
      <div class="pp-chips">
        ${dresses.map((dk) => `<button type="button" class="pp-chip ${curDress === dk ? "active" : ""}" data-chip-dress="${esc(dk)}">${esc(dk)}</button>`).join("")}
      </div>
    </div>
  ` : "";
  const exprHtml = expressions.length > 0 ? `
    <div class="form-row">
      <label title="expression">表情 / 差分快捷选择</label>
      <div class="pp-chips">
        ${expressions.map((ek) => `<button type="button" class="pp-chip ${curExpr === ek ? "active" : ""}" data-chip-expr="${esc(ek)}">${esc(ek)}</button>`).join("")}
      </div>
    </div>
  ` : "";
  return dressHtml + exprHtml;
}

export function mountPropertyPanel(bodyEl, badgeEl, store, actions) {
  let showInlineNewChar = false;

  function getScrollHost() {
    return bodyEl.closest(".lg-drawer-body") || bodyEl.parentElement || bodyEl;
  }

  function renderSpecific(node, charMap, labels) {
    const charOpts = [
      { value: "", label: "(无)" },
      ...Array.from(charMap.values()).map((c) => ({
        value: c.id,
        label: `${c.name} (${c.id})${c.source === "custom" ? " [自定义]" : (c.inStory ? "" : " [原版]")}`,
      })),
    ];
    const st = store.state;
    const sourceOpts = [
      { value: "original", label: "原版" },
      { value: "custom", label: "自定义" },
    ];

    switch (node.type) {
      case "say": {
        const vSrc = node.voiceSource || "original";
        const voicePaths = getSyncedAssetPaths(st, "voice", vSrc);
        return `
          ${fieldSelect("说话角色", "charId", node.charId, charOpts, "charId")}
          ${fieldInput("显示姓名", "speaker", node.speaker, "text", "朝武芳乃", "speaker")}
          ${fieldTextarea("对话内容", "text", node.text, "输入对话正文...", "text")}
          <details class="pp-details"${node.voice || node.speed !== undefined ? " open" : ""}>
            <summary><span>语音与语速</span><span>${node.voice ? "已绑定" : "可选"}</span></summary>
            <div class="pp-details-body">
              ${fieldSegmented("语音来源", "voiceSource", vSrc, sourceOpts, "voiceSource")}
              <div class="form-row">
                <label title="voice">语音文件</label>
                <input type="text" data-prop="voice" list="say-voice-list" value="${esc(node.voice ?? "")}" placeholder="yos001_001.ogg" />
              </div>
              ${buildDatalist("say-voice-list", voicePaths)}
              ${fieldInput("语速 (ms/字，可选)", "speed", node.speed, "number", "28", "speed")}
            </div>
          </details>
        `;
      }
      case "narrate":
        return `
          ${fieldTextarea("旁白内容", "text", node.text, "输入旁白正文...", "text")}
          ${fieldInput("逐字间隔 (ms，可选)", "speed", node.speed, "number", "28", "speed")}
        `;
      case "label":
        return fieldInput("标签名", "name", node.name, "text", "route_yoshino", "name");
      case "jump":
        return `
          <div class="form-row">
            <label title="target">跳转目标</label>
            <select data-prop="target">${buildLabelOptionsHtml(labels, node.target, false)}</select>
          </div>
        `;
      case "end":
        return `
          ${fieldInput("结局标题", "title", node.title, "text", "暮色神社之约", "title")}
          ${fieldInput("结局 ID", "endingId", node.endingId, "text", "ending_yoshino_shrine", "endingId")}
        `;
      case "background": {
        const bgSrc = node.source || "original";
        const bgPaths = getSyncedAssetPaths(st, "bg_or_cg", bgSrc);
        return `
          ${fieldSegmented("素材来源", "source", bgSrc, sourceOpts, "source")}
          <div class="form-row">
            <label title="src">背景 / CG 文件</label>
            <input type="text" data-prop="src" list="bg-src-list" value="${esc(node.src ?? "")}" placeholder="神社_境内B.png" />
          </div>
          ${buildDatalist("bg-src-list", bgPaths)}
          ${fieldCheckbox("作为事件 CG 显示", "isCg", !!node.isCg, "isCg")}
          <details class="pp-details"${node.diff || node.color || node.duration ? " open" : ""}>
            <summary><span>画面与过渡选项</span><span>可选</span></summary>
            <div class="pp-details-body">
              <div class="form-row-inline">
                ${fieldInput("CG 差分", "diff", node.diff, "text", "Aa", "diff")}
                ${fieldSelect("填充模式", "fit", node.fit || "cover", [{ value: "cover", label: "铺满裁剪" }, { value: "contain", label: "完整显示" }], "fit")}
              </div>
              ${fieldInput("纯色背景 (可选)", "color", node.color, "text", "0xFF000000", "color")}
              ${fieldInput("过渡时长 (ms)", "duration", node.duration, "number", "0", "duration")}
            </div>
          </details>
        `;
      }
      case "character": {
        const act = node.action || "show";
        const actionOpts = [
          { value: "show", label: "登场" },
          { value: "hide", label: "隐藏" },
          { value: "move", label: "移动" },
          { value: "clearAll", label: "全清" },
        ];
        if (act === "clearAll") {
          return `
            ${fieldSegmented("动作", "action", act, actionOpts, "action")}
            <div class="pp-hint">将隐藏当前舞台上的所有角色立绘，并重置临时缩放覆盖。</div>
          `;
        }
        if (act === "hide") {
          return `
            ${fieldSegmented("动作", "action", act, actionOpts, "action")}
            ${fieldSelect("要隐藏的角色", "charId", node.charId, charOpts, "charId")}
            <div class="pp-hint">隐藏该角色，下次重新登场时若未指定缩放将使用角色默认缩放。</div>
          `;
        }
        const cInfo = charMap.get(node.charId || "");
        const effSource = node.source || cInfo?.source || "original";
        const { dresses: dressKeys, expressions: exprKeys } = getCharDressAndExprLists(cInfo, node.dress);
        const customCharPaths = getSyncedAssetPaths(st, "character", "custom");
        const curOp = node.opacity !== undefined ? Math.max(0, Math.min(255, Number(node.opacity))) : 255;
        const posOpts = [
          { value: "left", label: "← 左" },
          { value: "center", label: "● 中" },
          { value: "right", label: "右 →" },
          { value: "", label: "默认" },
        ];
        return `
          ${fieldSegmented("动作", "action", act, actionOpts, "action")}
          ${fieldSelect("角色", "charId", node.charId, charOpts, "charId")}
          ${act === "show" ? renderDressExprChips(cInfo, node.dress || "", node.expression || "", dressKeys, exprKeys) : ""}
          ${fieldSegmented("站位", "pos", node.pos || "", posOpts, "pos")}
          ${renderScaleControl(node, cInfo)}
          <div class="form-row">
            <label title="opacity (0-255)">不透明度</label>
            <div class="pp-slider-row">
              <input id="pp-op-range" type="range" min="0" max="255" step="5" value="${curOp}" />
              <input id="pp-op-num" type="number" min="0" max="255" step="1" value="${curOp}" />
              <span id="pp-op-pct" class="pp-slider-pct">${Math.round((curOp / 255) * 100)}%</span>
            </div>
          </div>
          <details class="pp-details"${node.src || node.z !== undefined ? " open" : ""}>
            <summary><span>高级立绘选项</span><span>层级 / 路径</span></summary>
            <div class="pp-details-body">
              ${fieldSegmented("素材来源", "source", effSource, sourceOpts, "source")}
              <div class="form-row-inline">
                <div class="form-row"><label title="dress">服装键</label><input type="text" data-prop="dress" list="char-dress-list" value="${esc(node.dress ?? "")}" placeholder="default" /></div>
                <div class="form-row"><label title="expression">表情键</label><input type="text" data-prop="expression" list="char-expr-list" value="${esc(node.expression ?? "")}" placeholder="normal" /></div>
              </div>
              ${buildDatalist("char-dress-list", dressKeys)}
              ${buildDatalist("char-expr-list", exprKeys)}
              ${(effSource === "custom" || node.src) ? `
                <div class="form-row">
                  <label title="src">指定图片路径 (可选)</label>
                  <input type="text" data-prop="src" list="char-custom-src-list" value="${esc(node.src ?? "")}" placeholder="留空按服装/表情自动解析" />
                </div>
                ${buildDatalist("char-custom-src-list", customCharPaths)}
              ` : ""}
              ${fieldInput("前后层级 (Z)", "z", node.z, "number", "20", "z")}
            </div>
          </details>
        `;
      }
      case "expression": {
        const cInfo = charMap.get(node.charId || "");
        const effSource = node.source || cInfo?.source || "original";
        const { dresses: dressKeys, expressions: exprKeys } = getCharDressAndExprLists(cInfo, node.dress);
        const customCharPaths = getSyncedAssetPaths(st, "character", "custom");
        return `
          ${fieldSelect("角色", "charId", node.charId, charOpts, "charId")}
          ${renderDressExprChips(cInfo, node.dress || "", node.expression || "", dressKeys, exprKeys)}
          <div class="form-row-inline">
            <div class="form-row"><label title="dress">服装 (可选)</label><input type="text" data-prop="dress" list="expr-dress-list" value="${esc(node.dress ?? "")}" placeholder="不变" /></div>
            <div class="form-row"><label title="expression">表情 / 拆分</label><input type="text" data-prop="expression" list="expr-face-list" value="${esc(node.expression ?? "")}" placeholder="smile" /></div>
          </div>
          ${buildDatalist("expr-dress-list", dressKeys)}
          ${buildDatalist("expr-face-list", exprKeys)}
          ${(effSource === "custom" || node.src) ? `
            <div class="form-row">
              <label title="src">指定图片路径 (可选)</label>
              <input type="text" data-prop="src" list="expr-custom-src-list" value="${esc(node.src ?? "")}" placeholder="留空按服装/表情自动解析" />
            </div>
            ${buildDatalist("expr-custom-src-list", customCharPaths)}
          ` : ""}
        `;
      }
      case "audio": {
        const act = node.action || "play";
        const aSrc = node.source || "original";
        const bgmPaths = getSyncedAssetPaths(st, "bgm", aSrc);
        const showFile = act === "play";
        const showVol = act === "play" || act === "volume" || act === "fade";
        const curVol = node.volume !== undefined ? Math.max(0, Math.min(100, Number(node.volume))) : 65;
        return `
          ${fieldSegmented("动作", "action", act, [
            { value: "play", label: "播放" },
            { value: "stop", label: "停止" },
            { value: "pause", label: "暂停" },
            { value: "resume", label: "恢复" },
            { value: "volume", label: "音量" },
          ], "action")}
          ${showFile ? `
            ${fieldSegmented("来源", "source", aSrc, sourceOpts, "source")}
            <div class="form-row">
              <label title="src">BGM 文件</label>
              <input type="text" data-prop="src" list="bgm-src-list" value="${esc(node.src ?? "")}" placeholder="BGM01.opus" />
            </div>
            ${buildDatalist("bgm-src-list", bgmPaths)}
            ${fieldCheckbox("循环播放", "loop", node.loop !== false, "loop")}
          ` : ""}
          ${showVol ? `
            <div class="form-row">
              <label title="volume (0-100)">音量</label>
              <div class="pp-slider-row">
                <input id="pp-vol-range" type="range" min="0" max="100" step="1" value="${curVol}" />
                <input id="pp-vol-num" type="number" min="0" max="100" step="1" value="${curVol}" />
                <span id="pp-vol-pct" class="pp-slider-pct">${curVol}%</span>
              </div>
            </div>
          ` : ""}
          ${(act === "play" || act === "stop" || act === "fade") ? `
            <div class="form-row-inline">
              ${fieldInput("淡入 (ms)", "fadeIn", node.fadeIn, "number", "800", "fadeIn")}
              ${fieldInput("淡出 (ms)", "fadeOut", node.fadeOut, "number", "700", "fadeOut")}
            </div>
          ` : ""}
        `;
      }
      case "sound": {
        const act = node.action || "play";
        const sSrc = node.source || "original";
        const sePaths = getSyncedAssetPaths(st, "se", sSrc);
        const curVol = node.volume !== undefined ? Math.max(0, Math.min(100, Number(node.volume))) : 85;
        return `
          ${fieldSegmented("动作", "action", act, [
            { value: "play", label: "播放" },
            { value: "stop", label: "停止" },
            { value: "stopAll", label: "全停" },
          ], "action")}
          ${act === "play" ? `
            ${fieldSegmented("来源", "source", sSrc, sourceOpts, "source")}
            <div class="form-row">
              <label title="src">音效文件</label>
              <input type="text" data-prop="src" list="se-src-list" value="${esc(node.src ?? "")}" placeholder="sound/★刀／抜く.ogg" />
            </div>
            ${buildDatalist("se-src-list", sePaths)}
            <div class="form-row">
              <label title="volume (0-100)">音量</label>
              <div class="pp-slider-row">
                <input id="pp-vol-range" type="range" min="0" max="100" step="1" value="${curVol}" />
                <input id="pp-vol-num" type="number" min="0" max="100" step="1" value="${curVol}" />
                <span id="pp-vol-pct" class="pp-slider-pct">${curVol}%</span>
              </div>
            </div>
          ` : ""}
        `;
      }
      case "voice": {
        const act = node.action || "play";
        const voSrc = node.source || "original";
        const voPaths = getSyncedAssetPaths(st, "voice", voSrc);
        return `
          ${fieldSegmented("动作", "action", act, [
            { value: "play", label: "播放" },
            { value: "stop", label: "停止" },
            { value: "skip", label: "跳过" },
          ], "action")}
          ${act === "play" ? `
            ${fieldSegmented("来源", "source", voSrc, sourceOpts, "source")}
            ${fieldSelect("角色", "character", node.character, charOpts, "character")}
            <div class="form-row">
              <label title="src">语音文件</label>
              <input type="text" data-prop="src" list="vo-src-list" value="${esc(node.src ?? "")}" placeholder="yos001_001.ogg" />
            </div>
            ${buildDatalist("vo-src-list", voPaths)}
            ${fieldCheckbox("等待播完", "waitForEnd", !!node.waitForEnd, "waitForEnd")}
          ` : ""}
        `;
      }
      case "wait":
        return `
          ${fieldSelect("等待模式", "mode", node.mode || "timeout", [
            { value: "timeout", label: "延时等待 (timeout)" },
            { value: "click", label: "等待点击 (click)" },
            { value: "dialogue", label: "等待对话 (dialogue)" },
            { value: "audio", label: "等待音频 (audio)" },
            { value: "animation", label: "等待动画 (animation)" },
            { value: "event", label: "等待事件 (event)" },
          ], "mode")}
          ${fieldInput("时长 (ms)", "duration", node.duration ?? node.ms, "number", "800", "duration")}
          <div class="form-row-inline">
            ${fieldCheckbox("可跳过", "skippable", node.skippable !== false, "skippable")}
            ${fieldCheckbox("可暂停", "pausable", node.pausable !== false, "pausable")}
          </div>
        `;
      case "transition": {
        const trSrc = node.source || "original";
        const trPaths = getSyncedAssetPaths(st, "bg_or_cg", trSrc);
        return `
          <div class="form-row-inline">
            ${fieldSelect("效果", "effect", node.effect || "fade_in", ["fade_in", "fade_out", "crossfade", "dissolve", "flash", "shake"], "effect")}
            ${fieldInput("时长 (ms)", "duration", node.duration, "number", "600", "duration")}
          </div>
          ${fieldSelect("缓动曲线", "easing", node.easing || "easeInOut", ["linear", "easeIn", "easeOut", "easeInOut"], "easing")}
          <div class="form-row">
            <label title="src">目标图片 (可选)</label>
            <input type="text" data-prop="src" list="tr-src-list" value="${esc(node.src ?? "")}" placeholder="街_甘味処A.png" />
          </div>
          ${buildDatalist("tr-src-list", trPaths)}
          ${fieldSegmented("来源", "source", trSrc, sourceOpts, "source")}
          ${fieldCheckbox("作为事件 CG", "isCg", !!node.isCg, "isCg")}
          ${node.isCg ? fieldInput("CG 差分 (可选)", "diff", node.diff, "text", "Aa", "diff") : ""}
        `;
      }
      case "set":
        return `
          <div class="form-row-inline">
            ${fieldSegmented("作用域", "scope", node.scope || "local", [{ value: "local", label: "局部" }, { value: "global", label: "全局" }], "scope")}
            ${fieldSelect("运算", "op", node.op || "=", SET_OPS, "op")}
          </div>
          ${fieldInput("变量名", "var", node.var, "text", "affection_yoshino", "var")}
          ${fieldInput("目标值 (支持数字/布尔/JSON)", "value", formatSmartValue(node.value), "text", "1", "value")}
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
              <button type="button" class="btn btn-xs btn-danger" data-del-mut="${oi}:${mi}">×</button>
            </div>
          `).join("");
          return `
            <div class="choice-opt-card">
              <div class="choice-opt-head">
                <strong style="font-size:11px;">选项 ${oi + 1}</strong>
                <span style="display:flex;gap:2px;">
                  <button type="button" class="pp-icon-btn" data-opt-move="${oi}:-1" ${oi === 0 ? "disabled" : ""} title="上移">↑</button>
                  <button type="button" class="pp-icon-btn" data-opt-move="${oi}:1" ${oi === opts.length - 1 ? "disabled" : ""} title="下移">↓</button>
                  <button type="button" class="pp-icon-btn danger" data-opt-del="${oi}" ${opts.length <= 1 ? "disabled" : ""} title="删除">×</button>
                </span>
              </div>
              <div class="form-row">
                <input type="text" data-opt-idx="${oi}" data-opt-prop="text" value="${esc(o.text || "")}" placeholder="选项显示文本" />
              </div>
              <div class="form-row">
                <select data-opt-idx="${oi}" data-opt-prop="target">${buildLabelOptionsHtml(labels, o.target, true)}</select>
              </div>
              ${renderConditionEditor(o.condition, `options.${oi}.condition`, "显示条件")}
              <div style="display:flex;justify-content:space-between;align-items:center;padding:3px 0;">
                <span style="font-size:11px;color:var(--text-dim);">选中后改变量 (${muts.length})</span>
                <button type="button" class="btn btn-xs" data-add-mut="${oi}">+ 变量</button>
              </div>
              ${mutHtml}
              <details class="pp-details" style="margin:4px 0 0;"${o.lockedText || o.showWhenLocked || o.disabled ? " open" : ""}>
                <summary><span>锁定与禁用选项</span></summary>
                <div class="pp-details-body" style="padding:6px;">
                  <div class="form-row"><input type="text" data-opt-idx="${oi}" data-opt-prop="lockedText" value="${esc(o.lockedText || "")}" placeholder="锁定提示文本" /></div>
                  <div style="display:flex;gap:10px;">
                    <label class="form-check" style="margin:0;font-size:11px;">
                      <input type="checkbox" data-opt-idx="${oi}" data-opt-prop="showWhenLocked" data-bool="1" ${o.showWhenLocked ? "checked" : ""} />锁定可见
                    </label>
                    <label class="form-check" style="margin:0;font-size:11px;">
                      <input type="checkbox" data-opt-idx="${oi}" data-opt-prop="disabled" data-bool="1" ${o.disabled ? "checked" : ""} />禁用
                    </label>
                  </div>
                </div>
              </details>
            </div>
          `;
        }).join("");

        return `
          ${fieldInput("提示文本 (可选)", "prompt", node.prompt, "text", "要陪谁度过傍晚？", "prompt")}
          <div style="display:flex;justify-content:space-between;align-items:center;margin:6px 0;">
            <span style="font-size:11px;font-weight:600;color:var(--text-muted);">选项列表 (${opts.length})</span>
            <button type="button" id="btn-add-opt" class="btn btn-xs btn-primary">+ 添加选项</button>
          </div>
          ${optHtml}
          <details class="pp-details"${node.allowCancel || node.defaultIndex ? " open" : ""}>
            <summary><span>取消与默认高亮</span></summary>
            <div class="pp-details-body">
              <div class="form-row-inline">
                ${fieldInput("默认高亮下标", "defaultIndex", node.defaultIndex ?? 0, "number", "0", "defaultIndex")}
                ${fieldCheckbox("允许 ESC 取消", "allowCancel", !!node.allowCancel, "allowCancel")}
              </div>
              ${node.allowCancel ? `
                <div class="form-row">
                  <label title="cancelTarget">取消跳转</label>
                  <select data-prop="cancelTarget">${buildLabelOptionsHtml(labels, node.cancelTarget, true)}</select>
                </div>
              ` : ""}
            </div>
          </details>
        `;
      }
      case "if": {
        const isMulti = Array.isArray(node.branches);
        if (isMulti) {
          const brs = node.branches;
          const brHtml = brs.map((br, bi) => `
            <div class="choice-opt-card">
              <div class="choice-opt-head">
                <strong style="font-size:11px;">分支 ${bi + 1}</strong>
                <span style="display:flex;gap:2px;">
                  <button type="button" class="pp-icon-btn" data-br-move="${bi}:-1" ${bi === 0 ? "disabled" : ""}>↑</button>
                  <button type="button" class="pp-icon-btn" data-br-move="${bi}:1" ${bi === brs.length - 1 ? "disabled" : ""}>↓</button>
                  <button type="button" class="pp-icon-btn danger" data-br-del="${bi}" ${brs.length <= 1 ? "disabled" : ""}>×</button>
                </span>
              </div>
              <div class="form-row">
                <label>满足时跳转</label>
                <select data-br-target="${bi}">${buildLabelOptionsHtml(labels, br.target, true)}</select>
              </div>
              ${renderConditionEditor(br.condition || br, `branches.${bi}.condition`, "分支条件")}
            </div>
          `).join("");
          return `
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
              <span style="font-size:11px;color:var(--text-muted);">多分支 (${brs.length} 条)</span>
              <button type="button" id="btn-add-branch" class="btn btn-xs btn-primary">+ 添加分支</button>
            </div>
            ${brHtml}
            <div class="form-row">
              <label title="defaultTarget">都不满足时跳转</label>
              <select data-prop="defaultTarget">${buildLabelOptionsHtml(labels, node.defaultTarget || node.elseTarget, true)}</select>
            </div>
          `;
        }
        return `
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
            <span style="font-size:11px;color:var(--text-muted);">单条件分支</span>
            <button type="button" id="btn-convert-multi-if" class="btn btn-xs">升级为多分支</button>
          </div>
          ${renderConditionEditor(node.condition, "condition", "判断条件")}
          <div class="form-row" style="margin-top:6px;">
            <label title="thenTarget">成立时跳转</label>
            <select data-prop="thenTarget">${buildLabelOptionsHtml(labels, node.thenTarget, true)}</select>
          </div>
          <div class="form-row">
            <label title="elseTarget">否则跳转</label>
            <select data-prop="elseTarget">${buildLabelOptionsHtml(labels, node.elseTarget || node.defaultTarget, true)}</select>
          </div>
        `;
      }
      default:
        return `<div class="empty-hint">指令 "${esc(node.type)}" 请通过右侧 JSON 页签查看。</div>`;
    }
  }

  function renderInlineCharEditor(node, charMap) {
    if (!["say", "character", "expression", "voice"].includes(node.type)) return "";
    if (node.type === "character" && (node.action === "clearAll" || node.action === "hide")) return "";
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
    const nodeHasScaleOverride = node.type === "character" && node.scale !== undefined && node.scale !== null && Number(node.scale) > 0;
    const defScale = clampScale(meta.defaultScale, 1);

    return `
      <details class="pp-details"${showInlineNewChar ? " open" : ""}>
        <summary>
          <span>角色全局默认设置${cInfo ? ` · ${esc(cInfo.name)}` : ""}</span>
          <span>${cInfo ? formatScalePercent(defScale) : ""}</span>
        </summary>
        <div class="pp-details-body">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:7px;">
            <span class="pp-hint" style="margin:0;">影响所有未单独覆盖的节点</span>
            <button type="button" id="pp-toggle-new-char" class="btn btn-xs btn-primary">+ 新建</button>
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
                <button type="button" id="pp-nc-create" class="btn btn-xs btn-primary" style="flex:1;">创建并绑定</button>
                <button type="button" id="pp-nc-cancel" class="btn btn-xs">取消</button>
              </div>
            </div>
          ` : ""}
          ${cInfo ? `
            ${nodeHasScaleOverride ? `
              <div class="pp-warn-bar">
                <span>当前块已覆盖缩放为 ${esc(formatScalePercent(node.scale))}</span>
                <button type="button" id="pp-clear-node-scale" class="btn btn-xs">清除覆盖</button>
              </div>
            ` : ""}
            <div class="form-row-inline">
              <div class="form-row"><label>显示名</label><input id="pp-ch-name" type="text" value="${esc(cInfo.name)}" /></div>
              <div class="form-row">
                <label>默认站位</label>
                <select id="pp-ch-pos">
                  <option value="left" ${(meta.defaultPos || "center") === "left" ? "selected" : ""}>左 (left)</option>
                  <option value="center" ${(meta.defaultPos || "center") === "center" ? "selected" : ""}>中 (center)</option>
                  <option value="right" ${(meta.defaultPos || "center") === "right" ? "selected" : ""}>右 (right)</option>
                </select>
              </div>
            </div>
            <div class="form-row">
              <label>默认缩放 (1.0 = 舞台 86%)</label>
              <div class="pp-slider-row">
                <input id="pp-ch-scale-range" type="range" min="0.2" max="2.0" step="0.05" value="${esc(Math.max(0.2, Math.min(2.0, defScale)))}" />
                <input id="pp-ch-scale" type="number" min="0.1" max="3.0" step="0.05" value="${esc(defScale)}" />
                <span id="pp-ch-scale-pct" class="pp-slider-pct">${esc(formatScalePercent(defScale))}</span>
              </div>
            </div>
            <div class="form-row-inline">
              <div class="form-row"><label>默认层级 Z</label><input id="pp-ch-z" type="number" value="${esc(meta.defaultZ ?? 20)}" /></div>
              <div class="form-row"><label>垂直偏移 offsetY</label><input id="pp-ch-offsety" type="number" value="${esc(meta.offsetY ?? "")}" placeholder="24" /></div>
            </div>
            <button type="button" id="pp-ch-save" class="btn btn-xs btn-primary" style="width:100%;margin-bottom:6px;">保存默认设置并同步</button>
            ${isCustom ? `
              <div class="cond-box">
                <div style="font-size:10.5px;color:var(--gold);font-weight:600;margin-bottom:4px;">
                  服装 / 拆分映射 (${splitRows.length})
                  ${node.type === "say" ? `<span style="font-weight:400;color:var(--text-dim);"> · 点击将在上方插入切表情块</span>` : ""}
                </div>
                ${splitRows.map((sr) => `
                  <div style="display:flex;align-items:center;gap:4px;font-size:10.5px;margin-bottom:3px;">
                    <button type="button" class="pp-chip" data-pp-apply-split="${esc(sr.dk)}|${esc(sr.ek)}|${esc(sr.pv)}" title="${node.type === "say" ? "在当前对白前插入切表情指令" : "应用到当前节点"}">${esc(sr.dk)}/${esc(sr.ek)}</button>
                    <span style="flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-family:var(--font-mono);color:var(--text-dim);" title="${esc(sr.pv)}">${esc(sr.pv)}</span>
                    <button type="button" class="pp-icon-btn danger" data-pp-del-split="${esc(sr.dk)}|${esc(sr.ek)}" style="width:18px;height:18px;">×</button>
                  </div>
                `).join("") || '<div class="pp-hint">暂无拆分映射</div>'}
                <div style="display:grid;grid-template-columns:1fr 1fr;gap:4px;margin-top:6px;">
                  <input id="pp-sp-dress" type="text" placeholder="服装 (default)" value="${esc(node.dress || "default")}" style="font-size:10.5px;padding:2px 5px;" />
                  <input id="pp-sp-expr" type="text" placeholder="拆分 (smile)" style="font-size:10.5px;padding:2px 5px;" />
                </div>
                <div style="display:flex;gap:4px;margin-top:4px;">
                  <select id="pp-sp-img" style="flex:1;font-size:10.5px;padding:2px 4px;">
                    ${customCharPaths.map((p) => `<option value="${esc(p)}">${esc(p)}</option>`).join("") || '<option value="">无自定义立绘</option>'}
                  </select>
                  <button type="button" id="pp-sp-add" class="btn btn-xs">+ 绑定</button>
                </div>
              </div>
            ` : ""}
          ` : `<div class="pp-hint">选择角色或点击「+ 新建」即可编辑默认参数与服装拆分。</div>`}
        </div>
      </details>
    `;
  }

  function render() {
    const scrollHost = getScrollHost();
    const prevScrollTop = scrollHost.scrollTop;

    const selList = store.state.selectedIndices || [];
    if (selList.length > 1) {
      badgeEl.textContent = `已选 ${selList.length} 个`;
      bodyEl.innerHTML = `
        <div class="prop-group">
          <div class="prop-group-title">批量操作 (${selList.length} 个节点)</div>
          <div style="display:flex;flex-direction:column;gap:6px;">
            <button type="button" id="batch-dup" class="btn">批量复制 (Ctrl+D)</button>
            <button type="button" id="batch-align-x" class="btn">左对齐 (X)</button>
            <button type="button" id="batch-dist-y" class="btn">垂直均匀分布 (Y)</button>
            <button type="button" id="batch-del" class="btn btn-danger">批量删除 (Delete)</button>
          </div>
        </div>
        <div class="empty-hint">按住 Ctrl 点击或框选可增减选区；单选节点可编辑具体参数。</div>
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
        <div class="prop-group">
          <div class="prop-group-title">连线信息</div>
          <div class="form-row"><label>类型</label><input type="text" value="${e.kind === "branch" ? "分支跳转" : "顺序流"}" disabled /></div>
          <div class="form-row"><label>起点 → 终点</label><input type="text" value="#${e.srcIdx + 1} (${esc(e.srcPort)}) → ${e.dstIdx >= 0 ? `#${e.dstIdx + 1}` : "失效"}" disabled /></div>
          ${e.targetLabel ? `<div class="form-row"><label>目标标签</label><input type="text" value="${esc(e.targetLabel)}" disabled /></div>` : ""}
          ${e.kind === "branch"
            ? `<button type="button" id="btn-prop-disconnect" class="btn btn-danger" style="width:100%;">断开此分支连线</button>`
            : `<div class="pp-hint">顺序流由数组顺序决定，可在画布或剧本中调整节点顺序。</div>`}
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
      bodyEl.innerHTML = `<div class="empty-hint">点击左侧剧本块或画布节点以编辑属性。</div>`;
      return;
    }

    const total = store.state.story?.script?.length || 0;
    const typeLabel = TYPE_LABELS[node.type] || node.type;
    badgeEl.textContent = `#${idx + 1} ${node.type}`;
    const charMap = getMergedCharMap(store.state, node.charId || node.character || "");
    const { labels } = getNodeLabels(store.state.story);
    const hasMeta = Boolean((node.id && String(node.id).trim()) || (node.label && String(node.label).trim()));

    bodyEl.innerHTML = `
      <div class="pp-head">
        <div class="pp-head-left">
          <span class="pp-type-chip">${esc(typeLabel)}</span>
          <span class="pp-idx">#${idx + 1}/${total}</span>
        </div>
        <div class="pp-head-actions">
          <button type="button" id="prop-move-up" class="pp-icon-btn" ${idx <= 0 ? "disabled" : ""} title="上移">↑</button>
          <button type="button" id="prop-move-down" class="pp-icon-btn" ${idx >= total - 1 ? "disabled" : ""} title="下移">↓</button>
          <button type="button" id="prop-dup" class="pp-icon-btn" title="复制节点">⧉</button>
          <button type="button" id="prop-del" class="pp-icon-btn danger" title="删除节点">🗑</button>
        </div>
      </div>

      <div class="prop-group">
        <div class="prop-group-title">
          <span>参数</span>
          ${pickPresetForNode(node) !== "" ? `<button type="button" id="prop-pick-asset" class="btn btn-xs">从素材库选择</button>` : ""}
        </div>
        ${renderSpecific(node, charMap, labels)}
      </div>

      ${renderInlineCharEditor(node, charMap)}

      <details class="pp-details"${hasMeta ? " open" : ""}>
        <summary><span>节点标识 (ID / 标签)</span><span>${hasMeta ? "已设置" : "可选"}</span></summary>
        <div class="pp-details-body">
          ${fieldInput("节点 ID", "id", node.id, "text", "n_intro", "id")}
          ${node.type !== "label" ? fieldInput("跳转标签别名", "label", node.label, "text", "如 intro_start", "label") : ""}
        </div>
      </details>
    `;

    bindEvents(idx, charMap);
    scrollHost.scrollTop = prevScrollTop;

    // Highlight specific parameter field when jumped from Debugger Error Locator
    const hf = store.state.highlightErrorField;
    if (hf && hf.nodeIndex === idx && hf.field) {
      const targetInp = bodyEl.querySelector(`[data-prop="${CSS.escape(hf.field)}"]`);
      if (targetInp) {
        targetInp.classList.add("error-field-highlight");
        targetInp.scrollIntoView({ behavior: "smooth", block: "center" });
        setTimeout(() => targetInp.classList.remove("error-field-highlight"), 2800);
      }
      store.state.highlightErrorField = null;
    }
  }

  function applyCharIdChange(n, prop, newVal, oldVal, charMap) {
    if (!newVal) return;
    const info = charMap.get(newVal);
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
        else delete n.src;
      } else {
        delete n.src;
      }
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

    // Segmented button toggles
    bodyEl.querySelectorAll("[data-seg-prop]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const prop = btn.dataset.segProp;
        const val = btn.dataset.segVal;
        store.updateNode(idx, (n) => {
          if (val === "" && prop === "pos") delete n[prop];
          else n[prop] = val;
        }, "structureChange", null, `切换 ${prop}`);
      });
    });

    // Character scale slider + number + presets (live preview without invalid 0 intermediate states)
    const curNodeRef = store.getSelectedNode();
    const activeCid = curNodeRef?.charId || curNodeRef?.character || "";
    const activeInfo = activeCid ? charMap.get(activeCid) : null;
    const defScale = clampScale(activeInfo?.meta?.defaultScale ?? activeInfo?.customMeta?.defaultScale, 1);

    const scaleRange = bodyEl.querySelector("#pp-scale-range");
    const scaleNum = bodyEl.querySelector("#pp-scale-num");
    const scalePct = bodyEl.querySelector("#pp-scale-pct");
    const scaleBadge = bodyEl.querySelector("#pp-scale-badge");

    const syncScaleUi = (valOrUndef) => {
      const hasOv = valOrUndef !== undefined;
      const eff = hasOv ? clampScale(valOrUndef, defScale) : defScale;
      if (scaleRange) scaleRange.value = String(Math.max(0.2, Math.min(2.0, eff)));
      if (scalePct) scalePct.textContent = formatScalePercent(eff);
      if (scaleBadge) {
        scaleBadge.className = `pp-scale-status ${hasOv ? "is-override" : "is-default"}`;
        scaleBadge.textContent = hasOv ? "独立覆盖" : `跟随默认 (${formatScalePercent(defScale)})`;
      }
      bodyEl.querySelectorAll("[data-scale-preset]").forEach((c) => {
        const pv = c.dataset.scalePreset;
        c.classList.toggle("active", pv === "" ? !hasOv : (hasOv && Math.abs(eff - Number(pv)) < 0.01));
      });
    };

    scaleRange?.addEventListener("input", () => {
      const v = clampScale(scaleRange.value, defScale);
      if (scaleNum) scaleNum.value = String(v);
      syncScaleUi(v);
      store.updateNode(idx, (n) => { n.scale = v; }, "nodeEdit", `${idx}:scale`, "调整缩放");
    });

    scaleNum?.addEventListener("input", () => {
      const parsed = parseOptionalScale(scaleNum.value);
      if (parsed === null) return; // Ignore intermediate invalid text like "0" or "0."
      syncScaleUi(parsed);
      store.updateNode(idx, (n) => {
        if (parsed === undefined) delete n.scale;
        else n.scale = parsed;
      }, "nodeEdit", `${idx}:scale`, "调整缩放");
    });

    scaleNum?.addEventListener("blur", () => {
      const parsed = parseOptionalScale(scaleNum.value);
      if (parsed === null) {
        const cur = store.getSelectedNode()?.scale;
        scaleNum.value = cur !== undefined ? String(clampScale(cur, defScale)) : "";
        syncScaleUi(cur !== undefined ? clampScale(cur, defScale) : undefined);
      } else if (parsed !== undefined) {
        scaleNum.value = String(parsed);
      }
    });

    bodyEl.querySelectorAll("[data-scale-preset]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const pv = btn.dataset.scalePreset;
        store.updateNode(idx, (n) => {
          if (pv === "") delete n.scale;
          else n.scale = clampScale(pv, 1);
        }, "structureChange", null, "预设缩放");
      });
    });

    bodyEl.querySelector("#pp-clear-node-scale")?.addEventListener("click", () => {
      store.updateNode(idx, (n) => { delete n.scale; }, "structureChange", null, "清除缩放覆盖");
    });

    // Opacity slider + number
    const opRange = bodyEl.querySelector("#pp-op-range");
    const opNum = bodyEl.querySelector("#pp-op-num");
    const opPct = bodyEl.querySelector("#pp-op-pct");
    const applyOpacity = (raw, syncOther) => {
      const n = Math.max(0, Math.min(255, Math.round(Number(raw))));
      if (!Number.isFinite(n)) return;
      if (syncOther === "num" && opNum) opNum.value = String(n);
      if (syncOther === "range" && opRange) opRange.value = String(n);
      if (opPct) opPct.textContent = `${Math.round((n / 255) * 100)}%`;
      store.updateNode(idx, (node) => { node.opacity = n; }, "nodeEdit", `${idx}:opacity`, "调整不透明度");
    };
    opRange?.addEventListener("input", () => applyOpacity(opRange.value, "num"));
    opNum?.addEventListener("input", () => { if (opNum.value !== "") applyOpacity(opNum.value, "range"); });

    // Volume slider + number
    const volRange = bodyEl.querySelector("#pp-vol-range");
    const volNum = bodyEl.querySelector("#pp-vol-num");
    const volPct = bodyEl.querySelector("#pp-vol-pct");
    const applyVol = (raw, syncOther) => {
      const n = Math.max(0, Math.min(100, Math.round(Number(raw))));
      if (!Number.isFinite(n)) return;
      if (syncOther === "num" && volNum) volNum.value = String(n);
      if (syncOther === "range" && volRange) volRange.value = String(n);
      if (volPct) volPct.textContent = `${n}%`;
      store.updateNode(idx, (node) => { node.volume = n; }, "nodeEdit", `${idx}:volume`, "调整音量");
    };
    volRange?.addEventListener("input", () => applyVol(volRange.value, "num"));
    volNum?.addEventListener("input", () => { if (volNum.value !== "") applyVol(volNum.value, "range"); });

    // Quick dress & expression chips (only rendered on character / expression nodes)
    bodyEl.querySelectorAll("[data-chip-dress]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const dk = btn.dataset.chipDress;
        store.updateNode(idx, (n) => {
          n.dress = dk;
          if (activeInfo?.source === "custom") {
            const ek = n.expression || activeInfo.customMeta?.defaultExpression || "normal";
            const dMap = activeInfo.customMeta?.dresses?.[dk] || activeInfo.meta?.dresses?.[dk] || {};
            const mapped = dMap[ek] || dMap.normal || Object.values(dMap)[0] || "";
            if (mapped) { n.source = "custom"; n.src = mapped; }
          }
        }, "structureChange", null, "切换服装");
      });
    });

    bodyEl.querySelectorAll("[data-chip-expr]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const ek = btn.dataset.chipExpr;
        store.updateNode(idx, (n) => {
          n.expression = ek;
          if (activeInfo?.source === "custom") {
            const dk = n.dress || activeInfo.customMeta?.defaultDress || "default";
            const dMap = activeInfo.customMeta?.dresses?.[dk] || activeInfo.meta?.dresses?.[dk] || {};
            const mapped = dMap[ek] || "";
            if (mapped) { n.source = "custom"; n.src = mapped; }
          }
        }, "structureChange", null, "切换表情");
      });
    });

    // Global default scale slider inside character defaults section
    const chScaleRange = bodyEl.querySelector("#pp-ch-scale-range");
    const chScaleNum = bodyEl.querySelector("#pp-ch-scale");
    const chScalePct = bodyEl.querySelector("#pp-ch-scale-pct");
    chScaleRange?.addEventListener("input", () => {
      const v = clampScale(chScaleRange.value, 1);
      if (chScaleNum) chScaleNum.value = String(v);
      if (chScalePct) chScalePct.textContent = formatScalePercent(v);
    });
    chScaleNum?.addEventListener("input", () => {
      const p = parseOptionalScale(chScaleNum.value);
      if (p === null || p === undefined) return;
      if (chScaleRange) chScaleRange.value = String(Math.max(0.2, Math.min(2.0, p)));
      if (chScalePct) chScalePct.textContent = formatScalePercent(p);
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
      const cid = sanitizeCharId(bodyEl.querySelector("#pp-nc-id")?.value || "");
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
      const pos = bodyEl.querySelector("#pp-ch-pos")?.value || "center";
      const scale = clampScale(bodyEl.querySelector("#pp-ch-scale")?.value, 1);
      const z = Number(bodyEl.querySelector("#pp-ch-z")?.value) || 20;
      const offYRaw = bodyEl.querySelector("#pp-ch-offsety")?.value;
      persistCustomCharPatch((ch) => {
        ch.name = nm;
        ch.defaultPos = pos;
        ch.defaultScale = scale;
        ch.defaultZ = z;
        if (offYRaw !== undefined && offYRaw !== "") ch.offsetY = Number(offYRaw);
        else delete ch.offsetY;
      }, `已保存角色 ${nm} 默认设置`);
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
      }, `已绑定拆分 ${dk}/${ek}`);
    });

    bodyEl.querySelectorAll("[data-pp-del-split]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const [dk, ek] = btn.dataset.ppDelSplit.split("|");
        persistCustomCharPatch((ch) => {
          if (ch.dresses?.[dk]) delete ch.dresses[dk][ek];
        }, `已删除拆分 ${dk}/${ek}`);
      });
    });

    // Safe split apply: on `say` nodes, INSERT an `expression` node before it instead of polluting `say`!
    bodyEl.querySelectorAll("[data-pp-apply-split]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const [dk, ek, pv] = btn.dataset.ppApplySplit.split("|");
        const cur = store.getSelectedNode();
        if (cur && cur.type === "say") {
          store.insertNodeAt(idx, "expression", (n) => {
            n.charId = activeCid;
            n.dress = dk;
            n.expression = ek;
            n.source = "custom";
            if (pv) n.src = pv;
          });
          actions.toast(`已在当前对白前插入切表情块 (${dk}/${ek})`, "ok");
          return;
        }
        store.updateNode(idx, (n) => {
          n.dress = dk;
          n.expression = ek;
          n.source = "custom";
          if (pv) n.src = pv;
        }, "structureChange", null, "应用服装拆分");
      });
    });

    // Standard property inputs (IME-safe)
    const bindImeInput = (el, onApply) => {
      if (el.tagName === "SELECT" || el.dataset.bool === "1") {
        el.addEventListener("change", onApply);
        return;
      }
      let composing = false;
      el.addEventListener("compositionstart", () => { composing = true; });
      el.addEventListener("compositionend", () => {
        composing = false;
        onApply();
      });
      el.addEventListener("input", () => {
        if (composing) return;
        onApply();
      });
    };

    bodyEl.querySelectorAll("[data-prop]").forEach((inp) => {
      const prop = inp.dataset.prop;
      const isStruct = (inp.dataset.bool === "1" && (prop === "allowCancel" || prop === "isCg"))
        || ["charId", "character", "source", "voiceSource", "dress", "action", "target"].includes(prop);
      bindImeInput(inp, () => {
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
            if (prop === "charId") applyCharIdChange(n, prop, inp.value, oldVal, charMap);
          }
        }, isStruct ? "structureChange" : "nodeEdit", `${idx}:${prop}`, `修改 ${prop}`);
      });
    });

    // Choice option fields (IME-safe)
    bodyEl.querySelectorAll("[data-opt-idx]").forEach((inp) => {
      bindImeInput(inp, () => {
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

    // Choice option set mutations (IME-safe)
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
        const mf = inp.dataset.mfield;
        bindImeInput(inp, () => {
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
        const cf = inp.dataset.cfield;
        bindImeInput(inp, () => {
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
