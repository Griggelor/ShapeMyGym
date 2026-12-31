"""Kleiner Offline-Host für die mitgelieferte Mitglieder-Demo.

Die beiden lesbaren Referenzen sind AndroidManifest.xml und OfflineActivity.java.
Kein allgemeiner Compiler. Die sieben Methoden sind unten vollständig angegeben.
Keine Dateisuche außerhalb der festen Eingabepfade, keine Werkzeugdownloads,
keine Signaturen oder Schlüssel. Der Paketbau ergänzt die freigegebenen Assets.
"""
from hashlib import sha1
from pathlib import Path
from struct import pack
import xml.etree.ElementTree as ET
from zlib import adler32

HERE = Path(__file__).resolve().parent
ICON = HERE.parent / "ios/Assets.xcassets/AppIcon.appiconset/AppIcon.png"
ICON_RES = "res/drawable-nodpi/club_mark.png"
PACKAGE = "de.shapemygym.club.offline"
NAME = PACKAGE + ".OfflineActivity"
URL = "file:///android_asset/club/index.html"
BACK = "typeof window.shapemygymNativeBack==='function'&&window.shapemygymNativeBack()"
ANDROID = "http://schemas.android.com/apk/res/android"
NONE = 0xffffffff


def u32(*words):
    return pack("<" + "I" * len(words), *words)


def align(buf):
    return buf + bytes(-len(buf) % 4)


def chunk(kind, header, data=b""):
    """Android ResChunk_header. Die Länge zählt auch den acht Byte langen Kopf."""
    if len(header) % 4 or len(data) % 4:
        raise ValueError("Blockausrichtung")
    return pack("<HHI", kind, 8 + len(header), 8 + len(header) + len(data)) + header + data


def pool(strings):
    offsets, content = [], bytearray()
    for text in strings:
        raw = text.encode("ascii")
        if len(raw) >= 128 or b"\0" in raw:
            raise ValueError("Hier sind nur kurze ASCII-Texte vorgesehen.")
        offsets.append(len(content))
        content.extend(bytes((len(raw), len(raw))) + raw + b"\0")
    count = len(strings)
    header = u32(count, 0, 0x100, 28 + 4 * count, 0)
    return chunk(1, header, u32(*offsets) + align(content))


def value(kind, number):
    return pack("<HBBI", 8, 0, kind, number)


def resource_table():
    """Ein typisiertes Icon im Paket 0x7f. Die Grafik selbst bleibt unverändert."""
    # ResTable_config mit DENSITY_NONE, ohne Geräte- oder Sprachvorgabe.
    config = u32(64) + bytes(10) + b"\xff\xff" + bytes(48)
    names = pool(["drawable"])
    keys = pool(["club_mark"])
    spec = chunk(0x0202, pack("<BBHI", 1, 0, 1, 1), u32(0))
    header = pack("<BBHII", 1, 0, 0, 1, 20 + len(config) + 4) + config
    entry = pack("<HHI", 8, 0, 0) + value(3, 0)
    table = chunk(0x0201, header, u32(0) + entry)
    package_name = PACKAGE.encode("utf-16le").ljust(256, b"\0")
    package_header = u32(0x7f) + package_name + u32(288, 0, 288 + len(names), 0, 0)
    package = chunk(0x0200, package_header, names + keys + spec + table)
    return chunk(2, u32(1), pool([ICON_RES]) + package)


# Android-Ressourcen aus AOSP public-final.xml, auf die benötigten Attribute begrenzt.
ATTRS = {
    "theme": 0x01010000, "label": 0x01010001, "icon": 0x01010002,
    "name": 0x01010003, "debuggable": 0x0101000f, "exported": 0x01010010,
    "configChanges": 0x0101001f, "minSdkVersion": 0x0101020c, "versionCode": 0x0101021b,
    "versionName": 0x0101021c, "windowSoftInputMode": 0x0101022b, "targetSdkVersion": 0x01010270,
    "allowBackup": 0x01010280, "usesCleartextTraffic": 0x010104ec,
    "enableOnBackInvokedCallback": 0x0101066c,
}
REFS = {"@android:style/Theme.Material.Light.NoActionBar": 0x01030241,
        "@drawable/club_mark": 0x7f010000}
