#!/usr/bin/env python3
"""Phase 4-5: Upgrade RenderAdapter, StoryEngine, SceneManager, CharacterManager, AudioManager, DialogueManager
with backward-compatible exportState() / restoreState() contracts. Preserves UTF-16LE BOM."""
from pathlib import Path

ENG = Path(r"D:\Projects\Senrenbanka\SenrenBankaCustomMod\engine")

def read_tjs(name: str) -> str:
    raw = (ENG / name).read_bytes()
    assert raw.startswith(b"\xff\xfe"), f"{name} missing UTF-16LE BOM"
    return raw.decode("utf-16").replace("\r\n", "\n")

def write_tjs(name: str, text: str):
    (ENG / name).write_bytes(b"\xff\xfe" + text.replace("\n", "\r\n").encode("utf-16-le"))
    print(f"[OK] Updated {name} (UTF-16LE BOM, {len(text)} chars)")

def replace_exact(src: str, target: str, replacement: str, label: str) -> str:
    cnt = src.count(target)
    assert cnt == 1, f"{label}: expected 1 match, got {cnt}"
    return src.replace(target, replacement, 1)

# 1. RenderAdapter.tjs
s = read_tjs("RenderAdapter.tjs")
s = replace_exact(
    s,
    "    function _compositeChildren(dst, parentLay, offsetX, offsetY) {\n"
    "        var kids = parentLay.children;\n"
    "        var visKids = [];\n"
    "        for (var i = 0; i < kids.count; i++) {\n"
    "            var k = kids[i];\n"
    "            if (k !== void && isvalid k && k.visible && k.opacity > 0) {\n"
    "                visKids.add(k);\n"
    "            }\n"
    "        }",
    "    function _compositeChildren(dst, parentLay, offsetX, offsetY, excludeSet = void) {\n"
    "        var kids = parentLay.children;\n"
    "        var visKids = [];\n"
    "        for (var i = 0; i < kids.count; i++) {\n"
    "            var k = kids[i];\n"
    "            if (k !== void && isvalid k && k.visible && k.opacity > 0) {\n"
    "                if (excludeSet !== void && typeof k.layerId == \"String\" && typeof excludeSet[k.layerId] != \"undefined\") {\n"
    "                    continue;\n"
    "                }\n"
    "                visKids.add(k);\n"
    "            }\n"
    "        }",
    "RenderAdapter._compositeChildren sig",
)
s = replace_exact(
    s,
    "            if (c.children.count > 0) {\n"
    "                _compositeChildren(dst, c, dx, dy);\n"
    "            }",
    "            if (c.children.count > 0) {\n"
    "                _compositeChildren(dst, c, dx, dy, excludeSet);\n"
    "            }",
    "RenderAdapter._compositeChildren recurse",
)
s = replace_exact(
    s,
    "        if (isvalid comp) invalidate comp;\n"
    "        return ok;\n"
    "    }\n"
    "}",
    "        if (isvalid comp) invalidate comp;\n"
    "        return ok;\n"
    "    }\n\n"
    "    // Capture scaled thumbnail BMP excluding overlay menus (save panel, backlog, toast, etc.)\n"
    "    function captureStageThumbnailBmp(outPath, thumbW = 320, thumbH = 180, excludeIds = void) {\n"
    "        if (!ensureReady()) return false;\n"
    "        var exSet = void;\n"
    "        if (excludeIds !== void && typeof excludeIds == \"Object\" && (excludeIds instanceof \"Array\")) {\n"
    "            exSet = %[];\n"
    "            for (var i = 0; i < excludeIds.count; i++) {\n"
    "                if (typeof excludeIds[i] == \"String\" && excludeIds[i] != \"\") exSet[excludeIds[i]] = true;\n"
    "            }\n"
    "        }\n"
    "        var comp = new Layer(global.kag, global.kag.fore.base);\n"
    "        var thumb = new Layer(global.kag, global.kag.fore.base);\n"
    "        var ok = false;\n"
    "        try {\n"
    "            comp.visible = false;\n"
    "            comp.type = ltOpaque;\n"
    "            comp.setImageSize(width, height);\n"
    "            comp.setSizeToImageSize();\n"
    "            comp.fillRect(0, 0, width, height, 0xFF000000);\n"
    "            _compositeChildren(comp, rootLayer, 0, 0, exSet);\n"
    "            var tw = (thumbW > 0) ? int(thumbW) : 320;\n"
    "            var th = (thumbH > 0) ? int(thumbH) : 180;\n"
    "            thumb.visible = false;\n"
    "            thumb.type = ltOpaque;\n"
    "            thumb.setImageSize(tw, th);\n"
    "            thumb.setSizeToImageSize();\n"
    "            thumb.fillRect(0, 0, tw, th, 0xFF000000);\n"
    "            thumb.stretchCopy(0, 0, tw, th, comp, 0, 0, width, height, stFastLinear);\n"
    "            thumb.saveLayerImage(outPath, \"bmp\");\n"
    "            ok = true;\n"
    "            _log(\"INFO\", \"Captured thumbnail BMP (\" + tw + \"x\" + th + \") -> \" + outPath);\n"
    "        } catch (e) {\n"
    "            lastError = \"captureStageThumbnailBmp failed: \" + e.message;\n"
    "            _log(\"ERROR\", lastError);\n"
    "        }\n"
    "        if (isvalid thumb) invalidate thumb;\n"
    "        if (isvalid comp) invalidate comp;\n"
    "        return ok;\n"
    "    }\n"
    "}",
    "RenderAdapter.captureStageThumbnailBmp",
)
write_tjs("RenderAdapter.tjs", s)

