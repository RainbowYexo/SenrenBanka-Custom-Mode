#!/usr/bin/env python3
"""Generate probe_select_ui.tjs (UTF-16LE BOM) to inspect image/select_normal.png & select_on.png."""
from pathlib import Path

TJS_CODE = r'''
var _psLog = [];
var _psDone = false;
var _psTimer = void;
var _psTicks = 0;
var _psRoot = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/";
var _psShotDir = _psRoot + "diagnostics/shots_step4/";

function _o(s) { _psLog.add(s); }
function _hex(v) { return "0x" + "%08x".sprintf(v); }

function _run() {
    if (_psDone) return;
    _psDone = true;
    _o("=== STAGE 1: OFFICIAL SELECT TEXTURE PROBE ===");

    var comp = new Layer(kag, kag.fore.base);
    comp.visible = false;
    comp.setImageSize(1200, 460);
    comp.setSizeToImageSize();
    comp.face = dfAuto;
    comp.holdAlpha = false;
    comp.fillRect(0, 0, 1200, 460, 0xFF2B2430);

    var n = new Layer(kag, kag.fore.base);
    n.visible = false;
    n.loadImages("image/select_normal.png");
    _o("select_normal.png size=" + n.imageWidth + "x" + n.imageHeight + " type=" + n.type +
       " center=" + _hex(n.getMainPixel(n.imageWidth \ 2, n.imageHeight \ 2)) +
       " centerMask=" + n.getMaskPixel(n.imageWidth \ 2, n.imageHeight \ 2) +
       " cornerMask=" + n.getMaskPixel(0, 0));
    comp.operateRect(99, 40, n, 0, 0, n.imageWidth, n.imageHeight, omAlpha, 255);

    var on = new Layer(kag, kag.fore.base);
    on.visible = false;
    on.loadImages("image/select_on.png");
    _o("select_on.png size=" + on.imageWidth + "x" + on.imageHeight + " type=" + on.type +
       " center=" + _hex(on.getMainPixel(on.imageWidth \ 2, on.imageHeight \ 2)) +
       " centerMask=" + on.getMaskPixel(on.imageWidth \ 2, on.imageHeight \ 2) +
       " cornerMask=" + on.getMaskPixel(0, 0));
    comp.operateRect(99, 240, on, 0, 0, on.imageWidth, on.imageHeight, omAlpha, 255);

    comp.saveLayerImage(_psShotDir + "probe_select_ui.bmp", "bmp");
    _o("Saved probe_select_ui.bmp");

    invalidate on;
    invalidate n;
    invalidate comp;
    _o("=== DONE ===");
    try { _psLog.save(_psRoot + "diagnostics/step4_select_probe.log"); } catch (e) {}
    try { global.kag.closeByScript(%[ask: false]); } catch (e) {}
}

function _tick() {
    _psTicks++;
    if (_psDone) { if (_psTimer !== void) _psTimer.enabled = false; return; }
    if (typeof global.kag != "undefined" && global.kag !== void && global.kag !== null && _psTicks >= 8) {
        try { _run(); } catch (e) {
            _o("ERR=" + e.message);
            try { _psLog.save(_psRoot + "diagnostics/step4_select_probe.log"); } catch (e2) {}
            try { global.kag.closeByScript(%[ask: false]); } catch (e3) {}
        }
        if (_psTimer !== void) _psTimer.enabled = false;
    }
}

try { Scripts.execStorage("startup.tjs"); } catch (e) {}
try { _psTimer = new Timer(_tick, ""); _psTimer.interval = 400; _psTimer.enabled = true; } catch (e) {}
'''
Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod\diagnostics\probe_select_ui.tjs").write_bytes(b"\xff\xfe" + TJS_CODE.replace("\r\n", "\n").encode("utf-16le"))
print("Wrote probe_select_ui.tjs")
