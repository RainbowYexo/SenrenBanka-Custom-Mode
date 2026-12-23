"""Allowlisted directory configuration, portable path discovery, and strict path sandboxing helpers."""
from __future__ import annotations

import hashlib
import json
import os
import re
import string
import tempfile
from pathlib import Path

_DEFAULT_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_WS_ENV = os.environ.get("SENRENBANKA_WORKSPACE", "").strip()
PROJECT_ROOT = Path(_WS_ENV).resolve() if _WS_ENV else _DEFAULT_PROJECT_ROOT

MOD_ROOT = PROJECT_ROOT / "SenrenBankaCustomMod"
STORIES_ROOT = MOD_ROOT / "stories"
MANIFEST_PATH = STORIES_ROOT / "manifest.json"
CATALOG_PATH = MOD_ROOT / "assets" / "original_asset_catalog.json"
CUSTOM_ASSETS_ROOT = MOD_ROOT / "assets" / "custom"
FRONTEND_ROOT = PROJECT_ROOT / "editor" / "frontend"
EDITOR_DATA_DIR = PROJECT_ROOT / "editor" / "data"
USER_PREFS_PATH = EDITOR_DATA_DIR / "user_preferences.json"
CUSTOM_META_PATH = EDITOR_DATA_DIR / "custom_assets_meta.json"
SETTINGS_PATH = EDITOR_DATA_DIR / "settings.json"

_WS_HASH = hashlib.sha1(str(PROJECT_ROOT).encode("utf-8")).hexdigest()[:8]
_IPC_ENV = os.environ.get("SENRENBANKA_PREVIEW_IPC_DIR", "").strip()
PREVIEW_IPC_DIR = (
    Path(_IPC_ENV).resolve()
    if _IPC_ENV
    else Path(tempfile.gettempdir()) / f"SenrenBankaEditorPreview_{_WS_HASH}_{os.getpid()}"
)

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 18450
MAX_BACKUPS = 10
MAX_BODY_BYTES = 16 * 1024 * 1024  # 16 MB safety limit
MAX_CUSTOM_UPLOAD_BYTES = 32 * 1024 * 1024  # 32 MB batch import limit
MAX_CUSTOM_FILE_BYTES = 20 * 1024 * 1024    # 20 MB per custom asset file

STORY_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")
UTF8_BOM = b"\xef\xbb\xbf"
_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


class SecurityError(ValueError):
    """Raised when a path or identifier violates sandbox rules."""


def is_loopback_host(host: str) -> bool:
    """Return True strictly for loopback addresses."""
    return str(host or "").strip().lower() in _LOOPBACK_HOSTS


def _load_editor_settings() -> dict:
    if not SETTINGS_PATH.exists():
        return {}
    try:
        raw = SETTINGS_PATH.read_bytes()
        text = raw[3:].decode("utf-8") if raw.startswith(UTF8_BOM) else raw.decode("utf-8")
        data = json.loads(text)
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return {}


def _is_valid_game_dir(candidate: Path | None) -> bool:
    return candidate is not None and candidate.is_dir() and (candidate / "SenrenBanka.exe").is_file()


def _parse_steam_library_folders(vdf_path: Path) -> list[Path]:
    paths: list[Path] = []
    if not vdf_path.is_file():
        return paths
    try:
        text = vdf_path.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r'"path"\s+"([^"]+)"', text):
            raw = m.group(1).replace("\\\\", "\\")
            p = Path(raw)
            if p.exists():
                paths.append(p)
    except OSError:
        pass
    return paths


def get_steam_game_dir() -> Path | None:
    """Discover the Steam SenrenBanka directory read-only without hardcoded username/drive."""
    # 1. Environment variable override
    env_dir = os.environ.get("SENRENBANKA_GAME_DIR", "").strip()
    if env_dir:
        cand = Path(env_dir)
        if _is_valid_game_dir(cand):
            return cand.resolve()

    # 2. Optional local editor settings file (gitignored)
    settings = _load_editor_settings()
    cfg_dir = str(settings.get("steamGameDir") or "").strip()
    if cfg_dir:
        cand = Path(cfg_dir)
        if _is_valid_game_dir(cand):
            return cand.resolve()

    # 3. Windows Steam Registry + libraryfolders.vdf
    if os.name == "nt":
        try:
            import winreg  # type: ignore

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
                steam_path_str, _ = winreg.QueryValueEx(key, "SteamPath")
                steam_root = Path(str(steam_path_str))
                direct = steam_root / "steamapps" / "common" / "SenrenBanka"
                if _is_valid_game_dir(direct):
                    return direct.resolve()
                vdf = steam_root / "steamapps" / "libraryfolders.vdf"
                for lib_root in _parse_steam_library_folders(vdf):
                    cand = lib_root / "steamapps" / "common" / "SenrenBanka"
                    if _is_valid_game_dir(cand):
                        return cand.resolve()
        except OSError:
            pass

        # 4. Generic drive scan fallback (no hardcoded single drive letter)
        for letter in string.ascii_uppercase:
            drive = Path(f"{letter}:/")
            if not drive.exists():
                continue
            for rel in ("Steam/steamapps/common/SenrenBanka", "Program Files (x86)/Steam/steamapps/common/SenrenBanka"):
                cand = drive / rel
                if _is_valid_game_dir(cand):
                    return cand.resolve()

    return None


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
