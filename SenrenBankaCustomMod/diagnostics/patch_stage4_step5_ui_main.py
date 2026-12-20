#!/usr/bin/env python3
"""Phase 4-5: Add Save/Load modal UI to OriginalUiRenderer.tjs and wire SaveManager into scripts/main.tjs."""
from pathlib import Path

ROOT = Path(r"D:\Projects\Senrenbanka\SenrenBankaCustomMod")

def read_tjs(rel: str) -> str:
    raw = (ROOT / rel).read_bytes()
    assert raw.startswith(b"\xff\xfe"), f"{rel} missing UTF-16LE BOM"
    return raw.decode("utf-16").replace("\r\n", "\n")

def write_tjs(rel: str, text: str):
    (ROOT / rel).write_bytes(b"\xff\xfe" + text.replace("\n", "\r\n").encode("utf-16-le"))
    print(f"[OK] Updated {rel} (UTF-16LE BOM, {len(text)} chars)")

def replace_exact(src: str, target: str, replacement: str, label: str) -> str:
    cnt = src.count(target)
    assert cnt == 1, f"{label}: expected 1 match, got {cnt}"
    return src.replace(target, replacement, 1)

# --- 1. Patch OriginalUiRenderer.tjs ---
SAVE_WIDGET_CLASSES = r"""
class _SCMSaveActionBtn extends Layer {
    var actionId = "";
    var label = "";
    var active = false;
    var hovered = false;
    var onClickFn = void;
    var fontFace = "思源黑体 Medium";

    function _SCMSaveActionBtn(win, par, id, text, w, h, cb, fFace = "思源黑体 Medium", isActive = false) {
        super.Layer(win, par);
        actionId = id;
        label = text;
        fontFace = fFace;
        active = isActive ? true : false;
        onClickFn = cb;
        setImageSize(w, h);
        setSizeToImageSize();
        hitType = htMask;
        hitThreshold = 0;
        cursor = crHandPoint;
        redraw();
    }

    function redraw() {
        face = dfAuto;
        holdAlpha = false;
        var bg = active ? 0xEE7B344D : (hovered ? 0xEE593246 : 0xEE2B202C);
        var border = (active || hovered) ? 0xFFF3C677 : 0xFF9C7A4A;
        fillRect(0, 0, width, height, bg);
        fillRect(0, 0, width, 2, border);
        fillRect(0, height - 2, width, 2, border);
        fillRect(0, 0, 2, height, border);
        fillRect(width - 2, 0, 2, height, border);
        font.face = fontFace;
        font.height = 20;
        font.bold = (active || hovered);
        var tw = font.getTextWidth(label);
        var th = font.getTextHeight(label);
        drawText((width - tw) \ 2, (height - th) \ 2, label, (active || hovered) ? 0xFFF4D4 : 0xEDE5D8, 255, true, 220, 0x000000, 1, 1, 1);
    }

    function onMouseEnter() { hovered = true; redraw(); }
    function onMouseLeave() { hovered = false; redraw(); }
    function onMouseDown(x, y, button, shift) {
        if (button == mbLeft && onClickFn !== void) onClickFn(actionId);
    }
}

class _SCMSaveSlotCard extends Layer {
    var slotMeta = void;
    var badgeText = "";
    var readOnly = false;
    var hovered = false;
    var onClickFn = void;
    var fontFace = "思源黑体 Medium";
    var cardW = 580;
    var cardH = 178;
    var thumbX = 12;
    var thumbY = 24;
    var thumbW = 232;
    var thumbH = 130;
    var compact = false;

    function _SCMSaveSlotCard(win, par, meta, badge, w, h, isCompact, isReadOnly, cb, fFace = "思源黑体 Medium") {
        super.Layer(win, par);
        slotMeta = meta;
        badgeText = badge;
        cardW = w;
        cardH = h;
        compact = isCompact ? true : false;
        readOnly = isReadOnly ? true : false;
        onClickFn = cb;
        fontFace = fFace;
        if (compact) {
            thumbX = 10; thumbY = 8; thumbW = 178; thumbH = 100;
        }
        setImageSize(cardW, cardH);
        setSizeToImageSize();
        hitType = htMask;
        hitThreshold = 0;
        cursor = readOnly ? crDefault : crHandPoint;
        redraw();
    }

    function _trunc(text, maxW) {
        if (typeof text != "String" || text == "") return "";
        if (font.getTextWidth(text) <= maxW) return text;
        var out = "";
        for (var i = 0; i < text.length; i++) {
            var cand = out + text.charAt(i);
            if (font.getTextWidth(cand + "…") > maxW) return out + "…";
            out = cand;
        }
        return out;
    }

    function _wrapTwo(text, maxW) {
        var lines = [];
        if (typeof text != "String" || text == "") return lines;
        var cur = "";
        for (var i = 0; i < text.length; i++) {
            var ch = text.charAt(i);
            if (ch == "\r" || ch == "\n") {
                lines.add(cur); cur = "";
                if (lines.count >= 2) break;
                continue;
            }
            if (cur != "" && font.getTextWidth(cur + ch) > maxW) {
                if (lines.count == 1) {
                    lines.add(_trunc(cur + text.substring(i, text.length - i), maxW));
                    return lines;
                }
                lines.add(cur);
                cur = ch;
            } else {
                cur += ch;
            }
        }
        if (cur != "" && lines.count < 2) lines.add(cur);
        return lines;
    }

    function redraw() {
        face = dfAuto;
        holdAlpha = false;
        var st = (slotMeta !== void && typeof slotMeta.status == "String") ? slotMeta.status : "empty";
        var isBad = (st == "corrupt" || st == "incompatible_version" || st == "story_mismatch" || st == "invalid_cursor");
        var bg = readOnly ? 0xD01F1A22 : (hovered ? 0xF03C2434 : (isBad ? 0xE6331C20 : 0xE0211924));
        var border = hovered && !readOnly ? 0xFFF3C677 : (isBad ? 0xFFD96A6A : 0xFF9E7B48);

        fillRect(0, 0, cardW, cardH, bg);
        fillRect(0, 0, cardW, 2, border);
        fillRect(0, cardH - 2, cardW, 2, border);
        fillRect(0, 0, 2, cardH, border);
        fillRect(cardW - 2, 0, 2, cardH, border);

        // Thumbnail frame
        fillRect(thumbX - 1, thumbY - 1, thumbW + 2, thumbH + 2, 0xFF6B563A);
        fillRect(thumbX, thumbY, thumbW, thumbH, 0xFF141016);

        var loadedThumb = false;
        if (slotMeta !== void && typeof slotMeta.thumbFullPath == "String" && slotMeta.thumbFullPath != "" &&
            Storages.isExistentStorage(slotMeta.thumbFullPath)) {
            var tmp = new Layer(global.kag, global.kag.fore.base);
            tmp.visible = false;
            try {
                tmp.loadImages(slotMeta.thumbFullPath);
                if (tmp.imageWidth > 0 && tmp.imageHeight > 0) {
                    stretchCopy(thumbX, thumbY, thumbW, thumbH, tmp, 0, 0, tmp.imageWidth, tmp.imageHeight, stFastLinear);
                    loadedThumb = true;
                }
            } catch (et) {}
            if (isvalid tmp) invalidate tmp;
        }
        font.face = fontFace;
        if (!loadedThumb) {
            font.height = compact ? 15 : 16;
            font.bold = false;
            var ph = (st == "empty") ? "NO DATA" : (isBad ? "INVALID" : "NO THUMB");
            var pw = font.getTextWidth(ph);
            drawText(thumbX + (thumbW - pw) \ 2, thumbY + (thumbH - 18) \ 2, ph, isBad ? 0xE88888 : 0x7A7068, 255, false);
        }

        // Right text info area
        var ix = thumbX + thumbW + 16;
        var iw = cardW - ix - 14;
        var iy = compact ? 12 : 18;

        font.height = compact ? 18 : 20;
        font.bold = true;
        drawText(ix, iy, badgeText, isBad ? 0xFF9999 : 0xFFE9BA, 255, true, 220, 0x000000, 1, 1, 1);

        var statusTag = "";
        var statusCol = 0xC8BFA8;
        if (st == "empty") { statusTag = "空槽位"; statusCol = 0x9C948A; }
        else if (st == "corrupt") { statusTag = "已损坏"; statusCol = 0xFF7777; }
        else if (st == "incompatible_version") { statusTag = "版本不兼容"; statusCol = 0xFFAA66; }
        else if (st == "story_mismatch") { statusTag = "剧情不匹配"; statusCol = 0xFFAA66; }
        else if (st == "invalid_cursor") { statusTag = "游标异常"; statusCol = 0xFF7777; }
        else if (readOnly) { statusTag = "自动记录(只读)"; statusCol = 0xC8BFA8; }

        if (statusTag != "") {
            font.height = 15;
            font.bold = false;
            var sw = font.getTextWidth(statusTag);
            drawText(ix + iw - sw, iy + 3, statusTag, statusCol, 255, false);
        }

        if (st == "ok" || isBad) {
            var timeStr = (slotMeta !== void && typeof slotMeta.savedAt == "String") ? slotMeta.savedAt : "";
            if (timeStr != "") {
                font.height = 15;
                font.bold = false;
                drawText(ix, iy + (compact ? 25 : 30), timeStr, 0xC8BFA8, 255, false);
            }
            var titleStr = (slotMeta !== void && typeof slotMeta.storyTitle == "String") ? slotMeta.storyTitle : "";
            if (titleStr != "") {
                font.height = 16;
                font.bold = false;
                drawText(ix, iy + (compact ? 47 : 54), _trunc(titleStr, iw), 0xF3D498, 255, true, 180, 0x000000, 1, 1, 1);
            }
            var capStr = isBad
                ? ((slotMeta !== void && typeof slotMeta.error == "String") ? slotMeta.error : "无法读取该存档")
                : ((slotMeta !== void && typeof slotMeta.caption == "String") ? slotMeta.caption : "");
            if (capStr != "") {
                font.height = compact ? 15 : 16;
                font.bold = false;
                if (compact) {
                    drawText(ix, iy + 72, _trunc(capStr, iw), isBad ? 0xFFA0A0 : 0xFFFFFF, 255, true, 180, 0x000000, 1, 1, 1);
                } else {
                    var wl = _wrapTwo(capStr, iw);
                    var cy = iy + 84;
                    for (var k = 0; k < wl.count; k++) {
                        drawText(ix, cy, wl[k], isBad ? 0xFFA0A0 : 0xFFFFFF, 255, true, 180, 0x000000, 1, 1, 1);
                        cy += 24;
                    }
                }
            }
        } else {
            font.height = 16;
            font.bold = false;
            drawText(ix, iy + (compact ? 46 : 64), readOnly ? "进入分支选项时自动生成" : "点击保存到此槽位 / 空闲", 0x8F867D, 255, false);
        }
    }

    function onMouseEnter() {
        if (!readOnly) { hovered = true; redraw(); }
    }
    function onMouseLeave() {
        if (hovered) { hovered = false; redraw(); }
    }
    function onMouseDown(x, y, button, shift) {
        if (button == mbLeft && !readOnly && onClickFn !== void && slotMeta !== void) {
            onClickFn(slotMeta);
        }
    }
}
"""

