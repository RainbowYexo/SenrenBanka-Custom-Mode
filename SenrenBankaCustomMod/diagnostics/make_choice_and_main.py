#!/usr/bin/env python3
"""Generate engine/ChoiceManager.tjs (UTF-16LE BOM) reusing official image/select_normal.png & select_on.png."""
from pathlib import Path

ROOT = Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod")

CHOICE_MGR_TJS = r'''// SenrenBanka Custom Mode - Phase 4 Step 4 ChoiceManager
// Reuses official 《千恋＊万花》 pill-shaped Ichimatsu selection buttons:
//   - image/select_normal.png (1002x146 dark charcoal + gold/silver flakes)
//   - image/select_on.png     (1002x146 vermilion-mahogany + sakura flakes)
//   - Verified native font `思源黑体 Medium`
// Supports 2-6 options, mouse click, keyboard Up/Down (skipping locked), Enter/Space confirm,
// ESC cancel (when allowCancel == true), default highlight, locked/disabled visual state,
// non-blocking fade-in, pause/resume, anti-double-confirm guard, and full layer cleanup.

class _SCMChoiceBtnLayer extends Layer {
    var index = 0;
    var manager = void;
    var optionData = void;
    var btnW = 920;
    var btnH = 74;
    var normalTex = void;
    var onTex = void;
    var focused = false;
    var enabled = true;
    var fontFace = "思源黑体 Medium";

    function _SCMChoiceBtnLayer(win, par, idx, mgr, opt, w, h, nTex, oTex, fFace) {
        super.Layer(win, par);
        index = idx;
        manager = mgr;
        optionData = opt;
        btnW = w;
        btnH = h;
        normalTex = nTex;
        onTex = oTex;
        fontFace = fFace;
        enabled = (typeof opt.enabled == "undefined" || opt.enabled) ? true : false;

        setImageSize(btnW, btnH);
        setSizeToImageSize();
        hitType = htMask;
        hitThreshold = 0;
        cursor = enabled ? crHandPoint : crDefault;
        redraw();
    }

    function setFocused(v) {
        var b = (v && enabled) ? true : false;
        if (focused != b) {
            focused = b;
            redraw();
        }
    }

    function redraw() {
        type = ltAlpha;
        face = dfAuto;
        holdAlpha = false;
        fillRect(0, 0, btnW, btnH, 0x00000000);

        var tex = (focused && enabled) ? onTex : normalTex;
        if (tex !== void && isvalid tex) {
            stretchCopy(0, 0, btnW, btnH, tex, 0, 0, tex.imageWidth, tex.imageHeight, stFastLinear);
        } else {
            fillRect(0, 0, btnW, btnH, focused ? 0xEE533432 : 0xEE191919);
            fillRect(0, 0, btnW, 2, focused ? 0xFFF3C677 : 0xFFB09A78);
            fillRect(0, btnH - 2, btnW, 2, focused ? 0xFFF3C677 : 0xFFB09A78);
        }

        opacity = enabled ? 255 : 155;

        var label = optionData.text;
        if (!enabled) {
            var lt = (typeof optionData.lockedText == "String" && optionData.lockedText != "")
                     ? optionData.lockedText : "未解锁";
            label = "［" + lt + "］ " + label;
        }

        font.face = fontFace;
        font.height = (btnH >= 68) ? 26 : 23;
        font.bold = (focused && enabled);
        var tw = font.getTextWidth(label);
        var th = font.getTextHeight(label);
        var tx = (btnW - tw) \ 2;
        var ty = (btnH - th) \ 2;
        if (tx < 36) tx = 36;
        var col = !enabled ? 0xA8A098 : (focused ? 0xFFF4D4 : 0xF7F1E7);
        drawText(tx, ty, label, col, 255, true, 240, 0x000000, 2, 1, 1);
    }

    function onMouseEnter() {
        if (enabled && manager !== void) manager.setSelectedIndex(index);
    }

    function onMouseDown(x, y, button, shift) {
        if (button == mbLeft && manager !== void) {
            manager.clickOption(index);
        }
    }
}

class _SCMChoicePromptBridge {
    var mgr = void;
    function _SCMChoicePromptBridge(m) { mgr = m; }
    function handle(engine, promptText, options, choiceMeta = void) {
        if (mgr !== void) mgr.showChoices(engine, promptText, options, choiceMeta);
    }
}

class _SCMChoiceManager {
    var adapter = void;
    var logger = void;
    var fontFace = "思源黑体 Medium";
    var rootId = "__choice_root__";
    var zRoot = 600; // above official dialogue UI (500), below backlog (700)

    var normalTexCache = void;
    var onTexCache = void;
    var btnLayers = [];
    var promptLayer = void;

    var isActive = false;
    var isPaused = false;
    var confirming = false;     // anti-double-confirm lock
    var currentEngine = void;
    var currentOptions = [];
    var selectedIndex = 0;
    var allowCancel = false;
    var promptText = "";

    // Fade-in animation state
    var fadeTimer = void;
    var fadeElapsed = 0;
    var fadeDuration = 220;
    var fadeLastTick = 0;

    // Telemetry
    var showCount = 0;
    var confirmCount = 0;
    var rejectCount = 0;
    var cancelCount = 0;

    function _SCMChoiceManager(renderAdapter, preferredFont = "思源黑体 Medium", logObj = void) {
        adapter = renderAdapter;
        logger = logObj;
        if (typeof preferredFont == "String" && preferredFont != "") fontFace = preferredFont;
    }

    function _log(level, msg) {
        if (logger !== void && typeof logger.log == "Object") {
            logger.log(level, "[ChoiceManager] " + msg);
        } else if (typeof global.SenrenCustomMod != "undefined" &&
                   global.SenrenCustomMod !== void &&
                   typeof global.SenrenCustomMod.log == "Object") {
            global.SenrenCustomMod.log(level, "[ChoiceManager] " + msg);
        }
    }

    function _ensureTextures() {
        if (normalTexCache === void || !isvalid normalTexCache) {
            if (Storages.isExistentStorage("image/select_normal.png")) {
                normalTexCache = new Layer(global.kag, global.kag.fore.base);
                normalTexCache.visible = false;
                normalTexCache.loadImages("image/select_normal.png");
            }
        }
        if (onTexCache === void || !isvalid onTexCache) {
            if (Storages.isExistentStorage("image/select_on.png")) {
                onTexCache = new Layer(global.kag, global.kag.fore.base);
                onTexCache.visible = false;
                onTexCache.loadImages("image/select_on.png");
            }
        }
    }

    function _stopFadeTimer() {
        if (fadeTimer !== void && isvalid fadeTimer) {
            fadeTimer.enabled = false;
            invalidate fadeTimer;
        }
        fadeTimer = void;
    }

    function _clearWidgets() {
        _stopFadeTimer();
        for (var i = 0; i < btnLayers.count; i++) {
            if (btnLayers[i] !== void && isvalid btnLayers[i]) invalidate btnLayers[i];
        }
        btnLayers = [];
        if (promptLayer !== void && isvalid promptLayer) {
            invalidate promptLayer;
        }
        promptLayer = void;
        if (adapter !== void && adapter.hasLayer(rootId)) {
            adapter.destroyLayer(rootId);
        }
    }

    function _applyFadeProgress() {
        if (adapter === void || !adapter.hasLayer(rootId)) return;
        var t = (fadeDuration > 0) ? (real(fadeElapsed) / real(fadeDuration)) : 1.0;
        if (t > 1.0) t = 1.0;
        if (t < 0.0) t = 0.0;
        adapter.setLayerOpacity(rootId, int(Math.round(255.0 * t)));
    }

    function _onFadeTick() {
        if (!isActive || isPaused) return;
        var now = System.getTickCount();
        var dt = now - fadeLastTick;
        if (dt < 0) dt = 0;
        if (dt > 100) dt = 100;
        fadeLastTick = now;
        fadeElapsed += dt;
        _applyFadeProgress();
        if (fadeElapsed >= fadeDuration) {
            _stopFadeTimer();
            if (adapter !== void && adapter.hasLayer(rootId)) {
                adapter.setLayerOpacity(rootId, 255);
            }
        }
    }

    function stepFadeManual(ms) {
        if (!isActive || isPaused) return;
        fadeElapsed += int(ms);
        _applyFadeProgress();
        if (fadeElapsed >= fadeDuration) _stopFadeTimer();
    }

    function showChoices(engine, prompt, options, choiceMeta = void) {
        if (adapter === void || !adapter.ensureReady()) return false;
        _clearWidgets();
        _ensureTextures();

        if (typeof options != "Object" || options === void || options.count == 0) {
            return false;
        }
        // Support up to 6 visible options per design spec
        var count = (options.count > 6) ? 6 : options.count;
        currentEngine = engine;
        currentOptions = [];
        for (var i = 0; i < count; i++) currentOptions.add(options[i]);
        promptText = (typeof prompt == "String") ? prompt : "";
        allowCancel = (choiceMeta !== void && typeof choiceMeta.allowCancel != "undefined" && choiceMeta.allowCancel);
        var defIdx = (choiceMeta !== void && typeof choiceMeta.defaultIndex != "undefined") ? int(choiceMeta.defaultIndex) : 0;

        // Validate default selected index (first enabled option)
        selectedIndex = -1;
        if (defIdx >= 0 && defIdx < count && currentOptions[defIdx].enabled) {
            selectedIndex = defIdx;
        } else {
            for (var k = 0; k < count; k++) {
                if (currentOptions[k].enabled) { selectedIndex = k; break; }
            }
        }

        // Layout strictly within y=60..770 (zero overlap with official bottom window y=817..1080!)
        adapter.createLayer(rootId, zRoot, adapter.width, 790);
        adapter.setLayerPos(rootId, 0, 0);
        adapter.setLayerOpacity(rootId, 0);
        var rootLay = adapter.getLayer(rootId);
        rootLay.type = ltAlpha;
        rootLay.face = dfAuto;
        rootLay.holdAlpha = false;
        rootLay.fillRect(0, 0, adapter.width, 790, 0x00000000);
        rootLay.hitThreshold = 256; // pass-through outside buttons

        var btnW = 920;
        var btnH = (count <= 4) ? 78 : 66;
        var gap  = (count <= 4) ? 26 : 16;
        var promptH = (promptText != "") ? 58 : 0;
        var totalH = promptH + (promptH > 0 ? 22 : 0) + count * btnH + (count - 1) * gap;
        var startY = (760 - totalH) \ 2;
        if (startY < 48) startY = 48;
        var btnX = (adapter.width - btnW) \ 2;

        var y = startY;
        if (promptText != "") {
            promptLayer = new Layer(global.kag, rootLay);
            promptLayer.setImageSize(btnW, promptH);
            promptLayer.setSizeToImageSize();
            promptLayer.setPos(btnX, y);
            promptLayer.type = ltAlpha;
            promptLayer.face = dfAuto;
            promptLayer.holdAlpha = false;
            promptLayer.fillRect(0, 0, btnW, promptH, 0xD8211828);
            promptLayer.fillRect(0, 0, btnW, 2, 0xFFE8B86A);
            promptLayer.fillRect(0, promptH - 2, btnW, 2, 0xFFE8B86A);
            promptLayer.font.face = fontFace;
            promptLayer.font.height = 24;
            promptLayer.font.bold = true;
            var pw = promptLayer.font.getTextWidth(promptText);
            promptLayer.drawText((btnW - pw) \ 2, 16, promptText, 0xFFE9BA, 255, true, 240, 0x000000, 2, 1, 1);
            promptLayer.visible = true;
            y += promptH + 22;
        }

        for (var j = 0; j < count; j++) {
            var opt = currentOptions[j];
            var bl = new _SCMChoiceBtnLayer(global.kag, rootLay, j, this, opt, btnW, btnH, normalTexCache, onTexCache, fontFace);
            bl.setPos(btnX, y);
            bl.absolute = 10 + j;
            bl.visible = true;
            bl.setFocused(j == selectedIndex);
            btnLayers.add(bl);
            y += btnH + gap;
        }

        isActive = true;
        isPaused = false;
        confirming = false;
        showCount++;
        adapter.setLayerVisible(rootId, true);

        // Non-blocking fade-in
        fadeElapsed = 0;
        fadeLastTick = System.getTickCount();
        fadeTimer = new Timer(_onFadeTick, "");
        fadeTimer.interval = 16;
        fadeTimer.enabled = true;

        _log("INFO", "Displayed " + count + " choices (prompt='" + promptText + "' selected=" + selectedIndex + " allowCancel=" + allowCancel + ")");
        return true;
    }

    function setSelectedIndex(idx) {
        if (!isActive || isPaused || confirming) return false;
        if (idx < 0 || idx >= currentOptions.count) return false;
        if (!currentOptions[idx].enabled) {
            rejectCount++;
            return false;
        }
        selectedIndex = idx;
        for (var i = 0; i < btnLayers.count; i++) {
            if (btnLayers[i] !== void && isvalid btnLayers[i]) {
                btnLayers[i].setFocused(i == selectedIndex);
            }
        }
        return true;
    }

    function moveSelection(delta) {
        if (!isActive || isPaused || confirming || currentOptions.count == 0) return false;
        var n = currentOptions.count;
        var step = (delta >= 0) ? 1 : -1;
        var idx = selectedIndex;
        if (idx < 0) idx = (step > 0) ? -1 : 0;
        for (var tries = 0; tries < n; tries++) {
            idx = (idx + step + n) % n;
            if (currentOptions[idx].enabled) {
                return setSelectedIndex(idx);
            }
        }
        return false;
    }

    function clickOption(idx) {
        if (!isActive || isPaused || confirming) {
            rejectCount++;
            return false;
        }
        if (idx < 0 || idx >= currentOptions.count || !currentOptions[idx].enabled) {
            rejectCount++;
            _log("WARN", "Rejected invalid/locked click on option [" + idx + "]");
            return false;
        }
        selectedIndex = idx;
        return confirmSelected();
    }

    function confirmSelected() {
        if (!isActive || isPaused || confirming) {
            rejectCount++;
            return false;
        }
        if (selectedIndex < 0 || selectedIndex >= currentOptions.count || !currentOptions[selectedIndex].enabled) {
            rejectCount++;
            return false;
        }
        confirming = true;
        var chosenIdx = selectedIndex;
        var eng = currentEngine;
        close();
        confirmCount++;
        if (eng !== void && typeof eng.selectChoice == "Object") {
            return eng.selectChoice(chosenIdx);
        }
        return true;
    }

    function tryCancel() {
        if (!isActive || isPaused || !allowCancel) return false;
        var eng = currentEngine;
        close();
        cancelCount++;
        if (eng !== void && typeof eng.cancelChoice == "Object") {
            return eng.cancelChoice();
        }
        return true;
    }

    function pause() {
        if (isActive && !isPaused) {
            isPaused = true;
            if (fadeTimer !== void && isvalid fadeTimer) fadeTimer.enabled = false;
        }
    }

    function resume() {
        if (isActive && isPaused) {
            isPaused = false;
            fadeLastTick = System.getTickCount();
            if (fadeTimer !== void && isvalid fadeTimer) fadeTimer.enabled = true;
        }
    }

    function close() {
        isActive = false;
        isPaused = false;
        confirming = false;
        currentEngine = void;
        currentOptions = [];
        selectedIndex = -1;
        allowCancel = false;
        _clearWidgets();
    }

    function clear() {
        close();
        if (normalTexCache !== void && isvalid normalTexCache) { invalidate normalTexCache; normalTexCache = void; }
        if (onTexCache !== void && isvalid onTexCache) { invalidate onTexCache; onTexCache = void; }
    }

    function dispose() {
        clear();
    }
}

if (typeof global.SenrenCustomMod == "undefined" || global.SenrenCustomMod === void) {
    global.SenrenCustomMod = %[];
}
global.SenrenCustomMod.ChoicePromptBridgeClass = _SCMChoicePromptBridge;
global.SenrenCustomMod.ChoiceManagerClass = _SCMChoiceManager;
if (typeof global.SenrenCustomMod.logInfo == "Object") {
    global.SenrenCustomMod.logInfo("engine/ChoiceManager.tjs loaded.");
}
'''