# 2. StoryEngine.tjs
s = read_tjs("StoryEngine.tjs")
s = replace_exact(
    s,
    "    // Snapshot contract reserved for Phase 4 Step 6 SaveManager.tjs\n"
    "    function exportState() {\n"
    "        var lv = %[];\n"
    "        var larr = [];\n"
    "        larr.assign(localVars);\n"
    "        for (var i = 0; i < larr.count; i += 2) lv[larr[i]] = larr[i + 1];\n"
    "\n"
    "        var gv = %[];\n"
    "        var garr = [];\n"
    "        garr.assign(globalVars);\n"
    "        for (var i = 0; i < garr.count; i += 2) gv[garr[i]] = garr[i + 1];\n"
    "\n"
    "        return %[\n"
    "            \"storyId\" => storyId,\n"
    "            \"storyTitle\" => storyTitle,\n"
    "            \"cursor\" => cursor,\n"
    "            \"state\" => state,\n"
    "            \"localVars\" => lv,\n"
    "            \"globalVars\" => gv\n"
    "        ];\n"
    "    }\n"
    "\n"
    "    function importState(snap) {\n"
    "        if (typeof snap != \"Object\" || snap === void) return false;\n"
    "        cursor = int(snap.cursor);\n"
    "        if (varMgr !== void) {\n"
    "            varMgr.importState(snap);\n"
    "            localVars = varMgr.localVars;\n"
    "            globalVars = varMgr.globalVars;\n"
    "        } else if (typeof snap.localVars == \"Object\" && snap.localVars !== void) {\n"
    "            localVars = %[];\n"
    "            var larr = [];\n"
    "            larr.assign(snap.localVars);\n"
    "            for (var i = 0; i < larr.count; i += 2) localVars[larr[i]] = larr[i + 1];\n"
    "        }\n"
    "        if (typeof snap.globalVars == \"Object\" && snap.globalVars !== void) {\n"
    "            var garr = [];\n"
    "            garr.assign(snap.globalVars);\n"
    "            for (var i = 0; i < garr.count; i += 2) globalVars[garr[i]] = garr[i + 1];\n"
    "        }\n"
    "        _setState(typeof snap.state == \"String\" ? snap.state : \"waiting\");\n"
    "        return true;\n"
    "    }",
    "    // Snapshot contract for Phase 4 Step 5 SaveManager.tjs\n"
    "    function exportState() {\n"
    "        var lv = %[];\n"
    "        var larr = [];\n"
    "        larr.assign(localVars);\n"
    "        for (var i = 0; i < larr.count; i += 2) lv[larr[i]] = larr[i + 1];\n"
    "\n"
    "        var gv = %[];\n"
    "        var garr = [];\n"
    "        garr.assign(globalVars);\n"
    "        for (var i = 0; i < garr.count; i += 2) gv[garr[i]] = garr[i + 1];\n"
    "\n"
    "        return %[\n"
    "            \"storyId\" => storyId,\n"
    "            \"storyTitle\" => storyTitle,\n"
    "            \"storyBaseDir\" => storyBaseDir,\n"
    "            \"cursor\" => cursor,\n"
    "            \"state\" => state,\n"
    "            \"localVars\" => lv,\n"
    "            \"globalVars\" => gv\n"
    "        ];\n"
    "    }\n"
    "\n"
    "    function importState(snap) {\n"
    "        if (typeof snap != \"Object\" || snap === void) return false;\n"
    "        var targetCursor = (typeof snap.cursor != \"undefined\") ? int(snap.cursor) : -1;\n"
    "        if (script.count > 0 && (targetCursor < 0 || targetCursor >= script.count)) {\n"
    "            _log(\"ERROR\", \"importState rejected out-of-range cursor: \" + targetCursor);\n"
    "            return false;\n"
    "        }\n"
    "        // Clear transient choice/wait/burst state before applying snapshot\n"
    "        pendingChoice = void;\n"
    "        choiceWaitId = \"\";\n"
    "        choiceSelecting = false;\n"
    "        endingInfo = void;\n"
    "        lastWaitNode = void;\n"
    "        inBurst = false;\n"
    "        pausedFromState = \"running\";\n"
    "        if (waitManager !== void && typeof waitManager.cancelAll == \"Object\") {\n"
    "            waitManager.cancelAll(\"load_state\");\n"
    "        }\n"
    "        cursor = targetCursor;\n"
    "        if (varMgr !== void) {\n"
    "            varMgr.importState(snap);\n"
    "            localVars = varMgr.localVars;\n"
    "            globalVars = varMgr.globalVars;\n"
    "        } else {\n"
    "            localVars = %[];\n"
    "            globalVars = %[];\n"
    "            if (typeof snap.localVars == \"Object\" && snap.localVars !== void) {\n"
    "                var larr = [];\n"
    "                larr.assign(snap.localVars);\n"
    "                for (var i = 0; i < larr.count; i += 2) localVars[larr[i]] = larr[i + 1];\n"
    "            }\n"
    "            if (typeof snap.globalVars == \"Object\" && snap.globalVars !== void) {\n"
    "                var garr = [];\n"
    "                garr.assign(snap.globalVars);\n"
    "                for (var j = 0; j < garr.count; j += 2) globalVars[garr[j]] = garr[j + 1];\n"
    "            }\n"
    "        }\n"
    "        var st = (typeof snap.state == \"String\" && snap.state != \"\") ? snap.state : \"waiting\";\n"
    "        if (st == \"paused\") st = \"waiting\";\n"
    "        _setState(st);\n"
    "        _log(\"INFO\", \"Imported state: cursor=\" + cursor + \" state=\" + state);\n"
    "        return true;\n"
    "    }\n"
    "\n"
    "    // Re-enter waiting UI/state for current node after loading a snapshot\n"
    "    function restoreWaitNodeIfNeeded() {\n"
    "        if (cursor < 0 || cursor >= script.count) return false;\n"
    "        var node = script[cursor];\n"
    "        if (typeof node != \"Object\" || node === void || typeof node.type != \"String\") return false;\n"
    "        if (node.type == \"choice\") {\n"
    "            _setState(\"waiting\");\n"
    "            handleChoice(this, node);\n"
    "            return true;\n"
    "        } else if (node.type == \"say\" || node.type == \"narrate\") {\n"
    "            lastWaitNode = node;\n"
    "            _setState(\"waiting\");\n"
    "            return true;\n"
    "        }\n"
    "        return false;\n"
    "    }",
    "StoryEngine.exportState/importState",
)
write_tjs("StoryEngine.tjs", s)