ui = read_tjs("engine/OriginalUiRenderer.tjs")
ui = replace_exact(
    ui,
    "class _SCMOriginalUiDialogueRenderer {",
    SAVE_WIDGET_CLASSES + "\nclass _SCMOriginalUiDialogueRenderer {",
    "OriginalUiRenderer add save widget classes",
)
ui = replace_exact(
    ui,
    '    var zBacklog = 700;\n',
    '    var savePanelId = "__save_panel__";\n'
    '    var saveConfirmId = "__save_confirm__";\n'
    '    var zBacklog = 700;\n'
    '    var zSavePanel = 720;\n'
    '    var zSaveConfirm = 750;\n',
    "OriginalUiRenderer save layer IDs",
)
ui = replace_exact(
    ui,
    '    var backlogOpen = false;\n'
    '    var uiHidden = false;\n'
    '    var toastTimer = void;\n'
    '    var onActionCb = void;  // function(actionId)\n',
    '    var backlogOpen = false;\n'
    '    var savePanelOpen = false;\n'
    '    var savePanelMode = "save";  // "save" | "load"\n'
    '    var savePanelWidgets = [];\n'
    '    var saveConfirmWidgets = [];\n'
    '    var confirmVisible = false;\n'
    '    var pendingConfirmSlot = "";\n'
    '    var saveCallbacks = void;    // %[ onSelectSlot(mode, slotId), onSwitchMode(mode), onClose() ]\n'
    '    var uiHidden = false;\n'
    '    var toastTimer = void;\n'
    '    var onActionCb = void;  // function(actionId)\n',
    "OriginalUiRenderer save panel fields",
)

