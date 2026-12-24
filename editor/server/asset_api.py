"""Read-only original asset catalog query, 4-level character index, user prefs, and custom asset scanner."""
from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

from PIL import Image

from .config import (
    CATALOG_PATH,
    CUSTOM_ASSETS_ROOT,
    CUSTOM_META_PATH,
    MAX_CUSTOM_FILE_BYTES,
    MAX_CUSTOM_UPLOAD_BYTES,
    STORIES_ROOT,
    USER_PREFS_PATH,
    SecurityError,
    resolve_in_root,
    validate_story_id,
)

SUPPORTED_IMG_EXT = {".png", ".jpg", ".jpeg"}
SUPPORTED_AUDIO_EXT = {".ogg", ".opus", ".wav"}
CONVERT_NEEDED_EXT = {
    ".webp": "不支持 WebP，建议转换为 PNG（保留 RGBA）",
    ".mp3": "不支持 MP3，建议转换为 48kHz Ogg Vorbis (.ogg)",
}

CUSTOM_ASSET_CATEGORIES: dict[str, dict[str, Any]] = {
    "backgrounds": {"label": "背景", "kind": "image", "exts": [".png", ".jpg", ".jpeg"], "recommended": "1920×1080 PNG/JPG"},
    "characters": {"label": "角色立绘", "kind": "image", "exts": [".png", ".jpg", ".jpeg"], "recommended": "透明底 PNG (RGBA)"},
    "cg": {"label": "事件 CG", "kind": "image", "exts": [".png", ".jpg", ".jpeg"], "recommended": "1920×1080 PNG/JPG"},
    "bgm": {"label": "BGM 音乐", "kind": "audio", "exts": [".ogg", ".opus", ".wav"], "recommended": "48kHz Ogg Vorbis/Opus"},
    "se": {"label": "SE 音效", "kind": "audio", "exts": [".ogg", ".opus", ".wav"], "recommended": "44.1/48kHz OGG/WAV"},
    "voice": {"label": "角色语音", "kind": "audio", "exts": [".ogg", ".opus", ".wav"], "recommended": "48kHz OGG/WAV"},
    "ui": {"label": "UI 素材", "kind": "image", "exts": [".png", ".jpg", ".jpeg"], "recommended": "透明底 PNG (RGBA)"},
}

CATEGORY_ALIASES: dict[str, str] = {
    "background": "backgrounds",
    "backgrounds": "backgrounds",
    "scene": "backgrounds",
    "scenes": "backgrounds",
    "character": "characters",
    "characters": "characters",
    "character_stand": "characters",
    "cg": "cg",
    "bgm": "bgm",
    "audio": "bgm",
    "se": "se",
    "sound": "se",
    "voice": "voice",
    "ui": "ui",
}

_WIN_RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}

STATUS_RANK = {
    "render_verified": 4,
    "load_verified": 3,
    "path_verified": 2,
    "metadata_only": 1,
}

# Multilingual keyword expansion solely for search matching (never mutates catalog data)
SEARCH_ALIASES: dict[str, tuple[str, ...]] = {
    "yoshino": ("芳乃", "朝武芳乃", "よし乃", "yoshino"),
    "murasame": ("丛雨", "ムラサメ", "murasame"),
    "mako": ("茉子", "常陆茉子", "mako"),
    "lena": ("蕾娜", "レナ", "lena"),
    "roka": ("芦花", "马庭芦花", "roka"),
    "mizuha": ("瑞羽", "みづは", "mizuha"),
    "01": ("normal", "正常", "普通", "01"),
    "02": ("smile", "微笑", "笑", "02"),
    "04": ("surprised", "惊讶", "惊", "04"),
    "08h": ("blush", "害羞", "脸红", "08h"),
    "巫女服": ("miko", "巫女", "巫女服"),
    "私服": ("casual", "katana", "私服"),
    "制服": ("uniform", "制服"),
}

_catalog_cache: dict[str, Any] | None = None
_catalog_mtime_ns: int = -1
_catalog_path_index_cache: dict[str, dict[str, Any]] | None = None
_catalog_path_index_mtime_ns: int = -1
_prefs_cache: dict[str, tuple[int, dict[str, Any]]] = {}
_custom_meta_cache: dict[str, tuple[int, dict[str, Any]]] = {}
_img_size_cache: dict[tuple[str, int, int], tuple[int, int]] = {}


def _now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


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


def _load_story_characters(story_id: str | None) -> dict[str, Any]:
    if not story_id:
        return {}
    try:
        sid = validate_story_id(story_id)
        p = resolve_in_root(STORIES_ROOT, f"{sid}/story.json")
        if not p.exists():
            return {}
        data = json.loads(p.read_bytes().decode("utf-8-sig"))
        chars = data.get("characters")
        return chars if isinstance(chars, dict) else {}
    except (SecurityError, json.JSONDecodeError, OSError):
        return {}


def _default_prefs() -> dict[str, Any]:
    return {
        "schemaVersion": 1,
        "updatedAt": _now_iso(),
        "favorites": {
            "global": [],
            "byStory": {},
        },
        "recent": {
            "assets": [],
            "audio": [],
            "characters": [],
        },
    }


def _load_prefs(prefs_path: Path | None = None) -> dict[str, Any]:
    target = prefs_path or USER_PREFS_PATH
    if not target.exists():
        return _default_prefs()
    tkey = str(target.resolve())
    try:
        mtime_ns = target.stat().st_mtime_ns
        cached = _prefs_cache.get(tkey)
        if cached is not None and cached[0] == mtime_ns:
            return json.loads(json.dumps(cached[1], ensure_ascii=False))
        data = json.loads(target.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict):
            return _default_prefs()
        fav = data.setdefault("favorites", {})
        fav.setdefault("global", [])
        fav.setdefault("byStory", {})
        rec = data.setdefault("recent", {})
        rec.setdefault("assets", [])
        rec.setdefault("audio", [])
        rec.setdefault("characters", [])
        _prefs_cache[tkey] = (mtime_ns, data)
        return json.loads(json.dumps(data, ensure_ascii=False))
    except (json.JSONDecodeError, OSError):
        return _default_prefs()


