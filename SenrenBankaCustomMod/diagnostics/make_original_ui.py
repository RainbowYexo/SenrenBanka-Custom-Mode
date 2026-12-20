#!/usr/bin/env python3
"""Generate engine/OriginalUiRenderer.tjs (UTF-16LE BOM), update DialogueManager.tjs & scripts/main.tjs."""
from pathlib import Path

ROOT = Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod")

ORIG_UI_TJS = r'''// SenrenBanka Custom Mode - Official UI Dialogue Renderer (Stage 4 Step 3)
// Reuses genuine mounted SenrenBanka UI assets directly via PSDLayer / Layer:
//   - uipsd/cn/window_cn.pimg (@window + @logo ONLY, guide rects hidden!)
//   - image/sys/clickglyph.png (60x60 click-to-continue animated frame)
//   - image/sys/autoskipmark.png (AUTO/SKIP status badge)
//   - uipsd/cn/backlog_cn.pimg (official backlog frame for history viewer)
//   - Verified native font `思源黑体 Medium`
// Interactive quick-menu bar placed along exact official _bt:rect (631,1044,1193,25):
//   AUTO | SKIP | LOG | VOICE | HIDE | Q.SAVE | Q.LOAD | SAVE | LOAD | SYS | TITLE
// Never mutates kag.fore.messages[0] or original game saves!

class _SCMQuickBtnLayer extends Layer {
    var btnId = "";
    var label = "";
    var hovered = false;
    var active = false;
    var onClickFn = void;
    var fontFace = "思源黑体 Medium";

    function _SCMQuickBtnLayer(win, par, id, text, w, h, cb, fFace = "思源黑体 Medium") {
        super.Layer(win, par);
        btnId = id;
        label = text;
        fontFace = fFace;
        onClickFn = cb;
        setImageSize(w, h);
        setSizeToImageSize();
        hitType = htMask;
        hitThreshold = 0;
        cursor = crHandPoint;
        redraw();
    }

    function setActive(v) {
        var b = v ? true : false;
        if (active != b) { active = b; redraw(); }
    }

    function redraw() {
        face = dfAuto;
        holdAlpha = false;
        fillRect(0, 0, width, height, 0x00000000);
        if (active) {
            fillRect(0, 0, width, height, 0xCC7B344D);
            fillRect(0, height - 2, width, 2, 0xFFF3C677);
        } else if (hovered) {
            fillRect(0, 0, width, height, 0x884A3248);
            fillRect(0, height - 2, width, 2, 0xFFE8B86A);
        }
        font.face = fontFace;
        font.height = 16;
        font.bold = (hovered || active);
        var tw = font.getTextWidth(label);
        var th = font.getTextHeight(label);
        var col = active ? 0xFFF0C2 : (hovered ? 0xFFFFFF : 0xDCD4C8);
        drawText((width - tw) \ 2, (height - th) \ 2, label, col, 255, true, 220, 0x000000, 1, 1, 1);
    }

    function onMouseEnter() { hovered = true; redraw(); }
    function onMouseLeave() { hovered = false; redraw(); }
    function onMouseDown(x, y, button, shift) {
        if (button == mbLeft && onClickFn !== void) onClickFn(btnId);
    }
}

class _SCMBacklogCloseLayer extends Layer {
    var onCloseFn = void;
    function _SCMBacklogCloseLayer(win, par, w, h, cb) {
        super.Layer(win, par);
        setImageSize(w, h);
        setSizeToImageSize();
        hitType = htMask;
        hitThreshold = 0;
        cursor = crHandPoint;
        onCloseFn = cb;
    }
    function onMouseDown(x, y, button, shift) {
        if (onCloseFn !== void) onCloseFn();
    }
}

class _SCMOriginalUiDialogueRenderer {
    var adapter = void;
    var logger = void;
    var fontFace = "思源黑体 Medium";

    var winLayerId = "__orig_dlg_win__";
    var textLayerId = "__orig_dlg_text__";
    var backlogId = "__orig_backlog__";
    var toastId = "__orig_toast__";
    var zWin = 500;
    var zText = 510;
    var zBtn = 520;
    var zToast = 650;
    var zBacklog = 700;

    // Exact official coordinates from uipsd/cn/window_cn.pimg (1920x263 at y=817)
    var winTop = 817;
    var winWidth = 1920;
    var winHeight = 263;
    var nameX = 450;
    var nameY = 13;       // 830 - 817
    var textX = 468;
    var textY = 58;       // 875 - 817
    var textMaxW = 1090;  // leaves clear room before click glyph at 1561
    var lineHeight = 46;
    var clickX = 1561;
    var clickY = 152;     // 969 - 817

    var kinsokuHead = "，。！？、；：」』】》〉”’）】〕…—·．,.!?;:)";

    // Cached official bitmaps (created once per session, disposed on clear())
    var winFrameCache = void;
    var clickGlyphCache = void;
    var backlogBgCache = void;
    var quickButtons = [];
    var backlogCloseBtn = void;
    var backlogOpen = false;
    var uiHidden = false;
    var toastTimer = void;
    var onActionCb = void;  // function(actionId)

    function _SCMOriginalUiDialogueRenderer(renderAdapter, preferredFont = "思源黑体 Medium", logObj = void) {
        adapter = renderAdapter;
        logger = logObj;
        if (typeof preferredFont == "String" && preferredFont != "") fontFace = preferredFont;
    }

    function setActionCallback(cb) {
        onActionCb = cb;
    }

    function _log(level, msg) {
        if (logger !== void && typeof logger.log == "Object") {
            logger.log(level, "[OriginalUiRenderer] " + msg);
        } else if (typeof global.SenrenCustomMod != "undefined" &&
                   global.SenrenCustomMod !== void &&
                   typeof global.SenrenCustomMod.log == "Object") {
            global.SenrenCustomMod.log(level, "[OriginalUiRenderer] " + msg);
        }
    }

    function _isKinsokuHead(ch) {
        return (kinsokuHead.indexOf(ch) >= 0);
    }

    function wrapText(layer, text, maxWidth) {
        var lines = [];
        var cur = "";
        for (var i = 0; i < text.length; i++) {
            var ch = text.charAt(i);
            if (ch == "\r") continue;
            if (ch == "\n") { lines.add(cur); cur = ""; continue; }
            if (cur != "" && layer.font.getTextWidth(cur + ch) > maxWidth) {
                if (_isKinsokuHead(ch)) {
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
        if (cur != "" || lines.count == 0) lines.add(cur);
        return lines;
    }

    function _ensureWinAssets() {
        if (winFrameCache === void || !isvalid winFrameCache) {
            winFrameCache = new Layer(global.kag, global.kag.fore.base);
            winFrameCache.visible = false;
            winFrameCache.type = ltAlpha;
            winFrameCache.setImageSize(winWidth, winHeight);
            winFrameCache.setSizeToImageSize();
            winFrameCache.face = dfAuto;
            winFrameCache.holdAlpha = false;
            winFrameCache.fillRect(0, 0, winWidth, winHeight, 0x00000000);

            if (Storages.isExistentStorage("uipsd/cn/window_cn.pimg")) {
                var dl = new global.PSDLayer(global.kag, global.kag.fore.base);
                dl.visible = false;
                try {
                    dl.loadImages("uipsd/cn/window_cn.pimg");
                    // Hide all guide ':rect' layers and display ONLY official @window & @logo!
                    dl.hideAll();
                    dl.setVisible("@window", true);
                    dl.setVisible("@logo", true);
                    dl.updateDisp();
                    winFrameCache.operateRect(0, 0, dl, 0, 0, dl.width, dl.height, omAlpha, 255);
                    _log("INFO", "Loaded official uipsd/cn/window_cn.pimg (@window + @logo, guide rects hidden)");
                } catch (e) {
                    _log("WARN", "Fallback window frame due to PSDLayer error: " + e.message);
                    winFrameCache.fillRect(0, 0, winWidth, winHeight, 0xDD1A1424);
                    winFrameCache.fillRect(0, 0, winWidth, 2, 0xFFE8B86A);
                }
                if (isvalid dl) invalidate dl;
            } else {
                winFrameCache.fillRect(0, 0, winWidth, winHeight, 0xDD1A1424);
                winFrameCache.fillRect(0, 0, winWidth, 2, 0xFFE8B86A);
            }
        }

        if (clickGlyphCache === void || !isvalid clickGlyphCache) {
            if (Storages.isExistentStorage("image/sys/clickglyph.png")) {
                clickGlyphCache = new Layer(global.kag, global.kag.fore.base);
                clickGlyphCache.visible = false;
                try {
                    clickGlyphCache.loadImages("image/sys/clickglyph.png");
                } catch (eg) {
                    invalidate clickGlyphCache;
                    clickGlyphCache = void;
                }
            }
        }
    }

    function _handleQuickClick(btnId) {
        if (onActionCb !== void && typeof onActionCb == "Object") {
            onActionCb(btnId);
        }
    }

    function _ensureQuickButtons() {
        if (quickButtons.count > 0) return;
        if (!adapter.hasLayer(winLayerId)) return;
        var winLay = adapter.getLayer(winLayerId);
        var specs = [
            %[ "id" => "qsave", "label" => "Q.SAVE", "w" => 78 ],
            %[ "id" => "qload", "label" => "Q.LOAD", "w" => 78 ],
            %[ "id" => "save",  "label" => "SAVE",   "w" => 64 ],
            %[ "id" => "load",  "label" => "LOAD",   "w" => 64 ],
            %[ "id" => "auto",  "label" => "AUTO",   "w" => 68 ],
            %[ "id" => "skip",  "label" => "SKIP",   "w" => 68 ],
            %[ "id" => "log",   "label" => "LOG",    "w" => 60 ],
            %[ "id" => "voice", "label" => "VOICE",  "w" => 72 ],
            %[ "id" => "hide",  "label" => "HIDE",   "w" => 66 ],
            %[ "id" => "sys",   "label" => "SYS",    "w" => 58 ],
            %[ "id" => "title", "label" => "TITLE",  "w" => 70 ]
        ];
        // Right-aligned cleanly inside official _bt:rect (631..1824, y=227)
        var totalW = 0;
        for (var i = 0; i < specs.count; i++) totalW += specs[i].w + 10;
        var x = 1824 - totalW;
        var y = 225;
        for (var j = 0; j < specs.count; j++) {
            var sp = specs[j];
            var btn = new _SCMQuickBtnLayer(global.kag, winLay, sp.id, sp.label, sp.w, 28, _handleQuickClick, fontFace);
            btn.setPos(x, y);
            btn.absolute = zBtn;
            btn.visible = true;
            quickButtons.add(btn);
            x += sp.w + 10;
        }
    }

    function setQuickButtonActive(id, active) {
        for (var i = 0; i < quickButtons.count; i++) {
            if (quickButtons[i] !== void && isvalid quickButtons[i] && quickButtons[i].btnId == id) {
                quickButtons[i].setActive(active);
            }
        }
    }

    function ensureCreated() {
        if (adapter === void || !adapter.ensureReady()) return false;
        _ensureWinAssets();
        if (!adapter.hasLayer(winLayerId)) {
            adapter.createLayer(winLayerId, zWin, winWidth, winHeight);
            adapter.setLayerPos(winLayerId, 0, winTop);
            adapter.setLayerOpacity(winLayerId, 255);
            var wl = adapter.getLayer(winLayerId);
            wl.type = ltAlpha;
            wl.face = dfAuto;
            wl.holdAlpha = false;
            wl.copyRect(0, 0, winFrameCache, 0, 0, winWidth, winHeight);
            wl.visible = false;
        }
        if (!adapter.hasLayer(textLayerId)) {
            adapter.createLayer(textLayerId, zText, winWidth, winHeight);
            adapter.setLayerPos(textLayerId, 0, winTop);
            adapter.setLayerOpacity(textLayerId, 255);
            adapter.setLayerVisible(textLayerId, false);
        }
        _ensureQuickButtons();
        return true;
    }

    function render(speaker, visibleText, isComplete, isNarration, historyCount) {
        if (!ensureCreated()) return;
        var l = adapter.getLayer(textLayerId);
        if (l === void) return;

        l.type = ltAlpha;
        l.face = dfAuto;
        l.holdAlpha = false;
        l.fillRect(0, 0, winWidth, winHeight, 0x00000000);

        // Speaker nameplate (exact official @window:name:rect)
        l.font.face = fontFace;
        if (!isNarration && speaker != "") {
            l.font.height = 30;
            l.font.bold = true;
            l.drawText(nameX, nameY + 4, speaker, 0xFFE9BA, 255, true, 255, 0x000000, 2, 1, 1);
        }

        // Body text inside exact official @window:text:rect with kinsoku wrapping
        l.font.height = 31;
        l.font.bold = false;
        var textColor = isNarration ? 0xECE5D8 : 0xFFFFFF;
        var wrapped = wrapText(l, visibleText, textMaxW);
        var y = textY + 6;
        for (var i = 0; i < wrapped.count && i < 3; i++) {
            l.drawText(textX, y, wrapped[i], textColor, 255, true, 255, 0x000000, 2, 1, 1);
            y += lineHeight;
        }

        // Official click-to-continue glyph (frame 0 of image/sys/clickglyph.png)
        if (isComplete && clickGlyphCache !== void && isvalid clickGlyphCache) {
            l.operateRect(clickX, clickY, clickGlyphCache, 0, 0, 60, 60, omAlpha, 255);
        }

        if (!uiHidden && !backlogOpen) {
            adapter.setLayerVisible(winLayerId, true);
            adapter.setLayerVisible(textLayerId, true);
        }
    }

    // Toast notification for reserved features (SAVE/LOAD/SYS etc.)
    function _hideToast() {
        if (toastTimer !== void && isvalid toastTimer) {
            toastTimer.enabled = false;
            invalidate toastTimer;
            toastTimer = void;
        }
        if (adapter !== void && adapter.hasLayer(toastId)) {
            adapter.setLayerVisible(toastId, false);
        }
    }

    function showToast(msg, durationMs = 2000) {
        if (adapter === void || !adapter.ensureReady()) return;
        _hideToast();
        var tw = 640, th = 56;
        if (!adapter.hasLayer(toastId)) {
            adapter.createLayer(toastId, zToast, tw, th);
        }
        var tl = adapter.getLayer(toastId);
        tl.type = ltAlpha;
        tl.face = dfAuto;
        tl.holdAlpha = false;
        tl.fillRect(0, 0, tw, th, 0xE6221B2E);
        tl.fillRect(0, 0, tw, 2, 0xFFE8B86A);
        tl.fillRect(0, th - 2, tw, 2, 0xFFE8B86A);
        tl.font.face = fontFace;
        tl.font.height = 22;
        tl.font.bold = true;
        var w = tl.font.getTextWidth(msg);
        tl.drawText((tw - w) \ 2, 16, msg, 0xFFF3D6, 255, true, 220, 0x000000, 1, 1, 1);
        adapter.setLayerPos(toastId, (adapter.width - tw) \ 2, 120);
        adapter.setLayerVisible(toastId, true);

        toastTimer = new Timer(_hideToast, "");
        toastTimer.interval = durationMs;
        toastTimer.enabled = true;
    }

    // Official Backlog viewer (reuses uipsd/cn/backlog_cn.pimg cleanly!)
    function _ensureBacklogBg() {
        if (backlogBgCache !== void && isvalid backlogBgCache) return;
        backlogBgCache = new Layer(global.kag, global.kag.fore.base);
        backlogBgCache.visible = false;
        backlogBgCache.type = ltAlpha;
        backlogBgCache.setImageSize(1920, 1080);
        backlogBgCache.setSizeToImageSize();
        backlogBgCache.face = dfAuto;
        backlogBgCache.holdAlpha = false;
        backlogBgCache.fillRect(0, 0, 1920, 1080, 0xEC1B1519);

        if (Storages.isExistentStorage("uipsd/cn/backlog_cn.pimg")) {
            var dl = new global.PSDLayer(global.kag, global.kag.fore.base);
            dl.visible = false;
            try {
                dl.loadImages("uipsd/cn/backlog_cn.pimg");
                dl.hideAll();
                dl.setVisible("@bg", true);
                dl.setVisible("@backlog", true);
                dl.setVisible("@back:defo", true);
                dl.updateDisp();
                backlogBgCache.operateRect(0, 0, dl, 0, 0, 1920, 1080, omAlpha, 255);
                _log("INFO", "Loaded official uipsd/cn/backlog_cn.pimg cleanly");
            } catch (e) {
                _log("WARN", "Backlog PSD fallback: " + e.message);
            }
            if (isvalid dl) invalidate dl;
        }
    }

    function _onBacklogCloseClick() {
        closeBacklog();
    }

    function openBacklog(history) {
        if (adapter === void || !adapter.ensureReady()) return;
        _ensureBacklogBg();
        if (!adapter.hasLayer(backlogId)) {
            adapter.createLayer(backlogId, zBacklog, 1920, 1080);
            adapter.setLayerPos(backlogId, 0, 0);
        }
        var bl = adapter.getLayer(backlogId);
        bl.type = ltAlpha;
        bl.face = dfAuto;
        bl.holdAlpha = false;
        bl.copyRect(0, 0, backlogBgCache, 0, 0, 1920, 1080);
        bl.hitType = htMask;
        bl.hitThreshold = 0;

        // Render recent entries inside @scroll:block:rect (245, 160, 1520, 780)
        bl.font.face = fontFace;
        var y = 166;
        var maxEntries = 6;
        var startIdx = (history.count > maxEntries) ? (history.count - maxEntries) : 0;
        for (var i = startIdx; i < history.count; i++) {
            var item = history[i];
            if (item === void) continue;
            if (!item.isNarration && item.speaker != "") {
                bl.font.height = 24;
                bl.font.bold = true;
                bl.drawText(260, y, "【" + item.speaker + "】", 0xFFE9BA, 255, true, 220, 0x000000, 1, 1, 1);
                y += 32;
            }
            bl.font.height = 25;
            bl.font.bold = false;
            var wlines = wrapText(bl, item.text, 1460);
            for (var k = 0; k < wlines.count && k < 2; k++) {
                bl.drawText(260, y, wlines[k], 0xFFFFFF, 255, true, 220, 0x000000, 1, 1, 1);
                y += 34;
            }
            y += 22;
            if (y > 930) break;
        }

        if (backlogCloseBtn === void || !isvalid backlogCloseBtn) {
            backlogCloseBtn = new _SCMBacklogCloseLayer(global.kag, bl, 250, 70, _onBacklogCloseClick);
            backlogCloseBtn.setPos(1615, 993); // exact @back:defo rect from backlog_cn.pimg!
            backlogCloseBtn.absolute = zBacklog + 10;
            backlogCloseBtn.visible = true;
        }

        backlogOpen = true;
        adapter.setLayerVisible(winLayerId, false);
        adapter.setLayerVisible(textLayerId, false);
        adapter.setLayerVisible(backlogId, true);
    }

    function closeBacklog() {
        backlogOpen = false;
        if (adapter !== void && adapter.hasLayer(backlogId)) {
            adapter.setLayerVisible(backlogId, false);
        }
        if (!uiHidden && adapter !== void) {
            if (adapter.hasLayer(winLayerId)) adapter.setLayerVisible(winLayerId, true);
            if (adapter.hasLayer(textLayerId)) adapter.setLayerVisible(textLayerId, true);
        }
    }

    function setHidden(hidden) {
        uiHidden = hidden ? true : false;
        if (adapter !== void) {
            if (uiHidden) {
                if (adapter.hasLayer(winLayerId)) adapter.setLayerVisible(winLayerId, false);
                if (adapter.hasLayer(textLayerId)) adapter.setLayerVisible(textLayerId, false);
            } else if (!backlogOpen) {
                if (adapter.hasLayer(winLayerId)) adapter.setLayerVisible(winLayerId, true);
                if (adapter.hasLayer(textLayerId)) adapter.setLayerVisible(textLayerId, true);
            }
        }
    }

    function hide() {
        if (adapter !== void) {
            if (adapter.hasLayer(winLayerId)) adapter.setLayerVisible(winLayerId, false);
            if (adapter.hasLayer(textLayerId)) adapter.setLayerVisible(textLayerId, false);
        }
    }

    function clear() {
        _hideToast();
        for (var i = 0; i < quickButtons.count; i++) {
            if (quickButtons[i] !== void && isvalid quickButtons[i]) invalidate quickButtons[i];
        }
        quickButtons = [];
        if (backlogCloseBtn !== void && isvalid backlogCloseBtn) {
            invalidate backlogCloseBtn;
            backlogCloseBtn = void;
        }
        if (adapter !== void) {
            adapter.destroyLayer(backlogId);
            adapter.destroyLayer(toastId);
            adapter.destroyLayer(textLayerId);
            adapter.destroyLayer(winLayerId);
        }
        if (winFrameCache !== void && isvalid winFrameCache) { invalidate winFrameCache; winFrameCache = void; }
        if (clickGlyphCache !== void && isvalid clickGlyphCache) { invalidate clickGlyphCache; clickGlyphCache = void; }
        if (backlogBgCache !== void && isvalid backlogBgCache) { invalidate backlogBgCache; backlogBgCache = void; }
        backlogOpen = false;
        uiHidden = false;
    }
}

if (typeof global.SenrenCustomMod == "undefined" || global.SenrenCustomMod === void) {
    global.SenrenCustomMod = %[];
}
global.SenrenCustomMod.OriginalUiDialogueRendererClass = _SCMOriginalUiDialogueRenderer;
if (typeof global.SenrenCustomMod.logInfo == "Object") {
    global.SenrenCustomMod.logInfo("engine/OriginalUiRenderer.tjs loaded.");
}
'''

