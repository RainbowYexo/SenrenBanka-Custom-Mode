#!/usr/bin/env python3
"""Apply minimal backwards-compatible original-asset patches to engine modules (preserving UTF-16LE BOM)."""
from pathlib import Path

ROOT = Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod")

def patch_utf16(rel_path: str, replacements: list[tuple[str, str]]):
    p = ROOT / rel_path
    raw = p.read_bytes()
    assert raw[:2] == b"\xff\xfe", f"{p} is missing UTF-16LE BOM!"
    txt = raw.decode("utf-16")
    for idx, (old, new) in enumerate(replacements):
        cnt = txt.count(old)
        assert cnt == 1, f"{rel_path} replacement #{idx} expected 1 match, got {cnt}:\n{old[:120]}"
        txt = txt.replace(old, new, 1)
    p.write_text(txt, encoding="utf-16")
    print(f"Patched {rel_path} ({len(replacements)} change(s), UTF-16LE BOM OK)")

# 1. StoryEngine.tjs: add resolveOriginalStorage(storagePath)
patch_utf16("engine/StoryEngine.tjs", [
    (
        "        return storyBaseDir + norm;\n    }\n",
        "        return storyBaseDir + norm;\n    }\n\n"
        "    // Safe read-only resolver for already-mounted official XP3 virtual storage paths.\n"
        "    function resolveOriginalStorage(storagePath) {\n"
        "        if (typeof storagePath != \"String\" || storagePath == \"\") return void;\n"
        "        var norm = _normSlash(storagePath);\n"
        "        if (norm.indexOf(\"..\") >= 0 || norm.indexOf(\":\") >= 0 || norm.charAt(0) == \"/\") {\n"
        "            _log(\"ERROR\", \"Blocked unsafe original storage path: \" + storagePath);\n"
        "            recordError(\"Unsafe original storage path rejected: \" + storagePath);\n"
        "            return void;\n"
        "        }\n"
        "        if (!Storages.isExistentStorage(norm)) {\n"
        "            _log(\"ERROR\", \"Original storage not found: \" + norm);\n"
        "            recordError(\"Original storage not found: \" + norm);\n"
        "            return void;\n"
        "        }\n"
        "        return norm;\n"
        "    }\n"
    )
])

# 2. RenderAdapter.tjs: allow .tlg / .pimg and add loadOriginalImage helper
patch_utf16("engine/RenderAdapter.tjs", [
    (
        '        return (ext == ".png" || ext == ".jpg" || ext == ".jpeg");',
        '        return (ext == ".png" || ext == ".jpg" || ext == ".jpeg" || ext == ".tlg" || ext == ".pimg");'
    ),
    (
        "    function setLayerPos(id, x, y) {",
        "    function loadOriginalImage(id, storagePath, scaleX = 1.0, scaleY = 1.0) {\n"
        "        return loadLayerImage(id, storagePath, scaleX, scaleY);\n"
        "    }\n\n"
        "    function setLayerPos(id, x, y) {"
    )
])

