#!/usr/bin/env python3
"""Generate Phase 4 Step 1 deliverables:
- stories/manifest.json (UTF-8 BOM)
- stories/demo/story.json (UTF-8 BOM)
- engine/CommandRegistry.tjs (UTF-16LE BOM)
- engine/StoryEngine.tjs (UTF-16LE BOM)
- diagnostics/test_story_engine.tjs (UTF-16LE BOM)
- diagnostics/bad_story.json (UTF-8 BOM, for negative test)
"""
import json
from pathlib import Path

MOD_ROOT = Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod")


def write_json_bom(rel: str, data: dict):
    p = MOD_ROOT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    p.write_bytes(b"\xef\xbb\xbf" + raw.encode("utf-8"))
    print(f"Wrote JSON (UTF-8 BOM): {p} ({p.stat().st_size} bytes)")


def write_tjs_bom(rel: str, text: str):
    p = MOD_ROOT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"\xff\xfe" + text.lstrip("\r\n").encode("utf-16le"))
    print(f"Wrote TJS (UTF-16LE BOM): {p} ({p.stat().st_size} bytes)")


MANIFEST = {
    "schemaVersion": 1,
    "stories": [
        {
            "id": "demo",
            "title": "夕照神社的约定",
            "author": "SenrenBanka Custom Mode",
            "version": "1.0.0",
            "format": "json",
            "entry": "demo/story.json",
            "baseDir": "demo/",
            "cover": "assets/bg_shrine_dusk.png",
            "description": "阶段4里程碑示范剧情：含多角色立绘、表情切换、BGM/SE、变量条件与双分支结局。",
            "enabled": True,
        }
    ],
}

DEMO_STORY = {
    "schemaVersion": 1,
    "id": "demo",
    "title": "夕照神社的约定",
    "author": "SenrenBanka Custom Mode",
    "version": "1.0.0",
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
                    "normal": "assets/akane_normal.png",
                    "smile": "assets/akane_smile.png",
                    "surprised": "assets/akane_surprised.png",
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
                    "normal": "assets/shiori_normal.png",
                    "smile": "assets/shiori_smile.png",
                    "shy": "assets/shiori_shy.png",
                }
            },
        },
    },
    "script": [
        # 场景一：进入自定义剧情
        {"type": "label", "name": "start"},
        {"id": "s1_narrate", "type": "narrate", "text": "傍晚的风吹过石阶，自定义剧情示范就此开始。"},
        # 场景二：显示背景图
        {"id": "s2_bg", "type": "background", "src": "assets/bg_shrine_dusk.png", "mode": "crossfade", "duration": 600, "isCg": False},
        {"id": "s2_trans", "type": "transition", "effect": "fade", "color": "0x000000", "duration": 400},
        # 场景六（提前开启氛围音频，后文也会播放 SE）：播放 BGM 与 SE
        {"id": "s6_bgm", "type": "audio", "action": "play", "src": "assets/bgm_dusk.ogg", "loop": True, "volume": 65000, "fadeMs": 600},
        {"id": "s6_se_bell", "type": "sound", "src": "assets/se_bell.wav", "volume": 85000, "channel": 0},
        # 场景三：显示两个不同角色的立绘
        {"id": "s3_show_akane", "type": "character", "action": "show", "charId": "akane", "dress": "default", "expression": "normal", "pos": "left", "scale": 1.0, "opacity": 255, "z": 20, "anim": "fadeIn", "duration": 350},
        {"id": "s3_show_shiori", "type": "character", "action": "show", "charId": "shiori", "dress": "default", "expression": "normal", "pos": "right", "scale": 1.0, "opacity": 255, "z": 22, "anim": "fadeIn", "duration": 350},
        # 场景四：显示角色姓名与对话
        {"id": "s4_akane_say", "type": "say", "charId": "akane", "speaker": "茜", "text": "你终于来啦！我刚才一直在鸟居旁边等你呢。"},
        {"id": "s4_shiori_say", "type": "say", "charId": "shiori", "speaker": "栞", "text": "茶室里的热茶也已经沏好了，刚好趁现在还是温的。"},
        # 场景五：切换角色表情
        {"id": "s5_akane_smile", "type": "expression", "charId": "akane", "dress": "default", "expression": "smile", "duration": 200},
        {"id": "s5_shiori_shy", "type": "expression", "charId": "shiori", "dress": "default", "expression": "shy", "duration": 200},
        {"id": "s5_akane_say2", "type": "say", "charId": "akane", "speaker": "茜", "text": "今天的晚霞这么好看，我们一起再逛一会儿怎么样？"},
        {"id": "s5_wait", "type": "wait", "ms": 300, "skippable": True},
        # 场景七：出现两个分支选项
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
        # 场景八：根据变量判断进入不同分支剧情
        {"type": "label", "name": "route_dispatch"},
        {
            "id": "s8_if",
            "type": "if",
            "scope": "local",
            "var": "route",
            "op": "==",
            "value": "tea",
            "thenTarget": "branch_tea",
            "elseTarget": "branch_shrine",
        },
        # 分支 A：茶会结局
        {"type": "label", "name": "branch_tea"},
        {"id": "tea_hide_akane", "type": "character", "action": "hide", "charId": "akane", "duration": 250},
        {"id": "tea_expr", "type": "expression", "charId": "shiori", "dress": "default", "expression": "smile", "duration": 200},
        {"id": "tea_se", "type": "sound", "src": "assets/se_cup.wav", "volume": 80000, "channel": 1},
        {"id": "tea_say", "type": "say", "charId": "shiori", "speaker": "栞", "text": "慢慢喝吧，不用着急。能和你一起坐下来聊聊天真好。"},
        {"id": "tea_narrate", "type": "narrate", "text": "茶香在温暖的灯光下渐渐弥漫，这是一个安静而惬意的傍晚。"},
        {"id": "tea_bgm_stop", "type": "audio", "action": "fade", "volume": 0, "fadeMs": 500},
        {"id": "tea_end", "type": "end", "endingId": "ending_tea", "title": "茶香结局"},
        # 分支 B：神社结局
        {"type": "label", "name": "branch_shrine"},
        {"id": "shrine_hide_shiori", "type": "character", "action": "hide", "charId": "shiori", "duration": 250},
        {"id": "shrine_expr", "type": "expression", "charId": "akane", "dress": "default", "expression": "surprised", "duration": 200},
        {"id": "shrine_say", "type": "say", "charId": "akane", "speaker": "茜", "text": "哇，快看那边的云！像不像一朵巨大的金色樱花？"},
        {"id": "shrine_narrate", "type": "narrate", "text": "夕阳缓缓沉入远山，风铃声陪伴着两人走完了石阶。"},
        {"id": "shrine_bgm_stop", "type": "audio", "action": "fade", "volume": 0, "fadeMs": 500},
        # 场景九：正常退出并返回原版
        {"id": "shrine_end", "type": "end", "endingId": "ending_shrine", "title": "晚霞结局"},
    ],
}

