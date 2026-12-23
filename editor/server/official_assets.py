"""Read-only official Senren*Banka installation check & automatic verified asset sync.

NEVER extracts, copies, or stores official XP3 binary data.
Only caches verified virtual storage paths and plain-text stand metadata in gitignored
editor/data/official_verified_assets.json.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from .asset_api import _annotate_item, _load_raw_catalog, _load_story_characters, get_favorites
from .config import EDITOR_DATA_DIR, MOD_ROOT, PROJECT_ROOT, UTF8_BOM, get_steam_game_dir

OFFICIAL_CACHE_PATH = EDITOR_DATA_DIR / "official_verified_assets.json"
_official_cache: dict[str, Any] | None = None
_official_cache_mtime_ns: int = -1
_install_cache: tuple[float, dict[str, Any]] | None = None
_INSTALL_CACHE_TTL_SEC = 10.0
REQUIRED_XP3 = (
    "bgimage.xp3",
    "fgimage.xp3",
    "evimage.xp3",
    "bgm.xp3",
    "data.xp3",
    "voice.xp3",
)

# Known official Senren*Banka character stand definition candidates (virtual paths only, verified via KiriKiriZ)
OFFICIAL_CHAR_CANDIDATES: list[dict[str, str]] = [
    {"characterId": "yoshino",  "characterName": "朝武芳乃", "infoFile": "芳乃a_info.txt",     "layoutFile": "１芳乃/芳乃a_0.txt",         "partPrefix": "１芳乃/芳乃a_0_"},
    {"characterId": "murasame", "characterName": "丛雨",     "infoFile": "ムラサメa_info.txt", "layoutFile": "３ムラサメ/ムラサメa_0.txt", "partPrefix": "３ムラサメ/ムラサメa_0_"},
    {"characterId": "mako",     "characterName": "常陆茉子", "infoFile": "茉子a_info.txt",     "layoutFile": "２茉子/茉子a_0.txt",         "partPrefix": "２茉子/茉子a_0_"},
    {"characterId": "lena",     "characterName": "蕾娜",     "infoFile": "レナa_info.txt",     "layoutFile": "４レナ/レナa_0.txt",         "partPrefix": "４レナ/レナa_0_"},
    {"characterId": "koharu",   "characterName": "鞍马小春", "infoFile": "小春a_info.txt",     "layoutFile": "５小春/小春a_0.txt",         "partPrefix": "５小春/小春a_0_"},
    {"characterId": "roka",     "characterName": "马庭芦花", "infoFile": "芦花a_info.txt",     "layoutFile": "６芦花/芦花a_0.txt",         "partPrefix": "６芦花/芦花a_0_"},
    {"characterId": "mizuha",   "characterName": "瑞羽",     "infoFile": "みづはa_info.txt",   "layoutFile": "７みづは/みづはa_0.txt",     "partPrefix": "７みづは/みづはa_0_"},
    {"characterId": "rentaro",  "characterName": "鞍马廉太郎", "infoFile": "廉太郎a_info.txt", "layoutFile": "８廉太郎/廉太郎a_0.txt",     "partPrefix": "８廉太郎/廉太郎a_0_"},
    {"characterId": "genjuro",  "characterName": "朝武玄十郎", "infoFile": "玄十郎a_info.txt", "layoutFile": "９玄十郎/玄十郎a_0.txt",     "partPrefix": "９玄十郎/玄十郎a_0_"},
    {"characterId": "yasuharu", "characterName": "朝武安晴", "infoFile": "安晴a_info.txt",     "layoutFile": "１０安晴/安晴a_0.txt",       "partPrefix": "１０安晴/安晴a_0_"},
]

_DRESS_ALIAS = {
    "巫女服": "miko",
    "私服": "casual",
    "制服": "uniform",
    "舞服": "dance",
    "洋装": "western",
    "部屋着": "home",
    "パジャマ": "pajama",
    "水着": "swimsuit",
}
_FACE_ALIAS = {
    "01": "normal",
    "02": "smile",
    "03": "laugh",
    "04": "surprised",
    "08h": "blush",
    "14": "angry",
    "23": "serious",
}


def get_cfu_path() -> Path:
    appdata = os.environ.get("APPDATA", "")
    return Path(appdata) / "YuzuSoft" / "SenrenBanka" / "senrenbanka.cfu"


def verify_official_game_installation(force: bool = False) -> dict[str, Any]:
    """Verify authentic Steam Senren*Banka installation strictly read-only."""
    global _install_cache
    now = time.monotonic()
    if not force and _install_cache is not None and (now - _install_cache[0]) < _INSTALL_CACHE_TTL_SEC:
        return dict(_install_cache[1])
    game_dir = get_steam_game_dir()
    cfu_path = get_cfu_path()
    if not game_dir:
        res = {
            "installed": False,
            "verified": False,
            "gameDir": "",
            "cfuExists": cfu_path.is_file(),
            "missing": ["SenrenBanka.exe"],
            "reason": "未探测到正版《千恋＊万花》Steam 安装目录。",
        }
        _install_cache = (now, res)
        return dict(res)

    missing: list[str] = []
    for req in ("SenrenBanka.exe", "SenrenBanka.exe.sig"):
        if not (game_dir / req).is_file():
            missing.append(req)
    for xp3 in REQUIRED_XP3:
        if not (game_dir / xp3).is_file():
            missing.append(xp3)
        if not (game_dir / f"{xp3}.sig").is_file():
            missing.append(f"{xp3}.sig")

    verified = len(missing) == 0
    res = {
        "installed": (game_dir / "SenrenBanka.exe").is_file(),
        "verified": verified,
        "gameDir": str(game_dir),
        "cfuExists": cfu_path.is_file(),
        "missing": missing,
        "reason": "" if verified else f"正版校验缺失文件: {', '.join(missing[:6])}",
    }
    _install_cache = (now, res)
    return dict(res)


def _decode_krkr_escaped(val: str) -> str:
    """Decode KiriKiriZ .cfu \\xNN / \\xNNNN escaped Unicode strings."""
    return re.sub(
        r"\\x([0-9a-fA-F]{2,4})",
        lambda m: chr(int(m.group(1), 16)),
        str(val or ""),
    )


def hidden_subprocess_kwargs() -> dict[str, Any]:
    """Return subprocess keyword args that suppress console/cmd window flashes on Windows."""
    if os.name != "nt":
        return {}
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 0  # SW_HIDE
    return {
        "creationflags": int(getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)),
        "startupinfo": si,
    }


def _win32_process_exists(image_name: str) -> bool | None:
    """Fast, zero-subprocess Win32 Toolhelp32 process check (never flashes cmd/conhost)."""
    if os.name != "nt":
        return False
    try:
        import ctypes
        from ctypes import wintypes

        TH32CS_SNAPPROCESS = 0x00000002
        INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
        target = image_name.lower()

        class PROCESSENTRY32W(ctypes.Structure):
            _fields_ = [
                ("dwSize", wintypes.DWORD),
                ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", wintypes.LONG),
                ("dwFlags", wintypes.DWORD),
                ("szExeFile", ctypes.c_wchar * 260),
            ]

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
        kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        kernel32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
        kernel32.Process32FirstW.restype = wintypes.BOOL
        kernel32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
        kernel32.Process32NextW.restype = wintypes.BOOL
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL

        snap = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        if not snap or snap == INVALID_HANDLE_VALUE:
            return None
        try:
            entry = PROCESSENTRY32W()
            entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
            ok = kernel32.Process32FirstW(snap, ctypes.byref(entry))
            while ok:
                if entry.szExeFile.lower() == target:
                    return True
                ok = kernel32.Process32NextW(snap, ctypes.byref(entry))
            return False
        finally:
            kernel32.CloseHandle(snap)
    except Exception:
        return None


def is_game_process_running() -> bool:
    """Return True if SenrenBanka.exe is currently running on Windows without flashing a console."""
    if os.name != "nt":
        return False
    res = _win32_process_exists("SenrenBanka.exe")
    if res is not None:
        return res
    try:
        proc = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq SenrenBanka.exe", "/NH"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
            **hidden_subprocess_kwargs(),
        )
        return "senrenbanka.exe" in (proc.stdout or "").lower()
    except Exception:
        return False


def get_mod_status() -> dict[str, Any]:
    """Read-only inspection of senrenbanka.cfu MOD enable state and running game process."""
    cfu_path = get_cfu_path()
    orig_backup = MOD_ROOT / "config" / "senrenbanka.cfu.orig"
    startup_target = ""
    mode = "disabled"
    enabled = False
    if cfu_path.is_file():
        try:
            content = cfu_path.read_text(encoding="ascii", errors="ignore")
            m = re.search(r'^\s*startup\s*=\s*"([^"]*)"', content, re.MULTILINE)
            if m:
                startup_target = _decode_krkr_escaped(m.group(1)).replace("\\", "/")
                low = startup_target.lower()
                if low.endswith("/bootstrap/startup.tjs"):
                    mode = "normal"
                    enabled = True
                elif low.endswith("/diagnostics/run_preview_bridge.tjs"):
                    mode = "bridge"
                    enabled = True
                elif startup_target:
                    mode = "custom"
                    enabled = True
        except OSError:
            pass
    return {
        "ok": True,
        "cfuExists": cfu_path.is_file(),
        "cfuPath": str(cfu_path),
        "backupExists": orig_backup.is_file(),
        "enabled": enabled,
        "mode": mode,
        "startupTarget": startup_target,
        "gameRunning": is_game_process_running(),
    }


def set_mod_enabled(enabled: bool) -> dict[str, Any]:
    """Toggle MOD in senrenbanka.cfu using the official enable_mod.ps1 / disable_mod.ps1 scripts."""
    cfu_path = get_cfu_path()
    if not cfu_path.is_file():
        return {
            **get_mod_status(),
            "ok": False,
            "message": f"未找到官方配置文件：{cfu_path}（请先通过 Steam 正常启动一次游戏）",
        }
    if enabled:
        script = PROJECT_ROOT / "enable_mod.ps1"
        normal_startup = MOD_ROOT / "bootstrap" / "startup.tjs"
        if not script.is_file() or not normal_startup.is_file():
            return {**get_mod_status(), "ok": False, "message": "缺少 enable_mod.ps1 或 bootstrap/startup.tjs"}
        cmd = [
            "powershell", "-NoProfile", "-WindowStyle", "Hidden", "-ExecutionPolicy", "Bypass", "-File", str(script),
            "-StartupScript", str(normal_startup),
            "-CfuPath", str(cfu_path),
        ]
    else:
        script = PROJECT_ROOT / "disable_mod.ps1"
        if not script.is_file():
            return {**get_mod_status(), "ok": False, "message": "缺少 disable_mod.ps1"}
        cmd = [
            "powershell", "-NoProfile", "-WindowStyle", "Hidden", "-ExecutionPolicy", "Bypass", "-File", str(script),
            "-CfuPath", str(cfu_path),
        ]
    try:
        proc = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
            **hidden_subprocess_kwargs(),
        )
        out = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
        ok = proc.returncode == 0
        st = get_mod_status()
        return {
            **st,
            "ok": ok,
            "message": (
                "已启用 MOD（下次启动游戏生效，若游戏正在运行请重启游戏）"
                if ok and enabled
                else "已禁用 MOD 并还原原始 senrenbanka.cfu（SHA-256 校验通过）"
                if ok and not enabled
                else f"切换 MOD 状态失败：{out or '未知错误'}"
            ),
            "output": out,
        }
    except Exception as exc:
        return {**get_mod_status(), "ok": False, "message": f"执行脚本异常：{exc}"}


def load_official_cache() -> dict[str, Any] | None:
    global _official_cache, _official_cache_mtime_ns
    if not OFFICIAL_CACHE_PATH.is_file():
        _official_cache = None
        _official_cache_mtime_ns = -1
        return None
    try:
        st = OFFICIAL_CACHE_PATH.stat()
        if _official_cache is not None and st.st_mtime_ns == _official_cache_mtime_ns:
            return _official_cache
        raw = OFFICIAL_CACHE_PATH.read_bytes()
        text = raw[3:].decode("utf-8") if raw.startswith(UTF8_BOM) else raw.decode("utf-8")
        data = json.loads(text)
        if isinstance(data, dict):
            _official_cache = data
            _official_cache_mtime_ns = st.st_mtime_ns
            return data
        return None
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return None


def _save_official_cache(payload: dict[str, Any]) -> None:
    global _official_cache, _official_cache_mtime_ns
    OFFICIAL_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = OFFICIAL_CACHE_PATH.with_name(OFFICIAL_CACHE_PATH.name + ".tmp")
    raw = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
    tmp.write_bytes(raw)
    os.replace(tmp, OFFICIAL_CACHE_PATH)
    _official_cache = payload
    try:
        _official_cache_mtime_ns = OFFICIAL_CACHE_PATH.stat().st_mtime_ns
    except OSError:
        _official_cache_mtime_ns = -1


_PREFERRED_DRESSES = ("私服", "巫女服", "制服", "白衣")


def _sort_face_key(code: str) -> tuple[int, int, str]:
    m = re.fullmatch(r"(\d+)(.*)", str(code))
    if not m:
        return (2, 9999, str(code))
    num = int(m.group(1))
    suffix = m.group(2)
    return (0 if suffix == "" else 1, num, suffix)


def _pick_default_dress(character_id: str, dresses_sorted: list[str]) -> str:
    if not dresses_sorted:
        return ""
    if character_id == "yoshino" and "巫女服" in dresses_sorted:
        return "巫女服"
    for pref in _PREFERRED_DRESSES:
        if pref in dresses_sorted:
            return pref
    return dresses_sorted[0]


def _pick_default_face(faces_sorted: list[str]) -> str:
    if not faces_sorted:
        return "01"
    if "01" in faces_sorted:
        return "01"
    pure_digits = [f for f in faces_sorted if re.fullmatch(r"\d+", f)]
    if pure_digits:
        return pure_digits[0]
    return faces_sorted[0]


def build_stand_spec_from_scan(sc: dict[str, Any]) -> dict[str, Any]:
    raw_d = sc.get("dresses") if isinstance(sc.get("dresses"), list) else []
    raw_f = sc.get("faces") if isinstance(sc.get("faces"), list) else []
    dresses_sorted = sorted({str(d) for d in raw_d if str(d)})
    faces_sorted = sorted({str(f) for f in raw_f if str(f)}, key=_sort_face_key)
    char_id = str(sc.get("characterId") or "")
    default_dress = _pick_default_dress(char_id, dresses_sorted)
    default_face = _pick_default_face(faces_sorted)
    dresses_map: dict[str, str] = {}
    if default_dress:
        dresses_map["default"] = default_dress
    for d in dresses_sorted:
        alias = _DRESS_ALIAS.get(d, d)
        dresses_map[alias] = d
    faces_map: dict[str, str] = {}
    for f in faces_sorted:
        alias = _FACE_ALIAS.get(f, f)
        faces_map[alias] = f
    return {
        "infoFile": sc.get("infoFile", ""),
        "layoutFile": sc.get("layoutFile", ""),
        "partPrefix": sc.get("partPrefix", ""),
        "defaultDress": default_dress,
        "defaultFace": default_face,
        "defaultDiff": 1,
        "baseScale": 0.78,
        "dresses": dresses_map,
        "expressions": faces_map,
    }


def is_path_in_official_cache(storage_path: str) -> bool:
    cache = load_official_cache()
    if not cache:
        return False
    norm = str(storage_path or "").replace("\\", "/")
    verified_list = cache.get("verifiedPaths")
    if isinstance(verified_list, list):
        return norm in set(str(x).replace("\\", "/") for x in verified_list)
    return False


def get_official_stand_spec(character_id: str) -> dict[str, Any] | None:
    cache = load_official_cache()
    if not cache:
        return None
    for ch in cache.get("characters", []):
        if ch.get("characterId") == character_id and isinstance(ch.get("standSpec"), dict):
            return ch["standSpec"]
    return None


def get_fallback_stand_spec(character_id: str) -> dict[str, Any] | None:
    """Return synced official standSpec, or deterministic candidate standSpec when bridge is online before sync."""
    synced = get_official_stand_spec(character_id)
    if synced is not None:
        return synced
    for cand in OFFICIAL_CHAR_CANDIDATES:
        if cand["characterId"] == character_id:
            pref_dress = "巫女服" if character_id == "yoshino" else "白衣" if character_id == "mizuha" else "私服"
            return {
                "infoFile": cand["infoFile"],
                "layoutFile": cand["layoutFile"],
                "partPrefix": cand["partPrefix"],
                "defaultDress": pref_dress,
                "defaultFace": "01",
                "defaultDiff": 1,
                "baseScale": 0.78,
                "dresses": {"default": pref_dress, pref_dress: pref_dress},
                "expressions": {"normal": "01", "01": "01"},
            }
    return None


def get_verified_path_set() -> set[str]:
    """Return all verified official virtual storage paths from local cache."""
    cache = load_official_cache()
    if not cache:
        return set()
    vlist = cache.get("verifiedPaths")
    if not isinstance(vlist, list):
        return set()
    return {str(p).replace("\\", "/") for p in vlist if p}


def get_official_char_spec_map() -> dict[str, dict[str, Any]]:
    """Return {characterId: standSpec} from cached official scan data."""
    cache = load_official_cache()
    if not cache:
        return {}
    return {
        str(c.get("characterId") or ""): c["standSpec"]
        for c in cache.get("characters", [])
        if isinstance(c, dict) and c.get("characterId") and isinstance(c.get("standSpec"), dict)
    }


def sync_official_assets(scan_fn) -> dict[str, Any]:
    """Verify official installation and scan all catalog virtual paths & character stand metadata."""
    install = verify_official_game_installation()
    if not install["verified"]:
        return {
            "ok": False,
            "verified": False,
            "code": "OFFICIAL_GAME_NOT_VERIFIED",
            "reason": install["reason"],
            "install": install,
        }

    catalog = _load_raw_catalog()
    all_assets = catalog.get("assets", [])
    paths_to_check = sorted({
        str(x.get("storagePath") or "").replace("\\", "/")
        for x in all_assets
        if x.get("storagePath")
    })

    # Also build candidate list covering any characterId in catalog + known official list
    resp = scan_fn(paths_to_check, OFFICIAL_CHAR_CANDIDATES)
    if not resp.get("ok"):
        return {
            "ok": False,
            "verified": True,
            "code": resp.get("code", "SCAN_FAILED"),
            "reason": resp.get("error") or resp.get("reason") or "KiriKiriZ 扫描失败",
            "install": install,
        }

    verified_paths = sorted(set(str(p).replace("\\", "/") for p in (resp.get("verifiedPaths") or [])))
    chars_out = []
    for sc in resp.get("scannedCharacters") or []:
        dresses_sorted = sorted({str(d) for d in (sc.get("dresses") or []) if str(d)})
        faces_sorted = sorted({str(f) for f in (sc.get("faces") or []) if str(f)}, key=_sort_face_key)
        spec = build_stand_spec_from_scan(sc)
        chars_out.append({
            "characterId": sc.get("characterId", ""),
            "characterName": sc.get("characterName", ""),
            "dresses": dresses_sorted,
            "faces": faces_sorted,
            "layoutExists": bool(sc.get("layoutExists")),
            "standSpec": spec,
        })

    payload = {
        "schemaVersion": 1,
        "syncedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "gameDir": install["gameDir"],
        "totalCatalogChecked": len(paths_to_check),
        "verifiedPathCount": len(verified_paths),
        "verifiedPaths": verified_paths,
        "characterCount": len(chars_out),
        "characters": chars_out,
    }
    _save_official_cache(payload)
    return {
        "ok": True,
        "verified": True,
        "syncedAt": payload["syncedAt"],
        "totalCatalogChecked": payload["totalCatalogChecked"],
        "verifiedPathCount": payload["verifiedPathCount"],
        "characterCount": payload["characterCount"],
        "characters": chars_out,
    }


def query_official_assets(
    asset_type: str | None = None,
    character: str | None = None,
    favorite: str | None = None,
    story_id: str = "",
    q: str | None = None,
    page: int = 1,
    page_size: int = 40,
) -> dict[str, Any]:
    install = verify_official_game_installation()
    cache = load_official_cache()
    if not install["verified"] or not cache:
        return {
            "ok": False,
            "verified": install["verified"],
            "synced": bool(cache),
            "total": 0,
            "filtered": 0,
            "page": 1,
            "pageSize": page_size,
            "totalPages": 1,
            "items": [],
        }

    verified_set = set(str(p).replace("\\", "/") for p in cache.get("verifiedPaths", []))
    char_spec_map = {
        str(c.get("characterId") or ""): c.get("standSpec")
        for c in cache.get("characters", [])
        if isinstance(c, dict) and isinstance(c.get("standSpec"), dict)
    }
    raw_cat = _load_raw_catalog()
    fav_set = set(get_favorites(story_id)["assetIds"])
    story_chars = _load_story_characters(story_id)
    q_low = (q or "").strip().lower()
    fav_only = favorite in ("true", "1")

    items_all = []
    for entry in raw_cat.get("assets", []):
        sp = str(entry.get("storagePath") or "").replace("\\", "/")
        if sp not in verified_set:
            continue
        ann = _annotate_item(entry, fav_set, story_chars)
        ann["officialVerified"] = True
        ann["previewable"] = True
        if ann.get("assetType") == "character_stand" and not ann.get("standSpec"):
            cid = str(ann.get("characterId") or "")
            if cid in char_spec_map:
                ann["standSpec"] = char_spec_map[cid]
        items_all.append(ann)

    filtered = []
    for it in items_all:
        if asset_type and it.get("assetType") != asset_type:
            continue
        if character and it.get("characterId") != character:
            continue
        if fav_only and it.get("assetId") not in fav_set:
            continue
        if q_low:
            hay = " ".join(str(it.get(k) or "") for k in ("assetId", "storagePath", "characterId", "characterName", "costume", "expression")).lower()
            if q_low not in hay:
                continue
        filtered.append(it)

    filtered.sort(key=lambda x: str(x.get("assetId") or ""))
    ps = max(1, min(200, int(page_size or 40)))
    total_pages = max(1, (len(filtered) + ps - 1) // ps)
    pg = max(1, min(total_pages, int(page or 1)))
    start = (pg - 1) * ps
    return {
        "ok": True,
        "verified": True,
        "synced": True,
        "syncedAt": cache.get("syncedAt", ""),
        "total": len(items_all),
        "filtered": len(filtered),
        "page": pg,
        "pageSize": ps,
        "totalPages": total_pages,
        "items": filtered[start:start + ps],
    }


def list_official_characters() -> dict[str, Any]:
    cache = load_official_cache()
    if not cache:
        return {"ok": False, "synced": False, "characters": []}
    return {
        "ok": True,
        "synced": True,
        "syncedAt": cache.get("syncedAt", ""),
        "characters": cache.get("characters", []),
    }


def get_official_character_detail(character_id: str) -> dict[str, Any] | None:
    cache = load_official_cache()
    if not cache:
        return None
    for ch in cache.get("characters", []):
        if ch.get("characterId") == character_id:
            costumes = [
                {
                    "costume": d,
                    "source": "official_verified",
                    "expressions": [{"expression": f, "verificationStatus": "official_verified"} for f in ch.get("faces", [])],
                }
                for d in ch.get("dresses", [])
            ]
            return {
                "characterId": ch["characterId"],
                "characterName": ch["characterName"],
                "officialVerified": True,
                "verificationStatus": "official_verified",
                "dresses": ch.get("dresses", []),
                "faces": ch.get("faces", []),
                "costumes": costumes,
                "storyStand": ch.get("standSpec"),
                "standSpec": ch.get("standSpec"),
            }
    return None
