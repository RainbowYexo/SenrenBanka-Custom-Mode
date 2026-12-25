"""Stage 5-5 QA tests: version 0.7.0, loopback guard, zero hardcoded personal paths,
safe start/stop editor scripts PID isolation, start_game dry-run, and release package audit.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from editor.server import EDITOR_VERSION
from editor.server.config import is_loopback_host
from editor.server.server import create_server
from tools.build_release_package import build_package


def _read_text_auto(path: Path) -> str:
    raw = path.read_bytes()
    if raw.startswith(b"\xff\xfe"):
        return raw[2:].decode("utf-16-le", errors="ignore")
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8", errors="ignore")
    return raw.decode("utf-8", errors="ignore")


class TestStage5Step5(unittest.TestCase):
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

    def test_01_version_0_5_5_and_loopback_guard(self) -> None:
        self.assertEqual(EDITOR_VERSION, "0.7.0")
        self.assertTrue(is_loopback_host("127.0.0.1"))
        self.assertTrue(is_loopback_host("localhost"))
        self.assertTrue(is_loopback_host("::1"))
        self.assertFalse(is_loopback_host("0.0.0.0"))
        self.assertFalse(is_loopback_host("192.168.1.5"))

        with urllib.request.urlopen(f"{self.base_url}/api/health", timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
        self.assertEqual(data["version"], "0.7.0")
        self.assertEqual(data["service"], "SenrenBanka Story Editor")
        self.assertIn("workspaceRoot", data)
        self.assertIn("ipcDir", data)
        self.assertIn("steamGameDir", data)

    def test_02_zero_hardcoded_personal_paths_in_runtime_and_server(self) -> None:
        patterns = [
            re.compile(r"yexo", re.IGNORECASE),
            re.compile(r"d:[\\/]+projects[\\/]+senrenbanka", re.IGNORECASE),
            re.compile(r"d:[\\/]+steam[\\/]+steamapps", re.IGNORECASE),
        ]
        targets: list[Path] = []
        for fname in ("start_editor.ps1", "stop_editor.ps1", "start_game.ps1", "enable_mod.ps1", "disable_mod.ps1"):
            targets.append(PROJECT_ROOT / fname)
        mod_root = PROJECT_ROOT / "SenrenBankaCustomMod"
        targets.extend((mod_root / "bootstrap").glob("*.tjs"))
        targets.extend((mod_root / "engine").glob("*.tjs"))
        targets.extend((mod_root / "scripts").glob("*.tjs"))
        targets.append(mod_root / "diagnostics" / "run_preview_bridge.tjs")
        targets.extend((PROJECT_ROOT / "editor" / "server").glob("*.py"))

        hits: list[str] = []
        for p in targets:
            txt = _read_text_auto(p)
            for pat in patterns:
                if pat.search(txt):
                    hits.append(f"{p.relative_to(PROJECT_ROOT)} matched /{pat.pattern}/")
        self.assertEqual(hits, [], f"Found hardcoded personal paths: {hits}")

    def test_03_start_stop_editor_scripts_safe_pid_isolation(self) -> None:
        # Spawn a harmless dummy python process to prove stop_editor.ps1 never kills unrelated python
        dummy = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        test_port = 18456
        pid_file = PROJECT_ROOT / "editor" / "data" / "editor_server.pid.json"
        try:
            start_res = subprocess.run(
                [
                    "powershell", "-ExecutionPolicy", "Bypass", "-File",
                    str(PROJECT_ROOT / "start_editor.ps1"),
                    "-Port", str(test_port),
                    "-NoBrowser",
                ],
                cwd=str(PROJECT_ROOT),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=20,
            )
            self.assertEqual(start_res.returncode, 0, start_res.stderr or start_res.stdout)
            self.assertTrue(pid_file.is_file())
            meta = json.loads(pid_file.read_text(encoding="utf-8"))
            ipc_dir = Path(meta["ipcDir"])

            with urllib.request.urlopen(f"http://127.0.0.1:{test_port}/api/health", timeout=5) as resp:
                h = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(h["version"], "0.7.0")

            stop_res = subprocess.run(
                ["powershell", "-ExecutionPolicy", "Bypass", "-File", str(PROJECT_ROOT / "stop_editor.ps1")],
                cwd=str(PROJECT_ROOT),
                capture_output=True,
                text=True,
                timeout=15,
            )
            self.assertEqual(stop_res.returncode, 0, stop_res.stderr or stop_res.stdout)
            self.assertFalse(pid_file.exists())
            self.assertFalse(ipc_dir.exists())
            # Confirm dummy python process is STILL alive!
            self.assertIsNone(dummy.poll(), "stop_editor.ps1 killed an unrelated Python process!")
        finally:
            if dummy.poll() is None:
                dummy.terminate()
                try:
                    dummy.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    dummy.kill()

    def test_04_start_game_dry_run_validates_config(self) -> None:
        res = subprocess.run(
            ["powershell", "-ExecutionPolicy", "Bypass", "-File", str(PROJECT_ROOT / "start_game.ps1"), "-DryRun"],
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(res.returncode, 0, res.stderr or res.stdout)
        self.assertIn("[DRY-RUN] Mode=Normal", res.stdout)

    def test_05_release_package_audit(self) -> None:
        tmp_base = Path(tempfile.mkdtemp(prefix="sb_rel_audit_"))
        try:
            out_dir = tmp_base / "SenrenBankaCustomMod_0.7.0_test"
            audit = build_package("0.7.0", out_dir)
            self.assertTrue(audit["ok"], f"Release audit failed: {audit}")
            self.assertGreater(audit["fileCount"], 30)
            self.assertEqual(audit["forbiddenHits"], [])
            self.assertEqual(audit["privateHits"], [])
            self.assertEqual(audit["hardcodedHits"], [])
        finally:
            shutil.rmtree(tmp_base, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
