#!/usr/bin/env python3
"""Tests for standardized custom asset import API, censored pimg diff fallback,
deterministic asset ordering, and contact-sheet batch thumbnail caching/cleanup."""
from __future__ import annotations

import base64
import io
import json
import struct
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from editor.server.asset_api import (
    delete_custom_asset,
    import_custom_assets,
    list_custom_assets,
    query_assets,
    update_custom_asset_meta,
)
from editor.server.config import CUSTOM_ASSETS_ROOT, CUSTOM_META_PATH
from editor.server.official_assets import query_official_assets
from editor.server.preview_bridge import (
    _crop_ephemeral_sheet_to_jpegs,
    _effective_pimg_diff,
    get_frame_bytes,
    request_thumbnails_batch,
)
from editor.server.server import create_server


def _make_png_bytes(color=(120, 180, 240, 255), size=(16, 12)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGBA", size, color).save(buf, format="PNG")
    return buf.getvalue()


def _make_webp_bytes(color=(200, 100, 150, 200), size=(10, 10)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGBA", size, color).save(buf, format="WEBP")
    return buf.getvalue()


def _make_wav_bytes() -> bytes:
    # Minimal valid 44-byte RIFF/WAVE header + 4 bytes of silence
    data_size = 4
    return struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF", 36 + data_size, b"WAVE",
        b"fmt ", 16, 1, 1, 44100, 88200, 2, 16,
        b"data", data_size,
    ) + b"\x00\x00\x00\x00"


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


class TestCustomImportAndPerf(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.orig_meta = CUSTOM_META_PATH.read_bytes() if CUSTOM_META_PATH.exists() else None
        cls.server = create_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        if cls.orig_meta is not None:
            CUSTOM_META_PATH.write_bytes(cls.orig_meta)
        elif CUSTOM_META_PATH.exists():
            CUSTOM_META_PATH.unlink()

    def test_01_custom_spec_endpoint(self) -> None:
        code, spec = http_json(self.base_url, "GET", "/api/assets/custom/spec")
        self.assertEqual(code, 200)
        self.assertEqual(spec["schemaVersion"], 1)
        for cat in ("backgrounds", "characters", "cg", "bgm", "se", "voice", "ui"):
            self.assertIn(cat, spec["categories"])
        self.assertIn(".png", spec["supportedImageExts"])
        self.assertIn(".ogg", spec["supportedAudioExts"])
        self.assertEqual(spec["convertibleExts"][".webp"], ".png")

    def test_02_custom_import_png_wav_meta_and_delete(self) -> None:
        png_raw = _make_png_bytes()
        wav_raw = _make_wav_bytes()
        created_rels: list[str] = []
        try:
            c1, res = http_json(self.base_url, "POST", "/api/assets/custom/import", {
                "category": "auto",
                "conflictPolicy": "rename",
                "files": [
                    {
                        "filename": "__qa_test_bg.png",
                        "category": "backgrounds",
                        "displayName": "测试背景",
                        "tags": ["qa", "bg"],
                        "contentBase64": base64.b64encode(png_raw).decode("ascii"),
                    },
                    {
                        "filename": "__qa_test_se.wav",
                        "category": "se",
                        "contentBase64": base64.b64encode(wav_raw).decode("ascii"),
                    },
                ],
            })
            self.assertEqual(c1, 201)
            self.assertTrue(res["ok"])
            self.assertEqual(len(res["imported"]), 2)
            created_rels = [it["relPath"] for it in res["imported"]]
            bg_item = res["imported"][0]
            self.assertEqual(bg_item["width"], 16)
            self.assertEqual(bg_item["height"], 12)
            self.assertEqual(bg_item["category"], "backgrounds")

            c2, lst = http_json(self.base_url, "GET", "/api/assets/custom?category=backgrounds")
            self.assertEqual(c2, 200)
            self.assertTrue(any(x["relPath"] == bg_item["relPath"] for x in lst["items"]))
            self.assertGreaterEqual(lst["countsByCategory"].get("backgrounds", 0), 1)

            with urllib.request.urlopen(f"{self.base_url}/api/assets/custom/file?path={bg_item['relPath']}", timeout=5) as r:
                self.assertEqual(r.read(), png_raw)

            c3, upd = http_json(self.base_url, "POST", "/api/assets/custom/meta", {
                "relPath": bg_item["relPath"],
                "displayName": "已改名背景",
                "tags": ["renamed"],
            })
            self.assertEqual(c3, 200)
            self.assertEqual(upd["meta"]["displayName"], "已改名背景")

            for rel in list(created_rels):
                cd, dr = http_json(self.base_url, "DELETE", f"/api/assets/custom/file?path={rel}")
                self.assertEqual(cd, 200)
                self.assertTrue(dr["ok"])
                created_rels.remove(rel)
        finally:
            for rel in created_rels:
                p = CUSTOM_ASSETS_ROOT / rel
                if p.exists():
                    p.unlink()
            for sub in ("backgrounds", "se"):
                d = CUSTOM_ASSETS_ROOT / sub
                if d.exists() and not any(d.iterdir()):
                    d.rmdir()

    def test_03_custom_import_security_and_validation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "custom"
            meta = Path(td) / "meta.json"
            root.mkdir()
            (root / "README.md").write_text("keep", encoding="utf-8")

            # Fake PNG magic bytes rejected
            bad = import_custom_assets("backgrounds", [{"filename": "fake.png", "contentBytes": b"not_a_png_file_data"}], custom_root=root, meta_path=meta)
            self.assertFalse(bad["ok"])
            self.assertEqual(bad["errors"][0]["code"], "VALIDATION_ERROR")

            # MP3 rejected with conversion advice
            mp3 = import_custom_assets("bgm", [{"filename": "song.mp3", "contentBytes": b"ID3xxxxxxxxxxxx"}], custom_root=root, meta_path=meta)
            self.assertFalse(mp3["ok"])
            self.assertIn("OGG", mp3["errors"][0]["error"].upper())

            # WebP rejected when auto_convert=False, converted to PNG when True
            wp = _make_webp_bytes()
            wp_no = import_custom_assets("backgrounds", [{"filename": "pic.webp", "contentBytes": wp}], auto_convert=False, custom_root=root, meta_path=meta)
            self.assertFalse(wp_no["ok"])
            wp_yes = import_custom_assets("backgrounds", [{"filename": "pic.webp", "contentBytes": wp}], auto_convert=True, custom_root=root, meta_path=meta)
            self.assertTrue(wp_yes["ok"])
            self.assertTrue(wp_yes["imported"][0]["relPath"].endswith(".png"))
            self.assertEqual(wp_yes["imported"][0]["convertedFrom"], ".webp")

            # Kind mismatch rejected
            mm = import_custom_assets("bgm", [{"filename": "img.png", "contentBytes": _make_png_bytes()}], custom_root=root, meta_path=meta)
            self.assertFalse(mm["ok"])

            # Conflict policies: reject / rename / overwrite
            png_a = _make_png_bytes((10, 20, 30, 255))
            png_b = _make_png_bytes((200, 10, 10, 255))
            first = import_custom_assets("cg", [{"filename": "hero.png", "contentBytes": png_a}], custom_root=root, meta_path=meta)
            self.assertTrue(first["ok"])
            rej = import_custom_assets("cg", [{"filename": "hero.png", "contentBytes": png_b}], conflict_policy="reject", custom_root=root, meta_path=meta)
            self.assertEqual(rej["errors"][0]["code"], "CONFLICT_EXISTS")
            ren = import_custom_assets("cg", [{"filename": "hero.png", "contentBytes": png_b}], conflict_policy="rename", custom_root=root, meta_path=meta)
            self.assertTrue(ren["imported"][0]["relPath"].endswith("hero_1.png"))
            ovr = import_custom_assets("cg", [{"filename": "hero.png", "contentBytes": png_b}], conflict_policy="overwrite", custom_root=root, meta_path=meta)
            self.assertTrue(ovr["ok"])
            self.assertEqual((root / "cg" / "hero.png").read_bytes(), png_b)

            # Deleting README.md blocked
            with self.assertRaises(Exception):
                delete_custom_asset("README.md", custom_root=root, meta_path=meta)

            # Traversal over HTTP rejected
            c_trav, _ = http_json(self.base_url, "DELETE", "/api/assets/custom/file?path=..%2F..%2Fconfig%2Fmod.json")
            self.assertEqual(c_trav, 403)

    def test_04_censored_pimg_default_diff(self) -> None:
        self.assertEqual(_effective_pimg_diff("ev103a_censored.pimg", ""), "Aa")
        self.assertEqual(_effective_pimg_diff("ev704a_censored.pimg", ""), "Aa")
        self.assertEqual(_effective_pimg_diff("ev101a.pimg", ""), "")
        self.assertEqual(_effective_pimg_diff("ev103a_censored.pimg", "Ba"), "Ba")

    def test_05_deterministic_sort_consistency(self) -> None:
        r_cat = query_assets(asset_type="cg", page=1, page_size=60)
        cat_ids = [x["assetId"] for x in r_cat["items"]]
        self.assertEqual(cat_ids, sorted(cat_ids))
        r_off = query_official_assets(asset_type="cg", page=1, page_size=60)
        if r_off.get("ok") and r_off.get("items"):
            off_ids = [x["assetId"] for x in r_off["items"]]
            self.assertEqual(off_ids, sorted(off_ids))

    def test_06_thumbs_batch_endpoint_and_sheet_cleanup(self) -> None:
        code, res = http_json(self.base_url, "POST", "/api/assets/preview/thumbs", {
            "assetIds": ["bg_001", "cg_006"],
            "options": {"maxW": 240, "maxH": 135},
        })
        self.assertEqual(code, 200)
        self.assertIn("items", res)
        if not res.get("ok"):
            self.assertEqual(res.get("code"), "BRIDGE_OFFLINE")

        # Verify contact sheet crop encodes JPEG and ALWAYS deletes temp BMP
        with tempfile.TemporaryDirectory() as td:
            sheet_bmp = Path(td) / "sheet_test.bmp"
            sheet = Image.new("RGB", (480, 135), (20, 17, 22))
            sheet.paste(Image.new("RGB", (240, 135), (255, 0, 0)), (0, 0))
            sheet.paste(Image.new("RGB", (240, 135), (0, 255, 0)), (240, 0))
            sheet.save(sheet_bmp, format="BMP")

            t0 = time.perf_counter()
            cropped = _crop_ephemeral_sheet_to_jpegs(
                sheet_bmp,
                [
                    {"id": "a1", "ok": True, "col": 0, "row": 0, "origW": 1920, "origH": 1080},
                    {"id": "a2", "ok": True, "col": 1, "row": 0, "origW": 1920, "origH": 1080},
                ],
                240,
                135,
            )
            dt_ms = (time.perf_counter() - t0) * 1000.0
            self.assertFalse(sheet_bmp.exists(), "Temp sheet BMP MUST be deleted immediately!")
            self.assertIn("a1", cropped)
            self.assertIn("a2", cropped)
            self.assertTrue(cropped["a1"][0].startswith(b"\xff\xd8\xff"))
            self.assertLess(dt_ms, 200.0)

    def test_07_custom_character_auto_register_and_costume_crud(self) -> None:
        png_a = _make_png_bytes((255, 120, 120, 255), (20, 30))
        png_b = _make_png_bytes((120, 255, 120, 255), (20, 30))
        created_rels: list[str] = []
        char_id = "qa_test_char"
        try:
            # 1) Import character image with charId / dress / expression -> auto-registers character
            c1, imp = http_json(self.base_url, "POST", "/api/assets/custom/import", {
                "category": "characters",
                "conflictPolicy": "overwrite",
                "files": [{
                    "filename": "qa_test_char_casual_normal.png",
                    "category": "characters",
                    "displayName": "测试角色",
                    "charId": char_id,
                    "charName": "QA测试角色",
                    "dress": "casual",
                    "expression": "normal",
                    "contentBase64": base64.b64encode(png_a).decode("ascii"),
                }],
            })
            self.assertEqual(c1, 201)
            self.assertTrue(imp["ok"])
            self.assertEqual(imp["imported"][0]["characterId"], char_id)
            rel_a = imp["imported"][0]["relPath"]
            created_rels.append(rel_a)

            # Verify character appears in GET /api/assets/custom/characters and GET /api/assets/custom
            c2, chars_res = http_json(self.base_url, "GET", "/api/assets/custom/characters")
            self.assertEqual(c2, 200)
            self.assertTrue(chars_res["ok"])
            found = next((c for c in chars_res["characters"] if c["id"] == char_id), None)
            self.assertIsNotNone(found)
            self.assertEqual(found["name"], "QA测试角色")
            self.assertEqual(found["dresses"]["casual"]["normal"], rel_a)

            c2b, lst_res = http_json(self.base_url, "GET", "/api/assets/custom?category=characters")
            self.assertEqual(c2b, 200)
            self.assertIn("characters", lst_res)
            self.assertTrue(any(c["id"] == char_id for c in lst_res["characters"]))

            # 2) Import second split image and upsert second costume/expression via POST
            c3, imp2 = http_json(self.base_url, "POST", "/api/assets/custom/import", {
                "category": "characters",
                "conflictPolicy": "overwrite",
                "files": [{
                    "filename": "qa_test_char_school_smile.png",
                    "category": "characters",
                    "charId": char_id,
                    "dress": "school",
                    "expression": "smile",
                    "contentBase64": base64.b64encode(png_b).decode("ascii"),
                }],
            })
            self.assertEqual(c3, 201)
            rel_b = imp2["imported"][0]["relPath"]
            created_rels.append(rel_b)

            c4, up = http_json(self.base_url, "POST", "/api/assets/custom/characters", {
                "id": char_id,
                "name": "QA角色改名",
                "defaultDress": "school",
                "defaultPos": "left",
                "defaultScale": 1.15,
                "defaultZ": 3,
                "offsetY": -12,
                "dresses": {
                    "casual": {"normal": rel_a},
                    "school": {"smile": rel_b, "normal": rel_a},
                },
            })
            self.assertEqual(c4, 200)
            self.assertTrue(up["ok"])
            self.assertEqual(up["character"]["name"], "QA角色改名")
            self.assertEqual(up["character"]["defaultDress"], "school")
            self.assertEqual(up["character"]["defaultPos"], "left")
            self.assertEqual(up["character"]["dresses"]["school"]["smile"], rel_b)

            # 3) Unsafe path traversal rejected with 403 Forbidden
            c_bad, _ = http_json(self.base_url, "POST", "/api/assets/custom/characters", {
                "id": char_id,
                "name": "Bad",
                "dresses": {"x": {"normal": "../../config/mod.json"}},
            })
            self.assertEqual(c_bad, 403)

            # 4) Deleting character removes registry entry cleanly
            c_del, del_res = http_json(self.base_url, "DELETE", f"/api/assets/custom/characters/{char_id}")
            self.assertEqual(c_del, 200)
            self.assertTrue(del_res["ok"])
            c_chk, chk_res = http_json(self.base_url, "GET", "/api/assets/custom/characters")
            self.assertEqual(c_chk, 200)
            self.assertFalse(any(c["id"] == char_id for c in chk_res["characters"]))
        finally:
            try:
                http_json(self.base_url, "DELETE", f"/api/assets/custom/characters/{char_id}")
            except Exception:
                pass
            for rel in created_rels:
                p = CUSTOM_ASSETS_ROOT / rel
                if p.exists():
                    p.unlink()

    def test_08_asset_api_caches_and_dead_files_removed(self) -> None:
        from editor.server import asset_api

        idx1 = asset_api.get_catalog_path_index()
        idx2 = asset_api.get_catalog_path_index()
        self.assertIs(idx1, idx2)
        self.assertGreater(len(idx1), 500)

        with tempfile.TemporaryDirectory() as td:
            meta_p = Path(td) / "meta.json"
            asset_api._save_custom_meta({"schemaVersion": 1, "items": {"a.png": {"displayName": "v1"}}, "characters": {}}, meta_p)
            m1 = asset_api._load_custom_meta(meta_p)
            self.assertEqual(m1["items"]["a.png"]["displayName"], "v1")
            # Mutate returned copy and confirm cache is isolated
            m1["items"]["a.png"]["displayName"] = "mutated"
            m2 = asset_api._load_custom_meta(meta_p)
            self.assertEqual(m2["items"]["a.png"]["displayName"], "v1")
            # Overwrite via _save_custom_meta and verify immediate refresh
            asset_api._save_custom_meta({"schemaVersion": 1, "items": {"a.png": {"displayName": "v2"}}, "characters": {}}, meta_p)
            m3 = asset_api._load_custom_meta(meta_p)
            self.assertEqual(m3["items"]["a.png"]["displayName"], "v2")

        dead_files = [
            "editor/frontend/components/asset_browser.js",
            "editor/frontend/components/diagnostics_panel.js",
            "editor/frontend/components/toolbar.js",
            "editor/frontend/js/asset_browser.js",
            "editor/frontend/js/preview/preview_controls.js",
        ]
        for rel in dead_files:
            self.assertFalse((PROJECT_ROOT / rel).exists(), f"Dead file should be removed: {rel}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
