#!/usr/bin/env python3
"""Ensure UTF-8 BOM on Demo JSONs, add updateDisp() to OriginalAssetAdapter.tjs, and update scripts/main.tjs."""
from pathlib import Path

ROOT = Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod")

# 1. Ensure UTF-8 with BOM on story.json & manifest.json
for rel in ("stories/demo/story.json", "stories/manifest.json"):
    p = ROOT / rel
    txt = p.read_text(encoding="utf-8-sig")
    p.write_text(txt, encoding="utf-8-sig")
    assert p.read_bytes()[:3] == b"\xef\xbb\xbf"
    print(f"Verified UTF-8 BOM: {rel}")

# 2. Add srcLay.updateDisp() in OriginalAssetAdapter.tjs
oa = ROOT / "engine/OriginalAssetAdapter.tjs"
txt = oa.read_bytes().decode("utf-16")
old = "                        srcLay.refreshImage();\n"
new = "                        srcLay.refreshImage();\n                        try { srcLay.updateDisp(); } catch (eu) {}\n"
if old in txt and "srcLay.updateDisp()" not in txt:
    txt = txt.replace(old, new, 1)
old2 = "                } else {\n                    try { srcLay.refreshImage(); } catch (er) {}\n                }"
new2 = "                } else {\n                    try { srcLay.refreshImage(); } catch (er) {}\n                    try { srcLay.updateDisp(); } catch (eu2) {}\n                }"
if old2 in txt:
    txt = txt.replace(old2, new2, 1)
oa.write_text(txt, encoding="utf-16")
print("Updated OriginalAssetAdapter.tjs with PSDLayer.updateDisp()")

