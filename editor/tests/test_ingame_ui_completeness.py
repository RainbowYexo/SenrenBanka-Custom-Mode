"""Regression tests for completed in-game official UI & navigation modules (v0.7.0)."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MOD_ROOT = PROJECT_ROOT / "SenrenBankaCustomMod"
ENGINE_DIR = MOD_ROOT / "engine"
MAIN_TJS = MOD_ROOT / "scripts" / "main.tjs"

NEW_ENGINE_MODULES = [
    "UserSettingsManager.tjs",
    "FavVoiceManager.tjs",
    "JumpHistoryManager.tjs",
    "FlowchartOverlay.tjs",
    "SystemOverlays.tjs",
]

REQUIRED_QUICKMENU_ACTIONS = [
    "lock_toggle",
    "custom_qm",
    "save",
    "load",
    "qsave",
    "qload",
    "system",
    "prev_choice",
    "prev_scene",
    "backskip",
    "prev_line",
    "log",
    "auto",
    "skip",
    "next_scene",
    "next_choice",
    "flowchart",
    "volume",
    "voice",
    "fav_voice",
    "hide",
]

HARDCODED_PATTERNS = [
    re.compile(r"yexo", re.IGNORECASE),
    re.compile(r"d:[\\/]+projects[\\/]+senrenbanka", re.IGNORECASE),
    re.compile(r"d:[\\/]+steam[\\/]+steamapps", re.IGNORECASE),
]


def _read_tjs(path: Path) -> str:
    raw = path.read_bytes()
    if not raw.startswith(b"\xff\xfe"):
        raise AssertionError(f"{path.name} missing UTF-16LE BOM")
    return raw[2:].decode("utf-16-le")


def _strip_comments_and_strings(src: str) -> str:
    """Simple scanner removing // line comments, /* */ block comments, and quoted strings."""
    out: list[str] = []
    i = 0
    n = len(src)
    while i < n:
        ch = src[i]
        nxt = src[i + 1] if i + 1 < n else ""
        if ch == "/" and nxt == "/":
            i += 2
            while i < n and src[i] != "\n":
                i += 1
        elif ch == "/" and nxt == "*":
            i += 2
            while i + 1 < n and not (src[i] == "*" and src[i + 1] == "/"):
                i += 1
            i += 2
        elif ch in ('"', "'"):
            quote = ch
            i += 1
            while i < n:
                if src[i] == "\\":
                    i += 2
                    continue
                if src[i] == quote:
                    i += 1
                    break
                i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _check_balanced(src: str, name: str) -> None:
    stripped = _strip_comments_and_strings(src)
    stack: list[tuple[str, int]] = []
    pairs = {"}": "{", ")": "(", "]": "["}
    for idx, ch in enumerate(stripped):
        if ch in ("{", "(", "["):
            stack.append((ch, idx))
        elif ch in pairs:
            if not stack or stack[-1][0] != pairs[ch]:
                raise AssertionError(f"{name}: unmatched '{ch}' at stripped pos {idx}")
            stack.pop()
    if stack:
        raise AssertionError(f"{name}: unclosed delimiters remaining: {stack[:5]}")


