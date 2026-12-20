#!/usr/bin/env python3
"""Prepare Experiment 3A/3B probe startup.tjs files (UTF-16LE with BOM)."""
from pathlib import Path

GAME_DIR = Path(r"D:\Steam\steamapps\common\SenrenBanka")
RES_DIR = Path(r"d:\Projects\Senrenbanka\diagnostics\results")
RES_DIR.mkdir(parents=True, exist_ok=True)


def make_probe_tjs(label: str, out_file: str) -> bytes:
    code = f'''var _log = [];
_log.add("=== EXPERIMENT {label} TRIGGERED ===");
try {{ _log.add("System.exePath=" + System.exePath); }} catch(e) {{ _log.add("exePath ERR=" + e.message); }}
try {{ _log.add("System.dataPath=" + System.dataPath); }} catch(e) {{ _log.add("dataPath ERR=" + e.message); }}
try {{ _log.add("System.versionString=" + System.versionString); }} catch(e) {{}}
try {{ _log.add("System.versionInformation=" + System.versionInformation); }} catch(e) {{}}
try {{ _log.add("Storages.searchPath=" + Storages.searchPath); }} catch(e) {{}}
try {{ _log.add("Storages.isExistentStorage(data.xp3>startup.tjs)=" + Storages.isExistentStorage(System.exePath + "data.xp3>startup.tjs")); }} catch(e) {{}}
try {{ _log.add("Storages.isExistentStorage(patch.xp3>hotfix.tjs)=" + Storages.isExistentStorage(System.exePath + "patch.xp3>hotfix.tjs")); }} catch(e) {{}}
try {{ _log.add("Storages.isExistentStorage(adult.xp3>append_setup_0.tjs)=" + Storages.isExistentStorage(System.exePath + "adult.xp3>append_setup_0.tjs")); }} catch(e) {{}}
try {{ _log.save("{out_file}"); }} catch(e) {{
    try {{ _log.save(System.exePath + "_exp3_fallback.txt"); }} catch(e2) {{}}
}}
System.exit(0);
'''
    return b"\xff\xfe" + code.encode("utf-16le")


def make_chain_tjs(out_file: str) -> bytes:
    code = f'''var _log = [];
_log.add("=== EXPERIMENT 3A-2 CHAIN BOOT START ===");
var dataArc = System.exePath + "data.xp3>";
try {{
    _log.add("before searchPath=" + Storages.searchPath);
    Storages.addAutoPath(dataArc);
    _log.add("after addAutoPath(data.xp3>)=" + Storages.searchPath);
    _log.add("exists startup=" + Storages.isExistentStorage(dataArc + "startup.tjs"));
    _log.save("{out_file}");
}} catch(e) {{
    _log.add("prep ERR=" + e.message);
    try {{ _log.save("{out_file}"); }} catch(e2) {{}}
}}
try {{
    Scripts.execStorage(dataArc + "startup.tjs");
    _log.add("execStorage(data.xp3>startup.tjs) RETURNED OK");
}} catch(e) {{
    _log.add("execStorage ERR=" + e.message);
}}
try {{ _log.save("{out_file}"); }} catch(e) {{}}
'''
    return b"\xff\xfe" + code.encode("utf-16le")


if __name__ == "__main__":
    import sys
    mode = sys.argv[1] if len(sys.argv) > 1 else "3a"
    if mode == "3a":
        d = GAME_DIR / "content-data"
        d.mkdir(exist_ok=True)
        (d / "startup.tjs").write_bytes(
            make_probe_tjs("3A_CONTENT_DATA", "d:/Projects/Senrenbanka/diagnostics/results/exp3_content_data.txt")
        )
        print(f"Wrote {d / 'startup.tjs'}")
    elif mode == "3a2":
        d = GAME_DIR / "content-data"
        d.mkdir(exist_ok=True)
        (d / "startup.tjs").write_bytes(
            make_chain_tjs("d:/Projects/Senrenbanka/diagnostics/results/exp3_chain_boot.txt")
        )
        print(f"Wrote chain-boot {d / 'startup.tjs'}")
    elif mode == "3b":
        p = Path(r"d:\Projects\Senrenbanka\diagnostics\exp3b_startup.tjs")
        p.write_bytes(
            make_probe_tjs("3B_CFU_STARTUP", "d:/Projects/Senrenbanka/diagnostics/results/exp3b_cfu_startup.txt")
        )
        print(f"Wrote {p}")
