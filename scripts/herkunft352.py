"""Vergleich eines privaten Pakets mit einem separat gelieferten Prüfbericht, ohne Git."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import re
import sys
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts import paketvergleich332 as package
from scripts.paketvergleich332 import require,sha,manifest


def describe(raw):
    with zipfile.ZipFile(BytesIO(raw)) as archive:
        files=package.inventory(archive)
        def read(name):
            require(name in files,"Pflichtbestandteil fehlt.")
            return archive.read(package.PREFIX+name)
        source=read("Quelle.bundle")[:256]
        revision=re.match(rb"# v2 git bundle\n([a-f0-9]{40}(?:[a-f0-9]{24})?) refs/heads/main\n\1 HEAD\n",source)
        require(revision,"Quellkopie prüfen.")
        pilot=json.loads(read("mobile/Android-Pilot324.json"))
        android="mobile/"+pilot["name"]
        apk=files.get(android)
        if apk:
            require(apk==pilot["sha256"],"APK und Baubericht widersprechen sich.")
        require(not any(k.endswith(".apk") and k!=android for k in files),"Weitere APK gefunden.")
        require(files.get("LICENSE.md")==package.LICENSE,"Abweichende Lizenz.")
        read("DRITTKOMPONENTEN.md")
        read("Handbuch.html")
        runtime={k:v for k,v in files.items() if k.startswith(("runtime/","runtime-linux/"))}
        require(len(runtime)==40 and sha(manifest(runtime))==package.RUNTIME,
                "Der Laufzeitbestand weicht vom geprüften Bestand ab.")
        originals={k:v for k,v in files.items() if k not in runtime and k not in
                   ("Handbuch.html","Quelle.bundle",android)}
        return dict(format="shapemygym.herkunft/1",baucommit=revision[1].decode(),
                    archiv_sha256=sha(raw),quellmanifest=sha(manifest(originals)),
                    laufzeitmanifest=package.RUNTIME,quellen=len(originals),
                    laufzeiten={"Linux x64":"CPython 3.13.5","Windows x64":"CPython 3.13.17",
                                "Standardbibliothek":"CPython 3.13.5"},
                    komponenten=["SQLite","OpenSSL","libffi","Microsoft-Laufzeit","ReportLab QR",
                                 "tzdata","DM Mono","DM Sans","Space Grotesk"],
                    komponentenliste_sha256=files["DRITTKOMPONENTEN.md"],
                    signatur="Keine Paketunterschrift",apk_sha256=apk,
                    android="Offline-Testsignatur" if apk else "Nicht enthalten",stabil=False)


def encode(report):
    return json.dumps(report,ensure_ascii=True,sort_keys=True,indent=2,allow_nan=False)


def compare(raw,expected):
    require(encode(describe(raw))==encode(expected),"Archiv und Herkunftsnachweis weichen ab.")


def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("archiv",type=Path)
    op=parser.add_mutually_exclusive_group(required=True)
    op.add_argument("--bericht",type=Path,help="Vertrauenswürdige getrennte JSON-Datei")
    op.add_argument("--erzeugen",action="store_true",help="Nur beim Bau mit Git im Quellprojekt")
    parser.add_argument("--apk",type=Path,help="Separate APK für den Bauvergleich")
    args=parser.parse_args()
    if args.apk and not args.erzeugen:
        parser.error("--apk nur beim Erzeugen verwenden.")
    try:
        if args.erzeugen:
            verified=package.verify(args.archiv,"HEAD",args.apk)
            report=describe(args.archiv.read_bytes())
            commit=package.git(package.ROOT,"rev-parse","HEAD").decode().strip()
            require(report["baucommit"]==commit and all(report[key]==verified[key] for key in
                    ("archiv_sha256","quellmanifest","quellen","apk_sha256")),"Bauvergleich fehlgeschlagen.")
            print(encode(report))
        else:
            compare(args.archiv.read_bytes(),json.loads(args.bericht.read_bytes()))
            print("Paket und separater Herkunftsnachweis stimmen überein. Lokale Testausgabe.")
    except (ValueError,TypeError,KeyError,OSError,RuntimeError,RecursionError,zipfile.BadZipFile,
            package.subprocess.SubprocessError):
        print("Paket, Laufzeiten, Quellstand oder Herkunftsnachweis prüfen.",file=sys.stderr)
        return 1
    return 0


if __name__=="__main__":
    raise SystemExit(main())
