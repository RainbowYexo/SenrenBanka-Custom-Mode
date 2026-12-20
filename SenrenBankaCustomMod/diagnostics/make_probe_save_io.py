#!/usr/bin/env python3
"""Generate Phase 4-5 TJS2 disk-write probe scripts (UTF-16LE BOM)."""
from pathlib import Path

DIAG = Path(r"D:\Projects\Senrenbanka\SenrenBankaCustomMod\diagnostics")

WRITE_SRC = r"""// Phase 4-5 Live Steam TJS2 Disk-Write Capability Probe (Run 1: Write/Overwrite/Delete/Error/Thumbnail)
var _pLog = [];
var _pDone = false;
var _pTimer = void;
var _pTicks = 0;
var _pRoot = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/";
var _pDir = _pRoot + "saves/probe/";

function _o(s) { _pLog.add(s); }

function _runProbeWrite() {
    if (_pDone) return;
    _pDone = true;
    _o("=== PHASE 4-5 TJS2 DISK-WRITE PROBE (RUN 1: WRITE) ===");
    _o("Engine: " + System.versionString + " | Res: " + kag.scWidth + "x" + kag.scHeight);

    try {
        Scripts.execStorage(_pRoot + "bootstrap/loader.tjs");
        _o("[INFO] Loaded bootstrap/loader.tjs");
    } catch (e) {
        _o("[WARN] loader.tjs load err: " + e.message);
    }

    // 0. API availability check
    _o("--- 0. STORAGE API AVAILABILITY ---");
    _o("typeof [].save = " + (typeof ([].save)));
    _o("typeof [].save2 = " + (typeof ([].save2)));
    _o("typeof [].saveStruct = " + (typeof ([].saveStruct)));
    _o("typeof (%[]).saveStruct = " + (typeof ((%[]).saveStruct)));
    _o("typeof Scripts.evalStorage = " + (typeof Scripts.evalStorage));
    _o("typeof Storages.deleteFile = " + (typeof Storages.deleteFile));
    _o("typeof Storages.renameFile = " + (typeof Storages.renameFile));
    _o("typeof Storages.copyFile = " + (typeof Storages.copyFile));
    _o("typeof Storages.isExistentStorage = " + (typeof Storages.isExistentStorage));
    _o("typeof Storages.isExistentDirectory = " + (typeof Storages.isExistentDirectory));
    _o("typeof Storages.getLocalName = " + (typeof Storages.getLocalName));
    _o("typeof System.createDirectory = " + (typeof System.createDirectory));
    _o("typeof global.kag.safeSaveStruct = " + (typeof global.kag.safeSaveStruct));
    _o("isExistentDirectory(probe) = " + Storages.isExistentDirectory(_pDir));
    _o("isExistentDirectory(nonexistent) = " + Storages.isExistentDirectory(_pRoot + "saves/probe_nonexistent_dir/"));

    var titleCn = "暮色中的约定（双路线原创分支 Demo）";
    var dlgCn = "朝武芳乃：谢谢你留下来陪我……「下次也一起吧」";
    var jsonStr = "{\"schemaVersion\":1,\"title\":\"" + titleCn + "\",\"dialogue\":\"" + dlgCn + "\",\"flag\":true,\"num\":42,\"flt\":3.5}";

    // 1. Array.save(path, "utf8") with BOM and without BOM
    _o("--- 1. Array.save(path, \"utf8\") ---");
    try {
        var a1 = [jsonStr];
        a1.save(_pDir + "test_utf8_nobom.json", "utf8");
        _o("[OK] arr.save utf8 (nobom) succeeded");
    } catch (e) { _o("[ERR] arr.save utf8 (nobom): " + e.message); }

    try {
        var a1b = ["\ufeff" + jsonStr];
        a1b.save(_pDir + "test_utf8_bom.json", "utf8");
        _o("[OK] arr.save utf8 (\\ufeff BOM) succeeded");
    } catch (e) { _o("[ERR] arr.save utf8 (bom): " + e.message); }

    try {
        var a1d = [jsonStr];
        a1d.save(_pDir + "test_default.json");
        _o("[OK] arr.save default succeeded");
    } catch (e) { _o("[ERR] arr.save default: " + e.message); }

    try {
        var a1c = [jsonStr];
        a1c.save(_pDir + "test_utf8_o.json", "o");
        _o("[OK] arr.save mode=\"o\" succeeded");
    } catch (e) { _o("[ERR] arr.save mode=\"o\": " + e.message); }

    // 2. Array.save(path, "utf-8") and save2
    _o("--- 2. Array.save(path, \"utf-8\") ---");
    try {
        var a2 = ["\ufeff" + jsonStr];
        a2.save(_pDir + "test_utf_hyphen_8.json", "utf-8");
        _o("[OK] arr.save \"utf-8\" succeeded");
    } catch (e) { _o("[ERR] arr.save \"utf-8\": " + e.message); }

    try {
        var a2u = [jsonStr];
        a2u.save(_pDir + "test_u8.json", "u8");
        _o("[OK] arr.save \"u8\" succeeded");
    } catch (e) { _o("[ERR] arr.save \"u8\": " + e.message); }

    try {
        var a2w = [jsonStr];
        a2w.save2(_pDir + "test_save2.json", "utf8");
        _o("[OK] arr.save2 \"utf8\" succeeded");
    } catch (e) { _o("[ERR] arr.save2 \"utf8\": " + e.message); }

    // 3. Dictionary.saveStruct
    _o("--- 3. Dictionary.saveStruct ---");
    var dObj = %[ "schemaVersion" => 1, "title" => titleCn, "dialogue" => dlgCn, "num" => 42, "arr" => [1, 2, "芳乃"] ];
    try {
        dObj.saveStruct(_pDir + "test_struct_default.tjs");
        _o("[OK] dict.saveStruct(default) succeeded");
        var r3a = Scripts.evalStorage(_pDir + "test_struct_default.tjs");
        _o("[READ] struct_default titleMatch=" + (r3a.title == titleCn) + " dlgMatch=" + (r3a.dialogue == dlgCn));
    } catch (e) { _o("[ERR] dict.saveStruct(default): " + e.message); }

    try {
        dObj.saveStruct(_pDir + "test_struct_utf8.tjs", "utf8");
        _o("[OK] dict.saveStruct(\"utf8\") succeeded");
        var r3b = Scripts.evalStorage(_pDir + "test_struct_utf8.tjs");
        _o("[READ] struct_utf8 titleMatch=" + (r3b.title == titleCn) + " dlgMatch=" + (r3b.dialogue == dlgCn));
    } catch (e) { _o("[ERR] dict.saveStruct(\"utf8\"): " + e.message); }

    // 4-6. JSON round-trip & Chinese verification
    _o("--- 4-6. JSON ROUND-TRIP & CHINESE CHECK ---");
    var testPaths = [
        %[ "name" => "utf8_nobom", "path" => _pDir + "test_utf8_nobom.json" ],
        %[ "name" => "utf8_bom", "path" => _pDir + "test_utf8_bom.json" ],
        %[ "name" => "utf_hyphen_8", "path" => _pDir + "test_utf_hyphen_8.json" ],
        %[ "name" => "default", "path" => _pDir + "test_default.json" ]
    ];
    for (var i = 0; i < testPaths.count; i++) {
        var tp = testPaths[i];
        try {
            var rl = [];
            rl.load(tp.path);
            var raw = rl.join("\n");
            var c0 = raw.length > 0 ? #raw.charAt(0) : -1;
            if (typeof global._SCMJsonParser != "undefined") {
                var cleanRaw = (c0 == 0xFEFF) ? raw.substring(1, raw.length - 1) : raw;
                var p = new global._SCMJsonParser(cleanRaw);
                var obj = p.parseVal();
                _o("[ROUNDTRIP] " + tp.name + " c0=0x" + "%x".sprintf(c0) +
                   " titleMatch=" + (obj.title == titleCn) +
                   " dlgMatch=" + (obj.dialogue == dlgCn) +
                   " num=" + obj.num + " flag=" + obj.flag);
            } else {
                _o("[READ] " + tp.name + " c0=0x" + "%x".sprintf(c0) + " len=" + raw.length);
            }
        } catch (e) {
            _o("[ERR] roundtrip " + tp.name + ": " + e.message);
        }
    }

    // 7. File overwrite, delete, rename, copy
    _o("--- 7. OVERWRITE / DELETE / RENAME / COPY ---");
    var owPath = _pDir + "test_overwrite.json";
    try {
        ["\ufeff{\"v\":1,\"msg\":\"旧内容\"}"].save(owPath, "utf8");
        ["\ufeff{\"v\":2,\"msg\":\"新内容覆盖成功\"}"].save(owPath, "utf8");
        var r7 = []; r7.load(owPath);
        var j7 = r7.join("\n");
        if (j7.length > 0 && #j7.charAt(0) == 0xFEFF) j7 = j7.substring(1, j7.length - 1);
        var o7 = (new global._SCMJsonParser(j7)).parseVal();
        _o("[OVERWRITE] v=" + o7.v + " msgMatch=" + (o7.msg == "新内容覆盖成功"));
    } catch (e) { _o("[ERR] overwrite: " + e.message); }

    var delPath = _pDir + "test_delete_me.json";
    try {
        ["\ufeff{\"del\":true}"].save(delPath, "utf8");
        var exBefore = Storages.isExistentStorage(delPath);
        if (typeof Storages.deleteFile == "Object") {
            var dRes = Storages.deleteFile(delPath);
            var exAfter = Storages.isExistentStorage(delPath);
            _o("[DELETE] Storages.deleteFile ret=" + dRes + " before=" + exBefore + " after=" + exAfter);
        } else {
            _o("[DELETE] Storages.deleteFile UNDEFINED (before=" + exBefore + ")");
        }
    } catch (e) { _o("[ERR] delete: " + e.message); }

    var renSrc = _pDir + "test_rename_src.json";
    var renDst = _pDir + "test_rename_dst.json";
    try {
        ["\ufeff{\"ren\":1}"].save(renSrc, "utf8");
        if (typeof Storages.renameFile == "Object") {
            var rRes = Storages.renameFile(renSrc, renDst);
            _o("[RENAME] ret=" + rRes + " srcEx=" + Storages.isExistentStorage(renSrc) + " dstEx=" + Storages.isExistentStorage(renDst));
        } else {
            _o("[RENAME] Storages.renameFile UNDEFINED");
        }
        if (typeof Storages.copyFile == "Object") {
            var cRes = Storages.copyFile(owPath, _pDir + "test_copy_dst.json", false);
            _o("[COPY] ret=" + cRes + " dstEx=" + Storages.isExistentStorage(_pDir + "test_copy_dst.json"));
        } else {
            _o("[COPY] Storages.copyFile UNDEFINED");
        }
    } catch (e) { _o("[ERR] rename/copy: " + e.message); }

    // 8. Non-existent directory write error handling
    _o("--- 8. NON-EXISTENT DIRECTORY ERROR ---");
    var badDirPath = _pRoot + "saves/probe_nonexistent_dir/bad.json";
    try {
        ["\ufeff{\"bad\":true}"].save(badDirPath, "utf8");
        _o("[UNEXPECTED] Write to nonexistent dir succeeded!");
    } catch (e) {
        _o("[OK] Caught expected error: " + e.message);
    }
    try {
        var checkOw = []; checkOw.load(owPath);
        _o("[OK] Existing overwrite file untouched len=" + checkOw.join("\n").length);
    } catch (e) { _o("[ERR] Existing file damaged: " + e.message); }

    // 9 & 10. Layer.saveLayerImage(bmp) & 320x180 thumbnail scaling
    _o("--- 9-10. BMP SAVE & THUMBNAIL 320x180 ---");
    var fullBmp = _pDir + "full_1920x1080.bmp";
    var thumbBmp = _pDir + "thumb_320x180.bmp";
    try {
        var fullLay = new Layer(global.kag, global.kag.fore.base);
        fullLay.visible = false;
        fullLay.setImageSize(1920, 1080);
        fullLay.setSizeToImageSize();
        fullLay.fillRect(0, 0, 1920, 1080, 0xFF281832);
        fullLay.fillRect(100, 100, 800, 500, 0xFFE8B86A);
        fullLay.fillRect(1000, 300, 700, 600, 0xFF9C3852);
        fullLay.font.face = "思源黑体 Medium";
        fullLay.font.height = 64;
        fullLay.drawText(200, 750, "千恋＊万花 缩略图测试", 0xFFFFFF, 255, true, 255, 0x000000, 2, 1, 1);
        fullLay.saveLayerImage(fullBmp, "bmp");
        _o("[OK] Saved full BMP -> " + fullBmp + " exists=" + Storages.isExistentStorage(fullBmp));

        var thLay = new Layer(global.kag, global.kag.fore.base);
        thLay.visible = false;
        thLay.setImageSize(320, 180);
        thLay.setSizeToImageSize();
        thLay.stretchCopy(0, 0, 320, 180, fullLay, 0, 0, 1920, 1080, stFastLinear);
        thLay.saveLayerImage(thumbBmp, "bmp");
        _o("[OK] Saved thumb BMP -> " + thumbBmp + " exists=" + Storages.isExistentStorage(thumbBmp));

        var vr = new Layer(global.kag, global.kag.fore.base);
        vr.visible = false;
        vr.loadImages(thumbBmp);
        var pGold = vr.getMainPixel(60, 60);
        var pRose = vr.getMainPixel(220, 100);
        _o("[VERIFY] thumb reload size=" + vr.imageWidth + "x" + vr.imageHeight +
           " pGold=0x" + "%06x".sprintf(pGold) + " pRose=0x" + "%06x".sprintf(pRose));

        invalidate vr;
        invalidate thLay;
        invalidate fullLay;
    } catch (e) {
        _o("[ERR] bmp/thumb test: " + e.message);
    }

    _o("=== PROBE WRITE COMPLETE ===");
    try { _pLog.save(_pRoot + "diagnostics/save_io_probe.log"); } catch (e) {}
    try { global.kag.closeByScript(%[ask: false]); } catch (e) {}
}

function _tick() {
    _pTicks++;
    if (_pDone) { if (_pTimer !== void) _pTimer.enabled = false; return; }
    if (typeof global.kag != "undefined" && global.kag !== void && global.kag !== null && _pTicks >= 10) {
        try { _runProbeWrite(); } catch (e) {
            _o("UNCAUGHT ERR=" + e.message);
            try { _pLog.save(_pRoot + "diagnostics/save_io_probe.log"); } catch (e2) {}
            try { global.kag.closeByScript(%[ask: false]); } catch (e3) {}
        }
        if (_pTimer !== void) _pTimer.enabled = false;
    }
}

try { Scripts.execStorage("startup.tjs"); } catch (e) {}
try { _pTimer = new Timer(_tick, ""); _pTimer.interval = 400; _pTimer.enabled = true; } catch (e) {}
"""

