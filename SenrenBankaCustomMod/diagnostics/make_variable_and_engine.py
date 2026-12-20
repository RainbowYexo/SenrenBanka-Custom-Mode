#!/usr/bin/env python3
"""Create engine/VariableManager.tjs (UTF-16LE BOM) and upgrade engine/StoryEngine.tjs cleanly."""
from pathlib import Path

ROOT = Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod")

VAR_MGR_TJS = r'''// SenrenBanka Custom Mode - Phase 4 Step 4 VariableManager
// Manages scoped variables (local / global) supporting int, real, String, and bool.
// Supports =, +=, -=, *=, /= (zero-div guarded), toggle, valueVar,
// and nestable compound conditions: all (AND), any (OR), not (NOT),
// plus comparison ops: ==, !=, >, >=, <, <=, contains, exists, truthy, falsy.

class _SCMVariableManager {
    var localVars = void;
    var globalVars = void;
    var logger = void;

    function _SCMVariableManager(sharedGlobals = void, logObj = void) {
        logger = logObj;
        localVars = %[];
        globalVars = (sharedGlobals !== void) ? sharedGlobals : %[];
    }

    function _log(level, msg) {
        if (logger !== void && typeof logger.log == "Object") {
            logger.log(level, "[VariableManager] " + msg);
        } else if (typeof global.SenrenCustomMod != "undefined" &&
                   global.SenrenCustomMod !== void &&
                   typeof global.SenrenCustomMod.log == "Object") {
            global.SenrenCustomMod.log(level, "[VariableManager] " + msg);
        }
    }

    function _copyDict(src) {
        var dst = %[];
        if (typeof src == "Object" && src !== void && src !== null) {
            var a = [];
            a.assign(src);
            for (var i = 0; i < a.count; i += 2) dst[a[i]] = a[i + 1];
        }
        return dst;
    }

    function _bag(scope = "local") {
        return (scope == "global") ? globalVars : localVars;
    }

    function resetLocal(initialDict = void) {
        localVars = _copyDict(initialDict);
    }

    function hasVar(name, scope = "local") {
        var b = _bag(scope);
        return (typeof b[name] != "undefined");
    }

    function getVar(name, scope = "local", fallback = void) {
        var b = _bag(scope);
        if (typeof b[name] != "undefined") return b[name];
        return fallback;
    }

    function setVar(name, value, scope = "local", op = "=") {
        var b = _bag(scope);
        if (op == "=") {
            b[name] = value;
        } else if (op == "+=") {
            var curA = (typeof b[name] == "undefined" || b[name] === void) ? 0 : b[name];
            b[name] = curA + value;
        } else if (op == "-=") {
            var curS = (typeof b[name] == "undefined" || b[name] === void) ? 0 : b[name];
            b[name] = curS - value;
        } else if (op == "*=") {
            var curM = (typeof b[name] == "undefined" || b[name] === void) ? 0 : b[name];
            b[name] = curM * value;
        } else if (op == "/=") {
            if (value == 0) {
                throw new Exception("Division by zero for variable: " + name);
            }
            var curD = (typeof b[name] == "undefined" || b[name] === void) ? 0 : b[name];
            b[name] = curD / value;
        } else if (op == "toggle") {
            b[name] = !b[name];
        } else {
            throw new Exception("Unsupported set op: " + op);
        }
        return b[name];
    }

    function evalCondition(cond) {
        if (typeof cond != "Object" || cond === void || cond === null) return true;

        // Compound boolean logic: all (AND)
        if (typeof cond.all == "Object" && cond.all !== void && typeof cond.all.count != "undefined") {
            for (var i = 0; i < cond.all.count; i++) {
                if (!evalCondition(cond.all[i])) return false;
            }
            return true;
        }

        // Compound boolean logic: any (OR)
        if (typeof cond.any == "Object" && cond.any !== void && typeof cond.any.count != "undefined") {
            for (var j = 0; j < cond.any.count; j++) {
                if (evalCondition(cond.any[j])) return true;
            }
            return false;
        }

        // Compound boolean logic: not (NOT)
        if (typeof cond["not"] == "Object" && cond["not"] !== void) {
            return !evalCondition(cond["not"]);
        }

        // Single comparison
        var vname = cond["var"];
        if (typeof vname != "String" || vname == "") return true;
        var scope = (typeof cond.scope == "String") ? cond.scope : "local";
        var lhs = getVar(vname, scope);
        var op = (typeof cond.op == "String") ? cond.op : "==";

        if (op == "exists") return hasVar(vname, scope);
        if (op == "truthy") return (lhs ? true : false);
        if (op == "falsy")  return (!lhs ? true : false);

        var rhs = cond.value;
        if (typeof cond.valueVar == "String" && cond.valueVar != "") {
            var vScope = (typeof cond.valueScope == "String") ? cond.valueScope : scope;
            rhs = getVar(cond.valueVar, vScope);
        }

        if (op == "==") return (lhs == rhs);
        if (op == "!=") return (lhs != rhs);
        if (op == ">")  return (lhs > rhs);
        if (op == ">=") return (lhs >= rhs);
        if (op == "<")  return (lhs < rhs);
        if (op == "<=") return (lhs <= rhs);
        if (op == "contains") {
            if (typeof lhs == "String" && typeof rhs == "String") {
                return (lhs.indexOf(rhs) >= 0);
            }
            return false;
        }
        _log("WARN", "Unknown condition op: " + op);
        return false;
    }

    function exportState() {
        return %[
            "localVars" => _copyDict(localVars),
            "globalVars" => _copyDict(globalVars)
        ];
    }

    function importState(snap) {
        if (typeof snap != "Object" || snap === void) return false;
        if (typeof snap.localVars == "Object" && snap.localVars !== void) {
            localVars = _copyDict(snap.localVars);
        }
        if (typeof snap.globalVars == "Object" && snap.globalVars !== void) {
            globalVars = _copyDict(snap.globalVars);
        }
        return true;
    }
}

if (typeof global.SenrenCustomMod == "undefined" || global.SenrenCustomMod === void) {
    global.SenrenCustomMod = %[];
}
global.SenrenCustomMod.VariableManagerClass = _SCMVariableManager;
if (typeof global.SenrenCustomMod.logInfo == "Object") {
    global.SenrenCustomMod.logInfo("engine/VariableManager.tjs loaded.");
}
'''

