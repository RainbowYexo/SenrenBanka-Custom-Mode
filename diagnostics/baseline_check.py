#!/usr/bin/env python3
"""Record and verify exact baseline state of SenrenBanka directory and senrenbanka.cfu."""

import argparse
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

GAME_DIR = Path(r"D:\Steam\steamapps\common\SenrenBanka")
CFU_PATH = Path(os.environ.get("APPDATA", "")) / r"YuzuSoft\SenrenBanka\senrenbanka.cfu"
DIAG_DIR = Path(r"d:\Projects\Senrenbanka\diagnostics")
BACKUP_CFU = DIAG_DIR / "backup" / "senrenbanka.cfu.bak"
BASELINE_JSON = DIAG_DIR / "results" / "baseline_files.json"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def snapshot_dir() -> dict:
    entries = {}
    for sub in ("", "plugin"):
        base = GAME_DIR / sub if sub else GAME_DIR
        if not base.exists():
            continue
        for item in sorted(base.iterdir(), key=lambda p: p.name.lower()):
            rel = item.relative_to(GAME_DIR).as_posix()
            st = item.stat()
            entries[rel] = {
                "is_dir": item.is_dir(),
                "size": st.st_size if item.is_file() else 0,
                "mtime_ns": st.st_mtime_ns,
            }
    cfu_info = None
    if CFU_PATH.exists():
        st = CFU_PATH.stat()
        cfu_info = {
            "path": str(CFU_PATH),
            "size": st.st_size,
            "sha256": sha256_file(CFU_PATH),
        }
    return {"game_dir": str(GAME_DIR), "entries": entries, "cfu": cfu_info}


def record():
    (DIAG_DIR / "results").mkdir(parents=True, exist_ok=True)
    (DIAG_DIR / "backup").mkdir(parents=True, exist_ok=True)
    if CFU_PATH.exists() and not BACKUP_CFU.exists():
        shutil.copy2(CFU_PATH, BACKUP_CFU)
        print(f"Backed up {CFU_PATH} -> {BACKUP_CFU}")
    snap = snapshot_dir()
    BASELINE_JSON.write_text(json.dumps(snap, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Recorded baseline: {len(snap['entries'])} entries -> {BASELINE_JSON}")


def restore_cfu():
    if BACKUP_CFU.exists():
        shutil.copy2(BACKUP_CFU, CFU_PATH)
        print(f"Restored {CFU_PATH} from backup")


def verify():
    if not BASELINE_JSON.exists():
        print("ERROR: baseline_files.json not found", file=sys.stderr)
        sys.exit(2)
    base = json.loads(BASELINE_JSON.read_text(encoding="utf-8"))
    cur = snapshot_dir()
    diffs = []
    base_e = base["entries"]
    cur_e = cur["entries"]
    for k in sorted(set(base_e) | set(cur_e)):
        if k not in base_e:
            diffs.append(f"ADDED: {k}")
        elif k not in cur_e:
            diffs.append(f"REMOVED: {k}")
        elif base_e[k] != cur_e[k]:
            diffs.append(f"CHANGED: {k} base={base_e[k]} cur={cur_e[k]}")

    cfu_match = True
    if base.get("cfu") != cur.get("cfu"):
        base_sha = (base.get("cfu") or {}).get("sha256")
        cur_sha = (cur.get("cfu") or {}).get("sha256")
        if base_sha != cur_sha:
            cfu_match = False
            diffs.append(f"CFU CHANGED: base_sha={base_sha} cur_sha={cur_sha}")

    out = {"ok": len(diffs) == 0, "cfu_sha256_match": cfu_match, "diffs": diffs}
    (DIAG_DIR / "results" / "rollback_verify.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(out, ensure_ascii=False, indent=2))
    if not out["ok"]:
        sys.exit(1)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--verify", action="store_true")
    p.add_argument("--restore-cfu", action="store_true")
    args = p.parse_args()
    if args.restore_cfu:
        restore_cfu()
    elif args.verify:
        verify()
    else:
        record()


if __name__ == "__main__":
    main()
