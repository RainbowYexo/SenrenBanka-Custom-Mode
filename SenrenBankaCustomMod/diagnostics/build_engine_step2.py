#!/usr/bin/env python3
"""Build Phase 4 Step 2 modules, updated story.json, updated main.tjs, and 12-case live test script."""
import json
from pathlib import Path

MOD_ROOT = Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod")


def write_tjs(rel: str, text: str):
    p = MOD_ROOT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"\xff\xfe" + text.lstrip("\r\n").encode("utf-16le"))
    print(f"Wrote TJS (UTF-16LE BOM): {p} ({p.stat().st_size} bytes)")


def write_json(rel: str, data: dict):
    p = MOD_ROOT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    p.write_bytes(b"\xef\xbb\xbf" + raw.encode("utf-8"))
    print(f"Wrote JSON (UTF-8 BOM): {p} ({p.stat().st_size} bytes)")


RENDER_ADAPTER_TJS = r'''
// SenrenBanka Custom Mode - Phase 4 Step 2 RenderAdapter
// Wraps native KiriKiriZ stage access (`global.world_object` & `kag.fore.base`),
// manages isolated 1920x1080 overlay layers, image loading/scaling, z-ordering,
// leak accounting (allocCount/freeCount/activeCount), and composite BMP capture.

class _SCMManagedLayer extends Layer {
    var layerId = "";
    var onMouseDownCb = void;
    function _SCMManagedLayer(win, par, id) {
        super.Layer(win, par);
        layerId = id;
    }
    function onMouseDown(x, y, button, shift) {
        if (onMouseDownCb !== void && typeof onMouseDownCb == "Object") {
            onMouseDownCb(x, y, button, shift);
        }
    }
}

class _SCMRenderAdapter {
    var width = 1920;
    var height = 1080;
    var rootAbsolute = 2000000;
    var logger = void;
    var rootLayer = void;
    var layers = void;        // id -> _SCMManagedLayer
    var allocCount = 0;
    var freeCount = 0;
    var peakActiveCount = 0;
    var worldAvailable = false;
    var kagBaseAvailable = false;
    var lastError = "";
    var ready = false;

    function _SCMRenderAdapter(logObj = void) {
        logger = logObj;
        layers = %[];
    }

    function _log(level, msg) {
        if (logger !== void && typeof logger.log == "Object") {
            logger.log(level, "[RenderAdapter] " + msg);
        } else if (typeof global.SenrenCustomMod != "undefined" &&
                   global.SenrenCustomMod !== void &&
                   typeof global.SenrenCustomMod.log == "Object") {
            global.SenrenCustomMod.log(level, "[RenderAdapter] " + msg);
        }
    }

    function init() {
        lastError = "";
        worldAvailable = false;
        kagBaseAvailable = false;

        // Check verified native stage objects (never modify world_object.envobjects)
        try {
            if (typeof global.world_object == "Object" && global.world_object !== void && global.world_object !== null) {
                worldAvailable = true;
            }
        } catch (e) {}

        try {
            if (typeof global.kag == "Object" && global.kag !== void && global.kag !== null &&
                typeof global.kag.fore == "Object" && global.kag.fore !== void &&
                typeof global.kag.fore.base == "Object" && global.kag.fore.base !== void) {
                kagBaseAvailable = true;
            }
        } catch (e) {}

        if (!kagBaseAvailable) {
            lastError = "Native kag.fore.base is unavailable";
            _log("ERROR", lastError);
            ready = false;
            return false;
        }

        if (rootLayer === void || !isvalid rootLayer) {
            rootLayer = new _SCMManagedLayer(global.kag, global.kag.fore.base, "__root__");
            rootLayer.setImageSize(width, height);
            rootLayer.setSizeToImageSize();
            rootLayer.setPos(0, 0);
            rootLayer.absolute = rootAbsolute;
            rootLayer.fillRect(0, 0, width, height, 0xFF000000);
            rootLayer.hitType = htMask;
            rootLayer.hitThreshold = 0;
            rootLayer.visible = true;
            _log("INFO", "Stage root initialized (1920x1080 abs=" + rootAbsolute + " world_object=" + worldAvailable + ")");
        }
        ready = true;
        return true;
    }

    function ensureReady() {
        if (ready && rootLayer !== void && isvalid rootLayer) return true;
        return init();
    }

    function getActiveCount() {
        var arr = [];
        arr.assign(layers);
        return arr.count \ 2;
    }

    function getStats() {
        return %[
            "allocCount" => allocCount,
            "freeCount" => freeCount,
            "activeCount" => getActiveCount(),
            "peakActiveCount" => peakActiveCount,
            "rootAlive" => (rootLayer !== void && isvalid rootLayer),
            "worldAvailable" => worldAvailable,
            "kagBaseAvailable" => kagBaseAvailable
        ];
    }

    function isSupportedImage(path) {
        var ext = Storages.extractStorageExt(path).toLowerCase();
        return (ext == ".png" || ext == ".jpg" || ext == ".jpeg");
    }

    function createLayer(id, zIndex = 0, w = 0, h = 0) {
        if (!ensureReady()) return void;
        if (typeof id != "String" || id == "") {
            lastError = "createLayer requires non-empty id";
            _log("ERROR", lastError);
            return void;
        }
        if (hasLayer(id)) {
            return layers[id];
        }
        var lay = new _SCMManagedLayer(global.kag, rootLayer, id);
        if (w > 0 && h > 0) {
            lay.setImageSize(w, h);
            lay.setSizeToImageSize();
        }
        lay.absolute = int(zIndex);
        lay.hitThreshold = 256;
        lay.visible = false;
        layers[id] = lay;
        allocCount++;
        var ac = getActiveCount();
        if (ac > peakActiveCount) peakActiveCount = ac;
        return lay;
    }

    function hasLayer(id) {
        return (typeof layers[id] == "Object" && layers[id] !== void && isvalid layers[id]);
    }

    function getLayer(id) {
        if (hasLayer(id)) return layers[id];
        return void;
    }

    function setRootMouseDown(cb) {
        if (ensureReady()) {
            rootLayer.onMouseDownCb = cb;
        }
    }

    function loadLayerImage(id, fullPath, scaleX = 1.0, scaleY = 1.0) {
        if (!hasLayer(id)) {
            lastError = "Layer not found: " + id;
            _log("ERROR", lastError);
            return false;
        }
        if (typeof fullPath != "String" || fullPath == "") {
            lastError = "Empty image path for layer: " + id;
            _log("ERROR", lastError);
            return false;
        }
        if (!isSupportedImage(fullPath)) {
            lastError = "Unsupported image format (use PNG/JPEG): " + fullPath;
            _log("ERROR", lastError);
            return false;
        }
        if (!Storages.isExistentStorage(fullPath)) {
            lastError = "Image file not found: " + fullPath;
            _log("ERROR", lastError);
            return false;
        }

        var lay = layers[id];
        var sx = (scaleX === void) ? 1.0 : real(scaleX);
        var sy = (scaleY === void) ? 1.0 : real(scaleY);
        if (sx <= 0.01) sx = 1.0;
        if (sy <= 0.01) sy = 1.0;

        try {
            if (Math.abs(sx - 1.0) < 0.001 && Math.abs(sy - 1.0) < 0.001) {
                lay.loadImages(fullPath);
                lay.setSizeToImageSize();
            } else {
                var tmp = new Layer(global.kag, rootLayer);
                tmp.visible = false;
                try {
                    tmp.loadImages(fullPath);
                    var tw = int(Math.round(tmp.imageWidth * sx));
                    var th = int(Math.round(tmp.imageHeight * sy));
                    if (tw < 1) tw = 1;
                    if (th < 1) th = 1;
                    lay.type = tmp.type;
                    lay.setImageSize(tw, th);
                    lay.setSizeToImageSize();
                    lay.fillRect(0, 0, tw, th, 0x00000000);
                    lay.stretchCopy(0, 0, tw, th, tmp, 0, 0, tmp.imageWidth, tmp.imageHeight, stFastLinear);
                } catch (e2) {
                    if (isvalid tmp) invalidate tmp;
                    throw e2;
                }
                if (isvalid tmp) invalidate tmp;
            }
            return true;
        } catch (e) {
            lastError = "loadLayerImage failed (" + fullPath + "): " + e.message;
            _log("ERROR", lastError);
            return false;
        }
    }

    function setLayerPos(id, x, y) {
        if (!hasLayer(id)) return false;
        layers[id].setPos(int(x), int(y));
        return true;
    }

    function setLayerVisible(id, vis) {
        if (!hasLayer(id)) return false;
        layers[id].visible = (vis ? true : false);
        return true;
    }

    function setLayerOpacity(id, op) {
        if (!hasLayer(id)) return false;
        var v = int(op);
        if (v < 0) v = 0;
        if (v > 255) v = 255;
        layers[id].opacity = v;
        return true;
    }

    function setLayerZ(id, zIndex) {
        if (!hasLayer(id)) return false;
        layers[id].absolute = int(zIndex);
        return true;
    }

    function fillLayerRect(id, x, y, w, h, color) {
        if (!hasLayer(id)) return false;
        layers[id].fillRect(int(x), int(y), int(w), int(h), color);
        return true;
    }

    function destroyLayer(id) {
        if (typeof layers[id] != "undefined") {
            var lay = layers[id];
            delete layers[id];
            if (lay !== void && isvalid lay) {
                invalidate lay;
                freeCount++;
            }
            return true;
        }
        return false;
    }

    function clearAll() {
        var arr = [];
        arr.assign(layers);
        for (var i = 0; i < arr.count; i += 2) {
            var lay = arr[i + 1];
            if (lay !== void && isvalid lay) {
                invalidate lay;
                freeCount++;
            }
        }
        layers = %[];
        _log("INFO", "Cleared all managed layers (alloc=" + allocCount + " free=" + freeCount + " active=0)");
    }

    function dispose() {
        clearAll();
        if (rootLayer !== void && isvalid rootLayer) {
            invalidate rootLayer;
            rootLayer = void;
        }
        ready = false;
        _log("INFO", "RenderAdapter disposed cleanly.");
    }

    // Recursively composite visible child layers sorted by `absolute` for objective visual verification
    function _compositeChildren(dst, parentLay, offsetX, offsetY) {
        var kids = parentLay.children;
        var visKids = [];
        for (var i = 0; i < kids.count; i++) {
            var k = kids[i];
            if (k !== void && isvalid k && k.visible && k.opacity > 0) {
                visKids.add(k);
            }
        }
        // Simple insertion sort by absolute z-order
        for (var i = 1; i < visKids.count; i++) {
            var cur = visKids[i];
            var j = i - 1;
            while (j >= 0 && visKids[j].absolute > cur.absolute) {
                visKids[j + 1] = visKids[j];
                j--;
            }
            visKids[j + 1] = cur;
        }
        for (var i = 0; i < visKids.count; i++) {
            var c = visKids[i];
            var dx = offsetX + c.left;
            var dy = offsetY + c.top;
            if (c.hasImage && c.width > 0 && c.height > 0) {
                try {
                    dst.operateRect(dx, dy, c, 0, 0, c.width, c.height, omAuto, c.opacity);
                } catch (e) {}
            }
            if (c.children.count > 0) {
                _compositeChildren(dst, c, dx, dy);
            }
        }
    }

    function captureStageBmp(outPath) {
        if (!ensureReady()) return false;
        var comp = new Layer(global.kag, global.kag.fore.base);
        var ok = false;
        try {
            comp.visible = false;
            comp.setImageSize(width, height);
            comp.setSizeToImageSize();
            comp.fillRect(0, 0, width, height, 0xFF000000);
            _compositeChildren(comp, rootLayer, 0, 0);
            comp.saveLayerImage(outPath, "bmp");
            ok = true;
            _log("INFO", "Captured stage BMP -> " + outPath);
        } catch (e) {
            lastError = "captureStageBmp failed: " + e.message;
            _log("ERROR", lastError);
        }
        if (isvalid comp) invalidate comp;
        return ok;
    }
}

if (typeof global.SenrenCustomMod == "undefined" || global.SenrenCustomMod === void) {
    global.SenrenCustomMod = %[];
}
global.SenrenCustomMod.RenderAdapterClass = _SCMRenderAdapter;
if (typeof global.SenrenCustomMod.logInfo == "Object") {
    global.SenrenCustomMod.logInfo("engine/RenderAdapter.tjs loaded.");
}
'''