# 3. SceneManager.tjs: support node.source == "original" (PNG BGs + PNG/.pimg CGs via OriginalAssetAdapter)
patch_utf16("engine/SceneManager.tjs", [
    (
        "    var adapter = void;\n    var logger = void;",
        "    var adapter = void;\n    var origAdapter = void;\n    var logger = void;"
    ),
    (
        "    function _SCMSceneManager(renderAdapter, logObj = void) {\n        adapter = renderAdapter;\n        logger = logObj;\n    }",
        "    function _SCMSceneManager(renderAdapter, logObj = void, originalAdapter = void) {\n"
        "        adapter = renderAdapter;\n"
        "        logger = logObj;\n"
        "        if (originalAdapter !== void) {\n"
        "            origAdapter = originalAdapter;\n"
        "        } else if (typeof global.SenrenCustomMod != \"undefined\" &&\n"
        "                   global.SenrenCustomMod !== void &&\n"
        "                   typeof global.SenrenCustomMod.OriginalAssetAdapterClass == \"Object\") {\n"
        "            origAdapter = new global.SenrenCustomMod.OriginalAssetAdapterClass(logObj);\n"
        "        }\n"
        "    }"
    ),
    (
        '        var fullPath = engine.resolveAssetPath(node.src);\n'
        '        if (fullPath === void) {\n'
        '            throw new Exception("background rejected unsafe path: " + node.src);\n'
        '        }\n\n'
        '        // Load into reusable front layer (0 new persistent Layer allocations after init!)\n'
        '        if (!adapter.loadLayerImage(frontId, fullPath, 1.0, 1.0)) {\n'
        '            throw new Exception(adapter.lastError);\n'
        '        }\n'
        '        var fl = adapter.getLayer(frontId);\n'
        '        // Fit to 1920x1080 if needed without leaking\n'
        '        if (fl.imageWidth != adapter.width || fl.imageHeight != adapter.height) {\n'
        '            var sx = real(adapter.width) / real(fl.imageWidth);\n'
        '            var sy = real(adapter.height) / real(fl.imageHeight);\n'
        '            adapter.loadLayerImage(frontId, fullPath, sx, sy);\n'
        '        }\n'
        '        adapter.setLayerPos(frontId, 0, 0);',
        '        var isOrig = (typeof node.source == "String" && node.source == "original");\n'
        '        if (isOrig) {\n'
        '            var storagePath = engine.resolveOriginalStorage(node.src);\n'
        '            if (storagePath === void) {\n'
        '                throw new Exception("background original storage unavailable: " + node.src);\n'
        '            }\n'
        '            if (origAdapter === void) {\n'
        '                throw new Exception("OriginalAssetAdapter not initialized");\n'
        '            }\n'
        '            var diffName = (typeof node.diff == "String") ? node.diff : "";\n'
        '            var fitMode = (typeof node.fit == "String") ? node.fit : "cover";\n'
        '            var flOrig = adapter.getLayer(frontId);\n'
        '            if (!origAdapter.loadCgToLayer(flOrig, storagePath, adapter.width, adapter.height, diffName, fitMode)) {\n'
        '                throw new Exception(origAdapter.lastError);\n'
        '            }\n'
        '            adapter.setLayerPos(frontId, 0, 0);\n'
        '        } else {\n'
        '            var fullPath = engine.resolveAssetPath(node.src);\n'
        '            if (fullPath === void) {\n'
        '                throw new Exception("background rejected unsafe path: " + node.src);\n'
        '            }\n\n'
        '            // Load into reusable front layer (0 new persistent Layer allocations after init!)\n'
        '            if (!adapter.loadLayerImage(frontId, fullPath, 1.0, 1.0)) {\n'
        '                throw new Exception(adapter.lastError);\n'
        '            }\n'
        '            var fl = adapter.getLayer(frontId);\n'
        '            // Fit to 1920x1080 if needed without leaking\n'
        '            if (fl.imageWidth != adapter.width || fl.imageHeight != adapter.height) {\n'
        '                var sx = real(adapter.width) / real(fl.imageWidth);\n'
        '                var sy = real(adapter.height) / real(fl.imageHeight);\n'
        '                adapter.loadLayerImage(frontId, fullPath, sx, sy);\n'
        '            }\n'
        '            adapter.setLayerPos(frontId, 0, 0);\n'
        '        }'
    )
])

