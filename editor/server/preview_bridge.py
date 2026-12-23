"""Controlled KiriKiriZ Runtime Preview Bridge (Stage 5-3).

Communicates strictly via ephemeral %TEMP%/SenrenBankaEditorPreview/ IPC.
Converts ephemeral BMP frames to in-memory PNG bytes and immediately deletes temp BMPs.
NEVER unpacks, copies, or stores official XP3 assets inside the editor or git repository.
Strictly blocks `metadata_only` assets with PreviewBlockedError (HTTP 422).
"""
from __future__ import annotations

import atexit
import base64
import hashlib
import io
import json
import os
import re
import shutil
import struct
import subprocess
import tempfile
import threading
import time
import uuid
from collections import OrderedDict
from pathlib import Path
from typing import Any

from PIL import Image

from .asset_api import _load_raw_catalog
from .config import MOD_ROOT, PREVIEW_IPC_DIR, PROJECT_ROOT, UTF8_BOM
from .official_assets import (
    get_cfu_path,
    get_fallback_stand_spec,
    get_mod_status,
    get_official_stand_spec,
    hidden_subprocess_kwargs,
    is_game_process_running,
    is_path_in_official_cache,
    set_mod_enabled,
    verify_official_game_installation,
)

STATUS_FILE = "bridge_status.json"
REQUEST_FILE = "request.json"
RESPONSE_FILE = "response.json"
HEARTBEAT_MAX_AGE_SEC = 10.0
DEFAULT_TIMEOUT_SEC = 12.0
MAX_CACHED_FRAMES = 1024
_STATUS_CACHE_TTL_SEC = 1.0

_ipc_lock = threading.Lock()
_boot_lock = threading.Lock()
_waiters_lock = threading.Lock()
_interactive_waiters = 0
_prewarm_started = False
_prewarm_stop = threading.Event()
_status_cache: tuple[float, dict[str, Any]] | None = None
_frame_cache: OrderedDict[str, tuple[bytes, str]] = OrderedDict()
_image_key_cache: OrderedDict[str, dict[str, Any]] = OrderedDict()
_thumb_cache: OrderedDict[str, dict[str, Any]] = OrderedDict()
_stage_key_cache: OrderedDict[str, tuple[str, int, int]] = OrderedDict()
_boot_state: dict[str, Any] = {
    "state": "offline",   # offline | starting | online | waiting_game | game_running_no_bridge | unavailable | error
    "startedAt": 0.0,
    "lastError": "",
    "cfuRestored": True,
    "preBridgeModEnabled": True,
}
_we_started_bridge = False


class PreviewBlockedError(ValueError):
    """Raised when attempting to preview a metadata_only (unverified) official asset."""

    def __init__(self, message: str, code: str = "METADATA_ONLY_PREVIEW_BLOCKED") -> None:
        super().__init__(message)
        self.code = code


def ensure_ipc_dir() -> Path:
    PREVIEW_IPC_DIR.mkdir(parents=True, exist_ok=True)
    # Write path hint so run_preview_bridge.tjs discovers %TEMP%/SenrenBankaEditorPreview/ automatically
    hint = MOD_ROOT / "config" / "preview_ipc_dir.txt"
    try:
        hint.parent.mkdir(parents=True, exist_ok=True)
        norm = PREVIEW_IPC_DIR.as_posix().rstrip("/") + "/"
        hint.write_bytes(b"\xff\xfe" + norm.encode("utf-16-le"))
    except OSError:
        pass
    return PREVIEW_IPC_DIR


def _read_bridge_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        raw = path.read_bytes()
        if raw.startswith(b"\xff\xfe"):
            text = raw[2:].decode("utf-16-le")
        elif raw.startswith(UTF8_BOM):
            text = raw[3:].decode("utf-8")
        else:
            text = raw.decode("utf-8", errors="replace")
        text = text.strip()
        if not text:
            return None
        data = json.loads(text)
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return None