SAVE_PANEL_METHODS = r"""
    // === Independent Save/Load Modal UI (Stage 4 Step 5) ===
    function _clearSaveWidgets() {
        for (var i = 0; i < savePanelWidgets.count; i++) {
            if (savePanelWidgets[i] !== void && isvalid savePanelWidgets[i]) invalidate savePanelWidgets[i];
        }
        savePanelWidgets = [];
    }

    function _clearConfirmWidgets() {
        for (var i = 0; i < saveConfirmWidgets.count; i++) {
            if (saveConfirmWidgets[i] !== void && isvalid saveConfirmWidgets[i]) invalidate saveConfirmWidgets[i];
        }
        saveConfirmWidgets = [];
    }

    function closeConfirm() {
        confirmVisible = false;
        pendingConfirmSlot = "";
        _clearConfirmWidgets();
        if (adapter !== void) adapter.destroyLayer(saveConfirmId);
    }

    function _onConfirmAction(act) {
        var slotId = pendingConfirmSlot;
        var mode = savePanelMode;
        closeConfirm();
        if (act == "yes" && slotId != "" && saveCallbacks !== void && typeof saveCallbacks.onConfirmSlot == "Object") {
            saveCallbacks.onConfirmSlot(mode, slotId);
        }
    }

    function openConfirm(msg, slotId) {
        if (adapter === void || !adapter.ensureReady()) return;
        closeConfirm();
        pendingConfirmSlot = slotId;
        confirmVisible = true;
        adapter.createLayer(saveConfirmId, zSaveConfirm, 1920, 1080);
        adapter.setLayerPos(saveConfirmId, 0, 0);
        var cl = adapter.getLayer(saveConfirmId);
        cl.type = ltAlpha;
        cl.face = dfAuto;
        cl.holdAlpha = false;
        cl.hitType = htMask;
        cl.hitThreshold = 0;
        cl.fillRect(0, 0, 1920, 1080, 0x99000000);

        var mw = 640, mh = 236;
        var mx = (1920 - mw) \ 2;
        var my = (1080 - mh) \ 2;
        cl.fillRect(mx, my, mw, mh, 0xF5221822);
        cl.fillRect(mx, my, mw, 3, 0xFFE8B86A);
        cl.fillRect(mx, my + mh - 3, mw, 3, 0xFFE8B86A);
        cl.fillRect(mx, my, 3, mh, 0xFFE8B86A);
        cl.fillRect(mx + mw - 3, my, 3, mh, 0xFFE8B86A);

        cl.font.face = fontFace;
        cl.font.height = 24;
        font_tmp:
        cl.font.bold = true;
        var tw = cl.font.getTextWidth(msg);
        cl.drawText(mx + (mw - tw) \ 2, my + 58, msg, 0xFFF3D6, 255, true, 220, 0x000000, 1, 1, 1);

        var btnYes = new _SCMSaveActionBtn(global.kag, cl, "yes", "确认", 160, 48, _onConfirmAction, fontFace, true);
        btnYes.setPos(mx + 130, my + 144);
        btnYes.absolute = 10;
        btnYes.visible = true;
        saveConfirmWidgets.add(btnYes);

        var btnNo = new _SCMSaveActionBtn(global.kag, cl, "no", "取消", 160, 48, _onConfirmAction, fontFace, false);
        btnNo.setPos(mx + mw - 290, my + 144);
        btnNo.absolute = 10;
        btnNo.visible = true;
        saveConfirmWidgets.add(btnNo);

        adapter.setLayerVisible(saveConfirmId, true);
    }

    function _onSaveHeaderAction(act) {
        if (act == "close") {
            closeSavePanel();
            if (saveCallbacks !== void && typeof saveCallbacks.onClose == "Object") saveCallbacks.onClose();
        } else if (act == "mode_save" || act == "mode_load") {
            var newMode = (act == "mode_save") ? "save" : "load";
            if (saveCallbacks !== void && typeof saveCallbacks.onSwitchMode == "Object") {
                saveCallbacks.onSwitchMode(newMode);
            }
        }
    }

    function _onSaveSlotClicked(meta) {
        if (meta === void) return;
        if (saveCallbacks !== void && typeof saveCallbacks.onClickSlot == "Object") {
            saveCallbacks.onClickSlot(savePanelMode, meta);
        }
    }

    function _renderSavePanel(mode, slotBundle) {
        if (adapter === void || !adapter.ensureReady()) return;
        closeConfirm();
        _clearSaveWidgets();
        savePanelMode = (mode == "load") ? "load" : "save";

        if (!adapter.hasLayer(savePanelId)) {
            adapter.createLayer(savePanelId, zSavePanel, 1920, 1080);
            adapter.setLayerPos(savePanelId, 0, 0);
        }
        var pl = adapter.getLayer(savePanelId);
        pl.type = ltAlpha;
        pl.face = dfAuto;
        pl.holdAlpha = false;
        pl.hitType = htMask;
        pl.hitThreshold = 0;
        pl.fillRect(0, 0, 1920, 1080, 0xF0171117);
        // Subtle header divider line
        pl.fillRect(60, 96, 1800, 2, 0xFFE8B86A);

        pl.font.face = fontFace;
        pl.font.height = 34;
        pl.font.bold = true;
        var titleText = (savePanelMode == "save") ? "保存进度 (SAVE)" : "读取进度 (LOAD)";
        pl.drawText(64, 34, titleText, 0xFFE9BA, 255, true, 240, 0x000000, 2, 1, 1);

        var btnTabSave = new _SCMSaveActionBtn(global.kag, pl, "mode_save", "保存模式", 150, 48, _onSaveHeaderAction, fontFace, savePanelMode == "save");
        btnTabSave.setPos(1300, 32); btnTabSave.absolute = 10; btnTabSave.visible = true;
        savePanelWidgets.add(btnTabSave);

        var btnTabLoad = new _SCMSaveActionBtn(global.kag, pl, "mode_load", "读取模式", 150, 48, _onSaveHeaderAction, fontFace, savePanelMode == "load");
        btnTabLoad.setPos(1466, 32); btnTabLoad.absolute = 10; btnTabLoad.visible = true;
        savePanelWidgets.add(btnTabLoad);

        var btnClose = new _SCMSaveActionBtn(global.kag, pl, "close", "回到游戏 (ESC)", 220, 48, _onSaveHeaderAction, fontFace, false);
        btnClose.setPos(1640, 32); btnClose.absolute = 10; btnClose.visible = true;
        savePanelWidgets.add(btnClose);

        // Quick & Auto cards (compact row y=114..230)
        var qMeta = (slotBundle !== void) ? slotBundle.quick : void;
        var aMeta = (slotBundle !== void) ? slotBundle.auto : void;

        var qCard = new _SCMSaveSlotCard(global.kag, pl, qMeta, "Q.SAVE / 快速存档", 888, 116, true, false, _onSaveSlotClicked, fontFace);
        qCard.setPos(60, 114); qCard.absolute = 10; qCard.visible = true;
        savePanelWidgets.add(qCard);

        var autoReadOnly = (savePanelMode == "save");
        var aCard = new _SCMSaveSlotCard(global.kag, pl, aMeta, "AUTO / 自动存档", 888, 116, true, autoReadOnly, _onSaveSlotClicked, fontFace);
        aCard.setPos(972, 114); aCard.absolute = 10; aCard.visible = true;
        savePanelWidgets.add(aCard);

        // 12 normal slots in 3 columns x 4 rows (y=252..1030)
        var normList = (slotBundle !== void && typeof slotBundle.normal == "Object") ? slotBundle.normal : [];
        var colW = 580, rowH = 178, gapX = 30, gapY = 22;
        for (var i = 0; i < 12; i++) {
            var meta = (i < normList.count) ? normList[i] : %[ "slotId" => "slot_%02d".sprintf(i + 1), "status" => "empty" ];
            var col = i % 3;
            var row = i \ 3;
            var cx = 60 + col * (colW + gapX);
            var cy = 252 + row * (rowH + gapY);
            var badge = "SLOT %02d".sprintf(i + 1);
            var card = new _SCMSaveSlotCard(global.kag, pl, meta, badge, colW, rowH, false, false, _onSaveSlotClicked, fontFace);
            card.setPos(cx, cy);
            card.absolute = 10;
            card.visible = true;
            savePanelWidgets.add(card);
        }

        savePanelOpen = true;
        if (backlogOpen) closeBacklog();
        adapter.setLayerVisible(winLayerId, false);
        adapter.setLayerVisible(textLayerId, false);
        adapter.setLayerVisible(savePanelId, true);
    }

    function openSavePanel(mode, slotBundle, callbacks = void) {
        if (callbacks !== void) saveCallbacks = callbacks;
        _renderSavePanel(mode, slotBundle);
    }

    function refreshSavePanel(slotBundle) {
        if (!savePanelOpen) return;
        _renderSavePanel(savePanelMode, slotBundle);
    }

    function closeSavePanel() {
        closeConfirm();
        _clearSaveWidgets();
        savePanelOpen = false;
        if (adapter !== void) adapter.destroyLayer(savePanelId);
        if (!uiHidden && !backlogOpen && adapter !== void) {
            if (adapter.hasLayer(winLayerId)) adapter.setLayerVisible(winLayerId, true);
            if (adapter.hasLayer(textLayerId)) adapter.setLayerVisible(textLayerId, true);
        }
    }
"""

