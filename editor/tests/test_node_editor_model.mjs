import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import {
  ALL_NODE_TYPES,
  autoArrangeLayout,
  computeEdges,
  connectPorts,
  createDefaultNode,
  deleteNodes,
  disconnectEdge,
  duplicateNodes,
  findReferencesToIndices,
  getNodeOutputPorts,
  insertNode,
  moveNodeOrder,
  reconcileEditorMeta,
  sanitizeExportStory,
  validateConnection,
} from "../frontend/js/graph_model.js";
import { createHistory } from "../frontend/js/history.js";
import { createStore } from "../frontend/js/store.js";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const DEMO_STORY_PATH = path.resolve(__dirname, "../../SenrenBankaCustomMod/stories/demo/story.json");

function makeSampleStory() {
  return {
    schemaVersion: 1,
    id: "unit_sample",
    title: "单元测试剧情",
    startLabel: "start",
    variables: { route: "", affection: 0 },
    characters: { yoshino: { id: "yoshino", name: "朝武芳乃", source: "original" } },
    script: [
      { type: "label", name: "start" },
      { type: "say", charId: "yoshino", speaker: "朝武芳乃", text: "你好" },
      {
        type: "choice",
        prompt: "选择",
        options: [
          { text: "路线 A", target: "route_a" },
          { text: "路线 B", target: "route_b" },
        ],
      },
      { type: "label", name: "route_a" },
      {
        type: "if",
        branches: [{ condition: { var: "affection", op: ">=", value: 2 }, target: "ending_a" }],
        defaultTarget: "route_b",
      },
      { type: "label", name: "route_b" },
      { type: "jump", target: "ending_a" },
      { type: "label", name: "ending_a" },
      { type: "end", endingId: "end_a", title: "结局 A" },
    ],
  };
}

test("1. node creation covers all 16 command types with unique IDs", () => {
  assert.equal(ALL_NODE_TYPES.length, 16);
  const story = makeSampleStory();
  const editor = reconcileEditorMeta(story, null);
  const startLen = story.script.length;
  for (const t of ALL_NODE_TYPES) {
    const idx = insertNode(story, editor, t, null);
    assert.ok(idx >= startLen);
    assert.equal(story.script[idx].type, t);
    assert.ok(typeof story.script[idx].id === "string" && story.script[idx].id.length > 0);
  }
  assert.equal(story.script.length, startLen + 16);
  assert.equal(editor.nodeOrder.length, story.script.length);
  const ids = story.script.map((n) => n.id).filter(Boolean);
  assert.equal(new Set(ids).size, ids.length);
});

test("2. node deletion checks references and supports abort / retarget / clear", () => {
  const story = makeSampleStory();
  const editor = reconcileEditorMeta(story, null);

  // Unreferenced node deletes cleanly
  const unrefIdx = insertNode(story, editor, "narrate", 1);
  const okRes = deleteNodes(story, editor, [unrefIdx]);
  assert.equal(okRes.ok, true);
  assert.equal(okRes.deletedCount, 1);

  // Referenced label (route_b) aborts with impact report
  const rbIdx = story.script.findIndex((n) => n.type === "label" && n.name === "route_b");
  const abortRes = deleteNodes(story, editor, [rbIdx], { mode: "abort" });
  assert.equal(abortRes.ok, false);
  assert.equal(abortRes.references.length, 2); // choice opt 1 + if defaultTarget

  // Retarget and delete updates both references to ending_a
  const retargetRes = deleteNodes(story, editor, [rbIdx], { mode: "retarget", retargetLabel: "ending_a" });
  assert.equal(retargetRes.ok, true);
  assert.equal(story.script[2].options[1].target, "ending_a");
  assert.equal(story.script[4].defaultTarget, "ending_a");

  // Clear mode deletes label and blanks referencing target
  const raIdx = story.script.findIndex((n) => n.type === "label" && n.name === "route_a");
  const clearRes = deleteNodes(story, editor, [raIdx], { mode: "clear" });
  assert.equal(clearRes.ok, true);
  assert.equal(story.script[2].options[0].target, "");
});

test("3. node duplication assigns new ID, offsets position, renames label, preserves other targets", () => {
  const story = makeSampleStory();
  const editor = reconcileEditorMeta(story, null);
  editor.nodes[editor.nodeOrder[1]].x = 200;
  editor.nodes[editor.nodeOrder[1]].y = 300;

  const newSay = duplicateNodes(story, editor, [1]);
  assert.equal(newSay.length, 1);
  const dupSay = story.script[newSay[0]];
  assert.equal(dupSay.text, "你好");
  assert.ok(dupSay.id && dupSay.id !== story.script[1].id);
  const dupMeta = editor.nodes[dupSay.id];
  assert.equal(dupMeta.x, 248);
  assert.equal(dupMeta.y, 348);

  // Duplicate referenced label: original references stay pointing to `route_a`
  const raIdx = story.script.findIndex((n) => n.type === "label" && n.name === "route_a");
  const newLbl = duplicateNodes(story, editor, [raIdx]);
  assert.notEqual(story.script[newLbl[0]].name, "route_a");
  const choiceNode = story.script.find((n) => n.type === "choice");
  assert.equal(choiceNode.options[0].target, "route_a");
});

