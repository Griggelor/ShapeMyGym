"""Fertiges eigenes Testarchiv mit dem gewählten Quellstand und seinen Komponenten vergleichen."""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import stat
import subprocess
import tempfile
import zipfile


ROOT = Path(__file__).resolve().parents[1]
# Aus dem separat verwahrten Laufzeitbestand der privaten Testausgabe 3.25.0.
# Jede Änderung erfordert einen bewussten Abgleich beider Laufzeiten.
RUNTIME = "09c596eb9ed45415d15fc9c958a43a1f237cc5153cdb2825793e81b850dc602b"
LICENSE = "2b18809389867d5ce5472c671a42e23191f04a57ac145dd4b5726018b40f088c"
PREFIX = "ShapeMyGym/"
MANIFEST = "SHA256SUMS.txt"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def manifest(digests):
    return "".join(f"{digests[name]}  {name}\n" for name in sorted(digests)).encode()


def git(path,*args):
    return subprocess.run(["git",*args],cwd=path,capture_output=True,check=True,timeout=90).stdout


def source(path,revision):
    require(revision=="HEAD" or re.fullmatch(r"[a-f0-9]{40}(?:[a-f0-9]{24})?",revision),
            "HEAD oder vollständige Commitkennung angeben.")
    blob = git(path,"archive","--format=zip",revision)
    with zipfile.ZipFile(BytesIO(blob)) as archive:
        files = {}
        for entry in archive.infolist():
            if entry.is_dir():
                continue
            name = entry.filename
            require(name not in files and not stat.S_ISLNK(entry.external_attr>>16),
                    "Unerwarteter Eintrag im Quellstand.")
            content = archive.read(entry)
            if name.endswith(".cmd"):
                content = content.replace(b"\r\n",b"\n").replace(b"\n",b"\r\n")
            files[name] = sha(content)
        require(files.get("LICENSE.md")==LICENSE,"Abweichende Privatlizenz.")
        report = json.loads(archive.read("mobile/Android-Pilot324.json"))
    return files,report


def bundle_source(blob):
    # Kein Checkout, keine Ausführung von Programmen aus dem Bundle.
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        saved = root/"Quelle.bundle"
        saved.write_bytes(blob)
        refs = git(root,"bundle","list-heads",str(saved)).decode("ascii").splitlines()
        head, = [line.split()[0] for line in refs if line.endswith(" HEAD")]
        require(sorted(refs)==[head+" HEAD",head+" refs/heads/main"],"Git-Zweige im Paket prüfen.")
        git(root,"clone","--bare","--quiet",str(saved),"quelle.git")
        bare = root/"quelle.git"
        require(git(bare,"rev-parse","HEAD").decode().strip()==head,"Git-Ziel im Paket prüfen.")
        git(bare,"fsck","--strict","--no-reflogs")
        return source(bare,"HEAD")[0]


def inventory(archive):
    result = {}
    entries = archive.infolist()
    require(len(entries)<=10000 and sum(item.file_size for item in entries)<=512*1024**2,
            "Unerwarteter Paketumfang.")
    for item in entries:
        name = item.filename.removeprefix(PREFIX)
        require(item.filename==PREFIX+name and "\\" not in name and ":" not in name and
                not set(name.split("/")) & {"",".",".."} and name not in result and
                stat.S_ISREG(item.external_attr>>16),"Ungültiger Paketeintrag.")
        expected = 0o755 if name.endswith((".sh",".exe","/python3.13")) else 0o644
        require(stat.S_IMODE(item.external_attr>>16)==expected,"Dateirechte im Archiv prüfen.")
        result[name] = sha(archive.read(item))
    stored = result.pop(MANIFEST,None)
    require(stored==sha(manifest(result)),"Manifest stimmt nicht mit ZIP überein.")
    return result


def compare(actual,sources,runtimes,book,bundle,apk):
    expected = dict(sources)
    expected.update(runtimes)
    expected["Handbuch.html"] = book
    expected["Quelle.bundle"] = bundle
    if apk:
        expected["mobile/"+apk["name"]] = apk["sha256"]
    require(actual==expected,"Die Ausgabe weicht von den geprüften Komponenten ab.")


def verify(path,revision="HEAD",apk=None):
    files,report = source(ROOT,revision)
    ref = sha(manifest(files))
    if apk is not None:
        require(sha(apk.read_bytes())==report["sha256"] and apk.name==report["name"],
                "Die separate APK stimmt nicht mit der Referenz überein.")
    data = path.read_bytes()
    with zipfile.ZipFile(BytesIO(data)) as archive:
        actual = inventory(archive)
        runtimes = {name:digest for name,digest in actual.items()
                    if name.startswith(("runtime/","runtime-linux/"))}
        require(len(runtimes)==40 and sha(manifest(runtimes))==RUNTIME,
                "Freigegebenen Laufzeitbestand separat prüfen.")
        bundle = archive.read(PREFIX+"Quelle.bundle")
        compare(actual,files,runtimes,sha((ROOT/"Handbuch.html").read_bytes()),
                sha(bundle),report if apk is not None else None)
        require(bundle_source(bundle)==files,"Quellkopie im Paket weicht vom gewählten Stand ab.")
    return dict(quellen=len(files),quellmanifest=ref,laufzeitdateien=len(runtimes),dateien=len(actual),
                archiv_sha256=sha(data),apk_sha256=report["sha256"] if apk is not None else None,
                quelle_und_paket_gleich=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("archiv",type=Path,nargs="?")
    parser.add_argument("--quellen",action="store_true",help="Nur das Manifest des Git-Stands ausgeben")
    parser.add_argument("--stand",default="HEAD")
    parser.add_argument("--apk",type=Path)
    args=parser.parse_args()
    try:
        if args.quellen:
            if args.archiv or args.apk:
                parser.error("Quellvergleich und Archivprüfung getrennt ausführen.")
            files,_ = source(ROOT,args.stand)
            print(json.dumps(dict(quellen=len(files),quellmanifest=sha(manifest(files))),sort_keys=True))
        elif args.archiv is not None:
            print(json.dumps(verify(args.archiv,args.stand,args.apk),sort_keys=True))
        else:
            parser.error("Eigenes ZIP-Archiv oder --quellen erforderlich.")
    except (OSError,ValueError,KeyError,subprocess.SubprocessError,zipfile.BadZipFile):
        raise SystemExit("Paket, Git-Stand, Referenzdateien und Handbuch abgleichen. Prüfung fehlgeschlagen.")
