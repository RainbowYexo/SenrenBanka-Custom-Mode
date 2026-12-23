// Pure-JS Graph Model & Runtime<->Editor Mapping for SenrenBanka Story Editor (Stage 5-2)
// Zero DOM dependencies — unit-testable directly via `node --test`.

export const EDITOR_VERSION = "0.6.0";

export const EDITOR_POLLUTION_KEYS = [
  "position",
  "connections",
  "collapsed",
  "editorMeta",
  "editorColor",
  "note",
  "next",
];

export const NODE_TYPE_META = {
  label:      { label: "标签入口", category: "flow",     color: "#e8d278", defaultWidth: 290, hasFlowOut: true  },
  choice:     { label: "分支选择", category: "flow",     color: "#e8b86a", defaultWidth: 300, hasFlowOut: false },
  if:         { label: "条件分支", category: "flow",     color: "#f0945c", defaultWidth: 300, hasFlowOut: false },
  jump:       { label: "跳转",     category: "flow",     color: "#e0a96d", defaultWidth: 290, hasFlowOut: false },
  set:        { label: "变量赋值", category: "flow",     color: "#77c2c4", defaultWidth: 290, hasFlowOut: true  },
  end:        { label: "剧情结局", category: "flow",     color: "#e86b6b", defaultWidth: 290, hasFlowOut: false },
  say:        { label: "角色对话", category: "dialogue", color: "#62b1f6", defaultWidth: 290, hasFlowOut: true  },
  narrate:    { label: "旁白叙述", category: "dialogue", color: "#8896c8", defaultWidth: 290, hasFlowOut: true  },
  wait:       { label: "等待",     category: "dialogue", color: "#9e9e9e", defaultWidth: 290, hasFlowOut: true  },
  transition: { label: "转场效果", category: "dialogue", color: "#c49878", defaultWidth: 290, hasFlowOut: true  },
  background: { label: "背景 / CG", category: "visual",  color: "#5ec28f", defaultWidth: 290, hasFlowOut: true  },
  character:  { label: "角色立绘", category: "visual",   color: "#d982c6", defaultWidth: 290, hasFlowOut: true  },
  expression: { label: "表情切换", category: "visual",   color: "#c772e0", defaultWidth: 290, hasFlowOut: true  },
  audio:      { label: "背景音乐", category: "audio",    color: "#68b5a0", defaultWidth: 290, hasFlowOut: true  },
  sound:      { label: "音效 SE",  category: "audio",    color: "#7ac49a", defaultWidth: 290, hasFlowOut: true  },
  voice:      { label: "角色语音", category: "audio",    color: "#93b0e8", defaultWidth: 290, hasFlowOut: true  },
};

export const ALL_NODE_TYPES = Object.keys(NODE_TYPE_META);

export function deepClone(obj) {
  return JSON.parse(JSON.stringify(obj));
}

export function collectExistingIds(story, editor) {
  const set = new Set();
  for (const n of story?.script || []) {
    if (n && typeof n.id === "string" && n.id.trim()) set.add(n.id.trim());
  }
  for (const k of editor?.nodeOrder || []) {
    if (typeof k === "string" && k.trim()) set.add(k.trim());
  }
  for (const k of Object.keys(editor?.nodes || {})) {
    set.add(k);
  }
  return set;
}

export function collectExistingLabels(story) {
  const set = new Set();
  for (const n of story?.script || []) {
    if (!n || typeof n !== "object") continue;
    if (n.type === "label" && typeof n.name === "string" && n.name.trim()) set.add(n.name.trim());
    if (typeof n.label === "string" && n.label.trim()) set.add(n.label.trim());
  }
  return set;
}

export function generateUniqueId(prefix, existingSet) {
  let i = 1;
  while (true) {
    const candidate = `${prefix}_${String(i).padStart(3, "0")}`;
    if (!existingSet.has(candidate)) {
      existingSet.add(candidate);
      return candidate;
    }
    i += 1;
  }
}

export function computeNodeFingerprint(node) {
  if (!node || typeof node !== "object") return "invalid";
  const parts = [String(node.type || "")];
  for (const k of ["name", "label", "charId", "speaker", "action", "effect", "var", "target", "endingId", "prompt", "src"]) {
    const v = node[k];
    if (v !== undefined && v !== null && String(v) !== "") {
      parts.push(`${k}=${String(v).slice(0, 28)}`);
    }
  }
  if (typeof node.text === "string" && node.text.length > 0) {
    parts.push(`t=${node.text.slice(0, 32)}`);
  }
  return parts.join("|");
}

export function estimateNodeHeight(node, collapsed = false) {
  if (collapsed) return 40;
  if (!node) return 92;
  if (node.type === "choice") {
    const extra = (node.options?.length || 0) + (node.allowCancel ? 1 : 0);
    return 86 + Math.max(1, extra) * 26;
  }
  if (node.type === "if") {
    const extra = Array.isArray(node.branches) ? node.branches.length + 1 : 2;
    return 86 + Math.max(2, extra) * 26;
  }
  if (node.type === "jump") return 102;
  if (node.type === "end") return 90;
  return 96;
}