READ_SRC = r"""// Phase 4-5 Live Steam TJS2 Disk-Write Capability Probe (Run 2: Post-Restart Read Verification)
var _rLog = [];
var _rDone = false;
var _rTimer = void;
var _rTicks = 0;
var _rRoot = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/";
var _rDir = _rRoot + "saves/probe/";

function _o(s) { _rLog.add(s); }

function _runProbeRead() {
    if (_rDone) return;
    _rDone = true;
    _o("=== PHASE 4-5 TJS2 DISK-WRITE PROBE (RUN 2: POST-RESTART READ) ===");
    _o("Engine: " + System.versionString + " | Res: " + kag.scWidth + "x" + kag.scHeight);

    try { Scripts.execStorage(_rRoot + "bootstrap/loader.tjs"); } catch (e) {}

    var titleCn = "暮色中的约定（双路线原创分支 Demo）";
    var dlgCn = "朝武芳乃：谢谢你留下来陪我……「下次也一起吧」";

    // Read JSON UTF-8 BOM written before restart
    try {
        var jp = _rDir + "test_utf8_bom.json";
        var lines = [];
        lines.load(jp);
        var raw = lines.join("\n");
        var c0 = raw.length > 0 ? #raw.charAt(0) : -1;
        if (c0 == 0xFEFF) raw = raw.substring(1, raw.length - 1);
        var obj = (new global._SCMJsonParser(raw)).parseVal();
        _o("[RESTART-JSON-BOM] c0=0x" + "%x".sprintf(c0) +
           " titleMatch=" + (obj.title == titleCn) +
           " dlgMatch=" + (obj.dialogue == dlgCn) +
           " num=" + obj.num + " flag=" + obj.flag);
    } catch (e) { _o("[ERR] restart json bom: " + e.message); }

    // Read JSON UTF-8 NOBOM
    try {
        var jp2 = _rDir + "test_utf8_nobom.json";
        var lines2 = [];
        lines2.load(jp2);
        var raw2 = lines2.join("\n");
        var obj2 = (new global._SCMJsonParser(raw2)).parseVal();
        _o("[RESTART-JSON-NOBOM] titleMatch=" + (obj2.title == titleCn) + " dlgMatch=" + (obj2.dialogue == dlgCn));
    } catch (e) { _o("[RESTART-JSON-NOBOM] err=" + e.message); }

    // Read overwrite file
    try {
        var ow = []; ow.load(_rDir + "test_overwrite.json");
        var rawOw = ow.join("\n");
        if (rawOw.length > 0 && #rawOw.charAt(0) == 0xFEFF) rawOw = rawOw.substring(1, rawOw.length - 1);
        var oOw = (new global._SCMJsonParser(rawOw)).parseVal();
        _o("[RESTART-OVERWRITE] v=" + oOw.v + " msgMatch=" + (oOw.msg == "新内容覆盖成功"));
    } catch (e) { _o("[ERR] restart overwrite: " + e.message); }

    // Read saveStruct
    try {
        var st = Scripts.evalStorage(_rDir + "test_struct_default.tjs");
        _o("[RESTART-STRUCT-DEF] titleMatch=" + (st.title == titleCn) + " dlgMatch=" + (st.dialogue == dlgCn));
    } catch (e) { _o("[ERR] restart struct def: " + e.message); }

    try {
        var st2 = Scripts.evalStorage(_rDir + "test_struct_utf8.tjs");
        _o("[RESTART-STRUCT-UTF8] titleMatch=" + (st2.title == titleCn) + " dlgMatch=" + (st2.dialogue == dlgCn));
    } catch (e) { _o("[ERR] restart struct utf8: " + e.message); }

    // Read thumbnail BMP
    try {
        var vl = new Layer(global.kag, global.kag.fore.base);
        vl.visible = false;
        vl.loadImages(_rDir + "thumb_320x180.bmp");
        _o("[RESTART-THUMB] size=" + vl.imageWidth + "x" + vl.imageHeight +
           " pGold=0x" + "%06x".sprintf(vl.getMainPixel(60, 60)) +
           " pRose=0x" + "%06x".sprintf(vl.getMainPixel(220, 100)));
        invalidate vl;
    } catch (e) { _o("[ERR] restart thumb: " + e.message); }

    _o("=== PROBE RESTART READ COMPLETE ===");
    try { _rLog.save(_rRoot + "diagnostics/save_io_probe_restart.log"); } catch (e) {}
    try { global.kag.closeByScript(%[ask: false]); } catch (e) {}
}

function _tick() {
    _rTicks++;
    if (_rDone) { if (_rTimer !== void) _rTimer.enabled = false; return; }
    if (typeof global.kag != "undefined" && global.kag !== void && global.kag !== null && _rTicks >= 10) {
        try { _runProbeRead(); } catch (e) {
            _o("UNCAUGHT ERR=" + e.message);
            try { _rLog.save(_rRoot + "diagnostics/save_io_probe_restart.log"); } catch (e2) {}
            try { global.kag.closeByScript(%[ask: false]); } catch (e3) {}
        }
        if (_rTimer !== void) _rTimer.enabled = false;
    }
}

try { Scripts.execStorage("startup.tjs"); } catch (e) {}
try { _rTimer = new Timer(_tick, ""); _rTimer.interval = 400; _rTimer.enabled = true; } catch (e) {}
"""

(DIAG / "probe_save_io_write.tjs").write_bytes(b"\xff\xfe" + WRITE_SRC.encode("utf-16-le"))
(DIAG / "probe_save_io_read.tjs").write_bytes(b"\xff\xfe" + READ_SRC.encode("utf-16-le"))
print("Generated probe_save_io_write.tjs and probe_save_io_read.tjs (UTF-16LE BOM)")
