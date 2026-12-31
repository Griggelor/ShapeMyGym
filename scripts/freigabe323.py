"""Prüft den Git-Stand ohne private Begriffe in das Projekt oder seine Ausgaben zu übernehmen."""
import argparse
import io
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import unicodedata
import zipfile

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN = {".pem",".key",".db",".sqlite",".sqlite3",".der",".crt",".pfx",".jks",".keystore",".p12",
             ".log",".bak",".csv",".fitlink",".gob",".gop",".studioarchiv",".studioprofil",".mobileprovision",".apk",".aab",".ipa",
             ".zip",".bundle",".gz",".tar",".7z",".pyc",".dll",".exe",".so",".pyd",".pdf"}
BLOCKED = {".git","daten","laufzeit","runtime","runtime-linux","vergleich","sicherungen","__pycache__"}
RAW = re.compile(rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----|(?:gh[pousr]_|github_pat_)[a-zA-Z0-9_]{32,}|"
                 rb"(?:sk-live-|sk-proj-)[a-zA-Z0-9_-]{24,}")
MAX_NESTED = 96*1024*1024


def normalize(text):
    text=unicodedata.normalize("NFKC",text).casefold().replace("!", "i")
    return re.sub("[^a-z0-9]+","",text)


def terms_file(path):
    if not path or not path.is_file() or path.resolve().is_relative_to(ROOT):
        raise ValueError("Eine private Prüfliste außerhalb des Projekts angeben.")
    terms={normalize(line) for line in path.read_text(encoding="utf-8-sig").splitlines()
           if line.strip() and not line.lstrip().startswith("#")}
    if not terms or any(len(w)<4 for w in terms):
        raise ValueError("Prüfliste fehlt oder enthält zu kurze Einträge.")
    return terms


def match(data, terms):
    if RAW.search(data):
        raise ValueError("Mögliches privates Schlüsselmaterial.")
    if not terms:
        return
    # ASCII, UTF-8 sowie die gebräuchlichen UTF-16- und UTF-32-Kodierungen.
    raw=data.replace(b"\0",b"").decode("utf-8","ignore")
    value=normalize(raw)
    if any(w in value for w in terms):
        raise ValueError("Privater Begriff in Pfad oder Inhalt.")


def check(name, data, terms, *, package=False):
    path=PurePosixPath(name)
    if not name or path.is_absolute() or ".." in path.parts or "\\" in name or ":" in name:
        raise ValueError("Unzulässiger Pfad.")
    if any(k.lower() in BLOCKED-({"runtime","runtime-linux"} if package else set())
           or k.lower().startswith(".env") for k in path.parts):
        raise ValueError("Privater Ordner oder lokale Konfiguration.")
    archive=package and (name=="runtime/python313.zip" or re.fullmatch(r"mobile/ShapeMyGym_[0-9.]+_Offline\.apk",name))
    compiled=package and path.parts[0] in ("runtime","runtime-linux") and path.suffix.lower() in (".dll",".exe",".pyd",".so")
    if path.suffix.lower() in FORBIDDEN and not (archive or compiled):
        raise ValueError("Nicht freigegebener Dateityp.")
    match(name.encode(),terms)
    if archive:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            infos=z.infolist()
            if len({it.filename for it in infos})!=len(infos) or sum(it.file_size for it in infos)>MAX_NESTED:
                raise ValueError("Unerwartetes Archiv.")
            for it in infos:
                match(it.filename.encode(),terms)
                match(z.read(it),terms)
    else:
        if data.startswith((b"PK\x03\x04",b"SQLite format 3\0",b"%PDF-")):
            raise ValueError("Unerwartetes Archiv, Datenbank oder PDF.")
        match(data,terms)


def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)


def verify(terms, *, initial=False):
    if initial:
        if git("rev-list","--count","HEAD").strip()!=b"1" or git("rev-parse","--is-shallow-repository").strip()!=b"false":
            raise ValueError("Der Startstand erfordert genau einen vollständigen Commit.")
    if git("status","--porcelain"):
        raise ValueError("Arbeitsverzeichnis zuerst prüfen und Änderungen sichern.")
    match(git("log","--format=%B%n%an%n%ae%n%cn%n%ce","HEAD"),terms)
    match(git("ls-tree","-r","--name-only","-z","HEAD"),terms)
    count=0
    with tempfile_archive() as z:
        for i in z.infolist():
            if i.is_dir():continue
            if (i.external_attr>>16)&0o170000==0o120000:
                raise ValueError("Verknüpfungen sind nicht erlaubt.")
            check(i.filename,z.read(i),terms)
            count+=1
    return count


def tempfile_archive():
    return zipfile.ZipFile(io.BytesIO(git("archive","--format=zip","HEAD")))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--begriffe",type=Path,help="Private Prüfliste, ein Eintrag pro Zeile")
    parser.add_argument("--initial",action="store_true",help="Eigenständigen ersten Commit prüfen")
    args=parser.parse_args()
    words=terms_file(args.begriffe) if args.begriffe else set()
    if args.initial and not words: parser.error("Zum Start ist die private Prüfliste erforderlich.")
    try:
        n=verify(words,initial=args.initial)
    except ValueError as exc:
        raise SystemExit(str(exc))
    print("ShapeMyGym ·",n,"Git-Dateien geprüft ·", "inklusive privater Prüfliste" if words else "nur Strukturprüfung")


if __name__=="__main__":
    main()