ui = replace_exact(
    ui,
    "    function setHidden(hidden) {",
    SAVE_PANEL_METHODS + "\n    function setHidden(hidden) {",
    "OriginalUiRenderer add save panel methods",
)
# Also prevent accidental label typo `font_tmp:` (not valid TJS2)
ui = ui.replace("        font_tmp:\n", "")

ui = replace_exact(
    ui,
    "        if (!uiHidden && !backlogOpen) {",
    "        if (!uiHidden && !backlogOpen && !savePanelOpen) {",
    "OriginalUiRenderer render visibility guard",
)
ui = replace_exact(
    ui,
    "        if (!uiHidden && adapter !== void) {\n"
    "            if (adapter.hasLayer(winLayerId)) adapter.setLayerVisible(winLayerId, true);\n"
    "            if (adapter.hasLayer(textLayerId)) adapter.setLayerVisible(textLayerId, true);\n"
    "        }",
    "        if (!uiHidden && !savePanelOpen && adapter !== void) {\n"
    "            if (adapter.hasLayer(winLayerId)) adapter.setLayerVisible(winLayerId, true);\n"
    "            if (adapter.hasLayer(textLayerId)) adapter.setLayerVisible(textLayerId, true);\n"
    "        }",
    "OriginalUiRenderer closeBacklog visibility guard",
)
ui = replace_exact(
    ui,
    "    function clear() {\n"
    "        _hideToast();",
    "    function clear() {\n"
    "        closeConfirm();\n"
    "        _clearSaveWidgets();\n"
    "        savePanelOpen = false;\n"
    "        saveCallbacks = void;\n"
    "        _hideToast();",
    "OriginalUiRenderer clear save widgets",
)
ui = replace_exact(
    ui,
    "        if (adapter !== void) {\n"
    "            adapter.destroyLayer(backlogId);",
    "        if (adapter !== void) {\n"
    "            adapter.destroyLayer(saveConfirmId);\n"
    "            adapter.destroyLayer(savePanelId);\n"
    "            adapter.destroyLayer(backlogId);",
    "OriginalUiRenderer clear destroy save layers",
)
write_tjs("engine/OriginalUiRenderer.tjs", ui)

