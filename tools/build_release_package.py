#!/usr/bin/env python3
"""Build and self-audit a clean local release package for SenrenBanka Custom Mode.

STRICTLY excludes:
- Official Steam game binaries/archives (.exe, .dll, .xp3, .tlg, .pimg, .opus)
- User configs/backups/private saves (senrenbanka.cfu*, saves/*, editor/data/*)
- Logs, caches, temp files, uncompressed BMP screenshots
- Hardcoded personal paths in runtime code & launch scripts
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]

ROOT_FILES = [
    "README.md",
    "CHANGELOG.md",
    "PROJECT_HANDOFF.md",
    "start_editor.ps1",
    "stop_editor.ps1",
    "start_game.ps1",
    "enable_mod.ps1",
    "disable_mod.ps1",
]

FORBIDDEN_EXTS = {
    ".xp3", ".sig", ".tlg", ".pimg", ".opus", ".ogg", ".wav", ".mp3",
    ".exe", ".dll", ".bmp", ".dmp", ".bak", ".tmp", ".pyc", ".pyo", ".tpm",
}

FORBIDDEN_DIR_NAMES = {
    "__pycache__", ".git", ".backups", "shots", "shots_step2", "shots_step3",
    "shots_step4", "shots_step5", "shots_original", "inspected", "engine_inspect",
}

HARDCODED_PATTERNS = [
    re.compile(r"yexo", re.IGNORECASE),
    re.compile(r"d:[\\/]+projects[\\/]+senrenbanka", re.IGNORECASE),
    re.compile(r"d:[\\/]+steam[\\/]+steamapps", re.IGNORECASE),
]

RUNTIME_CODE_EXTS = {".tjs", ".py", ".ps1"}


def _copy_file(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def _copy_tree_filtered(src_root: Path, dst_root: Path, allowed_exts: set[str] | None = None, skip_names: set[str] | None = None) -> int:
    count = 0
    if not src_root.exists():
        return 0
    for p in src_root.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(src_root)
        if any(part in FORBIDDEN_DIR_NAMES for part in rel.parts):
            continue
        if skip_names and p.name in skip_names:
            continue
        if p.suffix.lower() in FORBIDDEN_EXTS:
            continue
        if allowed_exts is not None and p.suffix.lower() not in allowed_exts:
            continue
        _copy_file(p, dst_root / rel)
        count += 1
    return count


def _read_text_auto(path: Path) -> str:
    raw = path.read_bytes()
    if raw.startswith(b"\xff\xfe"):
        return raw[2:].decode("utf-16-le", errors="ignore")
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8", errors="ignore")
    return raw.decode("utf-8", errors="ignore")


def audit_package(out_dir: Path) -> dict[str, Any]:
    file_count = 0
    total_bytes = 0
    forbidden_hits: list[str] = []
    private_hits: list[str] = []
    hardcoded_hits: list[str] = []

    for p in out_dir.rglob("*"):
        if not p.is_file():
            continue
        file_count += 1
        total_bytes += p.stat().st_size
        rel = p.relative_to(out_dir).as_posix()
        low_rel = rel.lower()

        if p.suffix.lower() in FORBIDDEN_EXTS:
            forbidden_hits.append(rel)
        if "senrenbanka.cfu" in low_rel or "preview_ipc_dir.txt" in low_rel or low_rel.startswith("editor/data/"):
            private_hits.append(rel)
        if low_rel.startswith("senrenbankacustommod/saves/") and p.name != ".gitkeep":
            private_hits.append(rel)
        if "_steam_preview_" in low_rel or "/.backups/" in low_rel:
            private_hits.append(rel)

        # Scan runtime code & scripts for personal hardcoded paths
        if p.suffix.lower() in RUNTIME_CODE_EXTS and not low_rel.startswith("editor/tests/"):
            txt = _read_text_auto(p)
            for pat in HARDCODED_PATTERNS:
                if pat.search(txt):
                    hardcoded_hits.append(f"{rel} matched /{pat.pattern}/")

    ok = not forbidden_hits and not private_hits and not hardcoded_hits
    return {
        "ok": ok,
        "packageDir": str(out_dir),
        "fileCount": file_count,
        "totalBytes": total_bytes,
        "totalMB": round(total_bytes / (1024 * 1024), 3),
        "forbiddenHits": forbidden_hits,
        "privateHits": private_hits,
        "hardcodedHits": hardcoded_hits,
    }


def build_package(version: str, out_dir: Path) -> dict[str, Any]:
    if out_dir.exists():
        # Safety check: only replace a directory named SenrenBankaCustomMod_*
        if not out_dir.name.startswith("SenrenBankaCustomMod_"):
            raise ValueError(f"Refusing to delete unexpected directory: {out_dir}")
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Root docs and launch scripts
    for fname in ROOT_FILES:
        src = PROJECT_ROOT / fname
        if src.is_file():
            _copy_file(src, out_dir / fname)

    # 2. docs/ (markdown reports only; exclude raw engine_inspect dumps)
    _copy_tree_filtered(PROJECT_ROOT / "docs", out_dir / "docs", allowed_exts={".md"})

    # 3. editor/ (exclude editor/data, logs, screenshots, __pycache__)
    _copy_file(PROJECT_ROOT / "editor" / "README.md", out_dir / "editor" / "README.md")
    _copy_tree_filtered(PROJECT_ROOT / "editor" / "server", out_dir / "editor" / "server", allowed_exts={".py"})
    _copy_tree_filtered(
        PROJECT_ROOT / "editor" / "frontend",
        out_dir / "editor" / "frontend",
        allowed_exts={".html", ".css", ".js", ".svg", ".png", ".json"},
    )
    _copy_tree_filtered(PROJECT_ROOT / "editor" / "schemas", out_dir / "editor" / "schemas", allowed_exts={".json"})
    _copy_tree_filtered(
        PROJECT_ROOT / "editor" / "tests",
        out_dir / "editor" / "tests",
        allowed_exts={".py", ".mjs"},
    )

    # 4. SenrenBankaCustomMod/ runtime package
    mod_src = PROJECT_ROOT / "SenrenBankaCustomMod"
    mod_dst = out_dir / "SenrenBankaCustomMod"
    _copy_tree_filtered(mod_src / "bootstrap", mod_dst / "bootstrap", allowed_exts={".tjs"})
    _copy_tree_filtered(
        mod_src / "engine",
        mod_dst / "engine",
        allowed_exts={".tjs"},
        skip_names={"OriginalAudioPreview.tjs"},
    )
    _copy_file(mod_src / "scripts" / "main.tjs", mod_dst / "scripts" / "main.tjs")

    # Stories: manifest + formal demo dual files only (no backups, no temp copies, no legacy placeholders)
    _copy_file(mod_src / "stories" / "manifest.json", mod_dst / "stories" / "manifest.json")
    _copy_file(mod_src / "stories" / "demo" / "story.json", mod_dst / "stories" / "demo" / "story.json")
    if (mod_src / "stories" / "demo" / "story.editor.json").is_file():
        _copy_file(mod_src / "stories" / "demo" / "story.editor.json", mod_dst / "stories" / "demo" / "story.editor.json")

    # Assets: ONLY virtual catalog index + empty custom/ dir
    _copy_file(mod_src / "assets" / "original_asset_catalog.json", mod_dst / "assets" / "original_asset_catalog.json")
    (mod_dst / "assets" / "custom").mkdir(parents=True, exist_ok=True)
    (mod_dst / "assets" / "custom" / ".gitkeep").write_text("", encoding="utf-8")

    # Config template ONLY (never copy senrenbanka.cfu* or preview_ipc_dir.txt!)
    _copy_file(mod_src / "config" / "mod.json", mod_dst / "config" / "mod.json")

    # Diagnostics: ONLY the controlled preview bridge launcher
    _copy_file(mod_src / "diagnostics" / "run_preview_bridge.tjs", mod_dst / "diagnostics" / "run_preview_bridge.tjs")

    # Empty runtime directories
    for empty_sub in ("saves", "logs"):
        d = mod_dst / empty_sub
        d.mkdir(parents=True, exist_ok=True)
        (d / ".gitkeep").write_text("", encoding="utf-8")

    audit = audit_package(out_dir)
    return audit


def main() -> None:
    parser = argparse.ArgumentParser(description="Build SenrenBanka Custom Mode release package")
    parser.add_argument("--version", default="0.5.5", help="Release version string")
    parser.add_argument("--out", default="", help="Output directory path")
    args = parser.parse_args()

    out_dir = Path(args.out).resolve() if args.out else (PROJECT_ROOT / f"SenrenBankaCustomMod_{args.version}")
    audit = build_package(args.version, out_dir)
    print(json.dumps(audit, ensure_ascii=False, indent=2))
    if not audit["ok"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
