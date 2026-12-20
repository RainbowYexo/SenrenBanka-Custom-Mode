#!/usr/bin/env python3
"""Generate Phase 3 minimal MOD loader files using clean TJS2 classes and verified BOM encodings."""
import argparse
import json
from pathlib import Path

MOD_ROOT = Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod")


def write_tjs(rel: str, text: str):
    p = MOD_ROOT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"\xff\xfe" + text.lstrip("\r\n").encode("utf-16le"))
    print(f"Wrote TJS (UTF-16LE BOM): {p}")


def write_json(rel: str, data: dict):
    p = MOD_ROOT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    p.write_bytes(b"\xef\xbb\xbf" + raw.encode("utf-8"))
    print(f"Wrote JSON (UTF-8 BOM): {p}")


STARTUP_TJS = r'''
// SenrenBanka Custom Mode - Phase 3 Minimal Loader Entry
// Loaded via official senrenbanka.cfu `startup=` option.
// Official game startup.tjs ALWAYS chains first and stays completely isolated.

class _SCMRoot {
    var version = "0.3.0-phase3";
    var root = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/";
    var logPath = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/logs/mod.log";
    var logs = [];
    var config = void;
    var compat = void;
    var loader = void;
    var demo = void;
    var mods = [];
    var initialized = false;

    function _SCMRoot() {
    }

    function logFlush() {
        try {
            logs.save(logPath);
        } catch (e) {}
    }

    function log(level, msg) {
        try {
            var d = new Date();
            var ts = "%04d-%02d-%02d %02d:%02d:%02d".sprintf(
                d.getYear(), d.getMonth() + 1, d.getDate(),
                d.getHours(), d.getMinutes(), d.getSeconds()
            );
            logs.add("[" + ts + "] [" + level + "] " + msg);
            if (logs.count > 2000) logs.erase(0);
            logs.save(logPath);
        } catch (e) {}
    }

    function logInfo(msg)  { log("INFO",  msg); }
    function logWarn(msg)  { log("WARN",  msg); }
    function logError(msg) { log("ERROR", msg); }
}

global.SenrenCustomMod = new _SCMRoot();
global.SenrenCustomMod.logInfo("=== SenrenBankaCustomMod bootstrap start (" + global.SenrenCustomMod.version + ") ===");
global.SenrenCustomMod.logInfo("modRoot = " + global.SenrenCustomMod.root);

// 1. Chain-boot the official game startup script FIRST (highest priority).
var _scmChainOk = false;
try {
    global.SenrenCustomMod.logInfo("Chaining official Scripts.execStorage('startup.tjs') ...");
    Scripts.execStorage("startup.tjs");
    global.SenrenCustomMod.logInfo("Official startup.tjs returned cleanly.");
    _scmChainOk = true;
} catch (e) {
    global.SenrenCustomMod.logError("Official startup.tjs threw: " + e.message);
}

// 2. Load compatibility helper & minimal loader (fully isolated in try/catch).
if (_scmChainOk) {
    try {
        var _scmCompat = global.SenrenCustomMod.root + "bootstrap/compatibility.tjs";
        var _scmLoader = global.SenrenCustomMod.root + "bootstrap/loader.tjs";
        if (Storages.isExistentStorage(_scmCompat)) {
            Scripts.execStorage(_scmCompat);
        } else {
            global.SenrenCustomMod.logError("Missing compatibility.tjs: " + _scmCompat);
        }
        if (Storages.isExistentStorage(_scmLoader)) {
            Scripts.execStorage(_scmLoader);
        } else {
            global.SenrenCustomMod.logError("Missing loader.tjs: " + _scmLoader);
        }
        if (global.SenrenCustomMod.loader !== void) {
            global.SenrenCustomMod.loader.start();
        }
    } catch (e) {
        global.SenrenCustomMod.logError("Loader bootstrap error (game continues unaffected): " + e.message);
    }
}
'''

