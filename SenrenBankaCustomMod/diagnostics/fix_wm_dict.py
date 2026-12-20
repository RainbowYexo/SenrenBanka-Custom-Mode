from pathlib import Path
p = Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod\engine\WaitManager.tjs")
t = p.read_bytes().decode("utf-16").replace("\r\n", "\n")
helper = (
    "    function _copyDict(src) {\n"
    "        var dst = %[];\n"
    '        if (typeof src == "Object" && src !== void && src !== null) {\n'
    "            var a = [];\n"
    "            a.assign(src);\n"
    "            for (var i = 0; i < a.count; i += 2) dst[a[i]] = a[i + 1];\n"
    "        }\n"
    "        return dst;\n"
    "    }\n\n"
)
assert "        var o = %[];\n        o.assign(opts);" in t
t = t.replace("    function waitTimeout(ms, onComplete, opts = %[]) {", helper + "    function waitTimeout(ms, onComplete, opts = %[]) {", 1)
t = t.replace("        var o = %[];\n        o.assign(opts);", "        var o = _copyDict(opts);")
p.write_bytes(b"\xff\xfe" + t.encode("utf-16le"))
print("Patched WaitManager.tjs _copyDict OK")