# 3. SceneManager.tjs
s = read_tjs("SceneManager.tjs")
s = replace_exact(
    s,
    "    var currentSrc = \"\";\n"
    "    var currentIsCg = false;\n"
    "    var switchCount = 0;\n"
    "    var transitionCount = 0;",
    "    var currentSrc = \"\";\n"
    "    var currentSource = \"\";\n"
    "    var currentDiff = \"\";\n"
    "    var currentFit = \"cover\";\n"
    "    var currentColor = 0xFF000000;\n"
    "    var currentIsCg = false;\n"
    "    var fxVisible = false;\n"
    "    var fxOpacity = 0;\n"
    "    var fxColor = 0x000000;\n"
    "    var switchCount = 0;\n"
    "    var transitionCount = 0;",
    "SceneManager fields",
)
s = replace_exact(
    s,
    "        if (transEffect == \"fade_in\") {\n"
    "            var opIn = int(Math.round(255.0 * (1.0 - e)));\n"
    "            adapter.setLayerOpacity(fxId, opIn);\n"
    "            adapter.setLayerVisible(fxId, opIn > 0);\n"
    "        } else if (transEffect == \"fade_out\") {\n"
    "            var opOut = int(Math.round(255.0 * e));\n"
    "            adapter.setLayerOpacity(fxId, opOut);\n"
    "            adapter.setLayerVisible(fxId, true);\n",
    "        if (transEffect == \"fade_in\") {\n"
    "            var opIn = int(Math.round(255.0 * (1.0 - e)));\n"
    "            fxOpacity = opIn; fxVisible = (opIn > 0);\n"
    "            adapter.setLayerOpacity(fxId, opIn);\n"
    "            adapter.setLayerVisible(fxId, opIn > 0);\n"
    "        } else if (transEffect == \"fade_out\") {\n"
    "            var opOut = int(Math.round(255.0 * e));\n"
    "            fxOpacity = opOut; fxVisible = true;\n"
    "            adapter.setLayerOpacity(fxId, opOut);\n"
    "            adapter.setLayerVisible(fxId, true);\n",
    "SceneManager._applyVisualProgress fade",
)
s = replace_exact(
    s,
    "            var opFl = int(Math.round(255.0 * f));\n"
    "            adapter.setLayerOpacity(fxId, opFl);\n"
    "            adapter.setLayerVisible(fxId, opFl > 0);",
    "            var opFl = int(Math.round(255.0 * f));\n"
    "            fxOpacity = opFl; fxVisible = (opFl > 0);\n"
    "            adapter.setLayerOpacity(fxId, opFl);\n"
    "            adapter.setLayerVisible(fxId, opFl > 0);",
    "SceneManager._applyVisualProgress flash",
)
s = replace_exact(
    s,
    "        if (snapToEnd) {\n"
    "            if (eff == \"fade_in\" || eff == \"flash\") {\n"
    "                adapter.setLayerOpacity(fxId, 0);\n"
    "                adapter.setLayerVisible(fxId, false);\n"
    "            } else if (eff == \"fade_out\") {\n"
    "                adapter.setLayerOpacity(fxId, 255);\n"
    "                adapter.setLayerVisible(fxId, true);\n",
    "        if (snapToEnd) {\n"
    "            if (eff == \"fade_in\" || eff == \"flash\") {\n"
    "                fxOpacity = 0; fxVisible = false;\n"
    "                adapter.setLayerOpacity(fxId, 0);\n"
    "                adapter.setLayerVisible(fxId, false);\n"
    "            } else if (eff == \"fade_out\") {\n"
    "                fxOpacity = 255; fxVisible = true;\n"
    "                adapter.setLayerOpacity(fxId, 255);\n"
    "                adapter.setLayerVisible(fxId, true);\n",
    "SceneManager.interruptTransition fx",
)
s = replace_exact(
    s,
    "        if (eff == \"fade_in\" || eff == \"fade_out\" || eff == \"flash\") {\n"
    "            adapter.fillLayerRect(fxId, 0, 0, adapter.width, adapter.height, (0xFF000000 | transColor));",
    "        if (eff == \"fade_in\" || eff == \"fade_out\" || eff == \"flash\") {\n"
    "            fxColor = (transColor & 0xFFFFFF);\n"
    "            adapter.fillLayerRect(fxId, 0, 0, adapter.width, adapter.height, (0xFF000000 | fxColor));",
    "SceneManager.startTransition fxColor",
)
s = replace_exact(
    s,
    "        currentSrc = node.src;\n"
    "        currentIsCg = (typeof node.isCg != \"undefined\" && node.isCg);\n"
    "        switchCount++;",
    "        currentSrc = node.src;\n"
    "        currentSource = isOrig ? \"original\" : \"custom\";\n"
    "        currentDiff = (typeof node.diff == \"String\") ? node.diff : \"\";\n"
    "        currentFit = (typeof node.fit == \"String\" && node.fit != \"\") ? node.fit : \"cover\";\n"
    "        currentIsCg = (typeof node.isCg != \"undefined\" && node.isCg);\n"
    "        switchCount++;",
    "SceneManager._loadImageIntoFront track",
)
s = replace_exact(
    s,
    "        currentSrc = \"color:\" + \"%08x\".sprintf(colorVal);\n"
    "        currentIsCg = false;\n"
    "        switchCount++;",
    "        currentSrc = \"color:\" + \"%08x\".sprintf(colorVal);\n"
    "        currentSource = \"color\";\n"
    "        currentDiff = \"\";\n"
    "        currentFit = \"cover\";\n"
    "        currentColor = colorVal;\n"
    "        currentIsCg = false;\n"
    "        switchCount++;",
    "SceneManager.setBackgroundColor track",
)
s = replace_exact(
    s,
    "    function getState() {\n"
    "        return %[\n"
    "            \"currentSrc\" => currentSrc,\n"
    "            \"isCg\" => currentIsCg,\n"
    "            \"switchCount\" => switchCount,\n"
    "            \"transitionCount\" => transitionCount,\n"
    "            \"inTransition\" => inTransition,\n"
    "            \"transEffect\" => transEffect,\n"
    "            \"transPaused\" => transPaused\n"
    "        ];\n"
    "    }",
    "    function getState() {\n"
    "        return %[\n"
    "            \"currentSrc\" => currentSrc,\n"
    "            \"source\" => currentSource,\n"
    "            \"diff\" => currentDiff,\n"
    "            \"fit\" => currentFit,\n"
    "            \"isCg\" => currentIsCg,\n"
    "            \"fxVisible\" => fxVisible,\n"
    "            \"fxOpacity\" => fxOpacity,\n"
    "            \"fxColor\" => fxColor,\n"
    "            \"switchCount\" => switchCount,\n"
    "            \"transitionCount\" => transitionCount,\n"
    "            \"inTransition\" => inTransition,\n"
    "            \"transEffect\" => transEffect,\n"
    "            \"transPaused\" => transPaused\n"
    "        ];\n"
    "    }\n\n"
    "    function exportState() {\n"
    "        return %[\n"
    "            \"src\" => currentSrc,\n"
    "            \"source\" => currentSource,\n"
    "            \"diff\" => currentDiff,\n"
    "            \"fit\" => currentFit,\n"
    "            \"color\" => currentColor,\n"
    "            \"isCg\" => currentIsCg,\n"
    "            \"fxVisible\" => fxVisible,\n"
    "            \"fxOpacity\" => fxOpacity,\n"
    "            \"fxColor\" => fxColor\n"
    "        ];\n"
    "    }\n\n"
    "    function restoreState(snap, engine = void) {\n"
    "        if (!_ensureLayers()) return false;\n"
    "        if (typeof snap != \"Object\" || snap === void) return false;\n"
    "        if (inTransition) interruptTransition(true, false);\n"
    "        var src = (typeof snap.src == \"String\") ? snap.src : ((typeof snap.currentSrc == \"String\") ? snap.currentSrc : \"\");\n"
    "        var source = (typeof snap.source == \"String\") ? snap.source : \"\";\n"
    "        var diff = (typeof snap.diff == \"String\") ? snap.diff : \"\";\n"
    "        var fit = (typeof snap.fit == \"String\" && snap.fit != \"\") ? snap.fit : \"cover\";\n"
    "        var isCg = (typeof snap.isCg != \"undefined\" && snap.isCg) ? true : false;\n"
    "        try {\n"
    "            if (source == \"color\" || (src.length >= 6 && src.substring(0, 6) == \"color:\")) {\n"
    "                var col = (typeof snap.color != \"undefined\") ? int(snap.color) : 0xFF000000;\n"
    "                setBackgroundColor(col);\n"
    "            } else if (src != \"\") {\n"
    "                var node = %[ \"src\" => src, \"source\" => (source != \"\" ? source : \"original\"), \"diff\" => diff, \"fit\" => fit, \"isCg\" => isCg ];\n"
    "                _loadImageIntoFront(engine, node);\n"
    "                _promoteFrontToBack();\n"
    "            } else {\n"
    "                setBackgroundColor(0xFF000000);\n"
    "                currentSrc = \"\"; currentSource = \"\";\n"
    "            }\n"
    "            fxColor = (typeof snap.fxColor != \"undefined\") ? (int(snap.fxColor) & 0xFFFFFF) : 0x000000;\n"
    "            fxOpacity = (typeof snap.fxOpacity != \"undefined\") ? int(snap.fxOpacity) : 0;\n"
    "            fxVisible = (typeof snap.fxVisible != \"undefined\" && snap.fxVisible && fxOpacity > 0) ? true : false;\n"
    "            adapter.fillLayerRect(fxId, 0, 0, adapter.width, adapter.height, (0xFF000000 | fxColor));\n"
    "            adapter.setLayerOpacity(fxId, fxOpacity);\n"
    "            adapter.setLayerVisible(fxId, fxVisible);\n"
    "            _log(\"INFO\", \"Restored scene: src=\" + currentSrc + \" source=\" + currentSource + \" diff=\" + currentDiff + \" fxVis=\" + fxVisible + \" fxOp=\" + fxOpacity);\n"
    "            return true;\n"
    "        } catch (e) {\n"
    "            _log(\"ERROR\", \"restoreState failed: \" + e.message);\n"
    "            return false;\n"
    "        }\n"
    "    }",
    "SceneManager.exportState/restoreState",
)
s = replace_exact(
    s,
    "        currentSrc = \"\";\n"
    "        currentIsCg = false;",
    "        currentSrc = \"\";\n"
    "        currentSource = \"\";\n"
    "        currentDiff = \"\";\n"
    "        currentFit = \"cover\";\n"
    "        currentIsCg = false;\n"
    "        fxVisible = false;\n"
    "        fxOpacity = 0;\n"
    "        fxColor = 0x000000;",
    "SceneManager.clear",
)
write_tjs("SceneManager.tjs", s)