export function createDefaultNode(type, existingIds = new Set(), existingLabels = new Set(), story = null) {
  if (!NODE_TYPE_META[type]) {
    throw new Error(`Unsupported node type: ${type}`);
  }
  const id = generateUniqueId(`node_${type}`, existingIds);
  const firstCharId = story?.characters ? Object.keys(story.characters)[0] || "" : "";
  const firstCharName = firstCharId ? story.characters[firstCharId]?.name || firstCharId : "";
  const firstLabel = Array.from(existingLabels)[0] || "";

  switch (type) {
    case "label": {
      const name = generateUniqueId("label", existingLabels);
      return { id, type: "label", name };
    }
    case "say":
      return {
        id,
        type: "say",
        ...(firstCharId ? { charId: firstCharId } : {}),
        speaker: firstCharName || "角色名",
        text: "在这里输入新对白。",
      };
    case "narrate":
      return { id, type: "narrate", text: "在这里输入旁白叙述。" };
    case "background":
      return { id, type: "background", source: "original", src: "神社_境内B.png" };
    case "character":
      return {
        id,
        type: "character",
        charId: firstCharId || "yoshino",
        action: "show",
        pos: "center",
        expression: "normal",
      };
    case "expression":
      return {
        id,
        type: "expression",
        charId: firstCharId || "yoshino",
        expression: "smile",
      };
    case "audio":
      return {
        id,
        type: "audio",
        channel: "bgm",
        action: "play",
        source: "original",
        src: "BGM01.opus",
        volume: 65,
        fadeIn: 600,
        loop: true,
      };
    case "sound":
      return {
        id,
        type: "sound",
        action: "play",
        source: "original",
        src: "sound/▽ドア開ける／玄関（引き戸）.ogg",
        volume: 85,
      };
    case "voice":
      return {
        id,
        type: "voice",
        action: "play",
        source: "original",
        ...(firstCharId ? { character: firstCharId } : {}),
        src: "yos001_001.ogg",
      };
    case "wait":
      return { id, type: "wait", mode: "timeout", duration: 600, skippable: true };
    case "transition":
      return { id, type: "transition", effect: "fade_in", duration: 500, easing: "easeOut" };
    case "set":
      return { id, type: "set", scope: "local", var: "chapter", op: "=", value: 1 };
    case "choice":
      return {
        id,
        type: "choice",
        prompt: "请选择下一步行动：",
        defaultIndex: 0,
        allowCancel: false,
        options: [
          { text: "选项 A", target: firstLabel },
          { text: "选项 B", target: firstLabel },
        ],
      };
    case "if":
      return {
        id,
        type: "if",
        branches: [
          {
            condition: { var: "chapter", op: ">=", value: 1 },
            target: firstLabel,
          },
        ],
        defaultTarget: firstLabel,
      };
    case "jump":
      return { id, type: "jump", target: firstLabel };
    case "end":
      return { id, type: "end", endingId: generateUniqueId("ending", new Set()), title: "新结局" };
    default:
      return { id, type };
  }
}

/**
 * 4-tier Runtime <-> Editor reconciliation without mutating story.script!
 *   Tier 1: explicit node.id match
 *   Tier 2: rawEditor.nodeOrder[i] + fingerprint match
 *   Tier 3: cross-index fingerprint match (survives external script[] reordering!)
 *   Tier 4: Stage 5-1 idx_<i> fallback or fresh unique UID
 */
