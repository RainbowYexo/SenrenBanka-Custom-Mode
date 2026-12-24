// Pure-JS Script Outline, WYSIWYG Stage Snapshot, Narrative Analysis & Asset Usage Core
// Zero DOM dependencies — unit-testable directly via `node --test`.
import { clampScale } from "./utils.js";

function deepClone(obj) {
  return JSON.parse(JSON.stringify(obj));
}

function normalizePath(p) {
  return String(p || "").trim().replaceAll("\\", "/");
}

function collectNodeLabel(node) {
  if (!node || typeof node !== "object") return "";
  if (node.type === "label" && typeof node.name === "string" && node.name.trim()) {
    return node.name.trim();
  }
  if (typeof node.label === "string" && node.label.trim()) {
    return node.label.trim();
  }
  return "";
}

function summarizeNodeShort(node) {
  if (!node || typeof node !== "object") return "";
  switch (node.type) {
    case "say": return `${node.speaker || node.charId || "？"}：${String(node.text || "").slice(0, 26)}`;
    case "narrate": return String(node.text || "").slice(0, 28);
    case "label": return `*${node.name || ""}`;
    case "background": return `${node.isCg ? "[CG] " : ""}${node.src || node.color || "纯色背景"}`;
    case "transition": return `${node.effect || "transition"} ${node.src || ""}`.trim();
    case "character": return `${node.action || "show"} ${node.charId || ""} ${node.expression || ""}`.trim();
    case "expression": return `${node.charId || ""} → ${node.expression || ""}`;
    case "audio": return `BGM ${node.action || "play"} ${node.src || ""}`.trim();
    case "sound": return `SE ${node.action || "play"} ${node.src || ""}`.trim();
    case "voice": return `VOICE ${node.src || ""}`.trim();
    case "set": return `${node.var || ""} ${node.op || "="} ${JSON.stringify(node.value ?? node.valueVar ?? "")}`;
    case "if": return Array.isArray(node.branches) ? `条件 (${node.branches.length} 分支)` : "条件分支";
    case "choice": return `${node.prompt || "选项"} (${(node.options || []).length})`;
    case "jump": return `→ *${node.target || ""}`;
    case "wait": return `等待 ${node.mode || "timeout"} ${node.duration ?? node.ms ?? 0}ms`;
    case "end": return `结局：${node.title || node.endingId || ""}`;
    default: return String(node.type || "node");
  }
}

function extractTargetsFromNode(node) {
  const out = [];
  if (!node || typeof node !== "object") return out;
  if (node.type === "jump" && typeof node.target === "string" && node.target.trim()) {
    out.push({ kind: "jump", label: node.target.trim(), detail: "跳转" });
  } else if (node.type === "choice") {
    if (Array.isArray(node.options)) {
      node.options.forEach((opt, oi) => {
        if (opt && typeof opt.target === "string" && opt.target.trim()) {
          out.push({ kind: "choice", label: opt.target.trim(), detail: opt.text || `选项 ${oi + 1}`, optIndex: oi });
        }
      });
    }
    if (node.allowCancel && typeof node.cancelTarget === "string" && node.cancelTarget.trim()) {
      out.push({ kind: "choice", label: node.cancelTarget.trim(), detail: "取消" });
    }
  } else if (node.type === "if") {
    if (Array.isArray(node.branches)) {
      node.branches.forEach((br, bi) => {
        if (br && typeof br.target === "string" && br.target.trim()) {
          out.push({ kind: "if_true", label: br.target.trim(), detail: `分支 ${bi + 1}` });
        }
      });
    } else if (typeof node.thenTarget === "string" && node.thenTarget.trim()) {
      out.push({ kind: "if_true", label: node.thenTarget.trim(), detail: "True" });
    }
    const defT = node.defaultTarget || node.elseTarget;
    if (typeof defT === "string" && defT.trim()) {
      out.push({ kind: "if_false", label: defT.trim(), detail: "默认/False" });
    }
  }
  return out;
}