# --- 2. Patch scripts/main.tjs ---
m = read_tjs("scripts/main.tjs")
m = replace_exact(
    m,
    '    var name = "自定义剧情模式 (Stage 4 Step 3)";\n'
    '    var version = "0.4.4";',
    '    var name = "自定义剧情模式 (Stage 4 Step 5)";\n'
    '    var version = "0.4.5";',
    "main.tjs version/name",
)
m = replace_exact(
    m,
    '    var uiRenderer = void;\n'
    '    var modulesLoaded = false;',
    '    var uiRenderer = void;\n'
    '    var saveMgr = void;\n'
    '    var savePanelBridge = void;\n'
    '    var autoSaveEnabled = true;\n'
    '    var modulesLoaded = false;',
    "main.tjs fields",
)
m = replace_exact(
    m,
    '            "engine/OriginalUiRenderer.tjs"\n'
    '        ];',
    '            "engine/OriginalUiRenderer.tjs",\n'
    '            "engine/SaveManager.tjs"\n'
    '        ];',
    "main.tjs ensureModules",
)
m = replace_exact(
    m,
    '            ns.logInfo("All Stage 4 Step 3 engine modules loaded.");',
    '            ns.logInfo("All Stage 4 Step 5 engine modules loaded.");',
    "main.tjs loaded log",
)
m = replace_exact(
    m,
    '        if (uiRenderer !== void && uiRenderer.backlogOpen) return;\n'
    '        if (choiceMgr !== void && choiceMgr.isActive) return;',
    '        if (uiRenderer !== void && (uiRenderer.backlogOpen || uiRenderer.savePanelOpen)) return;\n'
    '        if (choiceMgr !== void && choiceMgr.isActive) return;',
    "main.tjs _onAutoTick guard",
)
m = replace_exact(
    m,
    '        } else {\n'
    '            if (uiRenderer !== void) {\n'
    '                uiRenderer.showToast("独立存档 / 系统设置将在阶段 4 第六步接入");\n'
    '            }\n'
    '        }',
    '        } else if (act == "qsave") {\n'
    '            if (saveMgr !== void && saveMgr.quickSave()) {\n'
    '                if (uiRenderer !== void) uiRenderer.showToast("已快速保存进度 (Q.SAVE)");\n'
    '            } else if (uiRenderer !== void) {\n'
    '                uiRenderer.showToast("快速存档失败：" + (saveMgr !== void ? saveMgr.lastError : "未就绪"));\n'
    '            }\n'
    '        } else if (act == "qload") {\n'
    '            if (saveMgr !== void && saveMgr.quickLoad()) {\n'
    '                if (uiRenderer !== void) uiRenderer.showToast("已读取快速存档 (Q.LOAD)");\n'
    '            } else if (uiRenderer !== void) {\n'
    '                uiRenderer.showToast("快速读档失败：" + (saveMgr !== void ? saveMgr.lastError : "未就绪"));\n'
    '            }\n'
    '        } else if (act == "save") {\n'
    '            _openSaveLoadPanel("save");\n'
    '        } else if (act == "load") {\n'
    '            _openSaveLoadPanel("load");\n'
    '        } else {\n'
    '            if (uiRenderer !== void) {\n'
    '                uiRenderer.showToast("系统设置将在后续阶段接入");\n'
    '            }\n'
    '        }',
    "main.tjs _onUiAction save wiring",
)

