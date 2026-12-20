#!/usr/bin/env python3
"""Generate UTF-16LE BOM probe_original_assets.tjs for live Steam runtime verification."""
from pathlib import Path

TJS_CODE = r'''// Read-only live probe for mounted SenrenBanka original assets (Step 1.2)
var _prLog = [];
var _prDone = false;
var _prTimer = void;
var _prTicks = 0;
var _prRoot = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/";
var _prInsp = _prRoot + "diagnostics/inspected/";
var _prJsonLines = [];

function _pOut(s) {
    _prLog.add(s);
}

function _pSafeStr(v) {
    if (v === void) return "void";
    if (v === null) return "null";
    try { return "" + v; } catch (e) { return "<unprintable>"; }
}

function _pJsonEsc(s) {
    var out = "";
    var str = _pSafeStr(s);
    for (var i = 0; i < str.length; i++) {
        var ch = str.charAt(i);
        if (ch == "\\") out += "\\\\";
        else if (ch == '"') out += '\\"';
        else if (ch == "\n") out += "\\n";
        else if (ch == "\r") out += "\\r";
        else if (ch == "\t") out += "\\t";
        else out += ch;
    }
    return '"' + out + '"';
}

function _pExportText(storageName, outFileName) {
    try {
        var ex = Storages.isExistentStorage(storageName);
        if (!ex) {
            _pOut("[EXPORT] MISSING: " + storageName);
            return false;
        }
        var arr = [];
        arr.load(storageName);
        arr.save(_prInsp + outFileName);
        _pOut("[EXPORT] OK: " + storageName + " -> " + outFileName + " (lines=" + arr.count + ")");
        return true;
    } catch (e) {
        _pOut("[EXPORT] ERR: " + storageName + " -> " + e.message);
        return false;
    }
}

function _pTestImage(category, name) {
    var ex = false;
    var placed = "";
    var loadOk = false;
    var w = 0, h = 0, tp = 0;
    var err = "";
    var a0 = -1, ac = -1;
    try {
        ex = Storages.isExistentStorage(name);
        if (ex) {
            try { placed = Storages.getPlacedPath(name); } catch (ep) { placed = "err:" + ep.message; }
            var lay = new Layer(global.kag, global.kag.fore.base);
            lay.visible = false;
            try {
                lay.loadImages(name);
                loadOk = true;
                w = lay.imageWidth;
                h = lay.imageHeight;
                tp = lay.type;
                try {
                    a0 = lay.getMaskPixel(0, 0);
                    ac = lay.getMaskPixel(w \ 2, h \ 2);
                } catch (ea) {}
            } catch (el) {
                err = el.message;
            }
            if (isvalid lay) invalidate lay;
        }
    } catch (e) {
        err = e.message;
    }
    _pOut("[IMG:" + category + "] " + name +
          " | exists=" + ex +
          " | loadOk=" + loadOk +
          " | size=" + w + "x" + h +
          " | type=" + tp +
          " | alpha(0,0)=" + a0 + " alpha(c)=" + ac +
          (placed != "" ? (" | placed=" + placed) : "") +
          (err != "" ? (" | err=" + err) : ""));
    _prJsonLines.add('  {"kind":"image","category":' + _pJsonEsc(category) +
        ',"storage":' + _pJsonEsc(name) +
        ',"exists":' + (ex ? "true" : "false") +
        ',"loadOk":' + (loadOk ? "true" : "false") +
        ',"width":' + w + ',"height":' + h +
        ',"type":' + tp +
        ',"alphaCorner":' + a0 + ',"alphaCenter":' + ac +
        ',"placed":' + _pJsonEsc(placed) +
        ',"error":' + _pJsonEsc(err) + '}');
}

function _pTestAudio(category, name) {
    var ex = false;
    var placed = "";
    var openOk = false;
    var playOk = false;
    var statusStr = "";
    var totalMs = 0;
    var freq = 0;
    var ch = 0;
    var err = "";
    try {
        ex = Storages.isExistentStorage(name);
        if (ex) {
            try { placed = Storages.getPlacedPath(name); } catch (ep) { placed = "err:" + ep.message; }
            var buf = new WaveSoundBuffer(void);
            try {
                buf.open(name);
                openOk = true;
                buf.volume = 0; // silent during automated probe
                buf.looping = false;
                try { totalMs = buf.totalTime; } catch (et) {}
                try { freq = buf.frequency; } catch (ef) {}
                try { ch = buf.channels; } catch (ec) {}
                buf.play();
                statusStr = buf.status;
                playOk = (statusStr == "play");
                buf.stop();
            } catch (ea) {
                err = ea.message;
            }
            if (isvalid buf) invalidate buf;
        }
    } catch (e) {
        err = e.message;
    }
    _pOut("[SND:" + category + "] " + name +
          " | exists=" + ex +
          " | openOk=" + openOk +
          " | playOk=" + playOk +
          " | status=" + statusStr +
          " | totalMs=" + totalMs +
          " | freq=" + freq +
          " | ch=" + ch +
          (placed != "" ? (" | placed=" + placed) : "") +
          (err != "" ? (" | err=" + err) : ""));
    _prJsonLines.add('  {"kind":"audio","category":' + _pJsonEsc(category) +
        ',"storage":' + _pJsonEsc(name) +
        ',"exists":' + (ex ? "true" : "false") +
        ',"openOk":' + (openOk ? "true" : "false") +
        ',"playOk":' + (playOk ? "true" : "false") +
        ',"status":' + _pJsonEsc(statusStr) +
        ',"totalMs":' + totalMs +
        ',"frequency":' + freq +
        ',"channels":' + ch +
        ',"placed":' + _pJsonEsc(placed) +
        ',"error":' + _pJsonEsc(err) + '}');
}

function _pDumpDictSummary(label, d) {
    if (d === void || d === null) {
        _pOut("[META] " + label + " = " + _pSafeStr(d));
        return;
    }
    if (typeof d == "Object") {
        try {
            var arr = [];
            arr.assign(d);
            var keys = [];
            for (var i = 0; i < arr.count && i < 40; i += 2) {
                keys.add(_pSafeStr(arr[i]));
            }
            _pOut("[META] " + label + " keys(" + (arr.count \ 2) + "): " + keys.join(", "));
            return;
        } catch (e) {}
        try {
            _pOut("[META] " + label + " count=" + d.count);
            return;
        } catch (e2) {}
    }
    _pOut("[META] " + label + " (" + typeof d + ") = " + _pSafeStr(d));
}

function _pCheckNativeClasses() {
    var names = [
        "PSB", "PSDLayer", "Pimg", "ImageLayer", "GraphicLayer",
        "DiffImage", "DiffImage2", "StandLayer", "StandInformation",
        "Layer", "WaveSoundBuffer", "Font", "System", "Storages",
        "ImageInfo", "world_object"
    ];
    for (var i = 0; i < names.count; i++) {
        var nm = names[i];
        var t = "undefined";
        try { t = typeof global[nm]; } catch (e) { t = "err"; }
        _pOut("[CLASS] global." + nm + " -> " + t);
    }
    if (typeof global.world_object == "Object" && global.world_object !== void) {
        var wo = global.world_object;
        var wMethods = [
            "getStandFileInfo", "getStandPose", "getImageSource",
            "getImageData", "getImageDiffInfo", "convDressName",
            "updateDiff", "updateFace", "createLayer", "getBaseLayer",
            "getStandInfo", "loadStand"
        ];
        for (var j = 0; j < wMethods.count; j++) {
            var m = wMethods[j];
            _pOut("[WO] world_object." + m + " -> " + typeof wo[m]);
        }
        // Safe read-only metadata calls
        try {
            var sfi = wo.getStandFileInfo("芳乃");
            _pDumpDictSummary("wo.getStandFileInfo('芳乃')", sfi);
        } catch (e1) { _pOut("[WO] getStandFileInfo('芳乃') ERR: " + e1.message); }
        try {
            var sp = wo.getStandPose("芳乃");
            _pDumpDictSummary("wo.getStandPose('芳乃')", sp);
        } catch (e2) { _pOut("[WO] getStandPose('芳乃') ERR: " + e2.message); }
        try {
            var idata = wo.getImageData("ev101a");
            _pDumpDictSummary("wo.getImageData('ev101a')", idata);
        } catch (e3) { _pOut("[WO] getImageData('ev101a') ERR: " + e3.message); }
        try {
            var idata2 = wo.getImageData("ev101a.pimg");
            _pDumpDictSummary("wo.getImageData('ev101a.pimg')", idata2);
        } catch (e4) { _pOut("[WO] getImageData('ev101a.pimg') ERR: " + e4.message); }
        try {
            var isrc = wo.getImageSource("ev101a");
            _pDumpDictSummary("wo.getImageSource('ev101a')", isrc);
        } catch (e5) { _pOut("[WO] getImageSource('ev101a') ERR: " + e5.message); }
        try {
            var idiff = wo.getImageDiffInfo("ev101a");
            _pDumpDictSummary("wo.getImageDiffInfo('ev101a')", idiff);
        } catch (e6) { _pOut("[WO] getImageDiffInfo('ev101a') ERR: " + e6.message); }
    }
    // Check if ev101a.pimg can be loaded via Layer.loadImages or PSBFile
    try {
        _pOut("[CLASS] global.PSBFile -> " + typeof global.PSBFile);
        _pOut("[CLASS] global.PImg -> " + typeof global.PImg);
        _pOut("[CLASS] global.ImageData -> " + typeof global.ImageData);
    } catch (ep) {}
}

function _pInspectUIAndFonts() {
    try {
        var msg0 = global.kag.fore.messages[0];
        _pOut("[UI] kag.fore.messages[0] pos=(" + msg0.left + "," + msg0.top + ") size=" + msg0.width + "x" + msg0.height +
              " hasImage=" + msg0.hasImage + " frameGraphic='" + _pSafeStr(msg0.frameGraphic) + "'");
        _pOut("[UI] msg0.font face='" + msg0.font.face + "' height=" + msg0.font.height + " bold=" + msg0.font.bold);
    } catch (e) {
        _pOut("[UI] msg0 inspect ERR: " + e.message);
    }
    try {
        var lay = new Layer(global.kag, global.kag.fore.base);
        lay.visible = false;
        lay.font.height = 32;
        var sample = "朝武芳乃与丛雨・神社之夜！";
        var faces = [
            "Source Han Sans SC",
            "Source Han Sans SC Regular",
            "SourceHanSansSC-Regular",
            "Source Han Sans JP",
            "Noto Sans CJK SC",
            "Microsoft YaHei",
            "SimHei",
            "__nonexistent_font_xyz__"
        ];
        for (var i = 0; i < faces.count; i++) {
            lay.font.face = faces[i];
            var tw = lay.font.getTextWidth(sample);
            var th = lay.font.getTextHeight(sample);
            _pOut("[FONT] face='" + faces[i] + "' -> tw=" + tw + " th=" + th + " actual='" + lay.font.face + "'");
        }
        if (isvalid lay) invalidate lay;
    } catch (e2) {
        _pOut("[FONT] test ERR: " + e2.message);
    }
    // Check if msgwin / uipsd fonts or standalone images exist
    var uiCandidates = [
        "uipsd/cn/dialog_cn.pimg",
        "uipsd/cn/title_cn.pimg",
        "sysscn/brows_back.png",
        "font/SourceHanSansSC-Regular.otf",
        "main/imagedressmap.txt",
        "main/imagediffmap.csv",
        "main/imagenamemap.csv",
        "main/charvoice.csv",
        "main/standlist.csv"
    ];
    for (var k = 0; k < uiCandidates.count; k++) {
        _pOut("[UICHK] " + uiCandidates[k] + " exists=" + Storages.isExistentStorage(uiCandidates[k]));
    }
    // Dump auto paths
    try {
        _pOut("[PATHS] dataPath=" + System.dataPath + " exePath=" + System.exePath);
        _pOut("[PATHS] Storages.searchPath=" + _pSafeStr(Storages.searchPath));
    } catch (ep) {}
}

function _pRunAll() {
    if (_prDone) return;
    _prDone = true;
    _pOut("=== ORIGINAL ASSET LIVE PROBE ===");
    _pOut("Engine: " + System.versionString + " | Res: " + kag.scWidth + "x" + kag.scHeight);

    // 1. Export plaintext metadata
    _pOut("--- 1. EXPORT METADATA ---");
    _pExportText("芳乃.stand", "yoshino.stand");
    _pExportText("芳乃a_info.txt", "yoshino_a_info.txt");
    _pExportText("芳乃b_info.txt", "yoshino_b_info.txt");
    _pExportText("ムラサメ.stand", "murasame.stand");
    _pExportText("ムラサメa_info.txt", "murasame_a_info.txt");
    _pExportText("ムラサメb_info.txt", "murasame_b_info.txt");
    _pExportText("main/imagedressmap.txt", "imagedressmap.txt");
    _pExportText("main/imagediffmap.csv", "imagediffmap.csv");
    _pExportText("main/imagenamemap.csv", "imagenamemap.csv");
    _pExportText("main/charvoice.csv", "charvoice.csv");
    // Also check if fgimage/ prefix is needed
    _pOut("[CHECK] fgimage/芳乃.stand exists=" + Storages.isExistentStorage("fgimage/芳乃.stand"));
    _pOut("[CHECK] 芳乃.stand exists=" + Storages.isExistentStorage("芳乃.stand"));
    _pOut("[CHECK] 芳乃a_info.txt exists=" + Storages.isExistentStorage("芳乃a_info.txt"));

    // 2. Test Mounted Backgrounds
    _pOut("--- 2. BACKGROUNDS (bgimage.xp3) ---");
    var bgs = [
        "神社_境内A.png", "神社_境内B.png", "神社_境内C.png",
        "神社_神社内A.png", "街_甘味処A.png", "街_甘味処B.png",
        "朝武_リビングA.png", "旅館_客室A.png"
    ];
    for (var i = 0; i < bgs.count; i++) _pTestImage("bg", bgs[i]);

    // 3. Test Mounted CGs
    _pOut("--- 3. CGS (evimage.xp3) ---");
    var cgs = [
        "SD/SD001AA.PNG", "SD001AA.PNG", "SD/SD002AA.PNG", "END_normal.PNG",
        "ev101a.pimg", "ev102a.pimg", "ev301a.pimg", "ev302a.pimg"
    ];
    for (var i = 0; i < cgs.count; i++) _pTestImage("cg", cgs[i]);

    // 4. Test Mounted Character Stand Parts
    _pOut("--- 4. CHARACTER STAND PARTS (fgimage.xp3) ---");
    var fgs = [
        "１芳乃/芳乃a_0_1855.tlg",
        "芳乃a_0_1855.tlg",
        "１芳乃/芳乃a_0_1856.tlg",
        "３ムラサメ/ムラサメa_0_1273.tlg",
        "ムラサメa_0_1273.tlg"
    ];
    for (var i = 0; i < fgs.count; i++) _pTestImage("fg_part", fgs[i]);

    // 5. Check Native Stand / PIMG Classes
    _pOut("--- 5. NATIVE CLASSES & WORLD_OBJECT ---");
    _pCheckNativeClasses();

    // 6. Test Mounted Audio
    _pOut("--- 6. AUDIO (bgm.xp3 / data.xp3>sound / voice.xp3) ---");
    var bgms = ["BGM01.opus", "BGM02.opus", "BGM04.opus", "BGM05.opus", "BGM11.opus"];
    for (var i = 0; i < bgms.count; i++) _pTestAudio("bgm", bgms[i]);

    var ses = [
        "sound/▽ドア開ける／玄関（引き戸）.ogg",
        "▽ドア開ける／玄関（引き戸）.ogg",
        "sound/★刀／抜く.ogg",
        "★刀／抜く.ogg",
        "sound/≪エフェクト10.ogg",
        "sound/SD101.ogg",
        "sound/↓足音／道.ogg"
    ];
    for (var i = 0; i < ses.count; i++) _pTestAudio("se", ses[i]);

    var voices = [
        "yos001_001.ogg", "yos001_002.ogg", "yos001_003.ogg",
        "mur001_001.ogg", "mur001_002.ogg", "mur001_003.ogg"
    ];
    for (var i = 0; i < voices.count; i++) _pTestAudio("voice", voices[i]);

    // 7. Inspect UI & Fonts
    _pOut("--- 7. UI & FONTS ---");
    _pInspectUIAndFonts();

    _pOut("=== PROBE COMPLETE ===");
    try { _prLog.save(_prRoot + "diagnostics/original_asset_probe.log"); } catch (e) {}
    try {
        var jsonOut = [];
        jsonOut.add("[");
        for (var j = 0; j < _prJsonLines.count; j++) {
            jsonOut.add(_prJsonLines[j] + (j < _prJsonLines.count - 1 ? "," : ""));
        }
        jsonOut.add("]");
        jsonOut.save(_prRoot + "diagnostics/original_asset_probe.json");
    } catch (e2) {}

    // Close game cleanly
    try {
        global.kag.closeByScript(%[ask: false]);
    } catch (e3) {
        try { System.exit(0); } catch (e4) {}
    }
}

function _prTick() {
    _prTicks++;
    if (_prDone) {
        if (_prTimer !== void) _prTimer.enabled = false;
        return;
    }
    if (typeof global.kag != "undefined" && global.kag !== void && global.kag !== null && _prTicks >= 10) {
        try {
            _pRunAll();
        } catch (e) {
            _pOut("UNCAUGHT ERR=" + e.message);
            try { _prLog.save(_prRoot + "diagnostics/original_asset_probe.log"); } catch (e2) {}
            try { global.kag.closeByScript(%[ask: false]); } catch (e3) {}
        }
        if (_prTimer !== void) _prTimer.enabled = false;
    }
}

try {
    Scripts.execStorage("startup.tjs");
} catch (e) {
    _pOut("chain ERR=" + e.message);
}

try {
    _prTimer = new Timer(_prTick, "");
    _prTimer.interval = 400;
    _prTimer.enabled = true;
} catch (e) {
    _pOut("timer ERR=" + e.message);
    try { _prLog.save(_prRoot + "diagnostics/original_asset_probe.log"); } catch (e2) {}
}
'''

out_path = Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod\diagnostics\probe_original_assets.tjs")
out_path.write_text(TJS_CODE, encoding="utf-16")
print(f"Wrote {out_path} ({out_path.stat().st_size} bytes, UTF-16LE BOM)")