# 4. CharacterManager.tjs (also clean accidental double blank lines)
s = read_tjs("CharacterManager.tjs")
lines = s.split("\n")
# Check if it's double-spaced (every odd line blank)
blank_even = sum(1 for i in range(0, len(lines), 2) if lines[i].strip() == "")
blank_odd = sum(1 for i in range(1, len(lines), 2) if lines[i].strip() == "")
if blank_odd > len(lines) * 0.45 and blank_even < len(lines) * 0.15:
    s = "\n".join(lines[0::2])
    print("  [CLEAN] Collapsed double-spaced blank lines in CharacterManager.tjs")

s = replace_exact(
    s,
    "            \"characterId\" => charId,\n"
    "            \"displayName\" => _getDisplayName(engine, charId),\n"
    "            \"dress\" => \"default\",\n"
    "            \"expression\" => \"normal\",\n"
    "            \"image\" => \"\",",
    "            \"characterId\" => charId,\n"
    "            \"displayName\" => _getDisplayName(engine, charId),\n"
    "            \"source\" => \"custom\",\n"
    "            \"dress\" => \"default\",\n"
    "            \"expression\" => \"normal\",\n"
    "            \"diff\" => 1,\n"
    "            \"image\" => \"\",\n"
    "            \"explicitSrc\" => \"\",",
    "CharacterManager._ensureCharState",
)
s = replace_exact(
    s,
    "            if (!origAdapter.renderStandToLayer(layOrig, spec, st.scaleX, st.scaleY)) {\n"
    "                throw new Exception(origAdapter.lastError);\n"
    "            }\n"
    "            st.image = \"original:\" + spec.infoFile + \":\" + spec.costume + \":\" + spec.face;\n"
    "        } else {\n"
    "            var relImg = _resolveCharImage(engine, charId, st.dress, st.expression, explicitSrc);\n"
    "            if (relImg == \"\") {\n"
    "                throw new Exception(\"No image mapped for character '\" + charId + \"' dress=\" + st.dress + \" expr=\" + st.expression);\n"
    "            }\n"
    "            var fullImg = engine.resolveAssetPath(relImg);\n"
    "            if (fullImg === void) {\n"
    "                throw new Exception(\"Rejected unsafe character image path: \" + relImg);\n"
    "            }\n"
    "            if (!adapter.loadLayerImage(st.layerId, fullImg, st.scaleX, st.scaleY)) {\n"
    "                throw new Exception(adapter.lastError);\n"
    "            }\n"
    "            st.image = relImg;\n"
    "        }",
    "            if (!origAdapter.renderStandToLayer(layOrig, spec, st.scaleX, st.scaleY)) {\n"
    "                throw new Exception(origAdapter.lastError);\n"
    "            }\n"
    "            st.source = \"original\";\n"
    "            st.diff = spec.diff;\n"
    "            st.explicitSrc = \"\";\n"
    "            st.image = \"original:\" + spec.infoFile + \":\" + spec.costume + \":\" + spec.face;\n"
    "        } else {\n"
    "            var relImg = _resolveCharImage(engine, charId, st.dress, st.expression, explicitSrc);\n"
    "            if (relImg == \"\") {\n"
    "                throw new Exception(\"No image mapped for character '\" + charId + \"' dress=\" + st.dress + \" expr=\" + st.expression);\n"
    "            }\n"
    "            var fullImg = engine.resolveAssetPath(relImg);\n"
    "            if (fullImg === void) {\n"
    "                throw new Exception(\"Rejected unsafe character image path: \" + relImg);\n"
    "            }\n"
    "            if (!adapter.loadLayerImage(st.layerId, fullImg, st.scaleX, st.scaleY)) {\n"
    "                throw new Exception(adapter.lastError);\n"
    "            }\n"
    "            st.source = \"custom\";\n"
    "            st.explicitSrc = explicitSrc;\n"
    "            st.image = relImg;\n"
    "        }",
    "CharacterManager.handleCharacter track",
)
s = replace_exact(
    s,
    "            if (!origAdapter.renderStandToLayer(layOrig, spec, st.scaleX, st.scaleY)) {\n"
    "                throw new Exception(origAdapter.lastError);\n"
    "            }\n"
    "            st.image = \"original:\" + spec.infoFile + \":\" + spec.costume + \":\" + spec.face;\n"
    "        } else {\n"
    "            var relImg = _resolveCharImage(engine, charId, st.dress, st.expression, explicitSrc);\n"
    "            if (relImg == \"\") {\n"
    "                throw new Exception(\"No expression image for '\" + charId + \"' expr=\" + st.expression);\n"
    "            }\n"
    "            var fullImg = engine.resolveAssetPath(relImg);\n"
    "            if (fullImg === void) {\n"
    "                throw new Exception(\"Rejected unsafe expression path: \" + relImg);\n"
    "            }\n"
    "            if (!adapter.loadLayerImage(st.layerId, fullImg, st.scaleX, st.scaleY)) {\n"
    "                throw new Exception(adapter.lastError);\n"
    "            }\n"
    "            st.image = relImg;\n"
    "        }",
    "            if (!origAdapter.renderStandToLayer(layOrig, spec, st.scaleX, st.scaleY)) {\n"
    "                throw new Exception(origAdapter.lastError);\n"
    "            }\n"
    "            st.source = \"original\";\n"
    "            st.diff = spec.diff;\n"
    "            st.explicitSrc = \"\";\n"
    "            st.image = \"original:\" + spec.infoFile + \":\" + spec.costume + \":\" + spec.face;\n"
    "        } else {\n"
    "            var relImg = _resolveCharImage(engine, charId, st.dress, st.expression, explicitSrc);\n"
    "            if (relImg == \"\") {\n"
    "                throw new Exception(\"No expression image for '\" + charId + \"' expr=\" + st.expression);\n"
    "            }\n"
    "            var fullImg = engine.resolveAssetPath(relImg);\n"
    "            if (fullImg === void) {\n"
    "                throw new Exception(\"Rejected unsafe expression path: \" + relImg);\n"
    "            }\n"
    "            if (!adapter.loadLayerImage(st.layerId, fullImg, st.scaleX, st.scaleY)) {\n"
    "                throw new Exception(adapter.lastError);\n"
    "            }\n"
    "            st.source = \"custom\";\n"
    "            st.explicitSrc = explicitSrc;\n"
    "            st.image = relImg;\n"
    "        }",
    "CharacterManager.handleExpression track",
)
s = replace_exact(
    s,
    "    function getActiveCount() {",
    "    function exportState() {\n"
    "        var out = [];\n"
    "        var arr = [];\n"
    "        arr.assign(chars);\n"
    "        for (var i = 0; i < arr.count; i += 2) {\n"
    "            var st = arr[i + 1];\n"
    "            if (st === void) continue;\n"
    "            out.add(%[\n"
    "                \"characterId\" => st.characterId,\n"
    "                \"displayName\" => st.displayName,\n"
    "                \"source\" => (typeof st.source == \"String\" ? st.source : \"original\"),\n"
    "                \"dress\" => st.dress,\n"
    "                \"expression\" => st.expression,\n"
    "                \"diff\" => (typeof st.diff != \"undefined\" ? int(st.diff) : 1),\n"
    "                \"image\" => st.image,\n"
    "                \"explicitSrc\" => (typeof st.explicitSrc == \"String\" ? st.explicitSrc : \"\"),\n"
    "                \"positionX\" => st.positionX,\n"
    "                \"positionY\" => st.positionY,\n"
    "                \"scaleX\" => st.scaleX,\n"
    "                \"scaleY\" => st.scaleY,\n"
    "                \"opacity\" => st.opacity,\n"
    "                \"zIndex\" => st.zIndex,\n"
    "                \"visible\" => (st.visible ? true : false)\n"
    "            ]);\n"
    "        }\n"
    "        return out;\n"
    "    }\n\n"
    "    function restoreState(charList, engine = void) {\n"
    "        if (adapter === void || !adapter.ensureReady()) return false;\n"
    "        hideAll();\n"
    "        if (typeof charList != \"Object\" || charList === void || !(charList instanceof \"Array\")) {\n"
    "            return true;\n"
    "        }\n"
    "        for (var i = 0; i < charList.count; i++) {\n"
    "            var item = charList[i];\n"
    "            if (typeof item != \"Object\" || item === void) continue;\n"
    "            var cid = (typeof item.characterId == \"String\") ? item.characterId : \"\";\n"
    "            if (cid == \"\") continue;\n"
    "            var st = _ensureCharState(engine, cid);\n"
    "            _stopCharTimer(cid);\n"
    "            if (typeof item.displayName == \"String\" && item.displayName != \"\") st.displayName = item.displayName;\n"
    "            if (typeof item.source == \"String\" && item.source != \"\") st.source = item.source;\n"
    "            if (typeof item.dress == \"String\" && item.dress != \"\") st.dress = item.dress;\n"
    "            if (typeof item.expression == \"String\" && item.expression != \"\") st.expression = item.expression;\n"
    "            if (typeof item.diff != \"undefined\") st.diff = int(item.diff);\n"
    "            if (typeof item.explicitSrc == \"String\") st.explicitSrc = item.explicitSrc;\n"
    "            if (typeof item.positionX != \"undefined\") st.positionX = int(item.positionX);\n"
    "            if (typeof item.positionY != \"undefined\") st.positionY = int(item.positionY);\n"
    "            if (typeof item.scaleX != \"undefined\") st.scaleX = real(item.scaleX);\n"
    "            if (typeof item.scaleY != \"undefined\") st.scaleY = real(item.scaleY);\n"
    "            if (typeof item.opacity != \"undefined\") st.opacity = int(item.opacity);\n"
    "            if (typeof item.zIndex != \"undefined\") st.zIndex = int(item.zIndex);\n"
    "            var vis = (typeof item.visible != \"undefined\" && item.visible) ? true : false;\n"
    "            if (!vis) {\n"
    "                st.visible = false;\n"
    "                if (adapter.hasLayer(st.layerId)) adapter.setLayerVisible(st.layerId, false);\n"
    "                continue;\n"
    "            }\n"
    "            try {\n"
    "                if (!adapter.hasLayer(st.layerId)) {\n"
    "                    adapter.createLayer(st.layerId, zBase + int(st.zIndex));\n"
    "                }\n"
    "                var meta = (engine !== void && typeof engine.characters[cid] == \"Object\") ? engine.characters[cid] : void;\n"
    "                var isOrig = (st.source == \"original\" || (meta !== void && typeof meta.source == \"String\" && meta.source == \"original\"));\n"
    "                if (isOrig && st.explicitSrc == \"\") {\n"
    "                    var spec = _buildStandSpec(meta, st.dress, st.expression, %[ \"diff\" => st.diff ]);\n"
    "                    var layOrig = adapter.getLayer(st.layerId);\n"
    "                    if (!origAdapter.renderStandToLayer(layOrig, spec, st.scaleX, st.scaleY)) {\n"
    "                        throw new Exception(origAdapter.lastError);\n"
    "                    }\n"
    "                    st.image = \"original:\" + spec.infoFile + \":\" + spec.costume + \":\" + spec.face;\n"
    "                } else {\n"
    "                    var relImg = _resolveCharImage(engine, cid, st.dress, st.expression, st.explicitSrc);\n"
    "                    if (relImg == \"\") throw new Exception(\"Missing image for \" + cid);\n"
    "                    var fullImg = engine.resolveAssetPath(relImg);\n"
    "                    if (fullImg === void || !adapter.loadLayerImage(st.layerId, fullImg, st.scaleX, st.scaleY)) {\n"
    "                        throw new Exception(adapter.lastError);\n"
    "                    }\n"
    "                    st.image = relImg;\n"
    "                }\n"
    "                _applyPosition(st);\n"
    "                adapter.setLayerOpacity(st.layerId, st.opacity);\n"
    "                adapter.setLayerVisible(st.layerId, true);\n"
    "                st.visible = true;\n"
    "            } catch (e) {\n"
    "                _log(\"ERROR\", \"restoreState failed for '\" + cid + \"': \" + e.message);\n"
    "                st.visible = false;\n"
    "            }\n"
    "        }\n"
    "        _log(\"INFO\", \"Restored characters: active=\" + getActiveCount());\n"
    "        return true;\n"
    "    }\n\n"
    "    function getActiveCount() {",
    "CharacterManager.exportState/restoreState",
)
write_tjs("CharacterManager.tjs", s)

