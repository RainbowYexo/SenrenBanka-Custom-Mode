"""Controlled Steam Live Test Runner (Stage 5-4).

Creates an isolated temporary story copy (_steam_preview_<stamp>), runs it through the real
Steam SenrenBanka StoryEngine + OriginalAssetAdapter + SceneManager + CharacterManager + AudioManager,
captures log & stage BMP screenshot into %TEMP%/SenrenBankaSteamTest/, verifies exit status,
and ALWAYS cleans up temp story/files and restores normal MOD startup config in finally.
NEVER modifies formal story.json, manifest.json, Steam game directory, or official savedata.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from .asset_api import get_catalog_path_index
from .config import MOD_ROOT, PROJECT_ROOT, STORIES_ROOT, UTF8_BOM, get_steam_game_dir
from .official_assets import hidden_subprocess_kwargs, is_game_process_running
from .preview_bridge import _cache_frame, _convert_ephemeral_bmp_to_png
from .validator import validate_story

ENABLE_MOD_PS1 = PROJECT_ROOT / "enable_mod.ps1"
STEAM_TEST_TEMP = Path(tempfile.gettempdir()) / f"SenrenBankaSteamTest_{os.getpid()}"

_run_lock = threading.Lock()
_last_report: dict[str, Any] | None = None


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_last_report() -> dict[str, Any] | None:
    return _last_report


def _build_tjs_runner(mod_root_posix: str, test_story_id: str, story_dir: str, log_path: str, shot_path: str, choices: list[int]) -> str:
    choices_literal = ", ".join(str(int(c)) for c in choices)
    return f"""// Auto-generated controlled Steam Live Test Runner (Stage 5-5)
var _stLog = [];
var _stDone = false;
var _stTimer = void;
var _stTicks = 0;
var _stRoot = "{mod_root_posix}";
var _stChoices = [{choices_literal}];

function _stOut(s) {{ _stLog.add(s); }}

class _STLogger {{
    var root = "{mod_root_posix}";
    var loader = void;
    var CommandRegistryClass = void;
    var VariableManagerClass = void;
    var StoryEngineClass = void;
    var WaitManagerClass = void;
    var WaitStoryBridgeClass = void;
    var RenderAdapterClass = void;
    var OriginalAssetAdapterClass = void;
    var SceneManagerClass = void;
    var CharacterManagerClass = void;
    var AudioManagerClass = void;
    function _STLogger() {{}}
    function log(lv, msg) {{ _stOut("[" + lv + "] " + msg); }}
    function logInfo(msg) {{ log("INFO", msg); }}
    function logWarn(msg) {{ log("WARN", msg); }}
    function logError(msg) {{ log("ERROR", msg); }}
}}