COMMAND_REGISTRY_TJS = r'''
// SenrenBanka Custom Mode - Phase 4 CommandRegistry
// Registers and safely dispatches story JSON commands with full exception isolation.
// Handler return contract:
//   "continue"   - synchronous step finished, advance cursor++
//   "wait"       - asynchronous/interactive wait; engine enters "waiting"
//   "jumped"     - handler already modified engine.cursor
//   "ended"      - story finished cleanly
//   "error_skip" - error caught and logged; advance cursor++ safely

class _SCMCommandRegistry {
    var handlers = void;
    var metadata = void;
    var logger = void;

    function _SCMCommandRegistry(logObj = void) {
        handlers = %[];
        metadata = %[];
        logger = logObj;
    }

    function _log(level, msg) {
        if (logger !== void && typeof logger.log == "Object") {
            logger.log(level, "[CommandRegistry] " + msg);
        } else if (typeof global.SenrenCustomMod != "undefined" &&
                   global.SenrenCustomMod !== void &&
                   typeof global.SenrenCustomMod.log == "Object") {
            global.SenrenCustomMod.log(level, "[CommandRegistry] " + msg);
        }
    }

    function register(cmdType, handlerFn, meta = void) {
        if (typeof cmdType != "String" || cmdType == "") {
            _log("WARN", "Ignored register() with invalid cmdType");
            return false;
        }
        if (typeof handlerFn != "Object") {
            _log("WARN", "Ignored register('" + cmdType + "'): handler is not callable");
            return false;
        }
        handlers[cmdType] = handlerFn;
        if (meta !== void) metadata[cmdType] = meta;
        return true;
    }

    function unregister(cmdType) {
        if (has(cmdType)) {
            delete handlers[cmdType];
            if (typeof metadata[cmdType] != "undefined") delete metadata[cmdType];
            return true;
        }
        return false;
    }

    function has(cmdType) {
        return (typeof handlers[cmdType] == "Object" && handlers[cmdType] !== void);
    }

    function getMeta(cmdType) {
        if (typeof metadata[cmdType] != "undefined") return metadata[cmdType];
        return void;
    }

    function list() {
        var arr = [];
        arr.assign(handlers);
        var keys = [];
        for (var i = 0; i < arr.count; i += 2) {
            keys.add(arr[i]);
        }
        keys.sort();
        return keys;
    }

    function dispatch(cmdType, engine, node) {
        var sid = (engine !== void && engine.storyId !== void) ? engine.storyId : "<none>";
        var cur = (engine !== void) ? engine.cursor : -1;
        var nid = (node !== void && typeof node.id != "undefined") ? node.id : "";
        var ctx = "story=" + sid + " cursor=" + cur + (nid != "" ? (" id=" + nid) : "") + " type=" + cmdType;

        if (!has(cmdType)) {
            _log("ERROR", "Unknown command (" + ctx + ")");
            if (engine !== void) engine.recordError("Unknown command: " + cmdType);
            return "error_skip";
        }

        try {
            var fn = handlers[cmdType];
            var res = fn(engine, node);
            if (res === void || res == "") return "continue";
            if (res == "continue" || res == "wait" || res == "jumped" || res == "ended" || res == "error_skip") {
                return res;
            }
            _log("WARN", "Unexpected return '" + res + "' (" + ctx + "), treating as 'continue'");
            return "continue";
        } catch (e) {
            _log("ERROR", "Exception in handler (" + ctx + "): " + e.message);
            if (engine !== void) engine.recordError("Handler exception (" + cmdType + "): " + e.message);
            return "error_skip";
        }
    }
}

if (typeof global.SenrenCustomMod == "undefined" || global.SenrenCustomMod === void) {
    global.SenrenCustomMod = %[];
}
global.SenrenCustomMod.CommandRegistryClass = _SCMCommandRegistry;
if (typeof global.SenrenCustomMod.logInfo == "Object") {
    global.SenrenCustomMod.logInfo("engine/CommandRegistry.tjs loaded.");
}
'''

