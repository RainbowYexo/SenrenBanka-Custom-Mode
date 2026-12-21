#!/usr/bin/env python3
"""Tests for authentic official game verification, offline stage render guard,
official assets cache query, and metadata_only HTTP 422 preservation."""
from __future__ import annotations

import json
import os
import re
import sys
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from editor.server.official_assets import (
    _decode_krkr_escaped,
    build_stand_spec_from_scan,
    get_fallback_stand_spec,
    hidden_subprocess_kwargs,
    is_game_process_running,
    verify_official_game_installation,
)
from editor.server.asset_api import get_catalog_path_index
from editor.server.validator import validate_story
from editor.server.server import create_server


def http_json(base_url: str, method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(
        base_url + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            return exc.code, json.loads(raw)
        except json.JSONDecodeError:
            return exc.code, {"error": raw}


class TestOfficialEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = create_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def test_01_official_status_endpoint(self) -> None:
        code, st = http_json(self.base_url, "GET", "/api/official/status")
        self.assertEqual(code, 200)
        self.assertIn("install", st)
        self.assertIn("bridge", st)
        self.assertIn("synced", st)
        inst = verify_official_game_installation()
        self.assertIsInstance(inst["verified"], bool)

    def test_02_stage_preview_reports_offline_cleanly(self) -> None:
        code, res = http_json(self.base_url, "POST", "/api/preview/stage", {
            "stage": {"scene": {"src": "神社_境内B.png"}, "dialogue": {"mode": "narrate", "text": "测试"}}
        })
        self.assertEqual(code, 200)
        self.assertIn("ok", res)
        if not res["ok"]:
            self.assertEqual(res["code"], "BRIDGE_OFFLINE")

    def test_03_metadata_only_still_blocked_without_official_flag(self) -> None:
        code, res = http_json(self.base_url, "POST", "/api/assets/preview/image", {"assetId": "bg_001"})
        self.assertEqual(code, 422)
        self.assertEqual(res["code"], "METADATA_ONLY_PREVIEW_BLOCKED")

    def test_04_build_stand_spec_from_scan(self) -> None:
        spec = build_stand_spec_from_scan({
            "infoFile": "茉子a_info.txt",
            "layoutFile": "２茉子/茉子a_0.txt",
            "partPrefix": "２茉子/茉子a_0_",
            "dresses": ["私服", "制服"],
            "faces": ["01", "02", "08h"],
        })
        self.assertEqual(spec["defaultDress"], "私服")
        self.assertEqual(spec["dresses"]["uniform"], "制服")
        self.assertEqual(spec["expressions"]["smile"], "02")
        self.assertEqual(spec["expressions"]["blush"], "08h")

    def test_05_official_endpoints_safe_when_unsynced(self) -> None:
        c1, a1 = http_json(self.base_url, "GET", "/api/official/assets")
        self.assertEqual(c1, 200)
        self.assertIn("items", a1)
        c2, ch = http_json(self.base_url, "GET", "/api/official/characters")
        self.assertEqual(c2, 200)
        self.assertIn("characters", ch)

    def test_06_decode_krkr_escaped_and_mod_status(self) -> None:
        self.assertEqual(_decode_krkr_escaped(r"\x61\x62\x63"), "abc")
        self.assertEqual(_decode_krkr_escaped(r"\x3042\x2f\x74"), "あ/t")
        code, ms = http_json(self.base_url, "GET", "/api/mod/status")
        self.assertEqual(code, 200)
        self.assertTrue(ms["ok"])
        for k in ("cfuExists", "backupExists", "enabled", "mode", "gameRunning"):
            self.assertIn(k, ms)

    def test_07_ensure_allow_launch_false_waits_cleanly(self) -> None:
        from unittest import mock

        with mock.patch("editor.server.preview_bridge.ensure_ipc_dir", return_value=PROJECT_ROOT):
            code, res = http_json(self.base_url, "POST", "/api/assets/preview/ensure", {"allowLaunch": False})
        self.assertEqual(code, 200)
        self.assertIn("state", res)
        if not res.get("online") and not res.get("gameRunning"):
            self.assertEqual(res["state"], "waiting_game")

    def test_08_fallback_stand_spec_and_validator_unlock(self) -> None:
        mako = get_fallback_stand_spec("mako")
        yoshino = get_fallback_stand_spec("yoshino")
        self.assertIsNotNone(mako)
        self.assertEqual(mako["defaultDress"], "私服")
        self.assertIsNotNone(yoshino)
        self.assertEqual(yoshino["defaultDress"], "巫女服")

        story = {
            "schemaVersion": 1,
            "id": "unlock_test",
            "title": "unlock",
            "startLabel": "start",
            "variables": {},
            "characters": {},
            "script": [
                {"type": "label", "name": "start"},
                {"type": "background", "source": "original", "src": "ヒロイン_芦花の部屋A.png"},
                {"type": "end", "endingId": "e1", "title": "done"},
            ],
        }
        idx = get_catalog_path_index()
        locked_rep = validate_story(story, idx)
        unlocked_rep = validate_story(story, idx, unlock_all_original=True)
        self.assertIn("ASSET_METADATA_ONLY", [w["code"] for w in locked_rep["warnings"]])
        self.assertNotIn("ASSET_METADATA_ONLY", [w["code"] for w in unlocked_rep["warnings"]])

    def test_09_no_console_flash_helpers(self) -> None:
        kw = hidden_subprocess_kwargs()
        if os.name == "nt":
            self.assertEqual(kw.get("creationflags"), 0x08000000)
            self.assertIn("startupinfo", kw)
            self.assertEqual(kw["startupinfo"].wShowWindow, 0)
        t0 = time.perf_counter()
        running = is_game_process_running()
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        self.assertIsInstance(running, bool)
        self.assertLess(elapsed_ms, 50.0, f"Process check too slow ({elapsed_ms:.1f}ms); ensure zero tasklist spawn!")
        for fname in ("official_assets.py", "preview_bridge.py", "steam_test_runner.py"):
            src = (PROJECT_ROOT / "editor" / "server" / fname).read_text(encoding="utf-8")
            calls = re.findall(r"subprocess\.run\([\s\S]*?\n\s*\)", src)
            self.assertGreater(len(calls), 0, f"Expected subprocess.run calls in {fname}")
            for call in calls:
                self.assertIn(
                    "hidden_subprocess_kwargs",
                    call,
                    f"Missing hidden_subprocess_kwargs in {fname}:\n{call}",
                )


if __name__ == "__main__":
    unittest.main(verbosity=2)