(ROOT / "engine/VariableManager.tjs").write_bytes(b"\xff\xfe" + VAR_MGR_TJS.replace("\r\n", "\n").encode("utf-16le"))
print("Wrote engine/VariableManager.tjs (UTF-16LE BOM)")

# Upgrade StoryEngine.tjs cleanly while keeping 100% backwards compatibility
se_path = ROOT / "engine/StoryEngine.tjs"
se = se_path.read_bytes().decode("utf-16").replace("\r\r\n", "\n").replace("\r\n", "\n").replace("\r", "\n")

def req_replace(text, old, new, label):
    assert text.count(old) == 1, f"{label}: expected 1 match, got {text.count(old)}"
    return text.replace(old, new, 1)

# 1. Add varMgr, choiceWaitId, choiceSelecting fields
se = req_replace(
    se,
    "    var localVars = void;\n    var globalVars = void;\n    var pendingChoice = void;   // %[ prompt, options: [ ...filtered ] ]",
    "    var varMgr = void;\n    var localVars = void;\n    var globalVars = void;\n    var pendingChoice = void;   // %[ prompt, options: [...], defaultIndex, allowCancel, cancelTarget ]\n    var choiceWaitId = \"\";\n    var choiceSelecting = false;",
    "fields"
)

# 2. Construct varMgr inside _SCMStoryEngine ctor
se = req_replace(
    se,
    "        localVars = %[];\n        globalVars = (sharedGlobals !== void) ? sharedGlobals : %[];",
    "        if (typeof global.SenrenCustomMod != \"undefined\" && global.SenrenCustomMod !== void &&\n"
    "            typeof global.SenrenCustomMod.VariableManagerClass == \"Object\") {\n"
    "            varMgr = new global.SenrenCustomMod.VariableManagerClass(sharedGlobals, logObj);\n"
    "            localVars = varMgr.localVars;\n"
    "            globalVars = varMgr.globalVars;\n"
    "        } else {\n"
    "            localVars = %[];\n"
    "            globalVars = (sharedGlobals !== void) ? sharedGlobals : %[];\n"
    "        }",
    "ctor_varmgr"
)

