#!/usr/bin/env python3
"""Generate test_stage4_step3.tjs (UTF-16LE BOM) covering ALL 16 required tests + 100x stress + UI screenshots."""
from pathlib import Path

TJS_CODE = r'''// Phase 4 Step 3 Full Live Steam Suite (16 Required Tests + 100x Stress + Official UI Screenshots)
var _s3Log = [];
var _s3Pass = 0;
var _s3Fail = 0;
var _s3Done = false;
var _s3Timer = void;
var _s3Ticks = 0;
var _s3Root = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/";
var _s3ShotDir = _s3Root + "diagnostics/shots_step3/";

function _o(s) { _s3Log.add(s); }
function _a(name, cond, detail = "") {
    if (cond) { _s3Pass++; _o("[PASS] " + name + (detail != "" ? (" | " + detail) : "")); }
    else { _s3Fail++; _o("[FAIL] " + name + (detail != "" ? (" | " + detail) : "")); }
}

class _S3Logger {
    var root = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/";
    var CommandRegistryClass = void;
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
    var OriginalUiDialogueRendererClass = void;
    function _S3Logger() {}
    function log(lv, msg) { _o("  [" + lv + "] " + msg); }
    function logInfo(msg) { log("INFO", msg); }
    function logWarn(msg) { log("WARN", msg); }
    function logError(msg) { log("ERROR", msg); }
}

class _CbCounter {
    var count = 0;
    var last = "";
    function _CbCounter() {}
    function onDone(p = void) { count++; last = "" + p; }
}

class _NodeCounter {
    var count = 0;
    function _NodeCounter() {}
    function handle(eng, node) { count++; return "continue"; }
}

function _runAll() {
    if (_s3Done) return;
    _s3Done = true;
    _o("=== PHASE 4 STEP 3 LIVE TEST SUITE (16 TESTS + 100x STRESS + OFFICIAL UI) ===");
    _o("Engine: " + System.versionString + " | Res: " + kag.scWidth + "x" + kag.scHeight);

    var ns = new _S3Logger();
    global.SenrenCustomMod = ns;

    var baseChildBefore = kag.fore.base.children.count;
    var origKagBgmVol = kag.bgm.volume;

    var files = [
        "bootstrap/loader.tjs",
        "engine/CommandRegistry.tjs",
        "engine/StoryEngine.tjs",
        "engine/WaitManager.tjs",
        "engine/AudioManager.tjs",
        "engine/RenderAdapter.tjs",
        "engine/OriginalAssetAdapter.tjs",
        "engine/SceneManager.tjs",
        "engine/CharacterManager.tjs",
        "engine/DialogueManager.tjs",
        "engine/OriginalUiRenderer.tjs"
    ];
    for (var i = 0; i < files.count; i++) Scripts.execStorage(_s3Root + files[i]);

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

    wm.registerCommands(reg);
    am.registerCommands(reg);
    scene.registerCommands(reg);
    chars.registerCommands(reg);
    dlg.registerCommands(reg);

    // Load formal 6-act Demo story JSON to verify schema validity
    var demoLoaded = eng.loadStoryFromFile(_s3Root + "stories/demo/story.json", _s3Root + "stories/demo/");
    _a("Pre.LoadFormal6ActDemo", demoLoaded && eng.script.count >= 25, "nodes=" + eng.script.count);

    // TEST 1: BGM Play
    var b1Ok = am.playBgm("BGM01.opus", %[ "volume" => 0, "loop" => true ]);
    var bi1 = am.getBgmInfo();
    _a("Test01.BGMPlay", b1Ok && bi1.state == "playing" && bi1.totalMs > 0, "src=BGM01.opus totalMs=" + bi1.totalMs + " freq=" + bi1.frequency);

    // TEST 2: BGM Switch (smooth cross-switch)
    var swOk = am.switchBgm("BGM04.opus", 180, %[ "volume" => 0, "loop" => true ]);
    var bi2 = am.getBgmInfo();
    _a("Test02.BGMSwitch", swOk && bi2.src == "BGM04.opus" && bi2.totalMs > 0 && am.fadeActive, "src=BGM04.opus totalMs=" + bi2.totalMs);

    // TEST 3: BGM Volume Adjustment
    am.setBgmVolume(40, 0);
    var v40 = am.getBgmInfo().volumeRaw;
    am.setBgmVolume(80, 0);
    var v80 = am.getBgmInfo().volumeRaw;
    am.setBgmVolume(0, 0);
    _a("Test03.BGMVolumeAdjust", v40 == 40000 && v80 == 80000, "40%=" + v40 + " 80%=" + v80);

    // TEST 4: Multi-SE Concurrent Play + targeted stop
    var s1 = am.playSe("sound/▽ドア開ける／玄関（引き戸）.ogg", %[ "id" => "se_door", "volume" => 0 ]);
    var s2 = am.playSe("sound/★刀／抜く.ogg", %[ "id" => "se_blade", "volume" => 0 ]);
    var s3 = am.playSe("sound/≪エフェクト10.ogg", %[ "id" => "se_fx", "volume" => 0 ]);
    var c3 = am.getActiveSeCount();
    am.stopSe("se_blade");
    var c2 = am.getActiveSeCount();
    am.stopAllSe();
    _a("Test04.SEConcurrent", s1 != "" && s2 != "" && s3 != "" && c3 == 3 && c2 == 2, "concurrent=" + c3 + " afterStop=" + c2);

    // TEST 5: Yoshino Voice Play
    var yvCb = new _CbCounter();
    var yvOk = am.playVoice("yos001_001.ogg", %[ "character" => "yoshino", "volume" => 0, "onComplete" => yvCb ]);
    var yvi = am.getVoiceInfo();
    _a("Test05.YoshinoVoicePlay", yvOk && yvi.state == "playing" && yvi.totalMs == 3042, "totalMs=" + yvi.totalMs);

    // TEST 7: Voice Skip (tests early skip right after Yoshino voice started)
    var skOk = am.skipVoice();
    _a("Test07.VoiceSkip", skOk && am.voiceState == "skipped" && yvCb.count == 1 && yvCb.last == "skipped", "state=" + am.voiceState + " cb=" + yvCb.last);

    // TEST 6: Murasame Voice Play
    var mvOk = am.playVoice("mur001_001.ogg", %[ "character" => "murasame", "volume" => 0 ]);
    var mvi = am.getVoiceInfo();
    _a("Test06.MurasameVoicePlay", mvOk && mvi.state == "playing" && mvi.totalMs == 3872, "totalMs=" + mvi.totalMs);
    am.stopVoice(false);

    // Setup scene + heroines + OFFICIAL UI (window_cn.pimg!)
    scene.handleBackground(eng, %[ "type" => "background", "source" => "original", "src" => "神社_境内B.png" ]);
    chars.handleCharacter(eng, %[ "type" => "character", "charId" => "yoshino", "action" => "show", "pos" => "left", "dress" => "miko", "expression" => "normal" ]);
    chars.handleCharacter(eng, %[ "type" => "character", "charId" => "murasame", "action" => "show", "pos" => "right", "dress" => "katana", "expression" => "smile" ]);
    dlg.handleSay(eng, %[ "type" => "say", "charId" => "yoshino", "speaker" => "朝武芳乃", "speed" => 0,
                          "text" => "此刻你看到的是直接复用原版 uipsd/cn/window_cn.pimg 对话框、点击图标与思源黑体 Medium 的完整界面！" ]);
    adapter.captureStageBmp(_s3ShotDir + "shot_s3_01_orig_ui.bmp");

    // TEST 8: Background fade_out & fade_in (capture mid-fade!)
    dlg.hide();
    scene.startTransition("fade_out", 400, %[ "easing" => "linear" ]);
    scene.stepTransitionManual(200);
    var fxMidOut = adapter.getLayer("__fx_overlay__").opacity;
    adapter.captureStageBmp(_s3ShotDir + "shot_s3_02_fade_mid.bmp");
    scene.stepTransitionManual(250);
    var fxEndOut = adapter.getLayer("__fx_overlay__").opacity;
    scene.startTransition("fade_in", 400, %[ "easing" => "linear" ]);
    scene.stepTransitionManual(450);
    var fxEndIn = adapter.getLayer("__fx_overlay__").opacity;
    _a("Test08.FadeOutIn", fxMidOut > 100 && fxMidOut < 160 && fxEndOut == 255 && fxEndIn == 0,
       "midOut=" + fxMidOut + " endOut=" + fxEndOut + " endIn=" + fxEndIn);

    // TEST 9: Background crossfade (capture mid-blend!)
    scene.handleBackground(eng, %[ "type" => "background", "source" => "original", "src" => "街_甘味処A.png", "transition" => "crossfade", "duration" => 600 ]);
    scene.stepTransitionManual(300);
    var cfMid = adapter.getLayer("__bg_front__").opacity;
    adapter.captureStageBmp(_s3ShotDir + "shot_s3_03_crossfade_mid.bmp");
    scene.stepTransitionManual(350);
    var cfDone = !scene.inTransition;
    _a("Test09.Crossfade", cfMid > 80 && cfMid < 180 && cfDone, "midOpacity=" + cfMid + " finished=" + cfDone);

    // TEST 10: Screen shake (capture displaced frame & verify exact (0,0) snap-back!)
    scene.startTransition("shake", 400, %[ "intensity" => 28 ]);
    scene.stepTransitionManual(50);
    var blShake = adapter.getLayer("__bg_back__");
    var shakeMoved = (blShake.left != 0 || blShake.top != 0);
    adapter.captureStageBmp(_s3ShotDir + "shot_s3_04_shake_mid.bmp");
    scene.stepTransitionManual(400);
    var shakeRestored = (blShake.left == 0 && blShake.top == 0);
    _a("Test10.ScreenShake", shakeMoved && shakeRestored, "moved=" + shakeMoved + " restored=(" + blShake.left + "," + blShake.top + ")");

    // Official CG + Official UI shot
    chars.hideAll();
    scene.handleBackground(eng, %[ "type" => "background", "source" => "original", "src" => "ev101a.pimg", "isCg" => true, "diff" => "Aa", "fit" => "cover" ]);
    dlg.handleNarrate(eng, %[ "type" => "narrate", "speed" => 0, "text" => "原版全屏事件 CG（ev101a.pimg）搭配原版对话框与点击图标展示。" ]);
    adapter.captureStageBmp(_s3ShotDir + "shot_s3_05_cg_ui.bmp");

    // Official Backlog viewer shot
    ui.openBacklog(dlg.history);
    adapter.captureStageBmp(_s3ShotDir + "shot_s3_06_backlog.bmp");
    ui.closeBacklog();

    // TEST 11 - 14: WaitManager (timeout, pause, resume, cancel/skip, zero duplicate node exec)
    var mark = new _NodeCounter();
    reg.register("s3mark", mark.handle);
    eng.loadStoryFromData(%[
        "id" => "s3_wait_test",
        "script" => [
            %[ "type" => "s3mark" ],
            %[ "type" => "wait", "mode" => "timeout", "duration" => 300, "skippable" => true ],
            %[ "type" => "s3mark" ],
            %[ "type" => "end", "endingId" => "ok" ]
        ]
    ], "");
    eng.start();
    var wId = wm.taskOrder[0];
    wm.stepManual(100);
    _a("Test11.TimedWaitActive", eng.state == "waiting" && mark.count == 1 && wm.getRemainingMs(wId) == 200, "rem=" + wm.getRemainingMs(wId));

    eng.pause();
    wm.stepManual(500);
    _a("Test12.WaitPausedFreezes", eng.state == "paused" && mark.count == 1 && wm.getRemainingMs(wId) == 200, "rem=" + wm.getRemainingMs(wId));

    eng.resume();
    wm.stepManual(250);
    _a("Test13.WaitResumeCompletesOnce", eng.state == "ended" && mark.count == 2, "state=" + eng.state + " marks=" + mark.count);

    var cCb = new _CbCounter();
    var cId = wm.waitTimeout(2000, cCb, %[ "skippable" => true ]);
    wm.cancel(cId, "early_cancel");
    wm.stepManual(3000);
    _a("Test14.EarlyCancelWait", cCb.count == 0 && wm.getActiveCount() == 0, "cbCount=" + cCb.count);

    // 100x Stress Check: Audio SE + Transitions zero layer leak!
    var allocBeforeStress = adapter.getStats().allocCount;
    for (var k = 0; k < 100; k++) {
        scene.startTransition((k % 2 == 0) ? "fade_in" : "flash", 50, %[]);
        scene.interruptTransition(true, false);
    }
    var allocAfterStress = adapter.getStats().allocCount;
    _a("Stress.100xTransitionsNoLeak", allocAfterStress == allocBeforeStress, "alloc=" + allocBeforeStress + "->" + allocAfterStress);

    // TEST 15: ESC Exit Cancels All Async Tasks & Frees All Layers
    wm.waitTimeout(10000, new _CbCounter());
    wm.waitClick(new _CbCounter());
    am.playBgm("BGM01.opus", %[ "volume" => 0 ]);
    am.playSe("sound/★刀／抜く.ogg", %[ "volume" => 0 ]);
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
    _a("Test15.EscFullCleanup",
       wm.getActiveCount() == 0 && am.getActiveSeCount() == 0 && am.bgmBuf === void &&
       stClean.allocCount == stClean.freeCount && stClean.activeCount == 0 && !stPost.rootAlive,
       "wm=" + wm.getActiveCount() + " alloc=" + stClean.allocCount + " free=" + stClean.freeCount + " active=" + stClean.activeCount);

    // TEST 16: Original Title Screen & BGM Volume Restored
    var baseChildAfter = kag.fore.base.children.count;
    _a("Test16.RestoreOriginalTitle",
       baseChildAfter == baseChildBefore && kag.bgm.volume == origKagBgmVol,
       "baseChildren=" + baseChildBefore + "->" + baseChildAfter + " bgmVol=" + kag.bgm.volume);

    _o("=== SUMMARY: PASS=" + _s3Pass + " FAIL=" + _s3Fail + " ===");
    try { _s3Log.save(_s3Root + "diagnostics/stage4_step3_test.log"); } catch (e) {}
    try { global.kag.closeByScript(%[ask: false]); } catch (e) {}
}

function _tick() {
    _s3Ticks++;
    if (_s3Done) { if (_s3Timer !== void) _s3Timer.enabled = false; return; }
    if (typeof global.kag != "undefined" && global.kag !== void && global.kag !== null && _s3Ticks >= 10) {
        try { _runAll(); } catch (e) {
            _o("UNCAUGHT ERR=" + e.message);
            try { _s3Log.save(_s3Root + "diagnostics/stage4_step3_test.log"); } catch (e2) {}
            try { global.kag.closeByScript(%[ask: false]); } catch (e3) {}
        }
        if (_s3Timer !== void) _s3Timer.enabled = false;
    }
}

try { Scripts.execStorage("startup.tjs"); } catch (e) {}
try { _s3Timer = new Timer(_tick, ""); _s3Timer.interval = 400; _s3Timer.enabled = true; } catch (e) {}
'''
out = Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod\diagnostics\test_stage4_step3.tjs")
out.write_bytes(b"\xff\xfe" + TJS_CODE.replace("\r\n", "\n").encode("utf-16le"))
print(f"Wrote {out} ({out.stat().st_size} bytes)")