FLAGS = {"orientation": 0x80, "screenSize": 0x400, "smallestScreenSize": 0x800,
         "keyboardHidden": 0x20, "adjustResize": 0x10}


def manifest():
    root = ET.parse(HERE / "AndroidManifest.xml").getroot()
    ns = "{" + ANDROID + "}"
    if root.attrib["package"] != PACKAGE or root.find("application/activity").get(ns + "name") != NAME:
        raise ValueError("Paket oder Startklasse")
    strings = list(ATTRS)

    def ix(text):
        if text not in strings:
            strings.append(text)
        return strings.index(text)

    def attr(key, text):
        name = key.removeprefix(ns)
        if key == "package":
            namespace = NONE
        elif key.startswith(ns) and name in ATTRS:
            namespace = ix(ANDROID)
        else:
            raise ValueError("Unbekanntes Attribut")
        raw = NONE
        if name in ("theme", "icon"):
            typed = value(1, REFS[text])
        elif name in ("minSdkVersion", "targetSdkVersion", "versionCode"):
            typed = value(0x10, int(text))
        elif name in ("configChanges", "windowSoftInputMode"):
            typed = value(0x11, sum(FLAGS[s] for s in text.split("|")))
        elif text in ("false", "true"):
            typed = value(0x12, NONE if text == "true" else 0)
        else:
            raw = ix(text)
            typed = value(3, raw)
        return u32(namespace, ix(name), raw) + typed

    def node(kind, data):
        return chunk(kind, u32(1, NONE), data)

    def xml(element):
        tag = u32(NONE, ix(element.tag))
        pairs = sorted(element.attrib.items(), key=lambda p: ATTRS.get(p[0].removeprefix(ns), NONE))
        args = pack("<6H", 20, 20, len(pairs), 0, 0, 0) + b"".join(attr(k, t) for k, t in pairs)
        return (node(0x102, tag + args) + b"".join(xml(child) for child in element)
                + node(0x103, tag))

    prefix = u32(ix("android"), ix(ANDROID))
    body = node(0x100, prefix) + xml(root) + node(0x101, prefix)
    return chunk(3, b"", pool(strings) + chunk(0x0180, b"", u32(*ATTRS.values())) + body)


def leb(n):
    if n < 0:
        raise ValueError("ULEB128 erfordert eine nichtnegative Ganzzahl.")
    return bytes([n]) if n < 128 else bytes([128 | (n & 127)]) + leb(n >> 7)


# DEX-Typdeskriptoren
SELF = "L" + NAME.replace(".", "/") + ";"
ACTIVITY = "Landroid/app/Activity;"
CONTEXT = "Landroid/content/Context;"
BUNDLE = "Landroid/os/Bundle;"
WEB = "Landroid/webkit/WebView;"
CLIENT = "Landroid/webkit/WebViewClient;"
SETTINGS = "Landroid/webkit/WebSettings;"
CALLBACK = "Landroid/webkit/ValueCallback;"
VIEW = "Landroid/view/View;"
STRING = "Ljava/lang/String;"
OBJECT = "Ljava/lang/Object;"
V, Z = "V", "Z"
OPTIONS = (
    ("setBlockNetworkLoads", True),
    ("setAllowFileAccess", False),
    ("setAllowContentAccess", False),
    ("setAllowFileAccessFromFileURLs", False),
    ("setAllowUniversalAccessFromFileURLs", False),
    ("setJavaScriptCanOpenWindowsAutomatically", False),
    ("setGeolocationEnabled", False),
    ("setDomStorageEnabled", False),
    ("setJavaScriptEnabled", True),
)


RUN = "Ljava/lang/Runnable;"
JS = "Landroid/webkit/JavascriptInterface;"
INTENT = "Landroid/content/Intent;"
ERROR = "Ljava/lang/RuntimeException;"
BITMAP = "Landroid/graphics/Bitmap;"
FORMAT = "Landroid/graphics/Bitmap$CompressFormat;"
BUF = "Ljava/io/ByteArrayOutputStream;"
OUT = "Ljava/io/OutputStream;"
BASE = "Landroid/util/Base64;"
PARCEL = "Landroid/os/Parcelable;"
CAMERA = "android.media.action.IMAGE_CAPTURE"
CANCEL = "window.gymPhotoTaken&&window.gymPhotoTaken(null)"
OPEN = 'window.gymPhotoTaken&&window.gymPhotoTaken("data:image/jpeg;base64,'
CLOSE = '")'