(ROOT / "engine/OriginalUiRenderer.tjs").write_bytes(b"\xff\xfe" + ORIG_UI_TJS.replace("\r\n", "\n").encode("utf-16le"))
print("Wrote engine/OriginalUiRenderer.tjs (UTF-16LE BOM)")

# Minimally add optional audioMgr + voice binding on `say` nodes in DialogueManager.tjs
dm_path = ROOT / "engine/DialogueManager.tjs"
dm = dm_path.read_bytes().decode("utf-16").replace("\r\r\n", "\n").replace("\r\n", "\n").replace("\r", "\n")
if "var audioMgr = void;" not in dm:
    dm = dm.replace(
        "    var logger = void;\n    var defaultSpeedMs = 28;",
        "    var audioMgr = void;\n    var logger = void;\n    var defaultSpeedMs = 28;",
        1
    )
    dm = dm.replace(
        "    function setRenderer(r) {",
        "    function attachAudioManager(am) { audioMgr = am; }\n\n    function setRenderer(r) {",
        1
    )
    dm = dm.replace(
        '        var spd = (typeof node.speed != "undefined") ? int(node.speed) : defaultSpeedMs;\n        return _startMessage(engine, sp, node.text, false, spd);',
        '        // Optional voice bound directly to say node (allows advancing before voice finishes!)\n'
        '        if (audioMgr !== void && typeof node.voice == "String" && node.voice != "") {\n'
        '            var vSrc = (typeof node.voiceSource == "String") ? node.voiceSource : "original";\n'
        '            var vp = (vSrc == "original") ? engine.resolveOriginalStorage(node.voice) : engine.resolveAssetPath(node.voice);\n'
        '            if (vp !== void) audioMgr.playVoice(vp, %[ "character" => (typeof node.charId == "String" ? node.charId : sp) ]);\n'
        '        }\n'
        '        var spd = (typeof node.speed != "undefined") ? int(node.speed) : defaultSpeedMs;\n'
        '        return _startMessage(engine, sp, node.text, false, spd);',
        1
    )
    dm_path.write_bytes(b"\xff\xfe" + dm.encode("utf-16le"))
    print("Patched DialogueManager.tjs with optional audioMgr voice binding (UTF-16LE BOM)")