SCENE_MANAGER_TJS = r'''
// SenrenBanka Custom Mode - Phase 4 Step 2 SceneManager
// Handles `background` command (incl. CG flag & solid color) using strictly 2
// reused background layers (`bg_back`, `bg_front`) so switching 100+ times never leaks.

class _SCMSceneManager {
    var adapter = void;
    var logger = void;
    var backId = "__bg_back__";
    var frontId = "__bg_front__";
    var zBack = 100;
    var zFront = 105;

    var currentSrc = "";
    var currentIsCg = false;
    var switchCount = 0;
    var inTransition = false;
    var fadeTimer = void;
    var fadeStartTick = 0;
    var fadeDuration = 0;
    var fadeEngine = void;

    function _SCMSceneManager(renderAdapter, logObj = void) {
        adapter = renderAdapter;
        logger = logObj;
    }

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
        return true;
    }

    function registerCommands(registry) {
        registry.register("background", handleBackground, %[ "module" => "SceneManager" ]);
    }

    function setBackgroundColor(colorVal) {
        if (!_ensureLayers()) return false;
        finishTransition(false);
        adapter.fillLayerRect(backId, 0, 0, adapter.width, adapter.height, colorVal);
        adapter.setLayerOpacity(backId, 255);
        adapter.setLayerVisible(backId, true);
        adapter.setLayerVisible(frontId, false);
        currentSrc = "color:" + "%08x".sprintf(colorVal);
        currentIsCg = false;
        switchCount++;
        return true;
    }

    function _promoteFrontToBack() {
        var backLay = adapter.getLayer(backId);
        var frontLay = adapter.getLayer(frontId);
        if (backLay !== void && frontLay !== void) {
            backLay.setImageSize(frontLay.imageWidth, frontLay.imageHeight);
            backLay.setSizeToImageSize();
            backLay.copyRect(0, 0, frontLay, 0, 0, frontLay.imageWidth, frontLay.imageHeight);
            backLay.setPos(frontLay.left, frontLay.top);
            backLay.opacity = 255;
            backLay.visible = true;
            frontLay.visible = false;
            frontLay.opacity = 0;
        }
    }

    function finishTransition(notifyEngine = true) {
        if (fadeTimer !== void && isvalid fadeTimer) {
            fadeTimer.enabled = false;
            invalidate fadeTimer;
            fadeTimer = void;
        }
        if (inTransition) {
            inTransition = false;
            _promoteFrontToBack();
            var eng = fadeEngine;
            fadeEngine = void;
            if (notifyEngine && eng !== void && eng.state == "waiting") {
                eng.notifyCommandComplete();
            }
        }
    }

    function _onFadeTick() {
        if (!inTransition) {
            if (fadeTimer !== void && isvalid fadeTimer) fadeTimer.enabled = false;
            return;
        }
        var elapsed = System.getTickCount() - fadeStartTick;
        if (elapsed >= fadeDuration) {
            finishTransition(true);
            return;
        }
        var ratio = real(elapsed) / real(fadeDuration);
        var op = int(Math.round(ratio * 255.0));
        adapter.setLayerOpacity(frontId, op);
    }

    function handleBackground(engine, node) {
        if (!_ensureLayers()) {
            throw new Exception("RenderAdapter not ready for background");
        }
        // Finish any previous background fade cleanly before starting a new one
        if (inTransition) finishTransition(false);

        var isCg = (typeof node.isCg != "undefined" && node.isCg);
        var dur = (typeof node.duration != "undefined") ? int(node.duration) : 0;

        // Solid color mode
        if (typeof node.color == "String" && node.color != "" &&
            (typeof node.src != "String" || node.src == "")) {
            setBackgroundColor(int(node.color));
            _log("INFO", "BG color=" + node.color + " (switchCount=" + switchCount + ")");
            return "continue";
        }

        if (typeof node.src != "String" || node.src == "") {
            throw new Exception("background command missing 'src'");
        }
        var fullPath = engine.resolveAssetPath(node.src);
        if (fullPath === void) {
            throw new Exception("background rejected unsafe path: " + node.src);
        }

        // Load into reusable front layer (0 new persistent Layer allocations after init!)
        if (!adapter.loadLayerImage(frontId, fullPath, 1.0, 1.0)) {
            throw new Exception(adapter.lastError);
        }
        var fl = adapter.getLayer(frontId);
        // Fit to 1920x1080 if needed without leaking
        if (fl.imageWidth != adapter.width || fl.imageHeight != adapter.height) {
            var sx = real(adapter.width) / real(fl.imageWidth);
            var sy = real(adapter.height) / real(fl.imageHeight);
            adapter.loadLayerImage(frontId, fullPath, sx, sy);
        }
        adapter.setLayerPos(frontId, 0, 0);

        currentSrc = node.src;
        currentIsCg = isCg;
        switchCount++;

        if (dur > 0) {
            adapter.setLayerOpacity(frontId, 0);
            adapter.setLayerVisible(frontId, true);
            inTransition = true;
            fadeStartTick = System.getTickCount();
            fadeDuration = dur;
            fadeEngine = engine;
            fadeTimer = new Timer(_onFadeTick, "");
            fadeTimer.interval = 16;
            fadeTimer.enabled = true;
            _log("INFO", "BG fade start: " + node.src + " dur=" + dur + "ms (switchCount=" + switchCount + ")");
            return "wait";
        } else {
            _promoteFrontToBack();
            _log("INFO", "BG switched: " + node.src + " isCg=" + isCg + " (switchCount=" + switchCount + ")");
            return "continue";
        }
    }

    function getState() {
        return %[
            "currentSrc" => currentSrc,
            "isCg" => currentIsCg,
            "switchCount" => switchCount,
            "inTransition" => inTransition
        ];
    }

    function clear() {
        finishTransition(false);
        if (adapter !== void) {
            adapter.destroyLayer(backId);
            adapter.destroyLayer(frontId);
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

CHARACTER_MANAGER_TJS = r'''
// SenrenBanka Custom Mode - Phase 4 Step 2 CharacterManager
// Handles `character` and `expression` commands.
// Reuses ONE managed Layer per characterId across all expression/visibility/pos updates.

