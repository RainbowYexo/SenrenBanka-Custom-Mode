#!/usr/bin/env python3
"""Generate Phase 4-5 Live Steam Save System Test Suites (UTF-16LE BOM):
  - test_stage4_step5_save.tjs    (T01-T17, T19-T20 + UI screenshots + persists T18 fixtures)
  - test_stage4_step5_restart.tjs (T18 fresh Steam restart recovery)
"""
from pathlib import Path

DIAG = Path(r"D:\Projects\Senrenbanka\SenrenBankaCustomMod\diagnostics")

COMMON_HELPER = r"""
function _o(s) { _s5Log.add(s); }
function _a(name, cond, detail = "") {
    if (cond) { _s5Pass++; _o("[PASS] " + name + (detail != "" ? (" | " + detail) : "")); }
    else { _s5Fail++; _o("[FAIL] " + name + (detail != "" ? (" | " + detail) : "")); }
}

class _S5Logger {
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
    var SaveManagerClass = void;
    function _S5Logger() {}
    function log(lv, msg) { _o("  [" + lv + "] " + msg); }
    function logInfo(msg) { log("INFO", msg); }
    function logWarn(msg) { log("WARN", msg); }
    function logError(msg) { log("ERROR", msg); }
}

function _stepOne(eng, dlg, scene, wm) {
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

function _stepUntil(eng, dlg, scene, wm, predFn, maxSteps = 40) {
    var g = 0;
    while (eng.state != "ended" && g < maxSteps) {
        if (predFn(eng, dlg, scene)) break;
        if (!_stepOne(eng, dlg, scene, wm)) break;
        g++;
    }
    return g;
}

function _finishTrans(scene) {
    if (scene !== void && scene.inTransition) scene.interruptTransition(true, true);
}
"""

