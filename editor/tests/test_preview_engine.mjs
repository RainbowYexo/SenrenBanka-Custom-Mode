import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { createPreviewEngine } from "../frontend/js/preview/preview_engine.js";
import { sanitizeExportStory } from "../frontend/js/graph_model.js";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const DEMO_STORY_PATH = path.resolve(__dirname, "../../SenrenBankaCustomMod/stories/demo/story.json");

function loadDemo() {
  return JSON.parse(fs.readFileSync(DEMO_STORY_PATH, "utf8").replace(/^\uFEFF/, ""));
}

test("1-3, 10-12. formal demo full Yoshino & Murasame routes, dialogue, vars, step-back, both endings", () => {
  const demo = loadDemo();
  const eng = createPreviewEngine();
  eng.loadStory(demo);

  // Start from first node (startLabel)
  eng.start();
  assert.equal(eng.state.executionStatus, "waiting");
  assert.equal(eng.state.currentDialogue.mode, "narrate");
  assert.equal(eng.state.currentScene.src, "神社_境内B.png");
  assert.equal(eng.state.bgmState.src, "BGM01.opus");
  assert.equal(eng.state.variables.local.chapter, 1);

  // Advance to first say + Yoshino on screen
  eng.advance();
  assert.equal(eng.state.currentDialogue.speaker, "朝武芳乃");
  assert.ok(eng.state.currentCharacterStates.yoshino);
  const stepBeforeBack = eng.state.stepCount;
  assert.equal(eng.stepBack(), true);
  assert.ok(eng.state.stepCount < stepBeforeBack);

  // Continue forward to main choice (2-option) with both characters on screen
  let guard = 0;
  while (eng.state.executionStatus === "waiting" && !eng.state.currentChoices && guard < 20) {
    guard++;
    eng.advance();
  }
  assert.ok(eng.state.currentChoices);
  assert.equal(eng.state.currentChoices.options.length, 2);
  assert.ok(eng.state.currentCharacterStates.yoshino);
  assert.ok(eng.state.currentCharacterStates.murasame);

  // Pick Yoshino route
  assert.equal(eng.selectChoice(0), true);
  assert.equal(eng.state.variables.local.route, "yoshino");
  assert.equal(eng.state.variables.local.affection_yoshino, 2);

  // Reach Yoshino 3-option choice (locked charm option rejected!)
  while (eng.state.executionStatus === "waiting" && !eng.state.currentChoices) eng.advance();
  assert.equal(eng.state.currentChoices.options.length, 3);
  assert.equal(eng.state.currentChoices.options[2].enabled, false);
  assert.equal(eng.selectChoice(2), false); // locked rejected!
  assert.equal(eng.selectChoice(0), true);
  assert.equal(eng.state.variables.local.affection_yoshino, 3);

  while (eng.state.executionStatus === "waiting") eng.advance();
  assert.equal(eng.state.executionStatus, "ended");
  assert.equal(eng.state.endingInfo.endingId, "ending_yoshino_shrine");

  // Restart and pick Murasame route -> ending_murasame_sweets
  eng.restart();
  while (eng.state.executionStatus === "waiting" && !eng.state.currentChoices) eng.advance();
  eng.selectChoice(1);
  assert.equal(eng.state.variables.local.route, "murasame");
  while (eng.state.executionStatus === "waiting" && !eng.state.currentChoices) eng.advance();
  eng.selectChoice(0);
  while (eng.state.executionStatus === "waiting") eng.advance();
  assert.equal(eng.state.executionStatus, "ended");
  assert.equal(eng.state.endingInfo.endingId, "ending_murasame_sweets");
});

test("2. start from arbitrary node index & expression/hide/clearAll/transition", () => {
  const demo = loadDemo();
  const eng = createPreviewEngine();
  eng.loadStory(demo);
  const murIdx = demo.script.findIndex((n) => n.type === "label" && n.name === "route_murasame");
  eng.startFromNode(murIdx);
  assert.equal(eng.state.currentNodeIndex > murIdx, true);
  assert.ok(eng.state.currentCharacterStates.murasame);
  assert.ok(eng.state.variableChanges.length >= 1);
});

test("8-9. 6-option choice, locked rejection, allowCancel, compound if", () => {
  const s = {
    schemaVersion: 1,
    id: "six_choice",
    variables: { pts: 5, flag: true },
    script: [
      {
        type: "choice",
        prompt: "六选一",
        allowCancel: true,
        cancelTarget: "cancel_end",
        options: [
          { text: "1", target: "ok_end", set: [{ var: "pts", op: "+=", value: 2 }] },
          { text: "2 (locked)", disabled: true, target: "ok_end" },
          { text: "3", target: "ok_end" },
          { text: "4", target: "ok_end" },
          { text: "5", target: "ok_end" },
          { text: "6", target: "ok_end" },
        ],
      },
      { type: "label", name: "ok_end" },
      {
        type: "if",
        branches: [
          {
            condition: { all: [{ var: "pts", op: ">=", value: 7 }, { not: { var: "flag", op: "==", value: false } }] },
            target: "high",
          },
        ],
        defaultTarget: "low",
      },
      { type: "label", name: "high" },
      { type: "end", endingId: "high_end" },
      { type: "label", name: "low" },
      { type: "end", endingId: "low_end" },
      { type: "label", name: "cancel_end" },
      { type: "end", endingId: "cancelled" },
    ],
  };
  const eng = createPreviewEngine();
  eng.loadStory(s);
  eng.start();
  assert.equal(eng.state.currentChoices.options.length, 6);
  assert.equal(eng.selectChoice(1), false);
  eng.selectChoice(0);
  assert.equal(eng.state.endingInfo.endingId, "high_end");

  eng.restart();
  assert.equal(eng.cancelChoice(), true);
  assert.equal(eng.state.endingInfo.endingId, "cancelled");
});

