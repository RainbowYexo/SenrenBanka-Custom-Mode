// Unified Undo/Redo history stack with drag transaction & typing coalescing (Stage 5-2)
// Zero DOM dependencies — unit-testable directly via `node --test`.

function cloneSnap(snap) {
  return {
    story: JSON.parse(JSON.stringify(snap.story)),
    editor: JSON.parse(JSON.stringify(snap.editor)),
    selectedIndices: Array.isArray(snap.selectedIndices) ? [...snap.selectedIndices] : [],
    label: snap.label || "",
  };
}

function stableJson(obj) {
  return JSON.stringify(obj ?? null);
}

export function createHistory(maxDepth = 100) {
  let stack = [];
  let cursor = -1;
  let savedStoryJson = "";
  let savedEditorJson = "";
  let pendingTx = null;
  let lastCoalesce = { key: "", at: 0 };

  function trimStack() {
    while (stack.length > maxDepth) {
      stack.shift();
      cursor -= 1;
    }
    if (cursor < 0 && stack.length > 0) cursor = 0;
  }

  return {
    reset(snapshot) {
      const cloned = cloneSnap(snapshot);
      stack = [cloned];
      cursor = 0;
      pendingTx = null;
      lastCoalesce = { key: "", at: 0 };
      savedStoryJson = stableJson(cloned.story);
      savedEditorJson = stableJson(cloned.editor);
    },

    push(snapshot, label = "edit") {
      if (cursor < stack.length - 1) {
        stack = stack.slice(0, cursor + 1);
      }
      const next = cloneSnap({ ...snapshot, label });
      stack.push(next);
      cursor = stack.length - 1;
      lastCoalesce = { key: "", at: 0 };
      trimStack();
    },

    beginTransaction(snapshot, label = "drag") {
      pendingTx = {
        before: cloneSnap({ ...snapshot, label }),
        label,
      };
    },

    commitTransaction(afterSnapshot) {
      if (!pendingTx) return false;
      const before = pendingTx.before;
      const label = pendingTx.label;
      pendingTx = null;

      const changedStory = stableJson(before.story) !== stableJson(afterSnapshot.story);
      const changedEditor = stableJson(before.editor) !== stableJson(afterSnapshot.editor);
      if (!changedStory && !changedEditor) return false;

      if (cursor < stack.length - 1) {
        stack = stack.slice(0, cursor + 1);
      }
      stack.push(cloneSnap({ ...afterSnapshot, label }));
      cursor = stack.length - 1;
      lastCoalesce = { key: "", at: 0 };
      trimStack();
      return true;
    },

    cancelTransaction() {
      pendingTx = null;
    },

    pushCoalesced(key, afterSnapshot, label = "edit", windowMs = 600) {
      const now = Date.now();
      if (key && lastCoalesce.key === key && now - lastCoalesce.at <= windowMs && cursor >= 1) {
        stack[cursor] = cloneSnap({ ...afterSnapshot, label });
        lastCoalesce.at = now;
        return;
      }
      this.push(afterSnapshot, label);
      lastCoalesce = { key, at: now };
    },

    undo() {
      if (cursor <= 0) return null;
      cursor -= 1;
      lastCoalesce = { key: "", at: 0 };
      return cloneSnap(stack[cursor]);
    },

    redo() {
      if (cursor < 0 || cursor >= stack.length - 1) return null;
      cursor += 1;
      lastCoalesce = { key: "", at: 0 };
      return cloneSnap(stack[cursor]);
    },

    canUndo() {
      return cursor > 0;
    },

    canRedo() {
      return cursor >= 0 && cursor < stack.length - 1;
    },

    getUndoLabel() {
      return cursor > 0 ? stack[cursor].label || "操作" : "";
    },

    getRedoLabel() {
      return cursor >= 0 && cursor < stack.length - 1 ? stack[cursor + 1].label || "操作" : "";
    },

    getDepth() {
      return { length: stack.length, cursor };
    },

    markSaved(storySaved, editorSaved, currentSnapshot) {
      if (storySaved && currentSnapshot?.story !== undefined) {
        savedStoryJson = stableJson(currentSnapshot.story);
      }
      if (editorSaved && currentSnapshot?.editor !== undefined) {
        savedEditorJson = stableJson(currentSnapshot.editor);
      }
    },

    computeDirty(currentSnapshot) {
      if (!currentSnapshot?.story || !currentSnapshot?.editor) {
        return { dirtyStory: false, dirtyEditor: false };
      }
      return {
        dirtyStory: stableJson(currentSnapshot.story) !== savedStoryJson,
        dirtyEditor: stableJson(currentSnapshot.editor) !== savedEditorJson,
      };
    },
  };
}