def _write_request(payload: dict[str, Any]) -> None:
    ensure_ipc_dir()
    req_path = PREVIEW_IPC_DIR / REQUEST_FILE
    tmp_path = PREVIEW_IPC_DIR / (REQUEST_FILE + ".tmp")
    raw = UTF8_BOM + json.dumps(payload, ensure_ascii=False).encode("utf-8")
    with open(tmp_path, "wb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp_path, req_path)


def _effective_pimg_diff(storage_path: str, requested_diff: str = "") -> str:
    """Return explicit diff if given; default *_censored.pimg to 'Aa' so full CG base renders instead of floating patch."""
    req = str(requested_diff or "").strip()
    if req:
        return req
    if str(storage_path or "").lower().endswith("_censored.pimg"):
        return "Aa"
    return ""


def get_bridge_status(force: bool = False) -> dict[str, Any]:
    global _status_cache
    now_m = time.monotonic()
    if not force and _status_cache is not None and (now_m - _status_cache[0]) < _STATUS_CACHE_TTL_SEC:
        return dict(_status_cache[1])
    st_path = PREVIEW_IPC_DIR / STATUS_FILE
    data = None
    age = 999.0
    # Brief retry avoids transient race while KiriKiriZ swaps bridge_status.json
    for attempt in range(4):
        if st_path.exists():
            try:
                age = time.time() - st_path.stat().st_mtime
            except OSError:
                age = 999.0
            data = _read_bridge_json(st_path)
            if data and age <= HEARTBEAT_MAX_AGE_SEC and data.get("alive"):
                break
        if attempt < 3:
            time.sleep(0.03)
    if st_path.exists() and data and age <= HEARTBEAT_MAX_AGE_SEC and data.get("alive"):
        res = {
            "online": True,
            "state": "online",
            "mode": str(data.get("mode") or "standalone"),
            "gameRunning": True,
            "ipcDir": str(PREVIEW_IPC_DIR),
            "ageSec": round(age, 2),
            "engineVersion": data.get("engineVersion", ""),
            "resolution": data.get("resolution", ""),
            "stageCapable": bool(data.get("stageCapable")),
            "batchCapable": bool(data.get("batchCapable")),
            "reqCount": data.get("reqCount", 0),
            "audio": data.get("audio"),
        }
        _status_cache = (now_m, res)
        return dict(res)
    _status_cache = None
    game_running = is_game_process_running()
    if not st_path.exists() or not data:
        return {
            "online": False,
            "mode": "",
            "gameRunning": game_running,
            "ipcDir": str(PREVIEW_IPC_DIR),
            "reason": (
                "检测到《千恋＊万花》正在后台运行，正在等待桥接自动连接..."
                if game_running
                else "KiriKiriZ 预览桥接未启动。在后台运行已启用 MOD 的游戏将自动连接。"
            ),
            "audio": None,
        }
    return {
        "online": False,
        "mode": "",
        "gameRunning": game_running,
        "ipcDir": str(PREVIEW_IPC_DIR),
        "ageSec": round(age, 2),
        "reason": "KiriKiriZ 预览桥接心跳已超时或已关闭。",
        "audio": data.get("audio") if isinstance(data, dict) else None,
    }


def _restore_normal_cfu() -> bool:
    """Restore senrenbanka.cfu to its pre-bridge state (normal MOD enabled or original disabled)."""
    enable_ps1 = PROJECT_ROOT / "enable_mod.ps1"
    normal_startup = MOD_ROOT / "bootstrap" / "startup.tjs"
    cfu_path = get_cfu_path()
    if not cfu_path.is_file():
        return False
    if not _boot_state.get("preBridgeModEnabled", True):
        res = set_mod_enabled(False)
        if res.get("ok"):
            _boot_state["cfuRestored"] = True
            return True
        return False
    if not enable_ps1.is_file() or not normal_startup.is_file():
        return False
    try:
        subprocess.run(
            [
                "powershell", "-NoProfile", "-WindowStyle", "Hidden", "-ExecutionPolicy", "Bypass", "-File", str(enable_ps1),
                "-StartupScript", str(normal_startup),
                "-CfuPath", str(cfu_path),
            ],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=15,
            check=False,
            **hidden_subprocess_kwargs(),
        )
        _boot_state["cfuRestored"] = True
        return True
    except Exception:
        return False


def _watch_boot_and_restore_cfu() -> None:
    """Poll until the background KiriKiriZ engine comes online, then restore senrenbanka.cfu immediately."""
    deadline = time.time() + 50.0
    while time.time() < deadline:
        st = get_bridge_status()
        if st.get("online"):
            _boot_state["state"] = "online"
            _boot_state["lastError"] = ""
            _restore_normal_cfu()
            return
        time.sleep(0.6)
    _boot_state["state"] = "error"
    _boot_state["lastError"] = "等待正版《千恋＊万花》后台渲染引擎启动超时（50s），请确认 Steam 已登录。"
    _restore_normal_cfu()


def ensure_bridge_running(allow_launch: bool = True) -> dict[str, Any]:
    """Attach automatically to any running background game, or optionally launch the background engine."""
    global _we_started_bridge
    ensure_ipc_dir()
    st = get_bridge_status()
    if st.get("online"):
        _boot_state["state"] = "online"
        _boot_state["lastError"] = ""
        return {
            "ok": True,
            "online": True,
            "state": "online",
            "mode": st.get("mode", "standalone"),
            "gameRunning": True,
            "engineVersion": st.get("engineVersion", ""),
            "stageCapable": st.get("stageCapable", False),
        }

    # If the game is already running in the background, wait briefly for its passive watcher to attach — never launch a duplicate Steam instance!
    if st.get("gameRunning"):
        deadline = time.time() + 3.0
        while time.time() < deadline:
            time.sleep(0.3)
            st2 = get_bridge_status()
            if st2.get("online"):
                _boot_state["state"] = "online"
                _boot_state["lastError"] = ""
                return {
                    "ok": True,
                    "online": True,
                    "state": "online",
                    "mode": st2.get("mode", "embedded"),
                    "gameRunning": True,
                    "engineVersion": st2.get("engineVersion", ""),
                    "stageCapable": st2.get("stageCapable", False),
                }
        reason = "检测到《千恋＊万花》正在后台运行，但当前进程未加载 MOD 桥接。请在设置中启用 MOD 并重启游戏，或先关闭游戏后由编辑器自动拉起。"
        _boot_state["state"] = "game_running_no_bridge"
        _boot_state["lastError"] = reason
        return {
            "ok": False,
            "online": False,
            "state": "game_running_no_bridge",
            "gameRunning": True,
            "reason": reason,
        }

    if not allow_launch:
        reason = "等待后台运行《千恋＊万花》（已关闭自动拉起引擎，启动游戏后将自动连接）。"
        _boot_state["state"] = "waiting_game"
        _boot_state["lastError"] = ""
        return {
            "ok": True,
            "online": False,
            "state": "waiting_game",
            "gameRunning": False,
            "reason": reason,
        }

    install = verify_official_game_installation()
    if not install["verified"] or not install["cfuExists"]:
        _boot_state["state"] = "unavailable"
        reason = install["reason"] or "未找到官方 senrenbanka.cfu 配置文件（请先通过 Steam 正常启动一次游戏）。"
        _boot_state["lastError"] = reason
        return {"ok": False, "online": False, "state": "unavailable", "reason": reason, "install": install}

    with _boot_lock:
        if _boot_state["state"] == "starting" and (time.time() - _boot_state["startedAt"]) < 55.0:
            return {"ok": True, "online": False, "state": "starting", "reason": "正在自动启动正版《千恋＊万花》实机渲染引擎..."}

        ensure_ipc_dir()
        _boot_state["preBridgeModEnabled"] = (get_mod_status().get("mode") != "disabled")
        enable_ps1 = PROJECT_ROOT / "enable_mod.ps1"
        bridge_tjs = MOD_ROOT / "diagnostics" / "run_preview_bridge.tjs"
        cfu_path = get_cfu_path()
        if not enable_ps1.is_file() or not bridge_tjs.is_file():
            return {"ok": False, "online": False, "state": "unavailable", "reason": "缺少 enable_mod.ps1 或 run_preview_bridge.tjs。"}

        proc = subprocess.run(
            [
                "powershell", "-NoProfile", "-WindowStyle", "Hidden", "-ExecutionPolicy", "Bypass", "-File", str(enable_ps1),
                "-StartupScript", str(bridge_tjs),
                "-CfuPath", str(cfu_path),
            ],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
            **hidden_subprocess_kwargs(),
        )
        if proc.returncode != 0:
            _boot_state["state"] = "error"
            _boot_state["lastError"] = proc.stderr or proc.stdout or "切换引导配置失败"
            return {"ok": False, "online": False, "state": "error", "reason": _boot_state["lastError"]}

        _boot_state["cfuRestored"] = False
        _boot_state["state"] = "starting"
        _boot_state["startedAt"] = time.time()
        _boot_state["lastError"] = ""
        _we_started_bridge = True

        try:
            if hasattr(os, "startfile"):
                os.startfile("steam://rungameid/1144400")  # type: ignore[attr-defined]
            else:
                return {"ok": False, "online": False, "state": "unavailable", "reason": "当前操作系统不支持 Steam 协议自动启动。"}
        except OSError as exc:
            _restore_normal_cfu()
            _boot_state["state"] = "error"
            _boot_state["lastError"] = str(exc)
            return {"ok": False, "online": False, "state": "error", "reason": str(exc)}

        t = threading.Thread(target=_watch_boot_and_restore_cfu, daemon=True)
        t.start()
        return {"ok": True, "online": False, "state": "starting", "reason": "已自动拉起正版《千恋＊万花》后台实机渲染引擎..."}


def get_boot_state() -> dict[str, Any]:
    st = get_bridge_status()
    if st.get("online"):
        _boot_state["state"] = "online"
        _boot_state["lastError"] = ""
    elif _boot_state["state"] == "online":
        _boot_state["state"] = "offline"
    return {
        "online": bool(st.get("online")),
        "mode": st.get("mode", ""),
        "gameRunning": bool(st.get("gameRunning")),
        "state": "online" if st.get("online") else _boot_state["state"],
        "reason": "" if st.get("online") else (_boot_state["lastError"] or st.get("reason", "")),
        "stageCapable": bool(st.get("stageCapable")),
        "engineVersion": st.get("engineVersion", ""),
        "cfuRestored": _boot_state["cfuRestored"],
    }


def _send_and_wait(payload: dict[str, Any], timeout_sec: float = DEFAULT_TIMEOUT_SEC, priority: bool = True) -> dict[str, Any]:
    global _interactive_waiters, _status_cache
    req_id = uuid.uuid4().hex[:12]
    payload = {**payload, "reqId": req_id}
    resp_path = PREVIEW_IPC_DIR / RESPONSE_FILE

    if priority:
        with _waiters_lock:
            _interactive_waiters += 1
    try:
        while not priority:
            with _waiters_lock:
                if _interactive_waiters == 0:
                    break
            time.sleep(0.02)

        with _ipc_lock:
            if resp_path.exists():
                try:
                    resp_path.unlink()
                except OSError:
                    pass
            _write_request(payload)

            deadline = time.time() + timeout_sec
            while time.time() < deadline:
                data = _read_bridge_json(resp_path)
                if data and str(data.get("reqId")) == req_id:
                    try:
                        resp_path.unlink()
                    except OSError:
                        pass
                    return data
                time.sleep(0.005)
    finally:
        if priority:
            with _waiters_lock:
                _interactive_waiters = max(0, _interactive_waiters - 1)

    _status_cache = None
    return {"ok": False, "code": "BRIDGE_TIMEOUT", "error": f"等待 KiriKiriZ 预览桥接响应超时 ({timeout_sec}s)"}


def _cache_frame(img_bytes: bytes, mime: str = "image/png") -> str:
    token = uuid.uuid4().hex
    _frame_cache[token] = (img_bytes, mime)
    _frame_cache.move_to_end(token)
    while len(_frame_cache) > MAX_CACHED_FRAMES:
        _frame_cache.popitem(last=False)
    return token


def get_frame_bytes(token: str) -> tuple[bytes, str] | None:
    if not token or "/" in token or ".." in token:
        return None
    item = _frame_cache.get(token)
    if item:
        _frame_cache.move_to_end(token)
    return item


def _decode_bmp32_rgba(bmp_bytes: bytes) -> Image.Image | None:
    """Decode KiriKiriZ 32-bit BGRA BMP directly so real alpha transparency is preserved."""
    if len(bmp_bytes) < 54 or bmp_bytes[:2] != b"BM":
        return None
    bf_off = struct.unpack_from("<I", bmp_bytes, 10)[0]
    bi_w, bi_h, _planes, bi_bpp = struct.unpack_from("<iiHH", bmp_bytes, 18)
    if bi_bpp != 32 or bi_w <= 0 or bi_h == 0:
        return None
    height = abs(bi_h)
    needed = bf_off + bi_w * height * 4
    if len(bmp_bytes) < needed:
        return None
    raw_px = bmp_bytes[bf_off:needed]
    img = Image.frombytes("RGBA", (bi_w, height), raw_px, "raw", "BGRA")
    if bi_h > 0:
        img = img.transpose(Image.FLIP_TOP_BOTTOM)
    return img


def _convert_ephemeral_bmp_to_png(bmp_path: Path, prefer_jpeg: bool = False) -> tuple[bytes, int, int, bool, float, str]:
    """Read temp BMP written by KiriKiriZ, encode PNG (or fast JPEG for opaque thumbs), ALWAYS delete temp BMP."""
    try:
        raw_bytes = bmp_path.read_bytes()
        decoded_32 = _decode_bmp32_rgba(raw_bytes)
        if decoded_32 is not None:
            out_img = decoded_32
            alpha_band = out_img.getchannel("A")
            hist = alpha_band.histogram()
            total_px = max(1, out_img.width * out_img.height)
            trans_px = sum(hist[:245])
            has_alpha = trans_px > 0
            transparent_ratio = round(trans_px / total_px, 4)
        else:
            with Image.open(io.BytesIO(raw_bytes)) as img:
                has_alpha = img.mode in ("RGBA", "LA")
                transparent_ratio = 0.0
                if has_alpha:
                    alpha_band = img.getchannel("A")
                    hist = alpha_band.histogram()
                    total_px = max(1, img.width * img.height)
                    trans_px = sum(hist[:245])
                    transparent_ratio = round(trans_px / total_px, 4)
                    out_img = img.copy()
                else:
                    out_img = img.convert("RGB")
        buf = io.BytesIO()
        if prefer_jpeg and not has_alpha:
            rgb_img = out_img.convert("RGB") if out_img.mode != "RGB" else out_img
            rgb_img.save(buf, format="JPEG", quality=82, optimize=False)
            return buf.getvalue(), out_img.width, out_img.height, False, 0.0, "image/jpeg"
        out_img.save(buf, format="PNG", compress_level=1, optimize=False)
        return buf.getvalue(), out_img.width, out_img.height, has_alpha, transparent_ratio, "image/png"
    finally:
        # ALWAYS delete ephemeral BMP so official assets never linger on disk
        try:
            if bmp_path.exists():
                bmp_path.unlink()
        except OSError:
            pass


def _crop_ephemeral_sheet_to_jpegs(
    sheet_path: Path,
    results: list[dict[str, Any]],
    cell_w: int,
    cell_h: int,
) -> dict[str, tuple[bytes, int, int, int, int]]:
    """Open ephemeral contact sheet BMP once, crop JPEG cells in memory, ALWAYS delete temp sheet BMP."""
    out: dict[str, tuple[bytes, int, int, int, int]] = {}
    try:
        raw_bytes = sheet_path.read_bytes()
        decoded_32 = _decode_bmp32_rgba(raw_bytes)
        if decoded_32 is not None:
            sheet_img = decoded_32.convert("RGB")
        else:
            with Image.open(io.BytesIO(raw_bytes)) as img:
                sheet_img = img.convert("RGB")
        for r in results:
            if not isinstance(r, dict) or not r.get("ok"):
                continue
            aid = str(r.get("id") or "")
            if not aid:
                continue
            col = int(r.get("col") or 0)
            row = int(r.get("row") or 0)
            x0 = col * cell_w
            y0 = row * cell_h
            x1 = min(sheet_img.width, x0 + cell_w)
            y1 = min(sheet_img.height, y0 + cell_h)
            if x1 <= x0 or y1 <= y0:
                continue
            cell = sheet_img.crop((x0, y0, x1, y1))
            buf = io.BytesIO()
            cell.save(buf, format="JPEG", quality=82, optimize=False)
            out[aid] = (buf.getvalue(), cell.width, cell.height, int(r.get("origW") or cell.width), int(r.get("origH") or cell.height))
    finally:
        try:
            if sheet_path.exists():
                sheet_path.unlink()
        except OSError:
            pass
    return out


def request_image_preview(
    asset: dict[str, Any],
    options: dict[str, Any] | None = None,
    official_verified: bool = False,
    priority: bool = True,
) -> dict[str, Any]:
    opts = options or {}
    vs = asset.get("verificationStatus") or "metadata_only"

    st = get_bridge_status()
    if not st["online"]:
        allowed_via_official = (
            bool(official_verified)
            and verify_official_game_installation()["verified"]
            and is_path_in_official_cache(str(asset.get("storagePath") or ""))
        )
        if vs == "metadata_only" and not allowed_via_official:
            raise PreviewBlockedError(
                f"素材 '{asset.get('assetId')}' 仅索引未实机验证 (metadata_only)，禁止发起预览。"
            )
        return {
            "ok": False,
            "bridgeOnline": False,
            "code": "BRIDGE_OFFLINE",
            "verificationStatus": vs,
            "reason": st["reason"],
        }

    eff_diff = _effective_pimg_diff(str(asset.get("storagePath") or ""), str(opts.get("diff") or ""))
    prefer_jpeg = bool(opts.get("thumbJpeg"))
    # Bridge is ONLINE: unconditionally unlock full read-only access to all official assets!
    cache_key = hashlib.sha1(
        json.dumps(
            {
                "id": asset.get("assetId", ""),
                "path": asset.get("storagePath", ""),
                "type": asset.get("assetType", ""),
                "diff": eff_diff,
                "opts": opts,
            },
            ensure_ascii=False,
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()
    cached = _image_key_cache.get(cache_key)
    if cached and get_frame_bytes(str(cached.get("token") or "")) is not None:
        _image_key_cache.move_to_end(cache_key)
        return {**cached, "cached": True, "bridgeOnline": True}

    atype = asset.get("assetType")
    if atype == "character_stand":
        stand_spec = opts.get("standSpec") or asset.get("standSpec")
        if not isinstance(stand_spec, dict) or not stand_spec.get("infoFile"):
            stand_spec = get_fallback_stand_spec(str(asset.get("characterId") or ""))
        if not isinstance(stand_spec, dict) or not stand_spec.get("infoFile"):
            return {
                "ok": False,
                "bridgeOnline": True,
                "code": "MISSING_STAND_SPEC",
                "verificationStatus": vs,
                "reason": "该角色立绘缺少 infoFile/layoutFile 合成参数。",
            }
        spec_payload = {
            "infoFile": stand_spec.get("infoFile", ""),
            "layoutFile": stand_spec.get("layoutFile", ""),
            "partPrefix": stand_spec.get("partPrefix", ""),
            "costume": opts.get("costume") or asset.get("costume") or stand_spec.get("defaultDress") or "巫女服",
            "face": opts.get("face") or asset.get("expression") or stand_spec.get("defaultFace") or "01",
            "diff": int(opts.get("diff") or stand_spec.get("defaultDiff") or 1),
            "baseScale": float(opts.get("baseScale") or stand_spec.get("baseScale") or 0.78),
        }
        if spec_payload["costume"] == "all_info_txt":
            spec_payload["costume"] = stand_spec.get("defaultDress") or "巫女服"
        if spec_payload["face"] == "all_info_txt":
            spec_payload["face"] = stand_spec.get("defaultFace") or "01"
        resp = _send_and_wait({"action": "render_stand", "standSpec": spec_payload}, priority=priority)
    else:
        resp = _send_and_wait({
            "action": "render_image",
            "storagePath": asset.get("storagePath", ""),
            "diff": eff_diff,
            "maxW": int(opts.get("maxW") or 1280),
            "maxH": int(opts.get("maxH") or 720),
        }, priority=priority)

    if not resp.get("ok"):
        return {
            "ok": False,
            "bridgeOnline": True,
            "code": resp.get("code", "BRIDGE_RENDER_ERROR"),
            "verificationStatus": vs,
            "reason": resp.get("error", "KiriKiriZ 渲染失败"),
        }

    bmp_path = Path(str(resp.get("outFile") or ""))
    if not bmp_path.exists():
        return {
            "ok": False,
            "bridgeOnline": True,
            "code": "MISSING_TEMP_FRAME",
            "verificationStatus": vs,
            "reason": "KiriKiriZ 未生成临时预览帧。",
        }

    img_bytes, w, h, has_alpha, trans_ratio, mime = _convert_ephemeral_bmp_to_png(bmp_path, prefer_jpeg=prefer_jpeg)
    token = _cache_frame(img_bytes, mime=mime)
    out = {
        "ok": True,
        "bridgeOnline": True,
        "token": token,
        "url": f"/api/assets/preview/frame/{token}",
        "width": w,
        "height": h,
        "origWidth": resp.get("origWidth") or w,
        "origHeight": resp.get("origHeight") or h,
        "hasAlpha": has_alpha,
        "transparentRatio": trans_ratio,
        "sourceFormat": resp.get("format", ""),
        "verificationStatus": "official_verified",
    }
    _image_key_cache[cache_key] = out
    _image_key_cache.move_to_end(cache_key)
    while len(_image_key_cache) > MAX_CACHED_FRAMES:
        _image_key_cache.popitem(last=False)
    return out


def _store_thumb_cache(cache_key: str, entry: dict[str, Any]) -> None:
    _thumb_cache[cache_key] = entry
    _thumb_cache.move_to_end(cache_key)
    while len(_thumb_cache) > MAX_CACHED_FRAMES:
        _thumb_cache.popitem(last=False)


def request_thumbnails_batch(
    assets: list[dict[str, Any]],
    max_w: int = 240,
    max_h: int = 135,
    story_id: str = "",
    interactive: bool = True,
) -> dict[str, Any]:
    """Batch-render official image thumbnails via contact sheet (when batchCapable) or fast single-load fallback."""
    t0 = time.perf_counter()
    st = get_bridge_status()
    if not st.get("online"):
        return {
            "ok": False,
            "bridgeOnline": False,
            "code": "BRIDGE_OFFLINE",
            "reason": st.get("reason", "KiriKiriZ 预览桥接未启动。"),
            "items": {},
        }

    cw = max(64, min(480, int(max_w or 240)))
    ch = max(36, min(270, int(max_h or 135)))
    items_out: dict[str, Any] = {}
    sheet_misses: list[dict[str, Any]] = []
    single_misses: list[dict[str, Any]] = []
    cache_hits = 0
    rendered = 0
    batch_mode = "sheet" if st.get("batchCapable") else "single_fallback"

    for asset in assets:
        if not isinstance(asset, dict):
            continue
        aid = str(asset.get("assetId") or "")
        atype = str(asset.get("assetType") or "")
        if not aid or atype not in ("background", "cg", "character_stand"):
            continue
        tkey = f"{aid}|{cw}|{ch}"
        cached = _thumb_cache.get(tkey)
        if cached and get_frame_bytes(str(cached.get("token") or "")) is not None:
            _thumb_cache.move_to_end(tkey)
            items_out[aid] = {**cached, "cached": True}
            cache_hits += 1
            continue
        if atype in ("background", "cg") and st.get("batchCapable"):
            sheet_misses.append(asset)
        else:
            single_misses.append(asset)

    # Render background/CG misses using single contact-sheet IPC per chunk of 12
    for i in range(0, len(sheet_misses), 12):
        if _prewarm_stop.is_set() and not interactive:
            break
        chunk = sheet_misses[i:i + 12]
        req_items = [
            {
                "id": str(a.get("assetId") or ""),
                "storagePath": str(a.get("storagePath") or ""),
                "diff": _effective_pimg_diff(str(a.get("storagePath") or ""), ""),
            }
            for a in chunk
        ]
        resp = _send_and_wait(
            {
                "action": "render_thumb_sheet",
                "items": req_items,
                "cellW": cw,
                "cellH": ch,
                "cols": 4,
            },
            timeout_sec=20.0,
            priority=interactive,
        )
        if resp.get("ok") and resp.get("sheetFile"):
            sheet_path = Path(str(resp["sheetFile"]))
            if sheet_path.exists():
                cropped = _crop_ephemeral_sheet_to_jpegs(
                    sheet_path,
                    resp.get("results") if isinstance(resp.get("results"), list) else [],
                    int(resp.get("cellW") or cw),
                    int(resp.get("cellH") or ch),
                )
                for a in chunk:
                    aid = str(a.get("assetId") or "")
                    cell_data = cropped.get(aid)
                    if not cell_data:
                        continue
                    jpg_bytes, w, h, ow, oh = cell_data
                    tok = _cache_frame(jpg_bytes, mime="image/jpeg")
                    durl = "data:image/jpeg;base64," + base64.b64encode(jpg_bytes).decode("ascii")
                    entry = {
                        "ok": True,
                        "token": tok,
                        "url": f"/api/assets/preview/frame/{tok}",
                        "dataUrl": durl,
                        "width": w,
                        "height": h,
                        "origWidth": ow,
                        "origHeight": oh,
                        "hasAlpha": False,
                    }
                    _store_thumb_cache(f"{aid}|{cw}|{ch}", entry)
                    items_out[aid] = {**entry, "cached": False}
                    rendered += 1
        else:
            single_misses.extend(chunk)

    for a in single_misses:
        if _prewarm_stop.is_set() and not interactive:
            break
        aid = str(a.get("assetId") or "")
        atype = str(a.get("assetType") or "")
        res = request_image_preview(
            a,
            options={"maxW": cw, "maxH": ch, "thumbJpeg": (atype != "character_stand")},
            official_verified=True,
            priority=interactive,
        )
        if res.get("ok") and res.get("token"):
            frame = get_frame_bytes(str(res["token"]))
            durl = ""
            if frame is not None:
                raw_b, mime = frame
                durl = f"data:{mime};base64," + base64.b64encode(raw_b).decode("ascii")
            entry = {
                "ok": True,
                "token": res["token"],
                "url": res["url"],
                "dataUrl": durl,
                "width": res.get("width", cw),
                "height": res.get("height", ch),
                "origWidth": res.get("origWidth", cw),
                "origHeight": res.get("origHeight", ch),
                "hasAlpha": bool(res.get("hasAlpha")),
            }
            _store_thumb_cache(f"{aid}|{cw}|{ch}", entry)
            items_out[aid] = {**entry, "cached": bool(res.get("cached"))}
            if not res.get("cached"):
                rendered += 1

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    return {
        "ok": True,
        "bridgeOnline": True,
        "batchMode": batch_mode,
        "elapsedMs": elapsed_ms,
        "cacheHits": cache_hits,
        "rendered": rendered,
        "items": items_out,
    }


def _prewarm_loop() -> None:
    """Silently warm CG + background thumbnails into RAM once bridge connects, yielding to interactive UI requests."""
    while not _prewarm_stop.is_set():
        st = get_bridge_status()
        if st.get("online"):
            break
        _prewarm_stop.wait(1.5)
    if _prewarm_stop.is_set():
        return
    try:
        cat = _load_raw_catalog()
        all_assets = cat.get("assets", [])
        cgs = [a for a in all_assets if a.get("assetType") == "cg"]
        bgs = [a for a in all_assets if a.get("assetType") == "background"]
        ordered = cgs + bgs
        for i in range(0, len(ordered), 6):
            if _prewarm_stop.is_set():
                return
            if not get_bridge_status().get("online"):
                return
            chunk = ordered[i:i + 6]
            request_thumbnails_batch(chunk, max_w=240, max_h=135, interactive=False)
            _prewarm_stop.wait(0.05)
    except Exception:
        pass


def start_background_prewarm() -> None:
    """Start the idempotent background thumbnail pre-warmer (only called from server.py main())."""
    global _prewarm_started
    if _prewarm_started:
        return
    _prewarm_started = True
    _prewarm_stop.clear()
    t = threading.Thread(target=_prewarm_loop, name="scm-thumb-prewarm", daemon=True)
    t.start()


def stop_background_prewarm() -> None:
    _prewarm_stop.set()


def request_stage_preview(stage_payload: dict[str, Any]) -> dict[str, Any]:
    """Render a full 16:9 authentic KiriKiriZ stage frame (background + stands + official UI + font)."""
    st = get_bridge_status()
    if not st["online"]:
        return {
            "ok": False,
            "bridgeOnline": False,
            "state": _boot_state["state"],
            "code": "BRIDGE_OFFLINE",
            "reason": st["reason"],
        }
    if not st.get("stageCapable"):
        return {
            "ok": False,
            "bridgeOnline": True,
            "code": "BRIDGE_NO_STAGE_SUPPORT",
            "reason": "当前运行的渲染桥接版本较旧，不支持整帧实机渲染。",
        }

    # Ensure *_censored.pimg scenes also pass default diff='Aa' in stage render
    eff_stage = dict(stage_payload)
    sc = eff_stage.get("scene")
    if isinstance(sc, dict) and sc.get("src"):
        eff_diff = _effective_pimg_diff(str(sc.get("src") or ""), str(sc.get("diff") or ""))
        if eff_diff != str(sc.get("diff") or ""):
            eff_stage["scene"] = {**sc, "diff": eff_diff}

    norm_json = json.dumps(eff_stage, ensure_ascii=False, sort_keys=True)
    cache_key = hashlib.sha1(norm_json.encode("utf-8")).hexdigest()
    cached = _stage_key_cache.get(cache_key)
    if cached:
        tok, w, h = cached
        if get_frame_bytes(tok) is not None:
            _stage_key_cache.move_to_end(cache_key)
            return {
                "ok": True,
                "bridgeOnline": True,
                "cached": True,
                "token": tok,
                "url": f"/api/assets/preview/frame/{tok}",
                "width": w,
                "height": h,
                "engine": "KiriKiriZ",
            }

    resp = _send_and_wait({"action": "render_stage", "stage": eff_stage}, timeout_sec=15.0)
    if not resp.get("ok"):
        return {
            "ok": False,
            "bridgeOnline": True,
            "code": resp.get("code", "STAGE_RENDER_ERROR"),
            "reason": resp.get("error", "KiriKiriZ 实机整帧渲染失败"),
        }

    bmp_path = Path(str(resp.get("outFile") or ""))
    if not bmp_path.exists():
        return {
            "ok": False,
            "bridgeOnline": True,
            "code": "MISSING_TEMP_FRAME",
            "reason": "KiriKiriZ 未生成临时整帧 BMP。",
        }

    png_bytes, w, h, _has_alpha, _ratio, mime = _convert_ephemeral_bmp_to_png(bmp_path, prefer_jpeg=False)
    token = _cache_frame(png_bytes, mime=mime)
    _stage_key_cache[cache_key] = (token, w, h)
    _stage_key_cache.move_to_end(cache_key)
    while len(_stage_key_cache) > MAX_CACHED_FRAMES:
        _stage_key_cache.popitem(last=False)

    return {
        "ok": True,
        "bridgeOnline": True,
        "cached": False,
        "token": token,
        "url": f"/api/assets/preview/frame/{token}",
        "width": w,
        "height": h,
        "engine": "KiriKiriZ",
    }


def request_scan_official_assets(paths: list[str], char_defs: list[dict[str, str]]) -> dict[str, Any]:
    st = get_bridge_status()
    if not st["online"]:
        return {"ok": False, "code": "BRIDGE_OFFLINE", "error": st["reason"]}
    return _send_and_wait(
        {"action": "scan_official_assets", "paths": paths, "charDefs": char_defs},
        timeout_sec=25.0,
    )


def request_audio_preview(
    action: str,
    asset: dict[str, Any] | None = None,
    params: dict[str, Any] | None = None,
    official_verified: bool = False,
) -> dict[str, Any]:
    p = params or {}
    allowed = {"play", "pause", "resume", "stop", "volume", "seek", "status"}
    if action not in allowed:
        raise ValueError(f"Unsupported audio preview action: {action}")

    st = get_bridge_status()
    if action == "play":
        if not asset:
            raise ValueError("asset is required for audio play")
        if not st["online"]:
            vs = asset.get("verificationStatus") or "metadata_only"
            allowed_via_official = (
                bool(official_verified)
                and verify_official_game_installation()["verified"]
                and is_path_in_official_cache(str(asset.get("storagePath") or ""))
            )
            if vs == "metadata_only" and not allowed_via_official:
                raise PreviewBlockedError(
                    f"音频素材 '{asset.get('assetId')}' 仅索引未实机验证 (metadata_only)，禁止发起试听。"
                )

    if not st["online"]:
        return {
            "ok": False,
            "bridgeOnline": False,
            "code": "BRIDGE_OFFLINE",
            "reason": st["reason"],
        }

    payload: dict[str, Any] = {"action": f"audio_{action}"}
    if action == "play" and asset:
        payload["storagePath"] = asset.get("storagePath", "")
        payload["volume"] = int(p.get("volume", 75))
        payload["loop"] = 1 if p.get("loop") else 0
    elif action == "volume":
        payload["volume"] = int(p.get("volume", 75))
    elif action == "seek":
        payload["positionMs"] = int(p.get("positionMs", 0))

    resp = _send_and_wait(payload)
    resp["bridgeOnline"] = True
    return resp


def shutdown_bridge() -> dict[str, Any]:
    global _we_started_bridge, _status_cache
    _status_cache = None
    st = get_bridge_status(force=True)
    if not st["online"]:
        if not _boot_state["cfuRestored"]:
            _restore_normal_cfu()
        return {"ok": True, "wasOnline": False}
    # Never close a user's running normal game; detach cleanly instead.
    if st.get("mode") == "embedded":
        _boot_state["state"] = "offline"
        return {"ok": True, "wasOnline": True, "mode": "embedded", "detached": True}
    resp = _send_and_wait({"action": "shutdown"}, timeout_sec=3.0)
    _we_started_bridge = False
    _boot_state["state"] = "offline"
    if not _boot_state["cfuRestored"]:
        _restore_normal_cfu()
    return {"ok": bool(resp.get("ok")), "wasOnline": True, "mode": "standalone"}


def _is_pid_running(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes

            kernel32 = ctypes.windll.kernel32
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
            if not handle:
                return False
            try:
                exit_code = ctypes.c_ulong()
                if kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                    return exit_code.value == 259  # STILL_ACTIVE
                return True
            finally:
                kernel32.CloseHandle(handle)
        except Exception:
            return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def cleanup_stale_ipc_dirs(max_age_sec: float = 3600.0) -> int:
    """Remove abandoned SenrenBankaEditorPreview* temp directories safely."""
    removed = 0
    tmp_root = Path(tempfile.gettempdir())
    now = time.time()
    active_resolved = PREVIEW_IPC_DIR.resolve()
    try:
        entries = list(tmp_root.iterdir())
    except OSError:
        return 0
    for entry in entries:
        if not entry.is_dir() or not entry.name.startswith("SenrenBankaEditorPreview"):
            continue
        try:
            if entry.resolve() == active_resolved:
                continue
        except OSError:
            continue
        should_remove = False
        m = re.match(r"^SenrenBankaEditorPreview_[0-9a-f]{8}_(\d+)$", entry.name)
        if m:
            pid = int(m.group(1))
            if not _is_pid_running(pid):
                should_remove = True
        if not should_remove:
            try:
                if (now - entry.stat().st_mtime) > max_age_sec:
                    should_remove = True
            except OSError:
                pass
        if should_remove:
            shutil.rmtree(entry, ignore_errors=True)
            if not entry.exists():
                removed += 1
    return removed


def cleanup_ipc_dir() -> None:
    global _we_started_bridge
    if _we_started_bridge:
        try:
            st = get_bridge_status()
            if st.get("online") and st.get("mode") != "embedded":
                _send_and_wait({"action": "shutdown"}, timeout_sec=2.0)
        except Exception:
            pass
        _we_started_bridge = False
    if not _boot_state["cfuRestored"]:
        _restore_normal_cfu()
    _frame_cache.clear()
    _image_key_cache.clear()
    _stage_key_cache.clear()
    if PREVIEW_IPC_DIR.exists():
        shutil.rmtree(PREVIEW_IPC_DIR, ignore_errors=True)
    # Remove preview_ipc_dir.txt hint only if it points to our IPC directory
    hint = MOD_ROOT / "config" / "preview_ipc_dir.txt"
    try:
        if hint.exists():
            raw = hint.read_bytes()
            txt = raw[2:].decode("utf-16-le", errors="ignore") if raw.startswith(b"\xff\xfe") else raw.decode("utf-8", errors="ignore")
            norm_ours = PREVIEW_IPC_DIR.as_posix().rstrip("/").lower()
            norm_hint = txt.strip().replace("\\", "/").rstrip("/").lower()
            if norm_hint == norm_ours:
                hint.unlink()
    except OSError:
        pass


atexit.register(cleanup_ipc_dir)
