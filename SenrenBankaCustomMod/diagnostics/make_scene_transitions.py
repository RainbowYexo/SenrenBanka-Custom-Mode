#!/usr/bin/env python3
"""Update engine/SceneManager.tjs (UTF-16LE BOM) with fade_in, fade_out, crossfade, dissolve, flash, shake."""
from pathlib import Path

SCENE_MGR_TJS = r'''// SenrenBanka Custom Mode - Phase 4 Step 3 SceneManager
// Handles `background` and `transition` commands with:
//   fade_in, fade_out, crossfade, dissolve, flash, shake
// Supports duration, easing (linear/easeIn/easeOut/easeInOut), interrupt, pause/resume,
// completion callback, WaitManager integration, and strict layer reuse:
//   ONLY 3 persistent layers (__bg_back__, __bg_front__, __fx_overlay__) across 100+ transitions!

class _SCMSceneManager {
    var adapter = void;
    var origAdapter = void;
    var waitMgr = void;
    var charMgr = void;
    var logger = void;

    var backId = "__bg_back__";
    var frontId = "__bg_front__";
    var fxId = "__fx_overlay__";
    var zBack = 100;
    var zFront = 105;
    var zFx = 450; // above characters (200..300), below dialogue UI (500+)

    var currentSrc = "";
    var currentIsCg = false;
    var switchCount = 0;
    var transitionCount = 0;

    // Active transition animation state
    var inTransition = false;
    var transPaused = false;
    var transEffect = "";       // fade_in | fade_out | crossfade | dissolve | flash | shake
    var transEasing = "easeInOut";
    var transDuration = 0;
    var transElapsed = 0;
    var transLastTick = 0;
    var transColor = 0x000000;
    var transIntensity = 18;
    var transTimer = void;
    var transEngine = void;
    var transOnComplete = void;
    var transWaitTag = "transition";
    var shakeSavedPos = [];     // [ %[ id, x, y ], ... ]

    function _SCMSceneManager(renderAdapter, logObj = void, originalAdapter = void, waitManager = void) {
        adapter = renderAdapter;
        logger = logObj;
        waitMgr = waitManager;
        if (originalAdapter !== void) {
            origAdapter = originalAdapter;
        } else if (typeof global.SenrenCustomMod != "undefined" &&
                   global.SenrenCustomMod !== void &&
                   typeof global.SenrenCustomMod.OriginalAssetAdapterClass == "Object") {
            origAdapter = new global.SenrenCustomMod.OriginalAssetAdapterClass(logObj);
        }
    }

    function attachWaitManager(wm) { waitMgr = wm; }
    function attachCharacterManager(cm) { charMgr = cm; }

    function _log(level, msg) {
        if (logger !== void && typeof logger.log == "Object") {
            logger.log(level, "[SceneManager] " + msg);
        } else if (typeof global.SenrenCustomMod != "undefined" &&
                   global.SenrenCustomMod !== void &&
                   typeof global.SenrenCustomMod.log == "Object") {
            global.SenrenCustomMod.log(level, "[SceneManager] " + msg);
        }
    }

    function _ensureLayers() {
        if (adapter === void || !adapter.ensureReady()) return false;
        if (!adapter.hasLayer(backId)) {
            adapter.createLayer(backId, zBack, adapter.width, adapter.height);
            adapter.setLayerPos(backId, 0, 0);
            adapter.fillLayerRect(backId, 0, 0, adapter.width, adapter.height, 0xFF000000);
            adapter.setLayerVisible(backId, true);
            adapter.setLayerOpacity(backId, 255);
        }
        if (!adapter.hasLayer(frontId)) {
            adapter.createLayer(frontId, zFront, adapter.width, adapter.height);
            adapter.setLayerPos(frontId, 0, 0);
            adapter.setLayerVisible(frontId, false);
            adapter.setLayerOpacity(frontId, 0);
        }
        if (!adapter.hasLayer(fxId)) {
            adapter.createLayer(fxId, zFx, adapter.width, adapter.height);
            adapter.setLayerPos(fxId, 0, 0);
            adapter.fillLayerRect(fxId, 0, 0, adapter.width, adapter.height, 0xFF000000);
            adapter.setLayerVisible(fxId, false);
            adapter.setLayerOpacity(fxId, 0);
        }
        return true;
    }

    function _ease(t, mode) {
        if (t <= 0.0) return 0.0;
        if (t >= 1.0) return 1.0;
        if (mode == "linear") return t;
        if (mode == "easeIn") return t * t;
        if (mode == "easeOut") return 1.0 - (1.0 - t) * (1.0 - t);
        // easeInOut (smoothstep-style quadratic)
        return (t < 0.5) ? (2.0 * t * t) : (1.0 - Math.pow(-2.0 * t + 2.0, 2) / 2.0);
    }

    function _parseRgb(val, fallback) {
        if (typeof val == "undefined" || val === void) return fallback;
        if (typeof val == "Integer") return (val & 0xFFFFFF);
        if (typeof val == "String") {
            var s = val.trim();
            if (s == "") return fallback;
            if (s.charAt(0) == "#") return int("0x" + s.substring(1, s.length - 1)) & 0xFFFFFF;
            return int(s) & 0xFFFFFF;
        }
        return fallback;
    }

    function _stopTransTimer() {
        if (transTimer !== void && isvalid transTimer) {
            transTimer.enabled = false;
            invalidate transTimer;
        }
        transTimer = void;
    }

    function _promoteFrontToBack() {
        var backLay = adapter.getLayer(backId);
        var frontLay = adapter.getLayer(frontId);
        if (backLay !== void && frontLay !== void) {
            backLay.setImageSize(frontLay.imageWidth, frontLay.imageHeight);
            backLay.setSizeToImageSize();
            backLay.copyRect(0, 0, frontLay, 0, 0, frontLay.imageWidth, frontLay.imageHeight);
            backLay.setPos(0, 0);
            backLay.opacity = 255;
            backLay.visible = true;
            frontLay.visible = false;
            frontLay.opacity = 0;
        }
    }

    function _saveShakePositions() {
        shakeSavedPos = [];
        var bl = adapter.getLayer(backId);
        if (bl !== void) shakeSavedPos.add(%[ "id" => backId, "x" => bl.left, "y" => bl.top ]);
        if (charMgr !== void && typeof charMgr.getAllCharacterStates == "Object") {
            var states = charMgr.getAllCharacterStates();
            var arr = [];
            arr.assign(states);
            for (var i = 0; i < arr.count; i += 2) {
                var st = arr[i + 1];
                if (st !== void && st.visible && adapter.hasLayer(st.layerId)) {
                    var cl = adapter.getLayer(st.layerId);
                    shakeSavedPos.add(%[ "id" => st.layerId, "x" => cl.left, "y" => cl.top ]);
                }
            }
        }
    }

    function _applyShakeOffset(dx, dy) {
        for (var i = 0; i < shakeSavedPos.count; i++) {
            var item = shakeSavedPos[i];
            if (adapter.hasLayer(item.id)) {
                adapter.setLayerPos(item.id, item.x + dx, item.y + dy);
            }
        }
    }

    function _restoreShakePositions() {
        _applyShakeOffset(0, 0);
        shakeSavedPos = [];
    }

    function _applyVisualProgress(rawT) {
        var t = (rawT < 0.0) ? 0.0 : ((rawT > 1.0) ? 1.0 : rawT);
        var e = _ease(t, transEasing);
        if (transEffect == "fade_in") {
            var opIn = int(Math.round(255.0 * (1.0 - e)));
            adapter.setLayerOpacity(fxId, opIn);
            adapter.setLayerVisible(fxId, opIn > 0);
        } else if (transEffect == "fade_out") {
            var opOut = int(Math.round(255.0 * e));
            adapter.setLayerOpacity(fxId, opOut);
            adapter.setLayerVisible(fxId, true);
        } else if (transEffect == "crossfade" || transEffect == "dissolve") {
            var opCf = int(Math.round(255.0 * e));
            adapter.setLayerOpacity(frontId, opCf);
            adapter.setLayerVisible(frontId, true);
        } else if (transEffect == "flash") {
            // Fast peak then smooth decay
            var f = (t < 0.15) ? (t / 0.15) : (1.0 - (t - 0.15) / 0.85);
            if (f < 0.0) f = 0.0;
            var opFl = int(Math.round(255.0 * f));
            adapter.setLayerOpacity(fxId, opFl);
            adapter.setLayerVisible(fxId, opFl > 0);
        } else if (transEffect == "shake") {
            var decay = 1.0 - t;
            var amp = real(transIntensity) * decay;
            var dx = int(Math.round(Math.sin(t * 28.0) * amp));
            var dy = int(Math.round(Math.cos(t * 21.0) * amp * 0.65));
            _applyShakeOffset(dx, dy);
        }
    }

    function _invokeCb(cb, payload = void) {
        if (cb === void) return;
        try {
            if (typeof cb == "Object") {
                if (typeof cb.onDone == "Object") cb.onDone(payload);
                else cb(payload);
            }
        } catch (e) {
            _log("ERROR", "Transition callback error: " + e.message);
        }
    }

    function _onTransTick() {
        if (!inTransition || transPaused) return;
        var now = System.getTickCount();
        var dt = now - transLastTick;
        if (dt < 0) dt = 0;
        if (dt > 120) dt = 120;
        transLastTick = now;
        transElapsed += dt;
        var t = (transDuration > 0) ? (real(transElapsed) / real(transDuration)) : 1.0;
        if (t >= 1.0) {
            interruptTransition(true, true);
        } else {
            _applyVisualProgress(t);
        }
    }

    // Deterministic step helper for automated tests & mid-transition screenshot capture!
    function stepTransitionManual(ms) {
        if (!inTransition || transPaused) return;
        transElapsed += int(ms);
        var t = (transDuration > 0) ? (real(transElapsed) / real(transDuration)) : 1.0;
        if (t >= 1.0) {
            interruptTransition(true, true);
        } else {
            _applyVisualProgress(t);
        }
    }

    function finishTransition(notifyEngine = true) {
        interruptTransition(true, notifyEngine);
    }

    function interruptTransition(snapToEnd = true, notify = true) {
        _stopTransTimer();
        if (!inTransition) return;
        var eff = transEffect;
        var eng = transEngine;
        var cb = transOnComplete;
        var wtag = transWaitTag;
        inTransition = false;
        transPaused = false;
        transEngine = void;
        transOnComplete = void;

        if (snapToEnd) {
            if (eff == "fade_in" || eff == "flash") {
                adapter.setLayerOpacity(fxId, 0);
                adapter.setLayerVisible(fxId, false);
            } else if (eff == "fade_out") {
                adapter.setLayerOpacity(fxId, 255);
                adapter.setLayerVisible(fxId, true);
            } else if (eff == "crossfade" || eff == "dissolve") {
                _promoteFrontToBack();
            } else if (eff == "shake") {
                _restoreShakePositions();
            }
        } else {
            if (eff == "shake") _restoreShakePositions();
            if (eff == "crossfade" || eff == "dissolve") {
                adapter.setLayerVisible(frontId, false);
                adapter.setLayerOpacity(frontId, 0);
            }
        }

        if (notify) {
            if (waitMgr !== void) waitMgr.notifyAnimationComplete(wtag, eff);
            _invokeCb(cb, eff);
            if (eng !== void && eng.state == "waiting") {
                eng.notifyCommandComplete();
            }
        }
    }

    function startTransition(effect, durationMs, opts = %[]) {
        if (!_ensureLayers()) return false;
        if (inTransition) interruptTransition(true, false);

        var eff = effect;
        if (eff == "fade") eff = "fade_in";
        transEffect = eff;
        transDuration = (durationMs > 0) ? int(durationMs) : 0;
        transElapsed = 0;
        transEasing = (typeof opts.easing == "String" && opts.easing != "") ? opts.easing : "easeInOut";
        transColor = _parseRgb(opts.color, (eff == "flash") ? 0xFFFFFF : 0x000000);
        transIntensity = (typeof opts.intensity != "undefined") ? int(opts.intensity) : 18;
        transEngine = (typeof opts.engine != "undefined") ? opts.engine : void;
        transOnComplete = (typeof opts.onComplete != "undefined") ? opts.onComplete : void;
        transWaitTag = (typeof opts.tag == "String" && opts.tag != "") ? opts.tag : eff;
        transitionCount++;

        if (eff == "fade_in" || eff == "fade_out" || eff == "flash") {
            adapter.fillLayerRect(fxId, 0, 0, adapter.width, adapter.height, (0xFF000000 | transColor));
        } else if (eff == "shake") {
            _saveShakePositions();
        }

        inTransition = true;
        transPaused = false;
        _applyVisualProgress(0.0);

        if (transDuration <= 0) {
            interruptTransition(true, true);
            return true;
        }
        transLastTick = System.getTickCount();
        transTimer = new Timer(_onTransTick, "");
        transTimer.interval = 16;
        transTimer.enabled = true;
        _log("INFO", "TRANS start: " + eff + " dur=" + transDuration + "ms easing=" + transEasing);
        return true;
    }

    function pause() {
        if (inTransition && !transPaused) {
            transPaused = true;
            if (transTimer !== void && isvalid transTimer) transTimer.enabled = false;
        }
    }

    function resume() {
        if (inTransition && transPaused) {
            transPaused = false;
            transLastTick = System.getTickCount();
            if (transTimer !== void && isvalid transTimer) transTimer.enabled = true;
        }
    }

    function _loadImageIntoFront(engine, node) {
        var isOrig = (typeof node.source == "String" && node.source == "original");
        if (isOrig) {
            var storagePath = engine.resolveOriginalStorage(node.src);
            if (storagePath === void) throw new Exception("background original storage unavailable: " + node.src);
            if (origAdapter === void) throw new Exception("OriginalAssetAdapter not initialized");
            var diffName = (typeof node.diff == "String") ? node.diff : "";
            var fitMode = (typeof node.fit == "String") ? node.fit : "cover";
            var flOrig = adapter.getLayer(frontId);
            if (!origAdapter.loadCgToLayer(flOrig, storagePath, adapter.width, adapter.height, diffName, fitMode)) {
                throw new Exception(origAdapter.lastError);
            }
            adapter.setLayerPos(frontId, 0, 0);
        } else {
            var fullPath = engine.resolveAssetPath(node.src);
            if (fullPath === void) throw new Exception("background rejected unsafe path: " + node.src);
            if (!adapter.loadLayerImage(frontId, fullPath, 1.0, 1.0)) throw new Exception(adapter.lastError);
            var fl = adapter.getLayer(frontId);
            if (fl.imageWidth != adapter.width || fl.imageHeight != adapter.height) {
                var sx = real(adapter.width) / real(fl.imageWidth);
                var sy = real(adapter.height) / real(fl.imageHeight);
                adapter.loadLayerImage(frontId, fullPath, sx, sy);
            }
            adapter.setLayerPos(frontId, 0, 0);
        }
        currentSrc = node.src;
        currentIsCg = (typeof node.isCg != "undefined" && node.isCg);
        switchCount++;
    }

    function setBackgroundColor(colorVal) {
        if (!_ensureLayers()) return false;
        interruptTransition(true, false);
        adapter.fillLayerRect(backId, 0, 0, adapter.width, adapter.height, colorVal);
        adapter.setLayerOpacity(backId, 255);
        adapter.setLayerVisible(backId, true);
        adapter.setLayerVisible(frontId, false);
        currentSrc = "color:" + "%08x".sprintf(colorVal);
        currentIsCg = false;
        switchCount++;
        return true;
    }

    function registerCommands(registry) {
        registry.register("background", handleBackground, %[ "module" => "SceneManager" ]);
        registry.register("transition", handleTransition, %[ "module" => "SceneManager" ]);
    }

    function handleBackground(engine, node) {
        if (!_ensureLayers()) throw new Exception("RenderAdapter not ready for background");
        if (inTransition) interruptTransition(true, false);

        var dur = (typeof node.duration != "undefined") ? int(node.duration) : 0;
        var eff = (typeof node.transition == "String" && node.transition != "") ? node.transition : ((dur > 0) ? "crossfade" : "");
        var easing = (typeof node.easing == "String") ? node.easing : "easeInOut";

        if (typeof node.color == "String" && node.color != "" && (typeof node.src != "String" || node.src == "")) {
            setBackgroundColor(int(node.color));
            _log("INFO", "BG color=" + node.color + " (switchCount=" + switchCount + ")");
            return "continue";
        }
        if (typeof node.src != "String" || node.src == "") throw new Exception("background command missing 'src'");

        _loadImageIntoFront(engine, node);

        if (dur > 0 && eff != "") {
            startTransition(eff, dur, %[ "easing" => easing, "engine" => engine ]);
            return "wait";
        } else {
            _promoteFrontToBack();
            // If screen was blacked out by a previous fade_out, leave overlay as-is until fade_in
            _log("INFO", "BG switched: " + node.src + " isCg=" + currentIsCg + " (switchCount=" + switchCount + ")");
            return "continue";
        }
    }

    function handleTransition(engine, node) {
        if (!_ensureLayers()) throw new Exception("RenderAdapter not ready for transition");
        var eff = (typeof node.effect == "String" && node.effect != "") ? node.effect : "fade_in";
        if (eff == "fade") eff = "fade_in";
        var dur = (typeof node.duration != "undefined") ? int(node.duration) : 600;
        var waitEnd = (typeof node.waitForEnd != "undefined") ? (node.waitForEnd ? true : false) : true;

        if ((eff == "crossfade" || eff == "dissolve") && typeof node.src == "String" && node.src != "") {
            _loadImageIntoFront(engine, node);
        }

        var opts = %[
            "easing" => (typeof node.easing == "String") ? node.easing : "easeInOut",
            "color" => node.color,
            "intensity" => (typeof node.intensity != "undefined") ? int(node.intensity) : 18,
            "engine" => (waitEnd && dur > 0) ? engine : void
        ];
        startTransition(eff, dur, opts);
        return (waitEnd && dur > 0 && inTransition) ? "wait" : "continue";
    }

    function getState() {
        return %[
            "currentSrc" => currentSrc,
            "isCg" => currentIsCg,
            "switchCount" => switchCount,
            "transitionCount" => transitionCount,
            "inTransition" => inTransition,
            "transEffect" => transEffect,
            "transPaused" => transPaused
        ];
    }

    function clear() {
        interruptTransition(false, false);
        _stopTransTimer();
        if (adapter !== void) {
            adapter.destroyLayer(fxId);
            adapter.destroyLayer(frontId);
            adapter.destroyLayer(backId);
        }
        currentSrc = "";
        currentIsCg = false;
    }

    function dispose() {
        clear();
    }
}

if (typeof global.SenrenCustomMod == "undefined" || global.SenrenCustomMod === void) {
    global.SenrenCustomMod = %[];
}
global.SenrenCustomMod.SceneManagerClass = _SCMSceneManager;
if (typeof global.SenrenCustomMod.logInfo == "Object") {
    global.SenrenCustomMod.logInfo("engine/SceneManager.tjs loaded.");
}
'''

p = Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod\engine\SceneManager.tjs")
p.write_bytes(b"\xff\xfe" + SCENE_MGR_TJS.replace("\r\n", "\n").encode("utf-16le"))
print(f"Wrote {p} ({p.stat().st_size} bytes, UTF-16LE BOM)")
