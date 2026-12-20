"""Controlled KiriKiriZ Runtime Preview Bridge (Stage 5-3).

Communicates strictly via ephemeral %TEMP%/SenrenBankaEditorPreview/ IPC.
Converts ephemeral BMP frames to in-memory PNG bytes and immediately deletes temp BMPs.
NEVER unpacks, copies, or stores official XP3 assets inside the editor or git repository.
Strictly blocks `metadata_only` assets with PreviewBlockedError (HTTP 422).
"""
from __future__ import annotations

import atexit
import io
import json
import os
import re
import shutil
import struct
import tempfile
import threading
import time
import uuid
from collections import OrderedDict
from pathlib import Path
from typing import Any

from PIL import Image

from .config import MOD_ROOT, PREVIEW_IPC_DIR, UTF8_BOM

STATUS_FILE = "bridge_status.json"
REQUEST_FILE = "request.json"
RESPONSE_FILE = "response.json"
HEARTBEAT_MAX_AGE_SEC = 10.0
DEFAULT_TIMEOUT_SEC = 10.0
MAX_CACHED_FRAMES = 24

_ipc_lock = threading.Lock()
_frame_cache: OrderedDict[str, tuple[bytes, str]] = OrderedDict()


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


def get_bridge_status() -> dict[str, Any]:
    ensure_ipc_dir()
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
    if not st_path.exists() or not data:
        return {
            "online": False,
            "ipcDir": str(PREVIEW_IPC_DIR),
            "reason": "KiriKiriZ 预览桥接未启动。请使用 run_preview_bridge.tjs 启动 Steam 正版游戏以启用原版素材实时预览。",
            "audio": None,
        }
    if age > HEARTBEAT_MAX_AGE_SEC or not data.get("alive"):
        return {
            "online": False,
            "ipcDir": str(PREVIEW_IPC_DIR),
            "ageSec": round(age, 2),
            "reason": "KiriKiriZ 预览桥接心跳已超时或已关闭。",
            "audio": data.get("audio") if isinstance(data, dict) else None,
        }
    return {
        "online": True,
        "ipcDir": str(PREVIEW_IPC_DIR),
        "ageSec": round(age, 2),
        "engineVersion": data.get("engineVersion", ""),
        "resolution": data.get("resolution", ""),
        "reqCount": data.get("reqCount", 0),
        "audio": data.get("audio"),
    }


def _send_and_wait(payload: dict[str, Any], timeout_sec: float = DEFAULT_TIMEOUT_SEC) -> dict[str, Any]:
    req_id = uuid.uuid4().hex[:12]
    payload = {**payload, "reqId": req_id}
    resp_path = PREVIEW_IPC_DIR / RESPONSE_FILE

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
            time.sleep(0.05)

    return {"ok": False, "code": "BRIDGE_TIMEOUT", "error": f"等待 KiriKiriZ 预览桥接响应超时 ({timeout_sec}s)"}


def _cache_frame(png_bytes: bytes) -> str:
    token = uuid.uuid4().hex
    _frame_cache[token] = (png_bytes, "image/png")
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


def _convert_ephemeral_bmp_to_png(bmp_path: Path) -> tuple[bytes, int, int, bool, float]:
    """Read temp BMP written by KiriKiriZ, preserve real 32-bit alpha, encode PNG bytes, delete temp BMP."""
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
        out_img.save(buf, format="PNG", optimize=False)
        return buf.getvalue(), out_img.width, out_img.height, has_alpha, transparent_ratio
    finally:
        # ALWAYS delete ephemeral BMP so official assets never linger on disk
        try:
            if bmp_path.exists():
                bmp_path.unlink()
        except OSError:
            pass


def request_image_preview(asset: dict[str, Any], options: dict[str, Any] | None = None) -> dict[str, Any]:
    opts = options or {}
    vs = asset.get("verificationStatus") or "metadata_only"
    if vs == "metadata_only":
        raise PreviewBlockedError(
            f"素材 '{asset.get('assetId')}' 仅索引未实机验证 (metadata_only)，禁止发起预览。"
        )

    st = get_bridge_status()
    if not st["online"]:
        return {
            "ok": False,
            "bridgeOnline": False,
            "code": "BRIDGE_OFFLINE",
            "verificationStatus": vs,
            "reason": st["reason"],
        }

    atype = asset.get("assetType")
    if atype == "character_stand":
        stand_spec = opts.get("standSpec") or asset.get("standSpec")
        if not isinstance(stand_spec, dict) or not stand_spec.get("infoFile"):
            return {
                "ok": False,
                "bridgeOnline": True,
                "code": "MISSING_STAND_SPEC",
                "verificationStatus": vs,
                "reason": "该角色立绘缺少 infoFile/layoutFile 合成参数（请先打开包含该角色定义的剧情项目，如 demo）。",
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
        resp = _send_and_wait({"action": "render_stand", "standSpec": spec_payload})
    else:
        resp = _send_and_wait({
            "action": "render_image",
            "storagePath": asset.get("storagePath", ""),
            "diff": str(opts.get("diff") or ""),
            "maxW": int(opts.get("maxW") or 1280),
            "maxH": int(opts.get("maxH") or 720),
        })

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

    png_bytes, w, h, has_alpha, trans_ratio = _convert_ephemeral_bmp_to_png(bmp_path)
    token = _cache_frame(png_bytes)
    return {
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
        "verificationStatus": vs,
    }


def request_audio_preview(action: str, asset: dict[str, Any] | None = None, params: dict[str, Any] | None = None) -> dict[str, Any]:
    p = params or {}
    allowed = {"play", "pause", "resume", "stop", "volume", "seek", "status"}
    if action not in allowed:
        raise ValueError(f"Unsupported audio preview action: {action}")

    if action == "play":
        if not asset:
            raise ValueError("asset is required for audio play")
        vs = asset.get("verificationStatus") or "metadata_only"
        if vs == "metadata_only":
            raise PreviewBlockedError(
                f"音频素材 '{asset.get('assetId')}' 仅索引未实机验证 (metadata_only)，禁止发起试听。"
            )

    st = get_bridge_status()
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
    st = get_bridge_status()
    if not st["online"]:
        return {"ok": True, "wasOnline": False}
    resp = _send_and_wait({"action": "shutdown"}, timeout_sec=3.0)
    return {"ok": bool(resp.get("ok")), "wasOnline": True}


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
    _frame_cache.clear()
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
