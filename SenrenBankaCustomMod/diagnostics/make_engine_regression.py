#!/usr/bin/env python3
"""Ensure UTF-8 BOM on regression_story.json and generate test_engine_regression.tjs + updated test_story_engine.tjs."""
import json
from pathlib import Path

ROOT = Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod")

# Ensure single UTF-8 BOM on fixture
fx = ROOT / "diagnostics/fixtures/regression_story.json"
raw = fx.read_bytes()
while raw.startswith(b"\xef\xbb\xbf"):
    raw = raw[3:]
txt = raw.decode("utf-8")
json.loads(txt)
fx.write_bytes(b"\xef\xbb\xbf" + txt.encode("utf-8"))
print("Verified single UTF-8 BOM on regression_story.json")

REG_TJS = r'''// Decoupled Engine Regression Test Suite (Zero dependency on formal Demo characters/assets)
// Covers all 19 original Step 1 core assertions + VariableManager ops + compound if + locked/cancel choice.
var _rLog = [];
var _rPass = 0;
var _rFail = 0;
var _rDone = false;
var _rTimer = void;
var _rTicks = 0;
var _rRoot = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/";

function _o(s) { _rLog.add(s); }
function _a(name, cond, detail = "") {
    if (cond) { _rPass++; _o("[PASS] " + name + (detail != "" ? (" | " + detail) : "")); }
    else { _rFail++; _o("[FAIL] " + name + (detail != "" ? (" | " + detail) : "")); }
}

class _RLogger {
    var root = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/";
    var loader = void;
    var CommandRegistryClass = void;
    var StoryEngineClass = void;
    var VariableManagerClass = void;
    var WaitStoryBridgeClass = void;
    var WaitManagerClass = void;
    function _RLogger() {}
    function log(lv, msg) { _o("  LOG[" + lv + "] " + msg); }
    function logInfo(msg) { log("INFO", msg); }
    function logWarn(msg) { log("WARN", msg); }
    function logError(msg) { log("ERROR", msg); }
}

class _RStubs {
    var trace;
    function _RStubs(t) { trace = t; }
    function onBg(eng, n)      { trace.add("bg:" + n.src); return "continue"; }
    function onChar(eng, n)    { trace.add("char:" + n.action + ":" + n.charId); return "continue"; }
    function onExpr(eng, n)    { trace.add("expr:" + n.charId + ":" + n.expression); return "continue"; }
    function onAudio(eng, n)   { trace.add("audio:" + n.action); return "continue"; }
    function onSound(eng, n)   { trace.add("se:" + n.src); return "continue"; }
    function onTrans(eng, n)   { trace.add("trans:" + n.effect); return "continue"; }
    function onWait(eng, n)    { trace.add("wait"); return "continue"; }
    function onSay(eng, n)     { trace.add("say:" + n.speaker); return "wait"; }
    function onNarrate(eng, n) { trace.add("narrate"); return "wait"; }
    function install(reg) {
        reg.register("background", onBg);
        reg.register("character",  onChar);
        reg.register("expression", onExpr);
        reg.register("audio",      onAudio);
        reg.register("sound",      onSound);
        reg.register("transition", onTrans);
        reg.register("wait",       onWait);
        reg.register("say",        onSay);
        reg.register("narrate",    onNarrate);
    }
}

class _BoomCmd {
    function _BoomCmd() {}
    function handle(eng, n) { throw new Exception("intentional boom"); }
}

function _runAll() {
    if (_rDone) return;
    _rDone = true;
    _o("=== DECOUPLED ENGINE REGRESSION TEST SUITE ===");
    _o("Engine: " + System.versionString + " | Res: " + kag.scWidth + "x" + kag.scHeight);

    var ns = new _RLogger();
    global.SenrenCustomMod = ns;
    Scripts.execStorage(_rRoot + "bootstrap/loader.tjs");
    Scripts.execStorage(_rRoot + "engine/CommandRegistry.tjs");
    Scripts.execStorage(_rRoot + "engine/VariableManager.tjs");
    Scripts.execStorage(_rRoot + "engine/WaitManager.tjs");
    Scripts.execStorage(_rRoot + "engine/StoryEngine.tjs");

    var RegCls = ns.CommandRegistryClass;
    var EngCls = ns.StoryEngineClass;
    var fxPath = _rRoot + "diagnostics/fixtures/regression_story.json";
    var fxBase = _rRoot + "diagnostics/fixtures/";

    // === ORIGINAL 19 CORE ASSERTIONS (decoupled from Demo!) ===
    var trace1 = [];
    var reg1 = new RegCls(ns);
    (new _RStubs(trace1)).install(reg1);
    var eng1 = new EngCls(reg1, ns);

    var manifest = eng1.loadManifest();
    _a("Core01.manifestLoaded", manifest !== void && manifest.stories.count >= 1);

    var loaded = eng1.loadStoryFromFile(fxPath, fxBase);
    _a("Core02.fixtureLoaded", loaded && eng1.storyId == "regression_fixture", "title=" + eng1.storyTitle);
    _a("Core03.labelsIndexed", eng1.hasLabel("start") && eng1.hasLabel("route_dispatch") && eng1.hasLabel("branch_a") && eng1.hasLabel("branch_b"));
    _a("Core04.charactersLoaded", typeof eng1.characters["char_a"] == "Object" && eng1.characters["char_a"].name == "角色甲" && eng1.characters["char_b"].name == "角色乙");
    _a("Core05.relativePathSafe", eng1.resolveAssetPath("assets/bg_test_1.png") == fxBase + "assets/bg_test_1.png");
    _a("Core06.pathTraversalBlocked", eng1.resolveAssetPath("../secret.txt") === void);

    // Branch A walkthrough + locked option rejection
    eng1.start();
    var g = 0;
    while (eng1.state == "waiting" && eng1.pendingChoice === void && g < 20) { eng1.advance(); g++; }
    _a("Core07.reachedChoice", eng1.state == "waiting" && eng1.pendingChoice !== void && eng1.pendingChoice.options.count == 3, "opts=3 (incl. 1 locked)");

    var lockedReject = !eng1.selectChoice(2);
    _a("Var01.lockedChoiceRejected", lockedReject && eng1.state == "waiting" && eng1.pendingChoice !== void);

    eng1.selectChoice(0);
    g = 0;
    while (eng1.state == "waiting" && g < 20) { eng1.advance(); g++; }
    _a("Core08.endingA", eng1.state == "ended" && eng1.endingInfo.endingId == "ending_a");
    _a("Core09.varsA", eng1.getVar("route") == "route_a" && eng1.getVar("score_a") == 1 && eng1.getVar("score_b") == 0);
    _a("Core10.traceA", trace1.find("bg:assets/bg_test_1.png") >= 0 && trace1.find("char:show:char_a") >= 0 &&
       trace1.find("char:show:char_b") >= 0 && trace1.find("expr:char_a:smile") >= 0 &&
       trace1.find("audio:play") >= 0 && trace1.find("se:assets/se_1.wav") >= 0 && trace1.find("se:assets/se_2.wav") >= 0);

    // Branch B walkthrough
    var trace2 = [];
    var reg2 = new RegCls(ns);
    (new _RStubs(trace2)).install(reg2);
    var eng2 = new EngCls(reg2, ns);
    eng2.loadStoryFromFile(fxPath, fxBase);
    eng2.start();
    g = 0;
    while (eng2.state == "waiting" && eng2.pendingChoice === void && g < 20) { eng2.advance(); g++; }
    eng2.selectChoice(1);
    g = 0;
    while (eng2.state == "waiting" && g < 20) { eng2.advance(); g++; }
    _a("Core11.endingB", eng2.state == "ended" && eng2.endingInfo.endingId == "ending_b");
    _a("Core12.varsB", eng2.getVar("route") == "route_b" && eng2.getVar("score_b") == 1 && eng2.getVar("score_a") == 0);

    // Pause / Resume / Stop & exportState / importState
    var reg3 = new RegCls(ns);
    (new _RStubs([])).install(reg3);
    var eng3 = new EngCls(reg3, ns);
    eng3.loadStoryFromFile(fxPath, fxBase);
    eng3.start();
    var c0 = eng3.cursor;
    eng3.pause();
    var blocked = !eng3.advance();
    _a("Core13.pausedBlocksAdvance", eng3.state == "paused" && blocked && eng3.cursor == c0);
    var snap = eng3.exportState();
    _a("Core14.exportState", snap.storyId == "regression_fixture" && snap.cursor == c0);
    eng3.resume();
    eng3.advance();
    _a("Core15.resumeWorks", eng3.cursor > c0);
    eng3.stop();
    _a("Core16.stopResets", eng3.state == "idle" && eng3.cursor == 0);

    // Error isolation & loop guard
    var reg4 = new RegCls(ns);
    reg4.register("boom", (new _BoomCmd()).handle);
    var eng4 = new EngCls(reg4, ns);
    _a("Core17.badJsonHandled", !eng4.loadStoryFromFile(_rRoot + "diagnostics/bad_story.json", _rRoot + "diagnostics/") && eng4.state == "error");
    eng4.loadStoryFromData(%[
        "id" => "err_test",
        "script" => [
            %[ "type" => "nonexistent_cmd", "id" => "e1" ],
            %[ "type" => "jump", "id" => "e2", "target" => "no_such_label" ],
            %[ "type" => "boom", "id" => "e3" ],
            %[ "type" => "end", "endingId" => "survived" ]
        ]
    ], _rRoot);
    eng4.start();
    _a("Core18.errorRecovery", eng4.state == "ended" && eng4.endingInfo.endingId == "survived" && eng4.errorHistory.count >= 3);

    eng4.loadStoryFromData(%[
        "id" => "loop_test",
        "script" => [ %[ "type" => "label", "name" => "forever" ], %[ "type" => "jump", "target" => "forever" ] ]
    ], _rRoot);
    eng4.start();
    _a("Core19.infiniteLoopGuarded", eng4.state == "paused" && eng4.errorHistory.count >= 1);

    // === NEW VARIABLEMANAGER & BRANCHING TESTS ===
    var vm = new ns.VariableManagerClass(%[], ns);
    vm.setVar("n", 10, "local", "=");
    vm.setVar("n", 5, "local", "+=");
    vm.setVar("n", 3, "local", "-=");
    vm.setVar("n", 2, "local", "*=");
    vm.setVar("n", 4, "local", "/=");
    vm.setVar("f", 1.5, "local", "=");
    vm.setVar("f", 2.0, "local", "+=");
    vm.setVar("s", "senren_banka", "global", "=");
    vm.setVar("b", false, "local", "=");
    vm.setVar("b", void, "local", "toggle");
    _a("Var02.arithmeticAndTypes",
       vm.getVar("n") == 6 && Math.abs(vm.getVar("f") - 3.5) < 0.001 &&
       vm.getVar("s", "global") == "senren_banka" && vm.getVar("b") == true,
       "n=" + vm.getVar("n") + " f=" + vm.getVar("f") + " b=" + vm.getVar("b"));

    var cAnd = %[ "all" => [ %[ "var" => "n", "op" => ">=", "value" => 6 ], %[ "var" => "b", "op" => "truthy" ] ] ];
    var cOr  = %[ "any" => [ %[ "var" => "n", "op" => "==", "value" => 99 ], %[ "var" => "s", "scope" => "global", "op" => "contains", "value" => "banka" ] ] ];
    var cNot = %[ "not" => %[ "var" => "n", "op" => "<", "value" => 0 ] ];
    _a("Var03.compoundConditions", vm.evalCondition(cAnd) && vm.evalCondition(cOr) && vm.evalCondition(cNot));

    // Multi-branch `if` with defaultTarget
    var eng5 = new EngCls(new RegCls(ns), ns);
    eng5.loadStoryFromData(%[
        "id" => "multi_if",
        "variables" => %[ "pts" => 2, "flag" => true ],
        "script" => [
            %[
                "type" => "if",
                "branches" => [
                    %[ "condition" => %[ "var" => "pts", "op" => ">=", "value" => 10 ], "target" => "high" ],
                    %[ "condition" => %[ "all" => [ %[ "var" => "pts", "op" => "==", "value" => 2 ], %[ "var" => "flag", "op" => "==", "value" => false ] ] ], "target" => "mid" ]
                ],
                "defaultTarget" => "fallback"
            ],
            %[ "type" => "label", "name" => "high" ], %[ "type" => "end", "endingId" => "high" ],
            %[ "type" => "label", "name" => "mid" ], %[ "type" => "end", "endingId" => "mid" ],
            %[ "type" => "label", "name" => "fallback" ], %[ "type" => "end", "endingId" => "fallback" ]
        ]
    ], "");
    eng5.start();
    _a("Var04.multiBranchIfDefault", eng5.state == "ended" && eng5.endingInfo.endingId == "fallback");

    // Choice cancel when allowCancel=true
    var eng6 = new EngCls(new RegCls(ns), ns);
    eng6.loadStoryFromData(%[
        "id" => "cancel_choice_test",
        "script" => [
            %[
                "type" => "choice",
                "allowCancel" => true,
                "cancelTarget" => "cancelled_end",
                "options" => [ %[ "text" => "A", "target" => "end_a" ], %[ "text" => "B", "target" => "end_b" ] ]
            ],
            %[ "type" => "label", "name" => "end_a" ], %[ "type" => "end", "endingId" => "a" ],
            %[ "type" => "label", "name" => "end_b" ], %[ "type" => "end", "endingId" => "b" ],
            %[ "type" => "label", "name" => "cancelled_end" ], %[ "type" => "end", "endingId" => "cancelled" ]
        ]
    ], "");
    eng6.start();
    var cok = eng6.cancelChoice();
    _a("Var05.allowCancelChoice", cok && eng6.state == "ended" && eng6.endingInfo.endingId == "cancelled");

    _o("=== SUMMARY: PASS=" + _rPass + " FAIL=" + _rFail + " ===");
    try { _rLog.save(_rRoot + "diagnostics/engine_regression_test.log"); } catch (e) {}
    try { global.kag.closeByScript(%[ask: false]); } catch (e) {}
}

function _tick() {
    _rTicks++;
    if (_rDone) { if (_rTimer !== void) _rTimer.enabled = false; return; }
    if (typeof global.kag != "undefined" && global.kag !== void && global.kag !== null && _rTicks >= 8) {
        try { _runAll(); } catch (e) {
            _o("UNCAUGHT ERR=" + e.message);
            try { _rLog.save(_rRoot + "diagnostics/engine_regression_test.log"); } catch (e2) {}
            try { global.kag.closeByScript(%[ask: false]); } catch (e3) {}
        }
        if (_rTimer !== void) _rTimer.enabled = false;
    }
}

try { Scripts.execStorage("startup.tjs"); } catch (e) {}
try { _rTimer = new Timer(_tick, ""); _rTimer.interval = 400; _rTimer.enabled = true; } catch (e) {}
'''

(ROOT / "diagnostics/test_engine_regression.tjs").write_bytes(b"\xff\xfe" + REG_TJS.replace("\r\n", "\n").encode("utf-16le"))
# Also point legacy test_story_engine.tjs cleanly to this decoupled suite so no stale test debt remains!
(ROOT / "diagnostics/test_story_engine.tjs").write_bytes(b"\xff\xfe" + REG_TJS.replace("\r\n", "\n").encode("utf-16le"))
print("Wrote test_engine_regression.tjs and updated test_story_engine.tjs (UTF-16LE BOM)")