export function reconcileEditorMeta(story, rawEditor, editorVersion = EDITOR_VERSION) {
  const script = Array.isArray(story?.script) ? story.script : [];
  const oldNodes = rawEditor?.nodes && typeof rawEditor.nodes === "object" ? rawEditor.nodes : {};
  const oldOrder = Array.isArray(rawEditor?.nodeOrder) ? rawEditor.nodeOrder : [];
  const oldViewport = rawEditor?.viewport && typeof rawEditor.viewport === "object"
    ? {
        x: Number.isFinite(Number(rawEditor.viewport.x)) ? Number(rawEditor.viewport.x) : 0,
        y: Number.isFinite(Number(rawEditor.viewport.y)) ? Number(rawEditor.viewport.y) : 0,
        zoom: Math.max(0.25, Math.min(2.0, Number(rawEditor.viewport.zoom) || 1.0)),
      }
    : { x: 0, y: 0, zoom: 1.0 };

  const usedKeys = new Set();
  const nodeOrder = new Array(script.length).fill("");
  const newNodes = {};

  // Build available UID pool for Tier 3 fingerprint matching
  const fpBuckets = new Map();
  for (const [k, meta] of Object.entries(oldNodes)) {
    if (meta && typeof meta.fingerprint === "string" && meta.fingerprint) {
      if (!fpBuckets.has(meta.fingerprint)) fpBuckets.set(meta.fingerprint, []);
      fpBuckets.get(meta.fingerprint).push(k);
    }
  }

  // Tier 1: explicit node.id
  script.forEach((node, idx) => {
    if (node && typeof node.id === "string" && node.id.trim()) {
      const k = node.id.trim();
      if (!usedKeys.has(k)) {
        nodeOrder[idx] = k;
        usedKeys.add(k);
      }
    }
  });

  // Tier 2: positional nodeOrder[idx] with matching fingerprint (or empty old fingerprint)
  script.forEach((node, idx) => {
    if (nodeOrder[idx]) return;
    const candidate = oldOrder[idx];
    if (typeof candidate === "string" && candidate && !usedKeys.has(candidate) && oldNodes[candidate]) {
      const fp = computeNodeFingerprint(node);
      const oldFp = oldNodes[candidate].fingerprint;
      if (!oldFp || oldFp === fp) {
        nodeOrder[idx] = candidate;
        usedKeys.add(candidate);
      }
    }
  });

  // Tier 3: cross-index fingerprint match (resilient to reordering!)
  script.forEach((node, idx) => {
    if (nodeOrder[idx]) return;
    const fp = computeNodeFingerprint(node);
    const bucket = fpBuckets.get(fp);
    if (bucket) {
      const match = bucket.find((k) => !usedKeys.has(k));
      if (match) {
        nodeOrder[idx] = match;
        usedKeys.add(match);
      }
    }
  });

  // Tier 4: Stage 5-1 idx_<i> fallback or new unique key
  const genSet = new Set([...usedKeys, ...Object.keys(oldNodes)]);
  script.forEach((node, idx) => {
    if (nodeOrder[idx]) return;
    const fallback = `idx_${idx}`;
    if (!usedKeys.has(fallback) && oldNodes[fallback]) {
      nodeOrder[idx] = fallback;
      usedKeys.add(fallback);
    } else {
      const fresh = !usedKeys.has(fallback) ? fallback : generateUniqueId("uid", genSet);
      nodeOrder[idx] = fresh;
      usedKeys.add(fresh);
    }
  });

  // Populate normalized nodes dict with default positions for new entries
  let colX = 80;
  let curY = 60;
  const colW = 370;
  script.forEach((node, idx) => {
    const key = nodeOrder[idx];
    const prev = oldNodes[key];
    const meta = NODE_TYPE_META[node?.type] || { defaultWidth: 290 };
    if (node?.type === "label" && idx > 0 && curY > 680) {
      colX += colW;
      curY = 60;
    }
    const collapsed = prev ? Boolean(prev.collapsed) : false;
    const estH = estimateNodeHeight(node, collapsed);
    newNodes[key] = {
      ...(prev && typeof prev === "object" ? prev : {}),
      x: prev && Number.isFinite(Number(prev.x)) ? Math.round(Number(prev.x)) : colX,
      y: prev && Number.isFinite(Number(prev.y)) ? Math.round(Number(prev.y)) : curY,
      width: prev && Number.isFinite(Number(prev.width)) ? Number(prev.width) : meta.defaultWidth,
      height: estH,
      collapsed,
      fingerprint: computeNodeFingerprint(node),
    };
    curY += Math.max(128, estH + 26);
  });

  return {
    editorSchemaVersion: 1,
    editorVersion,
    storyId: String(story?.id || rawEditor?.storyId || "story"),
    updatedAt: rawEditor?.updatedAt || "",
    viewport: oldViewport,
    nodeOrder,
    nodes: newNodes,
    edges: rawEditor?.edges && typeof rawEditor.edges === "object" ? deepClone(rawEditor.edges) : {},
  };
}

export function getNodeUid(editor, idx) {
  return editor?.nodeOrder?.[idx] || `idx_${idx}`;
}

export function getNodeMeta(editor, idx) {
  const uid = getNodeUid(editor, idx);
  return editor?.nodes?.[uid] || { x: 80, y: 60 + idx * 128, width: 290, height: 96, collapsed: false };
}

export function getNodeLabels(story) {
  const labels = [];
  const labelMap = new Map();
  const script = story?.script || [];
  script.forEach((node, index) => {
    if (!node || typeof node !== "object") return;
    if (node.type === "label" && typeof node.name === "string" && node.name.trim()) {
      const lbl = node.name.trim();
      if (!labelMap.has(lbl)) {
        labelMap.set(lbl, index);
        labels.push({ label: lbl, index, isLabelNode: true });
      }
    }
    if (typeof node.label === "string" && node.label.trim()) {
      const lbl = node.label.trim();
      if (!labelMap.has(lbl)) {
        labelMap.set(lbl, index);
        labels.push({ label: lbl, index, isLabelNode: false });
      }
    }
  });
  return { labels, labelMap };
}

export function getNodeDefinedLabel(node) {
  if (!node || typeof node !== "object") return "";
  if (node.type === "label" && typeof node.name === "string" && node.name.trim()) return node.name.trim();
  if (typeof node.label === "string" && node.label.trim()) return node.label.trim();
  return "";
}

