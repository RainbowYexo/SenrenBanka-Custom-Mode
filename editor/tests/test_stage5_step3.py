#!/usr/bin/env python3
"""Stage 5-3 backend tests: extended asset API, pagination, CN/JP/ID search, 4-level character detail,
favorites/recent persistence, metadata_only HTTP 422 guard, and custom file sandbox."""
from __future__ import annotations

import json
import sys
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from editor.server import EDITOR_VERSION
from editor.server.config import USER_PREFS_PATH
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


class TestStage5Step3(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.orig_prefs = USER_PREFS_PATH.read_bytes() if USER_PREFS_PATH.exists() else None
        cls.server = create_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        if cls.orig_prefs is not None:
            USER_PREFS_PATH.write_bytes(cls.orig_prefs)
        elif USER_PREFS_PATH.exists():
            USER_PREFS_PATH.unlink()

    def test_01_version_and_categories(self) -> None:
        parts = tuple(int(x) for x in EDITOR_VERSION.split("."))
        self.assertGreaterEqual(parts, (0, 5, 3))
        code, cats = http_json(self.base_url, "GET", "/api/assets/categories?storyId=demo")
        self.assertEqual(code, 200)
        self.assertEqual(cats["total"], 623)
        self.assertEqual(cats["categories"]["se"], 388)
        self.assertEqual(cats["categories"]["background"], 97)
        self.assertEqual(cats["categories"]["cg"], 53)
        self.assertEqual(cats["categories"]["bgm"], 55)
        self.assertEqual(cats["categories"]["character_stand"], 23)
        self.assertEqual(cats["categories"]["voice"], 6)
        self.assertEqual(len(cats["characters"]), 15)

    def test_02_pagination_and_filters(self) -> None:
        code, p1 = http_json(self.base_url, "GET", "/api/assets?type=se&page=1&pageSize=30")
        self.assertEqual(code, 200)
        self.assertEqual(p1["filtered"], 388)
        self.assertEqual(len(p1["items"]), 30)
        self.assertEqual(p1["totalPages"], 13)

        code2, p13 = http_json(self.base_url, "GET", "/api/assets?type=se&page=13&pageSize=30")
        self.assertEqual(code2, 200)
        self.assertEqual(len(p13["items"]), 28)

        code3, ver = http_json(self.base_url, "GET", "/api/assets?status=render_verified&pageSize=100")
        self.assertEqual(code3, 200)
        self.assertEqual(ver["filtered"], 29)

    def test_03_cn_jp_id_search(self) -> None:
        # Chinese keyword
        q_cn = urllib.parse.quote("朝武芳乃")
        code1, r1 = http_json(self.base_url, "GET", f"/api/assets/search?q={q_cn}")
        self.assertEqual(code1, 200)
        self.assertGreaterEqual(r1["filtered"], 5)

        # Japanese keyword
        q_jp = urllib.parse.quote("ムラサメ")
        code2, r2 = http_json(self.base_url, "GET", f"/api/assets/search?q={q_jp}")
        self.assertEqual(code2, 200)
        self.assertGreaterEqual(r2["filtered"], 5)

        # Exact ID lookup & search
        code3, item = http_json(self.base_url, "GET", "/api/assets/bg_059?storyId=demo")
        self.assertEqual(code3, 200)
        self.assertEqual(item["storagePath"], "神社_境内B.png")
        self.assertTrue(item["previewable"])

    def test_04_four_level_character_detail(self) -> None:
        code, yos = http_json(self.base_url, "GET", "/api/assets/characters/yoshino?storyId=demo")
        self.assertEqual(code, 200)
        self.assertEqual(yos["characterName"], "朝武芳乃")
        self.assertEqual(yos["costumes"][0]["costume"], "巫女服")
        exprs = [e["expression"] for e in yos["costumes"][0]["expressions"]]
        self.assertEqual(sorted(exprs), ["01", "02", "04", "08h"])
        self.assertEqual(len(yos["voices"]), 3)
        self.assertIsNotNone(yos["storyStand"])

        code2, mur = http_json(self.base_url, "GET", "/api/assets/characters/murasame?storyId=demo")
        self.assertEqual(code2, 200)
        self.assertEqual(mur["costumes"][0]["costume"], "私服")
        self.assertEqual(len(mur["voices"]), 3)

    def test_05_favorites_and_recent_persistence(self) -> None:
        c1, fav1 = http_json(self.base_url, "POST", "/api/assets/favorites", {"assetId": "bg_059"})
        self.assertEqual(c1, 200)
        self.assertIn("bg_059", fav1["assetIds"])

        c2, fav_story = http_json(self.base_url, "POST", "/api/assets/favorites", {"assetId": "cg_004", "storyId": "demo"})
        self.assertEqual(c2, 200)
        self.assertIn("cg_004", fav_story["story"])

        c3, fav_filter = http_json(self.base_url, "GET", "/api/assets?favorite=true&storyId=demo")
        self.assertEqual(c3, 200)
        ids = {x["assetId"] for x in fav_filter["items"]}
        self.assertIn("bg_059", ids)
        self.assertIn("cg_004", ids)

        c4, _ = http_json(self.base_url, "DELETE", "/api/assets/favorites/bg_059")
        self.assertEqual(c4, 200)
        c5, _ = http_json(self.base_url, "DELETE", "/api/assets/favorites/cg_004?storyId=demo")
        self.assertEqual(c5, 200)

        c6, rec = http_json(self.base_url, "POST", "/api/assets/recent", {
            "kind": "audio",
            "item": {"assetId": "bgm_001", "storagePath": "BGM01.opus"},
        })
        self.assertEqual(c6, 200)
        self.assertEqual(rec["audio"][0]["assetId"], "bgm_001")

    def test_06_metadata_only_preview_strictly_blocked_422(self) -> None:
        code, res = http_json(self.base_url, "POST", "/api/assets/preview/image", {"assetId": "bg_001"})
        self.assertEqual(code, 422)
        self.assertEqual(res["code"], "METADATA_ONLY_PREVIEW_BLOCKED")

        code2, res2 = http_json(self.base_url, "POST", "/api/assets/preview/audio", {"action": "play", "assetId": "se_002"})
        # Verify se_002 status before asserting
        _, se2 = http_json(self.base_url, "GET", "/api/assets/se_002")
        if se2["verificationStatus"] == "metadata_only":
            self.assertEqual(code2, 422)
            self.assertEqual(res2["code"], "METADATA_ONLY_PREVIEW_BLOCKED")

    def test_07_custom_file_traversal_blocked(self) -> None:
        code, _ = http_json(self.base_url, "GET", "/api/assets/custom/file?path=..%2F..%2Fconfig%2Fmod.json")
        self.assertEqual(code, 403)

    def test_08_preview_status_endpoint(self) -> None:
        code, st = http_json(self.base_url, "GET", "/api/assets/preview/status")
        self.assertEqual(code, 200)
        self.assertIn("online", st)


if __name__ == "__main__":
    unittest.main(verbosity=2)
