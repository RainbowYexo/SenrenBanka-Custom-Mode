#!/usr/bin/env python3
"""Generate probe_step3_ui_audio.tjs (UTF-16LE BOM) for official UI & WaveSoundBuffer probe."""
from pathlib import Path

TJS_CODE = r'''// Stage A.1 Live Probe: Official UI (window_cn.pimg, backlog_cn.pimg, sys sprites) & WaveSoundBuffer
var _s3pLog = [];
var _s3pDone = false;
var _s3pTimer = void;
var _s3pTicks = 0;
var _s3pRoot = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/";
var _s3pShotDir = _s3pRoot + "diagnostics/shots_step3/";
var _s3pWsbEvents = [];

function _o(s) { _s3pLog.add(s); }
function _s(v) { if (v === void) return "void"; if (v === null) return "null"; try { return "" + v; } catch (e) { return "<err>"; } }

class _ProbeWsb extends WaveSoundBuffer {
    var tag = "";
    function _ProbeWsb(t) {
        super.WaveSoundBuffer(null);
        tag = t;
    }
    function onStatusChanged(st) {
        _s3pWsbEvents.add(tag + "->" + st);
    }
}

function _probePimgLayers(tag, path, saveBmp = "") {
    _o("--- PIMG: " + path + " ---");
    if (!Storages.isExistentStorage(path)) {
        _o("[" + tag + "] MISSING: " + path);
        return;
    }
    try {
        var psb = new global.PSBFile();
        psb.load(path);
        _o("[" + tag + "] canvas=" + psb.root.width + "x" + psb.root.height + " layers=" + psb.root.layers.count);
        for (var i = 0; i < psb.root.layers.count; i++) {
            var ly = psb.root.layers[i];
            _o("  L[" + i + "] id=" + _s(ly.layer_id) + " grp=" + _s(ly.group_layer_id) +
               " type=" + _s(ly.layer_type) + " vis=" + _s(ly.visible) + " op=" + _s(ly.opacity) +
               " rect=(" + _s(ly.left) + "," + _s(ly.top) + "," + _s(ly.width) + "," + _s(ly.height) + ")" +
               " name=" + _s(ly.name));
        }
        invalidate psb;
    } catch (e) {
        _o("[" + tag + "] PSB err=" + e.message);
    }

    if (saveBmp != "") {
        try {
            var dl = new global.PSDLayer(global.kag, global.kag.fore.base);
            dl.visible = false;
            dl.loadImages(path);
            dl.updateDisp();
            _o("[" + tag + "] PSDLayer size=" + dl.width + "x" + dl.height +
               " midMask=" + dl.getMaskPixel(dl.width \ 2, dl.height \ 2) +
               " botMask=" + dl.getMaskPixel(dl.width \ 2, dl.height - 120));
            // Composite over dark gray checkerboard/bg so transparent regions are obvious
            var comp = new Layer(global.kag, global.kag.fore.base);
            comp.visible = false;
            comp.setImageSize(dl.width, dl.height);
            comp.setSizeToImageSize();
            comp.fillRect(0, 0, dl.width, dl.height, 0xFF335544);
            comp.operateRect(0, 0, dl, 0, 0, dl.width, dl.height, omAlpha, 255);
            comp.saveLayerImage(_s3pShotDir + saveBmp, "bmp");
            _o("[" + tag + "] saved " + saveBmp);
            invalidate comp;
            invalidate dl;
        } catch (e2) {
            _o("[" + tag + "] PSDLayer render err=" + e2.message);
        }
    }
}

function _probeSprite(path) {
    var ex = Storages.isExistentStorage(path);
    var w = 0, h = 0, tp = 0, err = "";
    if (ex) {
        try {
            var lay = new Layer(global.kag, global.kag.fore.base);
            lay.visible = false;
            lay.loadImages(path);
            w = lay.imageWidth;
            h = lay.imageHeight;
            tp = lay.type;
            invalidate lay;
        } catch (e) { err = e.message; }
    }
    _o("[SPRITE] " + path + " exists=" + ex + " size=" + w + "x" + h + " type=" + tp + (err != "" ? (" err=" + err) : ""));
}

function _probeAudio() {
    _o("--- AUDIO SUBCLASS & PAUSE/VOLUME PROBE ---");
    try {
        var b = new _ProbeWsb("bgm1");
        b.open("BGM01.opus");
        b.volume = 100000;
        b.looping = true;
        b.play();
        _o("[BGM] play status=" + b.status + " vol=" + b.volume + " totalMs=" + b.totalTime + " pos=" + b.position);
        b.volume = 50000;
        _o("[BGM] after vol=50000 -> " + b.volume);
        b.volume = 0;
        _o("[BGM] after vol=0 -> " + b.volume);
        try {
            b.paused = true;
            _o("[BGM] paused=true -> paused=" + b.paused + " status=" + b.status + " pos=" + b.position);
            b.paused = false;
            _o("[BGM] paused=false -> paused=" + b.paused + " status=" + b.status);
        } catch (ep) {
            _o("[BGM] paused ERR=" + ep.message);
        }
        b.stop();
        _o("[BGM] after stop status=" + b.status);
        invalidate b;
    } catch (e) {
        _o("[BGM] probe ERR=" + e.message);
    }

    try {
        var s = new _ProbeWsb("se1");
        s.open("sound/★刀／抜く.ogg");
        s.volume = 0;
        s.looping = false;
        s.play();
        _o("[SE] play status=" + s.status + " totalMs=" + s.totalTime);
        s.stop();
        _o("[SE] after stop status=" + s.status);
        invalidate s;
    } catch (e2) {
        _o("[SE] probe ERR=" + e2.message);
    }

    _o("[WSB EVENTS] " + _s3pWsbEvents.join(", "));
    try {
        _o("[KAG.BGM] vol=" + global.kag.bgm.volume + " typeof currentBuffer=" + typeof global.kag.bgm.currentBuffer);
    } catch (e3) { _o("[KAG.BGM] err=" + e3.message); }
}

function _run() {
    if (_s3pDone) return;
    _s3pDone = true;
    _o("=== STAGE A.1 PROBE: OFFICIAL UI & AUDIO ===");

    _probePimgLayers("WIN_CN", "uipsd/cn/window_cn.pimg", "probe_window_cn.bmp");
    _probePimgLayers("BACKLOG_CN", "uipsd/cn/backlog_cn.pimg", "probe_backlog_cn.bmp");

    _o("--- SYS SPRITES ---");
    _probeSprite("image/sys/clickglyph.png");
    _probeSprite("image/sys/autoskipmark.png");
    _probeSprite("image/select_normal.png");
    _probeSprite("image/select_on.png");
    _probeSprite("rule/rule_1.png");

    // Check window_cn.func if exists
    _o("[FUNC] uipsd/_func/window.func exists=" + Storages.isExistentStorage("uipsd/_func/window.func"));
    if (Storages.isExistentStorage("uipsd/_func/window.func")) {
        try {
            var fa = []; fa.load("uipsd/_func/window.func");
            fa.save(_s3pRoot + "diagnostics/inspected/window_func.txt");
            _o("[FUNC] exported window.func lines=" + fa.count);
        } catch (ef) {}
    }

    _probeAudio();
    _o("=== PROBE COMPLETE ===");
    try { _s3pLog.save(_s3pRoot + "diagnostics/step3_ui_audio_probe.log"); } catch (e) {}
    try { global.kag.closeByScript(%[ask: false]); } catch (e) {}
}

function _tick() {
    _s3pTicks++;
    if (_s3pDone) { if (_s3pTimer !== void) _s3pTimer.enabled = false; return; }
    if (typeof global.kag != "undefined" && global.kag !== void && global.kag !== null && _s3pTicks >= 10) {
        try { _run(); } catch (e) {
            _o("UNCAUGHT ERR=" + e.message);
            try { _s3pLog.save(_s3pRoot + "diagnostics/step3_ui_audio_probe.log"); } catch (e2) {}
            try { global.kag.closeByScript(%[ask: false]); } catch (e3) {}
        }
        if (_s3pTimer !== void) _s3pTimer.enabled = false;
    }
}

try { Scripts.execStorage("startup.tjs"); } catch (e) {}
try { _s3pTimer = new Timer(_tick, ""); _s3pTimer.interval = 400; _s3pTimer.enabled = true; } catch (e) {}
'''
out = Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod\diagnostics\probe_step3_ui_audio.tjs")
out.write_bytes(b"\xff\xfe" + TJS_CODE.replace("\r\n", "\n").encode("utf-16le"))
print(f"Wrote {out} ({out.stat().st_size} bytes)")
