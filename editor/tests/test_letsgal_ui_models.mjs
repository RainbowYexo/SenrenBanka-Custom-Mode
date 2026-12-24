import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import {
  analyzeNarrative,
  buildScriptOutline,
  computeAssetUsageMap,
  computeStageSnapshotAt,
  findSectionForIndex,
  getAssetUsage,
} from "../frontend/js/script_model.js";
import { reconcileEditorMeta, sanitizeExportStory } from "../frontend/js/graph_model.js";
import { createStore } from "../frontend/js/store.js";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const DEMO_STORY_PATH = path.resolve(__dirname, "../../SenrenBankaCustomMod/stories/demo/story.json");

function loadDemo() {
  return JSON.parse(fs.readFileSync(DEMO_STORY_PATH, "utf8").replace(/^\uFEFF/, ""));
}

test("buildScriptOutline partitions formal demo into 10 labeled sections with metadata", () => {
  const demo = loadDemo();
  const outline = buildScriptOutline(demo);
  assert.equal(outline.length, 10);
  assert.equal(outline[0].label, "start");
  assert.equal(outline[0].isEntry, true);
  assert.ok(outline[0].charIds.includes("yoshino"));
  assert.ok(outline[0].charIds.includes("murasame"));
  const yEnd = outline.find((s) => s.label === "yoshino_ending");
  assert.ok(yEnd);
  assert.ok(yEnd.endingTitles.includes("暮色神社之约"));
  assert.ok(findSectionForIndex(outline, yEnd.startIndex).label === "yoshino_ending");
});

test("computeStageSnapshotAt supports inheritPrevious true/false, provenance sources, and live unsaved edits", () => {
  const demo = loadDemo();
  const origJson = JSON.stringify(demo);

  // Murasame special section inherits bg/bgm/character when inheritPrevious=true
  const murSpecIdx = demo.script.findIndex((n) => n.type === "say" && n.charId === "murasame" && String(n.text).includes("突然这么大方"));
  assert.ok(murSpecIdx > 0);
  const fullSnap = computeStageSnapshotAt(demo, murSpecIdx, { inheritPrevious: true });
  assert.equal(fullSnap.currentScene.src, "朝武_リビングA.png");
  assert.equal(fullSnap.bgmState.src, "BGM04.opus");
  assert.ok(fullSnap.currentCharacterStates.murasame);
  assert.equal(fullSnap.currentCharacterStates.murasame.expression, "blush");
  assert.ok(fullSnap.sources.background && typeof fullSnap.sources.background.nodeIndex === "number");
  assert.ok(fullSnap.sources.bgm && fullSnap.sources.bgm.src === "BGM04.opus");
  assert.ok(fullSnap.sources.characters.murasame);

  // Local mode starts from section head (does not inherit BGM04 from route_murasame)
  const localSnap = computeStageSnapshotAt(demo, murSpecIdx, { inheritPrevious: false });
  assert.equal(localSnap.bgmState.src, "");
  assert.equal(localSnap.currentScene.src, "朝武_リビングA.png");

  // Unsaved edit reflected immediately without mutating original
  const copy = JSON.parse(origJson);
  copy.script[murSpecIdx].text = "【未保存即时预览修改】";
  const liveSnap = computeStageSnapshotAt(copy, murSpecIdx, { inheritPrevious: true });
  assert.equal(liveSnap.currentDialogue.text, "【未保存即时预览修改】");
  assert.equal(JSON.stringify(demo), origJson);
});

test("analyzeNarrative computes dual reachable endings, variable usage, and branch index", () => {
  const demo = loadDemo();
  const analysis = analyzeNarrative(demo);
  assert.equal(analysis.stats.sectionCount, 10);
  assert.equal(analysis.stats.endingCount, 2);
  assert.ok(analysis.endings.every((e) => e.reachable === true));
  assert.ok(analysis.branches.length >= 3);
  assert.ok(analysis.sectionEdges.some((e) => e.kind === "choice"));
  const affY = analysis.variables.find((v) => v.name === "affection_yoshino");
  assert.ok(affY && affY.writers.length >= 1 && affY.readers.length >= 1);
});

test("computeAssetUsageMap tracks demo asset references cleanly", () => {
  const demo = loadDemo();
  const map = computeAssetUsageMap(demo);
  const shrine = getAssetUsage(map, { assetType: "background", storagePath: "神社_境内B.png" });
  assert.equal(shrine.count, 1);
  assert.ok(shrine.nodeIndices.length === 1);
  const yos = getAssetUsage(map, { assetType: "character_stand", characterId: "yoshino", storagePath: "１芳乃/芳乃a_0.txt" });
  assert.ok(yos.count >= 3);
  const unused = getAssetUsage(map, { assetType: "background", storagePath: "does_not_exist.png" });
  assert.equal(unused.count, 0);
});

