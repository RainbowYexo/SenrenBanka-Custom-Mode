#!/usr/bin/env python3
"""Comprehensive Stage 5-1 unit & HTTP API integration tests."""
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

from editor.server.asset_api import get_catalog_path_index
from editor.server.config import (
    FRONTEND_ROOT,
    MANIFEST_PATH,
    STORIES_ROOT,
    UTF8_BOM,
    SecurityError,
    resolve_in_root,
    validate_story_id,
)
from editor.server.server import create_server
from editor.server.validator import validate_story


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


class TestStage5Step1(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest_orig_bytes = MANIFEST_PATH.read_bytes()
        cls.demo_path = STORIES_ROOT / "demo" / "story.json"
        cls.demo_orig_bytes = cls.demo_path.read_bytes()
        cls.server = create_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        # Clean up any temporary test story and restore manifest bytes if altered
        tmp_dir = STORIES_ROOT / "_s5_test_story"
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir, ignore_errors=True)
        MANIFEST_PATH.write_bytes(cls.manifest_orig_bytes)

    def test_01_health_endpoint(self) -> None:
        code, data = http_json(self.base_url, "GET", "/api/health")
        self.assertEqual(code, 200)
        self.assertTrue(data["ok"])
        self.assertEqual(data["host"], "127.0.0.1")

    def test_02_path_sandbox_helpers(self) -> None:
        with self.assertRaises(SecurityError):
            validate_story_id("../demo")
        with self.assertRaises(SecurityError):
            validate_story_id("bad/id")
        with self.assertRaises(SecurityError):
            resolve_in_root(STORIES_ROOT, "../config/mod.json")
        with self.assertRaises(SecurityError):
            resolve_in_root(FRONTEND_ROOT, "C:/Windows/win.ini")
        with self.assertRaises(SecurityError):
            resolve_in_root(FRONTEND_ROOT, "/etc/passwd")

    def test_03_http_traversal_blocked(self) -> None:
        code1, _ = http_json(self.base_url, "GET", "/api/stories/..%2Fconfig")
        self.assertEqual(code1, 403)
        code2, _ = http_json(self.base_url, "GET", "/..%2Fserver%2Fconfig.py")
        self.assertEqual(code2, 403)

    def test_04_catalog_counts_and_filter(self) -> None:
        code, data = http_json(self.base_url, "GET", "/api/assets/catalog")
        self.assertEqual(code, 200)
        self.assertEqual(data["total"], 623)
        self.assertEqual(data["countsByStatus"].get("render_verified"), 29)
        self.assertEqual(data["countsByStatus"].get("load_verified"), 9)
        self.assertEqual(data["countsByStatus"].get("path_verified"), 4)
        self.assertEqual(data["countsByStatus"].get("metadata_only"), 581)

        code2, filtered = http_json(self.base_url, "GET", "/api/assets/catalog?type=bgm&status=render_verified")
        self.assertEqual(code2, 200)
        self.assertGreater(filtered["filtered"], 0)
        self.assertTrue(all(x["assetType"] == "bgm" for x in filtered["items"]))

    def test_05_custom_assets_endpoint(self) -> None:
        code, data = http_json(self.base_url, "GET", "/api/assets/custom")
        self.assertEqual(code, 200)
        self.assertTrue(data["rootExists"])

    def test_06_load_demo_story(self) -> None:
        code, data = http_json(self.base_url, "GET", "/api/stories/demo")
        self.assertEqual(code, 200)
        self.assertTrue(data["hasBom"])
        self.assertEqual(len(data["story"]["script"]), 68)
        self.assertEqual(data["validation"]["stats"]["labelCount"], 10)
        self.assertEqual(data["validation"]["errorCount"], 0)

    def test_07_create_edit_save_dual_file_and_backup(self) -> None:
        sid = "_s5_test_story"
        tmp_dir = STORIES_ROOT / sid
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir)

        code, created = http_json(self.base_url, "POST", "/api/stories", {
            "id": sid,
            "title": "阶段5-1测试剧情",
            "author": "UnitTest",
            "description": "临时测试",
        })
        self.assertEqual(code, 201)
        self.assertTrue((tmp_dir / "story.json").read_bytes().startswith(UTF8_BOM))
        self.assertTrue((tmp_dir / "story.editor.json").exists())

        # Edit narrative and save with custom node coordinates
        story = created["story"]
        story["script"][1]["text"] = "已通过编辑器修改的中文测试对话。"
        editor = created["editor"]
        editor["nodes"]["idx_1"] = {"x": 222, "y": 333, "collapsed": False}

        code2, saved = http_json(self.base_url, "PUT", f"/api/stories/{sid}", {
            "story": story,
            "editor": editor,
        })
        self.assertEqual(code2, 200)
        self.assertTrue(saved["hasBom"])
        self.assertIsNotNone(saved["backupFile"])

        # Verify raw story.json has UTF-8 BOM and ZERO editor-only keys
        raw_story = (tmp_dir / "story.json").read_bytes()
        self.assertTrue(raw_story.startswith(UTF8_BOM))
        parsed_story = json.loads(raw_story.decode("utf-8-sig"))
        for node in parsed_story["script"]:
            for k in ("position", "connections", "collapsed", "editorMeta"):
                self.assertNotIn(k, node)
        self.assertEqual(parsed_story["script"][1]["text"], "已通过编辑器修改的中文测试对话。")

        # Verify story.editor.json retained custom coordinates
        parsed_editor = json.loads((tmp_dir / "story.editor.json").read_bytes().decode("utf-8-sig"))
        self.assertEqual(parsed_editor["nodes"]["idx_1"]["x"], 222)
        self.assertEqual(parsed_editor["nodes"]["idx_1"]["y"], 333)

        # Verify save_editor_meta does NOT modify story.json bytes
        story_bytes_before = (tmp_dir / "story.json").read_bytes()
        editor["nodes"]["idx_1"]["x"] = 444
        code3, _ = http_json(self.base_url, "PUT", f"/api/stories/{sid}/editor", {"editor": editor})
        self.assertEqual(code3, 200)
        self.assertEqual((tmp_dir / "story.json").read_bytes(), story_bytes_before)

        # Clean up temporary story and restore manifest immediately
        shutil.rmtree(tmp_dir)
        MANIFEST_PATH.write_bytes(self.manifest_orig_bytes)

    def test_08_validator_error_and_warning_coverage(self) -> None:
        cat_idx = get_catalog_path_index()
        bad_story = {
            "schemaVersion": 2,
            "id": "bad_case",
            "startLabel": "start",
            "script": [
                {"type": "label", "name": "start"},
                {"type": "label", "name": "start"},  # duplicate label
                {"type": "say", "id": "dup", "text": "a", "position": {"x": 1, "y": 2}},  # editor pollution + dup id
                {"type": "say", "id": "dup", "text": "b"},
                {"type": "set", "var": "x", "op": "/=", "value": 0},  # div by zero
                {"type": "background", "source": "custom", "src": "../secret.png"},  # unsafe path
                {"type": "background", "source": "original", "src": "ヒロイン_芦花の部屋A.png"},  # metadata_only warning
                {"type": "choice", "options": []},  # empty choice
                {"type": "jump", "target": "missing_label"},  # missing target
                {"type": "label", "name": "dead_loop"},  # unreachable + tight loop
                {"type": "jump", "target": "dead_loop"},
            ],
        }
        rep = validate_story(bad_story, cat_idx)
        self.assertFalse(rep["ok"])
        err_codes = {e["code"] for e in rep["errors"]}
        warn_codes = {w["code"] for w in rep["warnings"]}
        for expected in (
            "INVALID_SCHEMA_VERSION",
            "DUPLICATE_LABEL",
            "EDITOR_KEY_POLLUTION",
            "DUPLICATE_NODE_ID",
            "DIV_BY_ZERO",
            "UNSAFE_PATH",
            "EMPTY_CHOICE",
            "MISSING_TARGET_LABEL",
        ):
            self.assertIn(expected, err_codes, f"Missing error code {expected} in {err_codes}")
        for expected_w in ("UNREACHABLE_NODE", "TIGHT_LOOP", "ASSET_METADATA_ONLY"):
            self.assertIn(expected_w, warn_codes, f"Missing warning code {expected_w} in {warn_codes}")

    def test_09_save_rejects_editor_pollution_http_400(self) -> None:
        code, loaded = http_json(self.base_url, "GET", "/api/stories/demo")
        self.assertEqual(code, 200)
        polluted = json.loads(json.dumps(loaded["story"]))
        polluted["script"][0]["position"] = {"x": 10, "y": 20}
        code2, res = http_json(self.base_url, "PUT", "/api/stories/demo", {"story": polluted})
        self.assertEqual(code2, 400)
        self.assertIn("validation", res)
        self.assertEqual(self.demo_path.read_bytes(), self.demo_orig_bytes)

    def test_10_demo_non_destructive_roundtrip_and_editor_meta(self) -> None:
        code, loaded = http_json(self.base_url, "GET", "/api/stories/demo")
        self.assertEqual(code, 200)
        orig_semantic = json.loads(self.demo_orig_bytes.decode("utf-8-sig"))
        code2, saved = http_json(self.base_url, "PUT", "/api/stories/demo", {
            "story": loaded["story"],
            "editor": loaded["editor"],
        })
        self.assertEqual(code2, 200)
        self.assertTrue(saved["hasBom"])
        self.assertTrue(saved["editorSaved"])
        after_bytes = self.demo_path.read_bytes()
        self.assertTrue(after_bytes.startswith(UTF8_BOM))
        self.assertEqual(json.loads(after_bytes.decode("utf-8-sig")), orig_semantic)
        self.assertTrue((STORIES_ROOT / "demo" / "story.editor.json").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
