#!/usr/bin/env python3
"""Quick 10s probe to check PSDLayer ev101a.pimg pixel rendering and BG border width."""
from pathlib import Path

TJS_CODE = r'''
var _cpLog = [];
var _cpDone = false;
var _cpTimer = void;
var _cpTicks = 0;
var _cpRoot = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/";

function _o(s) { _cpLog.add(s); }
function _hex(v) { return "0x" + "%08x".sprintf(v); }

function _sample(tag, lay) {
    var w = lay.imageWidth, h = lay.imageHeight;
    var p = (w > 0 && h > 0) ? lay.getMainPixel(w \ 2, h \ 2) : -1;
    var m = (w > 0 && h > 0) ? lay.getMaskPixel(w \ 2, h \ 2) : -1;
    var c = (w > 0 && h > 0) ? lay.getMainPixel(100, 100) : -1;
    _o("[" + tag + "] size=" + w + "x" + h + " type=" + lay.type + " vis=" + lay.visible +
       " hasImg=" + lay.hasImage + " midMain=" + _hex(p) + " midMask=" + m + " (100,100)=" + _hex(c));
}

function _run() {
    if (_cpDone) return;
    _cpDone = true;
    _o("=== PSDLayer & BG Border Probe ===");

    // 1. Check BG border pixels
    try {
        var bg = new Layer(kag, kag.fore.base);
        bg.visible = false;
        bg.loadImages("神社_境内B.png");
        var lEdge = 0;
        while (lEdge < 200 && bg.getMaskPixel(lEdge, 640) < 10) lEdge++;
        var rEdge = 0;
        while (rEdge < 200 && bg.getMaskPixel(bg.imageWidth - 1 - rEdge, 640) < 10) rEdge++;
        var tEdge = 0;
        while (tEdge < 200 && bg.getMaskPixel(1110, tEdge) < 10) tEdge++;
        var bEdge = 0;
        while (bEdge < 200 && bg.getMaskPixel(1110, bg.imageHeight - 1 - bEdge) < 10) bEdge++;
        _o("[BG] 神社_境内B.png raw=" + bg.imageWidth + "x" + bg.imageHeight +
           " alphaBorder L=" + lEdge + " R=" + rEdge + " T=" + tEdge + " B=" + bEdge +
           " px(0,640)=" + _hex(bg.getMainPixel(0,640)) + " px(100,640)=" + _hex(bg.getMainPixel(100,640)));
        // Also check 街_甘味処A.png
        bg.loadImages("街_甘味処A.png");
        var l2 = 0; while (l2 < 200 && bg.getMaskPixel(l2, 640) < 10) l2++;
        var t2 = 0; while (t2 < 200 && bg.getMaskPixel(1110, t2) < 10) t2++;
        _o("[BG] 街_甘味処A.png raw=" + bg.imageWidth + "x" + bg.imageHeight + " alphaBorder L=" + l2 + " T=" + t2);
        invalidate bg;
    } catch (e) { _o("BG err: " + e.message); }

    // 2. Check PSDLayer ev101a.pimg modes
    try {
        var dl = new global.PSDLayer(kag, kag.fore.base);
        dl.visible = false;
        dl.loadImages("ev101a.pimg");
        _sample("after_load", dl);
        try { _o("getVisible('Aa')=" + dl.getVisible("Aa") + " getVisible('Ab')=" + dl.getVisible("Ab") + " getVisible('Ba')=" + dl.getVisible("Ba")); } catch (eg) { _o("getVisible err=" + eg.message); }

        dl.refreshImage();
        _sample("after_refresh", dl);

        try { dl.hideAll(); dl.setVisible("Aa", true); dl.refreshImage(); _sample("after_hideAll_setAa", dl); } catch (e1) { _o("e1=" + e1.message); }
        try { dl.setDiff("Aa"); _sample("after_setDiff_Aa", dl); } catch (e2) { _o("e2=" + e2.message); }
        try { dl.updateDisp(); _sample("after_updateDisp", dl); } catch (e3) { _o("e3=" + e3.message); }
        try { dl.redrawRegion(0, 0, 1920, 1080); _sample("after_redrawRegion", dl); } catch (e4) { _o("e4=" + e4.message); }

        // Test copying from dl onto a normal Layer and also check dl.children
        _o("dl.children.count=" + dl.children.count);
        for (var i = 0; i < dl.children.count && i < 5; i++) {
            _sample("dl.child[" + i + "]", dl.children[i]);
        }

        // Test fresh load + NO hideAll + saveLayerImage directly?
        var dl2 = new global.PSDLayer(kag, kag.fore.base);
        dl2.visible = false;
        dl2.loadImages("ev101a.pimg");
        try { dl2.setVisible("Aa", true); } catch (e5) {}
        try { dl2.setDiff("Aa"); } catch (e6) {}
        try { dl2.redrawRect(0, 0, 1920, 1080); } catch (e7) {}
        try { dl2.refreshImage(); } catch (e8) {}
        _sample("dl2_fresh", dl2);

        // Save dl2 directly and inspect copy
        var dst = new Layer(kag, kag.fore.base);
        dst.visible = false;
        dst.setImageSize(1920, 1080);
        dst.setSizeToImageSize();
        dst.fillRect(0, 0, 1920, 1080, 0xFF000000);
        try { dst.copyRect(0, 0, dl2, 0, 0, 1920, 1080); _sample("dst_after_copyRect", dst); } catch (ec) { _o("copyRect err=" + ec.message); }
        try { dst.assignImages(dl2); _sample("dst_after_assign", dst); } catch (ea) { _o("assign err=" + ea.message); }
        try { dst.saveLayerImage(_cpRoot + "diagnostics/shots_original/cg_direct_test.bmp", "bmp"); } catch (es) {}

        // Also check END_normal.PNG pixels!
        var en = new Layer(kag, kag.fore.base);
        en.visible = false;
        en.loadImages("END_normal.PNG");
        _sample("END_normal.PNG", en);

        invalidate en;
        invalidate dst;
        invalidate dl2;
        invalidate dl;
    } catch (e) { _o("PSD err: " + e.message); }

    _o("=== DONE ===");
    try { _cpLog.save(_cpRoot + "diagnostics/cg_border_probe.log"); } catch (e) {}
    try { global.kag.closeByScript(%[ask: false]); } catch (e) {}
}

function _tick() {
    _cpTicks++;
    if (_cpDone) { if (_cpTimer !== void) _cpTimer.enabled = false; return; }
    if (typeof global.kag != "undefined" && global.kag !== void && global.kag !== null && _cpTicks >= 10) {
        try { _run(); } catch (e) {
            _o("ERR=" + e.message);
            try { _cpLog.save(_cpRoot + "diagnostics/cg_border_probe.log"); } catch (e2) {}
            try { global.kag.closeByScript(%[ask: false]); } catch (e3) {}
        }
        if (_cpTimer !== void) _cpTimer.enabled = false;
    }
}

try { Scripts.execStorage("startup.tjs"); } catch (e) {}
try { _cpTimer = new Timer(_tick, ""); _cpTimer.interval = 400; _cpTimer.enabled = true; } catch (e) {}
'''
Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod\diagnostics\probe_cg_border.tjs").write_text(TJS_CODE, encoding="utf-16")
print("Wrote probe_cg_border.tjs")
