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
from editor.server.asset_api import get_catalog, get_catalog_path_index, list_custom_assets
from editor.server.config import (
    CATALOG_PATH,
    CUSTOM_ASSETS_ROOT,
    DEFAULT_HOST,
    DEFAULT_PORT,
    FRONTEND_ROOT,
    MAX_BODY_BYTES,
    STORIES_ROOT,
    SecurityError,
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

    def _read_json_body(self) -> Any:
        length_str = self.headers.get("Content-Length", "0")
        try:
            length = int(length_str)
        except ValueError:
            raise ValueError("Invalid Content-Length header")
        if length < 0 or length > MAX_BODY_BYTES:
            raise ValueError(f"Request body too large or invalid: {length}")
        if length == 0:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8-sig"))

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
                self._send_json(HTTPStatus.OK, {
                    "ok": True,
                    "version": EDITOR_VERSION,
                    "host": DEFAULT_HOST,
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

            if path == "/api/assets/custom":
                self._send_json(HTTPStatus.OK, list_custom_assets())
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
                report = validate_story(story_payload, get_catalog_path_index())
                self._send_json(HTTPStatus.OK, report)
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
    args = parser.parse_args()

    srv = create_server(args.host, args.port)
    print(f"SenrenBanka Story Editor v{EDITOR_VERSION} running at http://{args.host}:{srv.server_address[1]}/")
    print(f"Allowlisted stories root: {STORIES_ROOT}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
