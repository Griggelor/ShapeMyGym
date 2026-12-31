"""Prüft die im Offline-Pilot tatsächlich verwendeten DEX-Befehle ohne Android-SDK.

Nur für den fest definierten lokalen Quellstand. Kein Loader für fremde Programme.
Alle simulierten Methodenaufrufe werden als Daten gesammelt, niemals ausgeführt.
"""
from pathlib import Path
import re
import runpy
from struct import unpack_from


HERE = Path(__file__).resolve().parent
APP = "Lde/shapemygym/club/offline/OfflineActivity;"
WEB = "Landroid/webkit/WebView;"
ACT = "Landroid/app/Activity;"
CLIENT = "Landroid/webkit/WebViewClient;"
SETTINGS = "Landroid/webkit/WebSettings;"


def require(condition, part):
    if not condition:
        raise ValueError(f"Unpassender Offline-Code · {part}")


def decode(d):
    def read(offset, layout="I"):
        return unpack_from("<" + layout, d, offset)

    def variable(offset):
        v = 0
        for n in range(5):
            item = d[offset + n]
            v += (item & 127) << (7 * n)
            if item < 128:
                return v, offset + n + 1
        raise ValueError("Überlange Zahl")

    def parameters(pos):
        if not pos:
            return ()
        return tuple(types[t] for t in read(pos + 4, "H" * read(pos)[0]))

    require(d[:8] == b"dex\n035\0" and read(32)[0] == len(d), "Header")
    ns, so, nt, to, np, po, nf, fo, nm, mo, nc, co = read(56, "12I")
    require((nf, nc) == (2, 1), "Tabellengröße")
    words = []
    for pos in read(so, "I" * ns):
        length, start = variable(pos)
        require(d[start + length] == 0, "Textende")
        words.append(d[start:start + length].decode("ascii"))
    types = [words[i] for i in read(to, "I" * nt)]
    prototypes = []
    for i in range(np):
        short, ret, args = read(po + 12 * i, "III")
        signature = (types[ret],) + parameters(args)
        require(words[short] == "".join("L" if x.startswith("[") else x[0] for x in signature), "Kurzform")
        prototypes.append(signature)
    methods = []
    for i in range(nm):
        owner, proto, name = read(mo + 8 * i, "HHI")
        methods.append((types[owner], words[name], *prototypes[proto]))
    for table in (words, types, prototypes, methods):
        require(table == sorted(set(table)), "Indexreihenfolge")
    owner, field_type, name = read(fo, "HHI")
    require(types[owner] == types[field_type] == "Landroid/graphics/Bitmap$CompressFormat;" and
            words[name] == "JPEG", "JPEG-Feld")
    owner, field_type, name = read(fo + 8, "HHI")
    require((types[owner], types[field_type], words[name]) == (APP, WEB, "web"), "Instanzfeld")
    own, flags, parent, interfaces, _, directory, cursor, _ = read(co, "8I")
    require((types[own], flags, types[parent]) == (APP, 0x11, ACT), "Klasse")
    require(parameters(interfaces) == ("Landroid/webkit/ValueCallback;", "Ljava/lang/Runnable;"), "Schnittstelle")
    require(d[cursor:cursor + 6] == bytes((0, 1, 1, 6, 1, 2)), "Klassendaten")
    cursor += 6
    cl, fields, count, params, entry, aset = read(directory, "6I")
    require((cl, fields, count, params) == (0, 0, 1, 0)
            and methods[entry] == (APP, "takePhoto", "V"), "Genau ein Kameraaufruf")
    count, item = read(aset, "II")
    ann, pos = variable(item + 1)
    require(count == d[item] == 1 and d[pos] == 0 and
            types[ann] == "Landroid/webkit/JavascriptInterface;", "JS-Freigabe")
    routines = {}
    for i, (name, flags, arguments) in enumerate((
        ("<init>", 0x10001, ()),
        ("onActivityResult", 4, ("I", "I", "Landroid/content/Intent;")),
        ("onBackPressed", 1, ()), ("onCreate", 4, ("Landroid/os/Bundle;",)), ("onReceiveValue", 1, ("Ljava/lang/Object;",)),
        ("run", 1, ()), ("takePhoto", 1, ())
    )):
        if i < 2:
            index = 0
        delta, cursor = variable(cursor)
        access, cursor = variable(cursor)
        off, cursor = variable(cursor)
        index += delta
        require(access == flags and methods[index] == (APP, name, "V", *arguments), "Methodenliste")
        n, inputs, outputs, tries, debug, size = read(off, "HHHHII")
        require(inputs == len(arguments) + 1 and not debug and off % 4 == 0, "Methodenkopf")
        code = read(off + 16, "H" * size)
        require(tries == int(name in ("run", "onActivityResult")), "Fehlerpfade")
        fallback = {}
        if tries:
            table = (off + 16 + 2 * size + 3) & ~3
            start, length, catch, groups, catches = read(table, "IHHBB")
            error, pos = variable(table + 10)
            handler, _ = variable(pos)
            require(catch == groups == catches == 1 and types[error] == "Ljava/lang/RuntimeException;"
                    and start < start + length < handler < size and code[handler] == 0x010d, "Ausnahme")
            fallback = dict.fromkeys(range(start, start + length), handler)
        routines[name] = (n, inputs, outputs, code, fallback)
    return words, types, methods, routines