test("store workbench actions: insertNodeAt, convertNodeType, meta/vars, nav history, clean export", () => {
  const demo = loadDemo();
  const store = createStore();
  store.loadStoryPayload({
    storyId: demo.id,
    story: demo,
    editor: reconcileEditorMeta(demo, null),
    hasBom: true,
    editorExists: true,
    validation: { ok: true, errorCount: 0, warningCount: 0, errors: [], warnings: [] },
  });

  // Module navigation history
  store.setModule("assets");
  store.setModule("map");
  assert.equal(store.state.activeModule, "map");
  assert.equal(store.navBack(), true);
  assert.equal(store.state.activeModule, "assets");
  assert.equal(store.navForward(), true);
  assert.equal(store.state.activeModule, "map");

  // insertNodeAt & convertNodeType with undo/redo
  const origLen = store.state.story.script.length;
  const ins = store.insertNodeAt(2, "narrate", (n) => { n.text = "新旁白"; });
  assert.equal(ins, 2);
  assert.equal(store.state.story.script.length, origLen + 1);
  assert.equal(store.convertNodeType(2, "say", (n) => { n.charId = "yoshino"; n.speaker = "朝武芳乃"; }), true);
  assert.equal(store.state.story.script[2].type, "say");
  assert.equal(store.state.story.script[2].text, "新旁白");

  store.undo();
  assert.equal(store.state.story.script[2].type, "narrate");
  store.undo();
  assert.equal(store.state.story.script.length, origLen);

  // Meta & variable mutations
  store.updateStoryMeta((s) => { s.author = "Tester"; });
  assert.equal(store.state.story.author, "Tester");
  store.updateStoryVariables((v) => { v.bonus = 42; });
  assert.equal(store.state.story.variables.bonus, 42);

  // Pure runtime export has UTF-8 BOM and zero UI fields
  const exported = sanitizeExportStory(store.state.story);
  assert.equal(exported.charCodeAt(0), 0xFEFF);
  const parsed = JSON.parse(exported.slice(1));
  assert.equal("activeModule" in parsed, false);
  assert.equal("uiPrefs" in parsed, false);
});

test("computeStageSnapshotAt resolves custom character dresses/expressions and store tracks progress independently", () => {
  const story = {
    id: "custom_char_test",
    title: "自定义角色测试",
    characters: {
      alice: {
        id: "alice",
        name: "爱丽丝",
        source: "custom",
        src: "characters/alice_casual_normal.png",
        dresses: {
          casual: {
            normal: "characters/alice_casual_normal.png",
            smile: "characters/alice_casual_smile.png",
          },
          uniform: {
            normal: "characters/alice_uniform_normal.png",
          },
        },
        defaultDress: "casual",
        defaultPos: "center",
      },
    },
    script: [
      { type: "character", charId: "alice", action: "show", pos: "left", dress: "casual", expression: "normal", source: "custom" },
      { type: "say", charId: "alice", speaker: "爱丽丝", text: "第一句" },
      { type: "expression", charId: "alice", expression: "smile" },
      { type: "character", charId: "alice", action: "update", dress: "uniform", expression: "normal" },
    ],
  };

  const snap0 = computeStageSnapshotAt(story, 0, { inheritPrevious: true });
  assert.equal(snap0.currentCharacterStates.alice.src, "characters/alice_casual_normal.png");

  const snap2 = computeStageSnapshotAt(story, 2, { inheritPrevious: true });
  assert.equal(snap2.currentCharacterStates.alice.expression, "smile");
  assert.equal(snap2.currentCharacterStates.alice.src, "characters/alice_casual_smile.png");

  const snap3 = computeStageSnapshotAt(story, 3, { inheritPrevious: true });
  assert.equal(snap3.currentCharacterStates.alice.dress, "uniform");
  assert.equal(snap3.currentCharacterStates.alice.src, "characters/alice_uniform_normal.png");

  // Store tracks previewProgressIndex independently from selectedIndex
  const store = createStore();
  store.loadStoryPayload({
    storyId: story.id,
    story,
    editor: reconcileEditorMeta(story, null),
    hasBom: true,
    editorExists: true,
    validation: { ok: true, errorCount: 0, warningCount: 0, errors: [], warnings: [] },
  });
  assert.equal(store.state.previewProgressIndex, 0);
  store.setPreviewProgress(2);
  store.selectNode(1, "selection");
  assert.equal(store.state.previewProgressIndex, 2);
  assert.equal(store.state.selectedIndex, 1);
});

test("scale helpers clamp invalid values and stage snapshot tracks default vs override cleanly", async () => {
  const { clampScale, parseOptionalScale, sanitizeCharId } = await import("../frontend/js/utils.js");
  assert.equal(clampScale(0, 1), 1);
  assert.equal(clampScale(-0.5, 1), 1);
  assert.equal(clampScale("abc", 0.8), 0.8);
  assert.equal(clampScale(0.01, 1), 0.1);
  assert.equal(clampScale(99, 1), 3.0);
  assert.equal(clampScale(0.75, 1), 0.75);
  assert.equal(parseOptionalScale(""), undefined);
  assert.equal(parseOptionalScale("0"), null);
  assert.equal(parseOptionalScale("0."), null);
  assert.equal(parseOptionalScale("0.55"), 0.55);
  assert.equal(sanitizeCharId("__alice-1__"), "alice-1");

  const story = {
    schemaVersion: 1,
    id: "scale_snap",
    characters: {
      bob: { id: "bob", name: "Bob", source: "custom", defaultScale: 0.8, image: "characters/bob.png", dresses: { default: { normal: "characters/bob.png" } } },
    },
    script: [
      { type: "character", charId: "bob", action: "show", source: "custom" },
      { type: "character", charId: "bob", action: "show", scale: 0.5, source: "custom" },
      { type: "character", charId: "bob", action: "hide" },
      { type: "character", charId: "bob", action: "show", source: "custom" },
      { type: "character", charId: "bob", action: "show", scale: 0, source: "custom" },
    ],
  };

  assert.equal(computeStageSnapshotAt(story, 0).currentCharacterStates.bob.scale, 0.8);
  assert.equal(computeStageSnapshotAt(story, 1).currentCharacterStates.bob.scale, 0.5);
  assert.equal(computeStageSnapshotAt(story, 3).currentCharacterStates.bob.scale, 0.8);
  // Zero scale is ignored as invalid override and falls back cleanly
  assert.equal(computeStageSnapshotAt(story, 4).currentCharacterStates.bob.scale, 0.8);
});
