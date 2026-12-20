#!/usr/bin/env python3
"""Experiment 3B-4: test k2compat.tjs, script readability, and clean chain-boot options."""
import sys
from pathlib import Path

MODE = sys.argv[1] if len(sys.argv) > 1 else "3b4a"

if MODE == "3b4a":
    code = r'''var _log = [];
var dataArc = System.exePath + "data.xp3>";
_log.add("=== EXPERIMENT 3B-4A START ===");
try {
    Storages.addAutoPath(dataArc);
    Storages.addAutoPath(dataArc + "k2compat/");
    Storages.addAutoPath(dataArc + "system/");
    Storages.addAutoPath(dataArc + "sysscn/");
    Storages.addAutoPath(dataArc + "main/");
    _log.add("addAutoPath OK");
    _log.add("typeof Debug.debugWindowEnabled BEFORE=" + typeof Debug.debugWindowEnabled);
    _log.add("exists k2compat/k2compat.tjs=" + Storages.isExistentStorage("k2compat/k2compat.tjs"));
    _log.add("exists k2compat.tjs=" + Storages.isExistentStorage("k2compat.tjs"));
} catch(e) {
    _log.add("prep ERR=" + e.message);
}

// Check readability of original scripts/config via Array.load
var readTests = [
    "main/Config.tjs",
    "sysscn/Override.tjs",
    "sysscn/AfterInit.tjs",
    "sysscn/title.ks",
    "main/custom.tjs",
    "main/charlist.csv",
    "main/cglist.csv",
    "uipsd/bgmtitle.csv",
    "main/soundlist_cn.csv"
];
for (var i = 0; i < readTests.count; i++) {
    var fn = readTests[i];
    try {
        var arr = [];
        arr.load(fn);
        var sample = arr.count > 0 ? arr[0] : "";
        if (sample.length > 60) sample = sample.substring(0, 60);
        _log.add("READ OK " + fn + " lines=" + arr.count + " first=" + sample);
    } catch(e) {
        _log.add("READ ERR " + fn + " -> " + e.message);
    }
}

// Try executing k2compat/k2compat.tjs and check Debug.debugWindowEnabled
try {
    Scripts.execStorage("k2compat/k2compat.tjs");
    _log.add("execStorage(k2compat/k2compat.tjs) OK");
    _log.add("typeof Debug.debugWindowEnabled AFTER=" + typeof Debug.debugWindowEnabled);
} catch(e) {
    _log.add("execStorage(k2compat/k2compat.tjs) ERR=" + e.message);
}

try {
    _log.save("d:/Projects/Senrenbanka/diagnostics/results/exp3b4a_check.txt");
} catch(e) {}
System.exit(0);
'''
    out = Path(r"d:\Projects\Senrenbanka\diagnostics\exp3b4a_check.tjs")

elif MODE == "3b4b":
    code = r'''var _log = [];
_log.add("=== EXPERIMENT 3B-4B (relative startup.tjs) START ===");
try {
    _log.add("exists startup.tjs=" + Storages.isExistentStorage("startup.tjs"));
    _log.save("d:/Projects/Senrenbanka/diagnostics/results/exp3b4b_chain.txt");
    Scripts.execStorage("startup.tjs");
    _log.add("Scripts.execStorage('startup.tjs') RETURNED");
} catch(e) {
    _log.add("Scripts.execStorage('startup.tjs') ERR=" + e.message);
}
try {
    _log.add("post typeof global.kag=" + typeof global.kag);
    if (typeof global.kag != "undefined" && global.kag !== void) {
        _log.add("post kag.scWidth/Height=" + global.kag.scWidth + "x" + global.kag.scHeight);
        _log.add("post typeof kag.env=" + typeof global.kag.env);
    }
    _log.save("d:/Projects/Senrenbanka/diagnostics/results/exp3b4b_chain.txt");
} catch(e) {}
'''
    out = Path(r"d:\Projects\Senrenbanka\diagnostics\exp3b4b_chain.tjs")

elif MODE == "3b4c":
    code = r'''var _log = [];
var dataArc = System.exePath + "data.xp3>";
_log.add("=== EXPERIMENT 3B-4C (k2compat + Initialize.tjs) START ===");
try {
    Storages.addAutoPath(dataArc);
    Storages.addAutoPath(dataArc + "k2compat/");
    Storages.addAutoPath(dataArc + "system/");
    Storages.addAutoPath(dataArc + "sysscn/");
    Storages.addAutoPath(dataArc + "main/");
    Storages.addAutoPath(dataArc + "scenario/");
    Storages.addAutoPath(dataArc + "image/");
    Storages.addAutoPath(dataArc + "rule/");
    Storages.addAutoPath(dataArc + "sound/");
    Storages.addAutoPath(dataArc + "font/");
    Storages.addAutoPath(dataArc + "motion/");
    Storages.addAutoPath(dataArc + "others/");
    Storages.addAutoPath(dataArc + "thum/");
    Storages.addAutoPath(dataArc + "uipsd/");
    Scripts.execStorage("k2compat/k2compat.tjs");
    _log.add("k2compat.tjs OK, typeof Debug.debugWindowEnabled=" + typeof Debug.debugWindowEnabled);
    _log.save("d:/Projects/Senrenbanka/diagnostics/results/exp3b4c_chain.txt");
} catch(e) {
    _log.add("pre ERR=" + e.message);
}
try {
    Scripts.execStorage("system/Initialize.tjs");
    _log.add("Initialize.tjs RETURNED OK!");
} catch(e) {
    _log.add("Initialize.tjs ERR=" + e.message);
}
try {
    _log.add("post typeof global.kag=" + typeof global.kag);
    if (typeof global.kag != "undefined" && global.kag !== void) {
        _log.add("post kag.scWidth/Height=" + global.kag.scWidth + "x" + global.kag.scHeight);
        _log.add("post typeof kag.env=" + typeof global.kag.env);
        _log.add("post exists(hotfix.tjs)=" + Storages.isExistentStorage("hotfix.tjs"));
        _log.add("post exists(append_setup_0.tjs)=" + Storages.isExistentStorage("append_setup_0.tjs"));
        _log.add("post exists(ev103a.pimg)=" + Storages.isExistentStorage("ev103a.pimg"));
    }
    _log.save("d:/Projects/Senrenbanka/diagnostics/results/exp3b4c_chain.txt");
} catch(e) {}
'''
    out = Path(r"d:\Projects\Senrenbanka\diagnostics\exp3b4c_chain.tjs")

else:
    raise SystemExit(f"Unknown mode: {MODE}")

out.write_bytes(b"\xff\xfe" + code.encode("utf-16le"))
print(f"Wrote {out}")
