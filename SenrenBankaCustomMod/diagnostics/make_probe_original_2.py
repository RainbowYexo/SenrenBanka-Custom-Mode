#!/usr/bin/env python3
"""Generate probe_original_assets_2.tjs (UTF-16LE BOM) to test WaveSoundBuffer(null), PSBFile/.pimg, stand .txt layout, and fonts."""
from pathlib import Path

TJS_CODE = r'''// Follow-up live probe for audio, stand layout txt, PSBFile/.pimg, and embedded fonts
var _p2Log = [];
var _p2Done = false;
var _p2Timer = void;
var _p2Ticks = 0;
var _p2Root = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/";
var _p2Insp = _p2Root + "diagnostics/inspected/";
var _p2Json = [];

function _o(s) { _p2Log.add(s); }
function _s(v) {
    if (v === void) return "void";
    if (v === null) return "null";
    try { return "" + v; } catch (e) { return "<unprintable>"; }
}
function _j(s) {
    var out = "";
    var str = _s(s);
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

function _exp(src, dst) {
    try {
        if (!Storages.isExistentStorage(src)) { _o("[EXP] MISSING: " + src); return; }
        var a = [];
        a.load(src);
        a.save(_p2Insp + dst);
        _o("[EXP] OK: " + src + " -> " + dst + " (lines=" + a.count + ")");
    } catch (e) {
        _o("[EXP] ERR: " + src + " -> " + e.message);
    }
}

function _testSnd(cat, name) {
    var ex = false, openOk = false, playOk = false;
    var statusStr = "", totalMs = 0, freq = 0, ch = 0, err = "", placed = "";
    try {
        ex = Storages.isExistentStorage(name);
        if (ex) {
            try { placed = Storages.getPlacedPath(name); } catch (ep) {}
            var buf = new WaveSoundBuffer(null);
            try {
                buf.open(name);
                openOk = true;
                buf.volume = 0;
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
    _o("[SND:" + cat + "] " + name + " | exists=" + ex + " | openOk=" + openOk +
       " | playOk=" + playOk + " | status=" + statusStr + " | totalMs=" + totalMs +
       " | freq=" + freq + " | ch=" + ch + (err != "" ? (" | err=" + err) : ""));
    _p2Json.add('  {"kind":"audio","category":' + _j(cat) +
        ',"storage":' + _j(name) +
        ',"exists":' + (ex ? "true" : "false") +
        ',"openOk":' + (openOk ? "true" : "false") +
        ',"playOk":' + (playOk ? "true" : "false") +
        ',"status":' + _j(statusStr) +
        ',"totalMs":' + totalMs +
        ',"frequency":' + freq +
        ',"channels":' + ch +
        ',"placed":' + _j(placed) +
        ',"error":' + _j(err) + '}');
}

function _probeDictKeys(tag, obj) {
    if (obj === void || obj === null) { _o("[" + tag + "] " + _s(obj)); return; }
    try {
        var a = [];
        a.assign(obj);
        var ks = [];
        for (var i = 0; i < a.count && i < 60; i += 2) ks.add(_s(a[i]));
        _o("[" + tag + "] count=" + (a.count \ 2) + " keys=" + ks.join(", "));
    } catch (e) {
        _o("[" + tag + "] assign err=" + e.message + " typeof=" + typeof obj);
    }
}

function _probePimg() {
    _o("--- PIMG / PSBFile / PSDLayer PROBE ---");
    _probeDictKeys("PSBFile", global.PSBFile);
    _probeDictKeys("PSDLayer", global.PSDLayer);
    _probeDictKeys("StandLayer", global.StandLayer);
    _probeDictKeys("StandInformation", global.StandInformation);

    // Try instantiating StandLayer / StandInformation? No, test PSBFile & PSDLayer read-only!
    try {
        var psb = new global.PSBFile();
        _o("[PSB] new PSBFile() OK");
        var ok = psb.load("ev101a.pimg");
        _o("[PSB] psb.load('ev101a.pimg') -> " + ok);
        try { _o("[PSB] type=" + _s(psb.type) + " root=" + _s(psb.root)); } catch (e1) {}
        _probeDictKeys("PSB.root", psb.root);
        if (isvalid psb) invalidate psb;
    } catch (e) {
        _o("[PSB] test ERR: " + e.message);
    }

    try {
        var psd = new global.PSDLayer();
        _o("[PSD] new PSDLayer() OK");
        var ok2 = psd.load("ev101a.pimg");
        _o("[PSD] psd.load('ev101a.pimg') -> " + ok2 + " size=" + psd.width + "x" + psd.height);
        try { _o("[PSD] layers.count=" + psd.layers.count); } catch (e2) {}
        if (isvalid psd) invalidate psd;
    } catch (e) {
        _o("[PSD] test ERR: " + e.message);
    }

    // Also try Layer.loadImages with StandLayer or check kag.fore.layers[0] class
    try {
        var msg0 = global.kag.fore.messages[0];
        _o("[MSG0] class? hasImage=" + msg0.hasImage + " size=" + msg0.width + "x" + msg0.height + " pos=(" + msg0.left + "," + msg0.top + ")");
        // Check if world_object.createLayer or StandLayer loads a stand
        var sl = new global.StandLayer(global.kag, global.kag.fore.base);
        _o("[STANDLAYER] new StandLayer() OK");
        if (isvalid sl) invalidate sl;
    } catch (e) {
        _o("[STANDLAYER] ctor ERR: " + e.message);
    }

    // Inspect ev101a.pimg via world_object.getImageSource('ev101a.pimg') or ev101a.pimg via Layer.loadImages variants
    try {
        var is2 = global.world_object.getImageSource("ev101a.pimg");
        _probeDictKeys("wo.getImageSource('ev101a.pimg')", is2);
    } catch (e) {
        _o("[WO] getImageSource('ev101a.pimg') ERR: " + e.message);
    }
    try {
        // Test loading pimg with Layer on kag
        var ltest = new Layer(global.kag, global.kag.fore.base);
        ltest.visible = false;
        var ret = global.world_object.getImageData("ev101a");
        _probeDictKeys("wo.getImageData('ev101a')", ret);
        _o("[WO] ev101a storage=" + _s(ret.storage));
        if (isvalid ltest) invalidate ltest;
    } catch (e) {
        _o("[WO] getImageData inspect ERR: " + e.message);
    }
}

function _probeFonts() {
    _o("--- FONT CHECK ---");
    try {
        var msg0 = global.kag.fore.messages[0];
        _o("[FONT] msg0.font.face=" + msg0.font.face + " userFace=" + _s(msg0.userFace) + " defaultFace=" + _s(msg0.defaultFace));
    } catch (e) { _o("[FONT] msg0 err=" + e.message); }
    try {
        if (typeof global.kag.chDefaultFace != "undefined") _o("[FONT] kag.chDefaultFace=" + _s(global.kag.chDefaultFace));
    } catch (e) {}
    try {
        var lay = new Layer(global.kag, global.kag.fore.base);
        lay.visible = false;
        lay.font.height = 36;
        // Use getList if available
        if (typeof lay.font.getList == "Object") {
            var fl = lay.font.getList();
            _o("[FONT] total system/loaded fonts=" + fl.count);
            var matched = [];
            for (var i = 0; i < fl.count; i++) {
                var fn = fl[i];
                if (fn.indexOf("Source") >= 0 || fn.indexOf("Noto") >= 0 || fn.indexOf("YaHei") >= 0 ||
                    fn.indexOf("Han") >= 0 || fn.indexOf("Sim") >= 0 || fn.indexOf("MTL") >= 0 ||
                    fn.indexOf("思源") >= 0 || fn.indexOf("微软") >= 0 || fn.indexOf("黑体") >= 0) {
                    matched.add(fn);
                }
            }
            _o("[FONT] matched=" + matched.join(" | "));
        } else {
            _o("[FONT] lay.font.getList not available");
        }
        if (isvalid lay) invalidate lay;
    } catch (e2) {
        _o("[FONT] getList err=" + e2.message);
    }
    try {
        _o("[KAG] fontLoader=" + typeof global.kag.fontLoader + " global.embFontLoader=" + typeof global.embFontLoader);
        if (typeof global.Font == "Object") _probeDictKeys("global.Font", global.Font);
    } catch (e3) {}
}

function _run() {
    if (_p2Done) return;
    _p2Done = true;
    _o("=== ORIGINAL ASSET PROBE 2 ===");

    _o("--- 1. EXPORT STAND LAYOUT TXT ---");
    _exp("１芳乃/芳乃a.txt", "yoshino_a.txt");
    _exp("１芳乃/芳乃a_0.txt", "yoshino_a_0.txt");
    _exp("１芳乃/芳乃b.txt", "yoshino_b.txt");
    _exp("３ムラサメ/ムラサメa.txt", "murasame_a.txt");
    _exp("３ムラサメ/ムラサメa_0.txt", "murasame_a_0.txt");
    _exp("３ムラサメ/ムラサメb.txt", "murasame_b.txt");

    _o("--- 2. AUDIO TEST WITH WaveSoundBuffer(null) ---");
    var bgms = ["BGM01.opus", "BGM02.opus", "BGM04.opus", "BGM05.opus", "BGM11.opus"];
    for (var i = 0; i < bgms.count; i++) _testSnd("bgm", bgms[i]);

    var ses = [
        "sound/▽ドア開ける／玄関（引き戸）.ogg",
        "sound/★刀／抜く.ogg",
        "sound/≪エフェクト10.ogg",
        "sound/SD101.ogg",
        "sound/↓足音／道.ogg"
    ];
    for (var i = 0; i < ses.count; i++) _testSnd("se", ses[i]);

    var voices = [
        "yos001_001.ogg", "yos001_002.ogg", "yos001_003.ogg",
        "mur001_001.ogg", "mur001_002.ogg", "mur001_003.ogg"
    ];
    for (var i = 0; i < voices.count; i++) _testSnd("voice", voices[i]);

    _probePimg();
    _probeFonts();

    _o("=== PROBE 2 COMPLETE ===");
    try { _p2Log.save(_p2Root + "diagnostics/original_asset_probe2.log"); } catch (e) {}
    try {
        var jout = ["["];
        for (var j = 0; j < _p2Json.count; j++) {
            jout.add(_p2Json[j] + (j < _p2Json.count - 1 ? "," : ""));
        }
        jout.add("]");
        jout.save(_p2Root + "diagnostics/original_asset_probe2.json");
    } catch (e2) {}
    try { global.kag.closeByScript(%[ask: false]); } catch (e3) {}
}

function _tick() {
    _p2Ticks++;
    if (_p2Done) { if (_p2Timer !== void) _p2Timer.enabled = false; return; }
    if (typeof global.kag != "undefined" && global.kag !== void && global.kag !== null && _p2Ticks >= 10) {
        try { _run(); } catch (e) {
            _o("UNCAUGHT ERR=" + e.message);
            try { _p2Log.save(_p2Root + "diagnostics/original_asset_probe2.log"); } catch (e2) {}
            try { global.kag.closeByScript(%[ask: false]); } catch (e3) {}
        }
        if (_p2Timer !== void) _p2Timer.enabled = false;
    }
}

try { Scripts.execStorage("startup.tjs"); } catch (e) { _o("chain ERR=" + e.message); }
try { _p2Timer = new Timer(_tick, ""); _p2Timer.interval = 400; _p2Timer.enabled = true; } catch (e) {}
'''

out = Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod\diagnostics\probe_original_assets_2.tjs")
out.write_text(TJS_CODE, encoding="utf-16")
print(f"Wrote {out} ({out.stat().st_size} bytes)")