function _runAll() {{
    if (_stDone) return;
    _stDone = true;
    var ns = new _STLogger();
    global.SenrenCustomMod = ns;
    Scripts.execStorage(_stRoot + "bootstrap/loader.tjs");
    Scripts.execStorage(_stRoot + "engine/CommandRegistry.tjs");
    Scripts.execStorage(_stRoot + "engine/VariableManager.tjs");
    Scripts.execStorage(_stRoot + "engine/WaitManager.tjs");
    Scripts.execStorage(_stRoot + "engine/StoryEngine.tjs");
    Scripts.execStorage(_stRoot + "engine/RenderAdapter.tjs");
    Scripts.execStorage(_stRoot + "engine/OriginalAssetAdapter.tjs");
    Scripts.execStorage(_stRoot + "engine/SceneManager.tjs");
    Scripts.execStorage(_stRoot + "engine/CharacterManager.tjs");
    Scripts.execStorage(_stRoot + "engine/AudioManager.tjs");

    var adapter = new ns.RenderAdapterClass(ns);
    adapter.init();
    var origAd = new ns.OriginalAssetAdapterClass(ns);
    var wm = new ns.WaitManagerClass(ns);
    var scene = new ns.SceneManagerClass(adapter, ns, origAd);
    scene.attachWaitManager(wm);
    var chars = new ns.CharacterManagerClass(adapter, ns, origAd);
    var audio = new ns.AudioManagerClass(ns, wm);
    audio.muteOriginalGameBgm();

    var reg = new ns.CommandRegistryClass(ns);
    scene.registerCommands(reg);
    chars.registerCommands(reg);
    audio.registerCommands(reg);
    reg.register("say", function(eng, n) {{ return "continue"; }});
    reg.register("narrate", function(eng, n) {{ return "continue"; }});
    reg.register("wait", function(eng, n) {{ return "continue"; }});

    var eng = new ns.StoryEngineClass(reg, ns);
    var okLoad = eng.loadStoryFromFile("{story_dir}story.json", "{story_dir}");
    if (!okLoad) {{
        _stOut("[RESULT] OK=0 ERROR=loadStoryFromFile_failed");
    }} else {{
        eng.start();
        var step = 0;
        var guard = 0;
        var shotTaken = false;
        while (eng.state == "waiting" && guard < 200) {{
            guard++;
            if (eng.pendingChoice !== void) {{
                var pick = (step < _stChoices.count) ? _stChoices[step] : 0;
                step++;
                if (!eng.selectChoice(pick)) {{
                    eng.selectChoice(0);
                }}
            }} else {{
                if (!shotTaken && guard >= 3) {{
                    shotTaken = true;
                    try {{ adapter.captureStageBmp("{shot_path}"); }} catch (es) {{}}
                }}
                eng.advance();
            }}
        }}
        if (!shotTaken) {{
            try {{ adapter.captureStageBmp("{shot_path}"); }} catch (es2) {{}}
        }}
        var endId = (eng.endingInfo !== void) ? eng.endingInfo.endingId : "";
        var endTitle = (eng.endingInfo !== void) ? eng.endingInfo.title : "";
        _stOut("[ASSETS] stand=" + origAd.standRenderCount + " cgBg=" + origAd.cgLoadCount + " bgm=" + audio.bgmPlayCount + " se=" + audio.sePlayCount + " voice=" + audio.voicePlayCount);
        _stOut("[RESULT] OK=" + ((eng.errorHistory.count == 0) ? 1 : 0) + " STATE=" + eng.state + " ENDING=" + endId + " TITLE=" + endTitle + " ERRORS=" + eng.errorHistory.count);
    }}

    audio.stopAll();
    audio.dispose();
    wm.dispose();
    scene.dispose();
    chars.dispose();
    adapter.dispose();
    origAd.dispose();
    try {{ _stLog.save("{log_path}"); }} catch (el) {{}}
    try {{ global.kag.closeByScript(%[ask: false]); }} catch (ec) {{}}
}}

function _tick() {{
    _stTicks++;
    if (_stDone) {{ if (_stTimer !== void) _stTimer.enabled = false; return; }}
    if (typeof global.kag != "undefined" && global.kag !== void && global.kag !== null && _stTicks >= 8) {{
        try {{ _runAll(); }} catch (e) {{
            _stOut("[RESULT] OK=0 ERROR=" + e.message);
            try {{ _stLog.save("{log_path}"); }} catch (el2) {{}}
            try {{ global.kag.closeByScript(%[ask: false]); }} catch (ec2) {{}}
        }}
        if (_stTimer !== void) _stTimer.enabled = false;
    }}
}}