SAVE_SRC = r"""// Phase 4-5 Live Steam Test Suite (Tests T01-T17, T19-T20 + Visual Captures)
var _s5Log = [];
var _s5Pass = 0;
var _s5Fail = 0;
var _s5Done = false;
var _s5Timer = void;
var _s5Ticks = 0;
var _s5Root = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/";
var _s5ShotDir = _s5Root + "diagnostics/shots_step5/";
""" + COMMON_HELPER + r"""
function _loadAllModules(ns) {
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
        "engine/OriginalUiRenderer.tjs",
        "engine/SaveManager.tjs"
    ];
    for (var i = 0; i < files.count; i++) {
        Scripts.execStorage(_s5Root + files[i]);
    }
}

function _runAll() {
    if (_s5Done) return;
    _s5Done = true;
    _o("=== STAGE 4 STEP 5 INDEPENDENT SAVE SYSTEM TEST SUITE (RUN 1) ===");
    _o("Engine: " + System.versionString + " | Res: " + kag.scWidth + "x" + kag.scHeight);

    var baseChildBefore = kag.fore.base.children.count;
    var origKagBgmVol = kag.bgm.volume;

    var ns = new _S5Logger();
    global.SenrenCustomMod = ns;
    _loadAllModules(ns);

    var adapter = new ns.RenderAdapterClass(ns);
    adapter.init();
    var waitMgr = new ns.WaitManagerClass(ns);
    var audioMgr = new ns.AudioManagerClass(ns, waitMgr);
    audioMgr.muteOriginalGameBgm();
    var origAdapter = new ns.OriginalAssetAdapterClass(ns);
    var uiFont = origAdapter.getNativeUiFontFace();
    var reg = new ns.CommandRegistryClass(ns);
    var engine = new ns.StoryEngineClass(reg, ns);
    engine.attachWaitManager(waitMgr);
    var sceneMgr = new ns.SceneManagerClass(adapter, ns, origAdapter, waitMgr);
    var charMgr = new ns.CharacterManagerClass(adapter, ns, origAdapter);
    sceneMgr.attachCharacterManager(charMgr);
    var ui = new ns.OriginalUiDialogueRendererClass(adapter, uiFont, ns);
    var dlgMgr = new ns.DialogueManagerClass(adapter, ns, ui);
    dlgMgr.attachAudioManager(audioMgr);
    var choiceMgr = new ns.ChoiceManagerClass(adapter, uiFont, ns);
    var choiceBridge = new ns.ChoicePromptBridgeClass(choiceMgr);
    var saveMgr = new ns.SaveManagerClass(ns);
    saveMgr.attach(%[
        "engine" => engine, "adapter" => adapter, "sceneMgr" => sceneMgr,
        "charMgr" => charMgr, "audioMgr" => audioMgr, "dlgMgr" => dlgMgr,
        "choiceMgr" => choiceMgr, "waitMgr" => waitMgr, "uiRenderer" => ui
    ]);
    global._s5SaveMgr = saveMgr;
    global._s5ChoiceBridge = choiceBridge;
    engine.onChoicePrompt = function(eng, prompt, opts, meta = void) {
        if (global._s5SaveMgr !== void && !global._s5SaveMgr.isLoading) global._s5SaveMgr.autoSave("choice");
        if (global._s5ChoiceBridge !== void) global._s5ChoiceBridge.handle(eng, prompt, opts, meta);
    } incontextof global;

    waitMgr.registerCommands(reg);
    audioMgr.registerCommands(reg);
    sceneMgr.registerCommands(reg);
    charMgr.registerCommands(reg);
    dlgMgr.registerCommands(reg);

    // Clean old test slots first
    for (var s = 1; s <= 12; s++) saveMgr.deleteSlot(saveMgr.getNormalSlotId(s));
    saveMgr.deleteSlot("quick");
    saveMgr.deleteSlot("auto");

    var storyPath = _s5Root + "stories/demo/story.json";
    var baseDir = _s5Root + "stories/demo/";
    engine.loadStoryFromFile(storyPath, baseDir);
    engine.start();
    // Silence actual speaker volume during automated test while keeping logical vol=65%!
    if (audioMgr.bgmBuf !== void && isvalid audioMgr.bgmBuf) audioMgr.bgmBuf.volume = 0;

    // Advance to first Yoshino dialogue (has voice yos001_001.ogg!)
    _stepUntil(engine, dlgMgr, sceneMgr, waitMgr, function(e, d, sc) {
        return (!sc.inTransition && d.active && d.currentSpeaker == "朝武芳乃");
    });
    dlgMgr.fastComplete();
    var c1Cursor = engine.cursor;
    var c1Text = dlgMgr.fullText;
    var c1HistCount = dlgMgr.history.count;

    // === T01: New normal save (slot_01) + 320x180 thumbnail ===
    var s1Ok = saveMgr.saveSlot("slot_01");
    var m1 = saveMgr.getSlotMeta("slot_01");
    var thCheck = new Layer(global.kag, global.kag.fore.base);
    thCheck.visible = false;
    var thValid = false;
    var thSizeStr = "";
    if (m1.thumbFullPath != "" && Storages.isExistentStorage(m1.thumbFullPath)) {
        thCheck.loadImages(m1.thumbFullPath);
        thSizeStr = thCheck.imageWidth + "x" + thCheck.imageHeight;
        thValid = (thCheck.imageWidth == 320 && thCheck.imageHeight == 180 && thCheck.getMainPixel(160, 90) != 0);
    }
    invalidate thCheck;
    _a("T01.NewNormalSave", s1Ok && m1.exists && m1.status == "ok" && m1.cursor == c1Cursor && thValid,
       "slot_01 cursor=" + m1.cursor + " thumb=" + thSizeStr);

    // Advance to dual-character scene (Yoshino surprised left + Murasame smug right!)
    _stepUntil(engine, dlgMgr, sceneMgr, waitMgr, function(e, d, sc) {
        return (d.active && d.currentSpeaker == "丛雨" && d.fullText.indexOf("直觉") >= 0);
    });
    dlgMgr.fastComplete();
    var dualCursor = engine.cursor;
    var dualText = dlgMgr.fullText;
    var dualHistCount = dlgMgr.history.count;
    var dualYExpr = charMgr.getCharacterState("yoshino").expression;
    var dualMExpr = charMgr.getCharacterState("murasame").expression;

    // === T02: Overwrite normal save (slot_01) ===
    var s1OwOk = saveMgr.saveSlot("slot_01");
    var m1b = saveMgr.getSlotMeta("slot_01");
    _a("T02.OverwriteNormalSave", s1OwOk && m1b.cursor == dualCursor && m1b.cursor != c1Cursor && m1b.caption.indexOf("直觉") >= 0,
       "cursor " + c1Cursor + "->" + m1b.cursor + " caption=" + m1b.caption.substring(0, 14));

    // === T04: Quick save (on dual-char scene with BGM01.opus!) ===
    var qsOk = saveMgr.quickSave();
    var qMeta = saveMgr.getSlotMeta("quick");
    _a("T04.QuickSave", qsOk && qMeta.exists && qMeta.status == "ok" && qMeta.thumbFullPath != "",
       "quick cursor=" + qMeta.cursor);

    // Advance to main_choice (this triggers AUTO save automatically!)
    _stepUntil(engine, dlgMgr, sceneMgr, waitMgr, function(e, d, sc) {
        return (e.pendingChoice !== void);
    });
    var choiceCursor = engine.cursor;
    var autoMeta = saveMgr.getSlotMeta("auto");
    // Also save choice waiting state into slot_04 for T13
    saveMgr.saveSlot("slot_04");

    // === T06: Auto save ===
    _a("T06.AutoSave", autoMeta.exists && autoMeta.status == "ok" && autoMeta.cursor == choiceCursor && autoMeta.caption.indexOf("选项") >= 0,
       "auto cursor=" + autoMeta.cursor + " caption=" + autoMeta.caption);

    // Choose Route A: Yoshino -> advance to Yoshino route shrine interior
    choiceMgr.clickOption(0);
    _stepUntil(engine, dlgMgr, sceneMgr, waitMgr, function(e, d, sc) {
        return (!sc.inTransition && d.active && d.currentSpeaker == "朝武芳乃" && d.fullText.indexOf("社殿里") >= 0);
    });
    dlgMgr.fastComplete();
    var yCursor = engine.cursor;
    saveMgr.saveSlot("slot_05");

    // Continue Yoshino route to CG scene (ev101a.pimg diff Aa)
    _stepUntil(engine, dlgMgr, sceneMgr, waitMgr, function(e, d, sc) { return (e.pendingChoice !== void); });
    choiceMgr.clickOption(0); // affection_yoshino = 3 -> yoshino_special!
    _stepUntil(engine, dlgMgr, sceneMgr, waitMgr, function(e, d, sc) {
        return (!sc.inTransition && sc.currentIsCg && d.active && d.fullText.indexOf("安心") >= 0);
    });
    dlgMgr.fastComplete();
    var cgCursor = engine.cursor;
    var cgHistCount = dlgMgr.history.count;
    saveMgr.saveSlot("slot_06");

    // === T03 + T05 + T10 + T11 + T12: Load Quick Save (dual-char, BGM01, exact Backlog with voice meta) ===
    var qlOk = saveMgr.quickLoad();
    _finishTrans(sceneMgr);
    var stY = charMgr.getCharacterState("yoshino");
    var stM = charMgr.getCharacterState("murasame");
    var bgmInf = audioMgr.getBgmInfo();
    var hasVoiceMeta = false;
    for (var hi = 0; hi < dlgMgr.history.count; hi++) {
        if (dlgMgr.history[hi].voice == "yos001_001.ogg" && dlgMgr.history[hi].charId == "yoshino") {
            hasVoiceMeta = true; break;
        }
    }
    _a("T05.QuickLoad", qlOk && engine.cursor == dualCursor && dlgMgr.fullText == dualText,
       "cursor=" + engine.cursor + " speaker=" + dlgMgr.currentSpeaker);
    _a("T10.DualCharsAndExprRestored",
       stY !== void && stY.visible && stY.expression == dualYExpr &&
       stM !== void && stM.visible && stM.expression == dualMExpr,
       "yoshino=" + stY.expression + " murasame=" + stM.expression);
    adapter.captureStageBmp(_s5ShotDir + "shot_s5_03_restored_dual.bmp");

    _a("T12.BacklogRestoredNoDup",
       dlgMgr.history.count == dualHistCount && hasVoiceMeta,
       "history=" + dlgMgr.history.count + " expected=" + dualHistCount + " hasVoiceMeta=" + hasVoiceMeta);

    // Open Backlog screenshot after restore
    ui.openBacklog(dlgMgr.history);
    adapter.captureStageBmp(_s5ShotDir + "shot_s5_06_restored_backlog.bmp");
    ui.closeBacklog();

    // === T03: Load normal slot_01 (also dual-char) ===
    var l1Ok = saveMgr.loadSlot("slot_01");
    _a("T03.LoadNormalSave", l1Ok && engine.cursor == dualCursor && dlgMgr.fullText == dualText,
       "cursor=" + engine.cursor);

    // === T07: Load Yoshino route (slot_05) ===
    var l5Ok = saveMgr.loadSlot("slot_05");
    _a("T07.YoshinoRouteSaveRestore",
       l5Ok && engine.cursor == yCursor && engine.getVar("route") == "yoshino" &&
       engine.getVar("affection_yoshino") == 2 && sceneMgr.currentSrc == "神社_神社内A.png" &&
       charMgr.getCharacterState("yoshino").visible,
       "route=" + engine.getVar("route") + " affY=" + engine.getVar("affection_yoshino") + " bg=" + sceneMgr.currentSrc);

    // === T13: Load Choice waiting state (slot_04) and actually choose Route B (Murasame)! ===
    var l4Ok = saveMgr.loadSlot("slot_04");
    var choiceActiveOk = (l4Ok && engine.state == "waiting" && engine.pendingChoice !== void &&
                          choiceMgr.isActive && choiceMgr.currentOptions.count == 2 &&
                          waitMgr.getActiveCount() >= 1);
    choiceMgr.stepFadeManual(300);
    adapter.captureStageBmp(_s5ShotDir + "shot_s5_05_restored_choice.bmp");
    // Now click option [1] -> Murasame route!
    var chooseBOk = choiceMgr.clickOption(1);
    _stepUntil(engine, dlgMgr, sceneMgr, waitMgr, function(e, d, sc) {
        return (!sc.inTransition && d.active && d.currentSpeaker == "丛雨" && d.fullText.indexOf("抹茶白玉") >= 0);
    });
    dlgMgr.fastComplete();
    _a("T13.ChoiceStateRestore", choiceActiveOk && chooseBOk && engine.getVar("route") == "murasame",
       "active=" + choiceActiveOk + " choseB_route=" + engine.getVar("route"));

    // === T08: Murasame route save & restore ===
    var mCursor = engine.cursor;
    var mText = dlgMgr.fullText;
    var mHistCount = dlgMgr.history.count;
    saveMgr.saveSlot("slot_07");
    var bgmBeforeM = audioMgr.bgmRawSrc;
    // Load earlier BGM01 save first -> verify T11 BGM switch-back!
    var lBgm1Ok = saveMgr.loadSlot("slot_01");
    _a("T11.BgmStateRestore",
       lBgm1Ok && bgmBeforeM == "BGM04.opus" && audioMgr.bgmRawSrc == "BGM01.opus" &&
       audioMgr.bgmState == "playing" && audioMgr.bgmSource == "original" && audioMgr.bgmVolPct == 65,
       "murasame=" + bgmBeforeM + " -> restored=" + audioMgr.bgmRawSrc + " vol=" + audioMgr.bgmVolPct + "%");

    // Restore Murasame route slot_07 and verify
    var l7Ok = saveMgr.loadSlot("slot_07");
    _a("T08.MurasameRouteSaveRestore",
       l7Ok && engine.cursor == mCursor && engine.getVar("route") == "murasame" &&
       engine.getVar("affection_murasame") == 2 && sceneMgr.currentSrc == "街_甘味処A.png" &&
       audioMgr.bgmRawSrc == "BGM04.opus" && charMgr.getCharacterState("murasame").visible &&
       dlgMgr.history.count == mHistCount,
       "route=" + engine.getVar("route") + " bg=" + sceneMgr.currentSrc + " bgm=" + audioMgr.bgmRawSrc);

    // === T09: CG Scene (ev101a.pimg diff Aa) save & restore ===
    var l6Ok = saveMgr.loadSlot("slot_06");
    adapter.captureStageBmp(_s5ShotDir + "shot_s5_04_restored_cg.bmp");
    _a("T09.CgSceneSaveRestore",
       l6Ok && engine.cursor == cgCursor && sceneMgr.currentSrc == "ev101a.pimg" &&
       sceneMgr.currentSource == "original" && sceneMgr.currentDiff == "Aa" &&
       sceneMgr.currentIsCg && dlgMgr.history.count == cgHistCount,
       "src=" + sceneMgr.currentSrc + " diff=" + sceneMgr.currentDiff + " isCg=" + sceneMgr.currentIsCg);

    // === T14: Chinese story title & dialogue round-trip ===
    var m6 = saveMgr.getSlotMeta("slot_06");
    _a("T14.ChineseTitleAndDialogue",
       m6.storyTitle == "暮色中的约定（双路线原创分支 Demo）" &&
       dlgMgr.fullText.indexOf("你总是这么让人安心") >= 0 &&
       m6.caption.indexOf("朝武芳乃：") == 0,
       "title=" + m6.storyTitle);

    // === T15: Corrupt save tolerance (live state MUST stay untouched!) ===
    var preCur = engine.cursor;
    var preRoute = engine.getVar("route");
    var preText = dlgMgr.fullText;
    [ "{bad json ::: corrupted" ].save(saveMgr.getSlotPath("slot_11"));
    var badLoad = saveMgr.loadSlot("slot_11");
    _a("T15.CorruptSaveTolerance",
       !badLoad && saveMgr.lastErrorCode == "corrupt" &&
       engine.cursor == preCur && engine.getVar("route") == preRoute && dlgMgr.fullText == preText,
       "code=" + saveMgr.lastErrorCode + " liveCursorUnchanged=" + (engine.cursor == preCur));

    // === T16: Incompatible schemaVersion tolerance ===
    var badVerJson = "{\"saveSchemaVersion\":999,\"slotId\":\"slot_12\",\"storyId\":\"demo\",\"storyTitle\":\"未来版本\",\"savedAt\":\"2099-01-01 00:00:00\",\"engine\":{\"cursor\":0}}";
    [ badVerJson ].save(saveMgr.getSlotPath("slot_12"));
    var verLoad = saveMgr.loadSlot("slot_12");
    _a("T16.IncompatibleVersionTolerance",
       !verLoad && saveMgr.lastErrorCode == "incompatible_version" &&
       engine.cursor == preCur && engine.getVar("route") == preRoute,
       "code=" + saveMgr.lastErrorCode);

    // === T17: Interrupted write protection ===
    saveMgr.saveSlot("slot_02", "原始完整存档内容");
    var origMeta2 = saveMgr.getSlotMeta("slot_02");
    saveMgr.simulateWriteFailure = true;
    var failSave = saveMgr.saveSlot("slot_02", "中断写入不应覆盖");
    var afterMeta2 = saveMgr.getSlotMeta("slot_02");
    _a("T17.InterruptedWriteProtection",
       !failSave && saveMgr.lastErrorCode == "write_failed" &&
       afterMeta2.exists && afterMeta2.status == "ok" &&
       afterMeta2.caption == origMeta2.caption && afterMeta2.cursor == origMeta2.cursor,
       "code=" + saveMgr.lastErrorCode + " captionKept=" + afterMeta2.caption);

    // === UI Visual Verification Screenshots (Save panel + Load Confirm) ===
    _o("  [DBG] calling listAllSlots...");
    var allSlots = saveMgr.listAllSlots();
    _o("  [DBG] calling openSavePanel...");
    ui.openSavePanel("save", allSlots, %[]);
    // Verify thumbnail captured while Save panel is open excludes the Save panel!
    saveMgr.saveSlot("slot_08");
    var th8 = new Layer(global.kag, global.kag.fore.base);
    th8.visible = false;
    th8.loadImages(saveMgr.getThumbPath("slot_08"));
    var pPanelTop = th8.getMainPixel(160, 10); // save panel header is dark #171117; CG top is bright sky/scene
    invalidate th8;
    _o("  [INFO] Thumb excluded save panel check pixel(160,10)=0x" + "%06x".sprintf(pPanelTop));
    adapter.captureStageBmp(_s5ShotDir + "shot_s5_01_save_panel.bmp");
    ui.openConfirm("确定覆盖 SLOT 01 吗？", "slot_01");
    adapter.captureStageBmp(_s5ShotDir + "shot_s5_02_load_confirm.bmp");
    ui.closeSavePanel();

    // === T19: Continuous 10x Save/Load stress + Resource cleanup ===
    var allocBeforeStress = adapter.getStats().allocCount;
    var stressOk = true;
    for (var k = 0; k < 10; k++) {
        if (!saveMgr.saveSlot("slot_03")) stressOk = false;
        if (!saveMgr.loadSlot("slot_03")) stressOk = false;
    }
    var allocAfterStress = adapter.getStats().allocCount;
    _o("  [INFO] 10x save/load stress ok=" + stressOk + " alloc=" + allocBeforeStress + "->" + allocAfterStress);

    // Prepare clean persistent slots for T18 (Fresh Steam Restart Verification!):
    //   slot_01 = Murasame route (slot_07 data), quick = Yoshino CG (slot_06 data)
    saveMgr.loadSlot("slot_07");
    saveMgr.saveSlot("slot_01");
    saveMgr.loadSlot("slot_06");
    saveMgr.quickSave();
    // Keep exact expectations logged for restart test:
    _o("  [INFO] T18 fixtures prepared: slot_01=Murasame(cursor=" + mCursor + ",hist=" + mHistCount + "), quick=YoshinoCG(cursor=" + cgCursor + ",hist=" + cgHistCount + ")");

    // Dispose all subsystems cleanly
    global._s5SaveMgr = void; global._s5ChoiceBridge = void;
    saveMgr.dispose();
    engine.stop();
    waitMgr.dispose();
    audioMgr.dispose();
    choiceMgr.dispose();
    dlgMgr.dispose();
    charMgr.dispose();
    sceneMgr.dispose();
    origAdapter.dispose();
    var stClean = adapter.getStats();
    adapter.dispose();
    var stPost = adapter.getStats();
    _a("T19.StressAndFullCleanup",
       stressOk && allocAfterStress == allocBeforeStress &&
       stClean.allocCount == stClean.freeCount && stClean.activeCount == 0 &&
       waitMgr.getActiveCount() == 0 && !stPost.rootAlive,
       "stressAlloc=" + allocBeforeStress + "->" + allocAfterStress + " alloc=" + stClean.allocCount + " free=" + stClean.freeCount + " active=" + stClean.activeCount);

    // === T20: Original Title Screen & BGM volume restored ===
    var baseChildAfter = kag.fore.base.children.count;
    _a("T20.OriginalTitleRestored",
       baseChildAfter == baseChildBefore && kag.bgm.volume == origKagBgmVol,
       "baseChildren=" + baseChildBefore + "->" + baseChildAfter + " bgmVol=" + kag.bgm.volume);

    _o("=== SUMMARY: PASS=" + _s5Pass + " FAIL=" + _s5Fail + " ===");
    try { _s5Log.save(_s5Root + "diagnostics/stage4_step5_save_test.log"); } catch (e) {}
    try { global.kag.closeByScript(%[ask: false]); } catch (e) {}
}

function _tick() {
    _s5Ticks++;
    if (_s5Done) { if (_s5Timer !== void) _s5Timer.enabled = false; return; }
    if (typeof global.kag != "undefined" && global.kag !== void && global.kag !== null && _s5Ticks >= 10) {
        try { _runAll(); } catch (e) {
            _o("UNCAUGHT ERR=" + e.message);
            try { _s5Log.save(_s5Root + "diagnostics/stage4_step5_save_test.log"); } catch (e2) {}
            try { global.kag.closeByScript(%[ask: false]); } catch (e3) {}
        }
        if (_s5Timer !== void) _s5Timer.enabled = false;
    }
}

try { Scripts.execStorage("startup.tjs"); } catch (e) {}
try { _s5Timer = new Timer(_tick, ""); _s5Timer.interval = 400; _s5Timer.enabled = true; } catch (e) {}
"""