class _SCMCharacterManager {
    var adapter = void;
    var logger = void;
    var chars = void;     // charId -> state dictionary
    var zBase = 200;
    var activeTimers = void; // charId -> Timer

    function _SCMCharacterManager(renderAdapter, logObj = void) {
        adapter = renderAdapter;
        logger = logObj;
        chars = %[];
        activeTimers = %[];
    }

    function _log(level, msg) {
        if (logger !== void && typeof logger.log == "Object") {
            logger.log(level, "[CharacterManager] " + msg);
        } else if (typeof global.SenrenCustomMod != "undefined" &&
                   global.SenrenCustomMod !== void &&
                   typeof global.SenrenCustomMod.log == "Object") {
            global.SenrenCustomMod.log(level, "[CharacterManager] " + msg);
        }
    }

    function registerCommands(registry) {
        registry.register("character", handleCharacter, %[ "module" => "CharacterManager" ]);
        registry.register("expression", handleExpression, %[ "module" => "CharacterManager" ]);
    }

    function _getPresetCenterX(posName) {
        if (posName == "left")   return 480;
        if (posName == "center") return 960;
        if (posName == "right")  return 1440;
        return 960;
    }

    function _resolveCharImage(engine, charId, dress, expression, explicitSrc = "") {
        if (typeof explicitSrc == "String" && explicitSrc != "") {
            return explicitSrc;
        }
        if (engine !== void && typeof engine.characters[charId] == "Object" && engine.characters[charId] !== void) {
            var meta = engine.characters[charId];
            if (typeof meta.dresses == "Object" && meta.dresses !== void) {
                var dName = (dress != "") ? dress : "default";
                var dressMap = meta.dresses[dName];
                if (typeof dressMap == "Object" && dressMap !== void) {
                    var exprName = (expression != "") ? expression : "normal";
                    if (typeof dressMap[exprName] == "String" && dressMap[exprName] != "") {
                        return dressMap[exprName];
                    }
                    if (typeof dressMap["normal"] == "String") {
                        return dressMap["normal"];
                    }
                }
            }
            if (typeof meta.image == "String") return meta.image;
        }
        return "";
    }

    function _getDisplayName(engine, charId) {
        if (engine !== void && typeof engine.characters[charId] == "Object" && engine.characters[charId] !== void) {
            var meta = engine.characters[charId];
            if (typeof meta.name == "String" && meta.name != "") return meta.name;
        }
        return charId;
    }

    function _stopCharTimer(charId) {
        if (typeof activeTimers[charId] != "undefined") {
            var t = activeTimers[charId];
            delete activeTimers[charId];
            if (t !== void && isvalid t) {
                t.enabled = false;
                invalidate t;
            }
        }
    }

    function _ensureCharState(engine, charId) {
        if (typeof chars[charId] == "Object" && chars[charId] !== void) {
            return chars[charId];
        }
        var meta = (engine !== void && typeof engine.characters[charId] == "Object") ? engine.characters[charId] : void;
        var defZ = (meta !== void && typeof meta.defaultZ != "undefined") ? int(meta.defaultZ) : 20;
        var defScale = (meta !== void && typeof meta.defaultScale != "undefined") ? real(meta.defaultScale) : 1.0;
        var defPos = (meta !== void && typeof meta.defaultPos == "String") ? meta.defaultPos : "center";
        var layerId = "__char_" + charId + "__";
        var st = %[
            "characterId" => charId,
            "displayName" => _getDisplayName(engine, charId),
            "dress" => "default",
            "expression" => "normal",
            "image" => "",
            "positionX" => _getPresetCenterX(defPos),
            "positionY" => adapter.height, // bottom-anchored coordinate
            "scaleX" => defScale,
            "scaleY" => defScale,
            "opacity" => 255,
            "zIndex" => defZ,
            "visible" => false,
            "layerId" => layerId
        ];
        chars[charId] = st;
        return st;
    }

    function _applyPosition(st) {
        var lay = adapter.getLayer(st.layerId);
        if (lay === void) return;
        var lx = int(st.positionX) - (lay.imageWidth \ 2);
        var ly = int(st.positionY) - lay.imageHeight;
        adapter.setLayerPos(st.layerId, lx, ly);
        adapter.setLayerZ(st.layerId, zBase + int(st.zIndex));
    }

