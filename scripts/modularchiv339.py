"""Private Einzelpakete mit demselben geprüften Laufzeitbestand wie die Vollausgabe."""
import argparse
import io
import os
from pathlib import Path
import stat
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts import modulpaket335 as module, paketvergleich332 as reference
from scripts.freigabe323 import check, terms_file

FOLDERS = {"verwaltung":"ShapeMyGym-Verwaltung", "vorschau":"ShapeMyGym-Vorschau",
           "simulator":"ShapeMyGym-Simulator"}
LAB_START = """ShapeMyGym · Studio-Simulation und digitaler Zwilling

Privates ZIP vollständig in einen neuen, beschreibbaren Ordner entpacken.
Vor dem ersten Start das gesamte Paket mit einem Wegwerfspielstand prüfen.

Windows 11 x64
runtime\\python.exe -B scripts\\simulation341.py --pruefen --vollstaendig
Start_Windows.cmd

Linux x64
sh linux-python.sh -B scripts/simulation341.py --pruefen --vollstaendig
sh Start_Linux.sh

Im Browser oben auf Zwilling klicken. Die persönlichen Übungsstände liegen
unter Spielstaende. Zum Beenden im Startfenster Strg+C drücken. Dieselbe
Kopie öffnet beim nächsten Start den zuletzt gespeicherten Stand von Platz 1.
Nach dem ersten Einsatz die Prüfung ohne --vollstaendig ausführen.

Dieses Archiv enthält die lokalen Laufzeiten und den eingebauten Testmanager.
Keine echten Daten verwenden. Weitere Hinweise in START.md, LICENSE.md und
DRITTKOMPONENTEN.md.
"""
START = """ShapeMyGym · Lokale Verwaltung mit Testdaten

Windows 11 x64: ZIP vollständig in einen neuen privaten Ordner entpacken.
Start_Windows.cmd öffnet die Verwaltung auf dem eigenen Rechner.
Linux x64: sh Start_Linux.sh verwenden. Zum Beenden Strg+C drücken.

Erste Prüfung unter Windows im entpackten Ordner:
runtime\\python.exe -B scripts\\check_portable.py --vollstaendig

Erste Prüfung unter Linux:
sh linux-python.sh -B scripts/check_portable.py --vollstaendig

Nach dem ersten Einsatz die Prüfung ohne --vollstaendig ausführen.
Die Testdaten bleiben im zugehörigen Ordner. Jeder separat entpackte
Manager hat zunächst seinen eigenen Bestand. Keine echten Daten eintragen.

Die Hinweise in START.md beschreiben den Quellteil des Moduls. Dieses
private Archiv enthält zusätzlich die geprüften Laufzeiten und Starter.
Für Simulator, Testzentrale und Partnerübungen die Vollausgabe verwenden.
Private Nutzung gemäß LICENSE.md. Drittkomponenten siehe DRITTKOMPONENTEN.md.
"""


def runtime():
    files = {}
    for folder in ("runtime","runtime-linux"):
        root = module.ROOT / folder
        module.regular(root,directory=True)
        for path in root.iterdir():
            module.regular(path)
            reference.require(len(files)<40 and path.stat().st_size<=32*1024*1024,
                              "Dateiliste der Laufzeiten prüfen.")
            files[folder+"/"+path.name] = path.read_bytes()
    checksums = reference.manifest({key:reference.sha(data) for key,data in files.items()})
    reference.require(len(files)==40 and reference.sha(checksums)==reference.RUNTIME,
                      "Die beiden freigegebenen Laufzeiten werden benötigt.")
    return files


def _files(name, terms):
    files = module.contents(name)
    del files[module.MANIFEST]
    reference.require(reference.sha(files["LICENSE.md"])==reference.LICENSE,"Lizenzversion prüfen.")
    if name in ("verwaltung", "simulator"):
        for path in ("Start_Windows.cmd","Start_Linux.sh","linux-python.sh"):
            blob = module.read(path).replace(b"\r\n",b"\n")
            if name == "simulator" and path.startswith("Start_"):
                reference.require(blob.count(b"studio.py")==1, "Simulatorstarter prüfen.")
                entry = b"scripts/simulation341.py --daten Spielstaende"
                blob = blob.replace(b"studio.py", entry)
            files[path] = blob.replace(b"\n",b"\r\n") if path.endswith(".cmd") else blob
        intro = LAB_START if name == "simulator" else START
        files["START_HIER.txt"] = intro.replace("\n","\r\n").encode()
    for path,blob in files.items():
        check(path,blob,terms)
    if name in ("verwaltung", "simulator"):
        files.update(runtime())
    files[module.MANIFEST] = reference.manifest({p:reference.sha(b) for p,b in files.items()})
    return {FOLDERS[name]+"/"+p:b for p,b in files.items()}


def _mode(name):
    return stat.S_IFREG | (0o755 if name.endswith((".sh",".exe","/python3.13")) else 0o644)


def _check(archive, files):
    with zipfile.ZipFile(io.BytesIO(archive)) as opened:
        reference.require(opened.namelist()==sorted(files),"Archivliste prüfen.")
        for item in opened.infolist():
            data = files[item.filename]
            reference.require(item.external_attr>>16==_mode(item.filename)
                              and item.file_size==len(data) and opened.read(item)==data,
                              "Modularchiv weicht vom geprüften Inhalt ab.")


def build(name,target,terms,*,check_only=False):
    target = target.parent.resolve(strict=True)/target.name
    reference.require(target.suffix.lower()==".zip" and not target.is_relative_to(module.ROOT),
                      "Eine ZIP-Datei außerhalb des Projekts angeben.")
    files = _files(name,terms)
    if check_only:
        module.regular(target)
        reference.require(target.stat().st_size<=96*1024*1024,"Archivgröße prüfen.")
        archive = target.read_bytes()
        _check(archive,files)
    else:
        stream = io.BytesIO()
        with zipfile.ZipFile(stream,"w") as out:
            for path,data in sorted(files.items()):
                entry = zipfile.ZipInfo(path,(2026,12,31,0,0,0))
                entry.create_system = 3
                entry.external_attr = _mode(path)<<16
                out.writestr(entry,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
        archive = stream.getvalue()
        _check(archive,files)
        # Exklusiv öffnen. Kein zweiter Lauf überschreibt eine vorhandene Ausgabe.
        with target.open("xb") as dest:
            try:
                dest.write(archive)
                dest.flush()
                os.fsync(dest.fileno())
                dest.close()
                reference.require(target.read_bytes()==archive,"Archiv nach dem Schreiben prüfen.")
            except BaseException:
                dest.close()
                target.unlink(missing_ok=True)
                raise
    return len(files),reference.sha(archive)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("modul",choices=FOLDERS)
    parser.add_argument("--ziel",type=Path,required=True)
    parser.add_argument("--begriffe",type=Path,required=True)
    parser.add_argument("--pruefen",action="store_true")
    args=parser.parse_args()
    try:
        count,digest=build(args.modul,args.ziel,terms_file(args.begriffe),check_only=args.pruefen)
        print(f"{count} Dateien · SHA-256 {digest}")
    except (OSError,ValueError,KeyError,zipfile.BadZipFile):
        sys.exit("Paketprüfung fehlgeschlagen. Ziel, Quellen, Lizenz und Laufzeiten prüfen.")