COMPATIBILITY_TJS = r'''
// SenrenBanka Custom Mode - Runtime Compatibility & Safe Lifecycle Helper

class _SCMCompat {
    var expectedWidth = 1920;
    var expectedHeight = 1080;
    var report = void;

    function _SCMCompat() {
        report = %[];
    }

    function checkEnvironment() {
        var r = %[
            "engineVersion" => "",
            "kagReady" => false,
            "worldReady" => false,
            "systemHookReady" => false,
            "keyDownHookReady" => false,
            "waveSoundReady" => false,
            "layerReady" => false,
            "resolution" => "",
            "warnings" => []
        ];
        try { r.engineVersion = System.versionString; } catch (e) {}
        try {
            r.kagReady = (typeof global.kag == "Object" && global.kag !== void && global.kag !== null);
        } catch (e) {}
        try {
            r.worldReady = (typeof global.world_object == "Object" && global.world_object !== void && global.world_object !== null);
        } catch (e) {}
        try {
            r.systemHookReady = (typeof global.SystemHook == "Object" && global.SystemHook !== void && typeof global.SystemHook.add == "Object");
        } catch (e) {}
        try {
            r.keyDownHookReady = (r.kagReady && typeof global.kag.keyDownHook == "Object" && global.kag.keyDownHook !== void && typeof global.kag.keyDownHook.add == "Object");
        } catch (e) {}
        try { r.waveSoundReady = (typeof global.WaveSoundBuffer == "Object"); } catch (e) {}
        try { r.layerReady = (typeof global.Layer == "Object"); } catch (e) {}
        if (r.kagReady) {
            try {
                r.resolution = global.kag.scWidth + "x" + global.kag.scHeight;
                if (global.kag.scWidth != expectedWidth || global.kag.scHeight != expectedHeight) {
                    r.warnings.add("Unexpected resolution: " + r.resolution);
                }
            } catch (e) {}
        }
        if (!r.keyDownHookReady) r.warnings.add("kag.keyDownHook unavailable");
        if (!r.waveSoundReady) r.warnings.add("WaveSoundBuffer unavailable");
        if (!r.layerReady) r.warnings.add("Layer unavailable");
        report = r;
        return r;
    }

    function isKagReady() {
        try {
            return (typeof global.kag == "Object" && global.kag !== void && global.kag !== null &&
                    typeof global.kag.fore == "Object" && global.kag.fore !== void &&
                    typeof global.kag.fore.base == "Object" && global.kag.fore.base !== void);
        } catch (e) {
            return false;
        }
    }

    function isOnTitleScreen() {
        try {
            if (!isKagReady()) return false;
            var pageName = "";
            try { pageName = "" + global.kag.currentPageName; } catch (e) {}
            if (pageName == "title") return true;
            var cur = "";
            try { cur = "" + global.kag.conductor.curStorage; } catch (e) {}
            if (cur.toLowerCase().indexOf("title.ks") >= 0) return true;
            return false;
        } catch (e) {
            return false;
        }
    }

    function isImageFormatSupported(path) {
        var ext = Storages.extractStorageExt(path).toLowerCase();
        return (ext == ".png" || ext == ".jpg" || ext == ".jpeg");
    }

    function isAudioFormatSupported(path) {
        var ext = Storages.extractStorageExt(path).toLowerCase();
        return (ext == ".ogg" || ext == ".opus" || ext == ".wav");
    }
}

global.SenrenCustomMod.compat = new _SCMCompat();
global.SenrenCustomMod.logInfo("compatibility.tjs loaded.");
'''