    function handleCharacter(engine, node) {
        if (adapter === void || !adapter.ensureReady()) {
            throw new Exception("RenderAdapter not ready for character");
        }
        var action = (typeof node.action == "String") ? node.action : "show";

        if (action == "clearAll") {
            hideAll();
            _log("INFO", "CHAR clearAll");
            return "continue";
        }

        var charId = (typeof node.charId == "String" && node.charId != "") ? node.charId : node.id;
        if (typeof charId != "String" || charId == "") {
            throw new Exception("character command missing 'charId'");
        }

        var st = _ensureCharState(engine, charId);
        _stopCharTimer(charId);

        if (action == "hide") {
            st.visible = false;
            adapter.setLayerVisible(st.layerId, false);
            _log("INFO", "CHAR hide: " + charId);
            return "continue";
        }

        // Reuse existing layer if already created (zero redundant allocation!)
        if (!adapter.hasLayer(st.layerId)) {
            adapter.createLayer(st.layerId, zBase + int(st.zIndex));
        }

        if (typeof node.displayName == "String" && node.displayName != "") st.displayName = node.displayName;
        if (typeof node.dress == "String" && node.dress != "") st.dress = node.dress;
        if (typeof node.expression == "String" && node.expression != "") st.expression = node.expression;

        if (typeof node.pos == "String" && node.pos != "") {
            st.positionX = _getPresetCenterX(node.pos);
            st.positionY = adapter.height + 24;
        }
        if (typeof node.positionX != "undefined") st.positionX = int(node.positionX);
        if (typeof node.positionY != "undefined") st.positionY = int(node.positionY);
        if (typeof node.scale != "undefined") {
            st.scaleX = real(node.scale);
            st.scaleY = real(node.scale);
        }
        if (typeof node.scaleX != "undefined") st.scaleX = real(node.scaleX);
        if (typeof node.scaleY != "undefined") st.scaleY = real(node.scaleY);
        if (typeof node.opacity != "undefined") st.opacity = int(node.opacity);
        if (typeof node.z != "undefined") st.zIndex = int(node.z);
        if (typeof node.zIndex != "undefined") st.zIndex = int(node.zIndex);

        var explicitSrc = (typeof node.image == "String") ? node.image : ((typeof node.src == "String") ? node.src : "");
        var relImg = _resolveCharImage(engine, charId, st.dress, st.expression, explicitSrc);
        if (relImg == "") {
            throw new Exception("No image mapped for character '" + charId + "' dress=" + st.dress + " expr=" + st.expression);
        }
        var fullImg = engine.resolveAssetPath(relImg);
        if (fullImg === void) {
            throw new Exception("Rejected unsafe character image path: " + relImg);
        }
        if (!adapter.loadLayerImage(st.layerId, fullImg, st.scaleX, st.scaleY)) {
            throw new Exception(adapter.lastError);
        }
        st.image = relImg;

        _applyPosition(st);
        adapter.setLayerOpacity(st.layerId, st.opacity);
        adapter.setLayerVisible(st.layerId, true);
        st.visible = true;

        _log("INFO", "CHAR " + action + ": " + charId + " (" + st.displayName + ") expr=" + st.expression +
             " pos=(" + st.positionX + "," + st.positionY + ") scale=(" + st.scaleX + "," + st.scaleY + ") op=" + st.opacity + " z=" + st.zIndex);
        return "continue";
    }

    function handleExpression(engine, node) {
        if (adapter === void || !adapter.ensureReady()) {
            throw new Exception("RenderAdapter not ready for expression");
        }
        var charId = (typeof node.charId == "String" && node.charId != "") ? node.charId : node.id;
        if (typeof charId != "String" || charId == "") {
            throw new Exception("expression command missing 'charId'");
        }
        var st = _ensureCharState(engine, charId);
        if (!adapter.hasLayer(st.layerId)) {
            adapter.createLayer(st.layerId, zBase + int(st.zIndex));
        }

        if (typeof node.dress == "String" && node.dress != "") st.dress = node.dress;
        if (typeof node.expression == "String" && node.expression != "") st.expression = node.expression;

        var explicitSrc = (typeof node.image == "String") ? node.image : ((typeof node.src == "String") ? node.src : "");
        var relImg = _resolveCharImage(engine, charId, st.dress, st.expression, explicitSrc);
        if (relImg == "") {
            throw new Exception("No expression image for '" + charId + "' expr=" + st.expression);
        }
        var fullImg = engine.resolveAssetPath(relImg);
        if (fullImg === void) {
            throw new Exception("Rejected unsafe expression path: " + relImg);
        }
        if (!adapter.loadLayerImage(st.layerId, fullImg, st.scaleX, st.scaleY)) {
            throw new Exception(adapter.lastError);
        }
        st.image = relImg;
        _applyPosition(st);
        _log("INFO", "EXPR: " + charId + " -> " + st.expression + " (reused layer " + st.layerId + ")");
        return "continue";
    }

    function hideAll() {
        var arr = [];
        arr.assign(chars);
        for (var i = 0; i < arr.count; i += 2) {
            var st = arr[i + 1];
            if (st !== void) {
                st.visible = false;
                adapter.setLayerVisible(st.layerId, false);
            }
        }
    }

    function getCharacterState(charId) {
        if (typeof chars[charId] == "Object" && chars[charId] !== void) {
            return chars[charId];
        }
        return void;
    }

    function getAllCharacterStates() {
        var out = %[];
        var arr = [];
        arr.assign(chars);
        for (var i = 0; i < arr.count; i += 2) {
            out[arr[i]] = arr[i + 1];
        }
        return out;
    }

    function getActiveCount() {
        var cnt = 0;
        var arr = [];
        arr.assign(chars);
        for (var i = 0; i < arr.count; i += 2) {
            if (arr[i + 1] !== void && arr[i + 1].visible) cnt++;
        }
        return cnt;
    }

    function clear() {
        var tarr = [];
        tarr.assign(activeTimers);
        for (var i = 0; i < tarr.count; i += 2) {
            var t = tarr[i + 1];
            if (t !== void && isvalid t) {
                t.enabled = false;
                invalidate t;
            }
        }
        activeTimers = %[];

        var arr = [];
        arr.assign(chars);
        for (var i = 0; i < arr.count; i += 2) {
            var st = arr[i + 1];
            if (st !== void && adapter !== void) {
                adapter.destroyLayer(st.layerId);
            }
        }
        chars = %[];
    }

    function dispose() {
        clear();
    }
}

if (typeof global.SenrenCustomMod == "undefined" || global.SenrenCustomMod === void) {
    global.SenrenCustomMod = %[];
}
global.SenrenCustomMod.CharacterManagerClass = _SCMCharacterManager;
if (typeof global.SenrenCustomMod.logInfo == "Object") {
    global.SenrenCustomMod.logInfo("engine/CharacterManager.tjs loaded.");
}
'''

DIALOGUE_MANAGER_TJS = r'''
// SenrenBanka Custom Mode - Phase 4 Step 2 DialogueManager
// Separates pluggable DialogueRenderer from DialogueManager logic so the native
// message window can be swapped in safely later without touching StoryEngine.
// Supports: say (with speaker nameplate), narrate (no nameplate), typewriter reveal,
// instant complete, mouse/Space/Enter advance, Chinese punctuation kinsoku wrapping,
// pause/resume freezing, and conversation history (up to 500 entries).

class _SCMOverlayDialogueRenderer {
    var adapter = void;
    var boxId = "__dlg_box__";
    var zIndex = 500;
    var boxWidth = 1680;
    var boxHeight = 278;
    var boxX = 120;
    var boxY = 766;
    var lineHeight = 46;
    var kinsokuHead = "，。！？、；：」』】》〉”’）】〕…—·．,.!?;:)";

    function _SCMOverlayDialogueRenderer(renderAdapter) {
        adapter = renderAdapter;
    }

    function ensureCreated() {
        if (adapter === void || !adapter.ensureReady()) return false;
        if (!adapter.hasLayer(boxId)) {
            adapter.createLayer(boxId, zIndex, boxWidth, boxHeight);
            adapter.setLayerPos(boxId, boxX, boxY);
            adapter.setLayerOpacity(boxId, 255);
            adapter.setLayerVisible(boxId, false);
        }
        return true;
    }

    function _isKinsokuHead(ch) {
        return (kinsokuHead.indexOf(ch) >= 0);
    }

    // Wrap text respecting explicit '\n' and Chinese line-start punctuation rules (kinsoku)
    function wrapText(layer, text, maxWidth) {
        var lines = [];
        var cur = "";
        for (var i = 0; i < text.length; i++) {
            var ch = text.charAt(i);
            if (ch == "\r") continue;
            if (ch == "\n") {
                lines.add(cur);
                cur = "";
                continue;
            }
            if (cur != "" && layer.font.getTextWidth(cur + ch) > maxWidth) {
                if (_isKinsokuHead(ch)) {
                    // Pull previous char down or attach punctuation softly to current line
                    if (cur.length > 1) {
                        var lastCh = cur.charAt(cur.length - 1);
                        lines.add(cur.substring(0, cur.length - 1));
                        cur = lastCh + ch;
                    } else {
                        cur += ch;
                        lines.add(cur);
                        cur = "";
                    }
                } else {
                    lines.add(cur);
                    cur = ch;
                }
            } else {
                cur += ch;
            }
        }
        if (cur != "" || lines.count == 0) {
            lines.add(cur);
        }
        return lines;
    }

