#!/usr/bin/env python3
"""Generate UTF-16LE BOM OriginalAssetAdapter.tjs and OriginalAudioPreview.tjs."""
from pathlib import Path

OUT_DIR = Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod\engine")

ADAPTER_TJS = r'''// SenrenBanka Custom Mode - OriginalAssetAdapter
// Provides safe read-only runtime access to already-mounted official KiriKiriZ
// archives (bgimage.xp3, fgimage.xp3, evimage.xp3, data.xp3, bgm.xp3, voice.xp3).
// Never extracts, copies, repacks, or modifies official resources.

class _SCMOriginalAssetAdapter {
    var logger = void;
    var lastError = "";
    var infoCache = void;    // infoFile -> %[ dresses: %{name->%{diff->[layerNames]}}, faces: %{code->[layerNames]} ]
    var layoutCache = void;  // layoutFile -> %[ canvasW, canvasH, layers: [...], groups: %{id->name} ]
    var cachedFontFace = void;
    var standRenderCount = 0;
    var cgLoadCount = 0;

    function _SCMOriginalAssetAdapter(logObj = void) {
        logger = logObj;
        infoCache = %[];
        layoutCache = %[];
    }

    function _log(level, msg) {
        if (logger !== void && typeof logger.log == "Object") {
            logger.log(level, "[OriginalAssetAdapter] " + msg);
        } else if (typeof global.SenrenCustomMod != "undefined" &&
                   global.SenrenCustomMod !== void &&
                   typeof global.SenrenCustomMod.log == "Object") {
            global.SenrenCustomMod.log(level, "[OriginalAssetAdapter] " + msg);
        }
    }

    function _normSlash(s) {
        var out = "";
        for (var i = 0; i < s.length; i++) {
            var ch = s.charAt(i);
            out += (ch == "\\") ? "/" : ch;
        }
        return out;
    }

    function resolveOriginalStorage(storagePath) {
        if (typeof storagePath != "String" || storagePath == "") return void;
        var norm = _normSlash(storagePath);
        if (norm.indexOf("..") >= 0 || norm.indexOf(":") >= 0 || norm.charAt(0) == "/") {
            lastError = "Blocked unsafe original storage path: " + storagePath;
            _log("ERROR", lastError);
            return void;
        }
        if (!Storages.isExistentStorage(norm)) {
            lastError = "Original storage not found: " + norm;
            _log("ERROR", lastError);
            return void;
        }
        return norm;
    }

    function isSupportedOriginalImage(path) {
        var ext = Storages.extractStorageExt(path).toLowerCase();
        return (ext == ".png" || ext == ".jpg" || ext == ".jpeg" || ext == ".tlg" || ext == ".pimg");
    }

    // Discover verified native Chinese game font (Source Han Sans SC / 思源黑体)
    function getNativeUiFontFace() {
        if (cachedFontFace !== void) return cachedFontFace;
        var preferred = ["思源黑体 Medium", "思源黑体", "思源黑体 Normal", "微软雅黑", "Microsoft YaHei UI"];
        var tmp = void;
        try {
            tmp = new Layer(global.kag, global.kag.fore.base);
            tmp.visible = false;
            tmp.font.height = 32;
            var fl = tmp.font.getList(0);
            for (var p = 0; p < preferred.count; p++) {
                var cand = preferred[p];
                for (var i = 0; i < fl.count; i++) {
                    if (fl[i] == cand) {
                        cachedFontFace = cand;
                        invalidate tmp;
                        _log("INFO", "Selected native UI font: " + cachedFontFace);
                        return cachedFontFace;
                    }
                }
            }
        } catch (e) {
            _log("WARN", "Font discovery fallback: " + e.message);
        }
        if (tmp !== void && isvalid tmp) invalidate tmp;
        cachedFontFace = "微软雅黑";
        return cachedFontFace;
    }

    // Parse and cache *_info.txt (tab-separated dress & face mappings)
    function parseInfoFile(infoFile) {
        if (typeof infoCache[infoFile] == "Object" && infoCache[infoFile] !== void) {
            return infoCache[infoFile];
        }
        var okPath = resolveOriginalStorage(infoFile);
        if (okPath === void) return void;

        var lines = [];
        lines.load(okPath);
        var dresses = %[];
        var faces = %[];
        for (var i = 0; i < lines.count; i++) {
            var line = lines[i].trim();
            if (line == "" || line.charAt(0) == "#") continue;
            var cols = line.split("\t");
            if (cols.count < 4) continue;
            var kind = cols[0];
            var key = cols[1];
            if (kind == "dress" && cols.count >= 5) {
                var diffStr = cols[3];
                var lName = cols[4];
                if (typeof dresses[key] != "Object") dresses[key] = %[];
                if (typeof dresses[key][diffStr] != "Object") dresses[key][diffStr] = [];
                dresses[key][diffStr].add(lName);
            } else if (kind == "face") {
                var fName = cols[3];
                if (typeof faces[key] != "Object") faces[key] = [];
                faces[key].add(fName);
            }
        }
        var parsed = %[ "dresses" => dresses, "faces" => faces ];
        infoCache[infoFile] = parsed;
        return parsed;
    }

    // Parse and cache *_0.txt (1:1 canvas & TLG part coordinates)
    function parseLayoutFile(layoutFile) {
        if (typeof layoutCache[layoutFile] == "Object" && layoutCache[layoutFile] !== void) {
            return layoutCache[layoutFile];
        }
        var okPath = resolveOriginalStorage(layoutFile);
        if (okPath === void) return void;

        var lines = [];
        lines.load(okPath);
        var canvasW = 1800;
        var canvasH = 2550;
        var layers = [];
        var groups = %[];

        for (var i = 0; i < lines.count; i++) {
            var raw = lines[i];
            if (raw.trim() == "" || raw.charAt(0) == "#") continue;
            var cols = raw.split("\t");
            if (cols.count >= 6 && cols[0] == "" && cols[1] == "") {
                var cw = int(cols[4]);
                var ch = int(cols[5]);
                if (cw > 0 && ch > 0) { canvasW = cw; canvasH = ch; }
                continue;
            }
            if (cols.count < 10) continue;
            var lType = int(cols[0]);
            var name = cols[1];
            var left = int(cols[2]);
            var top = int(cols[3]);
            var width = int(cols[4]);
            var height = int(cols[5]);
            var blendType = int(cols[6]);
            var opacity = int(cols[7]);
            var layerId = cols[9];
            var groupId = (cols.count >= 11) ? cols[10] : "";

            if (lType == 2) {
                groups[layerId] = name;
            } else if (lType == 0) {
                layers.add(%[
                    "name" => name,
                    "left" => left,
                    "top" => top,
                    "width" => width,
                    "height" => height,
                    "blendType" => blendType,
                    "opacity" => opacity,
                    "layerId" => layerId,
                    "groupId" => groupId
                ]);
            }
        }
        var parsed = %[
            "canvasW" => canvasW,
            "canvasH" => canvasH,
            "layers" => layers,
            "groups" => groups
        ];
        layoutCache[layoutFile] = parsed;
        return parsed;
    }

    function _findLayerForSpec(layout, specName) {
        var slashIdx = specName.indexOf("/");
        var targetGroup = "";
        var targetName = specName;
        if (slashIdx >= 0) {
            targetGroup = specName.substring(0, slashIdx);
            targetName = specName.substring(slashIdx + 1, specName.length - slashIdx - 1);
        }
        var layers = layout.layers;
        var groups = layout.groups;
        for (var i = 0; i < layers.count; i++) {
            var ly = layers[i];
            if (ly.name != targetName) continue;
            if (targetGroup == "") {
                if (ly.groupId == "") return ly;
            } else {
                var gn = (typeof groups[ly.groupId] == "String") ? groups[ly.groupId] : "";
                if (gn == targetGroup) return ly;
            }
        }
        // Fallback match ignoring group constraint if not found
        for (var j = 0; j < layers.count; j++) {
            if (layers[j].name == targetName) return layers[j];
        }
        return void;
    }

    // Composite an original character standing sprite (costume + face + hair overlay)
    // onto targetLayer using mounted fgimage.xp3 TLG parts. Reuses targetLayer directly!
    function renderStandToLayer(targetLayer, standSpec, scaleX = 1.0, scaleY = 1.0) {
        lastError = "";
        if (targetLayer === void || !isvalid targetLayer) {
            lastError = "Target layer invalid";
            return false;
        }
        var infoFile = standSpec.infoFile;
        var layoutFile = standSpec.layoutFile;
        var partPrefix = standSpec.partPrefix;
        var costume = (typeof standSpec.costume == "String" && standSpec.costume != "") ? standSpec.costume : "制服";
        var faceCode = (typeof standSpec.face == "String" && standSpec.face != "") ? standSpec.face : "01";
        var diffKey = (typeof standSpec.diff != "undefined") ? ("" + int(standSpec.diff)) : "1";
        var baseScale = (typeof standSpec.baseScale != "undefined") ? real(standSpec.baseScale) : 0.65;

        var info = parseInfoFile(infoFile);
        if (info === void) return false;
        var layout = parseLayoutFile(layoutFile);
        if (layout === void) return false;

        var dressEntry = info.dresses[costume];
        if (typeof dressEntry != "Object" || dressEntry === void) {
            lastError = "Costume not found in " + infoFile + ": " + costume;
            _log("ERROR", lastError);
            return false;
        }
        var dressNames = dressEntry[diffKey];
        if (typeof dressNames != "Object" || dressNames === void) {
            dressNames = dressEntry["1"];
        }
        if (typeof dressNames != "Object" || dressNames === void) {
            lastError = "Diff '" + diffKey + "' not found for costume '" + costume + "'";
            _log("ERROR", lastError);
            return false;
        }

        var faceNames = info.faces[faceCode];
        if (typeof faceNames != "Object" || faceNames === void) {
            faceNames = info.faces["01"];
        }

        // Collect selected layer records (preserve bottom-to-top painter order!)
        var selectedSet = %[];
        var selectedList = [];
        var dressBody = void;

        for (var i = 0; i < dressNames.count; i++) {
            var dl = _findLayerForSpec(layout, dressNames[i]);
            if (dl !== void) {
                selectedSet[dl.layerId] = dl;
                if (dressBody === void) dressBody = dl;
            }
        }
        if (faceNames !== void) {
            for (var j = 0; j < faceNames.count; j++) {
                var fl = _findLayerForSpec(layout, faceNames[j]);
                if (fl !== void) selectedSet[fl.layerId] = fl;
            }
        }

        // Walk layout.layers in reverse order (bottommost first, topmost last!)
        for (var r = layout.layers.count - 1; r >= 0; r--) {
            var rec = layout.layers[r];
            if (typeof selectedSet[rec.layerId] == "Object" && selectedSet[rec.layerId] !== void) {
                selectedList.add(rec);
            }
        }
        if (selectedList.count == 0) {
            lastError = "No stand parts resolved for " + costume + "/" + faceCode;
            _log("ERROR", lastError);
            return false;
        }

        // Stable bounding box anchored to the base costume layer (zero jitter on expression change!)
        var minX = 99999, minY = 99999, maxX = -1, maxY = -1;
        if (dressBody !== void) {
            minX = dressBody.left;
            minY = dressBody.top;
            maxX = dressBody.left + dressBody.width;
            maxY = dressBody.top + dressBody.height;
        }
        for (var k = 0; k < selectedList.count; k++) {
            var p = selectedList[k];
            if (p.left < minX) minX = p.left;
            if (p.top < minY) minY = p.top;
            if (p.left + p.width > maxX) maxX = p.left + p.width;
            if (p.top + p.height > maxY) maxY = p.top + p.height;
        }
        var boxW = maxX - minX;
        var boxH = maxY - minY;
        if (boxW <= 0 || boxH <= 0) {
            lastError = "Invalid stand bounding box";
            return false;
        }

        // Crop excessive empty feet below torso when desired? Keep natural height from top -> bottom.
        var comp = new Layer(global.kag, global.kag.fore.base);
        comp.visible = false;
        var partLay = new Layer(global.kag, global.kag.fore.base);
        partLay.visible = false;
        var ok = false;

        try {
            comp.type = ltAlpha;
            comp.setImageSize(boxW, boxH);
            comp.setSizeToImageSize();
            comp.face = dfAuto;
            comp.holdAlpha = false;
            comp.fillRect(0, 0, boxW, boxH, 0x00000000);

            for (var m = 0; m < selectedList.count; m++) {
                var item = selectedList[m];
                var storage = partPrefix + item.layerId + ".tlg";
                if (!Storages.isExistentStorage(storage)) {
                    _log("WARN", "Missing TLG part (skipped): " + storage);
                    continue;
                }
                partLay.loadImages(storage);
                var dx = item.left - minX;
                var dy = item.top - minY;
                var mode = (item.blendType == 16) ? omPsMultiplicative : omAlpha;
                var op = item.opacity;
                if (op < 0) op = 0;
                if (op > 255) op = 255;
                comp.operateRect(dx, dy, partLay, 0, 0, partLay.imageWidth, partLay.imageHeight, mode, op);
            }

            var sx = baseScale * ((scaleX === void) ? 1.0 : real(scaleX));
            var sy = baseScale * ((scaleY === void) ? 1.0 : real(scaleY));
            var outW = int(Math.round(boxW * sx));
            var outH = int(Math.round(boxH * sy));
            if (outW < 1) outW = 1;
            if (outH < 1) outH = 1;

            targetLayer.type = ltAlpha;
            targetLayer.setImageSize(outW, outH);
            targetLayer.setSizeToImageSize();
            targetLayer.face = dfAuto;
            targetLayer.holdAlpha = false;
            targetLayer.fillRect(0, 0, outW, outH, 0x00000000);
            targetLayer.stretchCopy(0, 0, outW, outH, comp, 0, 0, boxW, boxH, stFastLinear);
            ok = true;
            standRenderCount++;
        } catch (e) {
            lastError = "renderStandToLayer failed: " + e.message;
            _log("ERROR", lastError);
        }

        if (isvalid partLay) invalidate partLay;
        if (isvalid comp) invalidate comp;
        return ok;
    }

    // Load an original background or CG (.png / .PNG / .jpg / .tlg / .pimg) onto targetLayer,
    // fitting/covering stageW x stageH cleanly with zero leaked layers.
    function loadCgToLayer(targetLayer, storagePath, stageW, stageH, diffName = "", fitMode = "cover") {
        lastError = "";
        var okPath = resolveOriginalStorage(storagePath);
        if (okPath === void) return false;
        if (targetLayer === void || !isvalid targetLayer) {
            lastError = "Target layer invalid";
            return false;
        }
        var ext = Storages.extractStorageExt(okPath).toLowerCase();
        var srcLay = void;
        var isPsd = false;
        var ok = false;

        try {
            if (ext == ".pimg") {
                srcLay = new global.PSDLayer(global.kag, global.kag.fore.base);
                srcLay.visible = false;
                srcLay.loadImages(okPath);
                isPsd = true;
                // Select requested diff variant (e.g., "Aa", "Ab:Aa", "Ba") via PSB metadata if available
                if (typeof diffName == "String" && diffName != "") {
                    try {
                        srcLay.hideAll();
                        var parts = diffName.split(":");
                        for (var i = parts.count - 1; i >= 0; i--) {
                            var nm = parts[i].trim();
                            if (nm != "") srcLay.setVisible(nm, true);
                        }
                        srcLay.refreshImage();
                    } catch (ed) {
                        _log("WARN", "PSDLayer diff select warning (" + diffName + "): " + ed.message);
                    }
                } else {
                    try { srcLay.refreshImage(); } catch (er) {}
                }
            } else {
                srcLay = new Layer(global.kag, global.kag.fore.base);
                srcLay.visible = false;
                srcLay.loadImages(okPath);
            }

            var sw = isPsd ? srcLay.width : srcLay.imageWidth;
            var sh = isPsd ? srcLay.height : srcLay.imageHeight;
            if (sw <= 0 || sh <= 0) {
                throw new Exception("Loaded original image has zero size: " + okPath);
            }

            targetLayer.type = ltOpaque;
            targetLayer.setImageSize(stageW, stageH);
            targetLayer.setSizeToImageSize();
            targetLayer.face = dfAuto;
            targetLayer.holdAlpha = false;
            targetLayer.fillRect(0, 0, stageW, stageH, 0xFF000000);

            // Preserve aspect ratio: "cover" fills screen cleanly (e.g. 2220x1280 BGs), "contain" shows full image
            var ratioX = real(stageW) / real(sw);
            var ratioY = real(stageH) / real(sh);
            var scale = (fitMode == "contain") ? ((ratioX < ratioY) ? ratioX : ratioY) : ((ratioX > ratioY) ? ratioX : ratioY);
            var dw = int(Math.round(sw * scale));
            var dh = int(Math.round(sh * scale));
            var dx = (stageW - dw) \ 2;
            var dy = (stageH - dh) \ 2;
            targetLayer.stretchCopy(dx, dy, dw, dh, srcLay, 0, 0, sw, sh, stFastLinear);
            ok = true;
            cgLoadCount++;
        } catch (e) {
            lastError = "loadCgToLayer failed (" + okPath + "): " + e.message;
            _log("ERROR", lastError);
        }

        if (srcLay !== void && isvalid srcLay) invalidate srcLay;
        return ok;
    }

    function clearCache() {
        infoCache = %[];
        layoutCache = %[];
    }

    function dispose() {
        clearCache();
    }
}

if (typeof global.SenrenCustomMod == "undefined" || global.SenrenCustomMod === void) {
    global.SenrenCustomMod = %[];
}
global.SenrenCustomMod.OriginalAssetAdapterClass = _SCMOriginalAssetAdapter;
if (typeof global.SenrenCustomMod.logInfo == "Object") {
    global.SenrenCustomMod.logInfo("engine/OriginalAssetAdapter.tjs loaded.");
}
'''

