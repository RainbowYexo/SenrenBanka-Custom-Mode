// Zero-DOM StoryEngine.tjs + VariableManager.tjs parity simulator (Stage 5-4)
// Directly unit-testable via `node --test`. Reads unsaved in-memory story objects without mutating them.
import { clonePreviewState, createInitialPreviewState, deepClonePreview } from "./preview_state.js";
import { clampScale } from "../utils.js";

function _resolveCustomCharImg(meta, dress, expr, explicitSrc = "", prevSrc = "") {
  if (explicitSrc) return explicitSrc;
  const d = dress || meta?.defaultDress || "default";
  const e = expr || meta?.defaultExpression || "normal";
  const dresses = meta?.dresses;
  if (dresses && typeof dresses === "object") {
    const byDress = dresses[d];
    if (byDress && typeof byDress === "object") {
      if (byDress[e]) return byDress[e];
      if (byDress.normal) return byDress.normal;
      const first = Object.values(byDress).find((v) => typeof v === "string" && v);
      if (first) return first;
    }
    if (dresses.default && typeof dresses.default === "object") {
      if (dresses.default[e]) return dresses.default[e];
      if (dresses.default.normal) return dresses.default.normal;
    }
  }
  return meta?.image || prevSrc || "";
}

const MAX_REWIND_SNAPSHOTS = 200;
const MAX_TRACE_ENTRIES = 500;
const MAX_VAR_CHANGES = 120;