# 4. CharacterManager.tjs: support original mounted stands via OriginalAssetAdapter (reusing 1 Layer per char!)
patch_utf16("engine/CharacterManager.tjs", [
    (
        "    var adapter = void;\n    var logger = void;",
        "    var adapter = void;\n    var origAdapter = void;\n    var logger = void;"
    ),
    (
        "    function _SCMCharacterManager(renderAdapter, logObj = void) {\n        adapter = renderAdapter;\n        logger = logObj;\n        chars = %[];\n        activeTimers = %[];\n    }",
        "    function _SCMCharacterManager(renderAdapter, logObj = void, originalAdapter = void) {\n"
        "        adapter = renderAdapter;\n"
        "        logger = logObj;\n"
        "        chars = %[];\n"
        "        activeTimers = %[];\n"
        "        if (originalAdapter !== void) {\n"
        "            origAdapter = originalAdapter;\n"
        "        } else if (typeof global.SenrenCustomMod != \"undefined\" &&\n"
        "                   global.SenrenCustomMod !== void &&\n"
        "                   typeof global.SenrenCustomMod.OriginalAssetAdapterClass == \"Object\") {\n"
        "            origAdapter = new global.SenrenCustomMod.OriginalAssetAdapterClass(logObj);\n"
        "        }\n"
        "    }"
    ),
    (
        "        var relImg = _resolveCharImage(engine, charId, st.dress, st.expression, explicitSrc);\n"
        "        if (relImg == \"\") {\n"
        "            throw new Exception(\"No image mapped for character '\" + charId + \"' dress=\" + st.dress + \" expr=\" + st.expression);\n"
        "        }\n"
        "        var fullImg = engine.resolveAssetPath(relImg);\n"
        "        if (fullImg === void) {\n"
        "            throw new Exception(\"Rejected unsafe character image path: \" + relImg);\n"
        "        }\n"
        "        if (!adapter.loadLayerImage(st.layerId, fullImg, st.scaleX, st.scaleY)) {\n"
        "            throw new Exception(adapter.lastError);\n"
        "        }\n"
        "        st.image = relImg;",
        "        var meta = (engine !== void && typeof engine.characters[charId] == \"Object\") ? engine.characters[charId] : void;\n"
        "        var isOrig = ((typeof node.source == \"String\" && node.source == \"original\") ||\n"
        "                      (meta !== void && typeof meta.source == \"String\" && meta.source == \"original\"));\n"
        "        if (isOrig && explicitSrc == \"\") {\n"
        "            if (origAdapter === void) throw new Exception(\"OriginalAssetAdapter not initialized\");\n"
        "            var spec = _buildStandSpec(meta, st.dress, st.expression, node);\n"
        "            var layOrig = adapter.getLayer(st.layerId);\n"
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
        "        }"
    ),
    (
        "        var relImg = _resolveCharImage(engine, charId, st.dress, st.expression, explicitSrc);\n"
        "        if (relImg == \"\") {\n"
        "            throw new Exception(\"No expression image for '\" + charId + \"' expr=\" + st.expression);\n"
        "        }\n"
        "        var fullImg = engine.resolveAssetPath(relImg);\n"
        "        if (fullImg === void) {\n"
        "            throw new Exception(\"Rejected unsafe expression path: \" + relImg);\n"
        "        }\n"
        "        if (!adapter.loadLayerImage(st.layerId, fullImg, st.scaleX, st.scaleY)) {\n"
        "            throw new Exception(adapter.lastError);\n"
        "        }\n"
        "        st.image = relImg;",
        "        var meta = (engine !== void && typeof engine.characters[charId] == \"Object\") ? engine.characters[charId] : void;\n"
        "        var isOrig = ((typeof node.source == \"String\" && node.source == \"original\") ||\n"
        "                      (meta !== void && typeof meta.source == \"String\" && meta.source == \"original\"));\n"
        "        if (isOrig && explicitSrc == \"\") {\n"
        "            if (origAdapter === void) throw new Exception(\"OriginalAssetAdapter not initialized\");\n"
        "            var spec = _buildStandSpec(meta, st.dress, st.expression, node);\n"
        "            var layOrig = adapter.getLayer(st.layerId);\n"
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
        "        }"
    ),
    (
        "    function _getDisplayName(engine, charId) {",
        "    function _buildStandSpec(meta, dress, expression, node) {\n"
        "        var stand = (meta !== void && typeof meta.stand == \"Object\") ? meta.stand : %[];\n"
        "        var dressName = dress;\n"
        "        if (typeof stand.dresses == \"Object\" && typeof stand.dresses[dress] == \"String\") {\n"
        "            dressName = stand.dresses[dress];\n"
        "        } else if (typeof stand.defaultDress == \"String\" && (dress == \"default\" || dress == \"\")) {\n"
        "            dressName = stand.defaultDress;\n"
        "        }\n"
        "        var faceCode = expression;\n"
        "        if (typeof stand.expressions == \"Object\" && typeof stand.expressions[expression] == \"String\") {\n"
        "            faceCode = stand.expressions[expression];\n"
        "        } else if (typeof stand.defaultFace == \"String\" && (expression == \"normal\" || expression == \"\")) {\n"
        "            faceCode = stand.defaultFace;\n"
        "        }\n"
        "        var diffVal = (typeof stand.defaultDiff != \"undefined\") ? int(stand.defaultDiff) : 1;\n"
        "        if (typeof node.diff != \"undefined\") diffVal = int(node.diff);\n"
        "        var bScale = (typeof stand.baseScale != \"undefined\") ? real(stand.baseScale) : 0.65;\n"
        "        return %[\n"
        "            \"infoFile\" => stand.infoFile,\n"
        "            \"layoutFile\" => stand.layoutFile,\n"
        "            \"partPrefix\" => stand.partPrefix,\n"
        "            \"costume\" => dressName,\n"
        "            \"face\" => faceCode,\n"
        "            \"diff\" => diffVal,\n"
        "            \"baseScale\" => bScale\n"
        "        ];\n"
        "    }\n\n"
        "    function _getDisplayName(engine, charId) {"
    ),
    (
        "        if (typeof node.pos == \"String\" && node.pos != \"\") {\n"
        "            st.positionX = _getPresetCenterX(node.pos);\n"
        "            st.positionY = adapter.height + 24;\n"
        "        }",
        "        if (typeof node.pos == \"String\" && node.pos != \"\") {\n"
        "            st.positionX = _getPresetCenterX(node.pos);\n"
        "            st.positionY = adapter.height + 24;\n"
        "        }\n"
        "        if (typeof meta.offsetY != \"undefined\") {\n"
        "            st.positionY = adapter.height + int(meta.offsetY);\n"
        "        }"
    )
])

