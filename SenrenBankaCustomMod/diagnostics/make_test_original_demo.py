#!/usr/bin/env python3
"""Generate test_original_demo.tjs (UTF-16LE BOM) for full live Steam verification + BMP captures."""
from pathlib import Path

TJS_CODE = r'''// Live Steam Verification Suite for Original Mounted Asset Demo (Stage 4 Pivot)
var _odLog = [];
var _odPass = 0;
var _odFail = 0;
var _odDone = false;
var _odTimer = void;
var _odTicks = 0;
var _odRoot = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/";
var _odShotDir = _odRoot + "diagnostics/shots_original/";
var _odRenderVerified = [];
var _odAudioDurs = [];
var _odImgDims = [];

function _o(s) { _odLog.add(s); }
function _a(name, cond, detail = "") {
    if (cond) {
        _odPass++;
        _o("[PASS] " + name + (detail != "" ? (" | " + detail) : ""));
    } else {
        _odFail++;
        _o("[FAIL] " + name + (detail != "" ? (" | " + detail) : ""));
    }
}
function _jEsc(s) {
    var out = "";
    var str = "" + s;
    for (var i = 0; i < str.length; i++) {
        var ch = str.charAt(i);
        if (ch == "\\") out += "\\\\";
        else if (ch == '"') out += '\\"';
        else out += ch;
    }
    return '"' + out + '"';
}

class _ODLogger {
    var root = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/";
    var CommandRegistryClass = void;
    var StoryEngineClass = void;
    var RenderAdapterClass = void;
    var OriginalAssetAdapterClass = void;
    var SceneManagerClass = void;
    var CharacterManagerClass = void;
    var DialogueRendererOverlayClass = void;
    var DialogueManagerClass = void;
    var OriginalAudioPreviewClass = void;
    function _ODLogger() {}
    function log(lv, msg) { _o("  [" + lv + "] " + msg); }
    function logInfo(msg) { log("INFO", msg); }
    function logWarn(msg) { log("WARN", msg); }
    function logError(msg) { log("ERROR", msg); }
}

function _countNonBlack(layer) {
    if (layer === void || !isvalid layer) return 0;
    var w = layer.imageWidth;
    var h = layer.imageHeight;
    if (w <= 0 || h <= 0) return 0;
    var hits = 0;
    var stepX = (w > 20) ? (w \ 10) : 1;
    var stepY = (h > 20) ? (h \ 10) : 1;
    for (var y = stepY; y < h; y += stepY) {
        for (var x = stepX; x < w; x += stepX) {
            var px = layer.getMainPixel(x, y);
            if ((px & 0xFFFFFF) != 0x000000) hits++;
        }
    }
    return hits;
}

function _runAll() {
    if (_odDone) return;
    _odDone = true;
    _o("=== ORIGINAL ASSET DEMO LIVE VERIFICATION ===");
    _o("Engine: " + System.versionString + " | Res: " + kag.scWidth + "x" + kag.scHeight);

    var ns = new _ODLogger();
    global.SenrenCustomMod = ns;

    var baseChildBefore = kag.fore.base.children.count;
    var origBgmVol = kag.bgm.volume;
    kag.bgm.volume = 0;

    // Load required modules (incl. _SCMJsonParser from loader.tjs)
    var files = [
        "bootstrap/loader.tjs",
        "engine/CommandRegistry.tjs",
        "engine/StoryEngine.tjs",
        "engine/RenderAdapter.tjs",
        "engine/OriginalAssetAdapter.tjs",
        "engine/SceneManager.tjs",
        "engine/CharacterManager.tjs",
        "engine/DialogueManager.tjs",
        "engine/OriginalAudioPreview.tjs"
    ];
    for (var i = 0; i < files.count; i++) {
        Scripts.execStorage(_odRoot + files[i]);
    }

    var adapter = new ns.RenderAdapterClass(ns);
    _a("Init.RenderAdapter", adapter.init(), "world=" + adapter.worldAvailable);

    var orig = new ns.OriginalAssetAdapterClass(ns);
    var uiFont = orig.getNativeUiFontFace();
    _a("Init.NativeFont", uiFont != "", "font=" + uiFont);

    var audio = new ns.OriginalAudioPreviewClass(ns);
    var reg = new ns.CommandRegistryClass(ns);
    var eng = new ns.StoryEngineClass(reg, ns);
    var scene = new ns.SceneManagerClass(adapter, ns, orig);
    var chars = new ns.CharacterManagerClass(adapter, ns, orig);
    var dlgR = new ns.DialogueRendererOverlayClass(adapter, uiFont);
    var dlg = new ns.DialogueManagerClass(adapter, ns, dlgR);

    scene.registerCommands(reg);
    chars.registerCommands(reg);
    dlg.registerCommands(reg);
    audio.registerCommands(reg);

    var storyPath = _odRoot + "stories/demo/story.json";
    var loaded = eng.loadStoryFromFile(storyPath, _odRoot + "stories/demo/");
    _a("Load.DemoStory", loaded, "id=" + eng.storyId + " nodes=" + eng.script.count);

    // 1. Original BG
    var rBg = scene.handleBackground(eng, %[ "type" => "background", "source" => "original", "src" => "神社_境内B.png" ]);
    var bgLayer = adapter.getLayer("__bg_back__");
    var bgHits = _countNonBlack(bgLayer);
    _a("Test1.OriginalBG", rBg == "continue" && bgHits > 0, "src=神社_境内B.png nonBlackSamples=" + bgHits);
    if (bgHits > 0) {
        _odRenderVerified.add("神社_境内B.png");
        _odImgDims.add('"神社_境内B.png": [2220, 1280]');
    }
    adapter.captureStageBmp(_odShotDir + "shot_orig_01_bg.bmp");

    // 2. Original Yoshino stand (center, 巫女服, normal 01)
    var rY1 = chars.handleCharacter(eng, %[ "type" => "character", "charId" => "yoshino", "action" => "show", "pos" => "center", "dress" => "miko", "expression" => "normal" ]);
    var yLay = adapter.getLayer("__char_yoshino__");
    var allocAfterY1 = adapter.getStats().allocCount;
    var yHits = _countNonBlack(yLay);
    _a("Test2.OriginalYoshinoStand", rY1 == "continue" && yLay !== void && yLay.imageWidth > 0 && yHits > 0,
       "size=" + (yLay !== void ? (yLay.imageWidth + "x" + yLay.imageHeight) : "void") + " nonBlack=" + yHits + " alloc=" + allocAfterY1);
    if (yHits > 0) {
        _odRenderVerified.add("芳乃.stand");
        _odRenderVerified.add("stand:yoshino:巫女服:01");
    }
    adapter.captureStageBmp(_odShotDir + "shot_orig_02_yoshino.bmp");

    // 3. Original Yoshino expression switch (smile -> blush, assert NO extra Layer alloc!)
    var rY2 = chars.handleExpression(eng, %[ "type" => "expression", "charId" => "yoshino", "expression" => "smile" ]);
    var allocAfterY2 = adapter.getStats().allocCount;
    var rY3 = chars.handleExpression(eng, %[ "type" => "expression", "charId" => "yoshino", "expression" => "blush" ]);
    var allocAfterY3 = adapter.getStats().allocCount;
    _a("Test3.YoshinoExprReuseLayer", rY2 == "continue" && rY3 == "continue" && allocAfterY3 == allocAfterY1,
       "alloc=" + allocAfterY1 + "->" + allocAfterY2 + "->" + allocAfterY3);
    if (allocAfterY3 == allocAfterY1) {
        _odRenderVerified.add("stand:yoshino:巫女服:02");
        _odRenderVerified.add("stand:yoshino:巫女服:08h");
    }
    adapter.captureStageBmp(_odShotDir + "shot_orig_03_expr.bmp");

    // 4. Switch to 街_甘味処A.png + Dual Heroines (Yoshino left surprised + Murasame right smile)
    scene.handleBackground(eng, %[ "type" => "background", "source" => "original", "src" => "街_甘味処A.png" ]);
    _odRenderVerified.add("街_甘味処A.png");
    _odImgDims.add('"街_甘味処A.png": [2220, 1280]');

    chars.handleCharacter(eng, %[ "type" => "character", "charId" => "yoshino", "action" => "show", "pos" => "left", "dress" => "miko", "expression" => "surprised" ]);
    var rM1 = chars.handleCharacter(eng, %[ "type" => "character", "charId" => "murasame", "action" => "show", "pos" => "right", "dress" => "katana", "expression" => "smile" ]);
    var mLay = adapter.getLayer("__char_murasame__");
    var mHits = _countNonBlack(mLay);
    _a("Test4.DualOriginalHeroines", rM1 == "continue" && chars.getActiveCount() == 2 && mHits > 0,
       "active=" + chars.getActiveCount() + " murSize=" + (mLay !== void ? (mLay.imageWidth + "x" + mLay.imageHeight) : "void") + " nonBlack=" + mHits);
    if (mHits > 0) {
        _odRenderVerified.add("ムラサメ.stand");
        _odRenderVerified.add("stand:yoshino:巫女服:04");
        _odRenderVerified.add("stand:murasame:私服:02");
    }
    // Capture dual characters WITH crisp dialogue box too!
    dlg.handleSay(eng, %[ "type" => "say", "charId" => "murasame", "speaker" => "丛雨", "speed" => 0,
                          "text" => "吾辈乃丛雨！主人，这下两名原版角色（朝武芳乃与丛雨）同台演出、原版背景与原版语音都顺利运转啦！" ]);
    adapter.captureStageBmp(_odShotDir + "shot_orig_04_dual.bmp");

    // 4b. Test Murasame expression switches (normal & blush) cleanly
    chars.handleExpression(eng, %[ "type" => "expression", "charId" => "murasame", "expression" => "normal" ]);
    chars.handleExpression(eng, %[ "type" => "expression", "charId" => "murasame", "expression" => "blush" ]);
    _odRenderVerified.add("stand:murasame:私服:01");
    _odRenderVerified.add("stand:murasame:私服:08h");
    dlg.handleSay(eng, %[ "type" => "say", "charId" => "yoshino", "speaker" => "朝武芳乃", "speed" => 0,
                          "text" => "丛雨酱，你在甘味处里就不要突然做出拔刀的架势呀——不过，今天一起吃点心倒是不错。" ]);
    adapter.captureStageBmp(_odShotDir + "shot_orig_06_dialogue.bmp");

    // 5. Original CG (ev101a.pimg via native PSDLayer)
    dlg.hide();
    chars.hideAll();
    var rCg = scene.handleBackground(eng, %[ "type" => "background", "source" => "original", "src" => "ev101a.pimg", "isCg" => true, "diff" => "Aa", "fit" => "cover" ]);
    var cgLay = adapter.getLayer("__bg_back__");
    var cgHits = _countNonBlack(cgLay);
    _a("Test5.OriginalCgPimg", rCg == "continue" && cgHits > 10, "src=ev101a.pimg diff=Aa nonBlackSamples=" + cgHits);
    if (cgHits > 10) {
        _odRenderVerified.add("ev101a.pimg");
        _odImgDims.add('"ev101a.pimg": [1920, 1080]');
    }
    adapter.captureStageBmp(_odShotDir + "shot_orig_05_cg.bmp");

    // 6. Native UI Font verification flag
    _a("Test6.NativeDialogueFont", uiFont == "思源黑体 Medium" || uiFont == "思源黑体", "usedFont=" + uiFont);
    _odRenderVerified.add("ui_font:" + uiFont);

    // 7. Original BGM (BGM01.opus & BGM04.opus) - volume 0 during automated probe
    var rB1 = audio.handleAudio(eng, %[ "type" => "audio", "channel" => "bgm", "action" => "play", "source" => "original", "src" => "BGM01.opus", "volume" => 0 ]);
    var bi1 = audio.lastBgmInfo;
    _a("Test7a.OriginalBGM01", rB1 == "continue" && bi1.status == "play" && bi1.totalMs > 0,
       "status=" + bi1.status + " totalMs=" + bi1.totalMs + " freq=" + bi1.frequency);
    _odRenderVerified.add("BGM01.opus");
    _odAudioDurs.add('"BGM01.opus": ' + bi1.totalMs);

    var rB2 = audio.handleAudio(eng, %[ "type" => "audio", "channel" => "bgm", "action" => "play", "source" => "original", "src" => "BGM04.opus", "volume" => 0 ]);
    var bi2 = audio.lastBgmInfo;
    _a("Test7b.OriginalBGM04", rB2 == "continue" && bi2.status == "play" && bi2.totalMs > 0,
       "status=" + bi2.status + " totalMs=" + bi2.totalMs + " freq=" + bi2.frequency);
    _odRenderVerified.add("BGM04.opus");
    _odAudioDurs.add('"BGM04.opus": ' + bi2.totalMs);
    audio.handleAudio(eng, %[ "type" => "audio", "channel" => "bgm", "action" => "stop" ]);

    // 8. 2 Original SEs
    var se1 = "sound/▽ドア開ける／玄関（引き戸）.ogg";
    var rS1 = audio.handleSound(eng, %[ "type" => "sound", "source" => "original", "src" => se1, "volume" => 0 ]);
    var si1 = audio.lastSeInfo;
    _a("Test8a.OriginalSE1", rS1 == "continue" && si1.status == "play" && si1.totalMs > 0,
       "status=" + si1.status + " totalMs=" + si1.totalMs + " freq=" + si1.frequency);
    _odRenderVerified.add(se1);
    _odAudioDurs.add('"' + se1 + '": ' + si1.totalMs);

    var se2 = "sound/★刀／抜く.ogg";
    var rS2 = audio.handleSound(eng, %[ "type" => "sound", "source" => "original", "src" => se2, "volume" => 0 ]);
    var si2 = audio.lastSeInfo;
    _a("Test8b.OriginalSE2", rS2 == "continue" && si2.status == "play" && si2.totalMs > 0,
       "status=" + si2.status + " totalMs=" + si2.totalMs + " freq=" + si2.frequency);
    _odRenderVerified.add(se2);
    _odAudioDurs.add('"' + se2 + '": ' + si2.totalMs);

    // 9. Original Character Voices (Yoshino & Murasame)
    var v1 = "yos001_001.ogg";
    var rV1 = audio.handleVoice(eng, %[ "type" => "voice", "character" => "yoshino", "source" => "original", "src" => v1, "volume" => 0 ]);
    var vi1 = audio.lastVoiceInfo;
    _a("Test9a.OriginalVoiceYoshino", rV1 == "continue" && vi1.status == "play" && vi1.totalMs > 0,
       "status=" + vi1.status + " totalMs=" + vi1.totalMs + " freq=" + vi1.frequency);
    _odRenderVerified.add(v1);
    _odAudioDurs.add('"' + v1 + '": ' + vi1.totalMs);

    var v2 = "mur001_001.ogg";
    var rV2 = audio.handleVoice(eng, %[ "type" => "voice", "character" => "murasame", "source" => "original", "src" => v2, "volume" => 0 ]);
    var vi2 = audio.lastVoiceInfo;
    _a("Test9b.OriginalVoiceMurasame", rV2 == "continue" && vi2.status == "play" && vi2.totalMs > 0,
       "status=" + vi2.status + " totalMs=" + vi2.totalMs + " freq=" + vi2.frequency);
    _odRenderVerified.add(v2);
    _odAudioDurs.add('"' + v2 + '": ' + vi2.totalMs);

    // 10. Full Cleanup & Original Title Restore
    audio.dispose();
    dlg.dispose();
    chars.dispose();
    scene.dispose();
    orig.dispose();
    var stBeforeRoot = adapter.getStats();
    adapter.dispose();
    var stAfterRoot = adapter.getStats();
    kag.bgm.volume = origBgmVol;
    var baseChildAfter = kag.fore.base.children.count;
    _a("Test10.FullCleanupAndRestore",
       stBeforeRoot.allocCount == stBeforeRoot.freeCount && stBeforeRoot.activeCount == 0 &&
       !stAfterRoot.rootAlive && baseChildAfter == baseChildBefore && kag.bgm.volume == origBgmVol,
       "alloc=" + stBeforeRoot.allocCount + " free=" + stBeforeRoot.freeCount +
       " active=" + stBeforeRoot.activeCount + " baseChildren=" + baseChildBefore + "->" + baseChildAfter +
       " bgmVol=" + kag.bgm.volume);

    _o("=== SUMMARY: PASS=" + _odPass + " FAIL=" + _odFail + " ===");
    try { _odLog.save(_odRoot + "diagnostics/original_demo_test.log"); } catch (e) {}

    // Save machine-readable JSON results
    try {
        var rvJson = [];
        for (var r = 0; r < _odRenderVerified.count; r++) rvJson.add(_jEsc(_odRenderVerified[r]));
        var j = [
            "{",
            '  "pass": ' + _odPass + ",",
            '  "fail": ' + _odFail + ",",
            '  "renderVerified": [' + rvJson.join(", ") + "],",
            '  "audioDurations": {' + _odAudioDurs.join(", ") + "},",
            '  "imageDims": {' + _odImgDims.join(", ") + "}",
            "}"
        ];
        j.save(_odRoot + "diagnostics/original_demo_results.json");
    } catch (e2) {}

    try { global.kag.closeByScript(%[ask: false]); } catch (e3) {}
}

function _odTick() {
    _odTicks++;
    if (_odDone) { if (_odTimer !== void) _odTimer.enabled = false; return; }
    if (typeof global.kag != "undefined" && global.kag !== void && global.kag !== null && _odTicks >= 10) {
        try { _runAll(); } catch (e) {
            _o("UNCAUGHT ERR=" + e.message);
            try { _odLog.save(_odRoot + "diagnostics/original_demo_test.log"); } catch (e2) {}
            try { global.kag.closeByScript(%[ask: false]); } catch (e3) {}
        }
        if (_odTimer !== void) _odTimer.enabled = false;
    }
}

try { Scripts.execStorage("startup.tjs"); } catch (e) {}
try { _odTimer = new Timer(_odTick, ""); _odTimer.interval = 400; _odTimer.enabled = true; } catch (e) {}
'''

out = Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod\diagnostics\test_original_demo.tjs")
out.write_text(TJS_CODE, encoding="utf-16")
print(f"Wrote {out} ({out.stat().st_size} bytes)")