# 3. Rewrite scripts/main.tjs (UTF-16LE BOM) wiring OriginalAssetAdapter + OriginalAudioPreview + native font
MAIN_TJS = r'''// SenrenBanka Custom Mode - Original Asset Demo Main Entry
// Connects StoryEngine + CommandRegistry + RenderAdapter + OriginalAssetAdapter +
// SceneManager + CharacterManager + DialogueManager + OriginalAudioPreview
// to F9 hotkey & non-destructive title button.

class _SCMTitleButtonLayer extends Layer {
    var onClickFn;
    var hovered = false;
    var labelText = "";

    function _SCMTitleButtonLayer(win, par, text, w, h, cb) {
        super.Layer(win, par);
        setImageSize(w, h);
        setSizeToImageSize();
        hitType = htMask;
        hitThreshold = 0;
        cursor = crHandPoint;
        labelText = text;
        onClickFn = cb;
        redraw();
    }

    function redraw() {
        face = dfAuto;
        holdAlpha = false;
        fillRect(0, 0, width, height, 0x00000000);
        fillRect(0, 0, width, height, hovered ? 0xEE5C2B42 : 0xD81F1830);
        fillRect(0, 0, width, 2, 0xFFE8B86A);
        fillRect(0, height - 2, width, 2, 0xFFE8B86A);
        fillRect(0, 0, 2, height, 0xFFE8B86A);
        fillRect(width - 2, 0, 2, height, 0xFFE8B86A);
        font.face = "思源黑体 Medium";
        font.height = 24;
        font.bold = true;
        var tw = font.getTextWidth(labelText);
        var th = font.getTextHeight(labelText);
        drawText((width - tw) \ 2, (height - th) \ 2, labelText, 0xF9EFE0, 255, true, 220, 0x000000, 1, 1, 1);
    }

    function onMouseEnter() { hovered = true; redraw(); }
    function onMouseLeave() { hovered = false; redraw(); }
    function onMouseDown(x, y, button, shift) {
        if (button == mbLeft && onClickFn !== void) onClickFn();
    }
}

class _SCMStoryApp {
    var id = "demo_title_entry";
    var name = "自定义剧情模式 (原版素材 Demo)";
    var version = "0.4.3-orig";
    var vkF9  = 0x78;
    var vkEsc = 0x1B;
    var vkRet = 0x0D;
    var vkSpc = 0x20;
    var vkP   = 0x50;

    var isOpen = false;
    var savedBgmVol = -1;
    var titleBtn = void;
    var exitBtn = void;

    var registry = void;
    var engine = void;
    var adapter = void;
    var origAdapter = void;
    var audioPreview = void;
    var sceneMgr = void;
    var charMgr = void;
    var dlgMgr = void;
    var modulesLoaded = false;

    function _SCMStoryApp() {
        var ns = global.SenrenCustomMod;
        if (ns.config !== void && ns.config.hotkeyVk !== void) {
            vkF9 = int(ns.config.hotkeyVk);
        }
    }

    function ensureModules() {
        if (modulesLoaded) return true;
        var ns = global.SenrenCustomMod;
        var files = [
            "engine/CommandRegistry.tjs",
            "engine/StoryEngine.tjs",
            "engine/RenderAdapter.tjs",
            "engine/OriginalAssetAdapter.tjs",
            "engine/SceneManager.tjs",
            "engine/CharacterManager.tjs",
            "engine/DialogueManager.tjs",
            "engine/OriginalAudioPreview.tjs"
        ];
        try {
            for (var i = 0; i < files.count; i++) {
                var p = ns.root + files[i];
                if (!Storages.isExistentStorage(p)) {
                    throw new Exception("Missing engine module: " + p);
                }
                Scripts.execStorage(p);
            }
            modulesLoaded = true;
            ns.logInfo("All original-asset Demo engine modules loaded.");
            return true;
        } catch (e) {
            ns.logError("Failed to load engine modules: " + e.message);
            return false;
        }
    }

    function _onStageClick(x, y, button, shift) {
        if (!isOpen) return;
        if (button == mbLeft) {
            if (dlgMgr !== void) dlgMgr.onUserAdvance();
        } else if (button == mbRight) {
            close();
        }
    }

    function _onStoryEnded(eng, info) {
        global.SenrenCustomMod.logInfo("Story ended cleanly: " + info.endingId + " (" + info.title + ")");
        close();
    }

    function open() {
        var ns = global.SenrenCustomMod;
        if (isOpen) return;
        if (!ns.compat.isKagReady()) return;
        if (!ensureModules()) return;

        ns.logInfo("=== Opening Custom Story Demo (Original Mounted Assets) ===");
        if (titleBtn !== void && isvalid titleBtn) titleBtn.visible = false;

        try {
            if (typeof global.kag.bgm == "Object" && global.kag.bgm !== void) {
                savedBgmVol = global.kag.bgm.volume;
                global.kag.bgm.volume = 0;
            }
        } catch (e) {}

        adapter = new global.SenrenCustomMod.RenderAdapterClass(ns);
        if (!adapter.init()) {
            ns.logError("RenderAdapter init failed: " + adapter.lastError);
            return;
        }
        adapter.setRootMouseDown(_onStageClick);

        origAdapter  = new global.SenrenCustomMod.OriginalAssetAdapterClass(ns);
        var uiFont   = origAdapter.getNativeUiFontFace();
        audioPreview = new global.SenrenCustomMod.OriginalAudioPreviewClass(ns);

        registry = new global.SenrenCustomMod.CommandRegistryClass(ns);
        engine   = new global.SenrenCustomMod.StoryEngineClass(registry, ns);
        sceneMgr = new global.SenrenCustomMod.SceneManagerClass(adapter, ns, origAdapter);
        charMgr  = new global.SenrenCustomMod.CharacterManagerClass(adapter, ns, origAdapter);
        var dlgRenderer = new global.SenrenCustomMod.DialogueRendererOverlayClass(adapter, uiFont);
        dlgMgr   = new global.SenrenCustomMod.DialogueManagerClass(adapter, ns, dlgRenderer);

        sceneMgr.registerCommands(registry);
        charMgr.registerCommands(registry);
        dlgMgr.registerCommands(registry);
        audioPreview.registerCommands(registry);
        engine.onStoryEnd = _onStoryEnded;

        // Floating return button inside overlay
        exitBtn = new _SCMTitleButtonLayer(global.kag, adapter.rootLayer, "返回标题 (ESC / F9)", 280, 52, close);
        exitBtn.setPos(1600, 28);
        exitBtn.absolute = 900;
        exitBtn.visible = true;

        var storyPath = ns.root + "stories/demo/story.json";
        var baseDir   = ns.root + "stories/demo/";
        if (!engine.loadStoryFromFile(storyPath, baseDir)) {
            ns.logError("Failed to load demo story: " + storyPath);
            close();
            return;
        }

        isOpen = true;
        engine.start();
    }

    function togglePause() {
        if (!isOpen || engine === void) return;
        if (engine.state == "paused") {
            engine.resume();
            if (dlgMgr !== void) dlgMgr.resume();
        } else {
            engine.pause();
            if (dlgMgr !== void) dlgMgr.pause();
        }
    }

    function close() {
        var ns = global.SenrenCustomMod;
        if (!isOpen && adapter === void) return;
        ns.logInfo("=== Closing Custom Story Demo & Cleaning Stage ===");
        isOpen = false;

        if (engine !== void) { engine.stop(); engine = void; }
        if (audioPreview !== void) { audioPreview.dispose(); audioPreview = void; }
        if (dlgMgr !== void) { dlgMgr.dispose(); dlgMgr = void; }
        if (charMgr !== void) { charMgr.dispose(); charMgr = void; }
        if (sceneMgr !== void) { sceneMgr.dispose(); sceneMgr = void; }
        if (exitBtn !== void && isvalid exitBtn) { invalidate exitBtn; exitBtn = void; }
        if (origAdapter !== void) { origAdapter.dispose(); origAdapter = void; }
        if (adapter !== void) {
            var st = adapter.getStats();
            adapter.dispose();
            ns.logInfo("Stage disposed (alloc=" + st.allocCount + " free=" + st.freeCount + " activeBeforeDispose=" + st.activeCount + ")");
            adapter = void;
        }
        registry = void;

        try {
            if (savedBgmVol >= 0 && typeof global.kag.bgm == "Object" && global.kag.bgm !== void) {
                global.kag.bgm.volume = savedBgmVol;
                savedBgmVol = -1;
            }
        } catch (e) {}

        onTitleState(ns.compat.isOnTitleScreen());
        ns.logInfo("Returned to original game screen cleanly.");
    }

    function ensureTitleButton() {
        var ns = global.SenrenCustomMod;
        if (ns.config === void || !ns.config.enableTitleButton) return;
        if (!ns.compat.isKagReady()) return;
        if (titleBtn !== void && isvalid titleBtn) return;
        titleBtn = new _SCMTitleButtonLayer(global.kag, global.kag.fore.base, "自定义模式 (F9)", 250, 52, open);
        titleBtn.setPos(1630, 28);
        titleBtn.absolute = 1900000;
        titleBtn.visible = false;
        ns.logInfo("Created non-destructive floating Title button at (1630, 28).");
    }

    function onTitleState(isOnTitle) {
        var ns = global.SenrenCustomMod;
        if (isOpen) {
            if (titleBtn !== void && isvalid titleBtn) titleBtn.visible = false;
            return;
        }
        if (ns.config !== void && ns.config.enableTitleButton && isOnTitle) {
            ensureTitleButton();
            if (titleBtn !== void && isvalid titleBtn) titleBtn.visible = true;
        } else {
            if (titleBtn !== void && isvalid titleBtn) titleBtn.visible = false;
        }
    }

    function onKeyDown(key, shift) {
        if (key == vkF9) {
            if (isOpen) close();
            else open();
            return true;
        }
        if (isOpen) {
            if (key == vkEsc) { close(); return true; }
            if (key == vkP) { togglePause(); return true; }
            if (key == vkRet || key == vkSpc) {
                if (dlgMgr !== void) dlgMgr.onUserAdvance();
                return true;
            }
        }
        return false;
    }
}

global.SenrenCustomMod.demo = new _SCMStoryApp();
global.SenrenCustomMod.loader.registerMod(global.SenrenCustomMod.demo);
global.SenrenCustomMod.demo.onTitleState(global.SenrenCustomMod.compat.isOnTitleScreen());
'''
(ROOT / "scripts/main.tjs").write_text(MAIN_TJS, encoding="utf-16")
print("Updated scripts/main.tjs (UTF-16LE BOM)")
