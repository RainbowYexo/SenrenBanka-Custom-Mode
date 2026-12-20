// Zero-DOM simulation state model for SenrenBanka Story Preview & Debugger (Stage 5-4)

export function deepClonePreview(obj) {
  return JSON.parse(JSON.stringify(obj ?? null));
}

export function createInitialPreviewState(story = null, initialGlobalVars = {}, breakpoints = []) {
  const localVars = story?.variables && typeof story.variables === "object"
    ? deepClonePreview(story.variables)
    : {};
  const globalVars = initialGlobalVars && typeof initialGlobalVars === "object"
    ? deepClonePreview(initialGlobalVars)
    : {};

  return {
    storyId: story?.id || "",
    storyTitle: story?.title || "",
    currentNodeIndex: 0,
    currentNodeId: "",
    currentNode: null,
    currentCharacterStates: {}, // charId -> { charId, name, pos, dress, expression, scale, opacity, z, source, src }
    currentScene: {
      source: "original",
      src: "",
      isCg: false,
      diff: "",
      fit: "cover",
      color: "#141116",
      transition: null,
    },
    currentDialogue: null,      // { mode: 'say'|'narrate', charId, speaker, text, voice, voiceSource, speed }
    dialogueHistory: [],
    currentChoices: null,       // { prompt, options: [...], defaultIndex, allowCancel, cancelTarget }
    variables: {
      local: localVars,
      global: globalVars,
    },
    variableChanges: [],        // [{ step, scope, var, op, before, after }]
    bgmState: { state: "idle", source: "original", src: "", volume: 70, loop: true },
    seState: { lastSrc: "", source: "original", volume: 85, history: [] },
    voiceState: { state: "idle", source: "original", character: "", src: "" },
    executionTrace: [],         // [{ step, nodeIndex, nodeId, type, result, durationMs, target, error }]
    executionStatus: story ? "loaded" : "idle", // idle | loaded | running | waiting | paused | breakpoint | ended | error
    endingInfo: null,           // { endingId, title }
    errors: [],                 // [{ step, nodeIndex, nodeId, nodeType, field, code, message }]
    breakpoints: Array.isArray(breakpoints) ? [...breakpoints] : [],
    maxSyncSteps: 200,
    stepCount: 0,
  };
}

export function clonePreviewState(st) {
  return deepClonePreview(st);
}
