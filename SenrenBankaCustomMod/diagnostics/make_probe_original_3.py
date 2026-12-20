#!/usr/bin/env python3
"""Quick probe for ev101a.pimg PSBFile layers structure + standlayer/totalTime details."""
from pathlib import Path

TJS_CODE = r'''
var _p3Log = [];
var _p3Done = false;
var _p3Timer = void;
var _p3Ticks = 0;
var _p3Root = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/";

function _o(s) { _p3Log.add(s); }
function _s(v) { if (v === void) return "void"; if (v === null) return "null"; try { return "" + v; } catch (e) { return "<err>"; } }

function _dumpObj(label, obj, maxKeys = 25) {
    if (obj === void || obj === null) { _o(label + " = " + _s(obj)); return; }
    try {
        var a = []; a.assign(obj);
        var parts = [];
        for (var i = 0; i < a.count && i < maxKeys * 2; i += 2) {
            parts.add(_s(a[i]) + "=" + _s(a[i + 1]));
        }
        _o(label + " {" + parts.join(", ") + "}");
    } catch (e) {
        _o(label + " (typeof=" + typeof obj + ") = " + _s(obj));
    }
}

function _run() {
    if (_p3Done) return;
    _p3Done = true;
    _o("=== PROBE 3: PIMG STRUCTURE & AUDIO DURATION ===");

    // 1. PSBFile ev101a.pimg
    try {
        var psb = new global.PSBFile();
        psb.load("ev101a.pimg");
        _o("ev101a.pimg size=" + psb.root.width + "x" + psb.root.height + " layers.count=" + psb.root.layers.count);
        for (var i = 0; i < psb.root.layers.count && i < 20; i++) {
            _dumpObj("  layer[" + i + "]", psb.root.layers[i], 20);
        }
        // Test reading 2.tlg entry type and whether Layer.loadImages("ev101a.pimg/2.tlg") or direct stream works
        var lkey = "2.tlg";
        var item = psb.root[lkey];
        _o("psb.root['2.tlg'] typeof=" + typeof item + " val=" + _s(item));
        var candidates = [
            "ev101a.pimg/2.tlg",
            "ev101a.pimg>2.tlg",
            "archive://evimage.xp3/ev101a.pimg/2.tlg",
            "psb://ev101a.pimg/2.tlg"
        ];
        for (var k = 0; k < candidates.count; k++) {
            _o("  exists(" + candidates[k] + ")=" + Storages.isExistentStorage(candidates[k]));
        }
        // Check if Layer.loadImages accepts ev101a.pimg/2.tlg OR PSBFile.root[key]
        var tl = new Layer(global.kag, global.kag.fore.base);
        tl.visible = false;
        try {
            tl.loadImages("ev101a.pimg/2.tlg");
            _o("  loadImages('ev101a.pimg/2.tlg') OK size=" + tl.imageWidth + "x" + tl.imageHeight);
        } catch (el) { _o("  loadImages('ev101a.pimg/2.tlg') ERR: " + el.message); }
        try {
            tl.loadImages("archive://evimage.xp3/ev101a.pimg/2.tlg");
            _o("  loadImages('archive://.../2.tlg') OK size=" + tl.imageWidth + "x" + tl.imageHeight);
        } catch (el2) { _o("  loadImages('archive://.../2.tlg') ERR: " + el2.message); }
        if (typeof global.Storages.openStream == "Object") _o("Storages.openStream exists");
        if (typeof global.Storages.fstat == "Object") {
            _dumpObj("Storages.fstat('BGM01.opus')", Storages.fstat("BGM01.opus"));
        }
        if (isvalid tl) invalidate tl;
        // Check if ev101a.pimg can be passed directly into PSDLayer or StandLayer.loadImages
        if (isvalid psb) invalidate psb;
    } catch (e) {
        _o("PSB probe ERR: " + e.message);
    }

    // 2. Check Audio: totalTime/channels via kag.bgm or after open/fstat
    try {
        var b = new WaveSoundBuffer(null);
        b.open("BGM01.opus");
        b.volume = 0;
        b.play();
        _o("BGM01.opus status=" + b.status + " totalTime=" + b.totalTime + " freq=" + b.frequency + " samplePos=" + b.samplePosition + " pos=" + b.position);
        b.stop();
        invalidate b;
    } catch (e) { _o("BGM01 ERR: " + e.message); }

    try {
        var b2 = new WaveSoundBuffer(null);
        b2.open("yos001_001.ogg");
        b2.volume = 0;
        b2.play();
        _o("yos001_001.ogg status=" + b2.status + " totalTime=" + b2.totalTime + " freq=" + b2.frequency);
        b2.stop();
        invalidate b2;
    } catch (e) { _o("yos001 ERR: " + e.message); }

    // 3. Check kag.fore.layers and native font list
    try {
        var fl = new Layer(global.kag, global.kag.fore.base);
        fl.visible = false;
        fl.font.height = 36;
        var list = fl.font.getList(0);
        var hits = [];
        for (var i = 0; i < list.count; i++) {
            var fn = list[i];
            if (fn.indexOf("思源") >= 0 || fn.indexOf("Source") >= 0 || fn.indexOf("YaHei") >= 0 || fn.indexOf("微软") >= 0 || fn.indexOf("Han") >= 0 || fn.indexOf("MTL") >= 0) {
                hits.add(fn);
            }
        }
        _o("Font.getList(0) total=" + list.count + " hits=" + hits.join(" | "));
        invalidate fl;
    } catch (e) { _o("Font.getList ERR: " + e.message); }

    // 4. Test StandLayer / PSDLayer with ev101a.pimg? Check ev101a.pimg via Layer using psb:// or world_object
    try {
        // Test loading ev101a.pimg with PSBFile image save to temp? No, check methods of Octet/PSBFile.
        var p = new global.PSBFile();
        p.load("ev101a.pimg");
        var oct = p.root["2.tlg"];
        _o("oct typeof=" + typeof oct + " length=" + (oct !== void ? oct.length : -1));
        if (typeof global.Image == "Object") _o("global.Image exists");
        if (typeof global.Octet == "Object") _o("global.Octet exists");
        // Check if Layer has any extra methods related to psb/pimg
        var la = new Layer(global.kag, global.kag.fore.base);
        la.visible = false;
        if (typeof la.loadImagesFromOctet != "undefined") _o("Layer.loadImagesFromOctet exists!");
        if (typeof la.loadImage != "undefined") _o("Layer.loadImage exists!");
        if (typeof la.assignImages != "undefined") _o("Layer.assignImages exists!");
        if (typeof global.Scripts.getObjectKeys != "undefined") _o("Scripts.getObjectKeys exists");
        // Try PSDLayer with Layer arg!
        try {
            var dl = new global.PSDLayer(la, "ev101a.pimg");
            _o("new PSDLayer(la, 'ev101a.pimg') OK! size=" + dl.width + "x" + dl.height);
            invalidate dl;
        } catch (ed) { _o("new PSDLayer(la, 'ev101a.pimg') ERR: " + ed.message); }
        try {
            var dl2 = new global.PSDLayer(global.kag, "ev101a.pimg");
            _o("new PSDLayer(kag, 'ev101a.pimg') OK!");
            invalidate dl2;
        } catch (ed2) { _o("new PSDLayer(kag, 'ev101a.pimg') ERR: " + ed2.message); }
        try {
            var dl3 = new global.PSDLayer(global.kag, global.kag.fore.base);
            _o("new PSDLayer(kag, base) OK!");
            dl3.loadImages("ev101a.pimg");
            _o("dl3.loadImages('ev101a.pimg') OK! size=" + dl3.width + "x" + dl3.height);
            invalidate dl3;
        } catch (ed3) { _o("new PSDLayer(kag, base) ERR: " + ed3.message); }
        invalidate la;
        invalidate p;
    } catch (e) { _o("PSB/PSD detail ERR: " + e.message); }

    // 5. Check kag.bgm.open / evimage pngs & uipsd/cn/dialog_cn.pimg
    try {
        var p2 = new global.PSBFile();
        p2.load("uipsd/cn/dialog_cn.pimg");
        _o("dialog_cn.pimg size=" + p2.root.width + "x" + p2.root.height + " layers=" + p2.root.layers.count);
        invalidate p2;
    } catch (e) { _o("dialog_cn.pimg ERR: " + e.message); }

    _o("=== PROBE 3 COMPLETE ===");
    try { _p3Log.save(_p3Root + "diagnostics/original_asset_probe3.log"); } catch (e) {}
    try { global.kag.closeByScript(%[ask: false]); } catch (e) {}
}

function _tick() {
    _p3Ticks++;
    if (_p3Done) { if (_p3Timer !== void) _p3Timer.enabled = false; return; }
    if (typeof global.kag != "undefined" && global.kag !== void && global.kag !== null && _p3Ticks >= 10) {
        try { _run(); } catch (e) {
            _o("UNCAUGHT ERR=" + e.message);
            try { _p3Log.save(_p3Root + "diagnostics/original_asset_probe3.log"); } catch (e2) {}
            try { global.kag.closeByScript(%[ask: false]); } catch (e3) {}
        }
        if (_p3Timer !== void) _p3Timer.enabled = false;
    }
}

try { Scripts.execStorage("startup.tjs"); } catch (e) {}
try { _p3Timer = new Timer(_tick, ""); _p3Timer.interval = 400; _p3Timer.enabled = true; } catch (e) {}
'''

out = Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod\diagnostics\probe_original_assets_3.tjs")
out.write_text(TJS_CODE, encoding="utf-16")
print(f"Wrote {out}")
