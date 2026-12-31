"""Schichtstudio über HTTP prüfen. Nur vertrauenswürdige lokale Manager-Installationen auswählen."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import sim_replay
from app.common import AppError, SITES
from scripts.generationstest import ROOT, Failure, attach, check, clone, process


def read_file(path):
    check(path.is_file() and not path.is_symlink(), "Lokale JSON-Datei erforderlich")
    with path.open("rb") as f:
        return sim_replay.parse(f.read(sim_replay.LIMIT+1).decode("ascii"))


def verify(spec, candidate=ROOT):
    sim_replay.validate(spec)
    check((candidate/"studio.py").is_file(), "Manager-Paket fehlt")
    with tempfile.TemporaryDirectory(prefix="Schichtprobe 39 ") as tmp:
        base = Path(tmp)/"Start"
        base.mkdir()
        # Mit der gewählten älteren Ausgabe anlegen, damit der vorige Manager niemals
        # einen bereits aktualisierten Stand zurückschreiben muss.
        with process(ROOT,base,"server",seed_date=sim_replay.DAY) as server:
            with attach(server,candidate,base) as (manager,_):
                check(manager.call("state",_site=spec["start"]["site"])["ctx"]["demo"] is True,
                      "Synthetischer Ausgangsstand fehlt")
        labs = []
        for label, root in (("Referenz",ROOT),("Vergleich",candidate)):
            folder = Path(tmp)/label
            clone(base,folder)
            with process(ROOT,folder,"server") as server:
                with attach(server,root,folder) as (manager,versions):
                    result = sim_replay.run(spec,server.call,manager.call)
                    labs.append(dict(manager=versions["managerVersion"],simulator=versions["simulatorVersion"],
                                     differences=result["differences"],actual=result["file"]["expected"]))
        a, b = [lab["actual"] for lab in labs]
        diffs = [k for k in a if a[k] != b[k]]
        ok = not diffs and not any(lab["differences"] for lab in labs)
        return dict(passed=ok, differences=diffs, checkedExpected="expected" in spec, labs=labs,
                    externalPackage=candidate != ROOT, reference=dict(spec,expected=a))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("datei",nargs="?",type=Path,help="Schichtprobe aus dem Schichtstudio")
    p.add_argument("--manager",type=Path,default=ROOT,help="Vertrauenswürdige ältere Installation mit studio.py")
    p.add_argument("--plan",choices=("rush","gate","club"))
    p.add_argument("--standort",choices=SITES)
    p.add_argument("--seed",type=int)
    p.add_argument("--ferndienst",action="store_true")
    p.add_argument("--abwarten",action="store_true")
    p.add_argument("--export",type=Path,help="Neue JSON-Datei mit Referenzergebnis anlegen")
    args = p.parse_args()
    if args.datei and (args.plan or args.standort or args.seed is not None or args.ferndienst or args.abwarten):
        p.error("Entweder eine Datei oder eigene Startwerte angeben.")
    try:
        if args.datei:
            spec = read_file(args.datei)
        else:
            spec = sim_replay.draft(args.plan or "rush",42 if args.seed is None else args.seed,
                                    args.standort or SITES[0],args.ferndienst,"wait" if args.abwarten else "care")
        if args.export:
            check(args.export.suffix.lower()==".json" and not args.export.exists(),"Neue JSON-Datei auswählen")
        result = verify(spec,args.manager.resolve())
        if args.export and result["passed"]:
            with args.export.open("x", encoding="ascii") as f:
                json.dump(result["reference"],f,indent=2)
        print(json.dumps(result,indent=2))
        return 0 if result["passed"] else 1
    except Failure as exc:
        print(json.dumps(dict(passed=False,error=str(exc))))
    except (UnicodeError, AppError):
        print(json.dumps(dict(passed=False,error="Datei, Startwerte und Laborstand prüfen.")))
    except Exception:
        print(json.dumps(dict(passed=False,error="Lokales Labor oder Programmversion prüfen.")))
    return 1


if __name__=="__main__":
    raise SystemExit(main())
