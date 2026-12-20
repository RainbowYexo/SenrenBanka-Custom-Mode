"""Read-only original asset catalog query, 4-level character index, user prefs, and custom asset scanner."""
from __future__ import annotations

import json
import os
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import (
    CATALOG_PATH,
    CUSTOM_ASSETS_ROOT,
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
    try:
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
        return data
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
    data = _load_raw_catalog()
    index: dict[str, dict[str, Any]] = {}
    for entry in data.get("assets", []):
        sp = entry.get("storagePath")
        if isinstance(sp, str) and sp:
            index[sp.replace("\\", "/")] = entry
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
        filtered.append(_annotate_item(item, fav_set, story_chars))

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
            "assetId": f"custom:{rel}",
            "assetType": "custom",
            "relPath": rel,
            "storagePath": rel,
            "source": "custom",
            "sizeBytes": p.stat().st_size,
            "ext": ext,
            "format": ext.lstrip("."),
            "kind": kind,
            "supported": ok,
            "previewable": ok,
            "note": note,
        })
    return {"rootExists": True, "total": len(items), "items": items}


def resolve_custom_asset_file(rel_path: str) -> Path:
    target = resolve_in_root(CUSTOM_ASSETS_ROOT, rel_path)
    if not target.exists() or not target.is_file():
        raise FileNotFoundError(f"Custom asset not found: {rel_path}")
    return target
