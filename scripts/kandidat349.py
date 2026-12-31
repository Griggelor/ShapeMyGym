"""Lokaler Prüfbericht für genau ein selbst gebautes portables Gesamtpaket."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts import paketvergleich332 as package
from scripts.paketvergleich332 import require, sha


def pending(text):
    cards = re.findall(r"^### ([A-Z]+-[0-9]+)\n(.+?)(?=^##|\Z)",text,re.M|re.S)
    require(cards and len(cards)==len({name for name,_ in cards}),"Karten im Backlog prüfen.")
    result = []
    for name, card in cards:
        found = re.findall(r"^P[1-3] · (?:Befund|Abnahme|Entscheidung|Ausbau) · (Offen|Erledigt)$",card,re.M)
        require(len(found)==1,"Status der Karte prüfen.")
        if found[0]=="Offen":
            result.append(name)
        else:
            require("**Nachweis** · " in card,"Karte ohne Abschlussbeleg.")
    return result


def group_result(text, index):
    count, total = re.findall(rf"^Gruppe {index}/4 · (\d+) von (\d+) Tests$", text,re.M)[0]
    end = re.search(r"^Ran (\d+) tests in [0-9.]+s\s+OK(?: \(skipped=(\d+)\))?\s*\Z", text,re.M)
    require(end and count==end[1] and 0<int(count)<=int(total),"Unvollständige Testgruppe.")
    skipped = int(end[2] or 0)
    require(0<=skipped<=int(count),"Anzahl übersprungener Tests prüfen.")
    return int(count),int(total),skipped


def totals(groups):
    n = sum(row[0] for row in groups)
    skip = sum(row[2] for row in groups)
    require(len(groups)==4 and all(row[1]==n for row in groups),"Testumfang stimmt nicht überein.")
    return dict(gesamt=n,bestanden=n-skip,ausgelassen=skip)


def run_tests(folder, full):
    windows = os.name=="nt"
    interpreter = folder/("runtime/python.exe" if windows else "runtime-linux/python3.13")
    require(windows or sys.platform=="linux","Windows oder Linux x64 erforderlich.")
    if not windows:
        interpreter.chmod(0o700)
    env = {k:v for k,v in os.environ.items() if not k.startswith(("SHAPEMYGYM_", "PYTHON"))}
    env["PYTHONTZPATH"] = ""
    def run(*cmd):
        result = subprocess.run([str(interpreter),"-B","-X","utf8",*cmd],cwd=folder,
                                env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT,timeout=2400,check=True)
        return result.stdout.decode("utf-8",errors="replace").replace("\r\n","\n")
    version = run("-c","import sys; assert sys.flags.isolated; print(sys.version.split()[0])").strip()
    require(re.fullmatch(r"3\.13\.\d+",version),"Unerwartete Laufzeit.")
    run("scripts/check_portable.py","--vollstaendig")
    run("scripts/modulpruefung3223.py")
    report = dict(python=version,plattform=sys.platform,start=True,modulpruefung=True)
    if full:
        def group(i):
            return group_result(run("scripts/testgruppe.py",str(i),"4"),i)
        with ThreadPoolExecutor(max_workers=4) as pool:
            report["tests"] = totals(list(pool.map(group,range(1,5))))
        run("scripts/check_portable.py","--vollstaendig")
    return report


def check(archive, apk, full):
    revision = package.git(ROOT,"rev-parse","HEAD").decode("ascii").strip()
    result = package.verify(archive,revision,apk)
    data = archive.read_bytes()
    require(sha(data)==result["archiv_sha256"],"Paket hat sich geändert.")
    # Erst nach dem unabhängigen Abgleich mit dem eigenen Quellstand und den
    # freigegebenen Laufzeiten wird Code aus genau diesen Bytes gestartet.
    with tempfile.TemporaryDirectory(prefix="ShapeMyGym-") as tmp:
        with zipfile.ZipFile(BytesIO(data)) as bundle:
            bundle.extractall(tmp)
        folder = Path(tmp)/"ShapeMyGym"
        catalog = (folder/"docs/MODULVERZEICHNIS3223.json").read_bytes()
        cards = pending((folder/"docs/BACKLOG.md").read_text(encoding="utf-8"))
        result.update(run_tests(folder,full))
    require(sha(archive.read_bytes())==result["archiv_sha256"],"Archiv während der Prüfung geändert.")
    result.update(format="shapemygym.kandidat/1",baucommit=revision,laufzeitmanifest=package.RUNTIME,
                  modulmanifest=sha(catalog),module=json.loads(catalog)["counts"],offen=cards,
                  volltest=full,stabil=False,signatur="Keine Paketunterschrift",
                  android="Offline-Testsignatur" if apk is not None else "Nicht enthalten")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("archiv",type=Path)
    parser.add_argument("--apk",type=Path)
    parser.add_argument("--volltest",action="store_true",help="Vier Gruppen auf der entpackten Kopie ausführen")
    args = parser.parse_args()
    try:
        print(json.dumps(check(args.archiv,args.apk,args.volltest),sort_keys=True,ensure_ascii=True))
        return 0
    except (OSError,ValueError,TypeError,KeyError,IndexError,zipfile.BadZipFile,subprocess.SubprocessError):
        print('{"stabil":false,"fehler":"Paket, Testlauf oder Zuordnung pruefen"}')
        return 1


if __name__=="__main__":
    raise SystemExit(main())