SAVE_HELPERS = r"""    function _onSavePanelClose() {
        if (engine !== void && engine.state == "paused") {
            // Leave pause state controlled by user
        }
    }

    function _onSavePanelSwitchMode(newMode) {
        if (uiRenderer !== void && saveMgr !== void) {
            uiRenderer.openSavePanel(newMode, saveMgr.listAllSlots(), savePanelBridge);
        }
    }

    function _onSaveSlotClick(mode, meta) {
        if (uiRenderer === void || saveMgr === void || meta === void) return;
        var sid = meta.slotId;
        var disp = (sid == "quick") ? "Q.SAVE 快速存档" : ((sid == "auto") ? "AUTO 自动存档" : sid.toUpperCase());
        if (mode == "save") {
            if (sid == "auto") return;
            if (meta.exists) {
                uiRenderer.openConfirm("确定覆盖 " + disp + " 吗？", sid);
            } else {
                _onSaveSlotConfirm("save", sid);
            }
        } else {
            if (!meta.exists || meta.status == "empty") {
                uiRenderer.showToast(disp + " 为空槽位");
                return;
            }
            if (meta.status != "ok") {
                uiRenderer.showToast("无法读取 " + disp + "：" + meta.error);
                return;
            }
            uiRenderer.openConfirm("确定读取 " + disp + " 吗？", sid);
        }
    }

    function _onSaveSlotConfirm(mode, slotId) {
        if (saveMgr === void || uiRenderer === void) return;
        if (mode == "save") {
            if (saveMgr.saveSlot(slotId, "")) {
                uiRenderer.refreshSavePanel(saveMgr.listAllSlots());
                uiRenderer.showToast("已保存到 " + slotId.toUpperCase());
            } else {
                uiRenderer.showToast("保存失败：" + saveMgr.lastError);
            }
        } else {
            if (saveMgr.loadSlot(slotId)) {
                uiRenderer.showToast("已读取 " + slotId.toUpperCase());
            } else {
                uiRenderer.showToast("读取失败：" + saveMgr.lastError);
            }
        }
    }

    function _openSaveLoadPanel(mode) {
        if (uiRenderer === void || saveMgr === void) return;
        autoMode = false;
        skipMode = false;
        uiRenderer.setQuickButtonActive("auto", false);
        uiRenderer.setQuickButtonActive("skip", false);
        _ensureAutoTimer();
        savePanelBridge = %[
            "onClickSlot" => _onSaveSlotClick,
            "onConfirmSlot" => _onSaveSlotConfirm,
            "onSwitchMode" => _onSavePanelSwitchMode,
            "onClose" => _onSavePanelClose
        ];
        uiRenderer.openSavePanel(mode, saveMgr.listAllSlots(), savePanelBridge);
    }

    function _onChoicePromptWithAutoSave(eng, promptText, options, choiceMeta = void) {
        if (autoSaveEnabled && saveMgr !== void) {
            try { saveMgr.autoSave("choice"); } catch (e) {}
        }
        if (choiceBridge !== void) choiceBridge.handle(eng, promptText, options, choiceMeta);
    }

"""