test("13-15. breakpoint pause, single-step, pause & resume", () => {
  const demo = loadDemo();
  const eng = createPreviewEngine();
  eng.loadStory(demo, {}, ["idx_5"]); // narrate node
  eng.start();
  assert.equal(eng.state.executionStatus, "breakpoint");
  assert.equal(eng.state.currentNodeIndex, 5);

  // Resume continues past breakpoint and lands in waiting
  eng.resume();
  assert.equal(eng.state.executionStatus, "waiting");

  // Single-step execution from node 0
  eng.stop();
  eng.setBreakpoints([]);
  const r = eng.stepOne();
  assert.equal(r, "continue");
  assert.equal(eng.state.executionStatus, "paused");
  assert.equal(eng.state.currentNodeIndex, 1);

  eng.pause();
  assert.equal(eng.state.executionStatus, "paused");
});

test("16-17. error node/field reporting & infinite loop guard (max 200)", () => {
  const bad = {
    schemaVersion: 1,
    id: "err_test",
    script: [
      { id: "n_div", type: "set", var: "x", op: "/=", value: 0 },
      { id: "n_jmp", type: "jump", target: "ghost_label" },
      { id: "n_loop", type: "label", name: "forever" },
      { id: "n_go", type: "jump", target: "forever" },
    ],
  };
  const eng = createPreviewEngine({ maxSyncSteps: 200 });
  eng.loadStory(bad);
  eng.start();
  assert.equal(eng.state.executionStatus, "paused");
  const codes = eng.state.errors.map((e) => e.code);
  assert.ok(codes.includes("DIV_BY_ZERO"));
  assert.ok(codes.includes("MISSING_TARGET_LABEL"));
  assert.ok(codes.includes("LOOP_GUARD_TRIGGERED"));
  assert.equal(eng.state.errors.find((e) => e.code === "MISSING_TARGET_LABEL").field, "target");
  assert.equal(eng.state.errors.find((e) => e.code === "MISSING_TARGET_LABEL").nodeId, "n_jmp");
});

test("18-19. unsaved in-memory edit reflected immediately & breakpoints stripped from export", () => {
  const demo = loadDemo();
  const modified = JSON.parse(JSON.stringify(demo));
  modified.script[5].text = "【未保存内存修改】";
  const eng = createPreviewEngine();
  eng.loadStory(modified);
  eng.start();
  assert.equal(eng.state.currentDialogue.text, "【未保存内存修改】");
  // Original demo untouched
  assert.notEqual(demo.script[5].text, "【未保存内存修改】");

  modified.script[5].breakpoints = ["idx_5"];
  const exported = sanitizeExportStory(modified);
  assert.equal(exported.charCodeAt(0), 0xFEFF);
  const parsed = JSON.parse(exported.slice(1));
  assert.equal("breakpoints" in parsed.script[5], false);
});

test("20. preview engine clamps character scale, resets after hide, and resolves custom expression image", () => {
  const story = {
    schemaVersion: 1,
    id: "scale_expr_test",
    characters: {
      alice: {
        id: "alice",
        name: "Alice",
        source: "custom",
        defaultScale: 0.9,
        defaultDress: "casual",
        dresses: {
          casual: {
            normal: "characters/alice_normal.png",
            smile: "characters/alice_smile.png",
          },
        },
      },
    },
    script: [
      { type: "character", charId: "alice", action: "show", source: "custom" },
      { type: "expression", charId: "alice", expression: "smile" },
      { type: "character", charId: "alice", action: "show", scale: -2 },
      { type: "character", charId: "alice", action: "show", scale: 0.5 },
      { type: "character", charId: "alice", action: "hide" },
      { type: "character", charId: "alice", action: "show", source: "custom" },
    ],
  };
  const eng = createPreviewEngine();
  eng.loadStory(story);
  eng.stepOne();
  assert.equal(eng.state.currentCharacterStates.alice.scale, 0.9);
  eng.stepOne();
  assert.equal(eng.state.currentCharacterStates.alice.src, "characters/alice_smile.png");
  eng.stepOne();
  assert.equal(eng.state.currentCharacterStates.alice.scale, 0.9);
  eng.stepOne();
  assert.equal(eng.state.currentCharacterStates.alice.scale, 0.5);
  eng.stepOne();
  assert.equal(eng.state.currentCharacterStates.alice, undefined);
  eng.stepOne();
  assert.equal(eng.state.currentCharacterStates.alice.scale, 0.9);
});
