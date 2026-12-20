#!/usr/bin/env python3
"""Generate UTF-16LE BOM asset_compat_test.tjs to test all 15 external image/audio samples inside SenrenBanka."""
from pathlib import Path

DIAG = Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod\diagnostics")

CODE = r'''
var _acLog = [];
var _acBase = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/assets/";
var _acDone = false;
var _acTimer = void;
var _acTicks = 0;

function _acOut(s) {
    _acLog.add(s);
}

function _acTestImage(relPath, checkAlpha) {
    var full = _acBase + relPath;
    var exists = false;
    try { exists = Storages.isExistentStorage(full); } catch(e) { _acOut("IMG " + relPath + " | EXISTS_ERR=" + e.message); return; }
    if (!exists) {
        _acOut("IMG " + relPath + " | EXISTS=0");
        return;
    }
    var lay = void;
    try {
        lay = new Layer(kag, kag.fore.base);
        lay.visible = false;
        lay.loadImages(full);
        var w = lay.imageWidth;
        var h = lay.imageHeight;
        var has = lay.hasImage;
        var extra = "";
        if (checkAlpha && w > 150 && h > 150) {
            var m0 = -1, m1 = -1, m2 = -1;
            var c0 = -1, c1 = -1, c2 = -1;
            try {
                m0 = lay.getMaskPixel(10, 10);
                m1 = lay.getMaskPixel(140, 10);
                m2 = lay.getMaskPixel(10, 140);
                c0 = lay.getMainPixel(10, 10);
                c1 = lay.getMainPixel(140, 10);
                c2 = lay.getMainPixel(10, 140);
            } catch(e2) {}
            extra = " | alpha(10,10)=" + m0 + " alpha(140,10)=" + m1 + " alpha(10,140)=" + m2 +
                    " rgb(140,10)=" + ("%06x".sprintf(c1)) + " rgb(10,140)=" + ("%06x".sprintf(c2)) +
                    " type=" + lay.type;
        }
        _acOut("IMG " + relPath + " | EXISTS=1 | DECODE=OK | size=" + w + "x" + h + " hasImage=" + has + extra);
    } catch(e) {
        _acOut("IMG " + relPath + " | EXISTS=1 | DECODE=FAIL | ERR=" + e.message);
    }
    if (lay !== void && isvalid lay) invalidate lay;
}

function _acTestAudio(relPath) {
    var full = _acBase + relPath;
    var exists = false;
    try { exists = Storages.isExistentStorage(full); } catch(e) { _acOut("AUD " + relPath + " | EXISTS_ERR=" + e.message); return; }
    if (!exists) {
        _acOut("AUD " + relPath + " | EXISTS=0");
        return;
    }
    var buf = void;
    try {
        buf = new WaveSoundBuffer(kag);
        buf.volume = 0; // silent during automated compat probe
        buf.open(full);
        var tt = -1, fr = -1, ch = -1, bt = -1;
        try { tt = buf.totalTime; } catch(e2) {}
        try { fr = buf.frequency; } catch(e2) {}
        try { ch = buf.channels; } catch(e2) {}
        try { bt = buf.bitsPerSample; } catch(e2) {}
        var stBefore = ""; try { stBefore = buf.status; } catch(e2) {}
        buf.play();
        var stPlay = ""; try { stPlay = buf.status; } catch(e2) {}
        buf.stop();
        var stStop = ""; try { stStop = buf.status; } catch(e2) {}
        _acOut("AUD " + relPath + " | EXISTS=1 | OPEN=OK | totalTime=" + tt + "ms freq=" + fr + " ch=" + ch + " bits=" + bt + " | status=" + stBefore + "->" + stPlay + "->" + stStop);
    } catch(e) {
        _acOut("AUD " + relPath + " | EXISTS=1 | OPEN=FAIL | ERR=" + e.message);
    }
    if (buf !== void && isvalid buf) {
        try { buf.stop(); } catch(e3) {}
        invalidate buf;
    }
}

function _acRunAll() {
    if (_acDone) return;
    _acDone = true;
    _acOut("=== ASSET COMPATIBILITY TEST START ===");
    _acOut("Engine: " + System.versionString + " | Base: " + _acBase);

    _acOut("--- IMAGES ---");
    _acTestImage("ui/compat_test/test_rgb.png", false);
    _acTestImage("ui/compat_test/test_rgba.png", true);
    _acTestImage("ui/compat_test/test_hd_1920x1080.png", false);
    _acTestImage("ui/compat_test/test_baseline.jpg", false);
    _acTestImage("ui/compat_test/test_progressive.jpg", false);
    _acTestImage("ui/compat_test/test_lossy.webp", false);
    _acTestImage("ui/compat_test/test_lossless_rgba.webp", true);
    _acTestImage("backgrounds/demo_bg.png", false);
    _acTestImage("characters/demo_chara.png", true);

    _acOut("--- AUDIO ---");
    _acTestAudio("audio/compat_test/test_pcm16_44k.wav");
    _acTestAudio("audio/compat_test/test_pcm16_48k.wav");
    _acTestAudio("audio/compat_test/test_pcm24_48k.wav");
    _acTestAudio("audio/compat_test/test_vorbis_44k.ogg");
    _acTestAudio("audio/compat_test/test_vorbis_48k.ogg");
    _acTestAudio("audio/compat_test/test_opus_48k.opus");
    _acTestAudio("audio/compat_test/test_mp3_44k.mp3");
    _acTestAudio("audio/compat_test/test_mp3_48k.mp3");
    _acTestAudio("audio/demo_bgm.ogg");
    _acTestAudio("audio/demo_se.wav");

    _acOut("=== ASSET COMPATIBILITY TEST COMPLETE ===");
    try { _acLog.save("d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/asset_compat_runtime.log"); } catch(e) {}
}

function _acTick() {
    _acTicks++;
    if (_acDone) {
        if (_acTimer !== void) _acTimer.enabled = false;
        return;
    }
    if (typeof global.kag != "undefined" && global.kag !== void && global.kag !== null && _acTicks >= 12) {
        _acRunAll();
        _acTimer.enabled = false;
    }
}

try {
    Scripts.execStorage("startup.tjs");
} catch(e) {
    _acOut("chain ERR=" + e.message);
}

try {
    _acTimer = new Timer(_acTick, "");
    _acTimer.interval = 500;
    _acTimer.enabled = true;
} catch(e) {
    _acOut("timer ERR=" + e.message);
    try { _acLog.save("d:/Projects/Senrenbanka/SenrenBankaCustomMod/diagnostics/asset_compat_runtime.log"); } catch(e2) {}
}
'''

out = DIAG / "asset_compat_test.tjs"
out.write_bytes(b"\xff\xfe" + CODE.encode("utf-16le"))
print(f"Wrote {out}")