    function render(speaker, visibleText, isComplete, isNarration, historyCount) {
        if (!ensureCreated()) return;
        var l = adapter.getLayer(boxId);
        if (l === void) return;

        var mw = boxWidth, mh = boxHeight;
        l.face = dfAuto;
        l.holdAlpha = false;
        l.fillRect(0, 0, mw, mh, 0x00000000);

        // Main dialogue frame
        var boxTop = 58;
        l.fillRect(0, boxTop, mw, mh - boxTop, isNarration ? 0xDC121426 : 0xE61A1328);
        l.fillRect(0, boxTop, mw, 3, 0xFFE8B86A);
        l.fillRect(0, mh - 3, mw, 3, 0xFFE8B86A);
        l.fillRect(0, boxTop, 3, mh - boxTop, 0xCC9A7844);
        l.fillRect(mw - 3, boxTop, 3, mh - boxTop, 0xCC9A7844);

        // Speaker nameplate (hidden during narration)
        if (!isNarration && speaker != "") {
            l.font.height = 30;
            l.font.bold = true;
            var nw = l.font.getTextWidth(speaker) + 76;
            if (nw < 240) nw = 240;
            if (nw > 520) nw = 520;
            l.fillRect(36, 0, nw, boxTop, 0xF2642A42);
            l.fillRect(36, 0, nw, 3, 0xFFE8B86A);
            l.fillRect(36, 0, 3, boxTop, 0xFFE8B86A);
            l.fillRect(36 + nw - 3, 0, 3, boxTop, 0xFFE8B86A);
            l.drawText(36 + 38, 13, speaker, 0xFDF0D5, 255, true, 255, 0x000000, 2, 1, 1);
        }

        // Body text with kinsoku wrapping (24-bit 0xRRGGBB + crisp drop shadow)
        l.font.height = 32;
        l.font.bold = false;
        var textColor = isNarration ? 0xF0EAD6 : 0xFFFFFF;
        var wrapped = wrapText(l, visibleText, mw - 128);
        var y = boxTop + 34;
        var maxLines = 4;
        for (var i = 0; i < wrapped.count && i < maxLines; i++) {
            l.drawText(64, y, wrapped[i], textColor, 255, true, 255, 0x000000, 2, 1, 1);
            y += lineHeight;
        }

        // Bottom-right status indicator
        l.font.height = 20;
        var hint = isComplete ? "▼ 点击 / 空格 / 回车继续" : "点击快速显示";
        var hw = l.font.getTextWidth(hint);
        l.drawText(mw - hw - 36, mh - 36, hint, isComplete ? 0xF0C978 : 0xC8BFA8, 255, true, 192, 0x000000, 1, 1, 1);

        l.visible = true;
    }

    function hide() {
        if (adapter !== void && adapter.hasLayer(boxId)) {
            adapter.setLayerVisible(boxId, false);
        }
    }

    function clear() {
        if (adapter !== void) {
            adapter.destroyLayer(boxId);
        }
    }
}

class _SCMDialogueManager {
    var adapter = void;
    var renderer = void;
    var logger = void;
    var defaultSpeedMs = 28;
    var maxHistory = 500;

    var active = false;
    var paused = false;
    var isNarration = false;
    var currentSpeaker = "";
    var fullText = "";
    var shownChars = 0;
    var typingComplete = false;
    var typingTimer = void;
    var currentEngine = void;
    var history = [];

    function _SCMDialogueManager(renderAdapter, logObj = void, customRenderer = void) {
        adapter = renderAdapter;
        logger = logObj;
        renderer = (customRenderer !== void) ? customRenderer : new _SCMOverlayDialogueRenderer(renderAdapter);
    }

    function setRenderer(r) {
        if (renderer !== void && typeof renderer.clear == "Object") {
            renderer.clear();
        }
        renderer = r;
    }

    function _log(level, msg) {
        if (logger !== void && typeof logger.log == "Object") {
            logger.log(level, "[DialogueManager] " + msg);
        } else if (typeof global.SenrenCustomMod != "undefined" &&
                   global.SenrenCustomMod !== void &&
                   typeof global.SenrenCustomMod.log == "Object") {
            global.SenrenCustomMod.log(level, "[DialogueManager] " + msg);
        }
    }

    function registerCommands(registry) {
        registry.register("say", handleSay, %[ "module" => "DialogueManager" ]);
        registry.register("narrate", handleNarrate, %[ "module" => "DialogueManager" ]);
    }

    function _stopTimer() {
        if (typingTimer !== void && isvalid typingTimer) {
            typingTimer.enabled = false;
            invalidate typingTimer;
            typingTimer = void;
        }
    }

    function _recordHistory(speaker, text, nar) {
        history.add(%[
            "speaker" => speaker,
            "text" => text,
            "isNarration" => nar
        ]);
        if (history.count > maxHistory) history.erase(0);
    }

    function _renderNow() {
        if (renderer === void) return;
        var vis = (shownChars >= fullText.length) ? fullText : fullText.substring(0, shownChars);
        renderer.render(currentSpeaker, vis, typingComplete, isNarration, history.count);
    }

    function _onTypeTick() {
        if (!active || paused || typingComplete) {
            if (typingTimer !== void && isvalid typingTimer) typingTimer.enabled = false;
            return;
        }
        shownChars++;
        if (shownChars >= fullText.length) {
            shownChars = fullText.length;
            typingComplete = true;
            _stopTimer();
        }
        _renderNow();
    }

    function _startMessage(engine, speaker, text, nar, speedMs) {
        _stopTimer();
        currentEngine = engine;
        currentSpeaker = speaker;
        fullText = text;
        isNarration = nar;
        active = true;
        paused = false;
        _recordHistory(speaker, text, nar);

        var spd = (speedMs !== void) ? int(speedMs) : defaultSpeedMs;
        if (spd <= 0 || fullText.length == 0) {
            shownChars = fullText.length;
            typingComplete = true;
            _renderNow();
        } else {
            shownChars = 1;
            typingComplete = (shownChars >= fullText.length);
            _renderNow();
            if (!typingComplete) {
                typingTimer = new Timer(_onTypeTick, "");
                typingTimer.interval = spd;
                typingTimer.enabled = true;
            }
        }
        _log("INFO", (nar ? "NARRATE" : ("SAY [" + speaker + "]")) + ": " + text);
        return "wait";
    }

    function handleSay(engine, node) {
        if (typeof node.text != "String") {
            throw new Exception("say command missing 'text'");
        }
        var sp = (typeof node.speaker == "String") ? node.speaker : "";
        if (sp == "" && typeof node.charId == "String" && node.charId != "" &&
            typeof engine.characters[node.charId] == "Object") {
            sp = engine.characters[node.charId].name;
        }
        var spd = (typeof node.speed != "undefined") ? int(node.speed) : defaultSpeedMs;
        return _startMessage(engine, sp, node.text, false, spd);
    }

    function handleNarrate(engine, node) {
        if (typeof node.text != "String") {
            throw new Exception("narrate command missing 'text'");
        }
        var spd = (typeof node.speed != "undefined") ? int(node.speed) : defaultSpeedMs;
        return _startMessage(engine, "", node.text, true, spd);
    }

    function fastComplete() {
        if (!active || typingComplete) return false;
        _stopTimer();
        shownChars = fullText.length;
        typingComplete = true;
        _renderNow();
        return true;
    }

    // Called on left-click / Space / Enter: first fast-completes, then advances StoryEngine
    function onUserAdvance() {
        if (!active || paused) return false;
        if (!typingComplete) {
            return fastComplete();
        }
        active = false;
        var eng = currentEngine;
        currentEngine = void;
        if (eng !== void && eng.state == "waiting") {
            return eng.notifyCommandComplete();
        }
        return false;
    }