else:
    print("DialogueManager.tjs already has audioMgr hook")

# Rewrite scripts/main.tjs wiring WaitManager + AudioManager + SceneManager + OriginalUiRenderer + AUTO/SKIP/LOG/VOICE/HIDE
MAIN_TJS = r'''// SenrenBanka Custom Mode - Stage 4 Step 3 Main Entry
// Connects StoryEngine + CommandRegistry + WaitManager + AudioManager + RenderAdapter +
// OriginalAssetAdapter + SceneManager (transitions) + CharacterManager + DialogueManager +
// OriginalUiRenderer (authentic uipsd/cn/window_cn.pimg + backlog_cn.pimg + clickglyph.png).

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
    var name = "自定义剧情模式 (Stage 4 Step 3)";
    var version = "0.4.4";
    var vkF9  = 0x78;
    var vkEsc = 0x1B;
    var vkRet = 0x0D;
    var vkSpc = 0x20;
    var vkP   = 0x50;
    var vkH   = 0x48;

    var isOpen = false;
    var titleBtn = void;
    var autoMode = false;
    var skipMode = false;
    var autoTimer = void;
    var uiHidden = false;

    var registry = void;
    var engine = void;
    var waitMgr = void;
    var audioMgr = void;
    var adapter = void;
    var origAdapter = void;
    var sceneMgr = void;
    var charMgr = void;
    var dlgMgr = void;
    var uiRenderer = void;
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
            "engine/WaitManager.tjs",
            "engine/AudioManager.tjs",
            "engine/RenderAdapter.tjs",
            "engine/OriginalAssetAdapter.tjs",
            "engine/SceneManager.tjs",
            "engine/CharacterManager.tjs",
            "engine/DialogueManager.tjs",
            "engine/OriginalUiRenderer.tjs"
        ];
        try {
            for (var i = 0; i < files.count; i++) {
                var p = ns.root + files[i];
                if (!Storages.isExistentStorage(p)) throw new Exception("Missing engine module: " + p);
                Scripts.execStorage(p);
            }
            modulesLoaded = true;
            ns.logInfo("All Stage 4 Step 3 engine modules loaded.");
            return true;
        } catch (e) {
            ns.logError("Failed to load engine modules: " + e.message);
            return false;
        }
    }

    function _onAutoTick() {
        if (!isOpen || engine === void || engine.state == "paused") return;
        if (uiRenderer !== void && uiRenderer.backlogOpen) return;
        if (skipMode) {
            if (dlgMgr !== void && dlgMgr.active) {
                dlgMgr.fastComplete();
                dlgMgr.onUserAdvance();
            } else if (waitMgr !== void) {
                waitMgr.skipActiveSkippable();
            }
        } else if (autoMode) {
            if (dlgMgr !== void && dlgMgr.active && dlgMgr.typingComplete) {
                if (audioMgr === void || audioMgr.voiceState != "playing") {
                    dlgMgr.onUserAdvance();
                }
            }
        }
    }

    function _ensureAutoTimer() {
        if (autoMode || skipMode) {
            if (autoTimer === void || !isvalid autoTimer) {
                autoTimer = new Timer(_onAutoTick, "");
            }
            autoTimer.interval = skipMode ? 120 : 1200;
            autoTimer.enabled = true;
        } else if (autoTimer !== void && isvalid autoTimer) {
            autoTimer.enabled = false;
        }
    }

    function _onUiAction(act) {
        if (!isOpen) return;
        if (act == "title") { close(); return; }
        if (act == "auto") {
            autoMode = !autoMode;
            if (autoMode) skipMode = false;
            if (uiRenderer !== void) {
                uiRenderer.setQuickButtonActive("auto", autoMode);
                uiRenderer.setQuickButtonActive("skip", skipMode);
            }
            _ensureAutoTimer();
        } else if (act == "skip") {
            skipMode = !skipMode;
            if (skipMode) autoMode = false;
            if (uiRenderer !== void) {
                uiRenderer.setQuickButtonActive("auto", autoMode);
                uiRenderer.setQuickButtonActive("skip", skipMode);
            }
            _ensureAutoTimer();
        } else if (act == "log") {
            if (uiRenderer !== void && dlgMgr !== void) {
                if (uiRenderer.backlogOpen) uiRenderer.closeBacklog();
                else uiRenderer.openBacklog(dlgMgr.history);
            }
        } else if (act == "voice") {
            if (audioMgr !== void) {
                if (!audioMgr.replayLastVoice() && uiRenderer !== void) {
                    uiRenderer.showToast("当前没有可重播的语音");
                }
            }
        } else if (act == "hide") {
            uiHidden = !uiHidden;
            if (uiRenderer !== void) uiRenderer.setHidden(uiHidden);
        } else {
            if (uiRenderer !== void) {
                uiRenderer.showToast("独立存档 / 系统设置将在阶段 4 第六步接入");
            }
        }
    }

    function _advanceAction() {
        if (!isOpen) return;
        if (uiRenderer !== void && uiRenderer.backlogOpen) {
            uiRenderer.closeBacklog();
            return;
        }
        if (uiHidden) {
            uiHidden = false;
            if (uiRenderer !== void) uiRenderer.setHidden(false);
            return;
        }
        if (sceneMgr !== void && sceneMgr.inTransition) {
            sceneMgr.interruptTransition(true, true);
            return;
        }
        if (waitMgr !== void && waitMgr.getActiveCount() > 0) {
            waitMgr.skipActiveSkippable();
            return;
        }
        if (dlgMgr !== void && dlgMgr.active) {
            dlgMgr.onUserAdvance();
        }
    }

    function _onStageClick(x, y, button, shift) {
        if (!isOpen) return;
        if (button == mbLeft) {
            _advanceAction();
        } else if (button == mbRight) {
            if (uiRenderer !== void && uiRenderer.backlogOpen) {
                uiRenderer.closeBacklog();
            } else {
                close();
            }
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

        ns.logInfo("=== Opening Custom Story Demo (Stage 4 Step 3) ===");
        if (titleBtn !== void && isvalid titleBtn) titleBtn.visible = false;

        adapter = new global.SenrenCustomMod.RenderAdapterClass(ns);
        if (!adapter.init()) {
            ns.logError("RenderAdapter init failed: " + adapter.lastError);
            return;
        }
        adapter.setRootMouseDown(_onStageClick);

        waitMgr     = new global.SenrenCustomMod.WaitManagerClass(ns);
        audioMgr    = new global.SenrenCustomMod.AudioManagerClass(ns, waitMgr);
        audioMgr.muteOriginalGameBgm();

        origAdapter = new global.SenrenCustomMod.OriginalAssetAdapterClass(ns);
        var uiFont  = origAdapter.getNativeUiFontFace();

        registry    = new global.SenrenCustomMod.CommandRegistryClass(ns);
        engine      = new global.SenrenCustomMod.StoryEngineClass(registry, ns);
        engine.attachWaitManager(waitMgr);

        sceneMgr    = new global.SenrenCustomMod.SceneManagerClass(adapter, ns, origAdapter, waitMgr);
        charMgr     = new global.SenrenCustomMod.CharacterManagerClass(adapter, ns, origAdapter);
        sceneMgr.attachCharacterManager(charMgr);

        uiRenderer  = new global.SenrenCustomMod.OriginalUiDialogueRendererClass(adapter, uiFont, ns);
        uiRenderer.setActionCallback(_onUiAction);
        dlgMgr      = new global.SenrenCustomMod.DialogueManagerClass(adapter, ns, uiRenderer);
        dlgMgr.attachAudioManager(audioMgr);

        waitMgr.registerCommands(registry);
        audioMgr.registerCommands(registry);
        sceneMgr.registerCommands(registry);
        charMgr.registerCommands(registry);
        dlgMgr.registerCommands(registry);
        engine.onStoryEnd = _onStoryEnded;

        autoMode = false;
        skipMode = false;
        uiHidden = false;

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
            if (sceneMgr !== void) sceneMgr.resume();
            if (audioMgr !== void) audioMgr.resumeAll();
            if (dlgMgr !== void) dlgMgr.resume();
        } else {
            engine.pause();
            if (sceneMgr !== void) sceneMgr.pause();
            if (audioMgr !== void) audioMgr.pauseAll();
            if (dlgMgr !== void) dlgMgr.pause();
        }
    }

    function close() {
        var ns = global.SenrenCustomMod;
        if (!isOpen && adapter === void) return;
        ns.logInfo("=== Closing Custom Story Demo & Cleaning All Async Tasks/Stage ===");
        isOpen = false;
        autoMode = false;
        skipMode = false;
        uiHidden = false;

        if (autoTimer !== void && isvalid autoTimer) {
            autoTimer.enabled = false;
            invalidate autoTimer;
            autoTimer = void;
        }
        if (engine !== void) { engine.stop(); engine = void; }
        if (waitMgr !== void) { waitMgr.dispose(); waitMgr = void; }
        if (audioMgr !== void) { audioMgr.dispose(); audioMgr = void; }
        if (dlgMgr !== void) { dlgMgr.dispose(); dlgMgr = void; }
        uiRenderer = void;
        if (charMgr !== void) { charMgr.dispose(); charMgr = void; }
        if (sceneMgr !== void) { sceneMgr.dispose(); sceneMgr = void; }
        if (origAdapter !== void) { origAdapter.dispose(); origAdapter = void; }
        if (adapter !== void) {
            var st = adapter.getStats();
            adapter.dispose();
            ns.logInfo("Stage disposed (alloc=" + st.allocCount + " free=" + st.freeCount + " activeBeforeDispose=" + st.activeCount + ")");
            adapter = void;
        }
        registry = void;

        onTitleState(ns.compat.isOnTitleScreen());
        ns.logInfo("Returned to original Title Screen cleanly.");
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
            if (key == vkEsc) {
                if (uiRenderer !== void && uiRenderer.backlogOpen) uiRenderer.closeBacklog();
                else close();
                return true;
            }
            if (key == vkP) { togglePause(); return true; }
            if (key == vkH) { _onUiAction("hide"); return true; }
            if (key == vkRet || key == vkSpc) {
                _advanceAction();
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
(ROOT / "scripts/main.tjs").write_bytes(b"\xff\xfe" + MAIN_TJS.replace("\r\n", "\n").encode("utf-16le"))
print("Updated scripts/main.tjs (UTF-16LE BOM)")