function collectConditionVars(cond, bucket) {
  if (!cond || typeof cond !== "object") return;
  if (Array.isArray(cond.all)) {
    cond.all.forEach((sub) => collectConditionVars(sub, bucket));
    return;
  }
  if (Array.isArray(cond.any)) {
    cond.any.forEach((sub) => collectConditionVars(sub, bucket));
    return;
  }
  if (cond.not && typeof cond.not === "object") {
    collectConditionVars(cond.not, bucket);
    return;
  }
  if (typeof cond.var === "string" && cond.var.trim()) {
    bucket.push({ name: cond.var.trim(), scope: cond.scope || "local" });
  }
  if (typeof cond.valueVar === "string" && cond.valueVar.trim()) {
    bucket.push({ name: cond.valueVar.trim(), scope: cond.valueScope || cond.scope || "local" });
  }
}

function _applySetVar(vars, name, value, scope = "local", op = "=") {
  const bag = scope === "global" ? vars.global : vars.local;
  const before = bag[name];
  if (op === "=") bag[name] = value;
  else if (op === "+=") bag[name] = (before === undefined ? 0 : before) + value;
  else if (op === "-=") bag[name] = (before === undefined ? 0 : before) - value;
  else if (op === "*=") bag[name] = (before === undefined ? 0 : before) * value;
  else if (op === "/=") {
    if (Number(value) !== 0) bag[name] = (before === undefined ? 0 : before) / value;
  } else if (op === "toggle") {
    bag[name] = !before;
  }
}

function _getVarValue(vars, name, scope = "local") {
  const bag = scope === "global" ? vars.global : vars.local;
  return Object.prototype.hasOwnProperty.call(bag, name) ? bag[name] : undefined;
}

/**
 * Partition story.script into ordered sections (chapters/fragments) by label anchors.
 * Nodes before the first label form an implicit entry section.
 */
export function buildScriptOutline(story) {
  const script = Array.isArray(story?.script) ? story.script : [];
  if (script.length === 0) return [];

  const startLabel = typeof story?.startLabel === "string" ? story.startLabel.trim() : "";
  const refCounts = new Map();
  for (const node of script) {
    for (const t of extractTargetsFromNode(node)) {
      refCounts.set(t.label, (refCounts.get(t.label) || 0) + 1);
    }
  }
  if (startLabel) {
    refCounts.set(startLabel, (refCounts.get(startLabel) || 0) + 1);
  }

  const sections = [];
  let cur = null;

  for (let i = 0; i < script.length; i++) {
    const node = script[i];
    const lbl = collectNodeLabel(node);
    if (lbl || !cur) {
      if (cur) {
        cur.endIndex = i - 1;
        cur.nodeCount = cur.endIndex - cur.startIndex + 1;
        sections.push(cur);
      }
      const secId = lbl ? `sec_${lbl}` : `sec_entry_${i}`;
      cur = {
        id: secId,
        label: lbl,
        title: lbl || "开场入口",
        startIndex: i,
        endIndex: i,
        nodeCount: 1,
        charIds: [],
        endingTitles: [],
        refCount: lbl ? (refCounts.get(lbl) || 0) : 0,
        isEntry: (startLabel && lbl === startLabel) || (!startLabel && i === 0),
        wordCount: 0,
        chapterNum: null,
        hasChoice: false,
        hasIf: false,
        outgoingTargets: [],
      };
    }

    if (!node || typeof node !== "object") continue;
    if ((node.type === "say" || node.type === "character" || node.type === "expression") && node.charId) {
      if (!cur.charIds.includes(node.charId)) cur.charIds.push(node.charId);
    }
    if (node.type === "say" || node.type === "narrate") {
      cur.wordCount += String(node.text || "").length;
    }
    if (node.type === "set" && node.var === "chapter" && Number.isFinite(Number(node.value))) {
      cur.chapterNum = Number(node.value);
    }
    if (node.type === "choice") cur.hasChoice = true;
    if (node.type === "if") cur.hasIf = true;
    if (node.type === "end") {
      cur.endingTitles.push(node.title || node.endingId || "结局");
    }
    for (const t of extractTargetsFromNode(node)) {
      if (!cur.outgoingTargets.some((x) => x.label === t.label && x.kind === t.kind)) {
        cur.outgoingTargets.push(t);
      }
    }
  }

  if (cur) {
    cur.endIndex = script.length - 1;
    cur.nodeCount = cur.endIndex - cur.startIndex + 1;
    sections.push(cur);
  }

  // Carry chapterNum forward when unset
  let lastCh = 1;
  for (const s of sections) {
    if (s.chapterNum !== null) lastCh = s.chapterNum;
    else s.chapterNum = lastCh;
  }

  return sections;
}