    function pause() {
        paused = true;
        if (typingTimer !== void && isvalid typingTimer) typingTimer.enabled = false;
    }

    function resume() {
        paused = false;
        if (active && !typingComplete) {
            if (typingTimer !== void && isvalid typingTimer) {
                typingTimer.enabled = true;
            }
        }
    }

    function hide() {
        if (renderer !== void && typeof renderer.hide == "Object") renderer.hide();
    }

    function getState() {
        return %[
            "active" => active,
            "paused" => paused,
            "isNarration" => isNarration,
            "speaker" => currentSpeaker,
            "fullText" => fullText,
            "shownChars" => shownChars,
            "typingComplete" => typingComplete,
            "historyCount" => history.count
        ];
    }

    function clear() {
        _stopTimer();
        active = false;
        paused = false;
        typingComplete = false;
        currentEngine = void;
        if (renderer !== void && typeof renderer.clear == "Object") renderer.clear();
    }

    function dispose() {
        clear();
    }
}

if (typeof global.SenrenCustomMod == "undefined" || global.SenrenCustomMod === void) {
    global.SenrenCustomMod = %[];
}
global.SenrenCustomMod.DialogueRendererOverlayClass = _SCMOverlayDialogueRenderer;
global.SenrenCustomMod.DialogueManagerClass = _SCMDialogueManager;
if (typeof global.SenrenCustomMod.logInfo == "Object") {
    global.SenrenCustomMod.logInfo("engine/DialogueManager.tjs loaded.");
}
'''

UPDATED_DEMO_STORY = {
    "schemaVersion": 1,
    "id": "demo",
    "title": "夕照神社的约定",
    "author": "SenrenBanka Custom Mode",
    "version": "1.1.0",
    "startLabel": "start",
    "variables": {
        "route": "",
        "affection_akane": 0,
        "affection_shiori": 0,
        "allow_tea": True,
        "allow_shrine": True,
    },
    "characters": {
        "akane": {
            "id": "akane",
            "name": "茜",
            "defaultPos": "left",
            "defaultScale": 1.0,
            "defaultZ": 20,
            "dresses": {
                "default": {
                    "normal": "assets/characters/akane/normal.png",
                    "smile": "assets/characters/akane/smile.png",
                    "surprised": "assets/characters/akane/surprised.png",
                }
            },
        },
        "shiori": {
            "id": "shiori",
            "name": "栞",
            "defaultPos": "right",
            "defaultScale": 1.0,
            "defaultZ": 22,
            "dresses": {
                "default": {
                    "normal": "assets/characters/shiori/normal.png",
                    "smile": "assets/characters/shiori/smile.png",
                    "blush": "assets/characters/shiori/blush.png",
                }
            },
        },
    },
    "script": [
        # === 阶段 4 第二步：可交互线性演示（仅使用 background / character / expression / say / narrate） ===
        {"type": "label", "name": "start"},
        {"id": "d1_bg", "type": "background", "src": "assets/backgrounds/shrine_evening.png", "duration": 0},
        {"id": "d1_narrate", "type": "narrate", "text": "傍晚的微风吹过石阶，夕阳把鸟居染成了温暖的橙红色。自定义剧情阶段 4 第二步演示现在开始。"},
        {"id": "d2_akane", "type": "character", "action": "show", "charId": "akane", "dress": "default", "expression": "normal", "pos": "left", "opacity": 255, "z": 20},
        {"id": "d2_shiori", "type": "character", "action": "show", "charId": "shiori", "dress": "default", "expression": "normal", "pos": "right", "opacity": 255, "z": 22},
        {"id": "d3_akane_say", "type": "say", "charId": "akane", "speaker": "茜", "text": "你终于来啦！我刚才一直在鸟居旁边等你呢，今天的晚霞是不是特别好看？"},
        {"id": "d3_shiori_say", "type": "say", "charId": "shiori", "speaker": "栞", "text": "茶室里的热茶也已经沏好了。如果走累了的话，随时都可以去坐一会儿。"},
        {"id": "d4_akane_smile", "type": "expression", "charId": "akane", "dress": "default", "expression": "smile"},
        {"id": "d4_shiori_blush", "type": "expression", "charId": "shiori", "dress": "default", "expression": "blush"},
        {"id": "d4_akane_say2", "type": "say", "charId": "akane", "speaker": "茜", "text": "咦，栞怎么脸红了？明明只是约好一起去喝热茶而已嘛！"},
        {"id": "d5_shiori_say2", "type": "say", "charId": "shiori", "speaker": "栞", "text": "才、才没有呢……只是觉得能像这样在黄昏时分安静地聊聊天，感觉非常难得，也让人忍不住有点害羞罢了。"},
        {"id": "d6_hide_akane", "type": "character", "action": "hide", "charId": "akane"},
        {"id": "d6_bg_tea", "type": "background", "src": "assets/backgrounds/tea_room.png", "duration": 400},
        {"id": "d6_shiori_smile", "type": "expression", "charId": "shiori", "dress": "default", "expression": "smile"},
        {"id": "d6_narrate_tea", "type": "narrate", "text": "推开障子门，温暖的灯光与淡淡的茶香迎面而来。"},
        {"id": "d7_reshow_akane", "type": "character", "action": "show", "charId": "akane", "dress": "default", "expression": "surprised", "pos": "left", "opacity": 255, "z": 20},
        {"id": "d7_akane_long", "type": "say", "charId": "akane", "speaker": "茜", "text": "哇，你们怎么不等我就进茶室啦！不过这里真的好暖和啊……顺便测试一下较长中文对话的自动换行与标点排版效果，确认「，」「。」「！」等标点不会突兀地出现在行首。"},
        {"id": "d8_end", "type": "end", "endingId": "step2_demo_end", "title": "阶段4第二步演示完成"},

        # === 预留：后续步骤接入 choice / audio / save 后启用 ===
        {"type": "label", "name": "branch_demo"},
        {
            "id": "s7_choice",
            "type": "choice",
            "prompt": "要回应谁的提议呢？",
            "options": [
                {
                    "text": "和栞一起去茶室喝热茶",
                    "target": "route_dispatch",
                    "condition": {"scope": "local", "var": "allow_tea", "op": "==", "value": True},
                    "set": [
                        {"scope": "local", "var": "route", "op": "=", "value": "tea"},
                        {"scope": "local", "var": "affection_shiori", "op": "+=", "value": 1},
                    ],
                },
                {
                    "text": "和茜去神社后山看晚霞",
                    "target": "route_dispatch",
                    "condition": {"scope": "local", "var": "allow_shrine", "op": "==", "value": True},
                    "set": [
                        {"scope": "local", "var": "route", "op": "=", "value": "shrine"},
                        {"scope": "local", "var": "affection_akane", "op": "+=", "value": 1},
                    ],
                },
            ],
        },
        {"type": "label", "name": "route_dispatch"},
        {"id": "s8_if", "type": "if", "scope": "local", "var": "route", "op": "==", "value": "tea", "thenTarget": "branch_tea", "elseTarget": "branch_shrine"},
        {"type": "label", "name": "branch_tea"},
        {"id": "tea_end", "type": "end", "endingId": "ending_tea", "title": "茶香结局"},
        {"type": "label", "name": "branch_shrine"},
        {"id": "shrine_end", "type": "end", "endingId": "ending_shrine", "title": "晚霞结局"},
    ],
}

UPDATED_MAIN_TJS = r'''
// SenrenBanka Custom Mode - Phase 4 Step 2 Main Entry
// Connects StoryEngine + CommandRegistry + RenderAdapter + SceneManager +
// CharacterManager + DialogueManager to F9 hotkey & non-destructive title button.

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
    var name = "自定义剧情模式 (Stage 4 Step 2)";
    var version = "0.4.2";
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
            "engine/SceneManager.tjs",
            "engine/CharacterManager.tjs",
            "engine/DialogueManager.tjs"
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
            ns.logInfo("All Stage 4 Step 2 engine modules loaded.");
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

        ns.logInfo("=== Opening Custom Story Demo (Stage 4 Step 2) ===");
        if (titleBtn !== void && isvalid titleBtn) titleBtn.visible = false;

        try {
            if (typeof global.kag.bgm == "Object" && global.kag.bgm !== void) {
                savedBgmVol = global.kag.bgm.volume;
                global.kag.bgm.volume = 0;
            }
        } catch (e) {}

        adapter  = new global.SenrenCustomMod.RenderAdapterClass(ns);
        if (!adapter.init()) {
            ns.logError("RenderAdapter init failed: " + adapter.lastError);
            return;
        }
        adapter.setRootMouseDown(_onStageClick);

        registry = new global.SenrenCustomMod.CommandRegistryClass(ns);
        engine   = new global.SenrenCustomMod.StoryEngineClass(registry, ns);
        sceneMgr = new global.SenrenCustomMod.SceneManagerClass(adapter, ns);
        charMgr  = new global.SenrenCustomMod.CharacterManagerClass(adapter, ns);
        dlgMgr   = new global.SenrenCustomMod.DialogueManagerClass(adapter, ns);

        sceneMgr.registerCommands(registry);
        charMgr.registerCommands(registry);
        dlgMgr.registerCommands(registry);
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
        if (dlgMgr !== void) { dlgMgr.dispose(); dlgMgr = void; }
        if (charMgr !== void) { charMgr.dispose(); charMgr = void; }
        if (sceneMgr !== void) { sceneMgr.dispose(); sceneMgr = void; }
        if (exitBtn !== void && isvalid exitBtn) { invalidate exitBtn; exitBtn = void; }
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

