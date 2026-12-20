from pathlib import Path

ROOT = Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod")
oa = ROOT / "engine/OriginalAssetAdapter.tjs"
t = oa.read_bytes().decode("utf-16").replace("\r\r\n", "\n").replace("\r\n", "\n").replace("\r", "\n")

old_pimg = '''                if (typeof diffName == "String" && diffName != "") {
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
                }'''

new_pimg = '''                if (typeof diffName == "String" && diffName != "") {
                    try {
                        srcLay.hideAll();
                        var parts = diffName.split(":");
                        for (var i = parts.count - 1; i >= 0; i--) {
                            var nm = parts[i].trim();
                            if (nm != "") srcLay.setVisible(nm, true);
                        }
                        try { srcLay.setDiff(diffName); } catch (esd) {}
                        srcLay.updateDisp();
                    } catch (ed) {
                        _log("WARN", "PSDLayer diff select warning (" + diffName + "): " + ed.message);
                    }
                } else {
                    try { srcLay.updateDisp(); } catch (eu2) {}
                }'''

assert t.count(old_pimg) == 1, f"old_pimg count={t.count(old_pimg)}"
t = t.replace(old_pimg, new_pimg, 1)

old_stretch = '''            // Preserve aspect ratio: "cover" fills screen cleanly (e.g. 2220x1280 BGs), "contain" shows full image
            var ratioX = real(stageW) / real(sw);
            var ratioY = real(stageH) / real(sh);
            var scale = (fitMode == "contain") ? ((ratioX < ratioY) ? ratioX : ratioY) : ((ratioX > ratioY) ? ratioX : ratioY);
            var dw = int(Math.round(sw * scale));
            var dh = int(Math.round(sh * scale));
            var dx = (stageW - dw) \\ 2;
            var dy = (stageH - dh) \\ 2;
            targetLayer.stretchCopy(dx, dy, dw, dh, srcLay, 0, 0, sw, sh, stFastLinear);'''

new_stretch = '''            // Auto-crop transparent horizontal overscan borders (e.g. 2220x1280 bgimage.xp3 has L/R 50px alpha margin)
            var srcX = 0, srcY = 0, srcW = sw, srcH = sh;
            if (!isPsd && sw > 200 && sh > 200) {
                var lEdge = 0;
                while (lEdge < 120 && srcLay.getMaskPixel(lEdge, sh \\ 2) < 10) lEdge++;
                var rEdge = 0;
                while (rEdge < 120 && srcLay.getMaskPixel(sw - 1 - rEdge, sh \\ 2) < 10) rEdge++;
                if (lEdge > 0 || rEdge > 0) {
                    srcX = lEdge;
                    srcW = sw - lEdge - rEdge;
                }
            }
            // Preserve aspect ratio: "cover" fills screen edge-to-edge, "contain" shows full image
            var ratioX = real(stageW) / real(srcW);
            var ratioY = real(stageH) / real(srcH);
            var scale = (fitMode == "contain") ? ((ratioX < ratioY) ? ratioX : ratioY) : ((ratioX > ratioY) ? ratioX : ratioY);
            var dw = int(Math.round(srcW * scale));
            var dh = int(Math.round(srcH * scale));
            var dx = (stageW - dw) \\ 2;
            var dy = (stageH - dh) \\ 2;
            targetLayer.stretchCopy(dx, dy, dw, dh, srcLay, srcX, srcY, srcW, srcH, stFastLinear);'''

assert t.count(old_stretch) == 1, f"old_stretch count={t.count(old_stretch)}"
t = t.replace(old_stretch, new_stretch, 1)

oa.write_bytes(b"\xff\xfe" + t.encode("utf-16le"))
print("Updated OriginalAssetAdapter.tjs (UTF-16LE BOM, clean LF)")