/**
 * Find the section containing nodeIndex from a prebuilt outline.
 */
export function findSectionForIndex(outline, nodeIndex) {
  if (!Array.isArray(outline) || outline.length === 0) return null;
  for (const sec of outline) {
    if (nodeIndex >= sec.startIndex && nodeIndex <= sec.endIndex) return sec;
  }
  return outline[0];
}

function _resolveCustomCharSrc(meta, dress, expr, explicitSrc = "", prevSrc = "") {
  if (explicitSrc) return explicitSrc;
  const d = dress || meta?.defaultDress || "default";
  const e = expr || meta?.defaultExpression || "normal";
  const dresses = meta?.dresses;
  if (dresses && typeof dresses === "object") {
    const byDress = dresses[d];
    if (byDress && typeof byDress === "object") {
      if (byDress[e]) return byDress[e];
      if (byDress.normal) return byDress.normal;
      const firstInDress = Object.values(byDress).find((v) => typeof v === "string" && v);
      if (firstInDress) return firstInDress;
    }
    if (dresses.default && typeof dresses.default === "object") {
      if (dresses.default[e]) return dresses.default[e];
      if (dresses.default.normal) return dresses.default.normal;
    }
  }
  return meta?.image || prevSrc || "";
}

/**
 * Compute an honest WYSIWYG stage snapshot at targetIdx without mutating `story`.
 * Returns a state object directly consumable by `preview_renderer.js`, plus `sources` provenance.
 */
