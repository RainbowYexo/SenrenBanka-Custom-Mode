#!/usr/bin/env python3
"""Minimal uncompressed hook probe for SenrenBanka."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from xp3_pack import pack_xp3, verify_xp3

GAME_DIR = Path(r"D:\Steam\steamapps\common\SenrenBanka")


def u16(s: str) -> bytes:
    return b"\xff\xfe" + s.encode("utf-16le")


def body(tag: str, chain: str = "") -> bytes:
    lines = []
    if chain:
        lines.append(f'try {{ Scripts.execStorage("{chain}"); }} catch(e) {{}}')
    lines.append(f'var _pa = ["HOOK={tag}", "EXE=" + System.exePath];')
    lines.append(f'_pa.save(System.exePath + "_probe_{tag}.txt");')
    return u16("\r\n".join(lines) + "\r\n")


def main():
    candidates = [
        ("afterinit", "AfterInit.tjs", "data.xp3>sysscn/AfterInit.tjs"),
        ("sys_afterinit", "sysscn/AfterInit.tjs", "data.xp3>sysscn/AfterInit.tjs"),
        ("override", "Override.tjs", "data.xp3>sysscn/Override.tjs"),
        ("sys_override", "sysscn/Override.tjs", "data.xp3>sysscn/Override.tjs"),
        ("hotfix", "hotfix.tjs", "patch.xp3>hotfix.tjs"),
        ("main_hotfix", "main/hotfix.tjs", "data.xp3>main/hotfix.tjs"),
        ("append1", "append_setup_1.tjs", ""),
        ("append2", "append_setup_2.tjs", ""),
        ("steam_tjs", "steam.tjs", "steam.xp3>steam.tjs"),
    ]
    entries = [(arc, body(tag, chain)) for tag, arc, chain in candidates]
    out_xp3 = GAME_DIR / "patch2.xp3"
    pack_xp3(entries, out_xp3, compress=False)
    verify_xp3(out_xp3)
    print(f"Built {out_xp3}")

    # Test loose patch/ directory too
    patch_dir = GAME_DIR / "patch"
    patch_dir.mkdir(exist_ok=True)
    for tag, fname, chain in [
        ("loose_patch_afterinit", "AfterInit.tjs", "data.xp3>sysscn/AfterInit.tjs"),
        ("loose_patch_override", "Override.tjs", "data.xp3>sysscn/Override.tjs"),
        ("loose_patch_hotfix", "hotfix.tjs", "patch.xp3>hotfix.tjs"),
    ]:
        (patch_dir / fname).write_bytes(body(tag, chain))
    print(f"Wrote loose files to {patch_dir}")


if __name__ == "__main__":
    main()
