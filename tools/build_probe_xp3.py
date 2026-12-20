#!/usr/bin/env python3
"""Build probe_init.tjs into patch2.xp3 for full runtime API inspection."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from xp3_pack import pack_xp3, verify_xp3

GAME_DIR = Path(r"D:\Steam\steamapps\common\SenrenBanka")
OUT_DIR = Path(r"d:\Projects\Senrenbanka\docs\engine_inspect")

PROBE_TJS = r'''
function _modProbeExport(src, dst, log) {
    try {
        if (Storages.isExistentStorage(src)) {
            var arr = [];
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

function _modProbeRun() {
    var outDir = "d:/Projects/Senrenbanka/docs/engine_inspect/";
    var log = [];
    log.add("=== PROBE RUN OK ===");
    try { log.add("System.exePath: " + System.exePath); } catch(e) {}
    try { log.add("System.dataPath: " + System.dataPath); } catch(e) {}
    try { log.add("System.title: " + System.title); } catch(e) {}
    try { log.add("Storages.searchPath: " + Storages.searchPath); } catch(e) {}
    try { log.add("kag.scWidth/Height: " + kag.scWidth + "x" + kag.scHeight); } catch(e) {}
    try { log.add("kag.innerWidth/Height: " + kag.innerWidth + "x" + kag.innerHeight); } catch(e) {}
    try { log.add("kag.currentStorage: " + kag.currentStorage); } catch(e) {}
    try { log.add("kag.conductor.curStorage: " + kag.conductor.curStorage); } catch(e) {}
    try { log.add("kag.fore.messages.count: " + kag.fore.messages.count); } catch(e) {}
    try { log.add("kag.numSEBuffers: " + kag.numSEBuffers); } catch(e) {}
    try { log.add("typeof kag.env: " + typeof kag.env); } catch(e) {}
    try { log.add("typeof global.KAGEnvironment: " + typeof global.KAGEnvironment); } catch(e) {}
    try { log.add("typeof global.StandLayer: " + typeof global.StandLayer); } catch(e) {}
    try { log.add("typeof global.dirlist: " + typeof global.dirlist); } catch(e) {}
    try { log.add("typeof Storages.getDirectoryList: " + typeof Storages.getDirectoryList); } catch(e) {}
    try { log.add("typeof System.getArgument: " + typeof System.getArgument); } catch(e) {}

    // Check kag.tagHandlers
    try {
        var tags = [];
        var tmp = [];
        tmp.assign(kag.tagHandlers);
        for (var j = 0; j < tmp.count; j += 2) tags.add(tmp[j]);
        tags.sort();
        log.add("kag.tagHandlers count: " + tags.count);
        log.add("tags: " + tags.join(", "));
    } catch (e) {
        log.add("tagHandlers err: " + e.message);
    }

    // Check kag.env members
    try {
        if (kag.env !== void && typeof kag.env == "Object") {
            var ch = [];
            if (typeof kag.env.characters == "Object" && kag.env.characters !== void) {
                var ct = [];
                ct.assign(kag.env.characters);
                for (var j = 0; j < ct.count; j += 2) ch.add(ct[j]);
            }
            ch.sort();
            log.add("kag.env.characters (" + ch.count + "): " + ch.join(", "));
            if (typeof kag.env.standInfo != "undefined") log.add("kag.env.standInfo exists");
        }
    } catch (e) {
        log.add("env err: " + e.message);
    }

    // Check Storages.isExistentStorage on adult/patch archives
    var checks = [
        "sysscn/title.ks",
        "main/custom.tjs",
        "main/extra.ks",
        "main/envinit.tjs",
        "adult.xp3>append_setup_0.tjs",
        "patch.xp3>hotfix.tjs",
        "patch2.xp3>probe_init.tjs",
        "probe_init.tjs"
    ];
    for (var i = 0; i < checks.count; i++) {
        try {
            log.add("EXISTS(" + checks[i] + ")=" + Storages.isExistentStorage(checks[i]));
        } catch(e) {
            log.add("EXISTS(" + checks[i] + ") ERR=" + e.message);
        }
    }

    // Export key scripts and CSV tables
    var exports = [
        ["sysscn/title.ks", "title.ks"],
        ["main/extra.ks", "extra.ks"],
        ["main/custom.tjs", "custom.tjs"],
        ["main/custom.ks", "custom.ks"],
        ["sysscn/AfterInit.tjs", "AfterInit.tjs"],
        ["sysscn/Override.tjs", "Override.tjs"],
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
        ["main/imagepropmap.txt", "imagepropmap.txt"],
        ["main/imageevalmap.csv", "imageevalmap.csv"],
        ["system/KAGEnvironment.tjs", "KAGEnvironment.tjs"],
        ["system/StandLayer.tjs", "StandLayer.tjs"],
        ["system/StandInformation.tjs", "StandInformation.tjs"],
        ["system/KAGEnvImage.tjs", "KAGEnvImage.tjs"],
        ["main/yuzu_system.tjs", "yuzu_system.tjs"],
        ["main/yuzu_extra.tjs", "yuzu_extra.tjs"],
        ["main/syslangtext_cn.ini", "syslangtext_cn.ini"],
        ["main/sysse.ini", "sysse.ini"],
        ["system/Initialize.tjs", "Initialize.tjs"],
        ["uipsd/_func/title.func", "title.func"],
        ["uipsd/cn/title_cn.pimg", "title_cn.pimg.exists"],
        ["fgimage.xp3>芳乃.stand", "yoshino.stand"],
        ["fgimage.xp3>ムラサメ.stand", "murasame.stand"]
    ];
    for (var i = 0; i < exports.count; i++) {
        // skip binary pimg
        if (exports[i][1] == "title_cn.pimg.exists") {
            log.add("EXISTS(" + exports[i][0] + ")=" + Storages.isExistentStorage(exports[i][0]));
            continue;
        }
        _modProbeExport(exports[i][0], outDir + exports[i][1], log);
    }

    // Export all .stand and *_info.txt? Just list via charlist first, plus check 15 stands
    var stands = ["face白狛", "みづは", "ムラサメ", "レナ", "安晴", "小春", "廉太郎", "心子", "比奈実", "玄十郎", "白狛", "祟り神", "芦花", "芳乃", "茉子"];
    for (var i = 0; i < stands.count; i++) {
        var sname = stands[i] + ".stand";
        if (Storages.isExistentStorage(sname)) {
            _modProbeExport(sname, outDir + "stand_" + stands[i] + ".txt", log);
        }
        var infoA = stands[i] + "a_info.txt";
        if (Storages.isExistentStorage(infoA)) {
            _modProbeExport(infoA, outDir + "info_" + stands[i] + "_a.txt", log);
        }
    }

    try {
        log.save(outDir + "runtime_info.txt");
    } catch (e) {
        try { log.save(System.exePath + "_runtime_info.txt"); } catch(e2) {}
    }
}

_modProbeRun();
'''

OUT_DIR.mkdir(parents=True, exist_ok=True)
raw = b"\xff\xfe" + PROBE_TJS.encode("utf-16le")
out_xp3 = GAME_DIR / "patch2.xp3"
pack_xp3([("probe_init.tjs", raw)], out_xp3, compress=True)
verify_xp3(out_xp3)
print(f"Built {out_xp3}")