def check(dex_data=None):
    if dex_data is None:
        dex_data = runpy.run_path(str(HERE / "host.py"))["dex"]()
    words, types, methods, routines = decode(dex_data)
    instance = {}
    events = []

    def simulate(name, *args, url=None, fail=None, image="Bitmap", size=1000, compress=True):
        count, inputs, outputs, code, fallback = routines[name]
        require(inputs == len(args) + 1, "Parameter")
        regs = [None] * (count - inputs) + ["this", *args]
        position = 0
        previous = None
        for _ in range(len(code)):
            unit = code[position]
            op, aa = unit & 255, unit >> 8
            a, b = aa & 15, aa >> 4
            if op == 0x0e:
                require(position + 1 == len(code), "Rückkehr")
                return
            if op in (0x6e, 0x6f, 0x70, 0x71):
                target = methods[code[position + 1]]
                index = code[position + 2]
                argv = tuple(regs[(index >> (4 * j)) & 15] for j in range(b))
                require(a == 0 and b == len(target) - (3 if op == 0x71 else 2) and b <= outputs, "Aufrufgröße")
                require(all(x is not None for x in argv), "Initialisierung")
                events.append((op, target, argv))
                previous = None
                if fail == target[1]:
                    require(position in fallback, "Abbruchpfad fehlt")
                    position = fallback[position]
                    continue
                if target[1] == "getUrl":
                    previous = url or page
                if target[1] == "getParcelableExtra":
                    require(argv == ("intent", "data"), "Vorschaubild")
                    previous = image
                if target[1] == "getByteCount":
                    previous = size
                if target[1] == "compress":
                    require(argv == ("Bitmap", "JPEG", 85, "Ljava/io/ByteArrayOutputStream;"), "Kompression")
                    previous = int(compress)
                if target[1] == "toByteArray":
                    previous = "bytes"
                if target[1] == "encodeToString":
                    require(op == 0x71 and argv == ("bytes", 2), "Base64")
                    previous = "/9j/AP/Z"
                if target[1] == "concat":
                    previous = "".join(argv)
                if target[1] == "getSettings":
                    previous = SETTINGS
                if target[1] == "equals":
                    previous = int(argv[0] == argv[1])
                position += 3
            elif op in (0x38, 0x33, 0x36, 0x29):
                jump = (op == 0x29 or (op == 0x38 and not regs[aa]) or
                        (op == 0x33 and regs[a] != regs[b]) or (op == 0x36 and regs[a] > regs[b]))
                position += code[position + 1] if jump else 2
            elif op == 0x0d:
                regs[aa] = "exception"
                position += 1
            elif op in (0x13, 0x15):
                regs[aa] = code[position + 1] << (16 if op == 0x15 else 0)
                position += 2
            elif op == 0x62:
                require(code[position + 1] == 0, "Ausgabeformat")
                regs[aa] = "JPEG"
                position += 2
            elif op in (0x20, 0x1f):
                require(types[code[position + 1]] == "Landroid/graphics/Bitmap;", "Bitmap-Typ")
                if op == 0x20:
                    regs[a] = int(regs[b] == "Bitmap")
                else:
                    require(regs[aa] == "Bitmap", "Vorschau fehlt")
                position += 2
            elif op == 0x39:
                position += code[position + 1] if regs[aa] else 2
            elif op == 0x22:
                regs[aa] = types[code[position + 1]]
                position += 2
            elif op in (0x0a, 0x0c):
                require(previous is not None and (op == 0x0a) == isinstance(previous, int), "Rückgabewert")
                regs[aa] = previous
                previous = None
                position += 1
            elif op == 0x12:
                regs[a] = b - 16 if b >= 8 else b
                position += 1
            elif op == 0x1a:
                regs[aa] = words[code[position + 1]]
                position += 2
            elif op in (0x54, 0x5b):
                require(regs[b] == "this" and code[position + 1] == 1, "Feldinhaber")
                if op == 0x5b:
                    instance["web"] = regs[a]
                else:
                    regs[a] = instance["web"]
                position += 2
            else:
                raise ValueError(f"Unerwarteter Befehl {op:#x}")
        raise ValueError("Keine Rückkehr")

    simulate("<init>")
    simulate("onCreate", "bundle")
    require(instance == {"web": WEB}, "Ansicht merken")
    calls = len(events)
    simulate("onBackPressed")
    simulate("onReceiveValue", "true")
    require(not any(ev[1][1] == "finish" for ev in events), "Rückkehr zur Übersicht")
    simulate("onReceiveValue", "false")
    require(events[-1][1][1] == "finish", "Aktivität schließen")
    java = (HERE / "OfflineActivity.java").read_text(encoding="utf-8")
    page = "file:///android_asset/club/index.html"
    back = "typeof window.shapemygymNativeBack==='function'&&window.shapemygymNativeBack()"
    require(page in java and back in java, "Java-Referenz")
    options = re.findall(r"settings\.(\w+)\((true|false)\);", java)
    require(len(options) == 9 and [k for k, v in options if v == "true"] ==
            ["setBlockNetworkLoads", "setJavaScriptEnabled"], "Optionen")
    expected = [
        (0x70, (ACT, "<init>", "V"), ("this",)),
        (0x6f, (ACT, "onCreate", "V", "Landroid/os/Bundle;"), ("this", "bundle")),
        (0x70, (WEB, "<init>", "V", "Landroid/content/Context;"), (WEB, "this")),
        (0x6e, (WEB, "getSettings", SETTINGS), (WEB,)),
        *((0x6e, (SETTINGS, key, "V", "Z"), (SETTINGS, int(flag == "true"))) for key, flag in options),
        (0x70, (CLIENT, "<init>", "V"), (CLIENT,)),
        (0x6e, (WEB, "setWebViewClient", "V", CLIENT), (WEB, CLIENT)),
        (0x6e, (ACT, "setContentView", "V", "Landroid/view/View;"), ("this", WEB)),
        (0x6e, (WEB, "addJavascriptInterface", "V", "Ljava/lang/Object;", "Ljava/lang/String;"),
         (WEB, "this", "GymCamera")),
        (0x6e, (WEB, "loadUrl", "V", "Ljava/lang/String;"), (WEB, page)),
        (0x6e, (WEB, "evaluateJavascript", "V", "Ljava/lang/String;", "Landroid/webkit/ValueCallback;"),
         (WEB, back, "this")),
        (0x6e, ("Ljava/lang/String;", "equals", "Z", "Ljava/lang/Object;"), ("true", "true")),
        (0x6e, ("Ljava/lang/String;", "equals", "Z", "Ljava/lang/Object;"), ("true", "false")),
        (0x6e, (ACT, "finish", "V"), ("this",)),
    ]
    require(expected == events, "Aufrufreihenfolge und Argumente")
    simulate("takePhoto")
    require(events[-1][1][1] == "runOnUiThread" and events[-1][2] == ("this", "this"), "UI-Auftrag")
    simulate("run")
    require(events[-2][2][-1] == "android.media.action.IMAGE_CAPTURE" and
            events[-1][1][1] == "startActivityForResult" and
            events[-1][2] == ("this", "Landroid/content/Intent;", 314), "Kamera")
    cancel = "window.gymPhotoTaken&&window.gymPhotoTaken(null)"
    success = 'window.gymPhotoTaken&&window.gymPhotoTaken("data:image/jpeg;base64,/9j/AP/Z")'
    cases = [
        ("run", (), {"url": "fremd"}, None),
        ("run", (), {"fail": "startActivityForResult"}, cancel),
        ("onActivityResult", (310, -1, "intent"), {}, None),
        ("onActivityResult", (314, -1, "intent"), {"url": "fremd"}, None),
        ("onActivityResult", (314, 0, "intent"), {}, cancel),
        ("onActivityResult", (314, -1, ""), {}, cancel),
        *[("onActivityResult", (314, -1, "intent"), opt, cancel) for opt in (
            {"image": "kein Foto"}, {"size": 2097153}, {"compress": False},
            {"fail": "compress"}, {"fail": "getParcelableExtra"})],
        ("onActivityResult", (314, -1, "intent"), {"size": 2097152}, success)]
    for name, args, opts, reply in cases:
        begin = len(events)
        simulate(name, *args, **opts)
        actions = [item[2] for item in events[begin:] if item[1][1] in ("evaluateJavascript", "startActivityForResult")]
        if opts.get("fail") == "startActivityForResult":
            require(actions.pop(0)[-1] == 314, "Kamera fehlt")
        require(actions == ([(WEB, reply, 0)] if reply else []), "Kamera-Rückmeldung")
    return dict(passed=True, cameraCases=len(cases), methods=len(routines), startupCalls=calls, modeledCalls=len(events),
                backBranches=2, webSettings=len(options), androidRuntime=False)


if __name__ == "__main__":
    print(check())