try {{ Scripts.execStorage("startup.tjs"); }} catch (e) {{}}
try {{ _stTimer = new Timer(_tick, ""); _stTimer.interval = 400; _stTimer.enabled = true; }} catch (e) {{}}
"""


def _read_tjs_log(path: Path) -> list[str]:
    if not path.exists():
        return []
    raw = path.read_bytes()
    if raw.startswith(b"\xff\xfe"):
        txt = raw[2:].decode("utf-16-le", errors="replace")
    elif raw.startswith(UTF8_BOM):
        txt = raw[3:].decode("utf-8", errors="replace")
    else:
        txt = raw.decode("utf-8", errors="replace")
    return [ln.rstrip("\r") for ln in txt.splitlines() if ln.strip()]


def _count_senren_procs() -> int:
    return 1 if is_game_process_running() else 0


def _kill_senren_procs() -> None:
    try:
        subprocess.run(
            ["taskkill", "/F", "/IM", "SenrenBanka.exe"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=5,
            **hidden_subprocess_kwargs(),
        )
    except Exception:
        pass


def _restore_normal_mod() -> bool:
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-ExecutionPolicy", "Bypass", "-File", str(ENABLE_MOD_PS1)],
            cwd=str(PROJECT_ROOT),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=15,
            **hidden_subprocess_kwargs(),
        )
        return res.returncode == 0
    except Exception:
        return False


def run_steam_live_test(
    story_data: Any,
    source_story_id: str = "demo",
    route_choices: list[int] | None = None,
    timeout_sec: int = 45,
) -> dict[str, Any]:
    global _last_report
    validation = validate_story(story_data, get_catalog_path_index())
    if not validation["ok"]:
        raise ValueError(f"Story validation failed with {validation['errorCount']} error(s); Steam test aborted")

    game_dir = get_steam_game_dir()
    if game_dir is None:
        raise FileNotFoundError(
            "Steam SenrenBanka directory not found. Set SENRENBANKA_GAME_DIR or editor/data/settings.json steamGameDir."
        )
    steam_exe_path = game_dir / "SenrenBanka.exe"
    if not steam_exe_path.exists():
        raise FileNotFoundError(f"Steam executable not found: {steam_exe_path}")

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    test_story_id = f"_steam_preview_{stamp}"
    test_story_dir = STORIES_ROOT / test_story_id
    choices = list(route_choices) if isinstance(route_choices, list) else [0, 0]

    started_at = _now_str()
    t0 = time.time()
    process_status = "NOT_STARTED"
    exit_status = "NOT_RUN"
    exec_log: list[str] = []
    errors: list[str] = []
    asset_summary: dict[str, int] = {}
    screenshot_url = ""
    ending_id = ""
    ending_title = ""
    ok = False

    with _run_lock:
        STEAM_TEST_TEMP.mkdir(parents=True, exist_ok=True)
        runner_tjs = STEAM_TEST_TEMP / f"run_{test_story_id}.tjs"
        log_file = STEAM_TEST_TEMP / f"log_{test_story_id}.log"
        shot_file = STEAM_TEST_TEMP / f"shot_{test_story_id}.bmp"

        try:
            # 1. Write isolated test story copy with UTF-8 BOM (never touch manifest.json or formal demo!)
            test_story_dir.mkdir(parents=True, exist_ok=True)
            copy_data = json.loads(json.dumps(story_data))
            copy_data["id"] = test_story_id
            encoded = UTF8_BOM + (json.dumps(copy_data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
            (test_story_dir / "story.json").write_bytes(encoded)

            # 2. Write UTF-16LE BOM runner script in %TEMP%
            mod_root_posix = MOD_ROOT.resolve().as_posix().rstrip("/") + "/"
            story_dir_posix = test_story_dir.resolve().as_posix().rstrip("/") + "/"
            tjs_code = _build_tjs_runner(
                mod_root_posix,
                test_story_id,
                story_dir_posix,
                log_file.resolve().as_posix(),
                shot_file.resolve().as_posix(),
                choices,
            )
            runner_tjs.write_bytes(b"\xff\xfe" + tjs_code.encode("utf-16-le"))

            # 3. Temporarily point senrenbanka.cfu startup= at runner
            en = subprocess.run(
                ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-ExecutionPolicy", "Bypass", "-File", str(ENABLE_MOD_PS1), "-StartupScript", str(runner_tjs)],
                cwd=str(PROJECT_ROOT),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=15,
                **hidden_subprocess_kwargs(),
            )
            if en.returncode != 0:
                raise RuntimeError(f"Failed switching MOD startup: {en.stderr or en.stdout}")

            # 4. Launch through official Steam protocol so SteamAPI never restarts with rc=53!
            steam_exe_running_before = _count_senren_procs()
            if steam_exe_running_before > 0:
                raise RuntimeError(f"检测到已有 {steam_exe_running_before} 个 SenrenBanka.exe 正在运行，请先退出后再测试。")

            os.startfile("steam://rungameid/1144400")
            process_status = "LAUNCHED_VIA_STEAM"

            # Wait up to 15s for Steam to spawn SenrenBanka.exe, then wait for log + exit
            spawn_deadline = time.time() + 15.0
            seen_proc = False
            while time.time() < spawn_deadline:
                cnt = _count_senren_procs()
                if cnt > 0:
                    seen_proc = True
                    process_status = f"RUNNING (count={cnt})"
                    break
                time.sleep(0.5)

            if not seen_proc:
                # Check if log already finished fast
                if not log_file.exists():
                    errors.append("Steam 在 15s 内未拉起 SenrenBanka.exe（请确认 Steam 客户端已登录）。")
                    exit_status = "STEAM_LAUNCH_TIMEOUT"
            else:
                deadline = time.time() + timeout_sec
                while time.time() < deadline:
                    if _count_senren_procs() == 0:
                        exit_status = "EXITED_CLEANLY"
                        process_status = "EXITED (rc=0)"
                        break
                    time.sleep(0.75)
                else:
                    # Force terminate lingering game processes and report explicitly
                    _kill_senren_procs()
                    process_status = "TERMINATED_TIMEOUT"
                    exit_status = "TIMEOUT_TERMINATED"
                    errors.append(f"Steam 进程在 {timeout_sec}s 内未自动退出，已被强制终止。")

            # 5. Parse log & convert screenshot BMP into in-memory PNG
            exec_log = _read_tjs_log(log_file)
            for ln in exec_log:
                if ln.startswith("[ASSETS] "):
                    for part in ln[9:].split():
                        if "=" in part:
                            k, v = part.split("=", 1)
                            try:
                                asset_summary[k] = int(v)
                            except ValueError:
                                pass
                elif ln.startswith("[RESULT] "):
                    ok = "OK=1" in ln
                    for tok in ln[9:].split():
                        if tok.startswith("ENDING="):
                            ending_id = tok[7:]
                        elif tok.startswith("TITLE="):
                            ending_title = tok[6:]
                elif ln.startswith("[ERROR] "):
                    errors.append(ln)

            if shot_file.exists():
                png_bytes, _w, _h, _ha, _tr = _convert_ephemeral_bmp_to_png(shot_file)
                token = _cache_frame(png_bytes)
                screenshot_url = f"/api/assets/preview/frame/{token}"

            if exit_status != "EXITED_CLEANLY":
                ok = False

        except Exception as exc:
            errors.append(str(exc))
            exit_status = "RUNNER_EXCEPTION"
            ok = False
        finally:
            cfu_restored = _restore_normal_mod()
            temp_story_deleted = False
            if test_story_dir.exists():
                shutil.rmtree(test_story_dir, ignore_errors=True)
            temp_story_deleted = not test_story_dir.exists()

            temp_ipc_cleaned = False
            for f in (runner_tjs, log_file, shot_file):
                try:
                    if f.exists():
                        f.unlink()
                except OSError:
                    pass
            temp_ipc_cleaned = not runner_tjs.exists() and not log_file.exists() and not shot_file.exists()
            try:
                if STEAM_TEST_TEMP.exists() and not any(STEAM_TEST_TEMP.iterdir()):
                    STEAM_TEST_TEMP.rmdir()
            except OSError:
                pass

    report = {
        "ok": ok,
        "testStoryId": test_story_id,
        "sourceStoryId": source_story_id,
        "testCopyPath": str(test_story_dir),
        "routeChoices": choices,
        "startedAt": started_at,
        "finishedAt": _now_str(),
        "durationSec": round(time.time() - t0, 2),
        "processStatus": process_status,
        "exitStatus": exit_status,
        "endingId": ending_id,
        "endingTitle": ending_title,
        "assetSummary": asset_summary,
        "executionLog": exec_log,
        "errors": errors,
        "screenshotUrl": screenshot_url,
        "cleanupStatus": {
            "tempStoryDeleted": temp_story_deleted,
            "tempIpcCleaned": temp_ipc_cleaned,
            "cfuRestored": cfu_restored,
        },
        "validation": {"ok": validation["ok"], "errorCount": validation["errorCount"], "warningCount": validation["warningCount"]},
    }
    _last_report = report
    return report