test("4. valid branch connections and flow reorder", () => {
  const story = makeSampleStory();
  const editor = reconcileEditorMeta(story, null);
  const endIdx = story.script.findIndex((n) => n.type === "label" && n.name === "ending_a");
  const choiceIdx = story.script.findIndex((n) => n.type === "choice");
  const r = connectPorts(story, editor, choiceIdx, "opt:0", endIdx);
  assert.equal(r.ok, true);
  assert.equal(r.mode, "branch");
  assert.equal(story.script[choiceIdx].options[0].target, "ending_a");

  // Flow reorder moves unreferenced node right after src while keeping coordinates
  const extraIdx = insertNode(story, editor, "narrate", endIdx, { x: 777, y: 888 });
  const extraUid = editor.nodeOrder[extraIdx];
  const reorderRes = connectPorts(story, editor, 1, "flow", extraIdx);
  assert.equal(reorderRes.ok, true);
  assert.equal(reorderRes.mode, "reorder");
  assert.equal(reorderRes.newIndex, 2);
  assert.equal(editor.nodes[extraUid].x, 777);
  assert.equal(editor.nodes[extraUid].y, 888);
});

test("5. branch semantics emit pure StoryEngine fields with no `next` key", () => {
  const story = makeSampleStory();
  const edges = computeEdges(story);
  assert.ok(edges.some((e) => e.kind === "branch" && e.nodeType === "choice" && e.targetLabel === "route_a"));
  assert.ok(edges.some((e) => e.kind === "branch" && e.nodeType === "if" && e.targetLabel === "ending_a"));
  assert.ok(edges.some((e) => e.kind === "branch" && e.nodeType === "jump" && e.targetLabel === "ending_a"));
  assert.ok(edges.some((e) => e.kind === "flow" && e.srcIdx === 0 && e.dstIdx === 1));
  // `end` emits zero outgoing ports and zero outgoing edges
  const endIdx = story.script.findIndex((n) => n.type === "end");
  assert.equal(getNodeOutputPorts(story.script[endIdx]).length, 0);
  assert.equal(edges.filter((e) => e.srcIdx === endIdx).length, 0);
  for (const n of story.script) assert.equal("next" in n, false);
});

test("6. edge disconnection clears branch target and rejects flow edge", () => {
  const story = makeSampleStory();
  const edges = computeEdges(story);
  const jumpEdge = edges.find((e) => e.nodeType === "jump" && e.kind === "branch");
  const ok = disconnectEdge(story, jumpEdge);
  assert.equal(ok.ok, true);
  assert.equal(story.script[jumpEdge.srcIdx].target, "");

  const flowEdge = edges.find((e) => e.kind === "flow");
  const bad = disconnectEdge(story, flowEdge);
  assert.equal(bad.ok, false);
});

test("7. invalid connections are blocked cleanly", () => {
  const story = makeSampleStory();
  const endIdx = story.script.findIndex((n) => n.type === "end");
  const sayIdx = 1;
  const choiceIdx = 2;
  const raIdx = story.script.findIndex((n) => n.type === "label" && n.name === "route_a");

  assert.equal(validateConnection(story, endIdx, "flow", sayIdx).code, "END_NO_OUTGOING");
  assert.equal(validateConnection(story, sayIdx, "flow", sayIdx).code, "SELF_LOOP_BLOCKED");
  assert.equal(validateConnection(story, choiceIdx, "opt:0", sayIdx).code, "TARGET_MUST_BE_LABEL");
  assert.equal(validateConnection(story, sayIdx, "flow", raIdx).code, "FLOW_TO_LABEL_USE_JUMP");
});

test("8. layout reconciliation survives external script[] reordering", () => {
  const story = makeSampleStory();
  const editor = reconcileEditorMeta(story, null);
  const sayUid = editor.nodeOrder[1];
  editor.nodes[sayUid].x = 512;
  editor.nodes[sayUid].y = 640;

  // Externally swap nodes 1 and 5 in story.script without updating editor.nodeOrder
  const reordered = JSON.parse(JSON.stringify(story));
  const tmp = reordered.script[1];
  reordered.script[1] = reordered.script[5];
  reordered.script[5] = tmp;

  const reconciled = reconcileEditorMeta(reordered, editor);
  const newPosIdx = reordered.script.findIndex((n) => n.type === "say" && n.text === "你好");
  const newUid = reconciled.nodeOrder[newPosIdx];
  assert.equal(reconciled.nodes[newUid].x, 512);
  assert.equal(reconciled.nodes[newUid].y, 640);
});