# 3. Sync localVars reset on loadStoryFromData
se = req_replace(
    se,
    "        characters = %[];\n        localVars = %[];",
    "        characters = %[];\n"
    "        if (varMgr !== void) {\n"
    "            varMgr.resetLocal();\n"
    "            localVars = varMgr.localVars;\n"
    "        } else {\n"
    "            localVars = %[];\n"
    "        }",
    "load_reset_local"
)

# 4. Reset choiceWaitId/choiceSelecting on load
se = req_replace(
    se,
    "        errorHistory = [];\n        pendingChoice = void;\n        endingInfo = void;",
    "        errorHistory = [];\n        pendingChoice = void;\n        choiceWaitId = \"\";\n        choiceSelecting = false;\n        endingInfo = void;",
    "load_reset_choice"
)

# 5. Upgrade getVar / setVar / evalCondition to delegate to varMgr (with standalone fallback)
old_var_methods = '''    // Variable helpers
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
    }'''

new_var_methods = '''    // Variable helpers (delegated to VariableManager when loaded)
    function getVar(name, scope = "local") {
        if (varMgr !== void) return varMgr.getVar(name, scope);
        var bag = (scope == "global") ? globalVars : localVars;
        if (typeof bag[name] != "undefined") return bag[name];
        return void;
    }

    function setVar(name, value, scope = "local", op = "=") {
        if (varMgr !== void) return varMgr.setVar(name, value, scope, op);
        var bag = (scope == "global") ? globalVars : localVars;
        if (op == "=") bag[name] = value;
        else if (op == "+=") bag[name] = ((typeof bag[name] == "undefined" || bag[name] === void) ? 0 : bag[name]) + value;
        else if (op == "-=") bag[name] = ((typeof bag[name] == "undefined" || bag[name] === void) ? 0 : bag[name]) - value;
        else if (op == "*=") bag[name] = ((typeof bag[name] == "undefined" || bag[name] === void) ? 0 : bag[name]) * value;
        else if (op == "/=") { if (value == 0) throw new Exception("Division by zero: " + name); bag[name] = bag[name] / value; }
        else if (op == "toggle") bag[name] = !bag[name];
        else throw new Exception("Unsupported set op: " + op);
        return bag[name];
    }

    function evalCondition(cond) {
        if (varMgr !== void) return varMgr.evalCondition(cond);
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
        return false;
    }'''

se = req_replace(se, old_var_methods, new_var_methods, "var_methods")

# 6. Upgrade handleSet for valueVar
se = req_replace(
    se,
    "        var val = engine.setVar(vname, node.value, scope, op);\n"
    "        _log(\"INFO\", \"SET \" + scope + \".\" + vname + \" \" + op + \" \" + node.value + \" => \" + val);",
    "        var rhs = node.value;\n"
    "        if (typeof node.valueVar == \"String\" && node.valueVar != \"\") {\n"
    "            var vSc = (typeof node.valueScope == \"String\") ? node.valueScope : scope;\n"
    "            rhs = engine.getVar(node.valueVar, vSc);\n"
    "        }\n"
    "        var val = engine.setVar(vname, rhs, scope, op);\n"
    "        _log(\"INFO\", \"SET \" + scope + \".\" + vname + \" \" + op + \" \" + rhs + \" => \" + val);",
    "handle_set"
)

# 7. Upgrade handleIf for compound `condition` and multi-branch `branches` + `defaultTarget`
old_if = '''    function handleIf(engine, node) {
        var ok = engine.evalCondition(node);
        var target = ok ? node.thenTarget : node.elseTarget;
        _log("INFO", "IF " + node["var"] + " " + node.op + " " + node.value + " => " + ok + " target=" + target);
        if (typeof target == "String" && target != "") {
            if (engine.jumpToLabel(target)) return "jumped";
            return "error_skip";
        }
        return "continue";
    }'''

