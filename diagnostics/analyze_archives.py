#!/usr/bin/env python3
"""Experiment 4: Read-only static analysis of SenrenBanka archives, DLLs, and PE layout."""

import json
import re
import struct
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(r"d:\Projects\Senrenbanka\tools")))
from xp3_hnfn import read_hnfn_entries

GAME_DIR = Path(r"D:\Steam\steamapps\common\SenrenBanka")
OUT_JSON = Path(r"d:\Projects\Senrenbanka\diagnostics\results\exp4_static_analysis.json")
EXP1_MODULES = Path(r"d:\Projects\Senrenbanka\diagnostics\results\exp1_baseline_modules.txt")

XP3_MAGIC = b"XP3\r\n \n\x1a\x8b\x67\x01"
XP3_HEADER_V2_OFF = 0x17


def inspect_xp3_meta(path: Path) -> dict:
    size = path.stat().st_size
    sig_exists = Path(str(path) + ".sig").exists()
    with open(path, "rb") as f:
        magic = f.read(11)
        if magic != XP3_MAGIC:
            return {"name": path.name, "error": f"bad magic {magic!r}"}
        off1 = struct.unpack("<Q", f.read(8))[0]
        if off1 == XP3_HEADER_V2_OFF:
            ver, flags, _idx_sz, idx_off = struct.unpack("<IBQQ", f.read(21))
            header_type = f"v2(ver={ver},flags={hex(flags)})"
        else:
            idx_off = off1
            header_type = "v1"

        f.seek(idx_off)
        comp = f.read(1)[0]
        if comp:
            zsize, usize = struct.unpack("<QQ", f.read(16))
            data = zlib.decompress(f.read(zsize))
        else:
            usize = struct.unpack("<Q", f.read(8))[0]
            data = f.read(usize)

        pos = 0
        total_files = 0
        enc_files = 0
        has_sen = False
        plaintext_names = []
        startup_info = None

        while pos < len(data):
            tag = data[pos : pos + 4]
            sz = struct.unpack("<Q", data[pos + 4 : pos + 12])[0]
            chunk = data[pos + 12 : pos + 12 + sz]
            pos += 12 + sz
            if tag == b"sen:":
                has_sen = True
            elif tag == b"File":
                total_files += 1
                cpos = 0
                fname = None
                fl = 0
                segs = []
                while cpos < len(chunk):
                    ctag = chunk[cpos : cpos + 4]
                    csz = struct.unpack("<Q", chunk[cpos + 4 : cpos + 12])[0]
                    cbody = chunk[cpos + 12 : cpos + 12 + csz]
                    cpos += 12 + csz
                    if ctag == b"info":
                        fl, _osz, _psz, nlen = struct.unpack("<IQQH", cbody[:22])
                        fname = cbody[22 : 22 + nlen * 2].decode("utf-16le", errors="replace")
                    elif ctag == b"segm":
                        sp = 0
                        while sp < len(cbody):
                            sf, soff, sosz, spsz = struct.unpack("<IQQQ", cbody[sp : sp + 28])
                            segs.append((sf, soff, sosz, spsz))
                            sp += 28
                if fl & 0x80000000:
                    enc_files += 1
                if fname and not re.fullmatch(r"[0-9a-f]{32}", fname):
                    plaintext_names.append(fname)
                if path.name == "data.xp3" and fname == "startup.tjs":
                    buf = bytearray()
                    for sf, soff, _sosz, spsz in segs:
                        f.seek(soff)
                        raw = f.read(spsz)
                        if sf & 1:
                            raw = zlib.decompress(raw)
                        buf.extend(raw)
                    text_ascii = "".join(chr(c) if 32 <= c < 127 else "." for c in buf[:120])
                    startup_info = {
                        "name": fname,
                        "flags": hex(fl),
                        "size": len(buf),
                        "magic_hex": bytes(buf[:8]).hex(),
                        "magic_ascii": bytes(buf[:8]).decode("ascii", errors="replace"),
                        "contains_corrupted_msg": b"corrupted execution file" in bytes(buf),
                        "contains_corrupted_utf16": "corrupted execution file".encode("utf-16le") in bytes(buf),
                        "preview": text_ascii,
                    }

    hnfn = read_hnfn_entries(path) if has_sen else []
    hnfn_names = [n for _, n in hnfn]
    has_subdirs = any("/" in n for n in hnfn_names)
    return {
        "name": path.name,
        "size_bytes": size,
        "sig_exists": sig_exists,
        "header_type": header_type,
        "index_file_count": total_files,
        "encrypted_flag_count": enc_files,
        "has_sen_chunk": has_sen,
        "hnfn_name_count": len(hnfn_names),
        "plaintext_index_names": plaintext_names,
        "has_subdirectories": has_subdirs,
        "sample_names": sorted(hnfn_names)[:8],
        "startup_forensics": startup_info,
    }