export function computeStageSnapshotAt(story, targetIdx, { inheritPrevious = true } = {}) {
  const script = Array.isArray(story?.script) ? story.script : [];
  const safeIdx = script.length > 0 ? Math.max(0, Math.min(script.length - 1, Number(targetIdx) || 0)) : 0;
  const outline = buildScriptOutline(story);
  const labelToSec = new Map();
  for (const sec of outline) {
    if (sec.label) labelToSec.set(sec.label, sec);
  }
  const targetSec = findSectionForIndex(outline, safeIdx);

  // Build ordered list of section indices to replay cleanly
  let sectionsToReplay = [];
  if (!inheritPrevious || !targetSec) {
    sectionsToReplay = targetSec ? [targetSec] : [];
  } else {
    // Attempt shortest path from entry section to targetSec following control-flow edges
    const entrySec = outline.find((s) => s.isEntry) || outline[0];
    const secIdxMap = new Map();
    outline.forEach((s, i) => secIdxMap.set(s.id, i));

    const parent = new Map();
    const visited = new Set([entrySec.id]);
    const queue = [entrySec];
    let found = entrySec.id === targetSec.id;

    while (queue.length > 0 && !found) {
      const cur = queue.shift();
      const ci = secIdxMap.get(cur.id);
      const nexts = [];
      for (const t of cur.outgoingTargets) {
        const dest = labelToSec.get(t.label);
        if (dest) nexts.push(dest);
      }
      // Allow fallthrough if last node in section is not jump/end/choice/if
      const lastNode = script[cur.endIndex];
      if (ci + 1 < outline.length && lastNode && !["jump", "end"].includes(lastNode.type)) {
        nexts.push(outline[ci + 1]);
      }
      for (const nx of nexts) {
        if (!visited.has(nx.id)) {
          visited.add(nx.id);
          parent.set(nx.id, cur);
          if (nx.id === targetSec.id) {
            found = true;
            break;
          }
          queue.push(nx);
        }
      }
    }

    if (found) {
      const chain = [];
      let ptr = targetSec;
      while (ptr) {
        chain.push(ptr);
        ptr = parent.get(ptr.id) || null;
      }
      sectionsToReplay = chain.reverse();
    } else {
      // Unreachable section: fall back to replaying preceding sections linearly up to targetSec
      const ti = secIdxMap.get(targetSec.id) ?? 0;
      sectionsToReplay = outline.slice(0, ti + 1);
    }
  }

  const variables = {
    local: deepClone(story?.variables && typeof story.variables === "object" ? story.variables : {}),
    global: {},
  };

  let currentScene = {
    source: "original",
    src: "",
    isCg: false,
    diff: "",
    fit: "cover",
    color: "#141116",
    transition: null,
  };
  let currentCharacterStates = {};
  let currentDialogue = null;
  let currentChoices = null;
  let endingInfo = null;
  let bgmState = { state: "stopped", source: "original", src: "", volume: 65, loop: true };
  let seState = { lastSrc: "", source: "original", volume: 85, history: [] };
  let voiceState = { state: "stopped", source: "original", character: "", src: "" };

  const sources = {
    background: null,
    characters: {},
    bgm: null,
    dialogue: null,
    chapter: null,
  };

  const applyRange = (fromIdx, toIdx, secLabel) => {
    for (let i = fromIdx; i <= toIdx; i++) {
      const node = script[i];
      if (!node || typeof node !== "object") continue;
      const isTarget = i === safeIdx;
      const t = node.type;

      if (t === "set" && typeof node.var === "string" && node.var) {
        const scope = node.scope || "local";
        const op = node.op || "=";
        const rhs = typeof node.valueVar === "string" && node.valueVar
          ? _getVarValue(variables, node.valueVar, node.valueScope || scope)
          : node.value;
        _applySetVar(variables, node.var, rhs, scope, op);
        if (node.var === "chapter") {
          sources.chapter = { nodeIndex: i, label: secLabel, summary: summarizeNodeShort(node), value: variables.local.chapter };
        }
      } else if (t === "background") {
        currentScene = {
          source: node.source || "original",
          src: node.src || "",
          isCg: Boolean(node.isCg),
          diff: node.diff || "",
          fit: node.fit || "cover",
          color: node.color || "#141116",
          transition: null,
        };
        sources.background = {
          nodeIndex: i,
          label: secLabel,
          summary: summarizeNodeShort(node),
          src: currentScene.src || currentScene.color,
          isCg: currentScene.isCg,
        };
      } else if (t === "transition") {
        if (node.src) {
          currentScene = {
            ...currentScene,
            source: node.source || "original",
            src: node.src,
            isCg: Boolean(node.isCg),
            diff: node.diff || "",
          };
          sources.background = {
            nodeIndex: i,
            label: secLabel,
            summary: summarizeNodeShort(node),
            src: currentScene.src,
            isCg: currentScene.isCg,
          };
        }
        if (isTarget) {
          currentScene.transition = {
            effect: node.effect || "fade_in",
            duration: Number(node.duration || 400),
            easing: node.easing || "easeInOut",
          };
        }
      } else if (t === "character") {
        const action = node.action || "show";
        if (action === "clearAll") {
          currentCharacterStates = {};
          sources.characters = {};
        } else {
          const cid = node.charId || "";
          if (cid) {
            if (action === "hide") {
              delete currentCharacterStates[cid];
              delete sources.characters[cid];
            } else {
              const meta = story?.characters?.[cid] || {};
              const prev = currentCharacterStates[cid] || {};
              const effDress = node.dress || prev.dress || meta.stand?.defaultDress || meta.defaultDress || "default";
              const effExpr = node.expression || prev.expression || meta.defaultExpression || "normal";
              const effSource = node.source || meta.source || (node.src ? "custom" : "original");
              const effSrc = effSource === "custom"
                ? _resolveCustomCharSrc(meta, effDress, effExpr, node.src || node.image || "", prev.src || "")
                : (node.src || prev.src || "");
              const defScale = clampScale(meta.defaultScale, 1);
              const hasExplicitScale = node.scale !== undefined && node.scale !== null && Number(node.scale) > 0;
              const effScale = hasExplicitScale
                ? clampScale(node.scale, defScale)
                : (prev.hasExplicitScale ? clampScale(prev.scale, defScale) : defScale);
              currentCharacterStates[cid] = {
                charId: cid,
                name: meta.name || prev.name || cid,
                pos: node.pos || prev.pos || meta.defaultPos || "center",
                dress: effDress,
                expression: effExpr,
                scale: effScale,
                hasExplicitScale: hasExplicitScale || Boolean(prev.hasExplicitScale),
                opacity: node.opacity !== undefined ? Number(node.opacity) : (prev.opacity ?? 255),
                z: node.z !== undefined ? Number(node.z) : (prev.z ?? meta.defaultZ ?? 20),
                source: effSource,
                src: effSrc,
              };
              sources.characters[cid] = {
                nodeIndex: i,
                label: secLabel,
                summary: summarizeNodeShort(node),
                name: currentCharacterStates[cid].name,
                dress: currentCharacterStates[cid].dress,
                expression: currentCharacterStates[cid].expression,
                pos: currentCharacterStates[cid].pos,
              };
            }
          }
        }
      } else if (t === "expression") {
        const cid = node.charId || "";
        if (cid) {
          const meta = story?.characters?.[cid] || {};
          const prev = currentCharacterStates[cid] || {
            charId: cid,
            name: meta.name || cid,
            pos: meta.defaultPos || "center",
            dress: meta.stand?.defaultDress || meta.defaultDress || "default",
            scale: clampScale(meta.defaultScale, 1),
            hasExplicitScale: false,
            opacity: 255,
            z: meta.defaultZ ?? 20,
            source: meta.source || "original",
            src: "",
          };
          const effDress = node.dress || prev.dress;
          const effExpr = node.expression || prev.expression || "normal";
          const effSource = node.source || prev.source || meta.source || "original";
          const effSrc = effSource === "custom"
            ? _resolveCustomCharSrc(meta, effDress, effExpr, node.src || node.image || "", prev.src || "")
            : (node.src || prev.src || "");
          currentCharacterStates[cid] = {
            ...prev,
            dress: effDress,
            expression: effExpr,
            source: effSource,
            src: effSrc,
          };
          sources.characters[cid] = {
            nodeIndex: i,
            label: secLabel,
            summary: summarizeNodeShort(node),
            name: currentCharacterStates[cid].name,
            dress: currentCharacterStates[cid].dress,
            expression: currentCharacterStates[cid].expression,
            pos: currentCharacterStates[cid].pos,
          };
        }
      } else if (t === "audio") {
        const act = node.action || "play";
        if (act === "play") {
          bgmState = {
            state: "playing",
            source: node.source || "original",
            src: node.src || "",
            volume: node.volume !== undefined ? Number(node.volume) : bgmState.volume,
            loop: node.loop !== false,
          };
          sources.bgm = { nodeIndex: i, label: secLabel, summary: summarizeNodeShort(node), src: bgmState.src };
        } else if (act === "stop") {
          bgmState = { ...bgmState, state: "stopped" };
          sources.bgm = { nodeIndex: i, label: secLabel, summary: "停止 BGM", src: "" };
        } else if (act === "pause") {
          bgmState = { ...bgmState, state: "paused" };
        } else if (act === "resume") {
          bgmState = { ...bgmState, state: "playing" };
        } else if (act === "volume" && node.volume !== undefined) {
          bgmState = { ...bgmState, volume: Number(node.volume) };
        }
      } else if (t === "sound") {
        if ((node.action || "play") === "play") {
          seState = {
            lastSrc: node.src || "",
            source: node.source || "original",
            volume: node.volume !== undefined ? Number(node.volume) : 85,
            history: [node.src || "", ...seState.history].slice(0, 8),
          };
        }
      } else if (t === "voice") {
        if ((node.action || "play") === "play") {
          voiceState = {
            state: "playing",
            source: node.source || "original",
            character: node.character || "",
            src: node.src || "",
          };
        }
      } else if (t === "say") {
        const meta = node.charId ? story?.characters?.[node.charId] : null;
        currentDialogue = {
          mode: "say",
          charId: node.charId || "",
          speaker: node.speaker || meta?.name || node.charId || "",
          text: typeof node.text === "string" ? node.text : "",
          voice: node.voice || "",
          voiceSource: node.voiceSource || "original",
        };
        currentChoices = null;
        endingInfo = null;
        sources.dialogue = { nodeIndex: i, label: secLabel, summary: summarizeNodeShort(node) };
        if (node.voice) {
          voiceState = { state: "playing", source: node.voiceSource || "original", character: node.charId || "", src: node.voice };
        }
      } else if (t === "narrate") {
        currentDialogue = {
          mode: "narrate",
          charId: "",
          speaker: "",
          text: typeof node.text === "string" ? node.text : "",
          voice: "",
          voiceSource: "original",
        };
        currentChoices = null;
        endingInfo = null;
        sources.dialogue = { nodeIndex: i, label: secLabel, summary: summarizeNodeShort(node) };
      } else if (t === "choice" && isTarget) {
        const opts = Array.isArray(node.options) ? node.options.map((o) => ({
          text: typeof o?.text === "string" ? o.text : "",
          lockedText: typeof o?.lockedText === "string" ? o.lockedText : "",
          enabled: !o?.disabled,
          locked: Boolean(o?.disabled || o?.condition || o?.lockCondition),
          target: typeof o?.target === "string" ? o.target : "",
        })) : [];
        currentChoices = {
          prompt: typeof node.prompt === "string" ? node.prompt : "",
          options: opts,
          defaultIndex: Number.isFinite(Number(node.defaultIndex)) ? Number(node.defaultIndex) : 0,
          allowCancel: Boolean(node.allowCancel),
        };
        endingInfo = null;
      } else if (t === "end" && isTarget) {
        endingInfo = {
          endingId: node.endingId || "default",
          title: node.title || "",
        };
        currentChoices = null;
      }
    }
  };

  for (const sec of sectionsToReplay) {
    const endI = sec.id === targetSec?.id ? safeIdx : sec.endIndex;
    applyRange(sec.startIndex, endI, sec.label || sec.title);
  }

  return {
    storyId: story?.id || "",
    stepCount: safeIdx,
    currentNodeIndex: safeIdx,
    currentNode: script[safeIdx] || null,
    currentSection: targetSec,
    executionStatus: endingInfo ? "ended" : "waiting",
    localVars: variables.local,
    globalVars: variables.global,
    variables,
    currentScene,
    currentCharacterStates,
    currentDialogue,
    currentChoices,
    endingInfo,
    bgmState,
    seState,
    voiceState,
    inheritPrevious,
    sources,
  };
}

