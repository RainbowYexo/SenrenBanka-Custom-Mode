#!/usr/bin/env python3
"""Prepare Experiment 3B-3: addAutoPath(data.xp3>) + test executing startup.tjs vs Initialize.tjs."""
from pathlib import Path

code = r'''var _log = [];
var dataArc = System.exePath + "data.xp3>";
_log.add("=== EXPERIMENT 3B-3 START ===");
try {
    Storages.addAutoPath(dataArc);
    Storages.addAutoPath(dataArc + "system/");
    Storages.addAutoPath(dataArc + "sysscn/");
    Storages.addAutoPath(dataArc + "main/");
    _log.add("addAutoPath OK");
    _log.add("exists startup.tjs=" + Storages.isExistentStorage("startup.tjs"));
    _log.add("exists system/Initialize.tjs=" + Storages.isExistentStorage("system/Initialize.tjs"));
    _log.add("exists Initialize.tjs=" + Storages.isExistentStorage("Initialize.tjs"));
    _log.add("exists sysscn/AfterInit.tjs=" + Storages.isExistentStorage("sysscn/AfterInit.tjs"));
    _log.add("exists main/Config.tjs=" + Storages.isExistentStorage("main/Config.tjs"));
    _log.save("d:/Projects/Senrenbanka/diagnostics/results/exp3b3_chain.txt");
} catch(e) {
    _log.add("pre ERR=" + e.message);
}

// Try reading first line / size via Scripts.execStorage(data.xp3>startup.tjs)
// Also test if data.xp3>system/Initialize.tjs runs the real game!
try {
    _log.add("Calling Scripts.execStorage('data.xp3>system/Initialize.tjs')...");
    _log.save("d:/Projects/Senrenbanka/diagnostics/results/exp3b3_chain.txt");
    Scripts.execStorage(dataArc + "system/Initialize.tjs");
    _log.add("Initialize.tjs RETURNED OK!");
} catch(e) {
    _log.add("Initialize.tjs ERR=" + e.message);
}

try { _log.add("post typeof global.kag=" + typeof global.kag); } catch(e) {}
try { _log.add("post exists(hotfix.tjs)=" + Storages.isExistentStorage("hotfix.tjs")); } catch(e) {}
try { _log.add("post exists(append_setup_0.tjs)=" + Storages.isExistentStorage("append_setup_0.tjs")); } catch(e) {}
try { _log.add("post exists(ev103a.pimg)=" + Storages.isExistentStorage("ev103a.pimg")); } catch(e) {}
try {
    if (typeof global.kag != "undefined" && global.kag !== void) {
        _log.add("post kag.scWidth/Height=" + global.kag.scWidth + "x" + global.kag.scHeight);
        _log.add("post kag.env=" + typeof global.kag.env);
        _log.add("post kag.currentStorage=" + global.kag.currentStorage);
    }
} catch(e) {
    _log.add("post kag inspect ERR=" + e.message);
}
try { _log.save("d:/Projects/Senrenbanka/diagnostics/results/exp3b3_chain.txt"); } catch(e) {}
'''
p = Path(r"d:\Projects\Senrenbanka\diagnostics\exp3b3_chain.tjs")
p.write_bytes(b"\xff\xfe" + code.encode("utf-16le"))
print(f"Wrote {p}")