def pe_info(path: Path) -> dict:
    with open(path, "rb") as f:
        b = f.read()
    pe = struct.unpack("<I", b[0x3C:0x40])[0]
    machine = struct.unpack("<H", b[pe + 4 : pe + 6])[0]
    nsect = struct.unpack("<H", b[pe + 6 : pe + 8])[0]
    opt_sz = struct.unpack("<H", b[pe + 20 : pe + 22])[0]
    off = pe + 24 + opt_sz
    sections = []
    for i in range(nsect):
        name, vsize, va, rsz, rptr = struct.unpack("<8sIIII", b[off + i * 40 : off + i * 40 + 24])
        sections.append({
            "name": name.rstrip(b"\x00").decode("ascii", errors="replace"),
            "va": hex(va),
            "virtual_size": vsize,
            "raw_size": rsz,
        })
    return {
        "size_bytes": len(b),
        "machine": hex(machine),
        "arch": "x86-32" if machine == 0x14C else ("x64" if machine == 0x8664 else "other"),
        "sections": sections,
    }


def main():
    archives = [inspect_xp3_meta(p) for p in sorted(GAME_DIR.glob("*.xp3"))]

    loaded_set = set()
    if EXP1_MODULES.exists():
        for line in EXP1_MODULES.read_text(encoding="utf-8", errors="ignore").splitlines():
            m = re.match(r"^\s*([^\s]+\.dll)\s+", line, re.IGNORECASE)
            if m:
                loaded_set.add(m.group(1).lower())

    plugins = []
    for dll in sorted((GAME_DIR / "plugin").glob("*.dll"), key=lambda p: p.name.lower()):
        info = pe_info(dll)
        plugins.append({
            "name": dll.name,
            "size_bytes": dll.stat().st_size,
            "arch": info["arch"],
            "sig_exists": Path(str(dll) + ".sig").exists(),
            "loaded_at_title_screen": dll.name.lower() in loaded_set,
        })

    exe_path = GAME_DIR / "SenrenBanka.exe"
    exe = pe_info(exe_path)
    exe["sig_exists"] = Path(str(exe_path) + ".sig").exists()

    with open(exe_path, "rb") as f:
        eb = f.read()
    opts = set()
    for m in re.finditer(rb"(?:-\x00)(?:[a-z0-9_]\x00){3,24}\x00\x00", eb):
        s = m.group(0)[:-2].decode("utf-16le", errors="ignore")
        if s in (
            "-startup", "-forcelog", "-logerror", "-debug", "-datapath",
            "-readencoding", "-vomstyle", "-wheel", "-contfreq", "-padinterval",
            "-nosel", "-sel", "-about", "-arg", "-data", "-evalcontext",
            "-uselfh", "-ghcompact", "-bitmapallocator", "-bitmapheapsize",
        ):
            opts.add(s)
    exe["key_cli_options_found"] = sorted(opts)

    result = {
        "game_dir": str(GAME_DIR),
        "exe": exe,
        "archives": archives,
        "plugins": plugins,
        "plugin_count": len(plugins),
        "plugins_loaded_at_title": sum(1 for p in plugins if p["loaded_at_title_screen"]),
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {OUT_JSON}")
    print(f"Archives: {len(archives)}, Plugins: {len(plugins)} (loaded at title: {result['plugins_loaded_at_title']})")
    for a in archives:
        print(f"  {a['name']:18s} size={a['size_bytes']:11d} sig={str(a['sig_exists']):5s} files={a['index_file_count']:5d} enc={a['encrypted_flag_count']:5d} hnfn={a['hnfn_name_count']:5d} subdirs={a['has_subdirectories']} plain={a['plaintext_index_names']}")


if __name__ == "__main__":
    main()
