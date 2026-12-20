"""Dual-file story manager (story.json UTF-8 BOM + story.editor.json) with atomic writes and backups."""
from __future__ import annotations

import json
import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from .asset_api import get_catalog_path_index
from .config import (
    MANIFEST_PATH,
    MAX_BACKUPS,
    STORIES_ROOT,
    UTF8_BOM,
    SecurityError,
    resolve_in_root,
    resolve_story_dir,
    validate_story_id,
)
from .validator import validate_story


def _now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _backup_file(path: Path, backup_dir: Path) -> Path | None:
    if not path.exists():
        return None
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    dst = backup_dir / f"{path.stem}.{stamp}{path.suffix}.bak"
    shutil.copy2(path, dst)
    # Retain only the newest MAX_BACKUPS files for this stem
    existing = sorted(backup_dir.glob(f"{path.stem}.*{path.suffix}.bak"))
    for old in existing[:-MAX_BACKUPS]:
        try:
            old.unlink()
        except OSError:
            pass
    return dst


def _atomic_write_json_bom(path: Path, data: Any, backup_dir: Path | None = None) -> Path | None:
    """Write JSON with guaranteed UTF-8 BOM via .tmp -> verify -> backup -> os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(path.name + ".tmp")
    encoded = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    raw_bytes = UTF8_BOM + encoded.encode("utf-8")

    try:
        with open(tmp_path, "wb") as f:
            f.write(raw_bytes)
            f.flush()
            os.fsync(f.fileno())

        # Re-read & verify BOM and valid JSON integrity before replacing live file
        check_bytes = tmp_path.read_bytes()
        if not check_bytes.startswith(UTF8_BOM):
            raise IOError("Verification failed: missing UTF-8 BOM on temp file")
        parsed = json.loads(check_bytes.decode("utf-8-sig"))
        if parsed != data:
            raise IOError("Verification failed: temp JSON round-trip mismatch")

        backup_path = _backup_file(path, backup_dir) if backup_dir is not None else None
        os.replace(tmp_path, path)
        return backup_path
    except Exception:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise


def _read_json_with_bom_info(path: Path) -> tuple[Any, bool]:
    raw = path.read_bytes()
    has_bom = raw.startswith(UTF8_BOM)
    data = json.loads(raw.decode("utf-8-sig"))
    return data, has_bom


def node_layout_key(node: dict[str, Any], idx: int) -> str:
    nid = node.get("id")
    if isinstance(nid, str) and nid.strip():
        return nid.strip()
    return f"idx_{idx}"


def generate_default_editor_meta(story_data: dict[str, Any]) -> dict[str, Any]:
    """Generate clean vertical-column layout metadata without polluting story.json."""
    script = story_data.get("script") if isinstance(story_data.get("script"), list) else []
    nodes_meta: dict[str, dict[str, Any]] = {}
    col_x = 80
    cur_y = 60
    col_w = 340
    row_h = 112

    for idx, node in enumerate(script):
        if not isinstance(node, dict):
            continue
        ntype = node.get("type", "")
        if ntype == "label" and idx > 0:
            col_x += col_w if cur_y > 680 else 0
            if cur_y > 680:
                cur_y = 60
        key = node_layout_key(node, idx)
        nodes_meta[key] = {
            "x": col_x,
            "y": cur_y,
            "collapsed": False,
        }
        cur_y += row_h

    return {
        "editorSchemaVersion": 1,
        "storyId": str(story_data.get("id") or "story"),
        "updatedAt": _now_iso(),
        "viewport": {"x": 0, "y": 0, "zoom": 1.0},
        "nodes": nodes_meta,
    }


def _load_manifest() -> dict[str, Any]:
    if not MANIFEST_PATH.exists():
        return {"schemaVersion": 1, "stories": []}
    data, _ = _read_json_with_bom_info(MANIFEST_PATH)
    return data


def list_stories() -> list[dict[str, Any]]:
    manifest = _load_manifest()
    out: list[dict[str, Any]] = []
    for entry in manifest.get("stories", []):
        if not isinstance(entry, dict):
            continue
        sid = entry.get("id", "")
        rel_entry = entry.get("entry", "")
        exists = False
        has_editor = False
        node_count = 0
        has_bom = False
        try:
            validate_story_id(sid)
            story_path = resolve_in_root(STORIES_ROOT, rel_entry)
            exists = story_path.exists()
            if exists:
                sdata, has_bom = _read_json_with_bom_info(story_path)
                if isinstance(sdata.get("script"), list):
                    node_count = len(sdata["script"])
                has_editor = (story_path.parent / "story.editor.json").exists()
        except (SecurityError, json.JSONDecodeError, OSError):
            pass

        out.append({
            "id": sid,
            "title": entry.get("title", sid),
            "author": entry.get("author", ""),
            "version": entry.get("version", "1.0.0"),
            "format": entry.get("format", "json"),
            "entry": rel_entry,
            "baseDir": entry.get("baseDir", ""),
            "description": entry.get("description", ""),
            "enabled": bool(entry.get("enabled", True)),
            "exists": exists,
            "hasBom": has_bom,
            "hasEditorMeta": has_editor,
            "nodeCount": node_count,
        })
    return out


def _get_story_paths(story_id: str) -> tuple[Path, Path, Path]:
    story_dir = resolve_story_dir(story_id)
    return (
        story_dir / "story.json",
        story_dir / "story.editor.json",
        story_dir / ".backups",
    )


def load_story(story_id: str) -> dict[str, Any]:
    story_path, editor_path, _ = _get_story_paths(story_id)
    if not story_path.exists():
        raise FileNotFoundError(f"Story not found: {story_id}")
    story_data, has_bom = _read_json_with_bom_info(story_path)
    editor_exists = editor_path.exists()
    if editor_exists:
        editor_data, _ = _read_json_with_bom_info(editor_path)
    else:
        editor_data = generate_default_editor_meta(story_data)

    validation = validate_story(story_data, get_catalog_path_index())
    return {
        "storyId": story_id,
        "storyPath": story_path.relative_to(STORIES_ROOT).as_posix(),
        "editorPath": editor_path.relative_to(STORIES_ROOT).as_posix(),
        "hasBom": has_bom,
        "editorExists": editor_exists,
        "story": story_data,
        "editor": editor_data,
        "validation": validation,
    }


def save_story(
    story_id: str,
    story_data: Any,
    editor_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    story_path, editor_path, backup_dir = _get_story_paths(story_id)
    if not isinstance(story_data, dict):
        raise ValueError("story payload must be a JSON object")
    if story_data.get("id") != story_id:
        raise ValueError(f"story.id ({story_data.get('id')!r}) must match route storyId ({story_id!r})")

    validation = validate_story(story_data, get_catalog_path_index())
    if not validation["ok"]:
        raise ValueError(
            f"Validation failed with {validation['errorCount']} error(s); save aborted to protect story.json"
        )

    backup_path = _atomic_write_json_bom(story_path, story_data, backup_dir=backup_dir)
    editor_saved = False
    if editor_data is not None:
        if not isinstance(editor_data, dict):
            raise ValueError("editor payload must be a JSON object")
        editor_out = {
            "editorSchemaVersion": 1,
            "storyId": story_id,
            "updatedAt": _now_iso(),
            "viewport": editor_data.get("viewport") if isinstance(editor_data.get("viewport"), dict) else {"x": 0, "y": 0, "zoom": 1.0},
            "nodes": editor_data.get("nodes") if isinstance(editor_data.get("nodes"), dict) else {},
        }
        _atomic_write_json_bom(editor_path, editor_out, backup_dir=None)
        editor_saved = True

    return {
        "ok": True,
        "storyId": story_id,
        "savedAt": _now_iso(),
        "hasBom": True,
        "editorSaved": editor_saved,
        "backupFile": backup_path.name if backup_path else None,
        "validation": validation,
    }


def save_editor_meta(story_id: str, editor_data: Any) -> dict[str, Any]:
    _, editor_path, _ = _get_story_paths(story_id)
    if not isinstance(editor_data, dict):
        raise ValueError("editor payload must be a JSON object")
    editor_out = {
        "editorSchemaVersion": 1,
        "storyId": story_id,
        "updatedAt": _now_iso(),
        "viewport": editor_data.get("viewport") if isinstance(editor_data.get("viewport"), dict) else {"x": 0, "y": 0, "zoom": 1.0},
        "nodes": editor_data.get("nodes") if isinstance(editor_data.get("nodes"), dict) else {},
    }
    _atomic_write_json_bom(editor_path, editor_out, backup_dir=None)
    return {"ok": True, "storyId": story_id, "updatedAt": editor_out["updatedAt"]}


def create_story(
    story_id: str,
    title: str,
    author: str = "",
    description: str = "",
) -> dict[str, Any]:
    sid = validate_story_id(story_id)
    clean_title = (title or "").strip() or sid
    story_path, editor_path, _ = _get_story_paths(sid)
    if story_path.exists():
        raise FileExistsError(f"Story '{sid}' already exists")

    story_data = {
        "schemaVersion": 1,
        "id": sid,
        "title": clean_title,
        "author": (author or "").strip(),
        "version": "1.0.0",
        "startLabel": "start",
        "variables": {
            "route": "",
        },
        "characters": {},
        "script": [
            {"type": "label", "name": "start"},
            {"type": "narrate", "text": f"欢迎来到原创剧情《{clean_title}》。请使用编辑器添加场景、立绘与对话。"},
            {"type": "end", "endingId": "ending_default", "title": "默认结局"},
        ],
    }
    editor_data = generate_default_editor_meta(story_data)

    _atomic_write_json_bom(story_path, story_data, backup_dir=None)
    _atomic_write_json_bom(editor_path, editor_data, backup_dir=None)

    manifest = _load_manifest()
    stories = manifest.setdefault("stories", [])
    stories = [s for s in stories if s.get("id") != sid]
    stories.append({
        "id": sid,
        "title": clean_title,
        "author": (author or "").strip(),
        "version": "1.0.0",
        "format": "json",
        "entry": f"{sid}/story.json",
        "baseDir": f"{sid}/",
        "cover": "",
        "description": (description or "").strip(),
        "enabled": True,
    })
    manifest["stories"] = stories
    _atomic_write_json_bom(MANIFEST_PATH, manifest, backup_dir=STORIES_ROOT / ".backups")

    return load_story(sid)