def shorty(types):
    return "".join("L" if t.startswith("[") else t[0] for t in types)


def dex():
    """DEX 035, eine Klasse und sieben Methoden. Keine nativen Bibliotheken."""
    ctor = (SELF, "<init>", V)
    create = (SELF, "onCreate", V, BUNDLE)
    back = (SELF, "onBackPressed", V)
    result = (SELF, "onReceiveValue", V, OBJECT)
    take = (SELF, "takePhoto", V)
    run = (SELF, "run", V)
    received = (SELF, "onActivityResult", V, "I", "I", INTENT)
    evaluate = (WEB, "evaluateJavascript", V, STRING, CALLBACK)
    access = {take: 1, run: 1, received: 4, ctor: 0x10001, create: 4, back: 1, result: 1}
    refs = [
        (ACTIVITY, "<init>", V), (ACTIVITY, "onCreate", V, BUNDLE),
        (ACTIVITY, "setContentView", V, VIEW), (ACTIVITY, "finish", V),
        (WEB, "<init>", V, CONTEXT), (WEB, "getSettings", SETTINGS),
        (WEB, "setWebViewClient", V, CLIENT), (CLIENT, "<init>", V),
        (WEB, "loadUrl", V, STRING), (WEB, "evaluateJavascript", V, STRING, CALLBACK),
        (STRING, "equals", Z, OBJECT),
        *((SETTINGS, name, V, Z) for name, _ in OPTIONS),
        (WEB, "addJavascriptInterface", V, OBJECT, STRING), (WEB, "getUrl", STRING),
        (ACTIVITY, "runOnUiThread", V, RUN), (ACTIVITY, "startActivityForResult", V, INTENT, "I"),
        (ACTIVITY, *received[1:]), (INTENT, "<init>", V, STRING),
        (INTENT, "getParcelableExtra", PARCEL, STRING), (BUF, "<init>", V),
        (BUF, "toByteArray", "[B"), (BITMAP, "compress", Z, FORMAT, "I", OUT),
        (BITMAP, "getByteCount", "I"), (BASE, "encodeToString", STRING, "[B", "I"),
        (STRING, "concat", STRING, STRING), *access,
    ]
    types = sorted({JS, ERROR} | {m[0] for m in refs} | {t for m in refs for t in m[2:]})
    prototypes = sorted({m[2:] for m in refs})
    methods = sorted(refs)
    words = sorted(set(types) | {m[1] for m in refs} | {"web", "true", URL, BACK, "JPEG", "GymCamera",
                                                       "data", CAMERA, CANCEL, OPEN, CLOSE}
                   | {shorty(p) for p in prototypes})
    si, ti, pi, mi = words.index, types.index, prototypes.index, methods.index

    def invoke(op, method, *regs):
        if len(regs) != len(method) - (3 if op == 0x71 else 2) or len(regs) > 4 or max(regs) > 15:
            raise ValueError("Register im Methodenaufruf")
        return [op | len(regs) << 12, mi(method), sum(n << (4 * i) for i, n in enumerate(regs))]

    # v4 = this, v5 = Bundle, v0 = WebView, v1 = temporär, v2 = false, v3 = true.
    setup = [
        *invoke(0x6f, (ACTIVITY, "onCreate", V, BUNDLE), 4, 5),
        0x0022, ti(WEB), *invoke(0x70, (WEB, "<init>", V, CONTEXT), 0, 4),
        0x405b, 1,  # iput-object v0, v4, web
        *invoke(0x6e, (WEB, "getSettings", SETTINGS), 0), 0x010c,
        0x0212, 0x1312,
    ]
    for name, enabled in OPTIONS:
        setup += invoke(0x6e, (SETTINGS, name, V, Z), 1, 3 if enabled else 2)
    setup += [
        0x0122, ti(CLIENT), *invoke(0x70, (CLIENT, "<init>", V), 1),
        *invoke(0x6e, (WEB, "setWebViewClient", V, CLIENT), 0, 1),
        *invoke(0x6e, (ACTIVITY, "setContentView", V, VIEW), 4, 0),
        0x011a, si("GymCamera"), *invoke(0x6e, (WEB, "addJavascriptInterface", V, OBJECT, STRING), 0, 4, 1),
        0x011a, si(URL), *invoke(0x6e, (WEB, "loadUrl", V, STRING), 0, 1), 0x000e,
    ]
    program = {
        ctor: (1, 1, [*invoke(0x70, (ACTIVITY, "<init>", V), 0), 0x000e]),
        create: (6, 3, setup),
        take: (1, 2, [*invoke(0x6e, (ACTIVITY, "runOnUiThread", V, RUN), 0, 0), 0x0e]),
        back: (3, 3, [
            0x2054, 1,  # iget-object v0, v2, web
            0x011a, si(BACK),
            *invoke(0x6e, (WEB, "evaluateJavascript", V, STRING, CALLBACK), 0, 1, 2), 0x000e,
        ]),
        result: (3, 2, [
            0x001a, si("true"), *invoke(0x6e, (STRING, "equals", Z, OBJECT), 0, 2),
            0x000a, 0x0039, 5,  # move-result v0, if-nez v0 direkt zum return-void
            *invoke(0x6e, (ACTIVITY, "finish", V), 1), 0x000e,
        ]),
    }

    # Kleine, ausschließlich vorwärts gerichtete Sprünge, jeweils in 16-Bit-Einheiten.
    ranges = {}

    def camera_method(method, regs, outs, items):
        code, labels, pending = [], {}, []
        for item in items:
            if isinstance(item, str):
                labels[item] = len(code)
            elif isinstance(item, tuple):
                pending.append((len(code), item[1]))
                code.extend([item[0], 0])
            else:
                code.append(item)
        for pos, target in pending:
            code[pos + 1] = labels[target] - pos
        ranges[method] = (labels["try"], labels["done"], labels["catch"])
        program[method] = regs, outs, code

    guard = [*invoke(0x6e, (WEB, "getUrl", STRING), 0), 0x010c, 0x021a, si(URL),
             *invoke(0x6e, (STRING, "equals", Z, OBJECT), 2, 1), 0x010a, (0x0138, "end")]
    camera_method(run, 6, 3, [
        0x5054, 1, *guard, "try", 0x0122, ti(INTENT), 0x021a, si(CAMERA),
        *invoke(0x70, (INTENT, "<init>", V, STRING), 1, 2), 0x0213, 314,
        *invoke(0x6e, (ACTIVITY, "startActivityForResult", V, INTENT, "I"), 5, 1, 2),
        "done", (0x29, "end"), "catch", 0x010d, 0x011a, si(CANCEL), 0x0212,
        *invoke(0x6e, evaluate, 0, 1, 2), "end", 0x0e])
    # v6 = this, v7 = request, v8 = result, v9 = Intent. Nur das Bitmap-Extra verwenden.
    camera_method(received, 10, 4, [
        *invoke(0x6f, (ACTIVITY, *received[1:]), 6, 7, 8, 9),
        0x0113, 314, (0x1733, "end"), 0x6054, 1, *guard,
        0xf112, (0x1833, "cancel"), (0x0938, "cancel"),
        "try", 0x011a, si("data"), *invoke(0x6e, (INTENT, "getParcelableExtra", PARCEL, STRING), 9, 1),
        0x010c, 0x1220, ti(BITMAP), (0x0238, "cancel"), 0x011f, ti(BITMAP),
        *invoke(0x6e, (BITMAP, "getByteCount", "I"), 1), 0x020a, 0x0315, 32, (0x3236, "cancel"),
        0x0222, ti(BUF), *invoke(0x70, (BUF, "<init>", V), 2), 0x0362, 0, 0x0413, 85,
        *invoke(0x6e, (BITMAP, "compress", Z, FORMAT, "I", OUT), 1, 3, 4, 2), 0x040a,
        (0x0438, "cancel"), *invoke(0x6e, (BUF, "toByteArray", "[B"), 2), 0x010c, 0x2312,
        *invoke(0x71, (BASE, "encodeToString", STRING, "[B", "I"), 1, 3), 0x010c,
        0x021a, si(OPEN), *invoke(0x6e, (STRING, "concat", STRING, STRING), 2, 1), 0x020c,
        0x011a, si(CLOSE), *invoke(0x6e, (STRING, "concat", STRING, STRING), 2, 1), 0x020c,
        "done", (0x29, "deliver"), "catch", 0x010d, "cancel", 0x021a, si(CANCEL),
        "deliver", 0x0112, *invoke(0x6e, evaluate, 0, 2, 1), "end", 0x0e])

    # Die Tabellen sind nach Typindex, Name und Prototyp geordnet.
    sections = [(0, 1, 0)]
    index = []
    pos = 112
    for code, count, size in [(1, len(words), 4), (2, len(types), 4), (3, len(prototypes), 12),
                              (4, 2, 8), (5, len(methods), 8), (6, 1, 32)]:
        sections.append((code, count, pos))
        index.extend([count, pos])
        pos += count * size
    data_off = pos
    data = b""
    offsets = []
    sections.append((0x2002, len(words), pos))
    for word in words:
        offsets.append(data_off + len(data))
        data += leb(len(word)) + word.encode("ascii") + b"\0"
    data = align(data)
    lists = sorted({p[1:] for p in prototypes if len(p) > 1} | {(CALLBACK, RUN)})
    sections.append((0x1001, len(lists), data_off + len(data)))
    lists_at = {(): 0}
    for group in lists:
        lists_at[group] = data_off + len(data)
        data = align(data + u32(len(group)) + pack("<" + "H" * len(group), *map(ti, group)))
    sections.append((0x2001, len(program), data_off + len(data)))
    code_at = {}
    for method in sorted(program):
        regs, outs, code = program[method]
        code_at[method] = data_off + len(data)
        header = pack("<HHHHII", regs, len(method) - 2, outs, int(method in ranges), 0, len(code))
        data = align(data + header + pack("<" + "H" * len(code), *code))
        if method in ranges:
            start, end, handler = ranges[method]
            data += pack("<IHH", start, end - start, 1)
            data = align(data + bytes((1, 1)) + leb(ti(ERROR)) + leb(handler))
    class_data = data_off + len(data)
    sections.append((0x2000, 1, class_data))
    data += bytes((0, 1, 1, 6, 1, 2))  # Feld 1 privat, 6 virtuelle Methoden.
    for group in ([ctor], sorted((create, back, result, take, run, received))):
        previous = 0
        for method in group:
            data += leb(mi(method) - previous) + leb(access[method]) + leb(code_at[method])
            previous = mi(method)
    data = align(data)
    # Allein die parameterlose Kameraanforderung erhält eine JS-Freigabe.
    anno = data_off + len(data)
    sections.append((0x2004, 1, anno))
    data = align(data + bytes((1,)) + leb(ti(JS)) + bytes((0,)))
    anset = data_off + len(data)
    sections.append((0x1003, 1, anset))
    data += u32(1, anno)
    directory = data_off + len(data)
    sections.append((0x2006, 1, directory))
    data += u32(0, 0, 1, 0, mi(take), anset)
    map_off = data_off + len(data)
    sections.append((0x1000, 1, map_off))
    data += u32(len(sections)) + b"".join(pack("<HHII", code, 0, n, off) for code, n, off in sections)

    tables = u32(*offsets) + u32(*map(si, types))
    for p in prototypes:
        tables += u32(si(shorty(p)), ti(p[0]), lists_at[p[1:]])
    tables += pack("<HHI", ti(FORMAT), ti(FORMAT), si("JPEG"))
    tables += pack("<HHI", ti(SELF), ti(WEB), si("web"))
    for m in methods:
        tables += pack("<HHI", ti(m[0]), pi(m[2:]), si(m[1]))
    tables += u32(ti(SELF), 0x11, ti(ACTIVITY), lists_at[(CALLBACK, RUN)], NONE, directory, class_data, 0)
    if 112 + len(tables) != data_off:
        raise ValueError("DEX-Tabellengröße")
    header = u32(data_off + len(data), 112, 0x12345678, 0, 0, map_off, *index, len(data), data_off)
    body = header + tables + data
    # Vom DEX-Format vorgeschriebene Integritätsfelder. APK-Signatur erfolgt gesondert.
    signed = sha1(body).digest() + body
    return b"dex\n035\0" + u32(adler32(signed)) + signed


def build():
    return {"AndroidManifest.xml": manifest(), "resources.arsc": resource_table(),
            ICON_RES: ICON.read_bytes(), "classes.dex": dex()}