new_if = '''    function handleIf(engine, node) {
        // Multi-branch form: branches: [{ condition, target }, ...], defaultTarget
        if (typeof node.branches == "Object" && node.branches !== void && typeof node.branches.count != "undefined") {
            for (var i = 0; i < node.branches.count; i++) {
                var br = node.branches[i];
                if (typeof br != "Object" || br === void) continue;
                var condObj = (typeof br.condition == "Object" && br.condition !== void) ? br.condition : br;
                if (engine.evalCondition(condObj)) {
                    var bt = br.target;
                    _log("INFO", "IF branch[" + i + "] matched -> " + bt);
                    if (typeof bt == "String" && bt != "") {
                        return engine.jumpToLabel(bt) ? "jumped" : "error_skip";
                    }
                    return "continue";
                }
            }
            var defT = (typeof node.defaultTarget == "String") ? node.defaultTarget : ((typeof node.elseTarget == "String") ? node.elseTarget : "");
            _log("INFO", "IF default -> " + defT);
            if (defT != "") return engine.jumpToLabel(defT) ? "jumped" : "error_skip";
            return "continue";
        }

        // Single/compound condition form
        var c = (typeof node.condition == "Object" && node.condition !== void) ? node.condition : node;
        var ok = engine.evalCondition(c);
        var target = ok ? node.thenTarget : ((typeof node.elseTarget == "String") ? node.elseTarget : node.defaultTarget);
        _log("INFO", "IF => " + ok + " target=" + target);
        if (typeof target == "String" && target != "") {
            if (engine.jumpToLabel(target)) return "jumped";
            return "error_skip";
        }
        return "continue";
    }'''

se = req_replace(se, old_if, new_if, "handle_if")

# 8. Upgrade handleChoice & selectChoice & cancelChoice (locked options, defaultIndex, allowCancel, WaitManager, anti-double-confirm)
old_choice = '''    function handleChoice(engine, node) {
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
    }'''

new_choice = '''    function handleChoice(engine, node) {
        if (typeof node.options != "Object" || node.options === void || typeof node.options.count == "undefined") {
            throw new Exception("choice command missing 'options' array");
        }
        var visible = [];
        for (var i = 0; i < node.options.count; i++) {
            var opt = node.options[i];
            if (typeof opt != "Object" || opt === void) continue;
            var locked = false;
            var showWhenLocked = (typeof opt.showWhenLocked != "undefined" && opt.showWhenLocked);
            if (typeof opt.condition == "Object" && opt.condition !== void) {
                if (!engine.evalCondition(opt.condition)) {
                    if (showWhenLocked) locked = true;
                    else continue;
                }
            }
            if (typeof opt.lockCondition == "Object" && opt.lockCondition !== void) {
                if (engine.evalCondition(opt.lockCondition)) locked = true;
            }
            if (typeof opt.disabled != "undefined" && opt.disabled) locked = true;

            var entry = %[
                "text" => (typeof opt.text == "String") ? opt.text : "",
                "lockedText" => (typeof opt.lockedText == "String") ? opt.lockedText : "",
                "enabled" => !locked,
                "locked" => locked,
                "target" => (typeof opt.target == "String") ? opt.target : "",
                "set" => opt.set
            ];
            visible.add(entry);
        }
        if (visible.count == 0) {
            _log("WARN", "choice produced 0 visible options; skipping");
            return "continue";
        }
        var defIdx = (typeof node.defaultIndex != "undefined") ? int(node.defaultIndex) : 0;
        if (defIdx < 0 || defIdx >= visible.count || !visible[defIdx].enabled) {
            defIdx = -1;
            for (var k = 0; k < visible.count; k++) {
                if (visible[k].enabled) { defIdx = k; break; }
            }
        }
        var allowCancel = (typeof node.allowCancel != "undefined" && node.allowCancel);
        var cancelTarget = (typeof node.cancelTarget == "String") ? node.cancelTarget : "";
        var promptText = (typeof node.prompt == "String") ? node.prompt : "";
        pendingChoice = %[
            "prompt" => promptText,
            "options" => visible,
            "defaultIndex" => defIdx,
            "allowCancel" => allowCancel,
            "cancelTarget" => cancelTarget
        ];
        choiceSelecting = false;
        lastWaitNode = node;

        // Track choice wait in WaitManager if attached
        if (waitManager !== void && typeof waitManager.waitEvent == "Object") {
            if (choiceWaitId != "") waitManager.cancel(choiceWaitId, "replaced");
            choiceWaitId = waitManager.waitEvent("choice_resolved", void, %[ "skippable" => false, "pausable" => true ]);
        }

        _log("INFO", "CHOICE prompt='" + promptText + "' visibleOptions=" + visible.count + " defaultIndex=" + defIdx + " allowCancel=" + allowCancel);
        if (typeof onChoicePrompt == "Object" && onChoicePrompt !== void) {
            onChoicePrompt(engine, promptText, visible, pendingChoice);
        }
        return "wait";
    }'''

