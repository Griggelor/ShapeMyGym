"""Abgleich der eigenen Offline-APK mit Quellstand und Freigabe. Kein allgemeiner Installer."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import struct
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.mobile_assets311 import assets, sync
from scripts.offline312 import page

NAME = "ShapeMyGym_3.25.0_Offline.apk"
ASSET = "assets/club/index.html"
HOST = ROOT/"mobile/android-offline"
PACKAGE = "de.shapemygym.club.offline"
ICON = "res/drawable-nodpi/club_mark.png"
JAR_HEADER = ("META-INF/MANIFEST.MF", "META-INF/SMG.SF", "META-INF/SMG.RSA")


def require(condition, label):
    if not condition:
        raise ValueError("APK-Prüfung · "+label)


def chunk(data, offset):
    kind, header, size = struct.unpack_from("<HHI", data, offset)
    require(8 <= header <= size <= len(data)-offset and size % 4 == 0, "Blockgröße")
    return kind, header, size


def children(data):
    _, begin, end = chunk(data, 0)
    require(end == len(data), "Gesamtlänge")
    while begin < end:
        kind, _, size = chunk(data, begin)
        yield kind, data[begin:begin+size]
        begin += size
    require(begin == end, "Blockende")


def strings(block):
    count, styles, flags, base, _ = struct.unpack_from("<5I", block, 8)
    require(flags == 256 and not styles and base == 28+4*count, "Texttabelle")
    items = []
    for i in range(count):
        off = base + struct.unpack_from("<I", block, 28+4*i)[0]
        size = block[off]
        require(size == block[off+1] < 128 and block[off+2+size] == 0, "Textlänge")
        items.append(block[off+2:off+2+size].decode("ascii"))
    return items


def manifest(data):
    require(chunk(data, 0)[0] == 3, "Manifest")
    stack, tags, mappings, values = [], [], {}, {}
    pool = []
    namespace = "http://schemas.android.com/apk/res/android"
    for kind, body in children(data):
        if kind == 1:
            pool = strings(body)
        elif kind == 0x180:
            mappings = {i:x for i,(x,) in enumerate(struct.iter_unpack("<I", body[8:]))}
        elif kind in (0x100, 0x101):
            require(pool[struct.unpack_from("<I", body, 20)[0]] == namespace, "Namensraum")
        elif kind in (0x102, 0x103):
            tag = pool[struct.unpack_from("<I", body, 20)[0]]
            if kind == 0x103:
                require(stack.pop() == tag, "Elementende")
                continue
            tags.append((len(stack), tag))
            stack.append(tag)
            first, step, count = struct.unpack_from("<3H", body, 24)
            require(first == step == 20 and len(body) == 36+20*count, "Attribute")
            for j in range(count):
                ns, key, raw, length, _, tp, value = struct.unpack_from("<IIIHBBI", body, 36+j*20)
                require(length == 8, "Attributwert")
                name = pool[key]
                if name == "package":
                    require(ns == 0xffffffff, "Paketkennung")
                else:
                    require(pool[ns] == namespace and key in mappings, "Android-Attribut")
                if tp == 3:
                    require(raw == value, "Textwert")
                    value = pool[value]
                require((tag, name) not in values, "Doppeltes Attribut")
                values[tag, name] = (mappings.get(key), tp, value)
        else:
            raise ValueError("Unbekannter XML-Block")
    require(not stack and tags == [(0,"manifest"), (1,"uses-sdk"), (1,"application"), (2,"activity"),
                                   (3,"intent-filter"), (4,"action"), (4,"category")], "Komponenten oder Berechtigungen")
    require(values == {
        ("manifest","package"):(None,3,PACKAGE), ("manifest","versionCode"):(0x101021b,16,32500),
        ("manifest","versionName"):(0x101021c,3,"3.25.0"),
        ("uses-sdk","minSdkVersion"):(0x101020c,16,28), ("uses-sdk","targetSdkVersion"):(0x1010270,16,34),
        ("application","label"):(0x1010001,3,"ShapeMyGym Demo"), ("application","icon"):(0x1010002,1,0x7f010000),
        ("application","theme"):(0x1010000,1,0x1030241), ("application","debuggable"):(0x101000f,18,0),
        ("application","allowBackup"):(0x1010280,18,0), ("application","usesCleartextTraffic"):(0x10104ec,18,0),
        ("application","enableOnBackInvokedCallback"):(0x101066c,18,0),
        ("activity","name"):(0x1010003,3,PACKAGE+".OfflineActivity"), ("activity","exported"):(0x1010010,18,0xffffffff),
        ("activity","configChanges"):(0x101001f,17,0xca0), ("activity","windowSoftInputMode"):(0x101022b,17,16),
        ("action","name"):(0x1010003,3,"android.intent.action.MAIN"),
        ("category","name"):(0x1010003,3,"android.intent.category.LAUNCHER")
    }, "Paketname, Startklasse, Plattformversionen oder Richtlinien")
    return PACKAGE


def resources(data):
    require(chunk(data,0)[:2] == (2,12), "Ressourcentabelle")
    blocks = list(children(data))
    require([k for k,_ in blocks] == [1,512] and strings(blocks[0][1]) == [ICON], "Symbolpfad")
    package = blocks[1][1]
    require(struct.unpack_from("<I", package, 8)[0] == 127 and
            package[12:268].decode("utf-16le").rstrip("\0") == PACKAGE, "Ressourcenpaket")
    blocks = list(children(package))
    require([k for k,_ in blocks] == [1,1,514,513], "Ressourcentypen")
    require(strings(blocks[0][1]) == ["drawable"] and strings(blocks[1][1]) == ["club_mark"], "Name")
    table = blocks[3][1]
    kind, count, off = struct.unpack_from("<III", table, 8)
    require(kind == count == 1 and struct.unpack_from("<HHIHBBI", table, off) == (8,0,0,8,0,3,0),
            "Icon-Verweis")


def check(path, release=True):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size < 16*1024*1024, "Datei")
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if release:
        report = json.loads((ROOT/"mobile/Android-Pilot324.json").read_bytes())
        require(report["sha256"] == digest, "Datei weicht von dieser Ausgabe ab")
    files = sync(True, quiet=True)
    compiled = runpy.run_path(str(HOST/"host.py"))["build"]()
    compiled[ASSET] = page(files)
    manifest(compiled["AndroidManifest.xml"])
    resources(compiled["resources.arsc"])
    with zipfile.ZipFile(path) as z:
        names = set(JAR_HEADER) | set(compiled)
        require(len(z.infolist()) == len(names) and set(z.namelist()) == names, "Dateiliste")
        require(tuple(z.namelist()[:3]) == JAR_HEADER,
                "JAR-Manifest und Signaturdateien am Archivanfang")
        for entry in z.infolist():
            n, m = struct.unpack_from("<HH", raw, entry.header_offset+26)
            require((entry.header_offset+30+n+m) % 4 == 0, "Ausrichtung")
            require(entry.compress_type == zipfile.ZIP_STORED, "Speicherformat")
        require(z.testzip() is None, "ZIP-Kontrollsumme")
        for name,value in compiled.items():
            require(z.read(name) == value, "Abweichung bei "+name)
        for header in JAR_HEADER[:2]:
            require(b"\r\nCreated-By: ShapeMyGym\r\n" in z.read(header),
                    "Ausstellerkennung im JAR-Kopf")
        require(b"X-Android-APK-Signed: 2\r\n" in z.read(JAR_HEADER[1]) and
                raw[z.start_dir-16:z.start_dir] == b"APK Sig Block 42", "Signaturfelder")
    checked = dict(name=NAME,sha256=digest,bytes=len(raw),package=PACKAGE,permissions=[],minSdk=28,
                   targetSdk=34,webSha256=hashlib.sha256(compiled[ASSET]).hexdigest(),entries=len(names),
                   version="3.25.0",versionCode=32500)
    if release:
        require(all(report.get(k) == v for k,v in checked.items()), "Abweichung im Prüfprotokoll")
    return checked


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk",nargs="?",type=Path,default=ROOT/"mobile"/NAME)
    parser.add_argument("--own-build",action="store_true",help="Eigenbau vergleichen, keine Freigabe-Hashprüfung")
    args=parser.parse_args()
    print(json.dumps(check(args.apk,not args.own_build),ensure_ascii=False,indent=2))