class TestInGameUiCompleteness(unittest.TestCase):
    def test_01_all_tjs_utf16le_bom_and_syntax_guards(self) -> None:
        targets = (
            list((MOD_ROOT / "bootstrap").glob("*.tjs"))
            + list(ENGINE_DIR.glob("*.tjs"))
            + list((MOD_ROOT / "scripts").glob("*.tjs"))
        )
        self.assertGreaterEqual(len(targets), 20)
        for path in targets:
            txt = _read_tjs(path)
            if path.name == "OriginalAudioPreview.tjs":
                continue
            code = _strip_comments_and_strings(txt)
            self.assertNotIn("finally", re.findall(r"\b[a-zA-Z_]\w*\b", code), f"{path.name} uses forbidden finally")
            self.assertNotIn("\\ufeff", txt.lower(), f"{path.name} uses forbidden \\ufeff literal")
            self.assertNotIn("lastIndexOf", code, f"{path.name} uses forbidden lastIndexOf")
            for pat in HARDCODED_PATTERNS:
                self.assertIsNone(pat.search(txt), f"{path.name} contains hardcoded path /{pat.pattern}/")
            _check_balanced(txt, path.name)

    def test_02_new_modules_exist_and_avoid_bare_new_layer_and_closures(self) -> None:
        for fname in NEW_ENGINE_MODULES:
            p = ENGINE_DIR / fname
            self.assertTrue(p.is_file(), f"Missing {p}")
            txt = _read_tjs(p)
            code = _strip_comments_and_strings(txt)
            self.assertIsNone(re.search(r"\bnew\s+Layer\s*\(", code), f"{fname} must use new global.Layer(...)")
            # Ensure no inline anonymous JS-style closures passed to openConfirm
            self.assertNotIn("openConfirm(", "")  # sanity
            self.assertNotRegex(code, r"openConfirm\s*\([^;]*\bfunction\s*\(", f"{fname} passes anonymous function to openConfirm")

    def test_03_all_21_quickmenu_actions_wired_in_renderer_and_main(self) -> None:
        ui_txt = _read_tjs(ENGINE_DIR / "OriginalUiRenderer.tjs")
        main_txt = _read_tjs(MAIN_TJS)

        for forbidden in ("未接入", "noop_prev", "noop_next", "noop_flow"):
            self.assertNotIn(forbidden, ui_txt, f"OriginalUiRenderer.tjs still contains '{forbidden}'")
            self.assertNotIn(forbidden, main_txt, f"main.tjs still contains '{forbidden}'")

        for act in REQUIRED_QUICKMENU_ACTIONS:
            self.assertIn(f'"id" => "{act}"', ui_txt, f"OriginalUiRenderer.tjs missing quickmenu id '{act}'")
            self.assertIn(f'act == "{act}"', main_txt, f"main.tjs missing handler for '{act}'")

        for mod in NEW_ENGINE_MODULES:
            self.assertIn(f'"engine/{mod}"', main_txt, f"main.tjs does not load engine/{mod}")

        for obj in (
            "volPopup.dispose()",
            "qmCustomOverlay.dispose()",
            "sysConfigOverlay.dispose()",
            "favVoiceOverlay.dispose()",
            "flowchartOverlay.dispose()",
            "jumpMgr.dispose()",
            "favVoiceMgr.dispose()",
            "settingsMgr.dispose()",
        ):
            self.assertIn(obj, main_txt, f"main.tjs close() missing {obj}")

    def test_04_save_manager_excludes_new_overlay_layers(self) -> None:
        sm_txt = _read_tjs(ENGINE_DIR / "SaveManager.tjs")
        for lid in (
            "__flowchart_root__",
            "__sys_config_root__",
            "__fav_voice_root__",
            "__qm_custom_root__",
            "__vol_popup__",
            "__autoskip_mark__",
        ):
            self.assertIn(f'"{lid}"', sm_txt, f"SaveManager.tjs missing thumbnail exclusion for {lid}")

    def test_05_original_ui_renderer_backlog_and_dynamic_helpers(self) -> None:
        ui_txt = _read_tjs(ENGINE_DIR / "OriginalUiRenderer.tjs")
        for sym in (
            "_scmPsdBuildIndex",
            "_scmPsdFindLayer",
            "_scmPsdExtractByIndex",
            "setBacklogCallbacks",
            "scrollBacklogBy",
            "applyQuickMenuVisibility",
            "setQuickMenuLocked",
            "onPointerMove",
            "setWindowOpacity",
            "setPlayModeMark",
            "setExternalOverlayOpen",
            "sl_qlod_cn.pimg",
            "@jump",
            "@fav",
            "@flowchart",
        ):
            self.assertIn(sym, ui_txt, f"OriginalUiRenderer.tjs missing {sym}")


if __name__ == "__main__":
    unittest.main()