AUDIO_PREVIEW_TJS = r'''// SenrenBanka Custom Mode - Minimal Original Audio Preview Adapter
// Used for verifying mounted BGM (.opus), SE (.ogg), and Voice (.ogg) playback
// in the rebuilt original-asset Demo. Will be replaced by full AudioManager.tjs
// in Phase 4 Step 3 (fades, cross-switch, pause/resume, multi-SE pool, callbacks).

class _SCMOriginalAudioPreview {
    var logger = void;
    var bgmBuf = void;
    var seBufs = [];
    var voiceBuf = void;
    var lastBgmInfo = void;
    var lastSeInfo = void;
    var lastVoiceInfo = void;

    function _SCMOriginalAudioPreview(logObj = void) {
        logger = logObj;
    }

    function _log(level, msg) {
        if (logger !== void && typeof logger.log == "Object") {
            logger.log(level, "[OriginalAudioPreview] " + msg);
        } else if (typeof global.SenrenCustomMod != "undefined" &&
                   global.SenrenCustomMod !== void &&
                   typeof global.SenrenCustomMod.log == "Object") {
            global.SenrenCustomMod.log(level, "[OriginalAudioPreview] " + msg);
        }
    }

    function registerCommands(registry) {
        registry.register("audio", handleAudio, %[ "module" => "OriginalAudioPreview" ]);
        registry.register("sound", handleSound, %[ "module" => "OriginalAudioPreview" ]);
        registry.register("voice", handleVoice, %[ "module" => "OriginalAudioPreview" ]);
    }

    function _resolvePath(engine, node) {
        var src = (typeof node.src == "String" && node.src != "") ? node.src : "";
        if (src == "") return void;
        var isOrig = (typeof node.source == "String" && node.source == "original");
        if (isOrig) return engine.resolveOriginalStorage(src);
        return engine.resolveAssetPath(src);
    }

    function _toVol(node, defaultPct = 100) {
        var pct = (typeof node.volume != "undefined") ? int(node.volume) : defaultPct;
        if (pct < 0) pct = 0;
        if (pct > 100) pct = 100;
        return pct * 1000;
    }

    function stopBgm() {
        if (bgmBuf !== void && isvalid bgmBuf) {
            try { bgmBuf.stop(); } catch (e) {}
            invalidate bgmBuf;
        }
        bgmBuf = void;
    }

    function stopVoice() {
        if (voiceBuf !== void && isvalid voiceBuf) {
            try { voiceBuf.stop(); } catch (e) {}
            invalidate voiceBuf;
        }
        voiceBuf = void;
    }

    function stopAllSe() {
        for (var i = 0; i < seBufs.count; i++) {
            var b = seBufs[i];
            if (b !== void && isvalid b) {
                try { b.stop(); } catch (e) {}
                invalidate b;
            }
        }
        seBufs = [];
    }

    function handleAudio(engine, node) {
        var action = (typeof node.action == "String") ? node.action : "play";
        if (action == "stop") {
            stopBgm();
            _log("INFO", "BGM stop");
            return "continue";
        }
        var p = _resolvePath(engine, node);
        if (p === void) throw new Exception("Invalid audio src: " + node.src);
        if (!Storages.isExistentStorage(p)) throw new Exception("Audio not found: " + p);

        stopBgm();
        bgmBuf = new WaveSoundBuffer(null);
        bgmBuf.open(p);
        bgmBuf.looping = (typeof node.loop != "undefined") ? (node.loop ? true : false) : true;
        bgmBuf.volume = _toVol(node, 70);
        bgmBuf.play();
        lastBgmInfo = %[
            "src" => p,
            "status" => bgmBuf.status,
            "totalMs" => bgmBuf.totalTime,
            "frequency" => bgmBuf.frequency
        ];
        _log("INFO", "BGM play: " + p + " status=" + bgmBuf.status + " totalMs=" + bgmBuf.totalTime + " freq=" + bgmBuf.frequency);
        return "continue";
    }

    function handleSound(engine, node) {
        var p = _resolvePath(engine, node);
        if (p === void) throw new Exception("Invalid sound src: " + node.src);
        if (!Storages.isExistentStorage(p)) throw new Exception("Sound not found: " + p);

        // Reclaim finished buffers before adding a new one
        for (var i = seBufs.count - 1; i >= 0; i--) {
            var old = seBufs[i];
            if (old === void || !isvalid old || old.status != "play") {
                if (old !== void && isvalid old) invalidate old;
                seBufs.erase(i);
            }
        }
        var buf = new WaveSoundBuffer(null);
        buf.open(p);
        buf.looping = false;
        buf.volume = _toVol(node, 90);
        buf.play();
        seBufs.add(buf);
        lastSeInfo = %[
            "src" => p,
            "status" => buf.status,
            "totalMs" => buf.totalTime,
            "frequency" => buf.frequency
        ];
        _log("INFO", "SE play: " + p + " status=" + buf.status + " totalMs=" + buf.totalTime + " freq=" + buf.frequency);
        return "continue";
    }

    function handleVoice(engine, node) {
        var p = _resolvePath(engine, node);
        if (p === void) throw new Exception("Invalid voice src: " + node.src);
        if (!Storages.isExistentStorage(p)) throw new Exception("Voice not found: " + p);

        stopVoice();
        voiceBuf = new WaveSoundBuffer(null);
        voiceBuf.open(p);
        voiceBuf.looping = false;
        voiceBuf.volume = _toVol(node, 100);
        voiceBuf.play();
        lastVoiceInfo = %[
            "src" => p,
            "status" => voiceBuf.status,
            "totalMs" => voiceBuf.totalTime,
            "frequency" => voiceBuf.frequency
        ];
        _log("INFO", "VOICE play: " + p + " status=" + voiceBuf.status + " totalMs=" + voiceBuf.totalTime + " freq=" + voiceBuf.frequency);
        return "continue";
    }

    function stopAll() {
        stopVoice();
        stopAllSe();
        stopBgm();
    }

    function dispose() {
        stopAll();
    }
}

if (typeof global.SenrenCustomMod == "undefined" || global.SenrenCustomMod === void) {
    global.SenrenCustomMod = %[];
}
global.SenrenCustomMod.OriginalAudioPreviewClass = _SCMOriginalAudioPreview;
if (typeof global.SenrenCustomMod.logInfo == "Object") {
    global.SenrenCustomMod.logInfo("engine/OriginalAudioPreview.tjs loaded.");
}
'''

(OUT_DIR / "OriginalAssetAdapter.tjs").write_text(ADAPTER_TJS, encoding="utf-16")
(OUT_DIR / "OriginalAudioPreview.tjs").write_text(AUDIO_PREVIEW_TJS, encoding="utf-16")
print("Wrote OriginalAssetAdapter.tjs and OriginalAudioPreview.tjs (UTF-16LE BOM)")