STORY_ENGINE_TJS = r'''
// SenrenBanka Custom Mode - Phase 4 StoryEngine (Step 1 Core)
// Handles manifest/story JSON loading (UTF-8 BOM / UTF-16LE BOM), validation,
// label indexing, variables, branching, pause/resume/stop, loop protection,
// relative asset resolution, and state snapshot contract for SaveManager.

class _SCMStoryEngine {
    // Lifecycle states: "idle" | "loaded" | "running" | "waiting" | "paused" | "ended" | "error"
    var state = "idle";
    var registry = void;
    var logger = void;

    // Story metadata & content
    var storiesRoot = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/stories/";
    var storyBaseDir = "";
    var storyData = void;
    var storyId = "";
    var storyTitle = "";
    var script = [];
    var labelIndex = void;
    var characters = void;

    // Runtime state
    var cursor = 0;
    var localVars = void;
    var globalVars = void;
    var pendingChoice = void;   // %[ prompt, options: [ ...filtered ] ]
    var endingInfo = void;      // %[ endingId, title ]
    var errorHistory = [];
    var lastWaitNode = void;
    var pausedFromState = "running";
    var inBurst = false;
    var maxSyncStepsPerBurst = 200;

    // Optional UI/module event callbacks
    var onChoicePrompt = void;  // function(engine, promptText, visibleOptions)
    var onStoryEnd = void;      // function(engine, endingInfo)
    var onStateChange = void;   // function(engine, oldState, newState)
    var onError = void;         // function(engine, message)

    function _SCMStoryEngine(reg = void, logObj = void, sharedGlobals = void) {
        logger = logObj;
        registry = (reg !== void) ? reg : new global.SenrenCustomMod.CommandRegistryClass(logObj);
        labelIndex = %[];
        characters = %[];
        localVars = %[];
        globalVars = (sharedGlobals !== void) ? sharedGlobals : %[];
        registerBuiltinCommands();
    }

    function _log(level, msg) {
        if (logger !== void && typeof logger.log == "Object") {
            logger.log(level, "[StoryEngine] " + msg);
        } else if (typeof global.SenrenCustomMod != "undefined" &&
                   global.SenrenCustomMod !== void &&
                   typeof global.SenrenCustomMod.log == "Object") {
            global.SenrenCustomMod.log(level, "[StoryEngine] " + msg);
        }
    }

    function _setState(newState) {
        if (state == newState) return;
        var old = state;
        state = newState;
        if (typeof onStateChange == "Object" && onStateChange !== void) {
            try { onStateChange(this, old, newState); } catch (e) {}
        }
    }

    function recordError(msg) {
        errorHistory.add(msg);
        if (errorHistory.count > 200) errorHistory.erase(0);
        if (typeof onError == "Object" && onError !== void) {
            try { onError(this, msg); } catch (e) {}
        }
    }

    function parseJsonFile(path) {
        if (!Storages.isExistentStorage(path)) {
            throw new Exception("JSON file not found: " + path);
        }
        var lines = [];
        lines.load(path);
        var raw = lines.join("\n");
        if (typeof global._SCMJsonParser != "undefined") {
            var parser = new global._SCMJsonParser(raw);
            return parser.parseVal();
        }
        throw new Exception("_SCMJsonParser is not loaded (load bootstrap/loader.tjs first)");
    }

    function loadManifest(manifestPath = void) {
        var target = (manifestPath !== void && manifestPath != "") ? manifestPath : (storiesRoot + "manifest.json");
        try {
            var data = parseJsonFile(target);
            if (typeof data != "Object" || data === void || typeof data.stories == "undefined") {
                throw new Exception("manifest.json missing 'stories' array");
            }
            _log("INFO", "Loaded manifest: " + target + " (" + data.stories.count + " stories)");
            return data;
        } catch (e) {
            _log("ERROR", "loadManifest failed: " + e.message);
            recordError("loadManifest failed: " + e.message);
            return void;
        }
    }

    function loadStoryFromFile(storyJsonPath, baseDir = void) {
        try {
            var data = parseJsonFile(storyJsonPath);
            var resolvedBase = baseDir;
            if (resolvedBase === void || resolvedBase == "") {
                resolvedBase = Storages.extractStoragePath(storyJsonPath);
            }
            return loadStoryFromData(data, resolvedBase);
        } catch (e) {
            _log("ERROR", "loadStoryFromFile failed (" + storyJsonPath + "): " + e.message);
            recordError("loadStoryFromFile failed: " + e.message);
            _setState("error");
            return false;
        }
    }

    function loadStoryFromData(data, baseDir = "") {
        if (typeof data != "Object" || data === void) {
            recordError("Story data is not an object");
            _setState("error");
            return false;
        }
        if (typeof data.id != "String" || data.id == "") {
            recordError("Story JSON missing valid 'id'");
            _setState("error");
            return false;
        }
        if (typeof data.script != "Object" || data.script === void || typeof data.script.count == "undefined") {
            recordError("Story JSON missing valid 'script' array");
            _setState("error");
            return false;
        }

        // Normalize base directory with trailing slash
        var bd = baseDir;
        if (bd != "") {
            bd = _normSlash(bd);
            if (bd.charAt(bd.length - 1) != "/") bd += "/";
        }

        storyData = data;
        storyBaseDir = bd;
        storyId = data.id;
        storyTitle = (typeof data.title == "String") ? data.title : data.id;
        script = data.script;
        labelIndex = %[];
        characters = %[];
        localVars = %[];
        errorHistory = [];
        pendingChoice = void;
        endingInfo = void;
        lastWaitNode = void;
        cursor = 0;

        // Copy initial local variables (shallow clone)
        if (typeof data.variables == "Object" && data.variables !== void) {
            var vtmp = [];
            vtmp.assign(data.variables);
            for (var i = 0; i < vtmp.count; i += 2) {
                localVars[vtmp[i]] = vtmp[i + 1];
            }
        }

        // Copy character metadata definitions
        if (typeof data.characters == "Object" && data.characters !== void) {
            var ctmp = [];
            ctmp.assign(data.characters);
            for (var i = 0; i < ctmp.count; i += 2) {
                characters[ctmp[i]] = ctmp[i + 1];
            }
        }

        // Build label index from both {"type":"label","name":"..."} and node.label shortcut
        for (var i = 0; i < script.count; i++) {
            var node = script[i];
            if (typeof node != "Object" || node === void) continue;
            if (typeof node.type == "String" && node.type == "label" &&
                typeof node.name == "String" && node.name != "") {
                labelIndex[node.name] = i;
            }
            if (typeof node.label == "String" && node.label != "") {
                labelIndex[node.label] = i;
            }
        }

        _setState("loaded");
        _log("INFO", "Loaded story '" + storyId + "' (" + storyTitle + "): nodes=" + script.count + " labels=" + _countDict(labelIndex));
        return true;
    }

    function _countDict(d) {
        var arr = [];
        arr.assign(d);
        return arr.count \ 2;
    }

    function _normSlash(s) {
        var out = "";
        for (var i = 0; i < s.length; i++) {
            var ch = s.charAt(i);
            out += (ch == "\\") ? "/" : ch;
        }
        return out;
    }

    // Strict relative-path resolver (blocks '..' traversal and drive-letter escapes)
    function resolveAssetPath(relPath) {
        if (typeof relPath != "String" || relPath == "") return void;
        var norm = _normSlash(relPath);
        if (norm.indexOf("..") >= 0 || norm.indexOf(":") >= 0 || norm.charAt(0) == "/") {
            _log("ERROR", "Blocked unsafe asset path: " + relPath);
            recordError("Unsafe asset path rejected: " + relPath);
            return void;
        }
        return storyBaseDir + norm;
    }

    // Variable helpers
    function getVar(name, scope = "local") {
        var bag = (scope == "global") ? globalVars : localVars;
        if (typeof bag[name] != "undefined") return bag[name];
        return void;
    }

    function setVar(name, value, scope = "local", op = "=") {
        var bag = (scope == "global") ? globalVars : localVars;
        if (op == "=") {
            bag[name] = value;
        } else if (op == "+=") {
            var curA = (typeof bag[name] == "undefined" || bag[name] === void) ? 0 : bag[name];
            bag[name] = curA + value;
        } else if (op == "-=") {
            var curS = (typeof bag[name] == "undefined" || bag[name] === void) ? 0 : bag[name];
            bag[name] = curS - value;
        } else if (op == "toggle") {
            bag[name] = !bag[name];
        } else {
            throw new Exception("Unsupported set op: " + op);
        }
        return bag[name];
    }

    function evalCondition(cond) {
        if (typeof cond != "Object" || cond === void) return true;
        var scope = (typeof cond.scope == "String") ? cond.scope : "local";
        var lhs = getVar(cond["var"], scope);
        var rhs = cond.value;
        var op = (typeof cond.op == "String") ? cond.op : "==";
        if (op == "==") return (lhs == rhs);
        if (op == "!=") return (lhs != rhs);
        if (op == ">")  return (lhs > rhs);
        if (op == ">=") return (lhs >= rhs);
        if (op == "<")  return (lhs < rhs);
        if (op == "<=") return (lhs <= rhs);
        _log("WARN", "Unknown condition op: " + op);
        return false;
    }

    function hasLabel(name) {
        return (typeof labelIndex[name] != "undefined");
    }

    function jumpToLabel(name) {
        if (!hasLabel(name)) {
            _log("ERROR", "Missing label target: " + name);
            recordError("Missing label target: " + name);
            return false;
        }
        cursor = labelIndex[name];
        return true;
    }

    // Register core flow-control commands
    function registerBuiltinCommands() {
        registry.register("label", handleLabel, %[ "builtin" => true ]);
        registry.register("set", handleSet, %[ "builtin" => true ]);
        registry.register("if", handleIf, %[ "builtin" => true ]);
        registry.register("jump", handleJump, %[ "builtin" => true ]);
        registry.register("choice", handleChoice, %[ "builtin" => true ]);
        registry.register("end", handleEnd, %[ "builtin" => true ]);
    }

    function handleLabel(engine, node) {
        return "continue";
    }

    function handleSet(engine, node) {
        var vname = node["var"];
        if (typeof vname != "String" || vname == "") {
            throw new Exception("set command missing 'var'");
        }
        var scope = (typeof node.scope == "String") ? node.scope : "local";
        var op = (typeof node.op == "String") ? node.op : "=";
        var val = engine.setVar(vname, node.value, scope, op);
        _log("INFO", "SET " + scope + "." + vname + " " + op + " " + node.value + " => " + val);
        return "continue";
    }

    function handleIf(engine, node) {
        var ok = engine.evalCondition(node);
        var target = ok ? node.thenTarget : node.elseTarget;
        _log("INFO", "IF " + node["var"] + " " + node.op + " " + node.value + " => " + ok + " target=" + target);
        if (typeof target == "String" && target != "") {
            if (engine.jumpToLabel(target)) return "jumped";
            return "error_skip";
        }
        return "continue";
    }

    function handleJump(engine, node) {
        var target = node.target;
        if (typeof target != "String" || target == "") {
            throw new Exception("jump command missing 'target'");
        }
        if (engine.jumpToLabel(target)) {
            _log("INFO", "JUMP -> " + target + " (cursor=" + engine.cursor + ")");
            return "jumped";
        }
        return "error_skip";
    }

    function handleChoice(engine, node) {
        if (typeof node.options != "Object" || node.options === void || typeof node.options.count == "undefined") {
            throw new Exception("choice command missing 'options' array");
        }
        var visible = [];
        for (var i = 0; i < node.options.count; i++) {
            var opt = node.options[i];
            if (typeof opt != "Object" || opt === void) continue;
            if (typeof opt.condition == "Object" && opt.condition !== void) {
                if (!engine.evalCondition(opt.condition)) continue;
            }
            visible.add(opt);
        }
        if (visible.count == 0) {
            _log("WARN", "choice produced 0 visible options; skipping");
            return "continue";
        }
        var promptText = (typeof node.prompt == "String") ? node.prompt : "";
        pendingChoice = %[ "prompt" => promptText, "options" => visible ];
        lastWaitNode = node;
        _log("INFO", "CHOICE prompt='" + promptText + "' visibleOptions=" + visible.count);
        if (typeof onChoicePrompt == "Object" && onChoicePrompt !== void) {
            onChoicePrompt(engine, promptText, visible);
        }
        return "wait";
    }

    function handleEnd(engine, node) {
        var eid = (typeof node.endingId == "String") ? node.endingId : "default";
        var etitle = (typeof node.title == "String") ? node.title : "";
        endingInfo = %[ "endingId" => eid, "title" => etitle ];
        _log("INFO", "END reached: endingId=" + eid + " title=" + etitle);
        if (typeof onStoryEnd == "Object" && onStoryEnd !== void) {
            onStoryEnd(engine, endingInfo);
        }
        return "ended";
    }

    // Execution control API
    function start(startLabelOverride = void) {
        if (storyData === void) {
            _log("ERROR", "Cannot start(): no story loaded");
            return false;
        }
        cursor = 0;
        pendingChoice = void;
        endingInfo = void;
        lastWaitNode = void;
        var sl = (startLabelOverride !== void && startLabelOverride != "") ? startLabelOverride :
                 ((typeof storyData.startLabel == "String") ? storyData.startLabel : "");
        if (sl != "" && hasLabel(sl)) {
            cursor = labelIndex[sl];
        } else if (sl != "") {
            _log("WARN", "startLabel '" + sl + "' not found; starting at index 0");
        }
        _setState("running");
        _log("INFO", "Started story '" + storyId + "' at cursor=" + cursor);
        continueRun();
        return true;
    }

    function step() {
        if (state == "paused") {
            _log("INFO", "step() ignored while paused");
            return "paused";
        }
        if (state == "ended" || state == "error" || state == "idle") {
            return state;
        }
        if (cursor < 0 || cursor >= script.count) {
            endingInfo = %[ "endingId" => "eof", "title" => "" ];
            _setState("ended");
            if (typeof onStoryEnd == "Object" && onStoryEnd !== void) {
                onStoryEnd(this, endingInfo);
            }
            return "ended";
        }

        var node = script[cursor];
        if (typeof node != "Object" || node === void || typeof node.type != "String") {
            _log("ERROR", "Invalid node at cursor=" + cursor);
            recordError("Invalid node at cursor=" + cursor);
            cursor++;
            return "error_skip";
        }

        var res = registry.dispatch(node.type, this, node);
        if (res == "continue" || res == "error_skip") {
            cursor++;
        } else if (res == "wait") {
            lastWaitNode = node;
            _setState("waiting");
        } else if (res == "ended") {
            _setState("ended");
        }
        // "jumped" keeps the new cursor set by the handler
        return res;
    }

    function continueRun() {
        if (inBurst) return;
        if (state == "paused" || state == "ended" || state == "error" || state == "idle") return;
        inBurst = true;
        _setState("running");
        var steps = 0;
        while (state == "running") {
            steps++;
            if (steps > maxSyncStepsPerBurst) {
                var msg = "Infinite loop guard triggered after " + maxSyncStepsPerBurst + " sync steps at cursor=" + cursor;
                _log("ERROR", msg);
                recordError(msg);
                pausedFromState = "running";
                _setState("paused");
                break;
            }
            var res = step();
            if (res == "wait" || res == "ended" || res == "paused") {
                break;
            }
        }
        inBurst = false;
    }

    function advance() {
        if (state != "waiting") return false;
        if (pendingChoice !== void) {
            _log("WARN", "advance() ignored during pending choice; call selectChoice(idx)");
            return false;
        }
        cursor++;
        lastWaitNode = void;
        _setState("running");
        continueRun();
        return true;
    }

    function notifyCommandComplete() {
        return advance();
    }

    function selectChoice(idx) {
        if (state != "waiting" || pendingChoice === void) {
            _log("WARN", "selectChoice() called when no choice is pending");
            return false;
        }
        var opts = pendingChoice.options;
        if (idx < 0 || idx >= opts.count) {
            _log("ERROR", "selectChoice out of range: " + idx);
            return false;
        }
        var chosen = opts[idx];
        _log("INFO", "Choice selected [" + idx + "]: " + chosen.text);
        pendingChoice = void;
        lastWaitNode = void;

        // Apply option variable mutations
        if (typeof chosen.set == "Object" && chosen.set !== void && typeof chosen.set.count != "undefined") {
            for (var i = 0; i < chosen.set.count; i++) {
                var st = chosen.set[i];
                if (typeof st == "Object" && st !== void && typeof st["var"] == "String") {
                    var sc = (typeof st.scope == "String") ? st.scope : "local";
                    var op = (typeof st.op == "String") ? st.op : "=";
                    var nv = setVar(st["var"], st.value, sc, op);
                    _log("INFO", "  CHOICE SET " + sc + "." + st["var"] + " " + op + " " + st.value + " => " + nv);
                }
            }
        }

        if (typeof chosen.target == "String" && chosen.target != "") {
            if (!jumpToLabel(chosen.target)) {
                cursor++;
            }
        } else {
            cursor++;
        }
        _setState("running");
        continueRun();
        return true;
    }

    function pause() {
        if (state == "paused" || state == "ended" || state == "idle") return false;
        pausedFromState = state;
        _setState("paused");
        _log("INFO", "Paused (was " + pausedFromState + ", cursor=" + cursor + ")");
        return true;
    }

    function resume() {
        if (state != "paused") return false;
        _log("INFO", "Resumed -> " + pausedFromState + " (cursor=" + cursor + ")");
        _setState(pausedFromState);
        if (state == "running") {
            continueRun();
        }
        return true;
    }

    function stop() {
        pendingChoice = void;
        lastWaitNode = void;
        cursor = 0;
        _setState("idle");
        _log("INFO", "Stopped story '" + storyId + "'");
        return true;
    }

    // Snapshot contract reserved for Phase 4 Step 6 SaveManager.tjs
    function exportState() {
        var lv = %[];
        var larr = [];
        larr.assign(localVars);
        for (var i = 0; i < larr.count; i += 2) lv[larr[i]] = larr[i + 1];

        var gv = %[];
        var garr = [];
        garr.assign(globalVars);
        for (var i = 0; i < garr.count; i += 2) gv[garr[i]] = garr[i + 1];

        return %[
            "storyId" => storyId,
            "storyTitle" => storyTitle,
            "cursor" => cursor,
            "state" => state,
            "localVars" => lv,
            "globalVars" => gv
        ];
    }

    function importState(snap) {
        if (typeof snap != "Object" || snap === void) return false;
        cursor = int(snap.cursor);
        if (typeof snap.localVars == "Object" && snap.localVars !== void) {
            localVars = %[];
            var larr = [];
            larr.assign(snap.localVars);
            for (var i = 0; i < larr.count; i += 2) localVars[larr[i]] = larr[i + 1];
        }
        if (typeof snap.globalVars == "Object" && snap.globalVars !== void) {
            var garr = [];
            garr.assign(snap.globalVars);
            for (var i = 0; i < garr.count; i += 2) globalVars[garr[i]] = garr[i + 1];
        }
        _setState(typeof snap.state == "String" ? snap.state : "waiting");
        return true;
    }
}

if (typeof global.SenrenCustomMod == "undefined" || global.SenrenCustomMod === void) {
    global.SenrenCustomMod = %[];
}
global.SenrenCustomMod.StoryEngineClass = _SCMStoryEngine;
if (typeof global.SenrenCustomMod.logInfo == "Object") {
    global.SenrenCustomMod.logInfo("engine/StoryEngine.tjs loaded.");
}
'''

