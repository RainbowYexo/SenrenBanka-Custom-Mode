from pathlib import Path

p = Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod\engine\OriginalUiRenderer.tjs")
t = p.read_bytes().decode("utf-16").replace("\r\n", "\n")

# 1. Auto-select first visible non-empty 60x60 frame in clickglyph.png
old_cg = '''    var clickX = 1561;
    var clickY = 152;     // 969 - 817'''
new_cg = '''    var clickX = 1561;
    var clickY = 152;     // 969 - 817
    var clickFrameY = 0;'''
assert old_cg in t
t = t.replace(old_cg, new_cg, 1)

old_load_cg = '''                try {
                    clickGlyphCache.loadImages("image/sys/clickglyph.png");
                } catch (eg) {'''
new_load_cg = '''                try {
                    clickGlyphCache.loadImages("image/sys/clickglyph.png");
                    // Pick first non-empty 60x60 frame (some sheets start with blank fade-in frame)
                    var frames = clickGlyphCache.imageHeight \\ 60;
                    for (var f = 0; f < frames; f++) {
                        var fy = f * 60;
                        if (clickGlyphCache.getMaskPixel(30, fy + 30) > 40) {
                            clickFrameY = fy;
                            break;
                        }
                    }
                } catch (eg) {'''
assert old_load_cg in t
t = t.replace(old_load_cg, new_load_cg, 1)

t = t.replace(
    "l.operateRect(clickX, clickY, clickGlyphCache, 0, 0, 60, 60, omAlpha, 255);",
    "l.operateRect(clickX, clickY, clickGlyphCache, 0, clickFrameY, 60, 60, omAlpha, 255);",
    1
)

# 2. Show parent group `_back` for @back:defo + ensure crisp bottom-right button label on backlog
old_bl = '''                dl.setVisible("@back:defo", true);
                dl.updateDisp();'''
new_bl = '''                try { dl.setVisible("_back", true); } catch (egb) {}
                dl.setVisible("@back:defo", true);
                dl.updateDisp();'''
assert old_bl in t
t = t.replace(old_bl, new_bl, 1)

old_btn = '''        if (backlogCloseBtn === void || !isvalid backlogCloseBtn) {
            backlogCloseBtn = new _SCMBacklogCloseLayer(global.kag, bl, 250, 70, _onBacklogCloseClick);
            backlogCloseBtn.setPos(1615, 993); // exact @back:defo rect from backlog_cn.pimg!
            backlogCloseBtn.absolute = zBacklog + 10;
            backlogCloseBtn.visible = true;
        }'''
new_btn = '''        if (backlogCloseBtn === void || !isvalid backlogCloseBtn) {
            backlogCloseBtn = new _SCMBacklogCloseLayer(global.kag, bl, 250, 70, _onBacklogCloseClick);
            backlogCloseBtn.setPos(1615, 993); // exact @back:defo rect from backlog_cn.pimg!
            backlogCloseBtn.absolute = zBacklog + 10;
            backlogCloseBtn.face = dfAuto;
            backlogCloseBtn.holdAlpha = false;
            backlogCloseBtn.fillRect(0, 0, 250, 70, 0xEEEDE5D8);
            backlogCloseBtn.fillRect(0, 0, 250, 2, 0xFF8C6B4A);
            backlogCloseBtn.fillRect(0, 68, 250, 2, 0xFF8C6B4A);
            backlogCloseBtn.fillRect(0, 0, 2, 70, 0xFF8C6B4A);
            backlogCloseBtn.fillRect(248, 0, 2, 70, 0xFF8C6B4A);
            backlogCloseBtn.font.face = fontFace;
            backlogCloseBtn.font.height = 22;
            backlogCloseBtn.font.bold = true;
            var rlbl = "回到游戏 (ESC)";
            var rw = backlogCloseBtn.font.getTextWidth(rlbl);
            backlogCloseBtn.drawText((250 - rw) \\ 2, 23, rlbl, 0x3D2A24, 255, false);
            backlogCloseBtn.visible = true;
        }'''
assert old_btn in t
t = t.replace(old_btn, new_btn, 1)

p.write_bytes(b"\xff\xfe" + t.encode("utf-16le"))
print("Polished OriginalUiRenderer.tjs (clickglyph auto-frame + backlog return button)")
