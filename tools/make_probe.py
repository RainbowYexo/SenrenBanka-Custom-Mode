#!/usr/bin/env python3
"""Build a temporary diagnostic patch2.xp3 to test hook loading and export API metadata."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from xp3_pack import pack_xp3, verify_xp3

PROBE_BODY = r'''
function _modProbeWrite(path, lines) {
    try {
        lines.save(path);
    } catch (e) {
        try {
            lines.save(System.exePath + "_probe_err.txt");
        } catch (e2) {}
    }
}

function _modProbeExport(src, dst, log) {
    try {
        var arr = [];
        if (Storages.isExistentStorage(src)) {
            arr.load(src);
            arr.save(dst);
            log.add("EXPORT OK: " + src + " (" + arr.count + " lines)");
        } else {
            log.add("EXPORT MISSING: " + src);
        }
    } catch (e) {
        log.add("EXPORT FAIL: " + src + " -> " + e.message);
    }
}

function _modProbeDumpNow(phase) {
    var outDir = "d:/Projects/Senrenbanka/docs/engine_inspect/";
    var log = [];
    log.add("=== PROBE PHASE: " + phase + " ===");
    log.add("hookName: " + "__HOOK_NAME__");
    try { log.add("System.exePath: " + System.exePath); } catch(e) {}
    try { log.add("System.dataPath: " + System.dataPath); } catch(e) {}
    try { log.add("System.title: " + System.title); } catch(e) {}
    try { log.add("Storages.searchPath: " + Storages.searchPath); } catch(e) {}
    try { log.add("typeof global.kag: " + typeof global.kag); } catch(e) {}
    try { log.add("typeof global.Scripts: " + typeof global.Scripts); } catch(e) {}
    try { log.add("typeof global.dirutil: " + typeof global.dirutil); } catch(e) {}
    try { log.add("typeof global.KAGEnvImage: " + typeof global.KAGEnvImage); } catch(e) {}
    try { log.add("typeof global.KAGEnvironment: " + typeof global.KAGEnvironment); } catch(e) {}
    try { log.add("typeof global.StandLayer: " + typeof global.StandLayer); } catch(e) {}

    // Test what patch archives exist and if Storages sees files in them
    var checkFiles = [
        "append_setup_0.tjs",
        "append_setup_1.tjs",
        "sysscn/append_init.tjs",
        "sysscn/AfterInit.tjs",
        "sysscn/Override.tjs",
        "main/hotfix.tjs",
        "hotfix.tjs",
        "AfterInit.tjs",
        "Override.tjs",
        "patch.xp3>hotfix.tjs",
        "data.xp3>sysscn/AfterInit.tjs",
        "data.xp3>sysscn/Override.tjs",
        "adult.xp3>append_setup_0.tjs",
        "sysscn/title.ks",
        "main/custom.tjs",
        "main/extra.ks",
        "main/envinit.tjs",
        "system/KAGEnvironment.tjs"
    ];
    for (var i = 0; i < checkFiles.count; i++) {
        var f = checkFiles[i];
        try {
            log.add("EXISTS(" + f + ") = " + Storages.isExistentStorage(f));
        } catch (e) {
            log.add("EXISTS(" + f + ") ERR = " + e.message);
        }
    }

    // Export key scripts & tables for API inspection
    var exports = [
        ["sysscn/title.ks", "title.ks"],
        ["main/extra.ks", "extra.ks"],
        ["main/custom.tjs", "custom.tjs"],
        ["main/custom.ks", "custom.ks"],
        ["data.xp3>sysscn/AfterInit.tjs", "AfterInit.tjs"],
        ["data.xp3>sysscn/Override.tjs", "Override.tjs"],
        ["sysscn/append_init.tjs", "append_init.tjs"],
        ["adult.xp3>append_setup_0.tjs", "append_setup_0.tjs"],
        ["patch.xp3>hotfix.tjs", "hotfix.tjs"],
        ["main/Storages.tjs", "Storages.tjs"],
        ["sysscn/dirutil.tjs", "dirutil.tjs"],
        ["main/envinit.tjs", "envinit.tjs"],
        ["main/charlist.csv", "charlist.csv"],
        ["main/cglist.csv", "cglist.csv"],
        ["main/soundlist_cn.csv", "soundlist_cn.csv"],
        ["uipsd/bgmtitle.csv", "bgmtitle.csv"],
        ["main/imagedressmap.txt", "imagedressmap.txt"],
        ["main/imagediffmap.csv", "imagediffmap.csv"],
        ["main/imagenamemap.csv", "imagenamemap.csv"],
        ["main/charvoice.csv", "charvoice.csv"],
        ["system/KAGEnvironment.tjs", "KAGEnvironment.tjs"],
        ["system/StandLayer.tjs", "StandLayer.tjs"],
        ["system/StandInformation.tjs", "StandInformation.tjs"],
        ["main/yuzu_system.tjs", "yuzu_system.tjs"],
        ["main/yuzu_extra.tjs", "yuzu_extra.tjs"],
        ["steam.xp3>steam.tjs", "steam.tjs"],
        ["steam.xp3>steam_r18hack.tjs", "steam_r18hack.tjs"],
        ["main/syslangtext_cn.ini", "syslangtext_cn.ini"],
        ["system/Initialize.tjs", "Initialize.tjs"]
    ];
    for (var i = 0; i < exports.count; i++) {
        _modProbeExport(exports[i][0], outDir + exports[i][1], log);
    }

    if (typeof global.kag != "undefined" && global.kag !== void) {
        log.add("--- KAG INFO ---");
        try { log.add("kag.currentStorage: " + global.kag.currentStorage); } catch(e) {}
        try { log.add("kag.conductor.curStorage: " + global.kag.conductor.curStorage); } catch(e) {}
        try { log.add("typeof kag.env: " + typeof global.kag.env); } catch(e) {}
        try { log.add("kag.scWidth/Height: " + global.kag.scWidth + "x" + global.kag.scHeight); } catch(e) {}
        try { log.add("kag.innerWidth/Height: " + global.kag.innerWidth + "x" + global.kag.innerHeight); } catch(e) {}
        try { log.add("kag.fore.messages.count: " + global.kag.fore.messages.count); } catch(e) {}
        try { log.add("kag.numSEBuffers: " + global.kag.numSEBuffers); } catch(e) {}
        try {
            if (typeof global.kag.tagHandlers == "Object") {
                var tags = [];
                // Dictionary.assign / keys
                var d = global.kag.tagHandlers;
                var tmp = [];
                tmp.assign(d);
                for (var j = 0; j < tmp.count; j += 2) tags.add(tmp[j]);
                tags.sort();
                log.add("kag.tagHandlers count: " + tags.count);
                log.add("tags sample: " + tags.join(", "));
            }
        } catch (e) {
            log.add("tagHandlers err: " + e.message);
        }
        try {
            if (typeof global.kag.env == "Object" && global.kag.env !== void) {
                var env = global.kag.env;
                log.add("kag.env.characters count: " + (typeof env.characters == "Object" ? env.characters.count : "N/A"));
                var ct = [];
                if (typeof env.characters == "Object") {
                    ct.assign(env.characters);
                    var cnames = [];
                    for (var j = 0; j < ct.count; j += 2) cnames.add(ct[j]);
                    log.add("env.characters keys: " + cnames.join(", "));
                }
            }
        } catch (e) {
            log.add("env err: " + e.message);
        }
        // Test external directory listing via dirutil or Storages
        try {
            var testDir = System.exePath + "custom_stories";
            log.add("testDir: " + testDir);
            if (typeof global.dirlist == "Object") {
                log.add("global.dirlist exists");
            }
            if (typeof global.System.createDirectory == "Object") {
                log.add("System.createDirectory exists");
            }
            log.add("Storages.getLocalName(exePath): " + Storages.getLocalName(System.exePath));
            log.add("Storages.isExistentDirectory(exePath): " + (typeof Storages.isExistentDirectory != "undefined" ? Storages.isExistentDirectory(System.exePath) : "N/A"));
        } catch (e) {
            log.add("dir test err: " + e.message);
        }
    }

    _modProbeWrite(outDir + "runtime_info_" + phase + ".txt", log);
}

_modProbeDumpNow("immediate");

// Also run a delayed dump after kag initializes
try {
    global._modProbeTimer = new Timer(function() {
        if (typeof global.kag != "undefined" && global.kag !== void) {
            global._modProbeTimer.enabled = false;
            _modProbeDumpNow("delayed_kag_ready");
        }
    }, "");
    global._modProbeTimer.interval = 1000;
    global._modProbeTimer.enabled = true;
} catch (e) {
    try {
        var el = ["Timer err: " + e.message];
        el.save("d:/Projects/Senrenbanka/docs/engine_inspect/timer_err.txt");
    } catch(e2) {}
}
'''

HOOKS = {
    "append_setup_1": ("append_setup_1.tjs", ""),
    "AfterInit": ("AfterInit.tjs", 'try { Scripts.execStorage("data.xp3>sysscn/AfterInit.tjs"); } catch(e) {}\r\n'),
    "sysscn_AfterInit": ("sysscn/AfterInit.tjs", 'try { Scripts.execStorage("data.xp3>sysscn/AfterInit.tjs"); } catch(e) {}\r\n'),
    "hotfix": ("hotfix.tjs", 'try { Scripts.execStorage("patch.xp3>hotfix.tjs"); } catch(e) {}\r\n'),
    "main_hotfix": ("main/hotfix.tjs", 'try { Scripts.execStorage("patch.xp3>hotfix.tjs"); } catch(e) {}\r\n'),
    "Override": ("Override.tjs", 'try { Scripts.execStorage("data.xp3>sysscn/Override.tjs"); } catch(e) {}\r\n'),
    "sysscn_Override": ("sysscn/Override.tjs", 'try { Scripts.execStorage("data.xp3>sysscn/Override.tjs"); } catch(e) {}\r\n'),
}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--hook", default="append_setup_1", choices=list(HOOKS.keys()))
    parser.add_argument("--output", default=r"D:\Steam\steamapps\common\SenrenBanka\patch2.xp3")
    parser.add_argument("--multi", action="store_true", help="Include all candidate hook paths at once")
    args = parser.parse_args()

    out_dir = Path(r"d:\Projects\Senrenbanka\docs\engine_inspect")
    out_dir.mkdir(parents=True, exist_ok=True)

    entries = []
    hooks = list(HOOKS.keys()) if args.multi else [args.hook]
    for h in hooks:
        arc_path, prefix = HOOKS[h]
        code = prefix + PROBE_BODY.replace("__HOOK_NAME__", h)
        raw = b"\xff\xfe" + code.encode("utf-16le")
        entries.append((arc_path, raw))

    info = pack_xp3(entries, args.output, compress=True)
    verify_xp3(args.output, check_tjs_bom=True)
    print(f"Built probe {args.output} with hooks={hooks} ({info['archive_size']} bytes)")

if __name__ == "__main__":
    main()