LOADER_TJS = r'''
// SenrenBanka Custom Mode - Minimal Multi-MOD Loader & Safe Lifecycle Manager

class _SCMJsonParser {
    var text = "";
    var len = 0;
    var pos = 0;

    function _SCMJsonParser(src) {
        text = src;
        len = src.length;
        pos = 0;
    }

    function skipWs() {
        while (pos < len) {
            var c = text.charAt(pos);
            if (c == " " || c == "\t" || c == "\r" || c == "\n") pos++;
            else break;
        }
    }

    function parseStr() {
        pos++; // skip opening quote
        var out = "";
        while (pos < len) {
            var c = text.charAt(pos++);
            if (c == '"') return out;
            if (c == "\\") {
                var n = text.charAt(pos++);
                if (n == '"') out += '"';
                else if (n == "\\") out += "\\";
                else if (n == "/") out += "/";
                else if (n == "b") out += "\b";
                else if (n == "f") out += "\f";
                else if (n == "n") out += "\n";
                else if (n == "r") out += "\r";
                else if (n == "t") out += "\t";
                else if (n == "u") {
                    var hex = text.substring(pos, 4);
                    pos += 4;
                    out += String.fromCharCode(int("0x" + hex));
                } else {
                    out += n;
                }
            } else {
                out += c;
            }
        }
        throw new Exception("JSON unterminated string");
    }

    function parseNum() {
        var start = pos;
        if (text.charAt(pos) == "-") pos++;
        while (pos < len) {
            var c = text.charAt(pos);
            if ((c >= "0" && c <= "9") || c == "." || c == "e" || c == "E" || c == "+" || c == "-") pos++;
            else break;
        }
        var s = text.substring(start, pos - start);
        if (s.indexOf(".") >= 0 || s.indexOf("e") >= 0 || s.indexOf("E") >= 0) return real(s);
        return int(s);
    }

    function parseVal() {
        skipWs();
        if (pos >= len) throw new Exception("JSON unexpected EOF");
        var c = text.charAt(pos);
        if (c == "{") {
            pos++;
            var obj = %[];
            skipWs();
            if (text.charAt(pos) == "}") { pos++; return obj; }
            while (true) {
                skipWs();
                if (text.charAt(pos) != '"') throw new Exception("JSON expected string key at " + pos);
                var k = parseStr();
                skipWs();
                if (text.charAt(pos++) != ":") throw new Exception("JSON expected ':' at " + pos);
                obj[k] = parseVal();
                skipWs();
                var sep = text.charAt(pos++);
                if (sep == "}") return obj;
                if (sep != ",") throw new Exception("JSON expected ',' or '}' at " + pos);
            }
        } else if (c == "[") {
            pos++;
            var arr = [];
            skipWs();
            if (text.charAt(pos) == "]") { pos++; return arr; }
            while (true) {
                arr.add(parseVal());
                skipWs();
                var sep2 = text.charAt(pos++);
                if (sep2 == "]") return arr;
                if (sep2 != ",") throw new Exception("JSON expected ',' or ']' at " + pos);
            }
        } else if (c == '"') {
            return parseStr();
        } else if (c == "t" && text.substring(pos, 4) == "true") {
            pos += 4;
            return true;
        } else if (c == "f" && text.substring(pos, 5) == "false") {
            pos += 5;
            return false;
        } else if (c == "n" && text.substring(pos, 4) == "null") {
            pos += 4;
            return void;
        } else {
            return parseNum();
        }
    }
}

class _SCMLoader {
    var timer = void;
    var ticks = 0;
    var titleReadyTicks = 0;
    var titleHookInstalled = false;
    var keyHookInstalled = false;
    var lastTitleState = false;
    var registeredMods = [];
    var selfTestTriggered = false;

    function _SCMLoader() {
    }

    function loadConfig() {
        var ns = global.SenrenCustomMod;
        var cfgPath = ns.root + "config/mod.json";
        var defCfg = %[
            "enabled" => true,
            "hotkey" => "F9",
            "hotkeyVk" => 0x78,
            "enableTitleButton" => true,
            "autoSelfTestOnce" => false,
            "logLevel" => "INFO",
            "mods" => []
        ];
        try {
            if (!Storages.isExistentStorage(cfgPath)) {
                ns.logWarn("mod.json not found, using defaults: " + cfgPath);
                ns.config = defCfg;
                return defCfg;
            }
            var lines = [];
            lines.load(cfgPath);
            var parser = new _SCMJsonParser(lines.join("\n"));
            var parsed = parser.parseVal();
            ns.config = parsed;
            ns.logInfo("Loaded config/mod.json: enabled=" + parsed.enabled +
                       " hotkey=" + parsed.hotkey + " titleBtn=" + parsed.enableTitleButton +
                       " autoSelfTestOnce=" + parsed.autoSelfTestOnce +
                       " mods=" + (typeof parsed.mods == "Object" ? parsed.mods.count : 0));
            return parsed;
        } catch (e) {
            ns.logError("Failed to parse config/mod.json: " + e.message);
            ns.config = defCfg;
            return defCfg;
        }
    }

    function registerMod(modInfo) {
        var ns = global.SenrenCustomMod;
        if (typeof modInfo != "Object" || modInfo === void) return;
        registeredMods.add(modInfo);
        ns.mods.add(modInfo);
        ns.logInfo("Registered MOD: " + modInfo.id + " (" + modInfo.name + " v" + modInfo.version + ")");
    }

    function loadConfiguredMods() {
        var ns = global.SenrenCustomMod;
        var cfg = ns.config;
        if (cfg === void || !cfg.enabled) {
            ns.logInfo("MOD loader disabled by config.");
            return;
        }
        if (typeof cfg.mods != "Object" || cfg.mods === void || typeof cfg.mods.count == "undefined") return;
        for (var i = 0; i < cfg.mods.count; i++) {
            var item = cfg.mods[i];
            if (item === void || !item.enabled) continue;
            var full = ns.root + item.entry;
            try {
                if (Storages.isExistentStorage(full)) {
                    ns.logInfo("Loading MOD script: " + item.id + " -> " + full);
                    Scripts.execStorage(full);
                } else {
                    ns.logError("MOD entry missing: " + full);
                }
            } catch (e) {
                ns.logError("MOD '" + item.id + "' failed to load (isolated): " + e.message);
            }
        }
    }

    function dispatchKeyDown(key, shift) {
        var ns = global.SenrenCustomMod;
        var handled = false;
        for (var i = 0; i < registeredMods.count; i++) {
            var m = registeredMods[i];
            if (m !== void && typeof m.onKeyDown == "Object") {
                try {
                    if (m.onKeyDown(key, shift)) handled = true;
                } catch (e) {
                    ns.logError("MOD '" + m.id + "' onKeyDown error: " + e.message);
                }
            }
        }
        return handled;
    }

    function dispatchTitleState(isOnTitle) {
        var ns = global.SenrenCustomMod;
        for (var i = 0; i < registeredMods.count; i++) {
            var m = registeredMods[i];
            if (m !== void && typeof m.onTitleState == "Object") {
                try {
                    m.onTitleState(isOnTitle);
                } catch (e) {
                    ns.logError("MOD '" + m.id + "' onTitleState error: " + e.message);
                }
            }
        }
    }

    function installHooks() {
        var ns = global.SenrenCustomMod;
        if (!keyHookInstalled && typeof global.kag.keyDownHook == "Object") {
            global.kag.keyDownHook.add(dispatchKeyDown);
            keyHookInstalled = true;
            ns.logInfo("Attached kag.keyDownHook (count=" + global.kag.keyDownHook.count + ")");
        }
        if (!titleHookInstalled && typeof global.SystemHook == "Object" && typeof global.SystemHook.add == "Object") {
            try {
                global.SystemHook.add("title.loop", function() {
                    try {
                        global.SenrenCustomMod.loader.dispatchTitleState(true);
                    } catch (e) {}
                } incontextof global, "SenrenCustomMod_TitleLoop");
                titleHookInstalled = true;
                ns.logInfo("Attached SystemHook('title.loop')");
            } catch (e) {
                ns.logWarn("SystemHook('title.loop') attach skipped: " + e.message);
            }
        }
    }

    function onTick() {
        var ns = global.SenrenCustomMod;
        ticks++;
        try {
            if (!ns.initialized) {
                if (!ns.compat.isKagReady()) {
                    if (ticks > 80) {
                        ns.logWarn("Timed out waiting for kag readiness.");
                        timer.enabled = false;
                    }
                    return;
                }
                var rep = ns.compat.checkEnvironment();
                ns.logInfo("Environment ready: engine=" + rep.engineVersion +
                           " res=" + rep.resolution +
                           " world=" + rep.worldReady +
                           " sysHook=" + rep.systemHookReady +
                           " keyHook=" + rep.keyDownHookReady);
                if (rep.warnings.count > 0) {
                    ns.logWarn("Compat warnings: " + rep.warnings.join("; "));
                }
                installHooks();
                loadConfiguredMods();
                ns.initialized = true;
                timer.interval = 400;
                return;
            }

            var onTitle = ns.compat.isOnTitleScreen();
            if (onTitle != lastTitleState) {
                lastTitleState = onTitle;
                ns.logInfo("Title state changed: isOnTitle=" + onTitle);
                dispatchTitleState(onTitle);
            }

            if (onTitle) titleReadyTicks++;
            else titleReadyTicks = 0;

            if (ns.config !== void && ns.config.autoSelfTestOnce && !selfTestTriggered &&
                (titleReadyTicks >= 3 || ticks >= 22)) {
                selfTestTriggered = true;
                ns.logInfo("Triggering automated Phase 3 self-test (titleReadyTicks=" + titleReadyTicks + ", ticks=" + ticks + ")");
                for (var i = 0; i < registeredMods.count; i++) {
                    var m = registeredMods[i];
                    if (m !== void && typeof m.runSelfTest == "Object") {
                        try { m.runSelfTest(); } catch (e) { ns.logError("selfTest err: " + e.message); }
                    }
                }
            }
        } catch (e) {
            ns.logError("loader.onTick error: " + e.message);
        }
    }

    function start() {
        var ns = global.SenrenCustomMod;
        loadConfig();
        if (ns.config === void || !ns.config.enabled) {
            ns.logInfo("Custom MOD disabled in config/mod.json.");
            return;
        }
        timer = new Timer(onTick, "");
        timer.interval = 250;
        timer.enabled = true;
        ns.logInfo("Loader timer started (waiting for kag initialization).");
    }
}

global.SenrenCustomMod.loader = new _SCMLoader();
global.SenrenCustomMod.logInfo("loader.tjs loaded.");
'''