TEST_TJS = r'''
// Phase 4 Step 1 Live Steam Unit Test for CommandRegistry + StoryEngine
var _tLog = [];
var _tPass = 0;
var _tFail = 0;
var _tDone = false;
var _tTimer = void;
var _tTicks = 0;
var _tRoot = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/";

function _tOut(msg) { _tLog.add(msg); }
function _tAssert(name, cond, detail = "") {
    if (cond) {
        _tPass++;
        _tOut("[PASS] " + name + (detail != "" ? (" | " + detail) : ""));
    } else {
        _tFail++;
        _tOut("[FAIL] " + name + (detail != "" ? (" | " + detail) : ""));
    }
}

class _TLogger {
    var root = "d:/Projects/Senrenbanka/SenrenBankaCustomMod/";
    var loader = void;
    var CommandRegistryClass = void;
    var StoryEngineClass = void;
    function _TLogger() {}
    function log(level, msg) { _tOut("  LOG[" + level + "] " + msg); }
    function logInfo(msg) { log("INFO", msg); }
    function logWarn(msg) { log("WARN", msg); }
    function logError(msg) { log("ERROR", msg); }
}

class _TStubs {
    var trace;
    function _TStubs(t) { trace = t; }
    function onBg(eng, n)      { trace.add("bg:" + n.src); return "continue"; }
    function onChar(eng, n)    { trace.add("char:" + n.action + ":" + n.charId); return "continue"; }
    function onExpr(eng, n)    { trace.add("expr:" + n.charId + ":" + n.expression); return "continue"; }
    function onAudio(eng, n)   { trace.add("audio:" + n.action); return "continue"; }
    function onSound(eng, n)   { trace.add("se:" + n.src); return "continue"; }
    function onTrans(eng, n)   { trace.add("trans:" + n.effect); return "continue"; }
    function onWait(eng, n)    { trace.add("wait:" + n.ms); return "continue"; }
    function onSay(eng, n)     { trace.add("say:" + n.speaker + ":" + n.text); return "wait"; }
    function onNarrate(eng, n) { trace.add("narrate:" + n.text); return "wait"; }
    function install(reg) {
        reg.register("background", onBg);
        reg.register("character",  onChar);
        reg.register("expression", onExpr);
        reg.register("audio",      onAudio);
        reg.register("sound",      onSound);
        reg.register("transition", onTrans);
        reg.register("wait",       onWait);
        reg.register("say",        onSay);
        reg.register("narrate",    onNarrate);
    }
}

function _tRegisterStubs(reg, trace) {
    var st = new _TStubs(trace);
    st.install(reg);
}

function _tRunTests() {
    if (_tDone) return;
    _tDone = true;
    _tOut("=== PHASE 4 STEP 1 LIVE ENGINE TEST START ===");
    _tOut("Engine: " + System.versionString + " | Res: " + kag.scWidth + "x" + kag.scHeight);

    // Load loader.tjs (for _SCMJsonParser), CommandRegistry.tjs, StoryEngine.tjs
    var logger = new _TLogger();
    try {
        if (typeof global.SenrenCustomMod == "undefined" || global.SenrenCustomMod === void) {
            global.SenrenCustomMod = logger;
        }
        Scripts.execStorage(_tRoot + "bootstrap/loader.tjs");
        Scripts.execStorage(_tRoot + "engine/CommandRegistry.tjs");
        Scripts.execStorage(_tRoot + "engine/StoryEngine.tjs");
    } catch (e) {
        _tAssert("Load engine scripts", false, e.message);
        _tLog.save(_tRoot + "diagnostics/step1_engine_test.log");
        return;
    }

    var RegCls = global.SenrenCustomMod.CommandRegistryClass;
    var EngCls = global.SenrenCustomMod.StoryEngineClass;

    // CASE 1: Manifest & demo story JSON loading (UTF-8 BOM + Chinese + labels + chars + path safety)
    var trace1 = [];
    var reg1 = new RegCls(logger);
    _tRegisterStubs(reg1, trace1);
    var eng1 = new EngCls(reg1, logger);

    var manifest = eng1.loadManifest();
    _tAssert("Case1.manifestLoaded", manifest !== void && manifest.stories.count == 1 && manifest.stories[0].id == "demo");
    var entryPath = eng1.storiesRoot + manifest.stories[0].entry;
    var baseDir = eng1.storiesRoot + manifest.stories[0].baseDir;
    var loaded = eng1.loadStoryFromFile(entryPath, baseDir);
    _tAssert("Case1.storyLoaded", loaded && eng1.storyId == "demo" && eng1.storyTitle == "夕照神社的约定", "title=" + eng1.storyTitle);
    _tAssert("Case1.labelsIndexed", eng1.hasLabel("start") && eng1.hasLabel("route_dispatch") && eng1.hasLabel("branch_tea") && eng1.hasLabel("branch_shrine"));
    _tAssert("Case1.charactersLoaded", typeof eng1.characters["akane"] == "Object" && eng1.characters["akane"].name == "茜" && eng1.characters["shiori"].name == "栞");
    _tAssert("Case1.relativePathSafe", eng1.resolveAssetPath("assets/bg_shrine_dusk.png") == baseDir + "assets/bg_shrine_dusk.png");
    _tAssert("Case1.pathTraversalBlocked", eng1.resolveAssetPath("../secret.txt") === void);

    // CASE 2: Branch A (Tea Ending) full 9-scene walkthrough
    eng1.start();
    var guard = 0;
    while (eng1.state == "waiting" && eng1.pendingChoice === void && guard < 20) {
        eng1.advance();
        guard++;
    }
    _tAssert("Case2.reachedChoice", eng1.state == "waiting" && eng1.pendingChoice !== void && eng1.pendingChoice.options.count == 2, "guard=" + guard);
    eng1.selectChoice(0);
    guard = 0;
    while (eng1.state == "waiting" && guard < 20) {
        eng1.advance();
        guard++;
    }
    _tAssert("Case2.endingTea", eng1.state == "ended" && eng1.endingInfo.endingId == "ending_tea", "ending=" + eng1.endingInfo.endingId);
    _tAssert("Case2.varsTea", eng1.getVar("route") == "tea" && eng1.getVar("affection_shiori") == 1 && eng1.getVar("affection_akane") == 0);
    _tAssert("Case2.traceHasAllScenes", trace1.find("bg:assets/bg_shrine_dusk.png") >= 0 &&
             trace1.find("char:show:akane") >= 0 && trace1.find("char:show:shiori") >= 0 &&
             trace1.find("expr:akane:smile") >= 0 && trace1.find("audio:play") >= 0 &&
             trace1.find("se:assets/se_bell.wav") >= 0 && trace1.find("se:assets/se_cup.wav") >= 0,
             "traceCount=" + trace1.count);

    // CASE 3: Branch B (Shrine Ending)
    var trace2 = [];
    var reg2 = new RegCls(logger);
    _tRegisterStubs(reg2, trace2);
    var eng2 = new EngCls(reg2, logger);
    eng2.loadStoryFromFile(entryPath, baseDir);
    eng2.start();
    guard = 0;
    while (eng2.state == "waiting" && eng2.pendingChoice === void && guard < 20) {
        eng2.advance();
        guard++;
    }
    eng2.selectChoice(1);
    guard = 0;
    while (eng2.state == "waiting" && guard < 20) {
        eng2.advance();
        guard++;
    }
    _tAssert("Case3.endingShrine", eng2.state == "ended" && eng2.endingInfo.endingId == "ending_shrine", "ending=" + eng2.endingInfo.endingId);
    _tAssert("Case3.varsShrine", eng2.getVar("route") == "shrine" && eng2.getVar("affection_akane") == 1 && eng2.getVar("affection_shiori") == 0);

    // CASE 4: Pause / Resume / Stop & exportState / importState snapshot
    var trace3 = [];
    var reg3 = new RegCls(logger);
    _tRegisterStubs(reg3, trace3);
    var eng3 = new EngCls(reg3, logger);
    eng3.loadStoryFromFile(entryPath, baseDir);
    eng3.start();
    var cBeforePause = eng3.cursor;
    eng3.pause();
    var advWhilePaused = eng3.advance();
    _tAssert("Case4.pausedBlocksAdvance", eng3.state == "paused" && !advWhilePaused && eng3.cursor == cBeforePause);
    var snap = eng3.exportState();
    _tAssert("Case4.exportState", snap.storyId == "demo" && snap.cursor == cBeforePause);
    eng3.resume();
    eng3.advance();
    _tAssert("Case4.resumeWorks", eng3.cursor > cBeforePause);
    eng3.stop();
    _tAssert("Case4.stopResets", eng3.state == "idle" && eng3.cursor == 0);

    // CASE 5: Error isolation (unknown cmd, missing label, handler exception, corrupt JSON, loop guard)
    var reg4 = new RegCls(logger);
    reg4.register("boom", function(eng, n) { throw new Exception("intentional boom"); });
    var eng4 = new EngCls(reg4, logger);
    var badLoaded = eng4.loadStoryFromFile(_tRoot + "diagnostics/bad_story.json", _tRoot + "diagnostics/");
    _tAssert("Case5.badJsonHandled", !badLoaded && eng4.state == "error");

    var errStory = %[
        "schemaVersion" => 1,
        "id" => "err_test",
        "script" => [
            %[ "type" => "nonexistent_cmd", "id" => "e1" ],
            %[ "type" => "jump", "id" => "e2", "target" => "no_such_label" ],
            %[ "type" => "boom", "id" => "e3" ],
            %[ "type" => "end", "endingId" => "survived" ]
        ]
    ];
    eng4.loadStoryFromData(errStory, _tRoot);
    eng4.start();
    _tAssert("Case5.errorRecovery", eng4.state == "ended" && eng4.endingInfo.endingId == "survived" && eng4.errorHistory.count >= 3, "errors=" + eng4.errorHistory.count);

    // Loop guard test
    var loopStory = %[
        "schemaVersion" => 1,
        "id" => "loop_test",
        "script" => [
            %[ "type" => "label", "name" => "forever" ],
            %[ "type" => "jump", "target" => "forever" ]
        ]
    ];
    eng4.loadStoryFromData(loopStory, _tRoot);
    eng4.start();
    _tAssert("Case5.infiniteLoopGuarded", eng4.state == "paused" && eng4.errorHistory.count >= 1, "state=" + eng4.state);

    _tOut("=== SUMMARY: PASS=" + _tPass + " FAIL=" + _tFail + " ===");
    try { _tLog.save(_tRoot + "diagnostics/step1_engine_test.log"); } catch (e) {}
}

function _tTick() {
    _tTicks++;
    if (_tDone) {
        if (_tTimer !== void) _tTimer.enabled = false;
        return;
    }
    if (typeof global.kag != "undefined" && global.kag !== void && global.kag !== null && _tTicks >= 8) {
        try {
            _tRunTests();
        } catch (e) {
            _tOut("UNCAUGHT TEST ERR=" + e.message);
            try { _tLog.save(_tRoot + "diagnostics/step1_engine_test.log"); } catch (e2) {}
        }
        _tTimer.enabled = false;
    }
}

try {
    Scripts.execStorage("startup.tjs");
} catch (e) {
    _tOut("chain ERR=" + e.message);
}

try {
    _tTimer = new Timer(_tTick, "");
    _tTimer.interval = 400;
    _tTimer.enabled = true;
} catch (e) {
    _tOut("timer ERR=" + e.message);
    try { _tLog.save(_tRoot + "diagnostics/step1_engine_test.log"); } catch (e2) {}
}
'''


def main():
    write_json_bom("stories/manifest.json", MANIFEST)
    write_json_bom("stories/demo/story.json", DEMO_STORY)
    write_tjs_bom("engine/CommandRegistry.tjs", COMMAND_REGISTRY_TJS)
    write_tjs_bom("engine/StoryEngine.tjs", STORY_ENGINE_TJS)
    write_tjs_bom("diagnostics/test_story_engine.tjs", TEST_TJS)
    bad = MOD_ROOT / "diagnostics" / "bad_story.json"
    bad.write_bytes(b"\xef\xbb\xbf" + b'{ "broken": [1, 2, }')
    print(f"Wrote bad JSON fixture: {bad}")


if __name__ == "__main__":
    main()