export function getNodeOutputPorts(node) {
  if (!node || typeof node !== "object") return [];
  if (node.type === "end") return [];
  if (node.type === "jump") {
    return [{ id: "target", kind: "branch", label: "跳转", targetLabel: node.target || "", color: "#e0a96d" }];
  }
  if (node.type === "choice") {
    const ports = (Array.isArray(node.options) ? node.options : []).map((opt, oi) => ({
      id: `opt:${oi}`,
      kind: "branch",
      label: (opt?.text || `选项 ${oi + 1}`).slice(0, 14),
      targetLabel: opt?.target || "",
      color: "#e8b86a",
      optionIndex: oi,
    }));
    if (node.allowCancel) {
      ports.push({
        id: "cancel",
        kind: "branch",
        label: "取消",
        targetLabel: node.cancelTarget || "",
        color: "#c49878",
      });
    }
    return ports;
  }
  if (node.type === "if") {
    if (Array.isArray(node.branches)) {
      const ports = node.branches.map((br, bi) => ({
        id: `branch:${bi}`,
        kind: "branch",
        label: `分支 ${bi + 1}`,
        targetLabel: br?.target || "",
        color: "#f0945c",
        branchIndex: bi,
      }));
      ports.push({
        id: "default",
        kind: "branch",
        label: "默认",
        targetLabel: node.defaultTarget || node.elseTarget || "",
        color: "#a69ba8",
      });
      return ports;
    }
    return [
      { id: "then", kind: "branch", label: "真 (then)", targetLabel: node.thenTarget || "", color: "#f0945c" },
      { id: "else", kind: "branch", label: "假 (else)", targetLabel: node.elseTarget || node.defaultTarget || "", color: "#a69ba8" },
    ];
  }
  return [{ id: "flow", kind: "flow", label: "下一步", targetLabel: "", color: "#7f728a" }];
}

export function computeEdges(story) {
  const script = story?.script || [];
  const { labelMap } = getNodeLabels(story);
  const edges = [];

  script.forEach((node, srcIdx) => {
    if (!node || typeof node !== "object") return;
    const ports = getNodeOutputPorts(node);
    for (const port of ports) {
      if (port.kind === "flow") {
        if (srcIdx + 1 < script.length) {
          edges.push({
            id: `${srcIdx}:flow->${srcIdx + 1}`,
            kind: "flow",
            srcIdx,
            srcPort: "flow",
            dstIdx: srcIdx + 1,
            label: "",
            color: "#6e6179",
            broken: false,
            nodeType: node.type,
          });
        }
      } else {
        const tgt = (port.targetLabel || "").trim();
        if (!tgt) {
          // If an `if` branch omits target, StoryEngine falls through to srcIdx + 1
          if (node.type === "if" && srcIdx + 1 < script.length) {
            edges.push({
              id: `${srcIdx}:${port.id}->fallthrough`,
              kind: "flow",
              srcIdx,
              srcPort: port.id,
              dstIdx: srcIdx + 1,
              label: `${port.label} (顺序)`,
              color: "#7f728a",
              broken: false,
              nodeType: node.type,
              implicitFallthrough: true,
            });
          }
          continue;
        }
        const dstIdx = labelMap.has(tgt) ? labelMap.get(tgt) : -1;
        edges.push({
          id: `${srcIdx}:${port.id}->${tgt}`,
          kind: "branch",
          srcIdx,
          srcPort: port.id,
          dstIdx,
          targetLabel: tgt,
          label: port.label,
          color: dstIdx >= 0 ? port.color : "#e86b6b",
          broken: dstIdx < 0,
          nodeType: node.type,
        });
      }
    }
  });

  return edges;
}

export function findReferencesToIndices(story, indices) {
  const idxSet = new Set(indices);
  const labelOwner = new Map();
  const script = story?.script || [];

  for (const idx of idxSet) {
    const node = script[idx];
    if (!node) continue;
    if (node.type === "label" && node.name) labelOwner.set(node.name, idx);
    if (node.label) labelOwner.set(node.label, idx);
  }
  if (labelOwner.size === 0) return [];

  const refs = [];
  if (story?.startLabel && labelOwner.has(story.startLabel)) {
    refs.push({
      kind: "startLabel",
      srcIdx: -1,
      field: "startLabel",
      targetLabel: story.startLabel,
      targetIdx: labelOwner.get(story.startLabel),
    });
  }

  script.forEach((node, srcIdx) => {
    if (!node || idxSet.has(srcIdx)) return;
    if (node.type === "jump" && labelOwner.has(node.target)) {
      refs.push({ kind: "jump", srcIdx, field: "target", targetLabel: node.target, targetIdx: labelOwner.get(node.target) });
    }
    if (node.type === "choice") {
      (node.options || []).forEach((opt, oi) => {
        if (opt?.target && labelOwner.has(opt.target)) {
          refs.push({
            kind: "choice",
            srcIdx,
            optionIndex: oi,
            field: `options[${oi}].target`,
            targetLabel: opt.target,
            targetIdx: labelOwner.get(opt.target),
          });
        }
      });
      if (node.cancelTarget && labelOwner.has(node.cancelTarget)) {
        refs.push({
          kind: "choice_cancel",
          srcIdx,
          field: "cancelTarget",
          targetLabel: node.cancelTarget,
          targetIdx: labelOwner.get(node.cancelTarget),
        });
      }
    }
    if (node.type === "if") {
      (node.branches || []).forEach((br, bi) => {
        if (br?.target && labelOwner.has(br.target)) {
          refs.push({
            kind: "if_branch",
            srcIdx,
            branchIndex: bi,
            field: `branches[${bi}].target`,
            targetLabel: br.target,
            targetIdx: labelOwner.get(br.target),
          });
        }
      });
      for (const f of ["thenTarget", "elseTarget", "defaultTarget"]) {
        if (node[f] && labelOwner.has(node[f])) {
          refs.push({ kind: "if_target", srcIdx, field: f, targetLabel: node[f], targetIdx: labelOwner.get(node[f]) });
        }
      }
    }
  });
  return refs;
}