MAIN_TJS = r'''
// SenrenBanka Custom Mode - Phase 3 Demo MOD (F9 Hotkey + Non-destructive Title Entry)
// Reuses native 1920x1080 window while displaying external PNG background, RGBA PNG sprite,
// custom dialogue UI, external 48kHz OGG BGM and 48kHz WAV SE. Zero changes to original files.

class _SCMDemoOverlayLayer extends Layer {
    var ownerDemo;
    function _SCMDemoOverlayLayer(win, par, owner) {
        super.Layer(win, par);
        ownerDemo = owner;
    }
    function onMouseDown(x, y, button, shift) {
        if (button == mbLeft && ownerDemo !== void) {
            ownerDemo.advance();
        } else if (button == mbRight && ownerDemo !== void) {
            ownerDemo.close();
        }
    }
}

class _SCMDemoButtonLayer extends Layer {
    var onClickFn;
    var hovered = false;
    var labelText = "";
    var normalBg = 0xD01F1830;
    var hoverBg  = 0xEE5C2B42;
    var borderCol = 0xFFE8B86A;
    var textCol   = 0xFFF9EFE0;

    function _SCMDemoButtonLayer(win, par, text, w, h, cb) {
        super.Layer(win, par);
        setImageSize(w, h);
        setSizeToImageSize();
        hitType = htMask;
        hitThreshold = 0;
        cursor = crHandPoint;
        labelText = text;
        onClickFn = cb;
        redraw();
    }

    function redraw() {
        fillRect(0, 0, width, height, 0x00000000);
        fillRect(0, 0, width, height, hovered ? hoverBg : normalBg);
        fillRect(0, 0, width, 2, borderCol);
        fillRect(0, height - 2, width, 2, borderCol);
        fillRect(0, 0, 2, height, borderCol);
        fillRect(width - 2, 0, 2, height, borderCol);
        font.height = 24;
        font.bold = true;
        var tw = font.getTextWidth(labelText);
        var th = font.getTextHeight(labelText);
        drawText((width - tw) \ 2, (height - th) \ 2, labelText, textCol, 255, true);
    }

    function onMouseEnter() { hovered = true; redraw(); }
    function onMouseLeave() { hovered = false; redraw(); }
    function onMouseDown(x, y, button, shift) {
        if (button == mbLeft && onClickFn !== void) {
            onClickFn();
        }
    }
}

class _SCMDemo {
    var id = "demo_title_entry";
    var name = "自定义模式入口 Demo";
    var version = "0.3.0";
    var vkF9 = 0x78;
    var vkEsc = 0x1B;
    var vkRet = 0x0D;
    var vkSpc = 0x20;
    var isOpen = false;
    var lineIndex = 0;
    var savedBgmVol = -1;
    var rootLayer = void;
    var bgLayer = void;
    var charaLayer = void;
    var msgLayer = void;
    var closeBtn = void;
    var titleBtn = void;
    var bgmBuf = void;
    var seBuf = void;
    var selfTestTimer = void;
    var selfTestStep = 0;
    var lines = [];

    function _SCMDemo() {
        var ns = global.SenrenCustomMod;
        if (ns.config !== void && ns.config.hotkeyVk !== void) {
            vkF9 = int(ns.config.hotkeyVk);
        }
        lines = [
            %[ "speaker" => "自定义角色", "text" => "你好！这里是运行在 Steam 正版《千恋＊万花》原生 1920×1080 框架内的自定义模式 Demo。" ],
            %[ "speaker" => "自定义角色", "text" => "当前显示的是游戏目录外的 PNG 背景与 RGBA 透明立绘，背景音乐与风铃音效均直接来自独立外部素材。" ],
            %[ "speaker" => "系统提示",   "text" => "阶段 3 最小加载器验证完成！继续点击或按 ESC / F9 即可无损返回原版标题界面。" ]
        ];
    }

    function drawDialogue() {
        if (msgLayer === void || !isvalid msgLayer) return;
        var l = msgLayer;
        var entry = lines[lineIndex];
        var mw = l.width, mh = l.height;
        l.fillRect(0, 0, mw, mh, 0x00000000);
        l.fillRect(0, 56, mw, mh - 56, 0xCC161124);
        l.fillRect(0, 56, mw, 3, 0xFFE8B86A);
        l.fillRect(0, mh - 3, mw, 3, 0xFFE8B86A);
        // Nameplate
        l.fillRect(36, 0, 320, 56, 0xEE5C2B42);
        l.fillRect(36, 0, 320, 3, 0xFFE8B86A);
        l.fillRect(36, 0, 3, 56, 0xFFE8B86A);
        l.fillRect(353, 0, 3, 56, 0xFFE8B86A);

        l.font.height = 30;
        l.font.bold = true;
        l.drawText(60, 13, entry.speaker, 0xFFFCEFD4, 255, true);

        l.font.height = 32;
        l.font.bold = false;
        var txt = entry.text;
        var maxW = mw - 120;
        var cur = "";
        var y = 96;
        for (var i = 0; i < txt.length; i++) {
            var ch = txt.charAt(i);
            if (l.font.getTextWidth(cur + ch) > maxW) {
                l.drawText(60, y, cur, 0xFFFFFFFF, 255, true);
                y += 46;
                cur = ch;
            } else {
                cur += ch;
            }
        }
        if (cur != "") {
            l.drawText(60, y, cur, 0xFFFFFFFF, 255, true);
        }

        l.font.height = 20;
        var hint = "(" + (lineIndex + 1) + "/" + lines.count + ") 点击继续 / ESC 或 F9 返回原版标题";
        var hw = l.font.getTextWidth(hint);
        l.drawText(mw - hw - 36, mh - 38, hint, 0xFFDCC89E, 255, true);
    }

    function playSE() {
        var ns = global.SenrenCustomMod;
        var sePath = ns.root + "assets/audio/demo_se.wav";
        try {
            if (seBuf === void || !isvalid seBuf) {
                seBuf = new WaveSoundBuffer(global.kag);
            }
            seBuf.stop();
            seBuf.volume = 85000;
            seBuf.open(sePath);
            seBuf.play();
            ns.logInfo("Demo SE played: " + sePath + " status=" + seBuf.status);
        } catch (e) {
            ns.logError("Demo SE error: " + e.message);
        }
    }

    function advance() {
        var ns = global.SenrenCustomMod;
        if (!isOpen) return;
        playSE();
        if (lineIndex + 1 < lines.count) {
            lineIndex++;
            drawDialogue();
            ns.logInfo("Demo advanced to line " + (lineIndex + 1));
        } else {
            close();
        }
    }

    function open() {
        var ns = global.SenrenCustomMod;
        if (isOpen) return;
        if (!ns.compat.isKagReady()) {
            ns.logWarn("Cannot open demo: kag not ready.");
            return;
        }
        ns.logInfo("=== Opening Custom Mode Demo ===");
        lineIndex = 0;

        if (titleBtn !== void && isvalid titleBtn) {
            titleBtn.visible = false;
        }

        try {
            if (typeof global.kag.bgm == "Object" && global.kag.bgm !== void) {
                savedBgmVol = global.kag.bgm.volume;
                global.kag.bgm.volume = 0;
                ns.logInfo("Saved & muted original kag.bgm.volume=" + savedBgmVol);
            }
        } catch (e) {
            ns.logWarn("Original BGM mute skipped: " + e.message);
        }

        var base = global.kag.fore.base;
        rootLayer = new _SCMDemoOverlayLayer(global.kag, base, this);
        rootLayer.setImageSize(1920, 1080);
        rootLayer.setSizeToImageSize();
        rootLayer.setPos(0, 0);
        rootLayer.absolute = 2000000;
        rootLayer.fillRect(0, 0, 1920, 1080, 0xFF000000);
        rootLayer.hitType = htMask;
        rootLayer.hitThreshold = 0;
        rootLayer.visible = true;

        var bgPath = ns.root + "assets/backgrounds/demo_bg.png";
        try {
            bgLayer = new _SCMDemoOverlayLayer(global.kag, rootLayer, this);
            bgLayer.loadImages(bgPath);
            bgLayer.setSizeToImageSize();
            bgLayer.setPos(0, 0);
            bgLayer.absolute = 10;
            bgLayer.hitThreshold = 256;
            bgLayer.visible = true;
            ns.logInfo("Demo BG loaded OK: " + bgLayer.imageWidth + "x" + bgLayer.imageHeight);
        } catch (e) {
            ns.logError("Demo BG load FAIL: " + e.message);
        }

        var chPath = ns.root + "assets/characters/demo_chara.png";
        try {
            charaLayer = new _SCMDemoOverlayLayer(global.kag, rootLayer, this);
            charaLayer.loadImages(chPath);
            charaLayer.setSizeToImageSize();
            charaLayer.setPos((1920 - charaLayer.imageWidth) \ 2, 1080 - charaLayer.imageHeight + 40);
            charaLayer.absolute = 20;
            charaLayer.hitThreshold = 256;
            charaLayer.visible = true;
            ns.logInfo("Demo Chara loaded OK: " + charaLayer.imageWidth + "x" + charaLayer.imageHeight + " type=" + charaLayer.type);
        } catch (e) {
            ns.logError("Demo Chara load FAIL: " + e.message);
        }

        msgLayer = new _SCMDemoOverlayLayer(global.kag, rootLayer, this);
        msgLayer.setImageSize(1680, 270);
        msgLayer.setSizeToImageSize();
        msgLayer.setPos(120, 770);
        msgLayer.absolute = 30;
        msgLayer.hitThreshold = 256;
        msgLayer.visible = true;
        drawDialogue();

        closeBtn = new _SCMDemoButtonLayer(global.kag, rootLayer, "返回标题 (ESC / F9)", 280, 54, close);
        closeBtn.setPos(1600, 32);
        closeBtn.absolute = 40;
        closeBtn.visible = true;

        var bgmPath = ns.root + "assets/audio/demo_bgm.ogg";
        try {
            bgmBuf = new WaveSoundBuffer(global.kag);
            bgmBuf.open(bgmPath);
            bgmBuf.looping = true;
            bgmBuf.volume = 65000;
            bgmBuf.play();
            ns.logInfo("Demo BGM playing: " + bgmPath + " freq=" + bgmBuf.frequency + " status=" + bgmBuf.status);
        } catch (e) {
            ns.logError("Demo BGM play FAIL: " + e.message);
        }

        isOpen = true;
        ns.logInfo("Demo opened successfully.");
    }

    function close() {
        var ns = global.SenrenCustomMod;
        if (!isOpen) return;
        ns.logInfo("=== Closing Custom Mode Demo ===");

        if (bgmBuf !== void && isvalid bgmBuf) {
            try { bgmBuf.stop(); } catch (e) {}
            invalidate bgmBuf;
            bgmBuf = void;
        }
        if (seBuf !== void && isvalid seBuf) {
            try { seBuf.stop(); } catch (e) {}
            invalidate seBuf;
            seBuf = void;
        }
        if (rootLayer !== void && isvalid rootLayer) {
            invalidate rootLayer;
            rootLayer = void;
            bgLayer = void;
            charaLayer = void;
            msgLayer = void;
            closeBtn = void;
        }

        try {
            if (savedBgmVol >= 0 && typeof global.kag.bgm == "Object" && global.kag.bgm !== void) {
                global.kag.bgm.volume = savedBgmVol;
                ns.logInfo("Restored original kag.bgm.volume=" + savedBgmVol);
                savedBgmVol = -1;
            }
        } catch (e) {
            ns.logWarn("Original BGM restore skipped: " + e.message);
        }

        isOpen = false;
        onTitleState(ns.compat.isOnTitleScreen());
        ns.logInfo("Demo closed cleanly; original title restored.");
    }

    function ensureTitleButton() {
        var ns = global.SenrenCustomMod;
        if (ns.config === void || !ns.config.enableTitleButton) return;
        if (!ns.compat.isKagReady()) return;
        if (titleBtn !== void && isvalid titleBtn) return;
        titleBtn = new _SCMDemoButtonLayer(global.kag, global.kag.fore.base, "自定义模式 (F9)", 250, 52, open);
        titleBtn.setPos(1630, 28);
        titleBtn.absolute = 1900000;
        titleBtn.visible = false;
        ns.logInfo("Created non-destructive floating Title button at (1630, 28).");
    }

    function onTitleState(isOnTitle) {
        var ns = global.SenrenCustomMod;
        if (isOpen) {
            if (titleBtn !== void && isvalid titleBtn) titleBtn.visible = false;
            return;
        }
        if (ns.config !== void && ns.config.enableTitleButton && isOnTitle) {
            ensureTitleButton();
            if (titleBtn !== void && isvalid titleBtn) titleBtn.visible = true;
        } else {
            if (titleBtn !== void && isvalid titleBtn) titleBtn.visible = false;
        }
    }

    function onKeyDown(key, shift) {
        var ns = global.SenrenCustomMod;
        if (key == vkF9) {
            ns.logInfo("F9 pressed (isOpen=" + isOpen + ")");
            if (isOpen) close();
            else open();
            return true;
        }
        if (isOpen) {
            if (key == vkEsc) {
                close();
                return true;
            }
            if (key == vkRet || key == vkSpc) {
                advance();
                return true;
            }
        }
        return false;
    }

    function onSelfTestTick() {
        var ns = global.SenrenCustomMod;
        selfTestStep++;
        try {
            if (selfTestStep == 1) {
                open();
                var bgOk  = (bgLayer !== void && bgLayer.imageWidth == 1920 && bgLayer.imageHeight == 1080);
                var chOk  = (charaLayer !== void && charaLayer.imageWidth == 640 && charaLayer.imageHeight == 960);
                var bgmOk = (bgmBuf !== void && bgmBuf.status == "play");
                ns.logInfo("SELF-TEST ASSERT open: bgOk=" + bgOk + " chOk=" + chOk + " bgmOk=" + bgmOk);
            } else if (selfTestStep == 2) {
                advance();
                var seOk = (seBuf !== void && seBuf.status == "play");
                ns.logInfo("SELF-TEST ASSERT advance: lineIndex=" + lineIndex + " seOk=" + seOk);
            } else if (selfTestStep == 3) {
                close();
                ns.logInfo("SELF-TEST ASSERT close: isOpen=" + isOpen + " rootLayerVoid=" + (rootLayer === void));
                ns.logInfo("=== SELF-TEST COMPLETE ===");
                selfTestTimer.enabled = false;
            }
        } catch (e) {
            ns.logError("SELF-TEST ERR: " + e.message);
            if (selfTestTimer !== void) selfTestTimer.enabled = false;
        }
    }

    function runSelfTest() {
        var ns = global.SenrenCustomMod;
        ns.logInfo("=== SELF-TEST BEGIN ===");
        selfTestStep = 0;
        selfTestTimer = new Timer(onSelfTestTick, "");
        selfTestTimer.interval = 1200;
        selfTestTimer.enabled = true;
    }
}

global.SenrenCustomMod.demo = new _SCMDemo();
global.SenrenCustomMod.loader.registerMod(global.SenrenCustomMod.demo);
global.SenrenCustomMod.demo.onTitleState(global.SenrenCustomMod.compat.isOnTitleScreen());
'''


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--selftest", action="store_true", help="Set autoSelfTestOnce=true in mod.json")
    args = p.parse_args()

    mod_json = {
        "schemaVersion": 1,
        "enabled": True,
        "hotkey": "F9",
        "hotkeyVk": 120,
        "enableTitleButton": True,
        "autoSelfTestOnce": bool(args.selftest),
        "logLevel": "INFO",
        "mods": [
            {
                "id": "demo_title_entry",
                "name": "自定义模式入口 Demo",
                "version": "0.3.0",
                "entry": "scripts/main.tjs",
                "enabled": True,
            }
        ],
    }

    write_json("config/mod.json", mod_json)
    write_tjs("bootstrap/startup.tjs", STARTUP_TJS)
    write_tjs("bootstrap/compatibility.tjs", COMPATIBILITY_TJS)
    write_tjs("bootstrap/loader.tjs", LOADER_TJS)
    write_tjs("scripts/main.tjs", MAIN_TJS)


if __name__ == "__main__":
    main()
