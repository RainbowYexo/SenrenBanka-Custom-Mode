#!/usr/bin/env python3
"""Generate Phase 4-5 SenrenBankaCustomMod/engine/SaveManager.tjs (UTF-16LE BOM)."""
from pathlib import Path

SRC = r"""// SenrenBanka Custom Mode - Phase 4 Step 5 SaveManager
// Independent JSON save system stored strictly under SenrenBankaCustomMod/saves/<storyId>/.
// Never touches official game savedata/, kag.saveBookMark, or steam:///.
// Uses probe-verified Array.save(path) -> UTF-16LE with BOM (lossless Chinese across restarts,
// readable by both KiriKiriZ Array.load() and Python/Web Editor; Array.load() also reads UTF-8 BOM).

function _scmJsonEscapeStr(s) {
    var out = "\"";
    var len = s.length;
    for (var i = 0; i < len; i++) {
        var ch = s.charAt(i);
        var code = #ch;
        if (ch == "\"") out += "\\\"";
        else if (ch == "\\") out += "\\\\";
        else if (code == 8) out += "\\b";
        else if (code == 12) out += "\\f";
        else if (code == 10) out += "\\n";
        else if (code == 13) out += "\\r";
        else if (code == 9) out += "\\t";
        else if (code < 32) {
            out += "\\u" + "%04x".sprintf(code);
        } else {
            out += ch;
        }
    }
    return out + "\"";
}

function _SCMJsonStringify(val, depth = 0) {
    if (depth > 32) return "null";
    var t = typeof val;
    if (t == "void" || val === void || val === null) return "null";
    if (t == "Integer") return "" + val;
    if (t == "Real") {
        var s = "" + val;
        if (s == "NaN" || s == "Infinity" || s == "-Infinity") return "0";
        return s;
    }
    if (t == "String") return _scmJsonEscapeStr(val);
    if (t == "Object") {
        if (val instanceof "Array") {
            var partsA = [];
            for (var i = 0; i < val.count; i++) {
                partsA.add(_SCMJsonStringify(val[i], depth + 1));
            }
            return "[" + partsA.join(",") + "]";
        }
        if (val instanceof "Dictionary") {
            var arr = [];
            arr.assign(val);
            var partsD = [];
            for (var j = 0; j < arr.count; j += 2) {
                var k = "" + arr[j];
                partsD.add(_scmJsonEscapeStr(k) + ":" + _SCMJsonStringify(arr[j + 1], depth + 1));
            }
            return "{" + partsD.join(",") + "}";
        }
    }
    return "null";
}

global._SCMJsonStringify = _SCMJsonStringify;

class _SCMSaveManager {
    var schemaVersion = 1;
    var normalSlotCount = 12;
    var savesRoot = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/saves/";
    var logger = void;

    // Attached runtime modules
    var engine = void;
    var adapter = void;
    var sceneMgr = void;
    var charMgr = void;
    var audioMgr = void;
    var dlgMgr = void;
    var choiceMgr = void;
    var waitMgr = void;
    var uiRenderer = void;

    // Thumbnail settings
    var thumbWidth = 320;
    var thumbHeight = 180;
    var thumbExcludeIds = [ "__save_panel__", "__save_confirm__", "__orig_backlog__", "__orig_toast__" ];
    var enableThumbnails = true;

    // Diagnostics / fault-injection hooks
    var lastError = "";
    var lastErrorCode = "";   // "" | "not_found" | "corrupt" | "incompatible_version" | "story_mismatch" | "invalid_cursor" | "write_failed" | "no_story"
    var simulateWriteFailure = false;
    var saveCount = 0;
    var loadCount = 0;

    function _SCMSaveManager(logObj = void, customSavesRoot = "") {
        logger = logObj;
        if (typeof customSavesRoot == "String" && customSavesRoot != "") {
            savesRoot = _normDir(customSavesRoot);
        } else if (typeof global.SenrenCustomMod != "undefined" &&
                   global.SenrenCustomMod !== void &&
                   typeof global.SenrenCustomMod.root == "String" &&
                   global.SenrenCustomMod.root != "") {
            savesRoot = _normDir(global.SenrenCustomMod.root + "saves/");
        }
    }

    function attach(deps) {
        if (typeof deps != "Object" || deps === void) return;
        if (typeof deps.engine != "undefined") engine = deps.engine;
        if (typeof deps.adapter != "undefined") adapter = deps.adapter;
        if (typeof deps.sceneMgr != "undefined") sceneMgr = deps.sceneMgr;
        if (typeof deps.charMgr != "undefined") charMgr = deps.charMgr;
        if (typeof deps.audioMgr != "undefined") audioMgr = deps.audioMgr;
        if (typeof deps.dlgMgr != "undefined") dlgMgr = deps.dlgMgr;
        if (typeof deps.choiceMgr != "undefined") choiceMgr = deps.choiceMgr;
        if (typeof deps.waitMgr != "undefined") waitMgr = deps.waitMgr;
        if (typeof deps.uiRenderer != "undefined") uiRenderer = deps.uiRenderer;
    }

    function _log(level, msg) {
        if (logger !== void && typeof logger.log == "Object") {
            logger.log(level, "[SaveManager] " + msg);
        } else if (typeof global.SenrenCustomMod != "undefined" &&
                   global.SenrenCustomMod !== void &&
                   typeof global.SenrenCustomMod.log == "Object") {
            global.SenrenCustomMod.log(level, "[SaveManager] " + msg);
        }
    }

    function _normDir(p) {
        var out = "";
        for (var i = 0; i < p.length; i++) {
            var ch = p.charAt(i);
            out += (ch == "\\") ? "/" : ch;
        }
        if (out != "" && out.charAt(out.length - 1) != "/") out += "/";
        return out;
    }

    function _sanitizeId(id) {
        var s = "" + id;
        var out = "";
        for (var i = 0; i < s.length; i++) {
            var ch = s.charAt(i);
            if ((ch >= "a" && ch <= "z") || (ch >= "A" && ch <= "Z") ||
                (ch >= "0" && ch <= "9") || ch == "_" || ch == "-") {
                out += ch;
            } else {
                out += "_";
            }
        }
        return (out != "") ? out : "default";
    }

    function _nowString() {
        var d = new Date();
        return "%04d-%02d-%02d %02d:%02d:%02d".sprintf(
            d.getYear(), d.getMonth() + 1, d.getDate(),
            d.getHours(), d.getMinutes(), d.getSeconds()
        );
    }

    function _setError(code, msg) {
        lastErrorCode = code;
        lastError = msg;
        _log("ERROR", "[" + code + "] " + msg);
    }

    function _clearError() {
        lastErrorCode = "";
        lastError = "";
    }

    function _getStoryId(storyIdOverride = "") {
        if (typeof storyIdOverride == "String" && storyIdOverride != "") return _sanitizeId(storyIdOverride);
        if (engine !== void && typeof engine.storyId == "String" && engine.storyId != "") return _sanitizeId(engine.storyId);
        return "";
    }

    function getStorySaveDir(storyIdOverride = "") {
        var sid = _getStoryId(storyIdOverride);
        if (sid == "") return "";
        return savesRoot + sid + "/";
    }

    function getSlotPath(slotId, storyIdOverride = "") {
        var dir = getStorySaveDir(storyIdOverride);
        if (dir == "") return "";
        return dir + _sanitizeId(slotId) + ".json";
    }

    function getThumbPath(slotId, storyIdOverride = "") {
        var dir = getStorySaveDir(storyIdOverride);
        if (dir == "") return "";
        return dir + "thumbnails/" + _sanitizeId(slotId) + ".bmp";
    }

    function getNormalSlotId(index1Based) {
        var n = int(index1Based);
        if (n < 1) n = 1;
        if (n > normalSlotCount) n = normalSlotCount;
        return "slot_%02d".sprintf(n);
    }

    function _buildCaption(captionOverride = "") {
        if (typeof captionOverride == "String" && captionOverride != "") return captionOverride;
        if (engine !== void && engine.pendingChoice !== void) {
            var p = engine.pendingChoice.prompt;
            if (typeof p == "String" && p != "") return "【选项】" + p;
            return "【分支选择】";
        }
        if (dlgMgr !== void && dlgMgr.active) {
            var txt = dlgMgr.fullText;
            if (typeof txt != "String") txt = "";
            if (!dlgMgr.isNarration && typeof dlgMgr.currentSpeaker == "String" && dlgMgr.currentSpeaker != "") {
                return dlgMgr.currentSpeaker + "：" + txt;
            }
            return txt;
        }
        if (engine !== void && engine.storyTitle != "") return engine.storyTitle;
        return "";
    }

    function _parseJsonFile(path) {
        if (!Storages.isExistentStorage(path)) return void;
        var lines = [];
        lines.load(path);
        var raw = lines.join("\n");
        if (raw.length == 0) throw new Exception("Empty save file");
        if (typeof global._SCMJsonParser == "undefined") {
            throw new Exception("_SCMJsonParser is not loaded");
        }
        var parser = new global._SCMJsonParser(raw);
        return parser.parseVal();
    }

    function _validateSaveData(data, expectedStoryId = "") {
        if (typeof data != "Object" || data === void || !(data instanceof "Dictionary")) {
            return %[ "ok" => false, "code" => "corrupt", "msg" => "存档根对象无效" ];
        }
        if (typeof data.saveSchemaVersion == "undefined") {
            return %[ "ok" => false, "code" => "corrupt", "msg" => "缺少 saveSchemaVersion 字段" ];
        }
        var ver = int(data.saveSchemaVersion);
        if (ver != schemaVersion) {
            return %[ "ok" => false, "code" => "incompatible_version", "msg" => "存档版本不兼容 (got=" + ver + ", expected=" + schemaVersion + ")" ];
        }
        if (typeof data.slotId != "String" || data.slotId == "") {
            return %[ "ok" => false, "code" => "corrupt", "msg" => "缺少 slotId" ];
        }
        if (typeof data.storyId != "String" || data.storyId == "") {
            return %[ "ok" => false, "code" => "corrupt", "msg" => "缺少 storyId" ];
        }
        if (expectedStoryId != "" && _sanitizeId(data.storyId) != _sanitizeId(expectedStoryId)) {
            return %[ "ok" => false, "code" => "story_mismatch", "msg" => "剧情 ID 不匹配 (" + data.storyId + " != " + expectedStoryId + ")" ];
        }
        if (typeof data.engine != "Object" || data.engine === void || !(data.engine instanceof "Dictionary")) {
            return %[ "ok" => false, "code" => "corrupt", "msg" => "缺少 engine 状态数据" ];
        }
        if (typeof data.engine.cursor == "undefined") {
            return %[ "ok" => false, "code" => "invalid_cursor", "msg" => "缺少 engine.cursor" ];
        }
        var cur = int(data.engine.cursor);
        if (cur < 0) {
            return %[ "ok" => false, "code" => "invalid_cursor", "msg" => "非法游标位置: " + cur ];
        }
        return %[ "ok" => true, "code" => "", "msg" => "" ];
    }

    function _safeDelete(path) {
        try {
            if (typeof Storages.deleteFile == "Object" && Storages.isExistentStorage(path)) {
                Storages.deleteFile(path);
            }
        } catch (e) {}
    }

    function saveSlot(slotId, captionOverride = "") {
        _clearError();
        if (engine === void || engine.storyData === void || engine.storyId == "") {
            _setError("no_story", "当前没有已加载的剧情，无法保存");
            return false;
        }
        var cleanSlot = _sanitizeId(slotId);
        var sid = _sanitizeId(engine.storyId);
        var slotPath = getSlotPath(cleanSlot, sid);
        var tmpPath = slotPath + ".tmp";
        var thumbFullPath = getThumbPath(cleanSlot, sid);
        var relThumbPath = "";

        // 1. Capture thumbnail safely (failure must NOT abort save)
        if (enableThumbnails && adapter !== void && typeof adapter.captureStageThumbnailBmp == "Object") {
            try {
                // Ensure thumbnails directory exists using a harmless save check or direct saveLayerImage
                var thOk = adapter.captureStageThumbnailBmp(thumbFullPath, thumbWidth, thumbHeight, thumbExcludeIds);
                if (thOk && Storages.isExistentStorage(thumbFullPath)) {
                    relThumbPath = "thumbnails/" + cleanSlot + ".bmp";
                }
            } catch (et) {
                _log("WARN", "Thumbnail capture skipped for " + cleanSlot + ": " + et.message);
                relThumbPath = "";
            }
        }

        // 2. Collect full snapshot across all subsystems
        var engSnap = engine.exportState();
        var scnSnap = (sceneMgr !== void && typeof sceneMgr.exportState == "Object") ? sceneMgr.exportState() : %[];
        var chrSnap = (charMgr !== void && typeof charMgr.exportState == "Object") ? charMgr.exportState() : [];
        var audSnap = (audioMgr !== void && typeof audioMgr.exportState == "Object") ? audioMgr.exportState() : %[];
        var dlgSnap = (dlgMgr !== void && typeof dlgMgr.exportState == "Object") ? dlgMgr.exportState() : %[];
        var hisSnap = (dlgMgr !== void && typeof dlgMgr.exportHistory == "Object") ? dlgMgr.exportHistory() : [];

        var payload = %[
            "saveSchemaVersion" => schemaVersion,
            "slotId" => cleanSlot,
            "storyId" => engine.storyId,
            "storyTitle" => engine.storyTitle,
            "savedAt" => _nowString(),
            "caption" => _buildCaption(captionOverride),
            "thumbnailPath" => relThumbPath,
            "engine" => engSnap,
            "scene" => scnSnap,
            "characters" => chrSnap,
            "audio" => audSnap,
            "dialogue" => dlgSnap,
            "history" => hisSnap
        ];

        // 3. Atomic-style write: serialize -> write .tmp -> verify .tmp -> replace real slot -> verify real slot -> cleanup .tmp
        try {
            var jsonStr = _SCMJsonStringify(payload);
            [ jsonStr ].save(tmpPath);

            if (simulateWriteFailure) {
                simulateWriteFailure = false;
                throw new Exception("Simulated interrupted write after .tmp stage");
            }

            // Read back & validate temporary file BEFORE replacing official slot
            var tmpData = _parseJsonFile(tmpPath);
            var tmpChk = _validateSaveData(tmpData, sid);
            if (!tmpChk.ok) {
                throw new Exception("Temp verification failed: " + tmpChk.msg);
            }

            // Replace slot file safely
            var replaced = false;
            if (typeof Storages.copyFile == "Object") {
                try {
                    Storages.copyFile(tmpPath, slotPath, false);
                    replaced = true;
                } catch (ec) {
                    _log("WARN", "copyFile fallback to direct save: " + ec.message);
                }
            }
            if (!replaced) {
                [ jsonStr ].save(slotPath);
            }

            // Verify final slot file integrity
            var finalData = _parseJsonFile(slotPath);
            var finalChk = _validateSaveData(finalData, sid);
            if (!finalChk.ok) {
                throw new Exception("Final slot verification failed: " + finalChk.msg);
            }

            _safeDelete(tmpPath);
            saveCount++;
            _log("INFO", "Saved slot '" + cleanSlot + "' (story=" + sid + " cursor=" + engSnap.cursor + " history=" + hisSnap.count + " thumb=" + (relThumbPath != "" ? "1" : "0") + ")");
            return true;
        } catch (e) {
            _safeDelete(tmpPath);
            _setError("write_failed", "保存失败 (" + cleanSlot + "): " + e.message);
            return false;
        }
    }

    function loadSlot(slotId) {
        _clearError();
        if (engine === void || engine.storyData === void || engine.storyId == "") {
            _setError("no_story", "当前没有已加载的剧情，无法读取存档");
            return false;
        }
        var cleanSlot = _sanitizeId(slotId);
        var sid = _sanitizeId(engine.storyId);
        var slotPath = getSlotPath(cleanSlot, sid);

        if (!Storages.isExistentStorage(slotPath)) {
            _setError("not_found", "存档槽为空: " + cleanSlot);
            return false;
        }

        // Phase A: Parse & validate EVERYTHING before mutating live state!
        var data = void;
        try {
            data = _parseJsonFile(slotPath);
        } catch (ep) {
            _setError("corrupt", "存档文件已损坏 (" + cleanSlot + "): " + ep.message);
            return false;
        }

        var chk = _validateSaveData(data, sid);
        if (!chk.ok) {
            _setError(chk.code, chk.msg);
            return false;
        }

        var targetCursor = int(data.engine.cursor);
        if (engine.script.count > 0 && (targetCursor < 0 || targetCursor >= engine.script.count)) {
            _setError("invalid_cursor", "存档游标超出当前剧本范围: " + targetCursor);
            return false;
        }

        // Phase B: Commit cleanly to live subsystems (validation already passed!)
        if (uiRenderer !== void) {
            if (typeof uiRenderer.closeSavePanel == "Object" && uiRenderer.savePanelOpen) uiRenderer.closeSavePanel();
            if (typeof uiRenderer.closeBacklog == "Object" && uiRenderer.backlogOpen) uiRenderer.closeBacklog();
        }
        if (choiceMgr !== void && choiceMgr.isActive) {
            choiceMgr.close();
        }
        if (waitMgr !== void) {
            waitMgr.cancelAll("load_slot");
        }

        // Restore visual layers, characters, audio, dialogue/history, and finally engine cursor/vars/choice
        if (sceneMgr !== void && typeof sceneMgr.restoreState == "Object") {
            sceneMgr.restoreState(data.scene, engine);
        }
        if (charMgr !== void && typeof charMgr.restoreState == "Object") {
            charMgr.restoreState(data.characters, engine);
        }
        if (audioMgr !== void && typeof audioMgr.restoreState == "Object") {
            audioMgr.restoreState(data.audio, engine);
        }
        if (dlgMgr !== void && typeof dlgMgr.restoreState == "Object") {
            dlgMgr.restoreState(data.dialogue, engine, data.history);
        }
        if (!engine.importState(data.engine)) {
            _setError("invalid_cursor", "StoryEngine.importState failed");
            return false;
        }
        engine.restoreWaitNodeIfNeeded();

        loadCount++;
        _log("INFO", "Loaded slot '" + cleanSlot + "' (story=" + sid + " cursor=" + engine.cursor + " state=" + engine.state + " history=" + (dlgMgr !== void ? dlgMgr.history.count : -1) + ")");
        return true;
    }

    function quickSave() {
        return saveSlot("quick", "");
    }

    function quickLoad() {
        return loadSlot("quick");
    }

    function autoSave(reason = "") {
        var cap = "";
        if (typeof reason == "String" && reason != "") {
            var base = _buildCaption("");
            cap = base != "" ? base : ("[自动存档] " + reason);
        }
        return saveSlot("auto", cap);
    }

    function getSlotMeta(slotId, storyIdOverride = "") {
        var cleanSlot = _sanitizeId(slotId);
        var sid = _getStoryId(storyIdOverride);
        var slotPath = getSlotPath(cleanSlot, sid);
        var empty = %[
            "slotId" => cleanSlot,
            "exists" => false,
            "status" => "empty",     // empty | ok | corrupt | incompatible_version | story_mismatch | invalid_cursor
            "storyId" => sid,
            "storyTitle" => "",
            "savedAt" => "",
            "caption" => "",
            "thumbnailPath" => "",
            "thumbFullPath" => "",
            "cursor" => -1,
            "error" => ""
        ];
        if (slotPath == "" || !Storages.isExistentStorage(slotPath)) return empty;

        var data = void;
        try {
            data = _parseJsonFile(slotPath);
        } catch (ep) {
            empty.exists = true;
            empty.status = "corrupt";
            empty.error = ep.message;
            return empty;
        }

        var chk = _validateSaveData(data, sid);
        if (!chk.ok) {
            empty.exists = true;
            empty.status = chk.code;
            empty.error = chk.msg;
            if (typeof data == "Object" && data !== void && (data instanceof "Dictionary")) {
                if (typeof data.storyTitle == "String") empty.storyTitle = data.storyTitle;
                if (typeof data.savedAt == "String") empty.savedAt = data.savedAt;
            }
            return empty;
        }

        var relTh = (typeof data.thumbnailPath == "String") ? data.thumbnailPath : "";
        var fullTh = (relTh != "") ? (getStorySaveDir(sid) + relTh) : "";
        if (fullTh != "" && !Storages.isExistentStorage(fullTh)) fullTh = "";

        return %[
            "slotId" => cleanSlot,
            "exists" => true,
            "status" => "ok",
            "storyId" => data.storyId,
            "storyTitle" => (typeof data.storyTitle == "String" ? data.storyTitle : data.storyId),
            "savedAt" => (typeof data.savedAt == "String" ? data.savedAt : ""),
            "caption" => (typeof data.caption == "String" ? data.caption : ""),
            "thumbnailPath" => relTh,
            "thumbFullPath" => fullTh,
            "cursor" => int(data.engine.cursor),
            "error" => ""
        ];
    }

    function listSlots(storyIdOverride = "") {
        var sid = _getStoryId(storyIdOverride);
        var out = [];
        for (var i = 1; i <= normalSlotCount; i++) {
            out.add(getSlotMeta(getNormalSlotId(i), sid));
        }
        return out;
    }

    function listAllSlots(storyIdOverride = "") {
        var sid = _getStoryId(storyIdOverride);
        return %[
            "quick" => getSlotMeta("quick", sid),
            "auto" => getSlotMeta("auto", sid),
            "normal" => listSlots(sid)
        ];
    }

    function deleteSlot(slotId, storyIdOverride = "") {
        var cleanSlot = _sanitizeId(slotId);
        var sid = _getStoryId(storyIdOverride);
        var slotPath = getSlotPath(cleanSlot, sid);
        var thumbPath = getThumbPath(cleanSlot, sid);
        var existed = (slotPath != "" && Storages.isExistentStorage(slotPath));
        if (slotPath != "") _safeDelete(slotPath);
        if (thumbPath != "") _safeDelete(thumbPath);
        return existed;
    }

    function getStats() {
        return %[
            "saveCount" => saveCount,
            "loadCount" => loadCount,
            "lastErrorCode" => lastErrorCode,
            "lastError" => lastError
        ];
    }

    function dispose() {
        engine = void;
        adapter = void;
        sceneMgr = void;
        charMgr = void;
        audioMgr = void;
        dlgMgr = void;
        choiceMgr = void;
        waitMgr = void;
        uiRenderer = void;
    }
}

if (typeof global.SenrenCustomMod == "undefined" || global.SenrenCustomMod === void) {
    global.SenrenCustomMod = %[];
}
global.SenrenCustomMod.SaveManagerClass = _SCMSaveManager;
if (typeof global.SenrenCustomMod.logInfo == "Object") {
    global.SenrenCustomMod.logInfo("engine/SaveManager.tjs loaded.");
}
"""

out = Path(r"D:\Projects\Senrenbanka\SenrenBankaCustomMod\engine\SaveManager.tjs")
out.write_bytes(b"\xff\xfe" + SRC.replace("\n", "\r\n").encode("utf-16-le"))
print(f"Wrote {out} ({out.stat().st_size} bytes, UTF-16LE BOM)")
