#!/usr/bin/env python3
"""Generate test_stage4_step4_integration.tjs (UTF-16LE BOM) covering ALL 17 required tests + 6 screenshots."""
from pathlib import Path

TJS_CODE = r'''// Phase 4 Step 4 Project Integration Suite (17 Required Tests + 6 Real Screenshots)
// Tests official-style Choice UI, VariableManager, formal 6-act Demo dual routes & endings,
// WaitManager integration, anti-double-trigger, ESC cleanup, and Title Screen restore.
var _s4Log = [];
var _s4Pass = 0;
var _s4Fail = 0;
var _s4Done = false;
var _s4Timer = void;
var _s4Ticks = 0;
var _s4Root = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/";
var _s4ShotDir = _s4Root + "diagnostics/shots_step4/";

function _o(s) { _s4Log.add(s); }
function _a(name, cond, detail = "") {
    if (cond) { _s4Pass++; _o("[PASS] " + name + (detail != "" ? (" | " + detail) : "")); }
    else { _s4Fail++; _o("[FAIL] " + name + (detail != "" ? (" | " + detail) : "")); }
}

class _S4Logger {
    var root = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/";
    var CommandRegistryClass = void;
    var VariableManagerClass = void;
    var StoryEngineClass = void;
    var WaitStoryBridgeClass = void;
    var WaitManagerClass = void;
    var AudioManagerClass = void;
    var RenderAdapterClass = void;
    var OriginalAssetAdapterClass = void;
    var SceneManagerClass = void;
    var CharacterManagerClass = void;
    var DialogueRendererOverlayClass = void;
    var DialogueManagerClass = void;
    var ChoicePromptBridgeClass = void;
    var ChoiceManagerClass = void;
    var OriginalUiDialogueRendererClass = void;
    function _S4Logger() {}
    function log(lv, msg) { _o("  [" + lv + "] " + msg); }
    function logInfo(msg) { log("INFO", msg); }
    function logWarn(msg) { log("WARN", msg); }
    function logError(msg) { log("ERROR", msg); }
}

function _fastFinishAndAdvance(eng, dlg, scene, wm) {
    if (scene !== void && scene.inTransition) {
        scene.interruptTransition(true, true);
        return true;
    }
    if (dlg !== void && dlg.active) {
        dlg.fastComplete();
        dlg.onUserAdvance();
        return true;
    }
    if (wm !== void && wm.getActiveCount() > 0 && eng.pendingChoice === void) {
        wm.skipActiveSkippable();
        return true;
    }
    if (eng.state == "waiting" && eng.pendingChoice === void) {
        eng.advance();
        return true;
    }
    return false;
}

function _advanceUntilChoiceOrEnd(eng, dlg, scene, wm, maxSteps = 40) {
    var g = 0;
    while (eng.state != "ended" && eng.pendingChoice === void && g < maxSteps) {
        if (!_fastFinishAndAdvance(eng, dlg, scene, wm)) break;
        g++;
    }
    return g;
}

function _runAll() {
    if (_s4Done) return;
    _s4Done = true;
    _o("=== STAGE 4 STEP 4 PROJECT INTEGRATION SUITE (17 TESTS) ===");
    _o("Engine: " + System.versionString + " | Res: " + kag.scWidth + "x" + kag.scHeight);

    var ns = new _S4Logger();
    global.SenrenCustomMod = ns;

    var baseChildBefore = kag.fore.base.children.count;
    var origKagBgmVol = kag.bgm.volume;

    var files = [
        "bootstrap/loader.tjs",
        "engine/CommandRegistry.tjs",
        "engine/VariableManager.tjs",
        "engine/StoryEngine.tjs",
        "engine/WaitManager.tjs",
        "engine/AudioManager.tjs",
        "engine/RenderAdapter.tjs",
        "engine/OriginalAssetAdapter.tjs",
        "engine/SceneManager.tjs",
        "engine/CharacterManager.tjs",
        "engine/DialogueManager.tjs",
        "engine/ChoiceManager.tjs",
        "engine/OriginalUiRenderer.tjs"
    ];
    for (var i = 0; i < files.count; i++) Scripts.execStorage(_s4Root + files[i]);

    var adapter = new ns.RenderAdapterClass(ns);
    adapter.init();
    var wm = new ns.WaitManagerClass(ns);
    var am = new ns.AudioManagerClass(ns, wm);
    am.muteOriginalGameBgm();
    var orig = new ns.OriginalAssetAdapterClass(ns);
    var uiFont = orig.getNativeUiFontFace();
    var reg = new ns.CommandRegistryClass(ns);
    var eng = new ns.StoryEngineClass(reg, ns);
    eng.attachWaitManager(wm);
    var scene = new ns.SceneManagerClass(adapter, ns, orig, wm);
    var chars = new ns.CharacterManagerClass(adapter, ns, orig);
    scene.attachCharacterManager(chars);
    var ui = new ns.OriginalUiDialogueRendererClass(adapter, uiFont, ns);
    var dlg = new ns.DialogueManagerClass(adapter, ns, ui);
    dlg.attachAudioManager(am);
    var cm = new ns.ChoiceManagerClass(adapter, uiFont, ns);
    var cb = new ns.ChoicePromptBridgeClass(cm);
    eng.onChoicePrompt = cb.handle;

    wm.registerCommands(reg);
    am.registerCommands(reg);
    scene.registerCommands(reg);
    chars.registerCommands(reg);
    dlg.registerCommands(reg);

    var storyPath = _s4Root + "stories/demo/story.json";
    var storyBase = _s4Root + "stories/demo/";

    // === T01: Load formal 6-act Demo -> advance to main 2-choice UI + capture shot_s4_01_choice2 ===
    var loaded = eng.loadStoryFromFile(storyPath, storyBase);
    _a("Pre.LoadFormalDemo", loaded && eng.storyId == "demo", "nodes=" + eng.script.count);
    eng.start();
    // Silence actual BGM/voice volume for automated test run while keeping buffers real
    am.setBgmVolume(0, 0);
    _advanceUntilChoiceOrEnd(eng, dlg, scene, wm, 30);
    cm.stepFadeManual(300);
    _a("T01.TwoChoiceDisplay", cm.isActive && cm.btnLayers.count == 2 && eng.pendingChoice.options.count == 2,
       "btns=" + cm.btnLayers.count + " sel=" + cm.selectedIndex);
    // T16: Choice wait task registered in WaitManager while choice is pending!
    _a("T16.WaitManagerChoiceIntegration", eng.choiceWaitId != "" && wm.hasTask(eng.choiceWaitId),
       "waitId=" + eng.choiceWaitId + " active=" + wm.getActiveCount());
    adapter.captureStageBmp(_s4ShotDir + "shot_s4_01_choice2.bmp");

    // === T04: Keyboard Up/Down selection ===
    var sel0 = cm.selectedIndex;
    cm.moveSelection(1);
    var sel1 = cm.selectedIndex;
    cm.moveSelection(-1);
    var selBack = cm.selectedIndex;
    _a("T04.KeyboardUpDown", sel0 == 0 && sel1 == 1 && selBack == 0, "seq=" + sel0 + "->" + sel1 + "->" + selBack);

    // === T06: Invalid option interception ===
    var rejBad = !cm.clickOption(99) && !cm.setSelectedIndex(-1);
    _a("T06.InvalidOptionIntercepted", rejBad && cm.isActive, "rejects=" + cm.rejectCount);

    // === T05 + T15: Enter confirm + anti-double-confirm guard (5 rapid confirms -> exactly 1 selection!) ===
    var confirmsBefore = cm.confirmCount;
    var okFirst = cm.confirmSelected(); // selects Option 0 -> route_yoshino!
    var okDup1 = cm.confirmSelected();
    var okDup2 = cm.confirmSelected();
    var okDup3 = cm.clickOption(0);
    var okDup4 = cm.clickOption(1);
    _a("T05.EnterConfirmAndRoute", okFirst && eng.getVar("route") == "yoshino" && eng.getVar("affection_yoshino") == 2,
       "route=" + eng.getVar("route") + " affY=" + eng.getVar("affection_yoshino"));
    _a("T15.AntiDoubleConfirm", (cm.confirmCount - confirmsBefore) == 1 && !okDup1 && !okDup2 && !okDup3 && !okDup4,
       "confirmDelta=" + (cm.confirmCount - confirmsBefore));

    // Advance into Route Yoshino (shot_s4_03_route_yoshino) until follow-up choice (with locked secret option!)
    if (scene.inTransition) scene.interruptTransition(true, true);
    if (dlg.active) dlg.fastComplete();
    adapter.captureStageBmp(_s4ShotDir + "shot_s4_03_route_yoshino.bmp");
    _advanceUntilChoiceOrEnd(eng, dlg, scene, wm, 20);
    cm.stepFadeManual(300);

    // === T07: Condition-locked option interception (option 2 needs secret_charm == true) ===
    var lockedRej = !cm.clickOption(2) && !eng.selectChoice(2);
    _a("T07.LockedOptionIntercepted", lockedRej && cm.isActive && eng.pendingChoice.options[2].locked,
       "locked=" + eng.pendingChoice.options[2].locked);

    // Confirm Yoshino follow-up option 0 (+1 affection -> total 3 -> triggers Special CG scene!)
    cm.clickOption(0); // T03: Mouse click selection!
    _a("T03.MouseClickSelection", !cm.isActive && eng.getVar("affection_yoshino") == 3,
       "affY=" + eng.getVar("affection_yoshino"));
    _a("T08.AffectionIncrement", eng.getVar("affection_yoshino") == 3, "affY=3");

    // Advance through Yoshino special CG + ending, capture right before end!
    var gY = 0;
    while (eng.state != "ended" && gY < 20) {
        if (scene.inTransition) scene.interruptTransition(true, true);
        if (eng.getVar("chapter") == 6 && dlg.active) {
            dlg.fastComplete();
            adapter.captureStageBmp(_s4ShotDir + "shot_s4_05_ending_yoshino.bmp");
        }
        if (!_fastFinishAndAdvance(eng, dlg, scene, wm)) break;
        gY++;
    }
    _a("T12a.RouteYoshinoComplete", eng.state == "ended" && eng.endingInfo.endingId == "ending_yoshino_shrine",
       "ending=" + eng.endingInfo.endingId);

    // === Route B: Murasame ===
    eng.loadStoryFromFile(storyPath, storyBase);
    eng.start();
    am.setBgmVolume(0, 0);
    _advanceUntilChoiceOrEnd(eng, dlg, scene, wm, 30);
    cm.clickOption(1); // Choose Murasame!
    if (scene.inTransition) scene.interruptTransition(true, true);
    if (dlg.active) dlg.fastComplete();
    adapter.captureStageBmp(_s4ShotDir + "shot_s4_04_route_murasame.bmp");
    _advanceUntilChoiceOrEnd(eng, dlg, scene, wm, 20);
    cm.clickOption(0); // +1 affection_murasame -> 3 -> Murasame special!
    var gM = 0;
    while (eng.state != "ended" && gM < 25) {
        if (scene.inTransition) scene.interruptTransition(true, true);
        if (eng.getVar("chapter") == 6 && dlg.active) {
            dlg.fastComplete();
            adapter.captureStageBmp(_s4ShotDir + "shot_s4_06_ending_murasame.bmp");
        }
        if (!_fastFinishAndAdvance(eng, dlg, scene, wm)) break;
        gM++;
    }
    _a("T12b.RouteMurasameComplete", eng.state == "ended" && eng.endingInfo.endingId == "ending_murasame_sweets",
       "ending=" + eng.endingInfo.endingId + " affM=" + eng.getVar("affection_murasame"));
    _a("T13.TwoDistinctEndings", "ending_yoshino_shrine" != "ending_murasame_sweets" && eng.getVar("ending") == "ending_murasame_sweets");

    // === T02: 6-Choice UI display (with highlighted option & locked option!) ===
    scene.handleBackground(eng, %[ "type" => "background", "source" => "original", "src" => "神社_境内B.png" ]);
    chars.hideAll();
    dlg.hide();
    var opts6 = [
        %[ "text" => "前往建实神社本殿", "enabled" => true, "locked" => false ],
        %[ "text" => "陪朝武芳乃整理祭具", "enabled" => true, "locked" => false ],
        %[ "text" => "陪丛雨去甘味处吃抹茶团子", "enabled" => true, "locked" => false ],
        %[ "text" => "独自沿着山道散步", "enabled" => true, "locked" => false ],
        %[ "text" => "探访隐藏的灵刀祭坛", "enabled" => false, "locked" => true, "lockedText" => "好感度不足" ],
        %[ "text" => "返回朝武家休息", "enabled" => true, "locked" => false ]
    ];
    cm.showChoices(eng, "请选择接下来的行动（六选项布局测试）", opts6, %[ "defaultIndex" => 1, "allowCancel" => true ]);
    cm.stepFadeManual(300);
    // Test keyboard skip-over locked option (index 3 -> down -> skips 4 -> lands on 5!)
    cm.setSelectedIndex(3);
    cm.moveSelection(1);
    var skippedLocked = (cm.selectedIndex == 5);
    cm.setSelectedIndex(1); // highlight option 1 for crisp screenshot
    adapter.captureStageBmp(_s4ShotDir + "shot_s4_02_choice6.bmp");
    _a("T02.SixChoiceDisplayAndSkipLocked", cm.btnLayers.count == 6 && skippedLocked, "btns=6 skippedLockedTo=" + cm.selectedIndex + "->5");

    // === T09, T10, T11: Variable arithmetic, compound if, jump routing ===
    var vm = new ns.VariableManagerClass(%[], ns);
    vm.setVar("score", 2, "local", "=");
    vm.setVar("score", 3, "local", "+=");
    vm.setVar("score", 1, "local", "-=");
    vm.setVar("rate", 1.5, "local", "=");
    vm.setVar("rate", 2, "local", "*=");
    vm.setVar("flag", false, "global", "=");
    vm.setVar("flag", void, "global", "toggle");
    _a("T09.MultiVarArithmetic", vm.getVar("score") == 4 && Math.abs(vm.getVar("rate") - 3.0) < 0.001 && vm.getVar("flag", "global") == true);

    eng.loadStoryFromData(%[
        "id" => "t10_t11_test",
        "variables" => %[ "x" => 5, "ok" => true ],
        "script" => [
            %[ "type" => "jump", "target" => "branch_check" ],
            %[ "type" => "label", "name" => "wrong" ], %[ "type" => "end", "endingId" => "wrong" ],
            %[ "type" => "label", "name" => "branch_check" ],
            %[
                "type" => "if",
                "branches" => [
                    %[ "condition" => %[ "all" => [ %[ "var" => "x", "op" => ">=", "value" => 5 ], %[ "var" => "ok", "op" => "truthy" ] ] ], "target" => "matched" ]
                ],
                "defaultTarget" => "wrong"
            ],
            %[ "type" => "label", "name" => "matched" ], %[ "type" => "end", "endingId" => "matched_ok" ]
        ]
    ], "");
    eng.start();
    _a("T10.MultiConditionIf", eng.state == "ended" && eng.endingInfo.endingId == "matched_ok");
    _a("T11.LabelJumpRouting", eng.endingInfo.endingId == "matched_ok");

    // === T14: ESC Exit Full Cleanup ===
    cm.dispose();
    eng.stop();
    wm.dispose();
    am.dispose();
    dlg.dispose();
    chars.dispose();
    scene.dispose();
    orig.dispose();
    var stClean = adapter.getStats();
    adapter.dispose();
    var stPost = adapter.getStats();
    _a("T14.EscFullCleanup",
       !cm.isActive && wm.getActiveCount() == 0 && am.bgmBuf === void &&
       stClean.allocCount == stClean.freeCount && stClean.activeCount == 0 && !stPost.rootAlive,
       "alloc=" + stClean.allocCount + " free=" + stClean.freeCount + " active=" + stClean.activeCount);

    // === T17: Original Title Screen & BGM Volume Restored ===
    var baseChildAfter = kag.fore.base.children.count;
    _a("T17.OriginalTitleRestored",
       baseChildAfter == baseChildBefore && kag.bgm.volume == origKagBgmVol,
       "baseChildren=" + baseChildBefore + "->" + baseChildAfter + " bgmVol=" + kag.bgm.volume);

    _o("=== SUMMARY: PASS=" + _s4Pass + " FAIL=" + _s4Fail + " ===");
    try { _s4Log.save(_s4Root + "diagnostics/stage4_step4_integration.log"); } catch (e) {}
    try { global.kag.closeByScript(%[ask: false]); } catch (e) {}
}

function _tick() {
    _s4Ticks++;
    if (_s4Done) { if (_s4Timer !== void) _s4Timer.enabled = false; return; }
    if (typeof global.kag != "undefined" && global.kag !== void && global.kag !== null && _s4Ticks >= 10) {
        try { _runAll(); } catch (e) {
            _o("UNCAUGHT ERR=" + e.message);
            try { _s4Log.save(_s4Root + "diagnostics/stage4_step4_integration.log"); } catch (e2) {}
            try { global.kag.closeByScript(%[ask: false]); } catch (e3) {}
        }
        if (_s4Timer !== void) _s4Timer.enabled = false;
    }
}

try { Scripts.execStorage("startup.tjs"); } catch (e) {}
try { _s4Timer = new Timer(_tick, ""); _s4Timer.interval = 400; _s4Timer.enabled = true; } catch (e) {}
'''
out = Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod\diagnostics\test_stage4_step4_integration.tjs")
out.write_bytes(b"\xff\xfe" + TJS_CODE.replace("\r\n", "\n").encode("utf-16le"))
print(f"Wrote {out} ({out.stat().st_size} bytes)")