# 5. AudioManager.tjs
s = read_tjs("AudioManager.tjs")
s = replace_exact(
    s,
    "    var bgmSrc = \"\";\n"
    "    var bgmSource = \"original\";",
    "    var bgmSrc = \"\";\n"
    "    var bgmRawSrc = \"\";\n"
    "    var bgmSource = \"original\";",
    "AudioManager.bgmRawSrc field",
)
s = replace_exact(
    s,
    "        var volPct = (typeof opts.volume != \"undefined\") ? _clampPct(opts.volume) : 70;\n"
    "        var loopFlag = (typeof opts.loop != \"undefined\") ? (opts.loop ? true : false) : true;\n"
    "        var fadeInMs = (typeof opts.fadeIn != \"undefined\") ? int(opts.fadeIn) : 0;\n"
    "\n"
    "        // Avoid duplicate instance if identical BGM is already playing\n"
    "        if (bgmBuf !== void && isvalid bgmBuf && bgmSrc == path && bgmState == \"playing\") {\n"
    "            setBgmVolume(volPct, fadeInMs);\n"
    "            return true;\n"
    "        }",
    "        var volPct = (typeof opts.volume != \"undefined\") ? _clampPct(opts.volume) : 70;\n"
    "        var loopFlag = (typeof opts.loop != \"undefined\") ? (opts.loop ? true : false) : true;\n"
    "        var fadeInMs = (typeof opts.fadeIn != \"undefined\") ? int(opts.fadeIn) : 0;\n"
    "        var srcKind = (typeof opts.source == \"String\" && opts.source != \"\") ? opts.source : \"original\";\n"
    "        var rawSrc = (typeof opts.rawSrc == \"String\" && opts.rawSrc != \"\") ? opts.rawSrc : path;\n"
    "\n"
    "        // Avoid duplicate instance if identical BGM is already playing\n"
    "        if (bgmBuf !== void && isvalid bgmBuf && bgmSrc == path && bgmState == \"playing\") {\n"
    "            bgmSource = srcKind;\n"
    "            bgmRawSrc = rawSrc;\n"
    "            bgmLoop = loopFlag;\n"
    "            bgmBuf.looping = loopFlag;\n"
    "            setBgmVolume(volPct, fadeInMs);\n"
    "            return true;\n"
    "        }",
    "AudioManager.playBgm source/rawSrc",
)
s = replace_exact(
    s,
    "            bgmSrc = path;\n"
    "            bgmLoop = loopFlag;",
    "            bgmSrc = path;\n"
    "            bgmRawSrc = rawSrc;\n"
    "            bgmSource = srcKind;\n"
    "            bgmLoop = loopFlag;",
    "AudioManager.playBgm assign source",
)
s = replace_exact(
    s,
    "        var volPct = (typeof opts.volume != \"undefined\") ? _clampPct(opts.volume) : bgmVolPct;\n"
    "        var loopFlag = (typeof opts.loop != \"undefined\") ? (opts.loop ? true : false) : true;\n"
    "        if (fadeMs <= 0 || bgmBuf === void || !isvalid bgmBuf || bgmState != \"playing\") {\n"
    "            return playBgm(newPath, %[ \"volume\" => volPct, \"loop\" => loopFlag, \"fadeIn\" => fadeMs ]);\n"
    "        }",
    "        var volPct = (typeof opts.volume != \"undefined\") ? _clampPct(opts.volume) : bgmVolPct;\n"
    "        var loopFlag = (typeof opts.loop != \"undefined\") ? (opts.loop ? true : false) : true;\n"
    "        var srcKind = (typeof opts.source == \"String\" && opts.source != \"\") ? opts.source : \"original\";\n"
    "        var rawSrc = (typeof opts.rawSrc == \"String\" && opts.rawSrc != \"\") ? opts.rawSrc : newPath;\n"
    "        if (fadeMs <= 0 || bgmBuf === void || !isvalid bgmBuf || bgmState != \"playing\") {\n"
    "            return playBgm(newPath, %[ \"volume\" => volPct, \"loop\" => loopFlag, \"fadeIn\" => fadeMs, \"source\" => srcKind, \"rawSrc\" => rawSrc ]);\n"
    "        }",
    "AudioManager.switchBgm source/rawSrc",
)
s = replace_exact(
    s,
    "            bgmSrc = newPath;\n"
    "            bgmLoop = loopFlag;",
    "            bgmSrc = newPath;\n"
    "            bgmRawSrc = rawSrc;\n"
    "            bgmSource = srcKind;\n"
    "            bgmLoop = loopFlag;",
    "AudioManager.switchBgm assign source",
)
s = replace_exact(
    s,
    "            lastVoiceSpec = %[ \"src\" => path, \"character\" => chName, \"volume\" => volPct ];",
    "            var vSrcKind = (typeof opts.source == \"String\" && opts.source != \"\") ? opts.source : \"original\";\n"
    "            var vRaw = (typeof opts.rawSrc == \"String\" && opts.rawSrc != \"\") ? opts.rawSrc : path;\n"
    "            lastVoiceSpec = %[ \"src\" => path, \"rawSrc\" => vRaw, \"source\" => vSrcKind, \"character\" => chName, \"volume\" => volPct ];",
    "AudioManager.playVoice lastVoiceSpec",
)
s = replace_exact(
    s,
    "        return playVoice(lastVoiceSpec.src, %[\n"
    "            \"character\" => lastVoiceSpec.character,\n"
    "            \"volume\" => lastVoiceSpec.volume\n"
    "        ]);",
    "        return playVoice(lastVoiceSpec.src, %[\n"
    "            \"character\" => lastVoiceSpec.character,\n"
    "            \"volume\" => lastVoiceSpec.volume,\n"
    "            \"source\" => lastVoiceSpec.source,\n"
    "            \"rawSrc\" => lastVoiceSpec.rawSrc\n"
    "        ]);",
    "AudioManager.replayLastVoice",
)
s = replace_exact(
    s,
    "        var opts = %[\n"
    "            \"volume\" => (typeof node.volume != \"undefined\") ? int(node.volume) : 70,\n"
    "            \"loop\" => (typeof node.loop != \"undefined\") ? (node.loop ? true : false) : true,\n"
    "            \"fadeIn\" => fadeIn\n"
    "        ];",
    "        var opts = %[\n"
    "            \"volume\" => (typeof node.volume != \"undefined\") ? int(node.volume) : 70,\n"
    "            \"loop\" => (typeof node.loop != \"undefined\") ? (node.loop ? true : false) : true,\n"
    "            \"fadeIn\" => fadeIn,\n"
    "            \"source\" => source,\n"
    "            \"rawSrc\" => node.src\n"
    "        ];",
    "AudioManager.handleAudio opts",
)
s = replace_exact(
    s,
    "        var opts = %[\n"
    "            \"character\" => (typeof node.character == \"String\") ? node.character : \"\",\n"
    "            \"volume\" => (typeof node.volume != \"undefined\") ? int(node.volume) : 100\n"
    "        ];",
    "        var opts = %[\n"
    "            \"character\" => (typeof node.character == \"String\") ? node.character : \"\",\n"
    "            \"volume\" => (typeof node.volume != \"undefined\") ? int(node.volume) : 100,\n"
    "            \"source\" => source,\n"
    "            \"rawSrc\" => node.src\n"
    "        ];",
    "AudioManager.handleVoice opts",
)
s = replace_exact(
    s,
    "    function stopAll() {",
    "    function exportState() {\n"
    "        var lv = void;\n"
    "        if (lastVoiceSpec !== void) {\n"
    "            lv = %[\n"
    "                \"src\" => lastVoiceSpec.src,\n"
    "                \"rawSrc\" => (typeof lastVoiceSpec.rawSrc == \"String\" ? lastVoiceSpec.rawSrc : lastVoiceSpec.src),\n"
    "                \"source\" => (typeof lastVoiceSpec.source == \"String\" ? lastVoiceSpec.source : \"original\"),\n"
    "                \"character\" => lastVoiceSpec.character,\n"
    "                \"volume\" => lastVoiceSpec.volume\n"
    "            ];\n"
    "        }\n"
    "        return %[\n"
    "            \"bgm\" => %[\n"
    "                \"state\" => bgmState,\n"
    "                \"src\" => bgmSrc,\n"
    "                \"rawSrc\" => (bgmRawSrc != \"\" ? bgmRawSrc : bgmSrc),\n"
    "                \"source\" => bgmSource,\n"
    "                \"volume\" => bgmVolPct,\n"
    "                \"loop\" => (bgmLoop ? true : false)\n"
    "            ],\n"
    "            \"voiceState\" => voiceState,\n"
    "            \"lastVoice\" => lv\n"
    "        ];\n"
    "    }\n\n"
    "    function restoreState(snap, engine = void) {\n"
    "        if (typeof snap != \"Object\" || snap === void) return false;\n"
    "        stopAllSe();\n"
    "        stopVoice(false);\n"
    "        if (typeof snap.lastVoice == \"Object\" && snap.lastVoice !== void) {\n"
    "            var lvs = snap.lastVoice;\n"
    "            var vRaw = (typeof lvs.rawSrc == \"String\" && lvs.rawSrc != \"\") ? lvs.rawSrc : lvs.src;\n"
    "            var vSrcKind = (typeof lvs.source == \"String\" && lvs.source != \"\") ? lvs.source : \"original\";\n"
    "            var vp = _resolveAudioPath(engine, vRaw, vSrcKind);\n"
    "            if (vp !== void) {\n"
    "                lastVoiceSpec = %[\n"
    "                    \"src\" => vp,\n"
    "                    \"rawSrc\" => vRaw,\n"
    "                    \"source\" => vSrcKind,\n"
    "                    \"character\" => (typeof lvs.character == \"String\" ? lvs.character : \"\"),\n"
    "                    \"volume\" => (typeof lvs.volume != \"undefined\" ? _clampPct(lvs.volume) : 100)\n"
    "                ];\n"
    "                voiceSrc = vp;\n"
    "                voiceCharacter = lastVoiceSpec.character;\n"
    "            }\n"
    "        } else {\n"
    "            lastVoiceSpec = void;\n"
    "            voiceSrc = \"\";\n"
    "            voiceCharacter = \"\";\n"
    "        }\n"
    "        voiceState = \"stopped\";\n"
    "        var b = snap.bgm;\n"
    "        if (typeof b == \"Object\" && b !== void) {\n"
    "            var bSt = (typeof b.state == \"String\") ? b.state : \"stopped\";\n"
    "            var bRaw = (typeof b.rawSrc == \"String\" && b.rawSrc != \"\") ? b.rawSrc : ((typeof b.src == \"String\") ? b.src : \"\");\n"
    "            var bSrcKind = (typeof b.source == \"String\" && b.source != \"\") ? b.source : \"original\";\n"
    "            var bVol = (typeof b.volume != \"undefined\") ? _clampPct(b.volume) : 70;\n"
    "            var bLoop = (typeof b.loop != \"undefined\") ? (b.loop ? true : false) : true;\n"
    "            bgmVolPct = bVol;\n"
    "            bgmLoop = bLoop;\n"
    "            bgmSource = bSrcKind;\n"
    "            bgmRawSrc = bRaw;\n"
    "            if ((bSt == \"playing\" || bSt == \"paused\") && bRaw != \"\") {\n"
    "                var bp = _resolveAudioPath(engine, bRaw, bSrcKind);\n"
    "                if (bp !== void) {\n"
    "                    playBgm(bp, %[ \"volume\" => bVol, \"loop\" => bLoop, \"fadeIn\" => 0, \"source\" => bSrcKind, \"rawSrc\" => bRaw ]);\n"
    "                    if (bSt == \"paused\") pauseBgm();\n"
    "                } else {\n"
    "                    stopBgm(0, void);\n"
    "                }\n"
    "            } else {\n"
    "                stopBgm(0, void);\n"
    "                bgmSrc = \"\";\n"
    "            }\n"
    "        } else {\n"
    "            stopBgm(0, void);\n"
    "        }\n"
    "        _log(\"INFO\", \"Restored audio: bgmState=\" + bgmState + \" bgmSrc=\" + bgmRawSrc + \" vol=\" + bgmVolPct + \"%\");\n"
    "        return true;\n"
    "    }\n\n"
    "    function stopAll() {",
    "AudioManager.exportState/restoreState",
)
write_tjs("AudioManager.tjs", s)

