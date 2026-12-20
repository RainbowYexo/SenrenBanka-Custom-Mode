#!/usr/bin/env python3
"""Stage 5-2 backend tests: version bump, duplicate/delete API, layout persistence & reload recovery."""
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
from editor.server.config import MANIFEST_PATH, STORIES_ROOT, UTF8_BOM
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


class TestStage5Step2(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest_orig_bytes = MANIFEST_PATH.read_bytes()
        cls.demo_orig_bytes = (STORIES_ROOT / "demo" / "story.json").read_bytes()
        cls.server = create_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        tmp_dir = STORIES_ROOT / "_s5_2_dup_test"
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir, ignore_errors=True)
        MANIFEST_PATH.write_bytes(cls.manifest_orig_bytes)

    def test_01_version_bumped_to_0_5_2(self) -> None:
        parts = tuple(int(x) for x in EDITOR_VERSION.split("."))
        self.assertGreaterEqual(parts, (0, 5, 2))
        code, data = http_json(self.base_url, "GET", "/api/health")
        self.assertEqual(code, 200)
        self.assertEqual(data["version"], EDITOR_VERSION)

    def test_02_delete_demo_forbidden(self) -> None:
        code, _ = http_json(self.base_url, "DELETE", "/api/stories/demo")
        self.assertEqual(code, 403)
        self.assertTrue((STORIES_ROOT / "demo" / "story.json").exists())

    def test_03_duplicate_edit_layout_reload_and_delete(self) -> None:
        sid = "_s5_2_dup_test"
        tmp_dir = STORIES_ROOT / sid
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir)

        code, dup = http_json(self.base_url, "POST", "/api/stories/demo/duplicate", {
            "newId": sid,
            "title": "阶段5-2副本测试",
        })
        self.assertEqual(code, 201)
        self.assertEqual(dup["story"]["id"], sid)
        self.assertEqual(len(dup["story"]["script"]), 68)
        self.assertTrue((tmp_dir / "story.json").read_bytes().startswith(UTF8_BOM))

        # Edit story & editor layout including nodeOrder, viewport, edges
        story = dup["story"]
        story["script"].append({"id": "node_narrate_999", "type": "narrate", "text": "新增测试旁白"})
        editor = dup["editor"]
        editor["viewport"] = {"x": -120.5, "y": 48.0, "zoom": 0.85}
        node_order = list(editor.get("nodeOrder") or [f"idx_{i}" for i in range(68)])
        node_order.append("node_narrate_999")
        editor["nodeOrder"] = node_order
        editor["nodes"]["node_narrate_999"] = {
            "x": 960, "y": 540, "width": 290, "height": 96, "collapsed": False, "fingerprint": "narrate|t=新增测试旁白"
        }
        editor["edges"] = {"sample": {"curveOffset": 12}}

        code2, saved = http_json(self.base_url, "PUT", f"/api/stories/{sid}", {"story": story, "editor": editor})
        self.assertEqual(code2, 200)
        self.assertTrue(saved["hasBom"])

        # Simulate page reload: GET again and assert all fields persisted cleanly
        code3, reloaded = http_json(self.base_url, "GET", f"/api/stories/{sid}")
        self.assertEqual(code3, 200)
        self.assertEqual(reloaded["editor"]["editorVersion"], EDITOR_VERSION)
        self.assertEqual(reloaded["editor"]["viewport"], {"x": -120.5, "y": 48.0, "zoom": 0.85})
        self.assertEqual(len(reloaded["editor"]["nodeOrder"]), 69)
        self.assertEqual(reloaded["editor"]["nodes"]["node_narrate_999"]["x"], 960)
        self.assertEqual(reloaded["editor"]["edges"]["sample"]["curveOffset"], 12)
        self.assertEqual(len(reloaded["story"]["script"]), 69)

        # Verify editor-only update leaves story.json bytes 100% unchanged
        story_bytes_before = (tmp_dir / "story.json").read_bytes()
        editor["viewport"]["zoom"] = 1.25
        code4, _ = http_json(self.base_url, "PUT", f"/api/stories/{sid}/editor", {"editor": editor})
        self.assertEqual(code4, 200)
        self.assertEqual((tmp_dir / "story.json").read_bytes(), story_bytes_before)

        # Verify delete cleans up cleanly
        code5, del_res = http_json(self.base_url, "DELETE", f"/api/stories/{sid}")
        self.assertEqual(code5, 200)
        self.assertTrue(del_res["ok"])
        self.assertFalse(tmp_dir.exists())

    def test_04_formal_demo_untouched(self) -> None:
        self.assertEqual((STORIES_ROOT / "demo" / "story.json").read_bytes(), self.demo_orig_bytes)


if __name__ == "__main__":
    unittest.main(verbosity=2)
