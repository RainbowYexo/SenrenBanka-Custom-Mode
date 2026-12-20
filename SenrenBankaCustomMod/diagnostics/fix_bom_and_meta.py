import json
from pathlib import Path

root = Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod")
for rel in ("stories/demo/story.json", "stories/manifest.json"):
    p = root / rel
    raw = p.read_bytes()
    while raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    txt = raw.decode("utf-8")
    json.loads(txt)
    p.write_bytes(b"\xef\xbb\xbf" + txt.encode("utf-8"))
    print(f"FIXED single BOM: {rel} ({p.read_bytes()[:6].hex()})")

cm = root / "engine/CharacterManager.tjs"
t = cm.read_bytes().decode("utf-16").replace("\r\n", "\n")
old = (
    '        if (typeof meta.offsetY != "undefined") {\n'
    '            st.positionY = adapter.height + int(meta.offsetY);\n'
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
cm.write_text(t, encoding="utf-16")
print("FIXED CharacterManager.tjs _cmeta scope (UTF-16LE BOM)")
