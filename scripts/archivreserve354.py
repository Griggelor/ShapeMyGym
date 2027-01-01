"""Planung aus dem Kurzbericht von archiv320.py --json auf der Standardeingabe. Kein Dateizugriff auf Archive."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import archiv320
from app.common import strict_json, AppError

MIB=1024**2


def plan(report,archive_mib,reserve_mib):
    data=archiv320.compact(report)
    if not data or any(type(n) is not int or not 1<=n<=2**30 for n in (archive_mib,reserve_mib)):
        raise ValueError
    archive=archive_mib*MIB
    reserve=max(reserve_mib*MIB,archiv320.MIN_FREE)
    reasons=[]
    if not data["ok"]:
        reasons.append(data["code"])
    if data["target"] is None:
        reasons.append("ZWEITZIEL_FEHLT")
    if data["sameDevice"]:
        reasons.append("GEMEINSAMER_SPEICHER")
    if data["missingBytes"]:
        reasons.append("KOPIEN_FEHLEN")
    output={}
    for key,label in (("source","Zentrale"),("target","Zweitziel")):
        side=data[key]
        if side is None:
            continue
        required=archive+reserve+(data["missingBytes"] if key=="target" else 0)
        if data["sameDevice"]:
            required=2*archive+reserve+data["missingBytes"]
        shortfall=max(0,required-side["freeBytes"])
        if shortfall:
            reasons.append(label+"_RESERVE")
        if side["files"]>=archiv320.LIMIT:
            reasons.append(label+"_DATEIGRENZE")
        if not side["older"] or side["protected"]<2:
            reasons.append(label+"_RUECKSPIEL")
        output[label]=dict(geschuetzt=side["protected"],pruefbedarf=side["review"],
                           juengsterStart=side["latest"],vorherigerStart=side["older"],
                           fehlenBytes=shortfall,bedarfBytes=required,
                           freiePlatzanzahl=archiv320.LIMIT-side["files"])
    return dict(stand=data["at"],reserveBytes=reserve,ablagen=output,gruende=reasons,
                platzUndZieleNachBericht=not reasons,loeschfreigabe=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("--archiv-mib",type=int,required=True,help="Erwartete Größe je neuer Kopie")
    parser.add_argument("--reserve-mib",type=int,required=True,help="Verbleibender Platz je Medium, mindestens 64 MiB")
    args=parser.parse_args()
    try:
        raw=sys.stdin.buffer.read(65537)
        if len(raw)>65536:
            raise ValueError
        result=plan(strict_json(raw),args.archiv_mib,args.reserve_mib)
    except (ValueError,AppError,OSError):
        print("Archivbericht, Größe und Reserve prüfen.",file=sys.stderr)
        return 2
    print(json.dumps(result,indent=2))
    return 0 if result["platzUndZieleNachBericht"] else 1


if __name__=="__main__":
    sys.exit(main())