export function validateConnection(story, srcIdx, portId, dstIdx) {
  const script = story?.script || [];
  const src = script[srcIdx];
  const dst = script[dstIdx];
  if (!src || !dst) return { ok: false, code: "INVALID_INDEX", message: "源或目标节点不存在。" };
  if (srcIdx === dstIdx) return { ok: false, code: "SELF_LOOP_BLOCKED", message: "不允许节点连接到自身。" };
  if (src.type === "end") return { ok: false, code: "END_NO_OUTGOING", message: "end 为终止节点，不允许创建后继连线。" };

  const isBranchPort = portId && portId !== "flow";
  if (isBranchPort) {
    const dstLabel = getNodeDefinedLabel(dst);
    if (!dstLabel) {
      return {
        ok: false,
        code: "TARGET_MUST_BE_LABEL",
        message: "分支与跳转目标必须是 label 节点（或设置了 label 属性的节点），因为 StoryEngine 仅支持按标签跳转。",
      };
    }
    return { ok: true, mode: "branch", targetLabel: dstLabel };
  }

  // Normal sequential flow port
  if (dstIdx === srcIdx + 1) {
    return { ok: true, mode: "already_connected", message: "已为相邻顺序节点。" };
  }
  const dstLabel = getNodeDefinedLabel(dst);
  if (dstLabel && findReferencesToIndices(story, [dstIdx]).length > 0) {
    return {
      ok: false,
      code: "FLOW_TO_LABEL_USE_JUMP",
      message: `目标标签「${dstLabel}」已被其他分支引用，不能直接通过顺序流重排。请插入 jump 节点跳转到该标签。`,
    };
  }
  return { ok: true, mode: "reorder" };
}

export function connectPorts(story, editor, srcIdx, portId, dstIdx) {
  const check = validateConnection(story, srcIdx, portId, dstIdx);
  if (!check.ok) return check;
  if (check.mode === "already_connected") return check;

  const src = story.script[srcIdx];
  if (check.mode === "branch") {
    const tgt = check.targetLabel;
    if (src.type === "jump" && portId === "target") {
      src.target = tgt;
    } else if (src.type === "choice") {
      if (portId === "cancel") {
        src.cancelTarget = tgt;
      } else if (portId.startsWith("opt:")) {
        const oi = Number(portId.slice(4));
        if (!Array.isArray(src.options) || !src.options[oi]) {
          return { ok: false, code: "INVALID_PORT", message: "选项端口不存在。" };
        }
        src.options[oi].target = tgt;
      }
    } else if (src.type === "if") {
      if (portId === "default") {
        src.defaultTarget = tgt;
      } else if (portId === "then") {
        src.thenTarget = tgt;
      } else if (portId === "else") {
        src.elseTarget = tgt;
      } else if (portId.startsWith("branch:")) {
        const bi = Number(portId.slice(7));
        if (!Array.isArray(src.branches) || !src.branches[bi]) {
          return { ok: false, code: "INVALID_PORT", message: "条件分支端口不存在。" };
        }
        src.branches[bi].target = tgt;
      }
    }
    return { ok: true, mode: "branch", targetLabel: tgt, message: `已连接至标签「${tgt}」` };
  }

  // mode === "reorder": move dstIdx immediately after srcIdx (preserving all (x, y) coords!)
  const [movedNode] = story.script.splice(dstIdx, 1);
  const [movedUid] = editor.nodeOrder.splice(dstIdx, 1);
  const insertAt = dstIdx < srcIdx ? srcIdx : srcIdx + 1;
  story.script.splice(insertAt, 0, movedNode);
  editor.nodeOrder.splice(insertAt, 0, movedUid);
  return { ok: true, mode: "reorder", newIndex: insertAt, message: `已调整顺序：节点移至 #${insertAt}（保留画布坐标）` };
}

export function disconnectEdge(story, edge) {
  if (!edge || edge.kind !== "branch") {
    return { ok: false, message: "顺序流由 script[] 数组顺序决定，无法直接断开。请使用「上移/下移」或添加 jump/end。" };
  }
  const src = story?.script?.[edge.srcIdx];
  if (!src) return { ok: false, message: "源节点不存在。" };
  const p = edge.srcPort || "";
  if (src.type === "jump" && p === "target") {
    src.target = "";
  } else if (src.type === "choice") {
    if (p === "cancel") delete src.cancelTarget;
    else if (p.startsWith("opt:")) {
      const oi = Number(p.slice(4));
      if (src.options?.[oi]) src.options[oi].target = "";
    }
  } else if (src.type === "if") {
    if (p === "default") delete src.defaultTarget;
    else if (p === "then") delete src.thenTarget;
    else if (p === "else") delete src.elseTarget;
    else if (p.startsWith("branch:")) {
      const bi = Number(p.slice(7));
      if (src.branches?.[bi]) src.branches[bi].target = "";
    }
  }
  return { ok: true, message: "已断开分支目标连线。" };
}

