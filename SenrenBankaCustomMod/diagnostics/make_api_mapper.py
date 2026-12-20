#!/usr/bin/env python3
"""Generate UTF-16LE BOM runtime API mapper script and encoding probe files."""
from pathlib import Path

DIAG = Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod\diagnostics")
DIAG.mkdir(parents=True, exist_ok=True)
(DIAG / "inspected").mkdir(parents=True, exist_ok=True)

# Encoding probe files for Array.load under -readencoding=Shift_JIS
sample = "千恋＊万花 自定义模式 测试123"
(DIAG / "enc_utf8_nobom.txt").write_bytes(sample.encode("utf-8"))
(DIAG / "enc_utf8_bom.txt").write_bytes(b"\xef\xbb\xbf" + sample.encode("utf-8"))
(DIAG / "enc_utf16le_bom.txt").write_bytes(b"\xff\xfe" + sample.encode("utf-16le"))

MAPPER_TJS = r'''
// Phase 3 Task 1: Read-only Runtime API Mapper
var _scmMapLog = [];
var _scmMapDir = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/";
var _scmMapInsp = _scmMapDir + "inspected/";
var _scmMapTimer = void;
var _scmMapTicks = 0;
var _scmMapTitleSeen = false;
var _scmMapTitleStable = 0;
var _scmMapDone = false;

function _scmLog(s) {
    _scmMapLog.add(s);
}

function _scmSafeKeys(obj) {
    var out = [];
    try {
        var tmp = [];
        // Use Dictionary.assign if possible, or Scripts.getObjectKeys
        if (typeof global.Scripts.getObjectKeys == "Object") {
            out = Scripts.getObjectKeys(obj);
            out.sort();
            return out;
        }
    } catch(e) {}
    try {
        var d = %[];
        (Dictionary.assign incontextof d)(obj);
        var arr = [];
        arr.assign(d);
        for (var i = 0; i < arr.count; i += 2) {
            out.add(arr[i]);
        }
        out.sort();
    } catch(e) {
        out.add("<ERR:" + e.message + ">");
    }
    return out;
}

function _scmExportScript(src, dstName) {
    try {
        if (Storages.isExistentStorage(src)) {
            var arr = [];
            arr.load(src);
            arr.save(_scmMapInsp + dstName);
            _scmLog("EXPORT OK: " + src + " -> " + dstName + " (" + arr.count + " lines)");
        } else {
            _scmLog("EXPORT MISSING: " + src);
        }
    } catch(e) {
        _scmLog("EXPORT ERR: " + src + " -> " + e.message);
    }
}

function _scmCheckEncoding(file, expected) {
    try {
        var a = [];
        a.load(_scmMapDir + file);
        var got = a.count > 0 ? a[0] : "";
        var match = (got == expected);
        _scmLog("ENCODING " + file + ": match=" + match + " got=[" + got + "]");
    } catch(e) {
        _scmLog("ENCODING " + file + ": ERR=" + e.message);
    }
}

function _scmRunApiDump() {
    if (_scmMapDone) return;
    _scmMapDone = true;
    _scmLog("=== RUNTIME API MAP (TITLE READY) ===");
    _scmLog("ticks=" + _scmMapTicks + " titleSeen=" + _scmMapTitleSeen);

    // 1. Engine basics
    try { _scmLog("System.exePath=" + System.exePath); } catch(e) {}
    try { _scmLog("System.dataPath=" + System.dataPath); } catch(e) {}
    try { _scmLog("System.versionString=" + System.versionString); } catch(e) {}
    try { _scmLog("kag.scWidth/Height=" + kag.scWidth + "x" + kag.scHeight); } catch(e) {}
    try { _scmLog("kag.innerWidth/Height=" + kag.innerWidth + "x" + kag.innerHeight); } catch(e) {}
    try { _scmLog("kag.caption=" + kag.caption); } catch(e) {}

    // 2. Encoding tests for mod.json / external text files
    _scmLog("--- ENCODING TESTS (under -readencoding=Shift_JIS) ---");
    var expStr = "千恋＊万花 自定义模式 测试123";
    _scmCheckEncoding("enc_utf8_nobom.txt", expStr);
    _scmCheckEncoding("enc_utf8_bom.txt", expStr);
    _scmCheckEncoding("enc_utf16le_bom.txt", expStr);

    // 3. Global top-level keys of interest
    _scmLog("--- GLOBAL OBJECTS ---");
    try {
        var gkeys = _scmSafeKeys(global);
        var interesting = [];
        for (var i = 0; i < gkeys.count; i++) {
            var k = gkeys[i];
            var kl = k.toLowerCase();
            if (kl.indexOf("kag") >= 0 || kl.indexOf("env") >= 0 || kl.indexOf("world") >= 0 ||
                kl.indexOf("stand") >= 0 || kl.indexOf("yuzu") >= 0 || kl.indexOf("title") >= 0 ||
                kl.indexOf("voice") >= 0 || kl.indexOf("bgm") >= 0 || kl.indexOf("se") >= 0 ||
                kl.indexOf("dir") >= 0 || kl.indexOf("ui") >= 0 || kl.indexOf("steam") >= 0 ||
                k == "sf" || k == "f" || k == "tf") {
                interesting.add(k + ":" + typeof global[k]);
            }
        }
        _scmLog("global total keys=" + gkeys.count);
        _scmLog("global filtered (" + interesting.count + "): " + interesting.join(", "));
    } catch(e) {
        _scmLog("global keys ERR=" + e.message);
    }

    // 4. global.kag members
    _scmLog("--- GLOBAL.KAG MEMBERS ---");
    try {
        var kkeys = _scmSafeKeys(kag);
        _scmLog("kag total keys=" + kkeys.count);
        var klines = [];
        for (var i = 0; i < kkeys.count; i++) {
            var k = kkeys[i];
            var t = "";
            try { t = typeof kag[k]; } catch(e) { t = "ERR"; }
            klines.add(k + ":" + t);
        }
        // Save full list in chunks of 15 per line
        for (var i = 0; i < klines.count; i += 15) {
            var end = i + 15;
            if (end > klines.count) end = klines.count;
            var seg = [];
            for (var j = i; j < end; j++) seg.add(klines[j]);
            _scmLog("  kag[" + i + ".." + (end-1) + "]: " + seg.join(", "));
        }
    } catch(e) {
        _scmLog("kag keys ERR=" + e.message);
    }

    // 5. Probe specific critical kag sub-objects
    _scmLog("--- CRITICAL KAG SUB-OBJECTS ---");
    var probes = [
        "kag.env", "kag.world", "kag.currentStorage", "kag.currentLabel",
        "kag.conductor", "kag.conductor.curStorage", "kag.conductor.curLabel",
        "kag.fore", "kag.back", "kag.fore.base", "kag.fore.layers", "kag.fore.messages",
        "kag.current", "kag.bgm", "kag.se", "kag.voice",
        "kag.historyLayer", "kag.menu", "kag.keyDownHook", "kag.leftClickHook",
        "kag.rightClickHook", "kag.onKeyDown", "kag.tagHandlers",
        "kag.saveBookMark", "kag.loadBookMark", "kag.storeFlags", "kag.restoreFlags",
        "kag.saveSystemVariables", "kag.process", "kag.goToStart", "kag.goToStartWithAsk",
        "kag.numCharacterLayers", "kag.numMessageLayers", "kag.numSEBuffers"
    ];
    for (var i = 0; i < probes.count; i++) {
        var expr = probes[i];
        try {
            var val = Scripts.eval(expr);
            var t = typeof val;
            var extra = "";
            if (t == "String" || t == "Integer" || t == "Real") extra = " = " + val;
            else if (t == "Object" && val !== null) {
                try { if (val instanceof Array) extra = " (Array count=" + val.count + ")"; } catch(e2) {}
                try { if (typeof val.count != "undefined" && !(val instanceof Array)) extra = " (count=" + val.count + ")"; } catch(e2) {}
            }
            _scmLog("  PROBE " + expr + " => " + t + extra);
        } catch(e) {
            _scmLog("  PROBE " + expr + " => ERR: " + e.message);
        }
    }

    // 6. Inspect world / env / stage / character objects
    _scmLog("--- WORLD / STAGE / CHARA OBJECTS ---");
    try {
        var envObj = void;
        if (typeof global.world_object != "undefined") {
            _scmLog("global.world_object exists: " + typeof global.world_object);
            envObj = global.world_object;
        }
        if (typeof kag.env != "undefined" && kag.env !== void) {
            _scmLog("kag.env exists: " + typeof kag.env);
            envObj = kag.env;
        }
        if (typeof global.env != "undefined" && global.env !== void) {
            _scmLog("global.env exists: " + typeof global.env);
        }
        if (typeof kag.world != "undefined" && kag.world !== void) {
            _scmLog("kag.world exists: " + typeof kag.world);
            envObj = kag.world;
        }
        if (envObj !== void && envObj !== null) {
            var ekeys = _scmSafeKeys(envObj);
            _scmLog("envObj keys (" + ekeys.count + "): " + ekeys.join(", "));
            try {
                if (typeof envObj.characters == "Object" && envObj.characters !== void) {
                    var ckeys = _scmSafeKeys(envObj.characters);
                    _scmLog("envObj.characters (" + ckeys.count + "): " + ckeys.join(", "));
                }
            } catch(e2) {}
            try {
                if (typeof envObj.stage != "undefined") _scmLog("envObj.stage: " + typeof envObj.stage);
            } catch(e2) {}
        }
    } catch(e) {
        _scmLog("env inspect ERR=" + e.message);
    }

    // 7. Inspect kag.fore.base.children (Title screen layer tree)
    _scmLog("--- TITLE SCREEN LAYER TREE (kag.fore.base.children) ---");
    try {
        var ch = kag.fore.base.children;
        _scmLog("fore.base.children count=" + ch.count + " base=" + kag.fore.base.width + "x" + kag.fore.base.height);
        for (var i = 0; i < ch.count; i++) {
            var l = ch[i];
            var lname = ""; try { lname = l.name; } catch(e) {}
            var lpos = ""; try { lpos = l.left + "," + l.top + " " + l.width + "x" + l.height; } catch(e) {}
            var lvis = ""; try { lvis = "vis=" + l.visible + " abs=" + l.absolute + " en=" + l.enabled + " op=" + l.opacity; } catch(e) {}
            var subcnt = ""; try { subcnt = " sub=" + l.children.count; } catch(e) {}
            _scmLog("  [" + i + "] name='" + lname + "' " + lpos + " " + lvis + subcnt);
            // One level deeper for visible UI containers
            try {
                if (l.visible && l.children.count > 0 && l.children.count <= 40) {
                    for (var j = 0; j < l.children.count; j++) {
                        var s = l.children[j];
                        var sn = ""; try { sn = s.name; } catch(e) {}
                        var sp = ""; try { sp = s.left + "," + s.top + " " + s.width + "x" + s.height; } catch(e) {}
                        var sv = ""; try { sv = "vis=" + s.visible + " abs=" + s.absolute; } catch(e) {}
                        _scmLog("      [" + i + "." + j + "] name='" + sn + "' " + sp + " " + sv);
                    }
                }
            } catch(e2) {}
        }
    } catch(e) {
        _scmLog("layer tree ERR=" + e.message);
    }

    // 8. Inspect kag.fore.messages
    _scmLog("--- MESSAGE LAYERS (kag.fore.messages) ---");
    try {
        var ms = kag.fore.messages;
        _scmLog("fore.messages count=" + ms.count);
        for (var i = 0; i < ms.count; i++) {
            var m = ms[i];
            var mn = ""; try { mn = m.name; } catch(e) {}
            var mp = ""; try { mp = m.left + "," + m.top + " " + m.width + "x" + m.height; } catch(e) {}
            var mv = ""; try { mv = "vis=" + m.visible + " abs=" + m.absolute; } catch(e) {}
            _scmLog("  msg[" + i + "] name='" + mn + "' " + mp + " " + mv);
        }
    } catch(e) {
        _scmLog("messages ERR=" + e.message);
    }

    // 9. Inspect audio buffers (kag.bgm, kag.se, voice)
    _scmLog("--- AUDIO INTERFACES ---");
    try {
        if (typeof kag.bgm == "Object") {
            _scmLog("kag.bgm keys: " + _scmSafeKeys(kag.bgm).join(", "));
            try { _scmLog("kag.bgm.currentStorage=" + kag.bgm.currentStorage + " volume=" + kag.bgm.volume + " buf1.status=" + kag.bgm.buf1.status); } catch(e2) {}
        }
        if (typeof kag.se == "Object" && kag.se instanceof Array) {
            _scmLog("kag.se count=" + kag.se.count);
        }
        if (typeof kag.voice == "Object") {
            _scmLog("kag.voice keys: " + _scmSafeKeys(kag.voice).join(", "));
        }
    } catch(e) {
        _scmLog("audio ERR=" + e.message);
    }

    // 10. Inspect keyDownHook / leftClickHook / tagHandlers
    _scmLog("--- HOOKS & TAG HANDLERS ---");
    try {
        _scmLog("kag.keyDownHook count=" + kag.keyDownHook.count);
        _scmLog("kag.leftClickHook count=" + kag.leftClickHook.count);
        _scmLog("kag.rightClickHook count=" + kag.rightClickHook.count);
        var th = _scmSafeKeys(kag.tagHandlers);
        _scmLog("kag.tagHandlers count=" + th.count);
        for (var i = 0; i < th.count; i += 20) {
            var end = i + 20;
            if (end > th.count) end = th.count;
            var seg = [];
            for (var j = i; j < end; j++) seg.add(th[j]);
            _scmLog("  tags[" + i + ".." + (end-1) + "]: " + seg.join(", "));
        }
    } catch(e) {
        _scmLog("hooks/tags ERR=" + e.message);
    }

    // 11. Inspect Storages methods
    _scmLog("--- STORAGES & DIRUTIL ---");
    try {
        _scmLog("typeof Storages.addAutoPath=" + typeof Storages.addAutoPath);
        _scmLog("typeof Storages.removeAutoPath=" + typeof Storages.removeAutoPath);
        _scmLog("typeof Storages.isExistentStorage=" + typeof Storages.isExistentStorage);
        _scmLog("typeof Storages.isExistentDirectory=" + typeof Storages.isExistentDirectory);
        _scmLog("typeof Storages.getLocalName=" + typeof Storages.getLocalName);
        _scmLog("typeof Storages.getPlacedPath=" + typeof Storages.getPlacedPath);
        _scmLog("typeof Storages.searchPath=" + typeof Storages.searchPath);
        _scmLog("typeof System.getArgument=" + typeof System.getArgument);
        _scmLog("typeof System.createDirectory=" + typeof System.createDirectory);
        _scmLog("typeof WaveSoundBuffer=" + typeof global.WaveSoundBuffer);
        _scmLog("typeof Layer=" + typeof global.Layer);
    } catch(e) {
        _scmLog("storages ERR=" + e.message);
    }

    // 12. Inspect title screen font/UILoader info
    _scmLog("--- UI / MENU ---");
    try {
        if (typeof kag.menu == "Object" && kag.menu !== null) {
            _scmLog("kag.menu exists, children=" + kag.menu.children.count);
        }
        if (typeof global.ui_load == "Object") _scmLog("global.ui_load exists");
        if (typeof global.UILoader != "undefined") _scmLog("global.UILoader: " + typeof global.UILoader);
    } catch(e) {
        _scmLog("menu ERR=" + e.message);
    }

    // 13. Export key plaintext scripts for verified reference
    _scmLog("--- SCRIPT EXPORTS ---");
    _scmExportScript("sysscn/title.ks", "title.ks");
    _scmExportScript("system/world.tjs", "world.tjs");
    _scmExportScript("system/KAGEnvironment.tjs", "KAGEnvironment.tjs");
    _scmExportScript("system/StandLayer.tjs", "StandLayer.tjs");
    _scmExportScript("system/MessageLayer.tjs", "MessageLayer.tjs");
    _scmExportScript("system/BGM.tjs", "BGM.tjs");
    _scmExportScript("system/SE.tjs", "SE.tjs");
    _scmExportScript("system/Voice.tjs", "Voice.tjs");
    _scmExportScript("main/envinit.tjs", "envinit.tjs");
    _scmExportScript("sysscn/dirutil.tjs", "dirutil.tjs");
    _scmExportScript("system/KAGEnvImage.tjs", "KAGEnvImage.tjs");
    _scmExportScript("main/custom.tjs", "custom.tjs");
    _scmExportScript("uipsd/_func/title.func", "title.func");
    _scmExportScript("main/charlist.csv", "charlist.csv");
    _scmExportScript("main/cglist.csv", "cglist.csv");
    _scmExportScript("uipsd/bgmtitle.csv", "bgmtitle.csv");
    _scmExportScript("main/soundlist_cn.csv", "soundlist_cn.csv");

    _scmLog("=== RUNTIME API MAP COMPLETE ===");
    try {
        _scmMapLog.save(_scmMapDir + "api_map_runtime.log");
    } catch(e) {}
}

function _scmOnMapTick() {
    _scmMapTicks++;
    if (_scmMapDone) {
        if (_scmMapTimer !== void) _scmMapTimer.enabled = false;
        return;
    }
    try {
        if (typeof global.kag != "undefined" && global.kag !== void && global.kag !== null) {
            var cur = "";
            try { cur = global.kag.conductor.curStorage; } catch(e) {}
            if (cur !== void && cur != "" && cur.toLowerCase().indexOf("title") >= 0) {
                _scmMapTitleSeen = true;
            }
            if (_scmMapTitleSeen) {
                _scmMapTitleStable++;
                if (_scmMapTitleStable >= 4) { // ~2s after title.ks seen
                    _scmRunApiDump();
                    _scmMapTimer.enabled = false;
                }
            } else if (_scmMapTicks >= 20) { // fallback at ~10s even if curStorage named differently
                _scmRunApiDump();
                _scmMapTimer.enabled = false;
            }
        }
    } catch(e) {
        _scmLog("tick ERR=" + e.message);
    }
    if (_scmMapTicks >= 36) {
        _scmRunApiDump();
        if (_scmMapTimer !== void) _scmMapTimer.enabled = false;
    }
}

// Chain-boot original game FIRST!
try {
    Scripts.execStorage("startup.tjs");
} catch(e) {
    _scmLog("startup.tjs chain ERR=" + e.message);
    try { _scmMapLog.save(_scmMapDir + "api_map_runtime.log"); } catch(e2) {}
}

// Start deferred title-ready observer
try {
    _scmMapTimer = new Timer(_scmOnMapTick, "");
    _scmMapTimer.interval = 500;
    _scmMapTimer.enabled = true;
} catch(e) {
    _scmLog("Timer ERR=" + e.message);
    try { _scmMapLog.save(_scmMapDir + "api_map_runtime.log"); } catch(e2) {}
}
'''

out = DIAG / "api_mapper.tjs"
out.write_bytes(b"\xff\xfe" + MAPPER_TJS.encode("utf-16le"))
print(f"Wrote {out}")