# 6. DialogueManager.tjs
s = read_tjs("DialogueManager.tjs")
s = replace_exact(
    s,
    "    var currentSpeaker = \"\";\n"
    "    var fullText = \"\";",
    "    var currentSpeaker = \"\";\n"
    "    var currentCharId = \"\";\n"
    "    var currentVoice = \"\";\n"
    "    var currentVoiceSource = \"\";\n"
    "    var fullText = \"\";",
    "DialogueManager fields",
)
s = replace_exact(
    s,
    "    function _recordHistory(speaker, text, nar) {\n"
    "        history.add(%[\n"
    "            \"speaker\" => speaker,\n"
    "            \"text\" => text,\n"
    "            \"isNarration\" => nar\n"
    "        ]);\n"
    "        if (history.count > maxHistory) history.erase(0);\n"
    "    }",
    "    function _recordHistory(speaker, text, nar, charId = \"\", voice = \"\", voiceSource = \"\") {\n"
    "        history.add(%[\n"
    "            \"speaker\" => speaker,\n"
    "            \"text\" => text,\n"
    "            \"isNarration\" => (nar ? true : false),\n"
    "            \"charId\" => (typeof charId == \"String\" ? charId : \"\"),\n"
    "            \"voice\" => (typeof voice == \"String\" ? voice : \"\"),\n"
    "            \"voiceSource\" => (typeof voiceSource == \"String\" ? voiceSource : \"\")\n"
    "        ]);\n"
    "        if (history.count > maxHistory) history.erase(0);\n"
    "    }",
    "DialogueManager._recordHistory",
)
s = replace_exact(
    s,
    "    function _startMessage(engine, speaker, text, nar, speedMs) {\n"
    "        _stopTimer();\n"
    "        currentEngine = engine;\n"
    "        currentSpeaker = speaker;\n"
    "        fullText = text;\n"
    "        isNarration = nar;\n"
    "        active = true;\n"
    "        paused = false;\n"
    "        _recordHistory(speaker, text, nar);",
    "    function _startMessage(engine, speaker, text, nar, speedMs, charId = \"\", voice = \"\", voiceSource = \"\") {\n"
    "        _stopTimer();\n"
    "        currentEngine = engine;\n"
    "        currentSpeaker = speaker;\n"
    "        currentCharId = (typeof charId == \"String\") ? charId : \"\";\n"
    "        currentVoice = (typeof voice == \"String\") ? voice : \"\";\n"
    "        currentVoiceSource = (typeof voiceSource == \"String\") ? voiceSource : \"\";\n"
    "        fullText = text;\n"
    "        isNarration = nar;\n"
    "        active = true;\n"
    "        paused = false;\n"
    "        _recordHistory(speaker, text, nar, currentCharId, currentVoice, currentVoiceSource);",
    "DialogueManager._startMessage",
)
s = replace_exact(
    s,
    "        // Optional voice bound directly to say node (allows advancing before voice finishes!)\n"
    "        if (audioMgr !== void && typeof node.voice == \"String\" && node.voice != \"\") {\n"
    "            var vSrc = (typeof node.voiceSource == \"String\") ? node.voiceSource : \"original\";\n"
    "            var vp = (vSrc == \"original\") ? engine.resolveOriginalStorage(node.voice) : engine.resolveAssetPath(node.voice);\n"
    "            if (vp !== void) audioMgr.playVoice(vp, %[ \"character\" => (typeof node.charId == \"String\" ? node.charId : sp) ]);\n"
    "        }\n"
    "        var spd = (typeof node.speed != \"undefined\") ? int(node.speed) : defaultSpeedMs;\n"
    "        return _startMessage(engine, sp, node.text, false, spd);",
    "        var cid = (typeof node.charId == \"String\") ? node.charId : \"\";\n"
    "        var vName = (typeof node.voice == \"String\") ? node.voice : \"\";\n"
    "        var vSrc = (typeof node.voiceSource == \"String\" && node.voiceSource != \"\") ? node.voiceSource : \"original\";\n"
    "        // Optional voice bound directly to say node (allows advancing before voice finishes!)\n"
    "        if (audioMgr !== void && vName != \"\") {\n"
    "            var vp = (vSrc == \"original\") ? engine.resolveOriginalStorage(vName) : engine.resolveAssetPath(vName);\n"
    "            if (vp !== void) audioMgr.playVoice(vp, %[ \"character\" => (cid != \"\" ? cid : sp), \"source\" => vSrc, \"rawSrc\" => vName ]);\n"
    "        }\n"
    "        var spd = (typeof node.speed != \"undefined\") ? int(node.speed) : defaultSpeedMs;\n"
    "        return _startMessage(engine, sp, node.text, false, spd, cid, vName, (vName != \"\" ? vSrc : \"\"));",
    "DialogueManager.handleSay",
)
s = replace_exact(
    s,
    "    function getState() {",
    "    function exportHistory() {\n"
    "        var out = [];\n"
    "        for (var i = 0; i < history.count; i++) {\n"
    "            var h = history[i];\n"
    "            if (typeof h != \"Object\" || h === void) continue;\n"
    "            out.add(%[\n"
    "                \"speaker\" => (typeof h.speaker == \"String\" ? h.speaker : \"\"),\n"
    "                \"text\" => (typeof h.text == \"String\" ? h.text : \"\"),\n"
    "                \"isNarration\" => (typeof h.isNarration != \"undefined\" && h.isNarration) ? true : false,\n"
    "                \"charId\" => (typeof h.charId == \"String\" ? h.charId : \"\"),\n"
    "                \"voice\" => (typeof h.voice == \"String\" ? h.voice : \"\"),\n"
    "                \"voiceSource\" => (typeof h.voiceSource == \"String\" ? h.voiceSource : \"\")\n"
    "            ]);\n"
    "        }\n"
    "        return out;\n"
    "    }\n\n"
    "    function importHistory(arr) {\n"
    "        history = [];\n"
    "        if (typeof arr != \"Object\" || arr === void || !(arr instanceof \"Array\")) return false;\n"
    "        for (var i = 0; i < arr.count; i++) {\n"
    "            var h = arr[i];\n"
    "            if (typeof h != \"Object\" || h === void) continue;\n"
    "            history.add(%[\n"
    "                \"speaker\" => (typeof h.speaker == \"String\" ? h.speaker : \"\"),\n"
    "                \"text\" => (typeof h.text == \"String\" ? h.text : \"\"),\n"
    "                \"isNarration\" => (typeof h.isNarration != \"undefined\" && h.isNarration) ? true : false,\n"
    "                \"charId\" => (typeof h.charId == \"String\" ? h.charId : \"\"),\n"
    "                \"voice\" => (typeof h.voice == \"String\" ? h.voice : \"\"),\n"
    "                \"voiceSource\" => (typeof h.voiceSource == \"String\" ? h.voiceSource : \"\")\n"
    "            ]);\n"
    "            if (history.count > maxHistory) history.erase(0);\n"
    "        }\n"
    "        return true;\n"
    "    }\n\n"
    "    function exportState() {\n"
    "        return %[\n"
    "            \"active\" => (active ? true : false),\n"
    "            \"isNarration\" => (isNarration ? true : false),\n"
    "            \"speaker\" => currentSpeaker,\n"
    "            \"charId\" => currentCharId,\n"
    "            \"fullText\" => fullText,\n"
    "            \"typingComplete\" => (typingComplete ? true : false),\n"
    "            \"voice\" => currentVoice,\n"
    "            \"voiceSource\" => currentVoiceSource\n"
    "        ];\n"
    "    }\n\n"
    "    // Restore dialogue display & Backlog WITHOUT duplicating the current entry in history!\n"
    "    function restoreState(snap, engine = void, historyArr = void) {\n"
    "        _stopTimer();\n"
    "        if (historyArr !== void) importHistory(historyArr);\n"
    "        paused = false;\n"
    "        if (typeof snap != \"Object\" || snap === void || !(typeof snap.active != \"undefined\" && snap.active)) {\n"
    "            active = false;\n"
    "            currentEngine = void;\n"
    "            typingComplete = false;\n"
    "            shownChars = 0;\n"
    "            fullText = \"\";\n"
    "            currentSpeaker = \"\";\n"
    "            currentCharId = \"\";\n"
    "            currentVoice = \"\";\n"
    "            currentVoiceSource = \"\";\n"
    "            hide();\n"
    "            return true;\n"
    "        }\n"
    "        currentEngine = engine;\n"
    "        currentSpeaker = (typeof snap.speaker == \"String\") ? snap.speaker : \"\";\n"
    "        currentCharId = (typeof snap.charId == \"String\") ? snap.charId : \"\";\n"
    "        currentVoice = (typeof snap.voice == \"String\") ? snap.voice : \"\";\n"
    "        currentVoiceSource = (typeof snap.voiceSource == \"String\") ? snap.voiceSource : \"\";\n"
    "        isNarration = (typeof snap.isNarration != \"undefined\" && snap.isNarration) ? true : false;\n"
    "        fullText = (typeof snap.fullText == \"String\") ? snap.fullText : \"\";\n"
    "        shownChars = fullText.length;\n"
    "        typingComplete = true;\n"
    "        active = true;\n"
    "        _renderNow();\n"
    "        _log(\"INFO\", \"Restored dialogue (no duplicate history): speaker='\" + currentSpeaker + \"' history=\" + history.count);\n"
    "        return true;\n"
    "    }\n\n"
    "    function getState() {",
    "DialogueManager.exportHistory/importHistory/exportState/restoreState",
)
write_tjs("DialogueManager.tjs", s)
print("ALL 6 ENGINE MODULES PATCHED SUCCESSFULLY.")
