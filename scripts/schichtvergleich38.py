"""Zwei kontrollierte Schichten mit gleichem Startstand in getrennten temporären Laboren."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.betriebsprobe36 import life, profile, world, view, OTHER
from scripts.generationstest import ROOT, Failure, attach, check, process


def trial(folder,seed,intervene):
    with process(ROOT,folder,"server",seed_date="2026-12-01") as server:
        with attach(server,ROOT,folder) as (manager,versions):
            profile(server)
            snapshot=life(server,"series","start-shift",action="start",revision=0,seed=seed,code="rush")
            for step in range(7):
                run=snapshot["series"]
                check(run["active"],"Unerwartetes Schichtende")
                snapshot=life(server,"series","next-"+str(step),action="next",code="rush",revision=run["revision"])
                if step==2:
                    check(view(manager)["mailTotal"]==1,"Kundenmail fehlt")
                    station=next(s for s in snapshot["training"]["stations"] if s["id"]=="run1")
                    check(station["hold"]=="broken","Gerätesperre fehlt")
                if intervene and step in (2,4,5):
                    item=snapshot["life"]["cases"][0]
                    check(item["kind"]=={2:"machine",4:"queue",5:"heat"}[step],"Falscher Vorfall")
                    snapshot=life(server,"resolve","answer-"+str(step),id=item["id"],choice=item["choices"][0]["id"])
            history=snapshot["series"]["history"]
            check(not snapshot["series"]["active"] and len(history)==1,"Abschluss fehlt")
            row=history[0]
            m=row["metrics"]
            check(row["elapsed"]==120 and row["status"]=="finished","Zeitfenster der Serie")
            check(m["visits"]==10 and m["granted"]+m["denied"]==10 and m["errors"]==0,"Besuchsprofil")
            check(m["solved"]==(3 if intervene else 0) and m["missed"]==(0 if intervene else 3),"Entscheidungen")
            check(not world(server,OTHER)["series"]["attempts"] and not view(manager,OTHER)["mailTotal"],
                  "Zweiter Standort verändert")
            meter=manager.call("ops.analysis",_site="Nord")["current"]
            check(meter["meter"]["measured"]==120 and meter["mail"]["incoming"]==1,"Zähler und Posteingang")
            return dict(simulator=versions["simulatorVersion"],manager=versions["managerVersion"],series=row,
                        occupancy=meter["meter"]["peopleMinutes"],blocked=meter["downtime"]["minutes"])


def compare(seed,intervene):
    with tempfile.TemporaryDirectory(prefix="Schichtvergleich 38 ") as folder:
        first=trial(Path(folder)/"A",seed,intervene)
        second=trial(Path(folder)/"B",seed,intervene)
        check(first==second,"Abläufe oder Auswertungen weichen voneinander ab")
        return dict(passed=True,identical=True,labs=2,intervention=intervene,**first)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed",type=int,default=42,help="Startwert der Serie, 1 bis 999999")
    parser.add_argument("--abwarten",action="store_true",help="Alle drei Vorfälle unbeantwortet lassen")
    args=parser.parse_args()
    if not 1<=args.seed<=999999:
        parser.error("Startwert außerhalb des Bereichs.")
    try:
        print(json.dumps(compare(args.seed,not args.abwarten),indent=2,ensure_ascii=True))
    except Failure as exc:
        raise SystemExit("Schichtvergleich fehlgeschlagen. "+str(exc)) from None
    except Exception:
        raise SystemExit("Lokales Labor oder Antwortformat prüfen.") from None