export function insertNode(story, editor, type, afterIdx = null, pos = null) {
  const existingIds = collectExistingIds(story, editor);
  const existingLabels = collectExistingLabels(story);
  const node = createDefaultNode(type, existingIds, existingLabels, story);
  const uid = node.id;

  const insertAt = afterIdx !== null && afterIdx >= 0 && afterIdx < story.script.length
    ? afterIdx + 1
    : story.script.length;

  let x = 100;
  let y = 100;
  if (pos && Number.isFinite(pos.x) && Number.isFinite(pos.y)) {
    x = Math.round(pos.x);
    y = Math.round(pos.y);
  } else if (insertAt > 0) {
    const prevMeta = getNodeMeta(editor, insertAt - 1);
    x = prevMeta.x + 40;
    y = prevMeta.y + (prevMeta.height || 96) + 28;
  }

  story.script.splice(insertAt, 0, node);
  editor.nodeOrder.splice(insertAt, 0, uid);
  editor.nodes[uid] = {
    x,
    y,
    width: NODE_TYPE_META[type]?.defaultWidth || 290,
    height: estimateNodeHeight(node, false),
    collapsed: false,
    fingerprint: computeNodeFingerprint(node),
  };
  return insertAt;
}

export function duplicateNodes(story, editor, indices) {
  const sorted = Array.from(new Set(indices))
    .filter((i) => i >= 0 && i < story.script.length)
    .sort((a, b) => a - b);
  if (sorted.length === 0) return [];

  const existingIds = collectExistingIds(story, editor);
  const existingLabels = collectExistingLabels(story);
  const insertBase = sorted[sorted.length - 1] + 1;
  const newIndices = [];

  sorted.forEach((origIdx, k) => {
    const origNode = story.script[origIdx];
    const origMeta = getNodeMeta(editor, origIdx);
    const cloned = deepClone(origNode);
    const newId = generateUniqueId(`node_${cloned.type}`, existingIds);
    cloned.id = newId;

    // Never collide with original labels or silently steal incoming jump targets
    if (cloned.type === "label" && cloned.name) {
      cloned.name = generateUniqueId(`${cloned.name}_copy`, existingLabels);
    }
    if (cloned.label) {
      cloned.label = generateUniqueId(`${cloned.label}_copy`, existingLabels);
    }

    const dstIdx = insertBase + k;
    story.script.splice(dstIdx, 0, cloned);
    editor.nodeOrder.splice(dstIdx, 0, newId);
    editor.nodes[newId] = {
      x: Math.round((origMeta.x || 80) + 48),
      y: Math.round((origMeta.y || 60) + 48),
      width: origMeta.width || NODE_TYPE_META[cloned.type]?.defaultWidth || 290,
      height: estimateNodeHeight(cloned, false),
      collapsed: false,
      fingerprint: computeNodeFingerprint(cloned),
    };
    newIndices.push(dstIdx);
  });

  return newIndices;
}

export function deleteNodes(story, editor, indices, refAction = { mode: "abort" }) {
  const sortedDesc = Array.from(new Set(indices))
    .filter((i) => i >= 0 && i < story.script.length)
    .sort((a, b) => b - a);
  if (sortedDesc.length === 0) return { ok: true, deletedCount: 0 };

  const refs = findReferencesToIndices(story, sortedDesc);
  if (refs.length > 0 && (!refAction || refAction.mode === "abort")) {
    return { ok: false, references: refs };
  }

  if (refs.length > 0 && (refAction.mode === "clear" || refAction.mode === "retarget")) {
    const newTarget = refAction.mode === "retarget" ? (refAction.retargetLabel || "") : "";
    for (const r of refs) {
      if (r.kind === "startLabel") {
        story.startLabel = newTarget;
        continue;
      }
      const src = story.script[r.srcIdx];
      if (!src) continue;
      if (r.kind === "jump") src.target = newTarget;
      else if (r.kind === "choice" && src.options?.[r.optionIndex]) src.options[r.optionIndex].target = newTarget;
      else if (r.kind === "choice_cancel") {
        if (newTarget) src.cancelTarget = newTarget;
        else delete src.cancelTarget;
      } else if (r.kind === "if_branch" && src.branches?.[r.branchIndex]) {
        src.branches[r.branchIndex].target = newTarget;
      } else if (r.kind === "if_target") {
        if (newTarget) src[r.field] = newTarget;
        else delete src[r.field];
      }
    }
  }

  for (const idx of sortedDesc) {
    story.script.splice(idx, 1);
    const [removedUid] = editor.nodeOrder.splice(idx, 1);
    if (removedUid && !editor.nodeOrder.includes(removedUid)) {
      delete editor.nodes[removedUid];
    }
  }

  return { ok: true, deletedCount: sortedDesc.length, updatedRefs: refs.length };
}

export function moveNodeOrder(story, editor, idx, delta) {
  const dst = idx + delta;
  if (idx < 0 || idx >= story.script.length || dst < 0 || dst >= story.script.length || delta === 0) {
    return idx;
  }
  const [n] = story.script.splice(idx, 1);
  const [u] = editor.nodeOrder.splice(idx, 1);
  story.script.splice(dst, 0, n);
  editor.nodeOrder.splice(dst, 0, u);
  return dst;
}