/**
 * Macro narrative analysis: section topology, variable read/write map, branch index, and ending reachability.
 */
export function analyzeNarrative(story) {
  const script = Array.isArray(story?.script) ? story.script : [];
  const sections = buildScriptOutline(story);
  const labelToSec = new Map();
  sections.forEach((s) => {
    if (s.label) labelToSec.set(s.label, s);
  });

  const sectionEdges = [];
  const edgeSeen = new Set();
  const pushEdge = (fromSecId, toSecId, kind, label = "") => {
    const key = `${fromSecId}->${toSecId}:${kind}:${label}`;
    if (edgeSeen.has(key)) return;
    edgeSeen.add(key);
    sectionEdges.push({ id: key, from: fromSecId, to: toSecId, kind, label });
  };

  const adj = new Map();
  sections.forEach((s) => adj.set(s.id, []));

  sections.forEach((sec, si) => {
    for (const t of sec.outgoingTargets) {
      const dst = labelToSec.get(t.label);
      if (dst) {
        pushEdge(sec.id, dst.id, t.kind, t.detail || t.label);
        adj.get(sec.id).push(dst.id);
      }
    }
    const lastNode = script[sec.endIndex];
    if (si + 1 < sections.length && lastNode && !["jump", "end"].includes(lastNode.type)) {
      const nextSec = sections[si + 1];
      pushEdge(sec.id, nextSec.id, "flow", "");
      adj.get(sec.id).push(nextSec.id);
    }
  });

  // Reachability BFS from entry section
  const entrySec = sections.find((s) => s.isEntry) || sections[0];
  const reachable = new Set();
  if (entrySec) {
    const q = [entrySec.id];
    reachable.add(entrySec.id);
    while (q.length > 0) {
      const curId = q.shift();
      for (const nx of adj.get(curId) || []) {
        if (!reachable.has(nx)) {
          reachable.add(nx);
          q.push(nx);
        }
      }
    }
  }
  sections.forEach((s) => {
    s.reachable = reachable.has(s.id);
  });

  // Variables tracking
  const varMap = new Map();
  const ensureVar = (name, scope = "local") => {
    const key = `${scope}:${name}`;
    if (!varMap.has(key)) {
      const defined = scope === "local" && story?.variables && Object.prototype.hasOwnProperty.call(story.variables, name);
      varMap.set(key, {
        key,
        name,
        scope,
        defined,
        initialValue: defined ? story.variables[name] : undefined,
        writers: [],
        readers: [],
        refCount: 0,
      });
    }
    return varMap.get(key);
  };

  if (story?.variables && typeof story.variables === "object") {
    for (const [k, v] of Object.entries(story.variables)) {
      const rec = ensureVar(k, "local");
      rec.defined = true;
      rec.initialValue = v;
    }
  }

  const branches = [];
  const endings = [];

  script.forEach((node, idx) => {
    if (!node || typeof node !== "object") return;
    const sec = findSectionForIndex(sections, idx);

    if (node.type === "set" && typeof node.var === "string" && node.var.trim()) {
      const rec = ensureVar(node.var.trim(), node.scope || "local");
      rec.writers.push(idx);
      rec.refCount += 1;
      if (typeof node.valueVar === "string" && node.valueVar.trim()) {
        const rr = ensureVar(node.valueVar.trim(), node.valueScope || node.scope || "local");
        rr.readers.push(idx);
        rr.refCount += 1;
      }
    } else if (node.type === "choice") {
      const opts = Array.isArray(node.options) ? node.options : [];
      branches.push({
        nodeIndex: idx,
        nodeId: node.id || `#${idx}`,
        sectionLabel: sec?.label || sec?.title || "",
        type: "choice",
        summary: node.prompt || "分支选择",
        options: opts.map((o) => ({ text: o?.text || "", target: o?.target || "", hasCond: Boolean(o?.condition || o?.lockCondition) })),
      });
      for (const o of opts) {
        if (!o || typeof o !== "object") continue;
        const cv = [];
        collectConditionVars(o.condition, cv);
        collectConditionVars(o.lockCondition, cv);
        cv.forEach((v) => {
          const rec = ensureVar(v.name, v.scope);
          rec.readers.push(idx);
          rec.refCount += 1;
        });
        if (Array.isArray(o.set)) {
          o.set.forEach((m) => {
            if (m && typeof m.var === "string" && m.var.trim()) {
              const rec = ensureVar(m.var.trim(), m.scope || "local");
              rec.writers.push(idx);
              rec.refCount += 1;
            }
          });
        }
      }
    } else if (node.type === "if") {
      const brs = Array.isArray(node.branches) ? node.branches : [];
      branches.push({
        nodeIndex: idx,
        nodeId: node.id || `#${idx}`,
        sectionLabel: sec?.label || sec?.title || "",
        type: "if",
        summary: brs.length > 0 ? `条件判断 (${brs.length} + 默认)` : "单条件判断",
        options: [
          ...brs.map((b, bi) => ({ text: `分支 ${bi + 1}`, target: b?.target || "", hasCond: true })),
          ...(node.defaultTarget || node.elseTarget ? [{ text: "默认", target: node.defaultTarget || node.elseTarget, hasCond: false }] : []),
        ],
      });
      const cv = [];
      brs.forEach((b) => collectConditionVars(b?.condition || b, cv));
      collectConditionVars(node.condition || node, cv);
      cv.forEach((v) => {
        const rec = ensureVar(v.name, v.scope);
        rec.readers.push(idx);
        rec.refCount += 1;
      });
    } else if (node.type === "end") {
      const secVars = [];
      // Collect variables written in the same section
      if (sec) {
        for (let k = sec.startIndex; k <= sec.endIndex; k++) {
          const sn = script[k];
          if (sn?.type === "set" && sn.var) secVars.push(`${sn.var}=${JSON.stringify(sn.value)}`);
        }
      }
      endings.push({
        nodeIndex: idx,
        nodeId: node.id || `#${idx}`,
        endingId: node.endingId || "default",
        title: node.title || node.endingId || "结局",
        sectionId: sec?.id || "",
        sectionLabel: sec?.label || sec?.title || "",
        reachable: sec ? reachable.has(sec.id) : false,
        inEdges: sec ? sectionEdges.filter((e) => e.to === sec.id).map((e) => e.from) : [],
        setSummary: secVars,
      });
    }
  });

  return {
    sections,
    sectionEdges,
    variables: Array.from(varMap.values()),
    branches,
    endings,
    stats: {
      sectionCount: sections.length,
      reachableCount: sections.filter((s) => s.reachable).length,
      nodeCount: script.length,
      branchCount: branches.length,
      endingCount: endings.length,
      variableCount: varMap.size,
      totalWords: sections.reduce((sum, s) => sum + s.wordCount, 0),
    },
  };
}

