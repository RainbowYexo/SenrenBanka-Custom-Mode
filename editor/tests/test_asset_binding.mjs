import { test } from "node:test";
import assert from "node:assert/strict";

import {
  bindAssetToNode,
  canBindAssetToNode,
  createBoundNodeFromAsset,
  reconcileEditorMeta,
  sanitizeExportStory,
} from "../frontend/js/graph_model.js";
import { createStore } from "../frontend/js/store.js";

function makeStory() {
  return {
    schemaVersion: 1,
    id: "bind_test",
    title: "素材绑定测试",
    startLabel: "start",
    variables: {},
    characters: {
      yoshino: {
        id: "yoshino",
        name: "朝武芳乃",
        source: "original",
        stand: {
          infoFile: "芳乃a_info.txt",
          layoutFile: "１芳乃/芳乃a_0.txt",
          partPrefix: "１芳乃/芳乃a_0_",
          defaultDress: "巫女服",
          defaultFace: "01",
          defaultDiff: 1,
          baseScale: 0.78,
          dresses: { miko: "巫女服", casual: "私服" },
          expressions: { normal: "01", smile: "02", blush: "08h" },
        },
      },
    },
    script: [
      { type: "label", name: "start" },
      { type: "background", source: "original", src: "神社_境内A.png" },
      { type: "character", charId: "yoshino", action: "show", pos: "center", dress: "miko", expression: "normal" },
      { type: "expression", charId: "yoshino", expression: "normal" },
      { type: "audio", channel: "bgm", action: "play", source: "original", src: "BGM01.opus" },
      { type: "sound", action: "play", source: "original", src: "sound/SD101.ogg" },
      { type: "voice", action: "play", source: "original", src: "yos001_001.ogg" },
      { type: "say", charId: "", speaker: "", text: "你好" },
      { type: "end", endingId: "end1", title: "End" },
    ],
  };
}

test("bind character_stand maps costume/expression keys cleanly onto character & expression nodes", () => {
  const s = makeStory();
  const yosSmile = {
    assetId: "stand_yos_smile",
    assetType: "character_stand",
    characterId: "yoshino",
    characterName: "朝武芳乃",
    costume: "巫女服",
    expression: "02",
    storagePath: "１芳乃/芳乃a_0.txt",
    previewUrl: "/api/assets/preview/frame/temp_token",
  };
  const r1 = bindAssetToNode(s, 2, yosSmile);
  assert.equal(r1.ok, true);
  assert.equal(s.script[2].charId, "yoshino");
  assert.equal(s.script[2].dress, "miko");
  assert.equal(s.script[2].expression, "smile");
  assert.equal("previewUrl" in s.script[2], false);

  const r2 = bindAssetToNode(s, 3, yosSmile);
  assert.equal(r2.ok, true);
  assert.equal(s.script[3].expression, "smile");
});

test("bind background & cg set isCg cleanly without leaking preview URLs", () => {
  const s = makeStory();
  const bg = { assetId: "bg_079", assetType: "background", storagePath: "街_甘味処A.png", previewToken: "abc" };
  assert.equal(bindAssetToNode(s, 1, bg).ok, true);
  assert.equal(s.script[1].src, "街_甘味処A.png");
  assert.equal(s.script[1].isCg, false);
  assert.equal("previewToken" in s.script[1], false);

  const cg = { assetId: "cg_004", assetType: "cg", storagePath: "ev101a.pimg", diff: "Aa" };
  assert.equal(bindAssetToNode(s, 1, cg).ok, true);
  assert.equal(s.script[1].src, "ev101a.pimg");
  assert.equal(s.script[1].isCg, true);
  assert.equal(s.script[1].diff, "Aa");
});