export function autoArrangeLayout(story, editor) {
  const script = story?.script || [];
  let colX = 80;
  let curY = 60;
  const colW = 390;
  const nodes = {};

  script.forEach((node, idx) => {
    const uid = getNodeUid(editor, idx);
    const prev = editor.nodes?.[uid] || {};
    const collapsed = Boolean(prev.collapsed);
    const h = estimateNodeHeight(node, collapsed);
    if (node?.type === "label" && idx > 0 && curY > 360) {
      colX += colW;
      curY = 60;
    }
    nodes[uid] = {
      ...prev,
      x: colX,
      y: curY,
      width: NODE_TYPE_META[node?.type]?.defaultWidth || 290,
      height: h,
      collapsed,
      fingerprint: computeNodeFingerprint(node),
    };
    curY += Math.max(122, h + 30);
  });

  editor.nodes = nodes;
  return nodes;
}

export function sanitizeExportStory(story) {
  const clean = deepClone(story);
  if (Array.isArray(clean?.script)) {
    for (const node of clean.script) {
      if (!node || typeof node !== "object") continue;
      for (const bad of EDITOR_POLLUTION_KEYS) {
        delete node[bad];
      }
      // Never leak transient editor preview URLs, tokens, or breakpoints into runtime story.json
      for (const transient of ["previewUrl", "previewToken", "isFavorite", "verificationStatus", "assetId", "breakpoints"]) {
        delete node[transient];
      }
    }
  }
  if (clean.schemaVersion !== 1) {
    throw new Error(`Invalid schemaVersion: ${clean.schemaVersion}`);
  }
  return "\uFEFF" + JSON.stringify(clean, null, 2) + "\n";
}

// === Stage 5-3: Official & Custom Asset Binding Rules (strictly aligned with STORY_SCHEMA.md) ===

export const ASSET_BINDING_RULES = {
  character_stand: { allowedNodes: ["character", "expression"], defaultNodeType: "character" },
  background:      { allowedNodes: ["background", "transition"], defaultNodeType: "background" },
  cg:              { allowedNodes: ["background", "transition"], defaultNodeType: "background" },
  bgm:             { allowedNodes: ["audio"], defaultNodeType: "audio" },
  se:              { allowedNodes: ["sound"], defaultNodeType: "sound" },
  voice:           { allowedNodes: ["voice", "say"], defaultNodeType: "voice" },
  custom_image:    { allowedNodes: ["background", "transition", "character"], defaultNodeType: "background" },
  custom_audio:    { allowedNodes: ["audio", "sound", "voice", "say"], defaultNodeType: "audio" },
};

function _resolveAssetBindingKind(asset) {
  if (!asset || typeof asset !== "object") return "";
  if (asset.source === "custom" || asset.assetType === "custom") {
    return asset.kind === "audio" ? "custom_audio" : asset.kind === "image" ? "custom_image" : "";
  }
  return ASSET_BINDING_RULES[asset.assetType] ? asset.assetType : "";
}

function _mapCostumeKey(story, charId, costumeName) {
  if (!costumeName || costumeName === "all_info_txt") return "";
  const dresses = story?.characters?.[charId]?.stand?.dresses;
  if (dresses && typeof dresses === "object") {
    for (const [k, v] of Object.entries(dresses)) {
      if (v === costumeName || k === costumeName) return k;
    }
  }
  return costumeName;
}

function _mapExpressionKey(story, charId, exprCode) {
  if (!exprCode || exprCode === "all_info_txt") return "";
  const exprs = story?.characters?.[charId]?.stand?.expressions;
  if (exprs && typeof exprs === "object") {
    for (const [k, v] of Object.entries(exprs)) {
      if (v === exprCode || k === exprCode) return k;
    }
  }
  return exprCode;
}

export function canBindAssetToNode(asset, node) {
  if (!asset || !node) return { ok: false, code: "INVALID_TARGET", message: "素材或目标节点无效。" };
  const kind = _resolveAssetBindingKind(asset);
  const rule = ASSET_BINDING_RULES[kind];
  if (!rule) {
    return {
      ok: false,
      code: "UNBINDABLE_ASSET",
      message: `素材类型「${asset.assetType || asset.kind || "unknown"}」不支持直接绑定到剧情节点。`,
    };
  }
  if (!rule.allowedNodes.includes(node.type)) {
    return {
      ok: false,
      code: "INCOMPATIBLE_ASSET_NODE",
      message: `不能将「${kind}」素材绑定到「${node.type}」节点（支持：${rule.allowedNodes.join(" / ")}）。`,
    };
  }
  return { ok: true, kind };
}

