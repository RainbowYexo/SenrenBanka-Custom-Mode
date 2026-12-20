"""Dual-file story manager (story.json UTF-8 BOM + story.editor.json) with atomic writes and backups."""
from __future__ import annotations

import json
import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from . import EDITOR_VERSION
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


def _node_fingerprint(node: dict[str, Any]) -> str:
    """Compact deterministic signature for reorder-resilient layout reconciliation."""
    ntype = str(node.get("type") or "")
    parts = [ntype]
    for key in ("name", "label", "charId", "speaker", "action", "effect", "var", "target", "endingId", "prompt", "src"):
        val = node.get(key)
        if val is not None and str(val) != "":
            parts.append(f"{key}={str(val)[:28]}")
    txt = node.get("text")
    if isinstance(txt, str) and txt:
        parts.append(f"t={txt[:32]}")
    return "|".join(parts)


def _normalize_viewport(vp: Any) -> dict[str, Any]:
    if not isinstance(vp, dict):
        return {"x": 0, "y": 0, "zoom": 1.0}
    try:
        x = float(vp.get("x", 0))
    except (TypeError, ValueError):
        x = 0.0
    try:
        y = float(vp.get("y", 0))
    except (TypeError, ValueError):
        y = 0.0
    try:
        zoom = float(vp.get("zoom", 1.0))
    except (TypeError, ValueError):
        zoom = 1.0
    zoom = max(0.25, min(2.0, round(zoom, 3)))
    return {"x": round(x, 1), "y": round(y, 1), "zoom": zoom}


def _normalize_editor_meta(story_id: str, editor_data: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {
        "editorSchemaVersion": 1,
        "editorVersion": EDITOR_VERSION,
        "storyId": story_id,
        "updatedAt": _now_iso(),
        "viewport": _normalize_viewport(editor_data.get("viewport")),
        "nodes": editor_data.get("nodes") if isinstance(editor_data.get("nodes"), dict) else {},
        "edges": editor_data.get("edges") if isinstance(editor_data.get("edges"), dict) else {},
    }
    if isinstance(editor_data.get("nodeOrder"), list):
        out["nodeOrder"] = [str(k) for k in editor_data["nodeOrder"] if isinstance(k, str) and k.strip()]
    if isinstance(editor_data.get("breakpoints"), list):
        out["breakpoints"] = list(dict.fromkeys(str(k) for k in editor_data["breakpoints"] if isinstance(k, str) and k.strip()))
    else:
        out["breakpoints"] = []
    return out


def generate_default_editor_meta(story_data: dict[str, Any]) -> dict[str, Any]:
    """Generate clean route-column layout metadata without polluting story.json."""
    script = story_data.get("script") if isinstance(story_data.get("script"), list) else []
    nodes_meta: dict[str, dict[str, Any]] = {}
    node_order: list[str] = []
    col_x = 80
    cur_y = 60
    col_w = 370
    row_h = 128

    for idx, node in enumerate(script):
        if not isinstance(node, dict):
            continue
        ntype = node.get("type", "")
        if ntype == "label" and idx > 0 and cur_y > 680:
            col_x += col_w
            cur_y = 60
        key = node_layout_key(node, idx)
        node_order.append(key)
        est_h = 96
        if ntype == "choice":
            est_h = 84 + max(1, len(node.get("options") or [])) * 26
        elif ntype == "if":
            est_h = 84 + max(2, len(node.get("branches") or []) + 1) * 26
        nodes_meta[key] = {
            "x": col_x,
            "y": cur_y,
            "width": 290,
            "height": est_h,
            "collapsed": False,
            "fingerprint": _node_fingerprint(node),
        }
        cur_y += max(row_h, est_h + 26)

    return {
        "editorSchemaVersion": 1,
        "editorVersion": EDITOR_VERSION,
        "storyId": str(story_data.get("id") or "story"),
        "updatedAt": _now_iso(),
        "viewport": {"x": 0, "y": 0, "zoom": 1.0},
        "nodeOrder": node_order,
        "nodes": nodes_meta,
        "edges": {},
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
        editor_out = _normalize_editor_meta(story_id, editor_data)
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
    editor_out = _normalize_editor_meta(story_id, editor_data)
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


def duplicate_story(source_id: str, new_id: str, new_title: str = "") -> dict[str, Any]:
    """Safely clone an existing story + its editor layout into a new storyId."""
    src_sid = validate_story_id(source_id)
    dst_sid = validate_story_id(new_id)
    if src_sid == dst_sid:
        raise ValueError("New story ID must be different from source story ID")

    src_story_path, src_editor_path, _ = _get_story_paths(src_sid)
    dst_story_path, dst_editor_path, _ = _get_story_paths(dst_sid)
    if not src_story_path.exists():
        raise FileNotFoundError(f"Source story not found: {src_sid}")
    if dst_story_path.exists():
        raise FileExistsError(f"Story '{dst_sid}' already exists")

    story_data, _ = _read_json_with_bom_info(src_story_path)
    story_data["id"] = dst_sid
    clean_title = (new_title or "").strip() or f"{story_data.get('title', src_sid)}（副本）"
    story_data["title"] = clean_title

    if src_editor_path.exists():
        raw_editor, _ = _read_json_with_bom_info(src_editor_path)
        editor_data = _normalize_editor_meta(dst_sid, raw_editor)
    else:
        editor_data = generate_default_editor_meta(story_data)

    _atomic_write_json_bom(dst_story_path, story_data, backup_dir=None)
    _atomic_write_json_bom(dst_editor_path, editor_data, backup_dir=None)

    manifest = _load_manifest()
    stories = [s for s in manifest.get("stories", []) if s.get("id") != dst_sid]
    stories.append({
        "id": dst_sid,
        "title": clean_title,
        "author": str(story_data.get("author") or ""),
        "version": str(story_data.get("version") or "1.0.0"),
        "format": "json",
        "entry": f"{dst_sid}/story.json",
        "baseDir": f"{dst_sid}/",
        "cover": "",
        "description": f"Cloned from {src_sid}",
        "enabled": True,
    })
    manifest["stories"] = stories
    _atomic_write_json_bom(MANIFEST_PATH, manifest, backup_dir=STORIES_ROOT / ".backups")

    return load_story(dst_sid)


def delete_story(story_id: str) -> dict[str, Any]:
    """Delete a non-demo custom story inside STORIES_ROOT and unregister it from manifest.json."""
    sid = validate_story_id(story_id)
    if sid == "demo":
        raise SecurityError("Refusing to delete protected formal story 'demo'")
    story_dir = resolve_story_dir(sid)
    if not story_dir.exists():
        raise FileNotFoundError(f"Story not found: {sid}")

    shutil.rmtree(story_dir)

    manifest = _load_manifest()
    before_len = len(manifest.get("stories", []))
    manifest["stories"] = [s for s in manifest.get("stories", []) if s.get("id") != sid]
    if len(manifest["stories"]) != before_len:
        _atomic_write_json_bom(MANIFEST_PATH, manifest, backup_dir=STORIES_ROOT / ".backups")

    return {"ok": True, "deletedStoryId": sid}
