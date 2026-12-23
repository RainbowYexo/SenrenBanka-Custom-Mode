#!/usr/bin/env python3
"""SenrenBanka Story Editor local HTTP server (Stage 5-1).

Strictly listens on 127.0.0.1 and serves only allowlisted project directories.
Zero third-party dependencies (Python 3.12 standard library only).
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

# Support running directly via `python editor/server/server.py`
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from editor.server import EDITOR_VERSION
from editor.server.asset_api import (
    add_favorite,
    delete_custom_asset,
    delete_custom_character,
    get_asset_by_id,
    get_catalog,
    get_catalog_path_index,
    get_categories,
    get_character_detail,
    get_custom_asset_spec,
    get_favorites,
    get_recent,
    import_custom_assets,
    list_characters,
    list_custom_assets,
    list_custom_characters,
    query_assets,
    record_recent,
    remove_favorite,
    resolve_custom_asset_file,
    update_custom_asset_meta,
    upsert_custom_character,
)
from editor.server.official_assets import (
    get_mod_status,
    get_official_char_spec_map,
    get_official_character_detail,
    get_verified_path_set,
    list_official_characters,
    load_official_cache,
    query_official_assets,
    set_mod_enabled,
    sync_official_assets,
    verify_official_game_installation,
)
from editor.server.preview_bridge import (
    PreviewBlockedError,
    cleanup_ipc_dir,
    cleanup_stale_ipc_dirs,
    ensure_bridge_running,
    ensure_ipc_dir,
    get_boot_state,
    get_bridge_status,
    get_frame_bytes,
    request_audio_preview,
    request_image_preview,
    request_scan_official_assets,
    request_stage_preview,
    request_thumbnails_batch,
    shutdown_bridge,
    start_background_prewarm,
    stop_background_prewarm,
)
from editor.server.steam_test_runner import get_last_report, run_steam_live_test
from editor.server.config import (
    CATALOG_PATH,
    CUSTOM_ASSETS_ROOT,
    DEFAULT_HOST,
    DEFAULT_PORT,
    FRONTEND_ROOT,
    MAX_BODY_BYTES,
    MAX_CUSTOM_UPLOAD_BYTES,
    PREVIEW_IPC_DIR,
    PROJECT_ROOT,
    STORIES_ROOT,
    SecurityError,
    get_steam_game_dir,
    is_loopback_host,
    resolve_in_root,
)
from editor.server.story_api import (
    create_story,
    delete_story,
    duplicate_story,
    list_stories,
    load_story,
    save_editor_meta,
    save_story,
)
from editor.server.validator import validate_story

MIME_OVERRIDES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".mjs": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".ogg": "audio/ogg",
    ".opus": "audio/opus",
    ".wav": "audio/wav",
}


class EditorHTTPHandler(BaseHTTPRequestHandler):
    server_version = f"SenrenStoryEditor/{EDITOR_VERSION}"

    def log_message(self, fmt: str, *args: Any) -> None:
        # Concise request logging
        sys.stdout.write(f"[HTTP] {self.address_string()} - {fmt % args}\n")
        sys.stdout.flush()

    def _send_json(self, status: int, payload: Any) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _read_json_body(self, max_bytes: int = MAX_BODY_BYTES) -> Any:
        length_str = self.headers.get("Content-Length", "0")
        try:
            length = int(length_str)
        except ValueError:
            raise ValueError("Invalid Content-Length header")
        if length < 0 or length > max_bytes:
            raise ValueError(f"Request body too large or invalid: {length}")
        if length == 0:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8-sig"))

    def _read_raw_body(self, max_bytes: int = MAX_CUSTOM_UPLOAD_BYTES) -> bytes:
        length_str = self.headers.get("Content-Length", "0")
        try:
            length = int(length_str)
        except ValueError:
            raise ValueError("Invalid Content-Length header")
        if length <= 0 or length > max_bytes:
            raise ValueError(f"Upload body too large or empty: {length}")
        return self.rfile.read(length)

    def _serve_static(self, req_path: str) -> None:
        rel = "index.html" if req_path in ("/", "") else req_path.lstrip("/")
        try:
            target = resolve_in_root(FRONTEND_ROOT, rel)
        except SecurityError as exc:
            self._send_json(HTTPStatus.FORBIDDEN, {"error": str(exc)})
            return
        if not target.exists() or not target.is_file():
            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Static file not found: {rel}"})
            return
        raw = target.read_bytes()
        ctype = MIME_OVERRIDES.get(target.suffix.lower()) or mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        qs = parse_qs(parsed.query)

        try:
            if path == "/api/health":
                game_dir = get_steam_game_dir()
                self._send_json(HTTPStatus.OK, {
                    "ok": True,
                    "service": "SenrenBanka Story Editor",
                    "version": EDITOR_VERSION,
                    "host": DEFAULT_HOST,
                    "workspaceRoot": str(PROJECT_ROOT),
                    "steamGameDir": str(game_dir) if game_dir else "",
                    "ipcDir": str(PREVIEW_IPC_DIR),
                    "allowlisted": {
                        "stories": str(STORIES_ROOT),
                        "catalog": str(CATALOG_PATH),
                        "customAssets": str(CUSTOM_ASSETS_ROOT),
                    },
                })
                return

            if path == "/api/stories":
                self._send_json(HTTPStatus.OK, {"stories": list_stories()})
                return

            if path.startswith("/api/stories/"):
                rest = path[len("/api/stories/"):]
                if ".." in rest or "/" in rest or not rest:
                    raise SecurityError("Invalid or unsafe story route")
                self._send_json(HTTPStatus.OK, load_story(rest))
                return

            if path == "/api/assets/catalog":
                res = get_catalog(
                    asset_type=qs.get("type", [None])[0],
                    status=qs.get("status", [None])[0],
                    character=qs.get("character", [None])[0],
                    q=qs.get("q", [None])[0],
                    used_in_demo=qs.get("usedInDemo", [None])[0],
                )
                self._send_json(HTTPStatus.OK, res)
                return

            if path == "/api/assets/categories":
                story_id = qs.get("storyId", [""])[0]
                self._send_json(HTTPStatus.OK, get_categories(story_id=story_id))
                return

            if path == "/api/assets/characters":
                story_id = qs.get("storyId", [""])[0]
                self._send_json(HTTPStatus.OK, list_characters(story_id=story_id))
                return

            if path.startswith("/api/assets/characters/"):
                cid = path[len("/api/assets/characters/"):]
                if ".." in cid or "/" in cid or not cid:
                    raise SecurityError("Invalid characterId")
                story_id = qs.get("storyId", [""])[0]
                detail = get_character_detail(cid, story_id=story_id)
                if detail is None:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Character not found: {cid}"})
                else:
                    self._send_json(HTTPStatus.OK, detail)
                return

            if path == "/api/assets/favorites":
                story_id = qs.get("storyId", [""])[0]
                self._send_json(HTTPStatus.OK, get_favorites(story_id=story_id))
                return

            if path == "/api/assets/recent":
                self._send_json(HTTPStatus.OK, get_recent())
                return

            if path == "/api/assets/preview/status":
                self._send_json(HTTPStatus.OK, get_bridge_status())
                return

            if path == "/api/mod/status":
                self._send_json(HTTPStatus.OK, get_mod_status())
                return

            if path == "/api/official/status":
                install = verify_official_game_installation()
                cache = load_official_cache()
                boot = get_boot_state()
                self._send_json(HTTPStatus.OK, {
                    "install": install,
                    "bridge": boot,
                    "mod": get_mod_status(),
                    "synced": bool(cache),
                    "syncedAt": cache.get("syncedAt", "") if cache else "",
                    "verifiedPathCount": cache.get("verifiedPathCount", 0) if cache else 0,
                    "characterCount": cache.get("characterCount", 0) if cache else 0,
                })
                return

            if path == "/api/official/assets":
                res = query_official_assets(
                    asset_type=qs.get("type", [None])[0],
                    character=qs.get("character", [None])[0],
                    favorite=qs.get("favorite", [None])[0],
                    story_id=qs.get("storyId", [""])[0],
                    q=qs.get("q", [None])[0],
                    page=int(qs.get("page", ["1"])[0] or 1),
                    page_size=int(qs.get("pageSize", ["40"])[0] or 40),
                )
                self._send_json(HTTPStatus.OK, res)
                return

            if path == "/api/official/characters":
                self._send_json(HTTPStatus.OK, list_official_characters())
                return

            if path.startswith("/api/official/characters/"):
                cid = path[len("/api/official/characters/"):]
                if ".." in cid or "/" in cid or not cid:
                    raise SecurityError("Invalid characterId")
                detail = get_official_character_detail(cid)
                if detail is None:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Official character not found: {cid}"})
                else:
                    self._send_json(HTTPStatus.OK, detail)
                return

            if path == "/api/preview/steam/last-report":
                self._send_json(HTTPStatus.OK, {"report": get_last_report()})
                return

            if path.startswith("/api/assets/preview/frame/"):
                token = path[len("/api/assets/preview/frame/"):]
                frame = get_frame_bytes(token)
                if frame is None:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "Preview frame expired or not found"})
                    return
                raw, ctype = frame
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Cache-Control", "private, max-age=3600")
                self.end_headers()
                self.wfile.write(raw)
                return

            if path == "/api/assets/custom/spec":
                self._send_json(HTTPStatus.OK, get_custom_asset_spec())
                return

            if path == "/api/assets/custom/characters":
                self._send_json(HTTPStatus.OK, list_custom_characters())
                return

            if path == "/api/assets/custom":
                self._send_json(
                    HTTPStatus.OK,
                    list_custom_assets(
                        category=qs.get("category", [None])[0],
                        kind=qs.get("kind", [None])[0],
                        q=qs.get("q", [None])[0],
                    ),
                )
                return

            if path == "/api/assets/custom/file":
                rel = qs.get("path", [""])[0]
                target = resolve_custom_asset_file(rel)
                raw = target.read_bytes()
                ctype = MIME_OVERRIDES.get(target.suffix.lower()) or mimetypes.guess_type(target.name)[0] or "application/octet-stream"
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(raw)
                return

            if path in ("/api/assets", "/api/assets/search"):
                res = query_assets(
                    asset_type=qs.get("type", [None])[0],
                    status=qs.get("status", [None])[0],
                    character=qs.get("character", [None])[0],
                    fmt=qs.get("format", [None])[0],
                    archive=qs.get("archive", [None])[0],
                    favorite=qs.get("favorite", [None])[0],
                    story_id=qs.get("storyId", [""])[0],
                    q=qs.get("q", [None])[0],
                    used_in_demo=qs.get("usedInDemo", [None])[0],
                    sort=qs.get("sort", ["id"])[0],
                    order=qs.get("order", ["asc"])[0],
                    page=int(qs.get("page", ["1"])[0] or 1),
                    page_size=int(qs.get("pageSize", ["40"])[0] or 40),
                    verified_paths=get_verified_path_set(),
                    char_spec_map=get_official_char_spec_map(),
                )
                self._send_json(HTTPStatus.OK, res)
                return

            if path.startswith("/api/assets/"):
                aid = path[len("/api/assets/"):]
                if ".." in aid or "/" in aid or not aid:
                    raise SecurityError("Invalid assetId")
                story_id = qs.get("storyId", [""])[0]
                item = get_asset_by_id(aid, story_id=story_id)
                if item is None:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Asset not found: {aid}"})
                else:
                    self._send_json(HTTPStatus.OK, item)
                return

            if path.startswith("/api/"):
                self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown API endpoint: {path}"})
                return

            self._serve_static(path)

        except SecurityError as exc:
            self._send_json(HTTPStatus.FORBIDDEN, {"error": str(exc)})
        except FileNotFoundError as exc:
            self._send_json(HTTPStatus.NOT_FOUND, {"error": str(exc)})
        except Exception as exc:
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        try:
            if path == "/api/assets/custom/import":
                qs = parse_qs(parsed.query)
                ctype = str(self.headers.get("Content-Type") or "").lower()
                if "application/octet-stream" in ctype:
                    raw = self._read_raw_body(MAX_CUSTOM_UPLOAD_BYTES)
                    res = import_custom_assets(
                        category=qs.get("category", ["auto"])[0],
                        files=[{
                            "filename": qs.get("filename", [""])[0],
                            "contentBytes": raw,
                            "displayName": qs.get("displayName", [""])[0],
                            "overwrite": qs.get("conflict", [""])[0].lower() == "overwrite",
                        }],
                        conflict_policy=qs.get("conflict", ["rename"])[0],
                        auto_convert=qs.get("autoConvert", ["0"])[0] in ("1", "true", "yes"),
                    )
                else:
                    body = self._read_json_body(MAX_CUSTOM_UPLOAD_BYTES)
                    if not isinstance(body, dict):
                        raise ValueError("JSON body must be an object")
                    files = body.get("files") if isinstance(body.get("files"), list) else [body]
                    res = import_custom_assets(
                        category=str(body.get("category") or "auto"),
                        files=files,
                        conflict_policy=str(body.get("conflictPolicy") or body.get("conflict") or "rename"),
                        auto_convert=bool(body.get("autoConvert", False)),
                    )
                if not res.get("imported") and res.get("errors"):
                    first_code = str(res["errors"][0].get("code") or "")
                    status = HTTPStatus.FORBIDDEN if first_code == "SECURITY_ERROR" else HTTPStatus.BAD_REQUEST
                else:
                    status = HTTPStatus.CREATED if res.get("ok") else HTTPStatus.OK
                self._send_json(status, res)
                return

            body = self._read_json_body()

            if path == "/api/stories":
                if not isinstance(body, dict):
                    raise ValueError("JSON body must be an object")
                created = create_story(
                    story_id=body.get("id", ""),
                    title=body.get("title", ""),
                    author=body.get("author", ""),
                    description=body.get("description", ""),
                )
                self._send_json(HTTPStatus.CREATED, created)
                return

            if path.startswith("/api/stories/") and path.endswith("/duplicate"):
                sid = path[len("/api/stories/"):-len("/duplicate")]
                if ".." in sid or "/" in sid or not sid:
                    raise SecurityError("Invalid storyId")
                if not isinstance(body, dict):
                    raise ValueError("JSON body must be an object")
                created = duplicate_story(
                    source_id=sid,
                    new_id=body.get("newId", ""),
                    new_title=body.get("title", ""),
                )
                self._send_json(HTTPStatus.CREATED, created)
                return

            if path.startswith("/api/stories/") and path.endswith("/validate"):
                sid = path[len("/api/stories/"):-len("/validate")]
                if "/" in sid or not sid:
                    raise SecurityError("Invalid storyId")
                story_payload = body.get("story", body) if isinstance(body, dict) else body
                bridge_on = bool(get_bridge_status().get("online"))
                report = validate_story(
                    story_payload,
                    get_catalog_path_index(),
                    unlock_all_original=bridge_on,
                    verified_paths=get_verified_path_set(),
                )
                self._send_json(HTTPStatus.OK, report)
                return

            if path == "/api/assets/favorites":
                if not isinstance(body, dict):
                    raise ValueError("JSON body must be an object")
                res = add_favorite(
                    asset_id=str(body.get("assetId") or ""),
                    story_id=str(body.get("storyId") or ""),
                )
                self._send_json(HTTPStatus.OK, res)
                return

            if path == "/api/assets/recent":
                if not isinstance(body, dict):
                    raise ValueError("JSON body must be an object")
                res = record_recent(
                    kind=str(body.get("kind") or "asset"),
                    payload=body.get("item") if isinstance(body.get("item"), dict) else body,
                )
                self._send_json(HTTPStatus.OK, res)
                return

            if path == "/api/mod/toggle":
                if not isinstance(body, dict) or "enabled" not in body:
                    raise ValueError("JSON body must contain boolean 'enabled'")
                res = set_mod_enabled(bool(body.get("enabled")))
                self._send_json(HTTPStatus.OK if res.get("ok") else HTTPStatus.BAD_REQUEST, res)
                return

            if path == "/api/assets/preview/ensure":
                allow_launch = True if not isinstance(body, dict) else bool(body.get("allowLaunch", True))
                self._send_json(HTTPStatus.OK, ensure_bridge_running(allow_launch=allow_launch))
                return

            if path == "/api/official/sync":
                self._send_json(HTTPStatus.OK, sync_official_assets(request_scan_official_assets))
                return

            if path == "/api/preview/stage":
                if not isinstance(body, dict):
                    raise ValueError("JSON body must be an object")
                stage_obj = body.get("stage") if isinstance(body.get("stage"), dict) else body
                self._send_json(HTTPStatus.OK, request_stage_preview(stage_obj))
                return

            if path == "/api/assets/custom/meta":
                if not isinstance(body, dict):
                    raise ValueError("JSON body must be an object")
                res = update_custom_asset_meta(
                    rel_path=str(body.get("relPath") or body.get("path") or ""),
                    display_name=body.get("displayName"),
                    tags=body.get("tags") if isinstance(body.get("tags"), list) else None,
                )
                self._send_json(HTTPStatus.OK, res)
                return

            if path == "/api/assets/custom/characters":
                if not isinstance(body, dict):
                    raise ValueError("JSON body must be an object")
                res = upsert_custom_character(body)
                self._send_json(HTTPStatus.OK, res)
                return

            if path == "/api/assets/preview/thumbs":
                if not isinstance(body, dict):
                    raise ValueError("JSON body must be an object")
                ids = body.get("assetIds") if isinstance(body.get("assetIds"), list) else []
                opts = body.get("options") if isinstance(body.get("options"), dict) else {}
                story_id = str(body.get("storyId") or "")
                max_w = int(opts.get("maxW") or body.get("maxW") or 240)
                max_h = int(opts.get("maxH") or body.get("maxH") or 135)
                assets = []
                for aid in ids[:60]:
                    a = get_asset_by_id(str(aid), story_id=story_id)
                    if a is not None:
                        assets.append(a)
                res = request_thumbnails_batch(assets, max_w=max_w, max_h=max_h, story_id=story_id, interactive=True)
                self._send_json(HTTPStatus.OK, res)
                return

            if path == "/api/assets/preview/image":
                if not isinstance(body, dict):
                    raise ValueError("JSON body must be an object")
                aid = str(body.get("assetId") or "")
                story_id = str(body.get("storyId") or "")
                off_ver = bool(body.get("officialVerified"))
                asset = get_asset_by_id(aid, story_id=story_id)
                if asset is None:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Asset not found: {aid}"})
                    return
                try:
                    res = request_image_preview(
                        asset,
                        body.get("options") if isinstance(body.get("options"), dict) else {},
                        official_verified=off_ver,
                    )
                except PreviewBlockedError as pe:
                    self._send_json(422, {"ok": False, "code": pe.code, "error": str(pe), "verificationStatus": "metadata_only"})
                    return
                self._send_json(HTTPStatus.OK, res)
                return

            if path == "/api/preview/steam/run":
                if not isinstance(body, dict):
                    raise ValueError("JSON body must be an object")
                story_payload = body.get("story")
                if not isinstance(story_payload, dict):
                    raise ValueError("POST body must contain 'story' object")
                try:
                    rep = run_steam_live_test(
                        story_data=story_payload,
                        source_story_id=str(body.get("sourceStoryId") or story_payload.get("id") or "demo"),
                        route_choices=body.get("routeChoices") if isinstance(body.get("routeChoices"), list) else None,
                    )
                except ValueError as ve:
                    vrep = validate_story(story_payload, get_catalog_path_index())
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(ve), "validation": vrep})
                    return
                self._send_json(HTTPStatus.OK, rep)
                return

            if path == "/api/assets/preview/audio":
                if not isinstance(body, dict):
                    raise ValueError("JSON body must be an object")
                act = str(body.get("action") or "status")
                aid = str(body.get("assetId") or "")
                asset = get_asset_by_id(aid) if aid else None
                if act == "play" and asset is None:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Asset not found: {aid}"})
                    return
                try:
                    res = request_audio_preview(act, asset, body, official_verified=bool(body.get("officialVerified")))
                except PreviewBlockedError as pe:
                    self._send_json(422, {"ok": False, "code": pe.code, "error": str(pe), "verificationStatus": "metadata_only"})
                    return
                self._send_json(HTTPStatus.OK, res)
                return

            if path == "/api/assets/preview/shutdown":
                self._send_json(HTTPStatus.OK, shutdown_bridge())
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown POST endpoint: {path}"})

        except SecurityError as exc:
            self._send_json(HTTPStatus.FORBIDDEN, {"error": str(exc)})
        except FileExistsError as exc:
            self._send_json(HTTPStatus.CONFLICT, {"error": str(exc)})
        except (ValueError, json.JSONDecodeError) as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        except Exception as exc:
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})

    def do_PUT(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        try:
            if path == "/api/assets/custom/import":
                qs = parse_qs(parsed.query)
                ctype = str(self.headers.get("Content-Type") or "").lower()
                if "application/octet-stream" in ctype:
                    raw = self._read_raw_body(MAX_CUSTOM_UPLOAD_BYTES)
                    res = import_custom_assets(
                        category=qs.get("category", ["auto"])[0],
                        files=[{
                            "filename": qs.get("filename", [""])[0],
                            "contentBytes": raw,
                            "displayName": qs.get("displayName", [""])[0],
                            "overwrite": qs.get("conflict", [""])[0].lower() == "overwrite",
                        }],
                        conflict_policy=qs.get("conflict", ["rename"])[0],
                        auto_convert=qs.get("autoConvert", ["0"])[0] in ("1", "true", "yes"),
                    )
                else:
                    body = self._read_json_body(MAX_CUSTOM_UPLOAD_BYTES)
                    if not isinstance(body, dict):
                        raise ValueError("JSON body must be an object")
                    files = body.get("files") if isinstance(body.get("files"), list) else [body]
                    res = import_custom_assets(
                        category=str(body.get("category") or "auto"),
                        files=files,
                        conflict_policy=str(body.get("conflictPolicy") or body.get("conflict") or "rename"),
                        auto_convert=bool(body.get("autoConvert", False)),
                    )
                if not res.get("imported") and res.get("errors"):
                    first_code = str(res["errors"][0].get("code") or "")
                    status = HTTPStatus.FORBIDDEN if first_code == "SECURITY_ERROR" else HTTPStatus.BAD_REQUEST
                else:
                    status = HTTPStatus.CREATED if res.get("ok") else HTTPStatus.OK
                self._send_json(status, res)
                return

            body = self._read_json_body()
            if not isinstance(body, dict):
                raise ValueError("JSON body must be an object")

            if path.startswith("/api/stories/") and path.endswith("/editor"):
                sid = path[len("/api/stories/"):-len("/editor")]
                if "/" in sid or not sid:
                    raise SecurityError("Invalid storyId")
                res = save_editor_meta(sid, body.get("editor", body))
                self._send_json(HTTPStatus.OK, res)
                return

            if path.startswith("/api/stories/"):
                sid = path[len("/api/stories/"):]
                if "/" in sid or not sid:
                    raise SecurityError("Invalid storyId")
                story_payload = body.get("story")
                editor_payload = body.get("editor")
                if story_payload is None:
                    raise ValueError("PUT body must contain 'story' object")
                try:
                    res = save_story(sid, story_payload, editor_payload)
                except ValueError as ve:
                    # Include detailed validation report when rejecting save
                    report = validate_story(story_payload, get_catalog_path_index())
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(ve), "validation": report})
                    return
                self._send_json(HTTPStatus.OK, res)
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown PUT endpoint: {path}"})

        except SecurityError as exc:
            self._send_json(HTTPStatus.FORBIDDEN, {"error": str(exc)})
        except FileNotFoundError as exc:
            self._send_json(HTTPStatus.NOT_FOUND, {"error": str(exc)})
        except (ValueError, json.JSONDecodeError) as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        except Exception as exc:
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        try:
            if path == "/api/assets/custom/file":
                qs = parse_qs(parsed.query)
                rel = qs.get("path", [""])[0]
                self._send_json(HTTPStatus.OK, delete_custom_asset(rel))
                return

            if path.startswith("/api/assets/custom/characters/"):
                cid = path[len("/api/assets/custom/characters/"):]
                if ".." in cid or "/" in cid or not cid:
                    raise SecurityError("Invalid characterId")
                self._send_json(HTTPStatus.OK, delete_custom_character(cid))
                return

            if path.startswith("/api/assets/favorites/"):
                aid = path[len("/api/assets/favorites/"):]
                if ".." in aid or "/" in aid or not aid:
                    raise SecurityError("Invalid assetId")
                qs = parse_qs(parsed.query)
                story_id = qs.get("storyId", [""])[0]
                self._send_json(HTTPStatus.OK, remove_favorite(aid, story_id=story_id))
                return

            if path.startswith("/api/stories/"):
                sid = path[len("/api/stories/"):]
                if ".." in sid or "/" in sid or not sid:
                    raise SecurityError("Invalid storyId")
                res = delete_story(sid)
                self._send_json(HTTPStatus.OK, res)
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown DELETE endpoint: {path}"})

        except SecurityError as exc:
            self._send_json(HTTPStatus.FORBIDDEN, {"error": str(exc)})
        except FileNotFoundError as exc:
            self._send_json(HTTPStatus.NOT_FOUND, {"error": str(exc)})
        except Exception as exc:
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})


def create_server(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), EditorHTTPHandler)


def main() -> None:
    parser = argparse.ArgumentParser(description="SenrenBanka Story Editor local server")
    parser.add_argument("--host", default=DEFAULT_HOST, help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Bind port (default: 18450)")
    parser.add_argument("--allow-non-loopback", action="store_true", help="Allow binding outside loopback hosts")
    args = parser.parse_args()

    if not is_loopback_host(args.host) and not args.allow_non_loopback:
        print(f"[SECURITY] Refusing to bind non-loopback host '{args.host}'. Use 127.0.0.1 or pass --allow-non-loopback.", file=sys.stderr)
        sys.exit(2)

    cleaned = cleanup_stale_ipc_dirs()
    if cleaned:
        print(f"[IPC] Cleaned {cleaned} stale preview IPC dir(s).")
    ensure_ipc_dir()

    start_background_prewarm()
    srv = create_server(args.host, args.port)
    print(f"SenrenBanka Story Editor v{EDITOR_VERSION} running at http://{args.host}:{srv.server_address[1]}/")
    print(f"Workspace root: {PROJECT_ROOT}")
    print(f"Allowlisted stories root: {STORIES_ROOT}")
    print(f"Preview IPC dir: {PREVIEW_IPC_DIR}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        stop_background_prewarm()
        srv.server_close()
        cleanup_ipc_dir()


if __name__ == "__main__":
    main()