test("9. bidirectional JSON sync updates canvas store and rejects pollution keys", () => {
  const store = createStore();
  const story = makeSampleStory();
  store.loadStoryPayload({
    storyId: story.id,
    story,
    editor: reconcileEditorMeta(story, null),
    hasBom: true,
    editorExists: true,
    validation: { ok: true, errorCount: 0, warningCount: 0, errors: [], warnings: [] },
  });

  store.applyNodeJson(1, { type: "say", charId: "yoshino", speaker: "朝武芳乃", text: "JSON同步修改" });
  assert.equal(store.state.story.script[1].text, "JSON同步修改");
  assert.equal(store.state.dirtyStory, true);

  assert.throws(() => {
    store.applyNodeJson(1, { type: "say", text: "bad", position: { x: 1, y: 2 } });
  }, /position/);
});

test("10 & 11. undo/redo restores both story & layout and coalesces drag transactions", () => {
  const store = createStore();
  const story = makeSampleStory();
  const editor = reconcileEditorMeta(story, null);
  store.loadStoryPayload({
    storyId: story.id,
    story,
    editor,
    hasBom: true,
    editorExists: true,
    validation: { ok: true, errorCount: 0, warningCount: 0, errors: [], warnings: [] },
  });

  const uid1 = store.state.editor.nodeOrder[1];
  const origX = store.state.editor.nodes[uid1].x;
  const origY = store.state.editor.nodes[uid1].y;

  // Simulate 10 continuous drag moves -> MUST become ONE undo step
  store.selectNode(1);
  store.beginDrag([1]);
  for (let step = 1; step <= 10; step++) {
    store.moveDrag(step * 10, step * 5);
  }
  const committed = store.commitDrag();
  assert.equal(committed, true);
  assert.equal(store.state.editor.nodes[uid1].x, origX + 100);
  assert.equal(store.state.dirtyEditor, true);
  assert.equal(store.state.dirtyStory, false);

  // Add a node
  const addedIdx = store.addNode("background");
  assert.equal(store.state.story.script.length, 10);
  assert.equal(store.state.dirtyStory, true);

  // Undo #1: removes added node
  assert.equal(store.undo(), true);
  assert.equal(store.state.story.script.length, 9);
  assert.equal(store.state.editor.nodes[uid1].x, origX + 100);

  // Undo #2: reverts entire 10-step drag in ONE click and restores clean dirty state!
  assert.equal(store.undo(), true);
  assert.equal(store.state.editor.nodes[uid1].x, origX);
  assert.equal(store.state.editor.nodes[uid1].y, origY);
  assert.equal(store.state.dirtyStory, false);
  assert.equal(store.state.dirtyEditor, false);

  // Redo #1 & #2
  assert.equal(store.redo(), true);
  assert.equal(store.state.editor.nodes[uid1].x, origX + 100);
  assert.equal(store.redo(), true);
  assert.equal(store.state.story.script.length, 10);
  assert.ok(addedIdx >= 0);
});

test("12. pure runtime JSON export includes UTF-8 BOM and strips editor pollution", () => {
  const story = makeSampleStory();
  story.script[1].position = { x: 1, y: 2 };
  story.script[1].next = 2;
  const exported = sanitizeExportStory(story);
  assert.equal(exported.charCodeAt(0), 0xFEFF);
  const parsed = JSON.parse(exported.slice(1));
  assert.equal("position" in parsed.script[1], false);
  assert.equal("next" in parsed.script[1], false);
});

test("13. batch multi-select move & delete work cleanly", () => {
  const store = createStore();
  const story = makeSampleStory();
  store.loadStoryPayload({
    storyId: story.id,
    story,
    editor: reconcileEditorMeta(story, null),
    hasBom: true,
    editorExists: true,
    validation: { ok: true, errorCount: 0, warningCount: 0, errors: [], warnings: [] },
  });
  const a = store.addNode("narrate");
  const b = store.addNode("wait");
  store.selectMultiple([a, b]);
  const uA = store.state.editor.nodeOrder[a];
  const uB = store.state.editor.nodeOrder[b];
  const origAX = store.state.editor.nodes[uA].x;
  const origBX = store.state.editor.nodes[uB].x;

  store.beginDrag([a, b]);
  store.moveDrag(50, 20);
  store.commitDrag();
  assert.equal(store.state.editor.nodes[uA].x, origAX + 50);
  assert.equal(store.state.editor.nodes[uB].x, origBX + 50);

  const res = store.deleteNodes([a, b]);
  assert.equal(res.ok, true);
  assert.equal(res.deletedCount, 2);
});

test("14. autoArrangeLayout updates only editor meta & works on formal demo story", () => {
  const raw = fs.readFileSync(DEMO_STORY_PATH, "utf8").replace(/^\uFEFF/, "");
  const demo = JSON.parse(raw);
  const before = JSON.stringify(demo);
  const editor = reconcileEditorMeta(demo, null);
  autoArrangeLayout(demo, editor);
  assert.equal(JSON.stringify(demo), before);
  assert.equal(editor.nodeOrder.length, demo.script.length);
  assert.ok(Object.keys(editor.nodes).length === demo.script.length);
  // Check references & order move helper
  const yosIdx = demo.script.findIndex((n) => n.type === "label" && n.name === "route_yoshino");
  assert.ok(findReferencesToIndices(demo, [yosIdx]).length >= 1);
  const movedTo = moveNodeOrder(demo, editor, 1, 1);
  assert.equal(movedTo, 2);
});
