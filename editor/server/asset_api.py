"""Read-only original asset catalog query and custom asset scanner."""
from __future__ import annotations

import json
from collections import Counter
from typing import Any

from .config import CATALOG_PATH, CUSTOM_ASSETS_ROOT

SUPPORTED_IMG_EXT = {".png", ".jpg", ".jpeg"}
SUPPORTED_AUDIO_EXT = {".ogg", ".opus", ".wav"}
CONVERT_NEEDED_EXT = {
    ".webp": "不支持 WebP，建议转换为 PNG（保留 RGBA）",
    ".mp3": "不支持 MP3，建议转换为 48kHz Ogg Vorbis (.ogg)",
}

_catalog_cache: dict[str, Any] | None = None
_catalog_mtime_ns: int = -1


def _load_raw_catalog() -> dict[str, Any]:
    global _catalog_cache, _catalog_mtime_ns
    if not CATALOG_PATH.exists():
        return {"schemaVersion": 1, "totalEntries": 0, "assets": []}
    st = CATALOG_PATH.stat()
    if _catalog_cache is not None and st.st_mtime_ns == _catalog_mtime_ns:
        return _catalog_cache
    data = json.loads(CATALOG_PATH.read_text(encoding="utf-8-sig"))
    _catalog_cache = data
    _catalog_mtime_ns = st.st_mtime_ns
    return data


def get_catalog_path_index() -> dict[str, dict[str, Any]]:
    data = _load_raw_catalog()
    index: dict[str, dict[str, Any]] = {}
    for entry in data.get("assets", []):
        sp = entry.get("storagePath")
        if isinstance(sp, str) and sp:
            index[sp.replace("\\", "/")] = entry
    return index


def get_catalog(
    asset_type: str | None = None,
    status: str | None = None,
    character: str | None = None,
    q: str | None = None,
    used_in_demo: str | None = None,
) -> dict[str, Any]:
    data = _load_raw_catalog()
    all_items: list[dict[str, Any]] = data.get("assets", [])

    counts_by_type = dict(Counter(x.get("assetType") or "unknown" for x in all_items))
    counts_by_status = dict(Counter(x.get("verificationStatus") or "unknown" for x in all_items))
    characters_map: dict[str, str] = {}
    for x in all_items:
        cid = x.get("characterId")
        cname = x.get("characterName")
        if cid and cname and cid not in characters_map:
            characters_map[cid] = cname

    q_low = (q or "").strip().lower()
    demo_filter: bool | None = None
    if used_in_demo in ("true", "1"):
        demo_filter = True
    elif used_in_demo in ("false", "0"):
        demo_filter = False

    filtered: list[dict[str, Any]] = []
    for item in all_items:
        if asset_type and item.get("assetType") != asset_type:
            continue
        if status and item.get("verificationStatus") != status:
            continue
        if character and item.get("characterId") != character:
            continue
        if demo_filter is not None and bool(item.get("usedInDemo")) != demo_filter:
            continue
        if q_low:
            hay = " ".join(
                str(item.get(k) or "")
                for k in ("assetId", "storagePath", "characterId", "characterName", "expression", "costume", "sourceArchive")
            ).lower()
            if q_low not in hay:
                continue
        filtered.append(item)

    return {
        "schemaVersion": data.get("schemaVersion", 1),
        "total": len(all_items),
        "filtered": len(filtered),
        "countsByType": counts_by_type,
        "countsByStatus": counts_by_status,
        "characters": [{"id": k, "name": v} for k, v in sorted(characters_map.items())],
        "items": filtered,
    }


def list_custom_assets() -> dict[str, Any]:
    if not CUSTOM_ASSETS_ROOT.exists():
        return {"rootExists": False, "total": 0, "items": []}
    items: list[dict[str, Any]] = []
    for p in sorted(CUSTOM_ASSETS_ROOT.rglob("*")):
        if not p.is_file():
            continue
        if p.name.lower() == "readme.md":
            continue
        rel = p.relative_to(CUSTOM_ASSETS_ROOT).as_posix()
        ext = p.suffix.lower()
        if ext in SUPPORTED_IMG_EXT:
            kind, ok, note = "image", True, "原生支持"
        elif ext in SUPPORTED_AUDIO_EXT:
            kind, ok, note = "audio", True, "原生支持"
        elif ext in CONVERT_NEEDED_EXT:
            kind, ok, note = "unsupported", False, CONVERT_NEEDED_EXT[ext]
        else:
            kind, ok, note = "other", False, f"未验证格式 ({ext or 'none'})"
        items.append({
            "relPath": rel,
            "sizeBytes": p.stat().st_size,
            "ext": ext,
            "kind": kind,
            "supported": ok,
            "note": note,
        })
    return {"rootExists": True, "total": len(items), "items": items}