test("bind audio/sound/voice to matching nodes and reject incompatible targets", () => {
  const s = makeStory();
  const bgm = { assetId: "bgm_003", assetType: "bgm", storagePath: "BGM02.opus" };
  const se = { assetId: "se_145", assetType: "se", storagePath: "sound/★刀／抜く.ogg" };
  const voice = { assetId: "voice_004", assetType: "voice", characterId: "murasame", characterName: "丛雨", storagePath: "mur001_001.ogg" };

  assert.equal(bindAssetToNode(s, 4, bgm).ok, true);
  assert.equal(s.script[4].src, "BGM02.opus");

  assert.equal(bindAssetToNode(s, 5, se).ok, true);
  assert.equal(s.script[5].src, "sound/★刀／抜く.ogg");

  assert.equal(bindAssetToNode(s, 6, voice).ok, true);
  assert.equal(s.script[6].src, "mur001_001.ogg");
  assert.equal(s.script[6].character, "murasame");

  assert.equal(bindAssetToNode(s, 7, voice).ok, true);
  assert.equal(s.script[7].voice, "mur001_001.ogg");
  assert.equal(s.script[7].voiceSource, "original");
  assert.equal(s.script[7].charId, "murasame");

  // Incompatible target blocked
  assert.equal(canBindAssetToNode(bgm, s.script[1]).ok, false);
  assert.equal(bindAssetToNode(s, 1, bgm).code, "INCOMPATIBLE_ASSET_NODE");
  assert.equal(bindAssetToNode(s, 8, se).code, "INCOMPATIBLE_ASSET_NODE");
});

test("createBoundNodeFromAsset & Undo/Redo & UTF-8 BOM sanitized export", () => {
  const store = createStore();
  const story = makeStory();
  store.loadStoryPayload({
    storyId: story.id,
    story,
    editor: reconcileEditorMeta(story, null),
    hasBom: true,
    editorExists: true,
    validation: { ok: true, errorCount: 0, warningCount: 0, errors: [], warnings: [] },
  });

  const bgAsset = { assetId: "bg_059", assetType: "background", storagePath: "神社_境内B.png" };
  const created = store.createNodeFromAsset(bgAsset, { x: 420, y: 260 });
  assert.equal(created.ok, true);
  assert.equal(store.state.story.script[created.index].type, "background");
  assert.equal(store.state.story.script[created.index].src, "神社_境内B.png");

  // Undo removes newly created bound node
  assert.equal(store.undo(), true);
  assert.equal(store.state.story.script.length, 9);
  assert.equal(store.redo(), true);
  assert.equal(store.state.story.script.length, 10);

  // Inject transient field and verify export strips it and adds UTF-8 BOM
  store.state.story.script[created.index].previewUrl = "/api/assets/preview/frame/xyz";
  const exported = sanitizeExportStory(store.state.story);
  assert.equal(exported.charCodeAt(0), 0xFEFF);
  const parsed = JSON.parse(exported.slice(1));
  assert.equal("previewUrl" in parsed.script[created.index], false);
});

test("category-aware custom asset creation maps cg/se/voice/characters cleanly", () => {
  const story = { schemaVersion: 1, id: "custom_cat", script: [], characters: {}, variables: {} };
  const editor = reconcileEditorMeta(story, null, "0.7.0");

  const cg = createBoundNodeFromAsset(story, editor, { source: "custom", kind: "image", category: "cg", relPath: "cg/end.png" });
  assert.equal(cg.ok, true);
  assert.equal(cg.nodeType, "background");
  assert.equal(story.script[cg.index].isCg, true);

  const se = createBoundNodeFromAsset(story, editor, { source: "custom", kind: "audio", category: "se", relPath: "se/click.wav" });
  assert.equal(se.ok, true);
  assert.equal(se.nodeType, "sound");

  const vo = createBoundNodeFromAsset(story, editor, { source: "custom", kind: "audio", category: "voice", relPath: "voice/hi.ogg" });
  assert.equal(vo.ok, true);
  assert.equal(vo.nodeType, "voice");

  const ch = createBoundNodeFromAsset(story, editor, { source: "custom", kind: "image", category: "characters", relPath: "characters/alice.png" });
  assert.equal(ch.ok, true);
  assert.equal(ch.nodeType, "character");
  assert.equal(story.script[ch.index].source, "custom");
  assert.equal(story.script[ch.index].charId, "alice");
});
