#!/usr/bin/env python3
"""Read-only parser for Yuzusoft SenrenBanka XP3 `sen:` -> `hnfn` filename tables."""

import json
import struct
import sys
import zlib
from pathlib import Path
from typing import Dict, List, Tuple

XP3_MAGIC = b"XP3\r\n \n\x1a\x8b\x67\x01"
XP3_HEADER_V2_OFF = 0x17


def read_hnfn_entries(xp3_path: str | Path) -> List[Tuple[int, str]]:
    """Return list of (hash, filename) from the archive's `sen:` filename table."""
    xp3_path = Path(xp3_path)
    with open(xp3_path, "rb") as f:
        magic = f.read(11)
        if magic != XP3_MAGIC:
            raise ValueError(f"Not an XP3 archive: {xp3_path}")
        off1 = struct.unpack("<Q", f.read(8))[0]
        if off1 == XP3_HEADER_V2_OFF:
            _ver, _flags, _idx_sz, idx_off = struct.unpack("<IBQQ", f.read(21))
        else:
            idx_off = off1

        f.seek(idx_off)
        comp = f.read(1)[0]
        if comp:
            zsize, _usize = struct.unpack("<QQ", f.read(16))
            data = zlib.decompress(f.read(zsize))
        else:
            usize = struct.unpack("<Q", f.read(8))[0]
            data = f.read(usize)

        pos = 0
        while pos < len(data):
            tag = data[pos : pos + 4]
            sz = struct.unpack("<Q", data[pos + 4 : pos + 12])[0]
            chunk = data[pos + 12 : pos + 12 + sz]
            pos += 12 + sz
            if tag == b"sen:":
                off, _usz, csz = struct.unpack("<QII", chunk[:16])
                f.seek(off)
                raw = zlib.decompress(f.read(csz))
                p = 0
                out: List[Tuple[int, str]] = []
                while p + 12 <= len(raw):
                    htag = raw[p : p + 4]
                    hsz = struct.unpack("<Q", raw[p + 4 : p + 12])[0]
                    body = raw[p + 12 : p + 12 + hsz]
                    p += 12 + hsz
                    if htag == b"hnfn":
                        h, nlen = struct.unpack("<IH", body[:6])
                        name = body[6 : 6 + nlen * 2].decode("utf-16le", errors="replace")
                        if not name.startswith("$$$"):
                            out.append((h, name))
                return out
    return []


def scan_game_archives(game_dir: str | Path) -> Dict[str, List[str]]:
    game_dir = Path(game_dir)
    result: Dict[str, List[str]] = {}
    for xp3 in sorted(game_dir.glob("*.xp3")):
        try:
            entries = read_hnfn_entries(xp3)
            result[xp3.name] = [n for _, n in entries]
        except Exception as e:
            print(f"WARN: failed to read {xp3.name}: {e}", file=sys.stderr)
    return result


if __name__ == "__main__":
    game = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"D:\Steam\steamapps\common\SenrenBanka")
    res = scan_game_archives(game)
    summary = {k: len(v) for k, v in res.items()}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