m = replace_exact(
    m,
    "    function _advanceAction() {",
    SAVE_HELPERS + "    function _advanceAction() {",
    "main.tjs add save helpers",
)
m = replace_exact(
    m,
    "        if (uiRenderer !== void && uiRenderer.backlogOpen) {\n"
    "            uiRenderer.closeBacklog();\n"
    "            return;\n"
    "        }",
    "        if (uiRenderer !== void && uiRenderer.savePanelOpen) {\n"
    "            return;\n"
    "        }\n"
    "        if (uiRenderer !== void && uiRenderer.backlogOpen) {\n"
    "            uiRenderer.closeBacklog();\n"
    "            return;\n"
    "        }",
    "main.tjs _advanceAction guard",
)
m = replace_exact(
    m,
    "        } else if (button == mbRight) {\n"
    "            if (uiRenderer !== void && uiRenderer.backlogOpen) {\n"
    "                uiRenderer.closeBacklog();\n"
    "            } else {\n"
    "                close();\n"
    "            }\n"
    "        }",
    "        } else if (button == mbRight) {\n"
    "            if (uiRenderer !== void && uiRenderer.confirmVisible) {\n"
    "                uiRenderer.closeConfirm();\n"
    "            } else if (uiRenderer !== void && uiRenderer.savePanelOpen) {\n"
    "                uiRenderer.closeSavePanel();\n"
    "            } else if (uiRenderer !== void && uiRenderer.backlogOpen) {\n"
    "                uiRenderer.closeBacklog();\n"
    "            } else {\n"
    "                close();\n"
    "            }\n"
    "        }",
    "main.tjs mbRight priority",
)
m = replace_exact(
    m,
    '        ns.logInfo("=== Opening Custom Story Demo (Stage 4 Step 3) ===");',
    '        ns.logInfo("=== Opening Custom Story Demo (Stage 4 Step 5) ===");',
    "main.tjs open log",
)
m = replace_exact(
    m,
    "        engine.onChoicePrompt = choiceBridge.handle;\n",
    "        engine.onChoicePrompt = _onChoicePromptWithAutoSave;\n"
    "        saveMgr     = new global.SenrenCustomMod.SaveManagerClass(ns);\n"
    "        saveMgr.attach(%[\n"
    '            "engine" => engine,\n'
    '            "adapter" => adapter,\n'
    '            "sceneMgr" => sceneMgr,\n'
    '            "charMgr" => charMgr,\n'
    '            "audioMgr" => audioMgr,\n'
    '            "dlgMgr" => dlgMgr,\n'
    '            "choiceMgr" => choiceMgr,\n'
    '            "waitMgr" => waitMgr,\n'
    '            "uiRenderer" => uiRenderer\n'
    "        ]);\n",
    "main.tjs init saveMgr",
)
m = replace_exact(
    m,
    "        if (engine !== void) { engine.stop(); engine = void; }",
    "        if (saveMgr !== void) { saveMgr.dispose(); saveMgr = void; }\n"
    "        savePanelBridge = void;\n"
    "        if (engine !== void) { engine.stop(); engine = void; }",
    "main.tjs close dispose saveMgr",
)
m = replace_exact(
    m,
    "            if (key == vkEsc) {\n"
    "                if (uiRenderer !== void && uiRenderer.backlogOpen) uiRenderer.closeBacklog();\n"
    "                else if (choiceMgr !== void && choiceMgr.isActive && choiceMgr.tryCancel()) { /* cancelled back to story */ }\n"
    "                else close();\n"
    "                return true;\n"
    "            }",
    "            if (key == vkEsc) {\n"
    "                if (uiRenderer !== void && uiRenderer.confirmVisible) uiRenderer.closeConfirm();\n"
    "                else if (uiRenderer !== void && uiRenderer.savePanelOpen) uiRenderer.closeSavePanel();\n"
    "                else if (uiRenderer !== void && uiRenderer.backlogOpen) uiRenderer.closeBacklog();\n"
    "                else if (choiceMgr !== void && choiceMgr.isActive && choiceMgr.tryCancel()) { /* cancelled back to story */ }\n"
    "                else close();\n"
    "                return true;\n"
    "            }\n"
    "            if (uiRenderer !== void && uiRenderer.savePanelOpen) {\n"
    "                return true;\n"
    "            }",
    "main.tjs ESC priority",
)
write_tjs("scripts/main.tjs", m)
print("UI & MAIN.TJS PATCHED SUCCESSFULLY.")
