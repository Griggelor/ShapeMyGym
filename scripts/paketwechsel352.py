"""Probe mit zwei frisch entpackten, vorab geprüften eigenen Paketen. Nur synthetische Daten."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


def require(test,reason):
    if not test:
        raise ValueError(reason)


def inventory(root):
    require(not (root/"daten").exists(),"Nur eine frische Paketkopie ohne Datenordner verwenden.")
    result={}
    for path in root.rglob("*"):
        require(not path.is_symlink(),"Paket ohne Verknüpfungen verwenden.")
        if path.is_file():
            result[path.relative_to(root).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def probe(old,new):
    old,new=old.resolve(),new.resolve()
    require(old!=new and old not in new.parents and new not in old.parents,
            "Zwei getrennte Verzeichnisse verwenden.")
    require(sys.platform in ("win32","linux"),"Windows oder Linux x64 erforderlich.")
    before=[inventory(root) for root in (old,new)]
    require(before[0]!=before[1],"Zwei unterschiedliche Ausgaben erforderlich.")
    env={k:v for k,v in os.environ.items() if not k.startswith(("SHAPEMYGYM_","PYTHON"))}
    env["PYTHONTZPATH"]=""

    def run(root,packet=None):
        python=root/("runtime/python.exe" if os.name=="nt" else "runtime-linux/python3.13")
        call="produce()" if packet is None else "consume(json.loads(sys.stdin.buffer.read()))"
        code=("import sys,json; from scripts.rechnerwechsel329 import produce,consume; "
              "sys.flags.isolated or sys.exit(1); print(json.dumps("+call+"))")
        result=subprocess.run([str(python),"-B","-X","utf8","-c",code],cwd=root,env=env,
                              input=packet or b"",capture_output=True,timeout=120,check=True)
        return result.stdout

    packet=run(old)
    # Der Rückweg benutzt die unberührte Ausgangskopie. Kein Rückimport neu angelegter Daten.
    results={}
    for label,root in (("umstieg",new),("rueckkehr",old)):
        result=json.loads(run(root,packet))
        require(result.get("bestanden") is True and result["standorte"]==["Nord","Sued"] and
                result["buchungen"]==2 and result["testzahlungen_cent"]==8980,"Quittungen prüfen.")
        results[label]=result
    require(before==[inventory(root) for root in (old,new)],"Inhalt einer Paketkopie hat sich geändert.")
    return dict(paketeUnveraendert=True,**results)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("alt",type=Path)
    parser.add_argument("neu",type=Path)
    args=parser.parse_args()
    try:
        print(json.dumps(probe(args.alt,args.neu),sort_keys=True))
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):
        sys.exit("Beide Paketkopien und Laufzeiten prüfen. Kein erfolgreicher Wechselnachweis.")