export function createPreviewEngine({ maxSyncSteps = 200, resolveNodeUid = null } = {}) {
  const listeners = new Set();
  let story = null;
  let script = [];
  let labelIndex = new Map();
  let state = createInitialPreviewState(null);
  let rewindStack = [];
  let pausedFromStatus = "running";
  let skipBpAtCursorOnce = -1;
  let breakpointsSet = new Set();
  let initialGlobals = {};

  function emit(reason = "update") {
    for (const fn of listeners) fn(state, reason);
  }

  function _nodeUidAt(idx) {
    if (typeof resolveNodeUid === "function") {
      const u = resolveNodeUid(idx);
      if (u) return String(u);
    }
    const n = script[idx];
    if (n && typeof n.id === "string" && n.id.trim()) return n.id.trim();
    return `idx_${idx}`;
  }

  function _nodeDisplayId(idx) {
    const n = script[idx];
    if (n && typeof n.id === "string" && n.id.trim()) return n.id.trim();
    return `#${idx}`;
  }

  function _isBreakpoint(idx) {
    if (idx < 0 || idx >= script.length) return false;
    const uid = _nodeUidAt(idx);
    const n = script[idx];
    if (breakpointsSet.has(idx) || breakpointsSet.has(String(idx)) || breakpointsSet.has(uid)) return true;
    if (n?.id && breakpointsSet.has(n.id)) return true;
    return false;
  }

  function _pushRewindSnapshot() {
    rewindStack.push(clonePreviewState(state));
    if (rewindStack.length > MAX_REWIND_SNAPSHOTS) rewindStack.shift();
  }

  function _recordError(nodeIdx, field, code, message) {
    const node = script[nodeIdx];
    const err = {
      step: state.stepCount,
      nodeIndex: nodeIdx,
      nodeId: _nodeDisplayId(nodeIdx),
      nodeType: node?.type || "",
      field: field || "",
      code: code || "RUNTIME_ERROR",
      message: String(message || ""),
    };
    state.errors.push(err);
    return err;
  }

  function _recordTrace(nodeIdx, node, result, t0, target = "", errMsg = "") {
    state.executionTrace.push({
      step: state.stepCount,
      nodeIndex: nodeIdx,
      nodeId: _nodeDisplayId(nodeIdx),
      type: node?.type || "invalid",
      result,
      durationMs: Math.max(0, Math.round((performance.now?.() ?? Date.now()) - t0)),
      target,
      error: errMsg,
    });
    if (state.executionTrace.length > MAX_TRACE_ENTRIES) state.executionTrace.shift();
  }

  function _getVar(name, scope = "local") {
    const bag = scope === "global" ? state.variables.global : state.variables.local;
    return Object.prototype.hasOwnProperty.call(bag, name) ? bag[name] : undefined;
  }

  function _setVar(name, value, scope = "local", op = "=", nodeIdx = state.currentNodeIndex) {
    const bag = scope === "global" ? state.variables.global : state.variables.local;
    const before = bag[name];
    let after;
    if (op === "=") {
      after = value;
    } else if (op === "+=") {
      const cur = before === undefined ? 0 : before;
      after = cur + value;
    } else if (op === "-=") {
      const cur = before === undefined ? 0 : before;
      after = cur - value;
    } else if (op === "*=") {
      const cur = before === undefined ? 0 : before;
      after = cur * value;
    } else if (op === "/=") {
      if (Number(value) === 0) {
        const err = new Error(`变量 '${name}' 除零错误`);
        err.field = "value";
        err.code = "DIV_BY_ZERO";
        throw err;
      }
      const cur = before === undefined ? 0 : before;
      after = cur / value;
    } else if (op === "toggle") {
      after = !before;
    } else {
      const err = new Error(`不支持的赋值运算符: ${op}`);
      err.field = "op";
      err.code = "INVALID_SET_OP";
      throw err;
    }
    bag[name] = after;
    state.variableChanges.unshift({
      step: state.stepCount,
      nodeIndex: nodeIdx,
      scope,
      var: name,
      op,
      before,
      after,
    });
    if (state.variableChanges.length > MAX_VAR_CHANGES) state.variableChanges.pop();
    return after;
  }

  // Exact VariableManager.tjs evalCondition parity
  function evalCondition(cond) {
    if (!cond || typeof cond !== "object") return true;
    if (Array.isArray(cond.all)) {
      return cond.all.every((sub) => evalCondition(sub));
    }
    if (Array.isArray(cond.any)) {
      return cond.any.some((sub) => evalCondition(sub));
    }
    if (cond.not && typeof cond.not === "object") {
      return !evalCondition(cond.not);
    }
    const vname = cond.var;
    if (typeof vname !== "string" || vname === "") return true;
    const scope = typeof cond.scope === "string" ? cond.scope : "local";
    const op = typeof cond.op === "string" ? cond.op : "==";
    const bag = scope === "global" ? state.variables.global : state.variables.local;
    const lhs = _getVar(vname, scope);

    if (op === "exists") return Object.prototype.hasOwnProperty.call(bag, vname);
    if (op === "truthy") return Boolean(lhs);
    if (op === "falsy") return !lhs;

    let rhs = cond.value;
    if (typeof cond.valueVar === "string" && cond.valueVar !== "") {
      rhs = _getVar(cond.valueVar, typeof cond.valueScope === "string" ? cond.valueScope : scope);
    }

    if (op === "==") return lhs == rhs; // eslint-disable-line eqeqeq
    if (op === "!=") return lhs != rhs; // eslint-disable-line eqeqeq
    if (op === ">") return lhs > rhs;
    if (op === ">=") return lhs >= rhs;
    if (op === "<") return lhs < rhs;
    if (op === "<=") return lhs <= rhs;
    if (op === "contains") {
      return typeof lhs === "string" && typeof rhs === "string" && lhs.includes(rhs);
    }
    return false;
  }

  function _jumpToLabel(labelName, srcIdx, field) {
    if (!labelIndex.has(labelName)) {
      _recordError(srcIdx, field, "MISSING_TARGET_LABEL", `目标标签不存在: '${labelName}'`);
      return false;
    }
    state.currentNodeIndex = labelIndex.get(labelName);
    return true;
  }

  function _syncCurrentMeta() {
    const idx = state.currentNodeIndex;
    state.currentNode = idx >= 0 && idx < script.length ? script[idx] : null;
    state.currentNodeId = idx >= 0 && idx < script.length ? _nodeDisplayId(idx) : "";
  }

  function _executeNode(idx, node) {
    const t = node.type;
    switch (t) {
      case "label":
        return { res: "continue", target: "" };

      case "set": {
        if (typeof node.var !== "string" || !node.var) {
          const e = new Error("set 指令缺少 var 变量名");
          e.field = "var";
          e.code = "MISSING_VAR";
          throw e;
        }
        const scope = typeof node.scope === "string" ? node.scope : "local";
        const op = typeof node.op === "string" ? node.op : "=";
        let rhs = node.value;
        if (typeof node.valueVar === "string" && node.valueVar !== "") {
          rhs = _getVar(node.valueVar, typeof node.valueScope === "string" ? node.valueScope : scope);
        }
        _setVar(node.var, rhs, scope, op, idx);
        return { res: "continue", target: "" };
      }

      case "if": {
        if (Array.isArray(node.branches)) {
          for (let bi = 0; bi < node.branches.length; bi++) {
            const br = node.branches[bi];
            if (!br || typeof br !== "object") continue;
            const condObj = br.condition && typeof br.condition === "object" ? br.condition : br;
            if (evalCondition(condObj)) {
              const bt = br.target || "";
              if (bt) {
                return _jumpToLabel(bt, idx, `branches[${bi}].target`)
                  ? { res: "jumped", target: bt }
                  : { res: "error_skip", target: bt, err: `缺少标签 '${bt}'` };
              }
              return { res: "continue", target: "" };
            }
          }
          const defT = node.defaultTarget || node.elseTarget || "";
          if (defT) {
            return _jumpToLabel(defT, idx, "defaultTarget")
              ? { res: "jumped", target: defT }
              : { res: "error_skip", target: defT, err: `缺少标签 '${defT}'` };
          }
          return { res: "continue", target: "" };
        }
        const c = node.condition && typeof node.condition === "object" ? node.condition : node;
        const ok = evalCondition(c);
        const tgt = ok ? (node.thenTarget || "") : (node.elseTarget || node.defaultTarget || "");
        if (tgt) {
          return _jumpToLabel(tgt, idx, ok ? "thenTarget" : "elseTarget")
            ? { res: "jumped", target: tgt }
            : { res: "error_skip", target: tgt, err: `缺少标签 '${tgt}'` };
        }
        return { res: "continue", target: "" };
      }

      case "jump": {
        if (typeof node.target !== "string" || !node.target) {
          const e = new Error("jump 指令缺少 target");
          e.field = "target";
          e.code = "MISSING_TARGET";
          throw e;
        }
        return _jumpToLabel(node.target, idx, "target")
          ? { res: "jumped", target: node.target }
          : { res: "error_skip", target: node.target, err: `缺少标签 '${node.target}'` };
      }

      case "choice": {
        if (!Array.isArray(node.options)) {
          const e = new Error("choice 指令缺少 options 数组");
          e.field = "options";
          e.code = "EMPTY_CHOICE";
          throw e;
        }
        const visible = [];
        for (const opt of node.options) {
          if (!opt || typeof opt !== "object") continue;
          let locked = false;
          const showWhenLocked = Boolean(opt.showWhenLocked);
          if (opt.condition && typeof opt.condition === "object") {
            if (!evalCondition(opt.condition)) {
              if (showWhenLocked) locked = true;
              else continue;
            }
          }
          if (opt.lockCondition && typeof opt.lockCondition === "object") {
            if (evalCondition(opt.lockCondition)) locked = true;
          }
          if (opt.disabled) locked = true;
          visible.push({
            text: typeof opt.text === "string" ? opt.text : "",
            lockedText: typeof opt.lockedText === "string" ? opt.lockedText : "",
            enabled: !locked,
            locked,
            target: typeof opt.target === "string" ? opt.target : "",
            set: Array.isArray(opt.set) ? deepClonePreview(opt.set) : null,
          });
        }
        if (visible.length === 0) {
          return { res: "continue", target: "" };
        }
        let defIdx = node.defaultIndex !== undefined ? Number(node.defaultIndex) : 0;
        if (defIdx < 0 || defIdx >= visible.length || !visible[defIdx].enabled) {
          defIdx = visible.findIndex((o) => o.enabled);
        }
        state.currentChoices = {
          prompt: typeof node.prompt === "string" ? node.prompt : "",
          options: visible,
          defaultIndex: defIdx,
          allowCancel: Boolean(node.allowCancel),
          cancelTarget: typeof node.cancelTarget === "string" ? node.cancelTarget : "",
        };
        return { res: "wait", target: "" };
      }

      case "end": {
        state.endingInfo = {
          endingId: typeof node.endingId === "string" ? node.endingId : "default",
          title: typeof node.title === "string" ? node.title : "",
        };
        return { res: "ended", target: "" };
      }

      case "background": {
        state.currentScene = {
          source: node.source || "original",
          src: node.src || "",
          isCg: Boolean(node.isCg),
          diff: node.diff || "",
          fit: node.fit || "cover",
          color: node.color || "#141116",
          transition: null,
        };
        return { res: "continue", target: "" };
      }

      case "transition": {
        if (node.src) {
          state.currentScene = {
            ...state.currentScene,
            source: node.source || "original",
            src: node.src,
            isCg: Boolean(node.isCg),
            diff: node.diff || "",
          };
        }
        state.currentScene.transition = {
          effect: node.effect || "fade_in",
          duration: Number(node.duration || 400),
          easing: node.easing || "easeInOut",
          at: Date.now(),
        };
        return { res: "continue", target: "" };
      }

      case "character": {
        const action = node.action || "show";
        if (action === "clearAll") {
          state.currentCharacterStates = {};
          return { res: "continue", target: "" };
        }
        const cid = node.charId || node.id || "";
        if (!cid) {
          const e = new Error("character 指令缺少 charId");
          e.field = "charId";
          e.code = "MISSING_CHAR_ID";
          throw e;
        }
        if (action === "hide") {
          delete state.currentCharacterStates[cid];
          return { res: "continue", target: "" };
        }
        const meta = story?.characters?.[cid] || {};
        const prev = state.currentCharacterStates[cid] || {};
        const effDress = node.dress || prev.dress || meta.stand?.defaultDress || meta.defaultDress || "default";
        const effExpr = node.expression || prev.expression || meta.defaultExpression || "normal";
        const effSource = node.source || meta.source || (node.src ? "custom" : "original");
        const effSrc = effSource === "custom"
          ? _resolveCustomCharImg(meta, effDress, effExpr, node.src || node.image || "", prev.src || "")
          : (node.src || prev.src || "");
        const defScale = clampScale(meta.defaultScale, 1);
        const hasExplicitScale = node.scale !== undefined && node.scale !== null && Number(node.scale) > 0;
        const effScale = hasExplicitScale
          ? clampScale(node.scale, defScale)
          : (prev.hasExplicitScale ? clampScale(prev.scale, defScale) : defScale);
        state.currentCharacterStates[cid] = {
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
        return { res: "continue", target: "" };
      }

      case "expression": {
        const cid = node.charId || node.id || "";
        if (!cid) {
          const e = new Error("expression 指令缺少 charId");
          e.field = "charId";
          e.code = "MISSING_CHAR_ID";
          throw e;
        }
        const meta = story?.characters?.[cid] || {};
        const prev = state.currentCharacterStates[cid] || {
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
          ? _resolveCustomCharImg(meta, effDress, effExpr, node.src || node.image || "", prev.src || "")
          : (node.src || prev.src || "");
        state.currentCharacterStates[cid] = {
          ...prev,
          dress: effDress,
          expression: effExpr,
          source: effSource,
          src: effSrc,
        };
        return { res: "continue", target: "" };
      }

      case "say": {
        const meta = node.charId ? story?.characters?.[node.charId] : null;
        const entry = {
          mode: "say",
          charId: node.charId || "",
          speaker: node.speaker || meta?.name || node.charId || "",
          text: typeof node.text === "string" ? node.text : "",
          voice: node.voice || "",
          voiceSource: node.voiceSource || "original",
          speed: node.speed ?? 28,
        };
        state.currentDialogue = entry;
        state.dialogueHistory.push(entry);
        if (entry.voice) {
          state.voiceState = {
            state: "playing",
            source: entry.voiceSource,
            character: entry.charId,
            src: entry.voice,
          };
        }
        return { res: "wait", target: "" };
      }

      case "narrate": {
        const entry = {
          mode: "narrate",
          charId: "",
          speaker: "",
          text: typeof node.text === "string" ? node.text : "",
          voice: "",
          voiceSource: "original",
          speed: node.speed ?? 28,
        };
        state.currentDialogue = entry;
        state.dialogueHistory.push(entry);
        return { res: "wait", target: "" };
      }

      case "audio": {
        const act = node.action || "play";
        if (act === "play") {
          state.bgmState = {
            state: "playing",
            source: node.source || "original",
            src: node.src || "",
            volume: node.volume !== undefined ? Number(node.volume) : state.bgmState.volume,
            loop: node.loop !== false,
          };
        } else if (act === "stop") {
          state.bgmState = { ...state.bgmState, state: "stopped" };
        } else if (act === "pause") {
          state.bgmState = { ...state.bgmState, state: "paused" };
        } else if (act === "resume") {
          state.bgmState = { ...state.bgmState, state: "playing" };
        } else if (act === "volume" && node.volume !== undefined) {
          state.bgmState = { ...state.bgmState, volume: Number(node.volume) };
        }
        return { res: "continue", target: "" };
      }

      case "sound": {
        const act = node.action || "play";
        if (act === "play") {
          state.seState = {
            lastSrc: node.src || "",
            source: node.source || "original",
            volume: node.volume !== undefined ? Number(node.volume) : 85,
            history: [node.src || "", ...state.seState.history].slice(0, 12),
          };
        } else if (act === "stop" || act === "stopAll") {
          state.seState = { ...state.seState, lastSrc: "" };
        }
        return { res: "continue", target: "" };
      }

      case "voice": {
        const act = node.action || "play";
        if (act === "play") {
          state.voiceState = {
            state: "playing",
            source: node.source || "original",
            character: node.character || "",
            src: node.src || "",
          };
        } else {
          state.voiceState = { ...state.voiceState, state: act === "skip" ? "skipped" : "stopped" };
        }
        return { res: "continue", target: "" };
      }

      case "wait": {
        if (node.mode === "click" || node.mode === "dialogue") {
          return { res: "wait", target: "" };
        }
        return { res: "continue", target: "" };
      }

      default: {
        const e = new Error(`未知指令类型: '${t}'`);
        e.field = "type";
        e.code = "UNKNOWN_COMMAND";
        throw e;
      }
    }
  }

  function _stepInternal() {
    if (state.executionStatus === "ended" || state.executionStatus === "idle") {
      return state.executionStatus;
    }
    const idx = state.currentNodeIndex;
    if (idx < 0 || idx >= script.length) {
      state.endingInfo = { endingId: "eof", title: "剧本结束 (EOF)" };
      state.executionStatus = "ended";
      _syncCurrentMeta();
      return "ended";
    }

    const node = script[idx];
    if (!node || typeof node !== "object" || typeof node.type !== "string") {
      _pushRewindSnapshot();
      state.stepCount += 1;
      const err = _recordError(idx, "type", "INVALID_NODE", `节点 #${idx} 结构无效`);
      _recordTrace(idx, node, "error_skip", performance.now?.() ?? Date.now(), "", err.message);
      state.currentNodeIndex += 1;
      _syncCurrentMeta();
      return "error_skip";
    }

    _pushRewindSnapshot();
    state.stepCount += 1;
    const t0 = performance.now?.() ?? Date.now();
    _syncCurrentMeta();

    let outcome;
    try {
      outcome = _executeNode(idx, node);
    } catch (e) {
      const rec = _recordError(idx, e.field || "", e.code || "RUNTIME_ERROR", e.message);
      _recordTrace(idx, node, "error_skip", t0, "", rec.message);
      state.currentNodeIndex += 1;
      _syncCurrentMeta();
      return "error_skip";
    }

    _recordTrace(idx, node, outcome.res, t0, outcome.target || "", outcome.err || "");
    if (outcome.res === "continue" || outcome.res === "error_skip") {
      state.currentNodeIndex += 1;
      _syncCurrentMeta();
    } else if (outcome.res === "wait") {
      state.executionStatus = "waiting";
    } else if (outcome.res === "ended") {
      state.executionStatus = "ended";
    } else if (outcome.res === "jumped") {
      _syncCurrentMeta();
    }
    return outcome.res;
  }

  return {
    get state() { return state; },
    subscribe(fn) {
      listeners.add(fn);
      return () => listeners.delete(fn);
    },

    loadStory(storyData, globalVars = {}, breakpoints = []) {
      story = deepClonePreview(storyData);
      script = Array.isArray(story?.script) ? story.script : [];
      initialGlobals = deepClonePreview(globalVars || {});
      labelIndex = new Map();
      script.forEach((n, i) => {
        if (!n || typeof n !== "object") return;
        if (n.type === "label" && typeof n.name === "string" && n.name) labelIndex.set(n.name, i);
        if (typeof n.label === "string" && n.label) labelIndex.set(n.label, i);
      });
      breakpointsSet = new Set(Array.isArray(breakpoints) ? breakpoints : []);
      rewindStack = [];
      skipBpAtCursorOnce = -1;
      state = createInitialPreviewState(story, initialGlobals, Array.from(breakpointsSet));
      state.maxSyncSteps = maxSyncSteps;
      _syncCurrentMeta();
      emit("loaded");
    },

    setBreakpoints(bpList) {
      breakpointsSet = new Set(Array.isArray(bpList) ? bpList : []);
      state.breakpoints = Array.from(breakpointsSet);
      emit("breakpoints");
    },

    start(startIndexOrLabel = null) {
      if (!story) return false;
      rewindStack = [];
      skipBpAtCursorOnce = -1;
      state = createInitialPreviewState(story, initialGlobals, Array.from(breakpointsSet));
      state.maxSyncSteps = maxSyncSteps;
      if (typeof startIndexOrLabel === "number" && startIndexOrLabel >= 0 && startIndexOrLabel < script.length) {
        state.currentNodeIndex = startIndexOrLabel;
      } else if (typeof startIndexOrLabel === "string" && labelIndex.has(startIndexOrLabel)) {
        state.currentNodeIndex = labelIndex.get(startIndexOrLabel);
      } else if (story.startLabel && labelIndex.has(story.startLabel)) {
        state.currentNodeIndex = labelIndex.get(story.startLabel);
      } else {
        state.currentNodeIndex = 0;
      }
      _syncCurrentMeta();
      state.executionStatus = "running";
      return this.continueRun();
    },

    startFromNode(idx) {
      return this.start(Number(idx));
    },

    stepOne() {
      if (!story) return "idle";
      if (state.executionStatus === "ended") return "ended";
      if (state.executionStatus === "waiting") {
        if (state.currentChoices) {
          return "waiting_choice";
        }
        state.currentNodeIndex += 1;
        _syncCurrentMeta();
      }
      state.executionStatus = "running";
      const res = _stepInternal();
      if (res === "continue" || res === "jumped" || res === "error_skip") {
        state.executionStatus = "paused";
        pausedFromStatus = "running";
      }
      emit("step");
      return res;
    },

    continueRun() {
      if (!story) return "idle";
      if (state.executionStatus === "ended") return "ended";
      if (state.executionStatus === "waiting" && state.currentChoices) return "waiting_choice";
      if (state.executionStatus === "breakpoint" || state.executionStatus === "paused") {
        skipBpAtCursorOnce = state.currentNodeIndex;
      }
      state.executionStatus = "running";
      let syncSteps = 0;
      while (state.executionStatus === "running") {
        if (_isBreakpoint(state.currentNodeIndex) && skipBpAtCursorOnce !== state.currentNodeIndex) {
          state.executionStatus = "breakpoint";
          pausedFromStatus = "running";
          _syncCurrentMeta();
          emit("breakpoint");
          return "breakpoint";
        }
        skipBpAtCursorOnce = -1;
        syncSteps += 1;
        if (syncSteps > maxSyncSteps) {
          _recordError(
            state.currentNodeIndex,
            "",
            "LOOP_GUARD_TRIGGERED",
            `触发死循环保护：单次连续同步执行超过 ${maxSyncSteps} 步（节点 #${state.currentNodeIndex}）`
          );
          state.executionStatus = "paused";
          pausedFromStatus = "running";
          emit("loopGuard");
          return "paused";
        }
        const res = _stepInternal();
        if (res === "wait" || res === "ended") break;
      }
      emit("update");
      return state.executionStatus;
    },

    advance() {
      if (state.executionStatus !== "waiting" || state.currentChoices) return false;
      state.currentNodeIndex += 1;
      _syncCurrentMeta();
      state.executionStatus = "running";
      this.continueRun();
      return true;
    },

    selectChoice(optIdx) {
      if (state.executionStatus !== "waiting" || !state.currentChoices) return false;
      const opts = state.currentChoices.options;
      if (optIdx < 0 || optIdx >= opts.length) return false;
      const chosen = opts[optIdx];
      if (!chosen.enabled) return false;

      _pushRewindSnapshot();
      state.currentChoices = null;
      if (Array.isArray(chosen.set)) {
        for (const mut of chosen.set) {
          if (mut && typeof mut.var === "string") {
            _setVar(mut.var, mut.value, mut.scope || "local", mut.op || "=", state.currentNodeIndex);
          }
        }
      }
      if (chosen.target) {
        if (!_jumpToLabel(chosen.target, state.currentNodeIndex, "target")) {
          state.currentNodeIndex += 1;
        }
      } else {
        state.currentNodeIndex += 1;
      }
      _syncCurrentMeta();
      state.executionStatus = "running";
      this.continueRun();
      return true;
    },

    cancelChoice() {
      if (state.executionStatus !== "waiting" || !state.currentChoices || !state.currentChoices.allowCancel) {
        return false;
      }
      _pushRewindSnapshot();
      const ct = state.currentChoices.cancelTarget;
      state.currentChoices = null;
      if (ct) {
        if (!_jumpToLabel(ct, state.currentNodeIndex, "cancelTarget")) state.currentNodeIndex += 1;
      } else {
        state.currentNodeIndex += 1;
      }
      _syncCurrentMeta();
      state.executionStatus = "running";
      this.continueRun();
      return true;
    },

    pause() {
      if (state.executionStatus === "ended" || state.executionStatus === "idle") return false;
      pausedFromStatus = state.executionStatus;
      state.executionStatus = "paused";
      emit("pause");
      return true;
    },

    resume() {
      if (state.executionStatus === "paused" || state.executionStatus === "breakpoint") {
        if (pausedFromStatus === "waiting") {
          state.executionStatus = "waiting";
          emit("resume");
          return "waiting";
        }
        return this.continueRun();
      }
      return state.executionStatus;
    },

    stepBack() {
      if (rewindStack.length === 0) return false;
      state = rewindStack.pop();
      // If snapshot was captured right before an interactive step finished, settle on `waiting` or `paused`
      if (state.executionStatus === "running") {
        state.executionStatus = state.currentDialogue || state.currentChoices ? "waiting" : "paused";
      }
      emit("stepBack");
      return true;
    },

    stop() {
      if (!story) return;
      rewindStack = [];
      skipBpAtCursorOnce = -1;
      state = createInitialPreviewState(story, initialGlobals, Array.from(breakpointsSet));
      state.maxSyncSteps = maxSyncSteps;
      _syncCurrentMeta();
      emit("stop");
    },

    restart() {
      return this.start();
    },

    evalCondition,
    canStepBack: () => rewindStack.length > 0,
    getRewindDepth: () => rewindStack.length,
  };
}