RESTART_SRC = r"""// Phase 4-5 Live Steam Test Suite (Run 2: T18 Post-Restart Full Recovery Verification)
var _s5Log = [];
var _s5Pass = 0;
var _s5Fail = 0;
var _s5Done = false;
var _s5Timer = void;
var _s5Ticks = 0;
var _s5Root = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/";
""" + COMMON_HELPER + r"""
function _runRestart() {
    if (_s5Done) return;
    _s5Done = true;
    _o("=== STAGE 4 STEP 5 POST-RESTART RECOVERY TEST (T18) ===");
    _o("Engine: " + System.versionString + " | Res: " + kag.scWidth + "x" + kag.scHeight);

    var baseChildBefore = kag.fore.base.children.count;
    var origKagBgmVol = kag.bgm.volume;

    var ns = new _S5Logger();
    global.SenrenCustomMod = ns;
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
        "engine/OriginalUiRenderer.tjs",
        "engine/SaveManager.tjs"
    ];
    for (var i = 0; i < files.count; i++) Scripts.execStorage(_s5Root + files[i]);

    var adapter = new ns.RenderAdapterClass(ns);
    adapter.init();
    var waitMgr = new ns.WaitManagerClass(ns);
    var audioMgr = new ns.AudioManagerClass(ns, waitMgr);
    audioMgr.muteOriginalGameBgm();
    var origAdapter = new ns.OriginalAssetAdapterClass(ns);
    var uiFont = origAdapter.getNativeUiFontFace();
    var reg = new ns.CommandRegistryClass(ns);
    var engine = new ns.StoryEngineClass(reg, ns);
    engine.attachWaitManager(waitMgr);
    var sceneMgr = new ns.SceneManagerClass(adapter, ns, origAdapter, waitMgr);
    var charMgr = new ns.CharacterManagerClass(adapter, ns, origAdapter);
    sceneMgr.attachCharacterManager(charMgr);
    var ui = new ns.OriginalUiDialogueRendererClass(adapter, uiFont, ns);
    var dlgMgr = new ns.DialogueManagerClass(adapter, ns, ui);
    dlgMgr.attachAudioManager(audioMgr);
    var choiceMgr = new ns.ChoiceManagerClass(adapter, uiFont, ns);
    var saveMgr = new ns.SaveManagerClass(ns);
    saveMgr.attach(%[
        "engine" => engine, "adapter" => adapter, "sceneMgr" => sceneMgr,
        "charMgr" => charMgr, "audioMgr" => audioMgr, "dlgMgr" => dlgMgr,
        "choiceMgr" => choiceMgr, "waitMgr" => waitMgr, "uiRenderer" => ui
    ]);
    waitMgr.registerCommands(reg);
    audioMgr.registerCommands(reg);
    sceneMgr.registerCommands(reg);
    charMgr.registerCommands(reg);
    dlgMgr.registerCommands(reg);

    // Load story metadata (WITHOUT starting from cursor 0)
    engine.loadStoryFromFile(_s5Root + "stories/demo/story.json", _s5Root + "stories/demo/");

    // T18a: Recover Murasame route from slot_01 after full Steam restart
    var r1Ok = saveMgr.loadSlot("slot_01");
    if (audioMgr.bgmBuf !== void && isvalid audioMgr.bgmBuf) audioMgr.bgmBuf.volume = 0;
    _a("T18a.RestartLoadMurasameSlot01",
       r1Ok && engine.getVar("route") == "murasame" &&
       engine.getVar("affection_murasame") == 2 &&
       sceneMgr.currentSrc == "街_甘味処A.png" &&
       audioMgr.bgmRawSrc == "BGM04.opus" &&
       audioMgr.bgmState == "playing" &&
       charMgr.getCharacterState("murasame").visible &&
       dlgMgr.fullText.indexOf("抹茶白玉") >= 0 &&
       dlgMgr.history.count > 0,
       "route=" + engine.getVar("route") + " bg=" + sceneMgr.currentSrc + " bgm=" + audioMgr.bgmRawSrc + " hist=" + dlgMgr.history.count);

    // T18b: Recover Yoshino CG scene from quick slot after full Steam restart
    var r2Ok = saveMgr.quickLoad();
    if (audioMgr.bgmBuf !== void && isvalid audioMgr.bgmBuf) audioMgr.bgmBuf.volume = 0;
    _a("T18b.RestartLoadYoshinoCgQuick",
       r2Ok && engine.getVar("route") == "yoshino" &&
       engine.getVar("affection_yoshino") == 3 &&
       sceneMgr.currentSrc == "ev101a.pimg" &&
       sceneMgr.currentDiff == "Aa" &&
       sceneMgr.currentIsCg &&
       dlgMgr.fullText.indexOf("你总是这么让人安心") >= 0 &&
       dlgMgr.history.count > 0,
       "route=" + engine.getVar("route") + " cg=" + sceneMgr.currentSrc + " hist=" + dlgMgr.history.count);

    // T18c: Verify corrupt slot_11 and incompatible slot_12 remain safely rejected after restart
    var bad11 = saveMgr.loadSlot("slot_11");
    var bad12 = saveMgr.loadSlot("slot_12");
    _a("T18c.RestartInvalidSlotsSafe",
       !bad11 && !bad12 && sceneMgr.currentSrc == "ev101a.pimg",
       "s11=" + saveMgr.lastErrorCode);

    // Full cleanup & title verify
    global._s5SaveMgr = void; global._s5ChoiceBridge = void;
    saveMgr.dispose();
    engine.stop();
    waitMgr.dispose();
    audioMgr.dispose();
    choiceMgr.dispose();
    dlgMgr.dispose();
    charMgr.dispose();
    sceneMgr.dispose();
    origAdapter.dispose();
    var stClean = adapter.getStats();
    adapter.dispose();
    _a("T18d.RestartCleanupAndTitle",
       stClean.allocCount == stClean.freeCount && stClean.activeCount == 0 &&
       kag.fore.base.children.count == baseChildBefore && kag.bgm.volume == origKagBgmVol,
       "alloc=" + stClean.allocCount + " free=" + stClean.freeCount + " baseChildren=" + baseChildBefore + "->" + kag.fore.base.children.count);

    _o("=== SUMMARY: PASS=" + _s5Pass + " FAIL=" + _s5Fail + " ===");
    try { _s5Log.save(_s5Root + "diagnostics/stage4_step5_restart_test.log"); } catch (e) {}
    try { global.kag.closeByScript(%[ask: false]); } catch (e) {}
}

function _tick() {
    _s5Ticks++;
    if (_s5Done) { if (_s5Timer !== void) _s5Timer.enabled = false; return; }
    if (typeof global.kag != "undefined" && global.kag !== void && global.kag !== null && _s5Ticks >= 10) {
        try { _runRestart(); } catch (e) {
            _o("UNCAUGHT ERR=" + e.message);
            try { _s5Log.save(_s5Root + "diagnostics/stage4_step5_restart_test.log"); } catch (e2) {}
            try { global.kag.closeByScript(%[ask: false]); } catch (e3) {}
        }
        if (_s5Timer !== void) _s5Timer.enabled = false;
    }
}

try { Scripts.execStorage("startup.tjs"); } catch (e) {}
try { _s5Timer = new Timer(_tick, ""); _s5Timer.interval = 400; _s5Timer.enabled = true; } catch (e) {}
"""

(DIAG / "test_stage4_step5_save.tjs").write_bytes(b"\xff\xfe" + SAVE_SRC.encode("utf-16-le"))
(DIAG / "test_stage4_step5_restart.tjs").write_bytes(b"\xff\xfe" + RESTART_SRC.encode("utf-16-le"))
print("Generated test_stage4_step5_save.tjs and test_stage4_step5_restart.tjs (UTF-16LE BOM)")