# Wait: make sure 'meta' is defined before line checking meta.offsetY in handleCharacter!
# Let's fix that cleanly right below.

# 5. DialogueManager.tjs: use native Source Han Sans SC font discovered via OriginalAssetAdapter
patch_utf16("engine/DialogueManager.tjs", [
    (
        "    var lineHeight = 46;\n    var kinsokuHead =",
        "    var lineHeight = 46;\n    var fontFace = \"思源黑体 Medium\";\n    var kinsokuHead ="
    ),
    (
        "    function _SCMOverlayDialogueRenderer(renderAdapter) {\n        adapter = renderAdapter;\n    }",
        "    function _SCMOverlayDialogueRenderer(renderAdapter, preferredFont = \"\") {\n"
        "        adapter = renderAdapter;\n"
        "        if (typeof preferredFont == \"String\" && preferredFont != \"\") {\n"
        "            fontFace = preferredFont;\n"
        "        }\n"
        "    }"
    ),
    (
        "        // Speaker nameplate (hidden during narration)\n"
        "        if (!isNarration && speaker != \"\") {\n"
        "            l.font.height = 30;",
        "        // Speaker nameplate (hidden during narration)\n"
        "        l.font.face = fontFace;\n"
        "        if (!isNarration && speaker != \"\") {\n"
        "            l.font.height = 30;"
    )
])

# Also move 'meta' lookup inside CharacterManager.handleCharacter right before offsetY check
cm_path = ROOT / "engine/CharacterManager.tjs"
cm_txt = cm_path.read_bytes().decode("utf-16")
cm_txt = cm_txt.replace(
    "        if (typeof meta.offsetY != \"undefined\") {\n"
    "            st.positionY = adapter.height + int(meta.offsetY);\n"
    "        }",
    "        var _cmeta = (engine !== void && typeof engine.characters[charId] == \"Object\") ? engine.characters[charId] : void;\n"
    "        if (_cmeta !== void && typeof _cmeta.offsetY != \"undefined\") {\n"
    "            st.positionY = adapter.height + int(_cmeta.offsetY);\n"
    "        }"
)
cm_path.write_text(cm_txt, encoding="utf-16")
print("Adjusted meta.offsetY scope in CharacterManager.tjs")