se = req_replace(se, old_choice, new_choice, "handle_choice")

old_sel = '''    function selectChoice(idx) {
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
        lastWaitNode = void;'''

new_sel = '''    function selectChoice(idx) {
        if (choiceSelecting || state != "waiting" || pendingChoice === void) {
            _log("WARN", "selectChoice() ignored (no pending choice or already confirming)");
            return false;
        }
        var opts = pendingChoice.options;
        if (idx < 0 || idx >= opts.count) {
            _log("ERROR", "selectChoice out of range: " + idx);
            return false;
        }
        var chosen = opts[idx];
        if (typeof chosen.enabled != "undefined" && !chosen.enabled) {
            _log("WARN", "selectChoice rejected locked/disabled option [" + idx + "]: " + chosen.text);
            return false;
        }
        choiceSelecting = true;
        _log("INFO", "Choice selected [" + idx + "]: " + chosen.text);
        pendingChoice = void;
        lastWaitNode = void;
        if (waitManager !== void && choiceWaitId != "") {
            var wid = choiceWaitId;
            choiceWaitId = "";
            waitManager.emitEvent("choice_resolved", idx);
            if (waitManager.hasTask(wid)) waitManager.cancel(wid, "resolved");
        }'''

se = req_replace(se, old_sel, new_sel, "select_choice")

# Clear choiceSelecting right before continueRun() in selectChoice + add cancelChoice()
se = req_replace(
    se,
    "        _setState(\"running\");\n        continueRun();\n        return true;\n    }\n\n    function pause() {",
    "        choiceSelecting = false;\n        _setState(\"running\");\n        continueRun();\n        return true;\n    }\n\n"
    "    function cancelChoice() {\n"
    "        if (state != \"waiting\" || pendingChoice === void) return false;\n"
    "        if (!pendingChoice.allowCancel) return false;\n"
    "        var ct = pendingChoice.cancelTarget;\n"
    "        pendingChoice = void;\n"
    "        lastWaitNode = void;\n"
    "        choiceSelecting = false;\n"
    "        if (waitManager !== void && choiceWaitId != \"\") {\n"
    "            var wid = choiceWaitId; choiceWaitId = \"\";\n"
    "            waitManager.cancel(wid, \"cancelled\");\n"
    "        }\n"
    "        if (ct != \"\") {\n"
    "            if (!jumpToLabel(ct)) cursor++;\n"
    "        } else {\n"
    "            cursor++;\n"
    "        }\n"
    "        _log(\"INFO\", \"Choice cancelled (target=\" + ct + \")\");\n"
    "        _setState(\"running\");\n"
    "        continueRun();\n"
    "        return true;\n"
    "    }\n\n"
    "    function pause() {",
    "cancel_choice"
)

# Clear choiceWaitId on stop()
se = req_replace(
    se,
    "    function stop() {\n        pendingChoice = void;\n        lastWaitNode = void;",
    "    function stop() {\n        pendingChoice = void;\n        choiceWaitId = \"\";\n        choiceSelecting = false;\n        lastWaitNode = void;",
    "stop_reset_choice"
)

# Keep varMgr in sync on importState
se = req_replace(
    se,
    "        if (typeof snap.localVars == \"Object\" && snap.localVars !== void) {\n"
    "            localVars = %[];\n"
    "            var larr = [];\n"
    "            larr.assign(snap.localVars);\n"
    "            for (var i = 0; i < larr.count; i += 2) localVars[larr[i]] = larr[i + 1];\n"
    "        }",
    "        if (varMgr !== void) {\n"
    "            varMgr.importState(snap);\n"
    "            localVars = varMgr.localVars;\n"
    "            globalVars = varMgr.globalVars;\n"
    "        } else if (typeof snap.localVars == \"Object\" && snap.localVars !== void) {\n"
    "            localVars = %[];\n"
    "            var larr = [];\n"
    "            larr.assign(snap.localVars);\n"
    "            for (var i = 0; i < larr.count; i += 2) localVars[larr[i]] = larr[i + 1];\n"
    "        }",
    "import_state"
)

se_path.write_bytes(b"\xff\xfe" + se.encode("utf-16le"))
print("Upgraded engine/StoryEngine.tjs (UTF-16LE BOM, 100% backwards compatible)")
