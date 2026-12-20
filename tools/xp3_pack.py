#!/usr/bin/env python3
"""Standard unencrypted KiriKiriZ XP3 v2 packer and verifier."""

import argparse
import os
import struct
import sys
import zlib
from pathlib import Path
from typing import Iterable, List, Tuple

XP3_MAGIC = b"XP3\r\n \n\x1a\x8b\x67\x01"
XP3_HEADER_V2_OFF = 0x17


def adler32_unsigned(data: bytes) -> int:
    return zlib.adler32(data) & 0xFFFFFFFF


def _chunk(tag: bytes, payload: bytes) -> bytes:
    assert len(tag) == 4
    return tag + struct.pack("<Q", len(payload)) + payload


def normalize_arc_path(rel_path: str) -> str:
    return rel_path.replace("\\", "/").lstrip("/")


def pack_xp3(
    entries: Iterable[Tuple[str, bytes]],
    output_path: str | Path,
    compress: bool = True,
) -> dict:
    """Pack (arc_path, raw_bytes) entries into an unencrypted XP3 v2 archive."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Header: magic (11) + off1 (8) + ver (4) + flags (1) + idx_sz (8) + idx_off (8) = 40 bytes
    header_size = 40
    data_chunks = bytearray()
    index_chunks = bytearray()
    file_count = 0

    for arc_name, raw_data in entries:
        arc_name = normalize_arc_path(arc_name)
        orig_size = len(raw_data)
        checksum = adler32_unsigned(raw_data)

        if compress and orig_size > 0:
            packed_data = zlib.compress(raw_data, level=6)
            if len(packed_data) < orig_size:
                seg_flags = 1  # compressed
            else:
                packed_data = raw_data
                seg_flags = 0
        else:
            packed_data = raw_data
            seg_flags = 0

        seg_offset = header_size + len(data_chunks)
        packed_size = len(packed_data)
        data_chunks.extend(packed_data)

        name_utf16 = arc_name.encode("utf-16le")
        name_len_chars = len(arc_name)

        info_payload = struct.pack("<IQQH", 0, orig_size, packed_size, name_len_chars) + name_utf16
        segm_payload = struct.pack("<IQQQ", seg_flags, seg_offset, orig_size, packed_size)
        adlr_payload = struct.pack("<I", checksum)

        file_body = (
            _chunk(b"adlr", adlr_payload)
            + _chunk(b"segm", segm_payload)
            + _chunk(b"info", info_payload)
        )
        index_chunks.extend(_chunk(b"File", file_body))
        file_count += 1

    idx_offset = header_size + len(data_chunks)
    raw_index = bytes(index_chunks)
    comp_index = zlib.compress(raw_index, level=6)
    index_block = b"\x01" + struct.pack("<QQ", len(comp_index), len(raw_index)) + comp_index

    header = (
        XP3_MAGIC
        + struct.pack("<Q", XP3_HEADER_V2_OFF)
        + struct.pack("<IBQQ", 1, 0x80, 0, idx_offset)
    )
    assert len(header) == header_size

    with open(output_path, "wb") as f:
        f.write(header)
        f.write(data_chunks)
        f.write(index_block)

    return {
        "output": str(output_path),
        "files": file_count,
        "archive_size": header_size + len(data_chunks) + len(index_block),
        "index_offset": idx_offset,
    }


def read_xp3(xp3_path: str | Path) -> List[Tuple[str, bytes]]:
    """Read and verify all entries from a standard unencrypted XP3 archive."""
    xp3_path = Path(xp3_path)
    results: List[Tuple[str, bytes]] = []

    with open(xp3_path, "rb") as f:
        magic = f.read(11)
        if magic != XP3_MAGIC:
            raise ValueError(f"Invalid XP3 magic in {xp3_path}: {magic!r}")
        off1 = struct.unpack("<Q", f.read(8))[0]
        if off1 == XP3_HEADER_V2_OFF:
            _ver, _flags, _idx_sz, idx_off = struct.unpack("<IBQQ", f.read(21))
        else:
            idx_off = off1

        f.seek(idx_off)
        comp = f.read(1)[0]
        if comp:
            zsize, usize = struct.unpack("<QQ", f.read(16))
            index_data = zlib.decompress(f.read(zsize))
            if len(index_data) != usize:
                raise ValueError(f"Index size mismatch: {len(index_data)} != {usize}")
        else:
            usize = struct.unpack("<Q", f.read(8))[0]
            index_data = f.read(usize)

        pos = 0
        while pos < len(index_data):
            tag = index_data[pos : pos + 4]
            sz = struct.unpack("<Q", index_data[pos + 4 : pos + 12])[0]
            chunk = index_data[pos + 12 : pos + 12 + sz]
            pos += 12 + sz
            if tag != b"File":
                continue

            cpos = 0
            fname = None
            orig_size = 0
            expected_adlr = None
            segs = []
            while cpos < len(chunk):
                ctag = chunk[cpos : cpos + 4]
                csz = struct.unpack("<Q", chunk[cpos + 4 : cpos + 12])[0]
                cbody = chunk[cpos + 12 : cpos + 12 + csz]
                cpos += 12 + csz
                if ctag == b"info":
                    _fl, orig_size, _psize, nlen = struct.unpack("<IQQH", cbody[:22])
                    fname = cbody[22 : 22 + nlen * 2].decode("utf-16le")
                elif ctag == b"segm":
                    spos = 0
                    while spos < len(cbody):
                        sf, soff, sosz, spsz = struct.unpack("<IQQQ", cbody[spos : spos + 28])
                        segs.append((sf, soff, sosz, spsz))
                        spos += 28
                elif ctag == b"adlr":
                    expected_adlr = struct.unpack("<I", cbody[:4])[0]

            if fname is None:
                raise ValueError("XP3 File chunk missing info")

            buf = bytearray()
            for sf, soff, sosz, spsz in segs:
                f.seek(soff)
                raw = f.read(spsz)
                if len(raw) != spsz:
                    raise ValueError(f"Truncated segment for {fname}")
                if sf & 1:
                    raw = zlib.decompress(raw)
                if len(raw) != sosz:
                    raise ValueError(f"Segment uncompressed size mismatch for {fname}")
                buf.extend(raw)

            data = bytes(buf)
            if len(data) != orig_size:
                raise ValueError(f"File size mismatch for {fname}: {len(data)} != {orig_size}")
            if expected_adlr is not None and adler32_unsigned(data) != expected_adlr:
                raise ValueError(f"Adler32 checksum mismatch for {fname}")
            results.append((fname, data))

    return results


def verify_xp3(xp3_path: str | Path, check_tjs_bom: bool = True) -> dict:
    entries = read_xp3(xp3_path)
    bom_errors = []
    for name, data in entries:
        if check_tjs_bom and name.lower().endswith((".tjs", ".ks")):
            if not data.startswith(b"\xff\xfe"):
                bom_errors.append(name)
            else:
                data[2:].decode("utf-16le")  # validate decoding
    if bom_errors:
        raise ValueError(f"Scripts missing UTF-16LE BOM: {bom_errors}")
    return {"path": str(xp3_path), "files": len(entries), "names": [n for n, _ in entries]}


def pack_directory(src_dir: str | Path, output_path: str | Path, compress: bool = True) -> dict:
    src_dir = Path(src_dir)
    entries = []
    for root, _, files in os.walk(src_dir):
        for fn in sorted(files):
            full = Path(root) / fn
            rel = full.relative_to(src_dir).as_posix()
            entries.append((rel, full.read_bytes()))
    return pack_xp3(entries, output_path, compress=compress)


def main():
    parser = argparse.ArgumentParser(description="KiriKiriZ XP3 v2 packer and verifier")
    parser.add_argument("--pack-dir", help="Source directory to pack")
    parser.add_argument("--output", "-o", help="Output .xp3 path")
    parser.add_argument("--verify", help="Verify an existing .xp3 archive")
    parser.add_argument("--no-compress", action="store_true", help="Store files uncompressed")
    parser.add_argument("--no-bom-check", action="store_true", help="Skip UTF-16LE BOM check")
    args = parser.parse_args()

    if args.pack_dir:
        if not args.output:
            parser.error("--output is required with --pack-dir")
        info = pack_directory(args.pack_dir, args.output, compress=not args.no_compress)
        print(f"Packed {info['files']} files -> {info['output']} ({info['archive_size']} bytes)")
        v = verify_xp3(args.output, check_tjs_bom=not args.no_bom_check)
        print(f"Verified OK: {v['files']} files")
        for n in v["names"]:
            print(f"  - {n}")
    elif args.verify:
        v = verify_xp3(args.verify, check_tjs_bom=not args.no_bom_check)
        print(f"Verified OK: {v['path']} ({v['files']} files)")
        for n in v["names"]:
            print(f"  - {n}")
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
