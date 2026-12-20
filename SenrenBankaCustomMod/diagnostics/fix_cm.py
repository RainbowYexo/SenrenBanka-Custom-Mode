from pathlib import Path

cm = Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod\engine\CharacterManager.tjs")
t = cm.read_bytes().decode("utf-16").replace("\r\n", "\n").replace("\r", "\n")
# Remove double blank lines caused by prior CRLF doubling only if needed; replace exact block cleanly
old = (
    '        if (typeof meta.offsetY != "undefined") {\n'
    '            st.positionY = adapter.height + int(meta.offsetY);\n'
    '        }'
)
# Handle possible blank line between lines
if old not in t:
    old = (
        '        if (typeof meta.offsetY != "undefined") {\n\n'
        '            st.positionY = adapter.height + int(meta.offsetY);\n\n'
        '        }'
    )
new = (
    '        var _cmeta = (engine !== void && typeof engine.characters[charId] == "Object") ? engine.characters[charId] : void;\n'
    '        if (_cmeta !== void && typeof _cmeta.offsetY != "undefined") {\n'
    '            st.positionY = adapter.height + int(_cmeta.offsetY);\n'
    '        }'
)
assert t.count(old) == 1, f"Expected 1 match, got {t.count(old)}"
t = t.replace(old, new, 1)
cm.write_bytes(b"\xff\xfe" + t.encode("utf-16le"))
print("FIXED CharacterManager.tjs cleanly (UTF-16LE BOM, clean LF)")