TEST_STEP2_TJS = r'''
// Phase 4 Step 2 Live Steam Test Suite (Tests 1 - 12 + BMP Stage Captures)
var _s2Log = [];
var _s2Pass = 0;
var _s2Fail = 0;
var _s2Done = false;
var _s2Timer = void;
var _s2Ticks = 0;
var _s2Root = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/";
var _s2ShotDir = _s2Root + "diagnostics/shots/";

function _s2Out(s) { _s2Log.add(s); }
function _s2Assert(name, cond, detail = "") {
    if (cond) {
        _s2Pass++;
        _s2Out("[PASS] " + name + (detail != "" ? (" | " + detail) : ""));
    } else {
        _s2Fail++;
        _s2Out("[FAIL] " + name + (detail != "" ? (" | " + detail) : ""));
    }
}

class _S2Logger {
    var root = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/";
    var loader = void;
    var CommandRegistryClass = void;
    var StoryEngineClass = void;
    var RenderAdapterClass = void;
    var SceneManagerClass = void;
    var CharacterManagerClass = void;
    var DialogueRendererOverlayClass = void;
    var DialogueManagerClass = void;
    function _S2Logger() {}
    function log(lv, msg) { _s2Out("  [" + lv + "] " + msg); }
    function logInfo(msg) { log("INFO", msg); }
    function logWarn(msg) { log("WARN", msg); }
    function logError(msg) { log("ERROR", msg); }
}

function _s2RunAll() {
    if (_s2Done) return;
    _s2Done = true;
    _s2Out("=== PHASE 4 STEP 2 LIVE TEST SUITE (12 TESTS) ===");
    _s2Out("Engine: " + System.versionString + " | Res: " + kag.scWidth + "x" + kag.scHeight);

    var logger = new _S2Logger();
    global.SenrenCustomMod = logger;

    var baseChildBefore = kag.fore.base.children.count;
    var origBgmVol = kag.bgm.volume;
    kag.bgm.volume = 0;

    try {
        Scripts.execStorage(_s2Root + "bootstrap/loader.tjs");
        Scripts.execStorage(_s2Root + "engine/CommandRegistry.tjs");
        Scripts.execStorage(_s2Root + "engine/StoryEngine.tjs");
        Scripts.execStorage(_s2Root + "engine/RenderAdapter.tjs");
        Scripts.execStorage(_s2Root + "engine/SceneManager.tjs");
        Scripts.execStorage(_s2Root + "engine/CharacterManager.tjs");
        Scripts.execStorage(_s2Root + "engine/DialogueManager.tjs");
    } catch (e) {
        _s2Assert("Setup.loadModules", false, e.message);
        _s2Log.save(_s2Root + "diagnostics/stage4_step2_test.log");
        kag.bgm.volume = origBgmVol;
        return;
    }

    var adapter  = new logger.RenderAdapterClass(logger);
    var initOk   = adapter.init();
    _s2Assert("Setup.renderAdapterInit", initOk && adapter.kagBaseAvailable, "world=" + adapter.worldAvailable);

    var reg      = new logger.CommandRegistryClass(logger);
    var eng      = new logger.StoryEngineClass(reg, logger);
    var sceneMgr = new logger.SceneManagerClass(adapter, logger);
    var charMgr  = new logger.CharacterManagerClass(adapter, logger);
    var dlgMgr   = new logger.DialogueManagerClass(adapter, logger);
    sceneMgr.registerCommands(reg);
    charMgr.registerCommands(reg);
    dlgMgr.registerCommands(reg);

    var demoPath = _s2Root + "stories/demo/story.json";
    var demoBase = _s2Root + "stories/demo/";
    var loaded   = eng.loadStoryFromFile(demoPath, demoBase);
    _s2Assert("Setup.loadDemoStory", loaded, "nodes=" + eng.script.count);

    // TEST 1: Single background
    var r1 = sceneMgr.handleBackground(eng, %[ "type" => "background", "src" => "assets/backgrounds/shrine_evening.png", "duration" => 0 ]);
    var shot1 = adapter.captureStageBmp(_s2ShotDir + "shot_t1_bg.bmp");
    _s2Assert("Test1.singleBackground", r1 == "continue" && sceneMgr.getState().currentSrc == "assets/backgrounds/shrine_evening.png" && shot1,
              "active=" + adapter.getActiveCount());

    // TEST 2: 100 consecutive background switches (leak test)
    var stBefore = adapter.getStats();
    for (var i = 0; i < 100; i++) {
        var bgSrc = ((i % 2) == 0) ? "assets/backgrounds/tea_room.png" : "assets/backgrounds/shrine_evening.png";
        sceneMgr.handleBackground(eng, %[ "type" => "background", "src" => bgSrc, "duration" => 0 ]);
    }
    var stAfter = adapter.getStats();
    _s2Assert("Test2.100BackgroundSwitchesNoLeak",
              stAfter.activeCount == stBefore.activeCount && stAfter.allocCount == stBefore.allocCount,
              "switches=" + sceneMgr.switchCount + " alloc=" + stBefore.allocCount + "->" + stAfter.allocCount + " active=" + stBefore.activeCount + "->" + stAfter.activeCount);

    // TEST 3: Show Akane alone
    charMgr.handleCharacter(eng, %[ "type" => "character", "action" => "show", "charId" => "akane", "dress" => "default", "expression" => "normal", "pos" => "left", "opacity" => 255, "z" => 20 ]);
    var akSt = charMgr.getCharacterState("akane");
    _s2Assert("Test3.showAkane", akSt !== void && akSt.visible && akSt.displayName == "茜" && charMgr.getActiveCount() == 1,
              "img=" + akSt.image + " pos=(" + akSt.positionX + "," + akSt.positionY + ")");

    // TEST 4: Hide Akane & show Shiori alone
    charMgr.handleCharacter(eng, %[ "type" => "character", "action" => "hide", "charId" => "akane" ]);
    charMgr.handleCharacter(eng, %[ "type" => "character", "action" => "show", "charId" => "shiori", "dress" => "default", "expression" => "normal", "pos" => "right", "opacity" => 255, "z" => 22 ]);
    var shSt = charMgr.getCharacterState("shiori");
    _s2Assert("Test4.showShiori", shSt !== void && shSt.visible && shSt.displayName == "栞" && charMgr.getActiveCount() == 1,
              "img=" + shSt.image + " pos=(" + shSt.positionX + "," + shSt.positionY + ")");

    // TEST 5: Show both characters simultaneously
    charMgr.handleCharacter(eng, %[ "type" => "character", "action" => "show", "charId" => "akane", "pos" => "left", "expression" => "normal" ]);
    var shot5 = adapter.captureStageBmp(_s2ShotDir + "shot_t5_two_chars.bmp");
    _s2Assert("Test5.twoCharactersSimultaneous", charMgr.getActiveCount() == 2 && shot5,
              "activeLayers=" + adapter.getActiveCount());

    // TEST 6: Switch expressions WITHOUT allocating new layers
    var allocBeforeExpr = adapter.getStats().allocCount;
    charMgr.handleExpression(eng, %[ "type" => "expression", "charId" => "akane", "expression" => "smile" ]);
    charMgr.handleExpression(eng, %[ "type" => "expression", "charId" => "shiori", "expression" => "blush" ]);
    var shot6 = adapter.captureStageBmp(_s2ShotDir + "shot_t6_expressions.bmp");
    var allocAfterExpr = adapter.getStats().allocCount;
    _s2Assert("Test6.expressionSwitchReusesLayers",
              allocAfterExpr == allocBeforeExpr && charMgr.getCharacterState("akane").expression == "smile" &&
              charMgr.getCharacterState("shiori").expression == "blush" && shot6,
              "alloc=" + allocBeforeExpr + "->" + allocAfterExpr);

    // TEST 7: Hide and re-show Akane reusing original layer
    charMgr.handleCharacter(eng, %[ "type" => "character", "action" => "hide", "charId" => "akane" ]);
    var visHidden = charMgr.getCharacterState("akane").visible;
    charMgr.handleCharacter(eng, %[ "type" => "character", "action" => "show", "charId" => "akane", "expression" => "surprised" ]);
    var visShown = charMgr.getCharacterState("akane").visible;
    _s2Assert("Test7.hideAndReshowReusesLayer", !visHidden && visShown && adapter.getStats().allocCount == allocBeforeExpr,
              "alloc=" + adapter.getStats().allocCount);

    // TEST 8: Chinese speaker & long dialogue with typewriter + fastComplete + screenshot
    dlgMgr.handleSay(eng, %[
        "type" => "say", "charId" => "akane", "speaker" => "茜",
        "text" => "今天傍晚的晚霞真的超级好看呢！顺便测试较长中文对话的自动换行与标点排版效果，「，」「。」「！」不应当出现在行首。",
        "speed" => 30
    ]);
    var stMid = dlgMgr.getState();
    dlgMgr.fastComplete();
    var stFull = dlgMgr.getState();
    var shot8 = adapter.captureStageBmp(_s2ShotDir + "shot_t8_dialogue.bmp");
    _s2Assert("Test8.sayChineseAndFastComplete",
              stMid.speaker == "茜" && !stMid.typingComplete && stFull.typingComplete && stFull.shownChars == stFull.fullText.length && shot8,
              "len=" + stFull.fullText.length + " history=" + stFull.historyCount);

    // TEST 9: Narration (no speaker nameplate) + advance
    dlgMgr.handleNarrate(eng, %[
        "type" => "narrate",
        "text" => "微风轻轻拂过石阶，远处的风铃传来清脆的响声。推开茶室的门，温暖的灯光映照着两人的笑脸。",
        "speed" => 0
    ]);
    var narSt = dlgMgr.getState();
    var shot9 = adapter.captureStageBmp(_s2ShotDir + "shot_t9_narrate.bmp");
    _s2Assert("Test9.narrateNoSpeaker", narSt.isNarration && narSt.speaker == "" && narSt.typingComplete && shot9,
              "history=" + narSt.historyCount);

    // TEST 10: Full mixed demo story execution (bg + 2 chars + expr + say + narrate + tea_room fade + end)
    dlgMgr.clear();
    charMgr.clear();
    sceneMgr.clear();
    eng.loadStoryFromFile(demoPath, demoBase);
    eng.start();
    var steps = 0;
    while (eng.state != "ended" && steps < 40) {
        steps++;
        if (sceneMgr.inTransition) {
            sceneMgr.finishTransition(true);
        } else if (dlgMgr.active) {
            dlgMgr.fastComplete();
            dlgMgr.onUserAdvance();
        } else if (eng.state == "waiting") {
            eng.advance();
        }
    }
    _s2Assert("Test10.fullDemoMixedStory",
              eng.state == "ended" && eng.endingInfo.endingId == "step2_demo_end" &&
              sceneMgr.getState().currentSrc == "assets/backgrounds/tea_room.png",
              "steps=" + steps + " ending=" + eng.endingInfo.endingId + " finalBg=" + sceneMgr.getState().currentSrc);

    // TEST 11: Mid-story exit & full cleanup (zero lingering managed layers)
    eng.loadStoryFromFile(demoPath, demoBase);
    eng.start();
    dlgMgr.clear();
    charMgr.clear();
    sceneMgr.clear();
    var statsClean = adapter.getStats();
    adapter.dispose();
    var statsDisposed = adapter.getStats();
    _s2Assert("Test11.midExitFullCleanup",
              statsClean.activeCount == 0 && !statsDisposed.rootAlive && statsClean.allocCount == statsClean.freeCount,
              "alloc=" + statsClean.allocCount + " free=" + statsClean.freeCount + " active=" + statsClean.activeCount);

    // TEST 12: Verify kag.fore.base restored & original BGM volume restored
    kag.bgm.volume = origBgmVol;
    var baseChildAfter = kag.fore.base.children.count;
    _s2Assert("Test12.originalTitleUntouched",
              baseChildAfter == baseChildBefore && kag.bgm.volume == origBgmVol,
              "baseChildren=" + baseChildBefore + "->" + baseChildAfter + " bgmVol=" + kag.bgm.volume);

    _s2Out("=== SUMMARY: PASS=" + _s2Pass + " FAIL=" + _s2Fail + " ===");
    try { _s2Log.save(_s2Root + "diagnostics/stage4_step2_test.log"); } catch (e) {}
}

function _s2Tick() {
    _s2Ticks++;
    if (_s2Done) {
        if (_s2Timer !== void) _s2Timer.enabled = false;
        return;
    }
    if (typeof global.kag != "undefined" && global.kag !== void && global.kag !== null && _s2Ticks >= 8) {
        try {
            _s2RunAll();
        } catch (e) {
            _s2Out("UNCAUGHT ERR=" + e.message);
            try { _s2Log.save(_s2Root + "diagnostics/stage4_step2_test.log"); } catch (e2) {}
        }
        _s2Timer.enabled = false;
    }
}

try {
    Scripts.execStorage("startup.tjs");
} catch (e) {
    _s2Out("chain ERR=" + e.message);
}

try {
    _s2Timer = new Timer(_s2Tick, "");
    _s2Timer.interval = 400;
    _s2Timer.enabled = true;
} catch (e) {
    _s2Out("timer ERR=" + e.message);
    try { _s2Log.save(_s2Root + "diagnostics/stage4_step2_test.log"); } catch (e2) {}
}
'''


def main():
    (MOD_ROOT / "diagnostics" / "shots").mkdir(parents=True, exist_ok=True)
    write_tjs("engine/RenderAdapter.tjs", RENDER_ADAPTER_TJS)
    write_tjs("engine/SceneManager.tjs", SCENE_MANAGER_TJS)
    write_tjs("engine/CharacterManager.tjs", CHARACTER_MANAGER_TJS)
    write_tjs("engine/DialogueManager.tjs", DIALOGUE_MANAGER_TJS)
    write_json("stories/demo/story.json", UPDATED_DEMO_STORY)
    write_tjs("scripts/main.tjs", UPDATED_MAIN_TJS)
    write_tjs("diagnostics/test_stage4_step2.tjs", TEST_STEP2_TJS)


if __name__ == "__main__":
    main()
