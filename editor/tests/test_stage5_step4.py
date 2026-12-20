#!/usr/bin/env python3
"""Stage 5-4 backend tests: version 0.5.4, breakpoints persistence in story.editor.json,
breakpoints blocked in story.json (HTTP 400), and Steam test runner validation guard."""
from __future__ import annotations

import json
import shutil
import sys
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from editor.server import EDITOR_VERSION
from editor.server.config import MANIFEST_PATH, STORIES_ROOT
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


class TestStage5Step4(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest_orig = MANIFEST_PATH.read_bytes()
        cls.demo_orig = (STORIES_ROOT / "demo" / "story.json").read_bytes()
        cls.server = create_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        tmp_dir = STORIES_ROOT / "_s5_4_bp_test"
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir, ignore_errors=True)
        MANIFEST_PATH.write_bytes(cls.manifest_orig)

    def test_01_version_bumped_to_0_5_4(self) -> None:
        parts = tuple(int(x) for x in EDITOR_VERSION.split("."))
        self.assertGreaterEqual(parts, (0, 5, 4))
        code, h = http_json(self.base_url, "GET", "/api/health")
        self.assertEqual(code, 200)
        self.assertEqual(h["version"], EDITOR_VERSION)

    def test_02_breakpoints_persisted_in_editor_json_only(self) -> None:
        sid = "_s5_4_bp_test"
        code, dup = http_json(self.base_url, "POST", "/api/stories/demo/duplicate", {"newId": sid, "title": "断点测试"})
        self.assertEqual(code, 201)
        editor = dup["editor"]
        editor["breakpoints"] = ["idx_5", "idx_21"]
        story_bytes_before = (STORIES_ROOT / sid / "story.json").read_bytes()
        code2, _ = http_json(self.base_url, "PUT", f"/api/stories/{sid}/editor", {"editor": editor})
        self.assertEqual(code2, 200)
        # story.json bytes MUST NOT change!
        self.assertEqual((STORIES_ROOT / sid / "story.json").read_bytes(), story_bytes_before)

        code3, reloaded = http_json(self.base_url, "GET", f"/api/stories/{sid}")
        self.assertEqual(code3, 200)
        self.assertEqual(reloaded["editor"]["breakpoints"], ["idx_5", "idx_21"])

        http_json(self.base_url, "DELETE", f"/api/stories/{sid}")

    def test_03_breakpoints_rejected_in_story_json_400(self) -> None:
        code, loaded = http_json(self.base_url, "GET", "/api/stories/demo")
        self.assertEqual(code, 200)
        polluted = json.loads(json.dumps(loaded["story"]))
        polluted["script"][0]["breakpoints"] = ["idx_0"]
        code2, res = http_json(self.base_url, "PUT", "/api/stories/demo", {"story": polluted})
        self.assertEqual(code2, 400)
        self.assertIn("validation", res)
        self.assertEqual((STORIES_ROOT / "demo" / "story.json").read_bytes(), self.demo_orig)

    def test_04_steam_runner_rejects_invalid_story_400(self) -> None:
        bad = {"schemaVersion": 1, "id": "bad", "script": [{"type": "jump", "target": "missing"}]}
        code, res = http_json(self.base_url, "POST", "/api/preview/steam/run", {"story": bad})
        self.assertEqual(code, 400)
        self.assertIn("validation", res)

        code2, last = http_json(self.base_url, "GET", "/api/preview/steam/last-report")
        self.assertEqual(code2, 200)
        self.assertIn("report", last)


if __name__ == "__main__":
    unittest.main(verbosity=2)