def _save_prefs(data: dict[str, Any], prefs_path: Path | None = None) -> None:
    target = prefs_path or USER_PREFS_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    data["updatedAt"] = _now_iso()
    tmp = target.with_name(target.name + ".tmp")
    raw = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    with open(tmp, "wb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, target)
    try:
        _prefs_cache[str(target.resolve())] = (target.stat().st_mtime_ns, json.loads(raw.decode("utf-8")))
    except OSError:
        _prefs_cache.pop(str(target.resolve()), None)


def get_favorites(story_id: str = "", prefs_path: Path | None = None) -> dict[str, Any]:
    prefs = _load_prefs(prefs_path)
    global_ids: list[str] = list(prefs["favorites"].get("global") or [])
    story_ids: list[str] = []
    if story_id:
        sid = validate_story_id(story_id)
        story_ids = list((prefs["favorites"].get("byStory") or {}).get(sid) or [])
    combined = list(dict.fromkeys(global_ids + story_ids))
    return {
        "storyId": story_id,
        "global": global_ids,
        "story": story_ids,
        "assetIds": combined,
        "count": len(combined),
    }


def add_favorite(asset_id: str, story_id: str = "", prefs_path: Path | None = None) -> dict[str, Any]:
    aid = (asset_id or "").strip()
    if not aid:
        raise ValueError("assetId is required")
    prefs = _load_prefs(prefs_path)
    if story_id:
        sid = validate_story_id(story_id)
        by_story = prefs["favorites"].setdefault("byStory", {})
        lst = list(by_story.get(sid) or [])
        if aid not in lst:
            lst.insert(0, aid)
        by_story[sid] = lst
    else:
        lst = list(prefs["favorites"].get("global") or [])
        if aid not in lst:
            lst.insert(0, aid)
        prefs["favorites"]["global"] = lst
    _save_prefs(prefs, prefs_path)
    return get_favorites(story_id, prefs_path)


def remove_favorite(asset_id: str, story_id: str = "", prefs_path: Path | None = None) -> dict[str, Any]:
    aid = (asset_id or "").strip()
    prefs = _load_prefs(prefs_path)
    if story_id:
        sid = validate_story_id(story_id)
        by_story = prefs["favorites"].setdefault("byStory", {})
        if sid in by_story:
            by_story[sid] = [x for x in by_story[sid] if x != aid]
    else:
        prefs["favorites"]["global"] = [x for x in (prefs["favorites"].get("global") or []) if x != aid]
        # Also remove from any story bucket only if explicitly requested via storyId? Keep global clean:
        by_story = prefs["favorites"].get("byStory") or {}
        for k in list(by_story.keys()):
            by_story[k] = [x for x in by_story[k] if x != aid]
    _save_prefs(prefs, prefs_path)
    return get_favorites(story_id, prefs_path)


def get_recent(prefs_path: Path | None = None) -> dict[str, Any]:
    prefs = _load_prefs(prefs_path)
    rec = prefs.get("recent") or {}
    return {
        "assets": list(rec.get("assets") or []),
        "audio": list(rec.get("audio") or []),
        "characters": list(rec.get("characters") or []),
    }


def record_recent(kind: str, payload: dict[str, Any], prefs_path: Path | None = None) -> dict[str, Any]:
    key_map = {"asset": ("assets", 30, "assetId"), "audio": ("audio", 20, "assetId"), "character": ("characters", 15, "characterId")}
    if kind not in key_map:
        raise ValueError(f"Unsupported recent kind: {kind}")
    bucket, cap, dedupe_field = key_map[kind]
    ident = str(payload.get(dedupe_field) or payload.get("storagePath") or "").strip()
    if not ident:
        raise ValueError(f"Missing identifier ({dedupe_field}) for recent {kind}")
    prefs = _load_prefs(prefs_path)
    lst = [x for x in (prefs["recent"].get(bucket) or []) if str(x.get(dedupe_field) or x.get("storagePath") or "") != ident]
    entry = {**payload, "at": _now_iso()}
    lst.insert(0, entry)
    prefs["recent"][bucket] = lst[:cap]
    _save_prefs(prefs, prefs_path)
    return get_recent(prefs_path)


def get_catalog_path_index() -> dict[str, dict[str, Any]]:
    global _catalog_path_index_cache, _catalog_path_index_mtime_ns
    data = _load_raw_catalog()
    if _catalog_path_index_cache is not None and _catalog_path_index_mtime_ns == _catalog_mtime_ns:
        return _catalog_path_index_cache
    index: dict[str, dict[str, Any]] = {}
    for entry in data.get("assets", []):
        sp = entry.get("storagePath")
        if isinstance(sp, str) and sp:
            index[sp.replace("\\", "/")] = entry
    _catalog_path_index_cache = index
    _catalog_path_index_mtime_ns = _catalog_mtime_ns
    return index


def _annotate_item(item: dict[str, Any], fav_set: set[str], story_chars: dict[str, Any] | None = None) -> dict[str, Any]:
    vs = item.get("verificationStatus") or "metadata_only"
    out = dict(item)
    out["isFavorite"] = item.get("assetId") in fav_set
    out["previewable"] = vs != "metadata_only"
    if item.get("assetType") == "character_stand" and story_chars:
        cid = item.get("characterId")
        if cid and cid in story_chars and isinstance(story_chars[cid].get("stand"), dict):
            stand = story_chars[cid]["stand"]
            out["standSpec"] = {
                "infoFile": stand.get("infoFile", ""),
                "layoutFile": stand.get("layoutFile", ""),
                "partPrefix": stand.get("partPrefix", ""),
                "baseScale": stand.get("baseScale", 0.78),
                "defaultDiff": stand.get("defaultDiff", 1),
                "defaultDress": stand.get("defaultDress", ""),
                "defaultFace": stand.get("defaultFace", "01"),
            }
    return out


def get_asset_by_id(asset_id: str, story_id: str = "", prefs_path: Path | None = None) -> dict[str, Any] | None:
    data = _load_raw_catalog()
    fav_set = set(get_favorites(story_id, prefs_path)["assetIds"])
    story_chars = _load_story_characters(story_id)
    for item in data.get("assets", []):
        if item.get("assetId") == asset_id:
            return _annotate_item(item, fav_set, story_chars)
    return None


def _item_matches_query(item: dict[str, Any], q_low: str) -> bool:
    parts = [
        str(item.get(k) or "")
        for k in ("assetId", "storagePath", "characterId", "characterName", "expression", "costume", "sourceArchive", "format", "assetType")
    ]
    for k in ("characterId", "expression", "costume"):
        val = str(item.get(k) or "")
        if val in SEARCH_ALIASES:
            parts.extend(SEARCH_ALIASES[val])
    hay = " ".join(parts).lower()
    return q_low in hay


def get_categories(story_id: str = "", prefs_path: Path | None = None) -> dict[str, Any]:
    data = _load_raw_catalog()
    all_items: list[dict[str, Any]] = data.get("assets", [])
    counts_by_type = dict(Counter(x.get("assetType") or "unknown" for x in all_items))
    counts_by_status = dict(Counter(x.get("verificationStatus") or "unknown" for x in all_items))
    counts_by_archive = dict(Counter(x.get("sourceArchive") or "unknown" for x in all_items))
    counts_by_format = dict(Counter(x.get("format") or "unknown" for x in all_items))

    # Distinct real expressions & costumes recorded in catalog
    expr_set = {
        x["expression"] for x in all_items
        if x.get("assetType") == "character_stand" and x.get("expression") and x["expression"] != "all_info_txt"
    }
    costume_set = {
        x["costume"] for x in all_items
        if x.get("assetType") == "character_stand" and x.get("costume") and x["costume"] != "all_info_txt"
    }
    custom_info = list_custom_assets()
    fav_info = get_favorites(story_id, prefs_path)
    recent_info = get_recent(prefs_path)

    return {
        "total": len(all_items),
        "countsByType": counts_by_type,
        "countsByStatus": counts_by_status,
        "countsByArchive": counts_by_archive,
        "countsByFormat": counts_by_format,
        "categories": {
            "all": len(all_items),
            "character_stand": counts_by_type.get("character_stand", 0),
            "expression": len(expr_set),
            "costume": len(costume_set),
            "background": counts_by_type.get("background", 0),
            "cg": counts_by_type.get("cg", 0),
            "bgm": counts_by_type.get("bgm", 0),
            "se": counts_by_type.get("se", 0),
            "voice": counts_by_type.get("voice", 0),
            "ui_font": counts_by_type.get("ui_font", 0),
            "custom": custom_info["total"],
            "favorites": fav_info["count"],
            "recent": len(recent_info["assets"]),
        },
        "formats": sorted(counts_by_format.keys()),
        "archives": sorted(counts_by_archive.keys()),
        "characters": list_characters(story_id)["characters"],
    }


def list_characters(story_id: str = "") -> dict[str, Any]:
    data = _load_raw_catalog()
    story_chars = _load_story_characters(story_id)
    cmap: dict[str, dict[str, Any]] = {}
    for x in data.get("assets", []):
        cid = x.get("characterId")
        if not cid:
            continue
        rec = cmap.setdefault(cid, {
            "id": cid,
            "name": x.get("characterName") or cid,
            "standCount": 0,
            "voiceCount": 0,
            "costumes": set(),
            "expressions": set(),
            "verificationStatus": "metadata_only",
            "hasStoryStand": cid in story_chars and isinstance(story_chars[cid].get("stand"), dict),
        })
        if x.get("assetType") == "character_stand":
            rec["standCount"] += 1
            if x.get("costume") and x["costume"] != "all_info_txt":
                rec["costumes"].add(x["costume"])
            if x.get("expression") and x["expression"] != "all_info_txt":
                rec["expressions"].add(x["expression"])
        elif x.get("assetType") == "voice":
            rec["voiceCount"] += 1
        cur_vs = x.get("verificationStatus") or "metadata_only"
        if STATUS_RANK.get(cur_vs, 0) > STATUS_RANK.get(rec["verificationStatus"], 0):
            rec["verificationStatus"] = cur_vs

    out = []
    for rec in cmap.values():
        out.append({
            "id": rec["id"],
            "name": rec["name"],
            "standCount": rec["standCount"],
            "voiceCount": rec["voiceCount"],
            "costumes": sorted(rec["costumes"]),
            "expressions": sorted(rec["expressions"]),
            "verificationStatus": rec["verificationStatus"],
            "hasStoryStand": rec["hasStoryStand"],
        })
    # Sort verified characters first (yoshino, murasame), then by name
    out.sort(key=lambda r: (-STATUS_RANK.get(r["verificationStatus"], 0), r["id"]))
    return {"total": len(out), "characters": out}


def get_character_detail(character_id: str, story_id: str = "", prefs_path: Path | None = None) -> dict[str, Any] | None:
    data = _load_raw_catalog()
    fav_set = set(get_favorites(story_id, prefs_path)["assetIds"])
    story_chars = _load_story_characters(story_id)

    matches = [x for x in data.get("assets", []) if x.get("characterId") == character_id]
    if not matches:
        return None

    cname = matches[0].get("characterName") or character_id
    stands = [_annotate_item(x, fav_set, story_chars) for x in matches if x.get("assetType") == "character_stand"]
    voices = [_annotate_item(x, fav_set, story_chars) for x in matches if x.get("assetType") == "voice"]

    # 4-level hierarchy: character -> costume -> expression -> assets
    costume_map: dict[str, dict[str, list[dict[str, Any]]]] = {}
    base_stand_assets: list[dict[str, Any]] = []
    for st in stands:
        cost = st.get("costume") or ""
        expr = st.get("expression") or ""
        if cost == "all_info_txt" or not cost:
            base_stand_assets.append(st)
            continue
        expr_bucket = costume_map.setdefault(cost, {})
        expr_bucket.setdefault(expr or "default", []).append(st)

    costumes_out = []
    for cost, exprs in costume_map.items():
        expr_list = [
            {"expression": ek, "assets": ea, "verificationStatus": max((a["verificationStatus"] for a in ea), key=lambda s: STATUS_RANK.get(s, 0))}
            for ek, ea in sorted(exprs.items())
        ]
        costumes_out.append({
            "costume": cost,
            "source": "catalog",
            "expressions": expr_list,
        })

    # Attach real runtime stand spec mappings if defined in story.json (never fabricated!)
    story_stand = None
    if character_id in story_chars and isinstance(story_chars[character_id].get("stand"), dict):
        raw_st = story_chars[character_id]["stand"]
        story_stand = {
            "infoFile": raw_st.get("infoFile", ""),
            "layoutFile": raw_st.get("layoutFile", ""),
            "partPrefix": raw_st.get("partPrefix", ""),
            "defaultDress": raw_st.get("defaultDress", ""),
            "defaultFace": raw_st.get("defaultFace", "01"),
            "defaultDiff": raw_st.get("defaultDiff", 1),
            "baseScale": raw_st.get("baseScale", 0.78),
            "dresses": raw_st.get("dresses") if isinstance(raw_st.get("dresses"), dict) else {},
            "expressions": raw_st.get("expressions") if isinstance(raw_st.get("expressions"), dict) else {},
        }

    best_vs = max((x.get("verificationStatus") or "metadata_only" for x in stands), key=lambda s: STATUS_RANK.get(s, 0), default="metadata_only")
    return {
        "characterId": character_id,
        "characterName": cname,
        "verificationStatus": best_vs,
        "baseStandAssets": base_stand_assets,
        "costumes": costumes_out,
        "voices": voices,
        "storyStand": story_stand,
    }


def query_assets(
    asset_type: str | None = None,
    status: str | None = None,
    character: str | None = None,
    fmt: str | None = None,
    archive: str | None = None,
    favorite: str | None = None,
    story_id: str = "",
    q: str | None = None,
    used_in_demo: str | None = None,
    sort: str = "id",
    order: str = "asc",
    page: int = 1,
    page_size: int = 40,
    prefs_path: Path | None = None,
    verified_paths: set[str] | None = None,
    char_spec_map: dict[str, Any] | None = None,
) -> dict[str, Any]:
    data = _load_raw_catalog()
    all_items: list[dict[str, Any]] = data.get("assets", [])
    fav_set = set(get_favorites(story_id, prefs_path)["assetIds"])
    story_chars = _load_story_characters(story_id)

    q_low = (q or "").strip().lower()
    demo_filter: bool | None = None
    if used_in_demo in ("true", "1"):
        demo_filter = True
    elif used_in_demo in ("false", "0"):
        demo_filter = False
    fav_filter: bool | None = None
    if favorite in ("true", "1"):
        fav_filter = True
    elif favorite in ("false", "0"):
        fav_filter = False

    filtered: list[dict[str, Any]] = []
    for item in all_items:
        if asset_type == "expression":
            if not (item.get("assetType") == "character_stand" and item.get("expression") and item["expression"] != "all_info_txt"):
                continue
        elif asset_type == "costume":
            if not (item.get("assetType") == "character_stand" and item.get("costume") and item["costume"] != "all_info_txt"):
                continue
        elif asset_type and item.get("assetType") != asset_type:
            continue
        if status and item.get("verificationStatus") != status:
            continue
        if character and item.get("characterId") != character:
            continue
        if fmt and (item.get("format") or "").lower() != fmt.lower():
            continue
        if archive and item.get("sourceArchive") != archive:
            continue
        if demo_filter is not None and bool(item.get("usedInDemo")) != demo_filter:
            continue
        if fav_filter is not None and (item.get("assetId") in fav_set) != fav_filter:
            continue
        if q_low and not _item_matches_query(item, q_low):
            continue
        ann = _annotate_item(item, fav_set, story_chars)
        sp_norm = str(item.get("storagePath") or "").replace("\\", "/")
        if verified_paths and sp_norm in verified_paths:
            ann["officialVerified"] = True
            ann["previewable"] = True
        if char_spec_map and ann.get("assetType") == "character_stand" and not ann.get("standSpec"):
            cid = str(ann.get("characterId") or "")
            if cid in char_spec_map:
                ann["standSpec"] = char_spec_map[cid]
        filtered.append(ann)

    reverse = order.lower() == "desc"
    if sort == "name":
        filtered.sort(key=lambda x: str(x.get("storagePath") or "").lower(), reverse=reverse)
    elif sort == "character":
        filtered.sort(key=lambda x: (str(x.get("characterName") or x.get("characterId") or "zzz").lower(), str(x.get("assetId") or "")), reverse=reverse)
    elif sort == "type":
        filtered.sort(key=lambda x: (str(x.get("assetType") or ""), str(x.get("assetId") or "")), reverse=reverse)
    elif sort == "status":
        filtered.sort(key=lambda x: (STATUS_RANK.get(x.get("verificationStatus") or "metadata_only", 0), str(x.get("assetId") or "")), reverse=not reverse if order == "asc" else False)
    else:
        filtered.sort(key=lambda x: str(x.get("assetId") or ""), reverse=reverse)

    safe_size = max(1, min(200, int(page_size or 40)))
    total_filtered = len(filtered)
    total_pages = max(1, (total_filtered + safe_size - 1) // safe_size)
    safe_page = max(1, min(total_pages, int(page or 1)))
    start = (safe_page - 1) * safe_size
    page_items = filtered[start:start + safe_size]

    return {
        "schemaVersion": data.get("schemaVersion", 1),
        "total": len(all_items),
        "filtered": total_filtered,
        "page": safe_page,
        "pageSize": safe_size,
        "totalPages": total_pages,
        "sort": sort,
        "order": order,
        "items": page_items,
    }


def get_catalog(
    asset_type: str | None = None,
    status: str | None = None,
    character: str | None = None,
    q: str | None = None,
    used_in_demo: str | None = None,
) -> dict[str, Any]:
    """Backward-compatible Stage 5-1 catalog endpoint."""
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
        if q_low and not _item_matches_query(item, q_low):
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


def get_custom_asset_spec() -> dict[str, Any]:
    """Return the standardized custom asset import specification."""
    return {
        "schemaVersion": 1,
        "categories": {
            k: {
                "id": k,
                **v,
            }
            for k, v in CUSTOM_ASSET_CATEGORIES.items()
        },
        "maxFileBytes": MAX_CUSTOM_FILE_BYTES,
        "maxBatchBytes": MAX_CUSTOM_UPLOAD_BYTES,
        "conflictPolicies": ["rename", "overwrite", "reject"],
        "supportedImageExts": sorted(SUPPORTED_IMG_EXT),
        "supportedAudioExts": sorted(SUPPORTED_AUDIO_EXT),
        "convertibleExts": {".webp": ".png"},
        "rejectedExts": {".mp3": CONVERT_NEEDED_EXT[".mp3"]},
    }


def _normalize_category(raw_cat: str | None, allow_auto: bool = False) -> str:
    val = str(raw_cat or "").strip().lower()
    if not val:
        return "auto" if allow_auto else ""
    if allow_auto and val == "auto":
        return "auto"
    return CATEGORY_ALIASES.get(val, "")


def _sanitize_custom_filename(raw_name: str) -> str:
    name = str(raw_name or "").strip().replace("\\", "/")
    if "/" in name:
        name = name.split("/")[-1]
    name = re.sub(r"[\x00-\x1f\x7f]", "", name)
    name = re.sub(r'[<>:"/\\|?*]', "_", name).strip().strip(".")
    if not name or name in (".", ".."):
        raise ValueError(f"无效的文件名: {raw_name!r}")
    stem = Path(name).stem.upper()
    if stem in _WIN_RESERVED_NAMES:
        raise ValueError(f"保留设备名不可用作文件名: {raw_name!r}")
    if len(name) > 120:
        ext = Path(name).suffix[:16]
        name = Path(name).stem[: 120 - len(ext)] + ext
    return name


def _validate_file_magic(raw: bytes, ext: str) -> tuple[bool, str]:
    ext_l = ext.lower()
    if len(raw) < 12:
        return False, f"文件内容过小，无法校验格式 ({ext_l})"
    if ext_l == ".png":
        return (raw.startswith(b"\x89PNG\r\n\x1a\n"), "PNG 文件头校验失败（非有效 PNG）")
    if ext_l in (".jpg", ".jpeg"):
        return (raw.startswith(b"\xff\xd8\xff"), "JPEG 文件头校验失败（非有效 JPEG）")
    if ext_l == ".webp":
        return (raw[:4] == b"RIFF" and raw[8:12] == b"WEBP", "WebP 文件头校验失败")
    if ext_l in (".ogg", ".opus"):
        return (raw[:4] == b"OggS", "Ogg/Opus 文件头校验失败（需为 Ogg 容器）")
    if ext_l == ".wav":
        return (raw[:4] == b"RIFF" and raw[8:12] == b"WAVE", "WAV 文件头校验失败（需为 RIFF/WAVE）")
    return False, f"不支持的扩展名: {ext_l}"


def _load_custom_meta(meta_path: Path | None = None) -> dict[str, Any]:
    target = meta_path or CUSTOM_META_PATH
    if not target.exists():
        return {"schemaVersion": 1, "items": {}, "characters": {}}
    tkey = str(target.resolve())
    try:
        mtime_ns = target.stat().st_mtime_ns
        cached = _custom_meta_cache.get(tkey)
        if cached is not None and cached[0] == mtime_ns:
            return json.loads(json.dumps(cached[1], ensure_ascii=False))
        data = json.loads(target.read_text(encoding="utf-8-sig"))
        if isinstance(data, dict):
            if not isinstance(data.get("items"), dict):
                data["items"] = {}
            if not isinstance(data.get("characters"), dict):
                data["characters"] = {}
            _custom_meta_cache[tkey] = (mtime_ns, data)
            return json.loads(json.dumps(data, ensure_ascii=False))
    except (OSError, json.JSONDecodeError):
        pass
    return {"schemaVersion": 1, "items": {}, "characters": {}}


def _sanitize_char_id(raw: str) -> str:
    s = str(raw or "").strip()
    if not s:
        return ""
    cleaned = re.sub(r"[^a-zA-Z0-9_-]", "_", s).strip("_-")
    if cleaned:
        return cleaned[:48]
    return "char_" + hashlib.sha1(s.encode("utf-8")).hexdigest()[:6]


def _normalize_custom_char_entry(cid: str, raw: dict[str, Any], root: Path) -> dict[str, Any]:
    pos = str(raw.get("defaultPos") or "center").strip().lower()
    if pos not in ("left", "center", "right"):
        pos = "center"
    try:
        scale = float(raw.get("defaultScale", 1.0))
    except (TypeError, ValueError):
        scale = 1.0
    try:
        z_val = int(raw.get("defaultZ", 20))
    except (TypeError, ValueError):
        z_val = 20
    offset_y_raw = raw.get("offsetY")
    offset_y: int | None = None
    if offset_y_raw is not None and str(offset_y_raw).strip() != "":
        try:
            offset_y = int(offset_y_raw)
        except (TypeError, ValueError):
            offset_y = None

    default_dress = str(raw.get("defaultDress") or "default").strip() or "default"
    default_expr = str(raw.get("defaultExpression") or "normal").strip() or "normal"
    image = str(raw.get("image") or "").strip().replace("\\", "/")
    if image:
        resolve_in_root(root, image)

    dresses_clean: dict[str, dict[str, str]] = {}
    raw_dresses = raw.get("dresses")
    if isinstance(raw_dresses, dict):
        for dkey, expr_map in raw_dresses.items():
            dk = str(dkey or "").strip()
            if not dk:
                continue
            if isinstance(expr_map, dict):
                emap_clean: dict[str, str] = {}
                for ekey, path_val in expr_map.items():
                    ek = str(ekey or "").strip()
                    pv = str(path_val or "").strip().replace("\\", "/")
                    if not ek:
                        continue
                    if pv:
                        resolve_in_root(root, pv)
                    emap_clean[ek] = pv
                dresses_clean[dk] = emap_clean
            elif isinstance(expr_map, str):
                pv = expr_map.strip().replace("\\", "/")
                if pv:
                    resolve_in_root(root, pv)
                dresses_clean[dk] = {"normal": pv}

    if not image:
        cand = (dresses_clean.get(default_dress) or {}).get(default_expr) or ""
        if not cand:
            for emap in dresses_clean.values():
                for pv in emap.values():
                    if pv:
                        cand = pv
                        break
                if cand:
                    break
        image = cand

    if image and not dresses_clean:
        dresses_clean = {default_dress: {default_expr: image}}

    entry: dict[str, Any] = {
        "id": cid,
        "name": str(raw.get("name") or cid).strip() or cid,
        "source": "custom",
        "defaultPos": pos,
        "defaultScale": scale,
        "defaultZ": z_val,
        "defaultDress": default_dress,
        "defaultExpression": default_expr,
        "image": image,
        "dresses": dresses_clean,
    }
    if offset_y is not None:
        entry["offsetY"] = offset_y
    return entry


def list_custom_characters(
    custom_root: Path | None = None,
    meta_path: Path | None = None,
) -> dict[str, Any]:
    """List registered custom characters, auto-synthesizing entries for any unlinked images in assets/custom/characters/."""
    root = custom_root or CUSTOM_ASSETS_ROOT
    meta = _load_custom_meta(meta_path)
    meta_items: dict[str, Any] = meta.get("items") or {}
    saved_chars: dict[str, Any] = meta.get("characters") or {}

    chars_map: dict[str, dict[str, Any]] = {}
    referenced_paths: set[str] = set()
    for raw_cid, raw_ch in saved_chars.items():
        if not isinstance(raw_ch, dict):
            continue
        cid = _sanitize_char_id(str(raw_ch.get("id") or raw_cid))
        if not cid:
            continue
        try:
            norm_ch = _normalize_custom_char_entry(cid, raw_ch, root)
        except SecurityError:
            continue
        chars_map[cid] = norm_ch
        if norm_ch.get("image"):
            referenced_paths.add(norm_ch["image"].lower())
        for emap in norm_ch.get("dresses", {}).values():
            for pv in emap.values():
                if pv:
                    referenced_paths.add(pv.lower())

    chars_dir = root / "characters"
    if chars_dir.exists():
        for p in sorted(chars_dir.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in SUPPORTED_IMG_EXT:
                continue
            rel = p.relative_to(root).as_posix()
            if rel.lower() in referenced_paths:
                continue
            cid = _sanitize_char_id(p.stem)
            if not cid or cid in chars_map:
                continue
            m = meta_items.get(rel) if isinstance(meta_items.get(rel), dict) else {}
            disp = str(m.get("displayName") or p.stem).strip() or p.stem
            chars_map[cid] = {
                "id": cid,
                "name": disp,
                "source": "custom",
                "defaultPos": "center",
                "defaultScale": 1.0,
                "defaultZ": 20,
                "defaultDress": "default",
                "defaultExpression": "normal",
                "image": rel,
                "dresses": {"default": {"normal": rel}},
            }

    out = [chars_map[k] for k in sorted(chars_map.keys())]
    return {"ok": True, "total": len(out), "characters": out}


def upsert_custom_character(
    payload: dict[str, Any],
    custom_root: Path | None = None,
    meta_path: Path | None = None,
) -> dict[str, Any]:
    """Create or update a custom character definition (with costumes/expression splits)."""
    if not isinstance(payload, dict):
        raise ValueError("Character payload must be an object")
    root = custom_root or CUSTOM_ASSETS_ROOT
    cid = _sanitize_char_id(str(payload.get("id") or payload.get("charId") or ""))
    if not cid:
        raise ValueError("缺少有效的角色 ID")
    meta = _load_custom_meta(meta_path)
    existing = meta.setdefault("characters", {}).get(cid)
    merged = {**(existing if isinstance(existing, dict) else {}), **payload, "id": cid}
    if "dresses" in payload and isinstance(payload["dresses"], dict):
        merged["dresses"] = payload["dresses"]
    entry = _normalize_custom_char_entry(cid, merged, root)
    meta["characters"][cid] = entry
    _save_custom_meta(meta, meta_path)
    return {
        "ok": True,
        "character": entry,
        "characters": list_custom_characters(custom_root=root, meta_path=meta_path)["characters"],
    }


def delete_custom_character(
    char_id: str,
    custom_root: Path | None = None,
    meta_path: Path | None = None,
) -> dict[str, Any]:
    root = custom_root or CUSTOM_ASSETS_ROOT
    cid = _sanitize_char_id(char_id)
    meta = _load_custom_meta(meta_path)
    chars = meta.setdefault("characters", {})
    if cid in chars:
        del chars[cid]
        _save_custom_meta(meta, meta_path)
    return {
        "ok": True,
        "deleted": cid,
        "characters": list_custom_characters(custom_root=root, meta_path=meta_path)["characters"],
    }


def _save_custom_meta(data: dict[str, Any], meta_path: Path | None = None) -> None:
    target = meta_path or CUSTOM_META_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(target.name + ".tmp")
    raw = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    with open(tmp, "wb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, target)
    try:
        _custom_meta_cache[str(target.resolve())] = (target.stat().st_mtime_ns, json.loads(raw.decode("utf-8")))
    except OSError:
        _custom_meta_cache.pop(str(target.resolve()), None)


def _decode_upload_bytes(item: dict[str, Any]) -> bytes:
    if isinstance(item.get("contentBytes"), (bytes, bytearray)):
        return bytes(item["contentBytes"])
    b64 = item.get("contentBase64")
    if not isinstance(b64, str) or not b64.strip():
        raise ValueError("缺少文件内容 (contentBase64)")
    s = b64.strip()
    if s.startswith("data:") and "," in s:
        s = s.split(",", 1)[1]
    try:
        return base64.b64decode(s, validate=True)
    except Exception as exc:
        raise ValueError(f"Base64 解码失败: {exc}") from exc


def import_custom_assets(
    category: str,
    files: list[dict[str, Any]],
    conflict_policy: str = "rename",
    auto_convert: bool = False,
    custom_root: Path | None = None,
    meta_path: Path | None = None,
) -> dict[str, Any]:
    """Validate and atomically import custom user assets into SenrenBankaCustomMod/assets/custom/<category>/."""
    root = custom_root or CUSTOM_ASSETS_ROOT
    policy = str(conflict_policy or "rename").strip().lower()
    if policy not in ("rename", "overwrite", "reject"):
        raise ValueError(f"不支持的冲突策略: {conflict_policy}")
    default_cat = _normalize_category(category, allow_auto=True)
    if not default_cat:
        raise ValueError(f"不支持的素材分类: {category}")
    if not isinstance(files, list) or len(files) == 0:
        raise ValueError("请提供至少一个待导入文件")

    meta = _load_custom_meta(meta_path)
    meta_items: dict[str, Any] = meta.setdefault("items", {})
    imported: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []

    for fitem in files:
        raw_name = str(fitem.get("filename") or fitem.get("name") or "") if isinstance(fitem, dict) else ""
        try:
            if not isinstance(fitem, dict):
                raise ValueError("文件条目必须是对象")
            safe_name = _sanitize_custom_filename(raw_name)
            ext = Path(safe_name).suffix.lower()
            raw = _decode_upload_bytes(fitem)
            if len(raw) > MAX_CUSTOM_FILE_BYTES:
                raise ValueError(f"文件超过单文件大小上限 ({MAX_CUSTOM_FILE_BYTES // (1024 * 1024)} MB)")

            converted_from = ""
            if ext == ".webp":
                if not auto_convert:
                    raise ValueError(CONVERT_NEEDED_EXT[".webp"])
                ok_m, m_err = _validate_file_magic(raw, ".webp")
                if not ok_m:
                    raise ValueError(m_err)
                with Image.open(io.BytesIO(raw)) as img:
                    out_img = img.convert("RGBA") if img.mode in ("RGBA", "LA", "P") else img.convert("RGB")
                    buf = io.BytesIO()
                    out_img.save(buf, format="PNG", compress_level=3)
                    raw = buf.getvalue()
                converted_from = ".webp"
                safe_name = Path(safe_name).stem + ".png"
                ext = ".png"
            elif ext in CONVERT_NEEDED_EXT:
                raise ValueError(CONVERT_NEEDED_EXT[ext])
            elif ext not in SUPPORTED_IMG_EXT and ext not in SUPPORTED_AUDIO_EXT:
                raise ValueError(f"不支持的文件格式: {ext or '无扩展名'}")
            else:
                ok_m, m_err = _validate_file_magic(raw, ext)
                if not ok_m:
                    raise ValueError(m_err)

            file_kind = "image" if ext in SUPPORTED_IMG_EXT else "audio"
            item_cat_raw = fitem.get("category")
            item_cat = _normalize_category(str(item_cat_raw), allow_auto=True) if item_cat_raw else default_cat
            if not item_cat:
                raise ValueError(f"不支持的素材分类: {item_cat_raw}")
            if item_cat == "auto":
                item_cat = "backgrounds" if file_kind == "image" else "bgm"

            cat_spec = CUSTOM_ASSET_CATEGORIES[item_cat]
            if cat_spec["kind"] != file_kind:
                raise ValueError(f"分类「{cat_spec['label']}」仅接受 {cat_spec['kind']}，但文件为 {file_kind} ({ext})")

            item_overwrite = bool(fitem.get("overwrite"))
            eff_policy = "overwrite" if item_overwrite else policy

            cat_dir = resolve_in_root(root, item_cat)
            cat_dir.mkdir(parents=True, exist_ok=True)
            rel_candidate = f"{item_cat}/{safe_name}"
            target = resolve_in_root(root, rel_candidate)

            if target.exists():
                if eff_policy == "reject":
                    errors.append({
                        "filename": raw_name,
                        "code": "CONFLICT_EXISTS",
                        "error": f"目标文件已存在: {rel_candidate}",
                    })
                    continue
                if eff_policy == "rename":
                    stem = Path(safe_name).stem
                    suffix = Path(safe_name).suffix
                    counter = 1
                    while True:
                        cand_name = f"{stem}_{counter}{suffix}"
                        rel_candidate = f"{item_cat}/{cand_name}"
                        target = resolve_in_root(root, rel_candidate)
                        if not target.exists():
                            safe_name = cand_name
                            break
                        counter += 1

            tmp = target.with_name(target.name + ".tmp")
            with open(tmp, "wb") as fp:
                fp.write(raw)
                fp.flush()
                os.fsync(fp.fileno())
            os.replace(tmp, target)

            width = 0
            height = 0
            if file_kind == "image":
                try:
                    with Image.open(io.BytesIO(raw)) as img:
                        width, height = img.size
                except Exception:
                    pass

            tags_raw = fitem.get("tags")
            tags = [str(t).strip() for t in tags_raw if str(t).strip()] if isinstance(tags_raw, list) else []
            display_name = str(fitem.get("displayName") or Path(safe_name).stem).strip() or Path(safe_name).stem
            imported_at = _now_iso()
            meta_items[rel_candidate] = {
                "category": item_cat,
                "displayName": display_name,
                "tags": tags,
                "importedAt": imported_at,
                "width": width,
                "height": height,
                **({"convertedFrom": converted_from} if converted_from else {}),
            }

            reg_char = None
            char_extra: dict[str, Any] = {}
            if item_cat == "characters":
                cid = _sanitize_char_id(str(fitem.get("charId") or Path(safe_name).stem))
                cname = str(fitem.get("charName") or display_name or cid).strip() or cid
                dress_k = str(fitem.get("dress") or "default").strip() or "default"
                expr_k = str(fitem.get("expression") or "normal").strip() or "normal"
                chars_bucket = meta.setdefault("characters", {})
                prev_ch = dict(chars_bucket.get(cid)) if isinstance(chars_bucket.get(cid), dict) else {}
                dresses_dict = dict(prev_ch.get("dresses") or {}) if isinstance(prev_ch.get("dresses"), dict) else {}
                expr_dict = dict(dresses_dict.get(dress_k) or {}) if isinstance(dresses_dict.get(dress_k), dict) else {}
                expr_dict[expr_k] = rel_candidate
                dresses_dict[dress_k] = expr_dict
                prev_ch.update({
                    "id": cid,
                    "name": prev_ch.get("name") or cname,
                    "source": "custom",
                    "defaultPos": prev_ch.get("defaultPos") or "center",
                    "defaultScale": prev_ch.get("defaultScale", 1.0),
                    "defaultZ": prev_ch.get("defaultZ", 20),
                    "defaultDress": prev_ch.get("defaultDress") or dress_k,
                    "defaultExpression": prev_ch.get("defaultExpression") or expr_k,
                    "image": prev_ch.get("image") or rel_candidate,
                    "dresses": dresses_dict,
                })
                chars_bucket[cid] = prev_ch
                reg_char = prev_ch
                char_extra = {
                    "characterId": cid,
                    "dress": dress_k,
                    "expression": expr_k,
                    "registeredCharacter": reg_char,
                }

            imported.append({
                "assetId": f"custom:{rel_candidate}",
                "assetType": "custom",
                "relPath": rel_candidate,
                "storagePath": rel_candidate,
                "source": "custom",
                "category": item_cat,
                "displayName": display_name,
                "tags": tags,
                "sizeBytes": len(raw),
                "ext": ext,
                "format": ext.lstrip("."),
                "kind": file_kind,
                "width": width,
                "height": height,
                "importedAt": imported_at,
                "supported": True,
                "previewable": True,
                **({"convertedFrom": converted_from} if converted_from else {}),
                **char_extra,
            })
        except SecurityError as exc:
            errors.append({"filename": raw_name, "code": "SECURITY_ERROR", "error": str(exc)})
        except ValueError as exc:
            errors.append({"filename": raw_name, "code": "VALIDATION_ERROR", "error": str(exc)})
        except Exception as exc:
            errors.append({"filename": raw_name, "code": "IMPORT_ERROR", "error": str(exc)})

    if imported:
        _save_custom_meta(meta, meta_path)

    total_after = list_custom_assets(custom_root=root, meta_path=meta_path)["total"]
    return {
        "ok": len(imported) > 0 and len(errors) == 0,
        "partial": len(imported) > 0 and len(errors) > 0,
        "imported": imported,
        "skipped": skipped,
        "errors": errors,
        "totalCustom": total_after,
    }


def list_custom_assets(
    category: str | None = None,
    kind: str | None = None,
    q: str | None = None,
    custom_root: Path | None = None,
    meta_path: Path | None = None,
) -> dict[str, Any]:
    root = custom_root or CUSTOM_ASSETS_ROOT
    if not root.exists():
        return {"rootExists": False, "total": 0, "filtered": 0, "countsByCategory": {}, "items": []}
    meta_items = _load_custom_meta(meta_path).get("items") or {}
    cat_filter = _normalize_category(category, allow_auto=False) if category else ""
    kind_filter = str(kind or "").strip().lower()
    q_low = str(q or "").strip().lower()

    all_items: list[dict[str, Any]] = []
    counts_by_cat: Counter[str] = Counter()
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        if p.name.lower() == "readme.md" or p.name.lower() == ".gitkeep":
            continue
        rel = p.relative_to(root).as_posix()
        ext = p.suffix.lower()
        if ext in SUPPORTED_IMG_EXT:
            fkind, ok, note = "image", True, "原生支持"
        elif ext in SUPPORTED_AUDIO_EXT:
            fkind, ok, note = "audio", True, "原生支持"
        elif ext in CONVERT_NEEDED_EXT:
            fkind, ok, note = "unsupported", False, CONVERT_NEEDED_EXT[ext]
        else:
            fkind, ok, note = "other", False, f"未验证格式 ({ext or 'none'})"

        m = meta_items.get(rel) if isinstance(meta_items.get(rel), dict) else {}
        top_dir = rel.split("/")[0].lower() if "/" in rel else ""
        inferred_cat = top_dir if top_dir in CUSTOM_ASSET_CATEGORIES else ("backgrounds" if fkind == "image" else "bgm" if fkind == "audio" else "other")
        eff_cat = str(m.get("category") or inferred_cat)
        counts_by_cat[eff_cat] += 1

        st_file = p.stat()
        width = int(m.get("width") or 0)
        height = int(m.get("height") or 0)
        if fkind == "image" and (width == 0 or height == 0):
            skey = (rel, st_file.st_mtime_ns, st_file.st_size)
            cached_sz = _img_size_cache.get(skey)
            if cached_sz is not None:
                width, height = cached_sz
            else:
                try:
                    with Image.open(p) as img:
                        width, height = img.size
                    _img_size_cache[skey] = (width, height)
                except Exception:
                    pass

        all_items.append({
            "assetId": f"custom:{rel}",
            "assetType": "custom",
            "relPath": rel,
            "storagePath": rel,
            "source": "custom",
            "category": eff_cat,
            "displayName": str(m.get("displayName") or p.stem),
            "tags": list(m.get("tags") or []),
            "importedAt": str(m.get("importedAt") or ""),
            "width": width,
            "height": height,
            "sizeBytes": st_file.st_size,
            "ext": ext,
            "format": ext.lstrip("."),
            "kind": fkind,
            "supported": ok,
            "previewable": ok,
            "note": note,
        })

    all_items.sort(key=lambda x: str(x.get("relPath") or "").lower())
    filtered: list[dict[str, Any]] = []
    for it in all_items:
        if cat_filter and it["category"] != cat_filter:
            continue
        if kind_filter and it["kind"] != kind_filter:
            continue
        if q_low:
            hay = " ".join([it["relPath"], it["displayName"], it["category"], " ".join(it["tags"])]).lower()
            if q_low not in hay:
                continue
        filtered.append(it)

    return {
        "rootExists": True,
        "total": len(all_items),
        "filtered": len(filtered),
        "countsByCategory": dict(counts_by_cat),
        "characters": list_custom_characters(custom_root=root, meta_path=meta_path)["characters"],
        "items": filtered,
    }


def update_custom_asset_meta(
    rel_path: str,
    display_name: str | None = None,
    tags: list[str] | None = None,
    custom_root: Path | None = None,
    meta_path: Path | None = None,
) -> dict[str, Any]:
    root = custom_root or CUSTOM_ASSETS_ROOT
    target = resolve_in_root(root, rel_path)
    if not target.exists() or not target.is_file():
        raise FileNotFoundError(f"Custom asset not found: {rel_path}")
    norm_rel = target.relative_to(root.resolve()).as_posix()
    meta = _load_custom_meta(meta_path)
    entry = dict((meta.get("items") or {}).get(norm_rel) or {})
    if display_name is not None:
        entry["displayName"] = str(display_name).strip() or target.stem
    if tags is not None:
        entry["tags"] = [str(t).strip() for t in tags if str(t).strip()]
    meta.setdefault("items", {})[norm_rel] = entry
    _save_custom_meta(meta, meta_path)
    return {"ok": True, "relPath": norm_rel, "meta": entry}


def delete_custom_asset(
    rel_path: str,
    custom_root: Path | None = None,
    meta_path: Path | None = None,
) -> dict[str, Any]:
    root = custom_root or CUSTOM_ASSETS_ROOT
    target = resolve_in_root(root, rel_path)
    if target.name.lower() in ("readme.md", ".gitkeep"):
        raise SecurityError("禁止删除保留说明文件")
    if not target.exists() or not target.is_file():
        raise FileNotFoundError(f"Custom asset not found: {rel_path}")
    norm_rel = target.relative_to(root.resolve()).as_posix()
    target.unlink()
    meta = _load_custom_meta(meta_path)
    dirty_meta = False
    if norm_rel in (meta.get("items") or {}):
        del meta["items"][norm_rel]
        dirty_meta = True
    for ch in (meta.get("characters") or {}).values():
        if not isinstance(ch, dict):
            continue
        if ch.get("image") == norm_rel:
            ch["image"] = ""
            dirty_meta = True
        dresses = ch.get("dresses")
        if isinstance(dresses, dict):
            for dk in list(dresses.keys()):
                emap = dresses[dk]
                if isinstance(emap, dict):
                    for ek in list(emap.keys()):
                        if emap[ek] == norm_rel:
                            del emap[ek]
                            dirty_meta = True
                    if not ch.get("image"):
                        for pv in emap.values():
                            if pv:
                                ch["image"] = pv
                                break
    if dirty_meta:
        _save_custom_meta(meta, meta_path)
    return {"ok": True, "deleted": norm_rel, "totalCustom": list_custom_assets(custom_root=root, meta_path=meta_path)["total"]}


def resolve_custom_asset_file(rel_path: str) -> Path:
    target = resolve_in_root(CUSTOM_ASSETS_ROOT, rel_path)
    if not target.exists() or not target.is_file():
        raise FileNotFoundError(f"Custom asset not found: {rel_path}")
    return target