/**
 * Scan story.script and story.characters to produce usage counts for Asset Browser badges.
 */
export function computeAssetUsageMap(story) {
  const usage = new Map();
  const addUse = (rawKey, nodeIndex, field) => {
    const key = normalizePath(rawKey);
    if (!key) return;
    if (!usage.has(key)) usage.set(key, { count: 0, nodeIndices: [], fields: [] });
    const rec = usage.get(key);
    rec.count += 1;
    if (nodeIndex !== null && !rec.nodeIndices.includes(nodeIndex)) rec.nodeIndices.push(nodeIndex);
    if (field && !rec.fields.includes(field)) rec.fields.push(field);
  };

  if (story?.characters && typeof story.characters === "object") {
    for (const [cid, meta] of Object.entries(story.characters)) {
      addUse(`char:${cid}`, null, "characters");
      if (meta?.stand?.layoutFile) addUse(meta.stand.layoutFile, null, `characters.${cid}.stand`);
      if (meta?.stand?.infoFile) addUse(meta.stand.infoFile, null, `characters.${cid}.stand`);
    }
  }

  const script = Array.isArray(story?.script) ? story.script : [];
  script.forEach((node, idx) => {
    if (!node || typeof node !== "object") return;
    if (["background", "audio", "sound", "voice", "transition"].includes(node.type) && node.src) {
      addUse(node.src, idx, `${node.type}.src`);
    }
    if (node.type === "say" && node.voice) {
      addUse(node.voice, idx, "say.voice");
    }
    if (node.type === "character" && node.src) {
      addUse(node.src, idx, "character.src");
    }
    if ((node.type === "character" || node.type === "expression" || node.type === "say") && node.charId) {
      addUse(`char:${node.charId}`, idx, `${node.type}.charId`);
    }
  });

  return usage;
}

/**
 * Lookup helper matching either storagePath or character stand info/layout path.
 */
export function getAssetUsage(usageMap, asset) {
  if (!usageMap || !asset) return { count: 0, nodeIndices: [], fields: [] };
  const p1 = normalizePath(asset.storagePath || asset.relPath || "");
  const pathRec = p1 ? usageMap.get(p1) : null;
  if (asset.assetType === "character_stand" && asset.characterId) {
    const charRec = usageMap.get(`char:${asset.characterId}`) || null;
    if (charRec && pathRec) {
      const mergedNodes = Array.from(new Set([...charRec.nodeIndices, ...pathRec.nodeIndices])).sort((a, b) => a - b);
      const mergedFields = Array.from(new Set([...charRec.fields, ...pathRec.fields]));
      return {
        count: Math.max(charRec.count, pathRec.count),
        nodeIndices: mergedNodes,
        fields: mergedFields,
      };
    }
    return charRec || pathRec || { count: 0, nodeIndices: [], fields: [] };
  }
  return pathRec || { count: 0, nodeIndices: [], fields: [] };
}
