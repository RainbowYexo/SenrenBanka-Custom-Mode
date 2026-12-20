#!/usr/bin/env python3
"""Prepare Experiment 3B-2: chain-boot original data.xp3>startup.tjs via official cfu startup option."""
from pathlib import Path

p = Path(r"d:\Projects\Senrenbanka\diagnostics\exp3b2_chain.tjs")
code = r'''var _log = [];
_log.add("=== EXPERIMENT 3B-2 CHAIN BOOT START ===");
try { _log.add("exePath=" + System.exePath); } catch(e) {}
try { _log.add("dataPath=" + System.dataPath); } catch(e) {}
try { _log.add("isExistentStorage('startup.tjs')=" + Storages.isExistentStorage("startup.tjs")); } catch(e) {}
try { _log.add("isExistentStorage(data.xp3>startup.tjs)=" + Storages.isExistentStorage(System.exePath + "data.xp3>startup.tjs")); } catch(e) {}
try { _log.save("d:/Projects/Senrenbanka/diagnostics/results/exp3b2_chain.txt"); } catch(e) {}

// Chain-boot original startup.tjs inside data.xp3
try {
    Scripts.execStorage(System.exePath + "data.xp3>startup.tjs");
    _log.add("execStorage(data.xp3>startup.tjs) OK");
} catch(e) {
    _log.add("execStorage ERR=" + e.message);
}

// Verify post-boot state (kag, env, title, Steam, adult.xp3, patch.xp3)
try { _log.add("post typeof kag=" + typeof global.kag); } catch(e) {}
try { _log.add("post typeof kag.env=" + typeof global.kag.env); } catch(e) {}
try { _log.add("post kag.scWidth/Height=" + global.kag.scWidth + "x" + global.kag.scHeight); } catch(e) {}
try { _log.add("post exists(sysscn/title.ks)=" + Storages.isExistentStorage("sysscn/title.ks")); } catch(e) {}
try { _log.add("post exists(patch.xp3>hotfix.tjs)=" + Storages.isExistentStorage(System.exePath + "patch.xp3>hotfix.tjs")); } catch(e) {}
try { _log.add("post exists(hotfix.tjs)=" + Storages.isExistentStorage("hotfix.tjs")); } catch(e) {}
try { _log.add("post exists(append_setup_0.tjs)=" + Storages.isExistentStorage("append_setup_0.tjs")); } catch(e) {}
try { _log.add("post exists(ev103a.pimg)=" + Storages.isExistentStorage("ev103a.pimg")); } catch(e) {}
try { _log.add("post kag.currentStorage=" + global.kag.currentStorage); } catch(e) {}
try { _log.save("d:/Projects/Senrenbanka/diagnostics/results/exp3b2_chain.txt"); } catch(e) {}
'''
p.write_bytes(b"\xff\xfe" + code.encode("utf-16le"))
print(f"Wrote {p}")
