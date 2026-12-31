"""Create a private Windows trial from a clean Git revision and a vetted runtime."""
import argparse
import hashlib
import sys
from pathlib import Path
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
NAME = "ShapeMyGym_3.27.0_Portabel_x64.zip"


def command(*args, capture=True):
    return subprocess.run(args, cwd=ROOT, check=True, capture_output=capture).stdout


def release(out, apk=None, *, words, initial=False):
    sys.path.insert(0,str(ROOT))
    from scripts.freigabe323 import check as policy, terms_file, verify
    terms=terms_file(words)
    verify(terms,initial=initial)
    if command("git", "status", "--porcelain"):
        raise ValueError("Bitte zuerst den Quellstand prüfen und einchecken.")
    if command("git", "branch", "--show-current").strip() != b"main":
        raise ValueError("Eine Freigabe erfordert einen geprüften main-Stand.")
    if out.exists():
        raise ValueError("Die Zieldatei existiert bereits.")
    files = {}
    paths = command("git", "ls-files", "-z").decode().split("\0")
    for path in filter(None, paths):
        p = ROOT / path
        if p.is_symlink() or p.name.startswith("edge-") or any(x.startswith((".wechsel318-",".vorgemerkt320-")) for x in p.parts) or p.name in ("anlauf320.json","vormerkung320.json","naechstes320.json","zertifikate318.json","wechsel318.json","zentrale318.json","dienst318.json","geraet318.json","notfall318.json","betrieb317.json","archiv317.json","aufsicht317.json","rueckspiel317.json","pruefdienst317.json","ziel317.id","laufend.json","profil.id","sicherung.aktiv") or path.startswith(("daten/","runtime/","runtime-linux/",".git/")) or p.suffix.lower() in (
                ".crt",".der",".csr",".gob",".gop",".studioarchiv",".studioprofil",".part",".fitlink",".pfx",".pem",".key",".db",".sqlite3",".env",".bak",".log",".csv",".apk",".jks",".keystore",".p12",".class",".aab",".ipa",".exe",".dll",".zip"):
            raise ValueError("Projektdatei prüfen: "+path)
        blob = command("git", "show", "HEAD:"+path)
        files[path] = blob.replace(b"\r\n",b"\n").replace(b"\n",b"\r\n") if path.endswith(".cmd") else blob

    if apk is not None:
        sys.path.insert(0,str(ROOT))
        from scripts.check_apk312 import check, NAME as APK
        report = check(apk)
        blob = apk.read_bytes()
        if hashlib.sha256(blob).hexdigest() != report["sha256"]:
            raise ValueError("APK hat sich während des Paketbaus geändert.")
        files["mobile/"+APK] = blob
    for p in (ROOT/"runtime").iterdir():
        if p.is_symlink() or not p.is_file() or p.suffix.lower() not in (".dll",".pyd",".exe",".zip","._pth",".txt"):
            raise ValueError("Laufzeitdatei prüfen: "+p.name)
        files["runtime/"+p.name] = p.read_bytes()
    for name in ("python.exe","python313.dll","python313.zip","python313._pth","sqlite3.dll","_sqlite3.pyd"):
        if "runtime/"+name not in files:
            raise ValueError("Windows-Laufzeit fehlt: "+name)
    for p in (ROOT/"runtime-linux").iterdir():
        if p.is_symlink() or not p.is_file() or (p.name!="python3.13" and p.suffix.lower() not in (".so","._pth",".txt",".py")):
            raise ValueError("Linux-Laufzeitdatei prüfen: "+p.name)
        files["runtime-linux/"+p.name]=p.read_bytes()
    if "runtime-linux/python3.13" not in files:raise ValueError("Linux-Laufzeit fehlt")
    files["Handbuch.html"] = (ROOT/"Handbuch.html").read_bytes()
    for name,blob in files.items():
        policy(name,blob,terms,package=True)
    with tempfile.TemporaryDirectory() as folder:
        bundle=Path(folder)/"Quelle.bundle"
        command("git","bundle","create",str(bundle),"refs/heads/main","HEAD")
        command("git","bundle","verify",str(bundle))
        files["Quelle.bundle"]=bundle.read_bytes()
    files["SHA256SUMS.txt"]="".join(f"{hashlib.sha256(files[n]).hexdigest()}  {n}\n" for n in sorted(files)).encode()
    out.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(out,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name,blob in sorted(files.items()):
            info=zipfile.ZipInfo("ShapeMyGym/"+name,(2026,12,31,0,0,0))
            info.create_system=3
            info.external_attr=(0o100755 if name.endswith((".sh",".exe","/python3.13")) else 0o100644)<<16
            z.writestr(info,blob,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    with zipfile.ZipFile(out) as z:
        if z.testzip() is not None:raise ValueError("Archiv unvollständig.")
    print(len(files),"Dateien",out.stat().st_size,"Bytes",out)
    print(hashlib.sha256(out.read_bytes()).hexdigest())


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,default=ROOT/"dist"/NAME)
    parser.add_argument("--apk", type=Path, help="Freigegebene Offline-APK ins mobile-Verzeichnis aufnehmen")
    parser.add_argument("--begriffe",required=True,type=Path,help="Private Prüfliste außerhalb des Projekts")
    parser.add_argument("--initial",action="store_true",help="Ersten öffentlichen Commit prüfen")
    args = parser.parse_args()
    release(args.out.resolve(), args.apk,words=args.begriffe,initial=args.initial)