export function bindAssetToNode(story, nodeIdx, asset) {
  const node = story?.script?.[nodeIdx];
  const check = canBindAssetToNode(asset, node);
  if (!check.ok) return check;

  const srcKind = asset.source === "custom" || asset.assetType === "custom" ? "custom" : "original";
  const pathVal = String(asset.storagePath || asset.relPath || "").trim();
  if (!pathVal && check.kind !== "character_stand") {
    return { ok: false, code: "MISSING_STORAGE_PATH", message: "素材缺少有效路径。" };
  }

  switch (check.kind) {
    case "character_stand": {
      const cid = String(asset.characterId || "").trim();
      if (!cid) return { ok: false, code: "MISSING_CHAR_ID", message: "角色立绘缺少 characterId。" };
      if (!story.characters) story.characters = {};
      if (!story.characters[cid] && asset.characterName) {
        story.characters[cid] = { id: cid, name: asset.characterName, source: "original" };
      }
      if (asset.standSpec && story.characters[cid] && !story.characters[cid].stand) {
        story.characters[cid].stand = deepClone(asset.standSpec);
      }
      const mappedDress = _mapCostumeKey(story, cid, asset.costume);
      const mappedExpr = _mapExpressionKey(story, cid, asset.expression);
      node.charId = cid;
      if (node.type === "character") {
        node.action = "show";
        delete node.src;
        delete node.image;
        node.source = "original";
        if (mappedDress) node.dress = mappedDress;
        if (mappedExpr) node.expression = mappedExpr;
        else if (!node.expression) node.expression = "normal";
      } else {
        if (mappedDress) node.dress = mappedDress;
        node.expression = mappedExpr || "normal";
      }
      return { ok: true, message: `已绑定立绘：${asset.characterName || cid}${mappedExpr ? ` (${mappedExpr})` : ""}` };
    }
    case "background": {
      node.source = srcKind;
      node.src = pathVal;
      node.isCg = false;
      delete node.diff;
      return { ok: true, message: `已绑定背景：${pathVal}` };
    }
    case "cg": {
      node.source = srcKind;
      node.src = pathVal;
      node.isCg = true;
      if (asset.diff) node.diff = asset.diff;
      return { ok: true, message: `已绑定 CG：${pathVal}` };
    }
    case "bgm": {
      node.channel = "bgm";
      node.action = "play";
      node.source = srcKind;
      node.src = pathVal;
      if (node.loop === undefined) node.loop = true;
      return { ok: true, message: `已绑定 BGM：${pathVal}` };
    }
    case "se": {
      node.action = "play";
      node.source = srcKind;
      node.src = pathVal;
      return { ok: true, message: `已绑定 SE：${pathVal}` };
    }
    case "voice": {
      if (node.type === "say") {
        node.voice = pathVal;
        node.voiceSource = srcKind;
        if (!node.charId && asset.characterId) node.charId = asset.characterId;
        if (!node.speaker && asset.characterName) node.speaker = asset.characterName;
      } else {
        node.action = "play";
        node.source = srcKind;
        node.src = pathVal;
        if (asset.characterId) node.character = asset.characterId;
      }
      return { ok: true, message: `已绑定语音：${pathVal}` };
    }
    case "custom_image": {
      node.source = "custom";
      node.src = pathVal;
      if (node.type === "background" && asset.category === "cg") {
        node.isCg = true;
      } else if (node.type === "character") {
        node.action = "show";
        if (asset.category === "characters" || !node.charId) {
          const base = pathVal.split("/").pop() || "custom_char";
          node.charId = base.replace(/\.[^.]+$/, "").replace(/[^a-zA-Z0-9_-]/g, "_") || "custom_char";
        }
      }
      return { ok: true, message: `已绑定自定义图片：${pathVal}` };
    }
    case "custom_audio": {
      if (node.type === "say") {
        node.voice = pathVal;
        node.voiceSource = "custom";
      } else {
        node.action = "play";
        node.source = "custom";
        node.src = pathVal;
      }
      return { ok: true, message: `已绑定自定义音频：${pathVal}` };
    }
    default:
      return { ok: false, code: "UNHANDLED_BIND", message: "未处理的绑定类型。" };
  }
}

export function createBoundNodeFromAsset(story, editor, asset, afterIdx = null, pos = null) {
  const kind = _resolveAssetBindingKind(asset);
  const rule = ASSET_BINDING_RULES[kind];
  if (!rule) {
    return { ok: false, code: "UNBINDABLE_ASSET", message: `素材类型「${asset?.assetType || "unknown"}」不能直接创建剧情节点。` };
  }
  let targetType = rule.defaultNodeType;
  if (asset.source === "custom" || asset.assetType === "custom") {
    const cat = String(asset.category || "").toLowerCase();
    if (cat === "characters") targetType = "character";
    else if (cat === "se") targetType = "sound";
    else if (cat === "voice") targetType = "voice";
    else if (cat === "bgm") targetType = "audio";
    else if (cat === "cg" || cat === "backgrounds" || cat === "ui") targetType = "background";
  }
  const newIdx = insertNode(story, editor, targetType, afterIdx, pos);
  const bindRes = bindAssetToNode(story, newIdx, asset);
  if (!bindRes.ok) {
    deleteNodes(story, editor, [newIdx], { mode: "clear" });
    return bindRes;
  }
  const uid = getNodeUid(editor, newIdx);
  if (editor.nodes?.[uid]) {
    editor.nodes[uid].fingerprint = computeNodeFingerprint(story.script[newIdx]);
  }
  return { ok: true, index: newIdx, nodeType: targetType, message: `已创建 ${targetType} 节点并绑定：${asset.storagePath || asset.relPath || asset.characterName}` };
}