(ROOT / "engine/ChoiceManager.tjs").write_bytes(b"\xff\xfe" + CHOICE_MGR_TJS.replace("\r\n", "\n").encode("utf-16le"))
print("Wrote engine/ChoiceManager.tjs (UTF-16LE BOM)")

# Wire VariableManager & ChoiceManager cleanly into scripts/main.tjs
mp = ROOT / "scripts/main.tjs"
mt = mp.read_bytes().decode("utf-16").replace("\r\r\n", "\n").replace("\r\n", "\n").replace("\r", "\n")

if "ChoiceManager.tjs" not in mt:
    def mr(old, new, lbl):
        global mt
        assert mt.count(old) == 1, f"main.tjs {lbl}: count={mt.count(old)}"
        mt = mt.replace(old, new, 1)

    mr(
        "    var vkP   = 0x50;\n    var vkH   = 0x48;",
        "    var vkP   = 0x50;\n    var vkH   = 0x48;\n    var vkUp  = 0x26;\n    var vkDn  = 0x28;",
        "keys"
    )
    mr(
        "    var charMgr = void;\n    var dlgMgr = void;",
        "    var charMgr = void;\n    var choiceMgr = void;\n    var choiceBridge = void;\n    var dlgMgr = void;",
        "fields"
    )
    mr(
        '            "engine/CommandRegistry.tjs",\n            "engine/StoryEngine.tjs",',
        '            "engine/CommandRegistry.tjs",\n            "engine/VariableManager.tjs",\n            "engine/StoryEngine.tjs",',
        "mod_varmgr"
    )
    mr(
        '            "engine/DialogueManager.tjs",\n            "engine/OriginalUiRenderer.tjs"',
        '            "engine/DialogueManager.tjs",\n            "engine/ChoiceManager.tjs",\n            "engine/OriginalUiRenderer.tjs"',
        "mod_choicemgr"
    )
    mr(
        "        if (uiRenderer !== void && uiRenderer.backlogOpen) return;\n        if (skipMode) {",
        "        if (uiRenderer !== void && uiRenderer.backlogOpen) return;\n        if (choiceMgr !== void && choiceMgr.isActive) return;\n        if (skipMode) {",
        "auto_pause_choice"
    )
    mr(
        "        if (waitMgr !== void && waitMgr.getActiveCount() > 0) {",
        "        if (choiceMgr !== void && choiceMgr.isActive) return;\n        if (waitMgr !== void && waitMgr.getActiveCount() > 0) {",
        "adv_guard_choice"
    )
    mr(
        "        dlgMgr      = new global.SenrenCustomMod.DialogueManagerClass(adapter, ns, uiRenderer);\n        dlgMgr.attachAudioManager(audioMgr);",
        "        dlgMgr      = new global.SenrenCustomMod.DialogueManagerClass(adapter, ns, uiRenderer);\n"
        "        dlgMgr.attachAudioManager(audioMgr);\n"
        "        choiceMgr   = new global.SenrenCustomMod.ChoiceManagerClass(adapter, uiFont, ns);\n"
        "        choiceBridge = new global.SenrenCustomMod.ChoicePromptBridgeClass(choiceMgr);\n"
        "        engine.onChoicePrompt = choiceBridge.handle;",
        "wire_choice"
    )
    mr(
        "            if (dlgMgr !== void) dlgMgr.resume();\n        } else {\n            engine.pause();\n            if (sceneMgr !== void) sceneMgr.pause();\n            if (audioMgr !== void) audioMgr.pauseAll();\n            if (dlgMgr !== void) dlgMgr.pause();",
        "            if (choiceMgr !== void) choiceMgr.resume();\n            if (dlgMgr !== void) dlgMgr.resume();\n        } else {\n            engine.pause();\n            if (sceneMgr !== void) sceneMgr.pause();\n            if (audioMgr !== void) audioMgr.pauseAll();\n            if (choiceMgr !== void) choiceMgr.pause();\n            if (dlgMgr !== void) dlgMgr.pause();",
        "pause_choice"
    )
    mr(
        "        if (dlgMgr !== void) { dlgMgr.dispose(); dlgMgr = void; }",
        "        if (choiceMgr !== void) { choiceMgr.dispose(); choiceMgr = void; }\n        choiceBridge = void;\n        if (dlgMgr !== void) { dlgMgr.dispose(); dlgMgr = void; }",
        "dispose_choice"
    )
    mr(
        "            if (key == vkEsc) {\n                if (uiRenderer !== void && uiRenderer.backlogOpen) uiRenderer.closeBacklog();\n                else close();\n                return true;\n            }\n            if (key == vkP) { togglePause(); return true; }\n            if (key == vkH) { _onUiAction(\"hide\"); return true; }\n            if (key == vkRet || key == vkSpc) {\n                _advanceAction();\n                return true;\n            }",
        "            if (key == vkEsc) {\n                if (uiRenderer !== void && uiRenderer.backlogOpen) uiRenderer.closeBacklog();\n                else if (choiceMgr !== void && choiceMgr.isActive && choiceMgr.tryCancel()) { /* cancelled back to story */ }\n                else close();\n                return true;\n            }\n            if (key == vkP) { togglePause(); return true; }\n            if (choiceMgr !== void && choiceMgr.isActive) {\n                if (key == vkUp) { choiceMgr.moveSelection(-1); return true; }\n                if (key == vkDn) { choiceMgr.moveSelection(1); return true; }\n                if (key == vkRet || key == vkSpc) { choiceMgr.confirmSelected(); return true; }\n                return true;\n            }\n            if (key == vkH) { _onUiAction(\"hide\"); return true; }\n            if (key == vkRet || key == vkSpc) {\n                _advanceAction();\n                return true;\n            }",
        "keydown_choice"
    )
    mp.write_bytes(b"\xff\xfe" + mt.encode("utf-16le"))
    print("Updated scripts/main.tjs with ChoiceManager & VariableManager wiring (UTF-16LE BOM)")
else:
    print("scripts/main.tjs already wired")
