"""Allowlisted directory configuration and strict path sandboxing helpers."""
from __future__ import annotations

import re
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MOD_ROOT = PROJECT_ROOT / "SenrenBankaCustomMod"
STORIES_ROOT = MOD_ROOT / "stories"
MANIFEST_PATH = STORIES_ROOT / "manifest.json"
CATALOG_PATH = MOD_ROOT / "assets" / "original_asset_catalog.json"
CUSTOM_ASSETS_ROOT = MOD_ROOT / "assets" / "custom"
FRONTEND_ROOT = PROJECT_ROOT / "editor" / "frontend"
EDITOR_DATA_DIR = PROJECT_ROOT / "editor" / "data"
USER_PREFS_PATH = EDITOR_DATA_DIR / "user_preferences.json"
PREVIEW_IPC_DIR = Path(tempfile.gettempdir()) / "SenrenBankaEditorPreview"

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 18450
MAX_BACKUPS = 10
MAX_BODY_BYTES = 16 * 1024 * 1024  # 16 MB safety limit

STORY_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")
UTF8_BOM = b"\xef\xbb\xbf"


class SecurityError(ValueError):
    """Raised when a path or identifier violates sandbox rules."""


def validate_story_id(story_id: str) -> str:
    if not isinstance(story_id, str) or not STORY_ID_RE.match(story_id):
        raise SecurityError(
            f"Invalid storyId '{story_id}': must match ^[a-zA-Z0-9_-]{{1,64}}$"
        )
    return story_id


def is_unsafe_rel_path(rel_path: str) -> bool:
    if not isinstance(rel_path, str) or rel_path == "":
        return True
    norm = rel_path.replace("\\", "/")
    if norm.startswith("/") or ":" in norm or "\x00" in norm:
        return True
    parts = norm.split("/")
    if any(p == ".." for p in parts):
        return True
    return False


def resolve_in_root(root: Path, rel_path: str) -> Path:
    """Resolve a relative path strictly inside an allowlisted root directory."""
    if is_unsafe_rel_path(rel_path):
        raise SecurityError(f"Unsafe relative path rejected: {rel_path!r}")
    root_resolved = root.resolve()
    target = (root_resolved / rel_path.replace("\\", "/")).resolve()
    if not target.is_relative_to(root_resolved):
        raise SecurityError(f"Path escaped allowlisted root: {rel_path!r}")
    return target


def resolve_story_dir(story_id: str) -> Path:
    sid = validate_story_id(story_id)
    return resolve_in_root(STORIES_ROOT, sid)
