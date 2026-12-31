"""Gleiche Gäste, drei Verläufe. Wechsel des getrennten Managers bei voller Karte."""
import argparse
import json
from pathlib import Path
import tempfile

import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.generationstest import ROOT, attach, check, play, process, Failure


def run(folder, candidate, repair):
    folder.mkdir()
    with process(ROOT, folder, "server", seed_date="2026-12-27") as server:
        def state():
            return server.call("sim.state", _site="Nord")

        def life(rid, cmd, **p):
            return server.call("sim.life", _site="Nord", request_id="vergleich-35-"+rid, cmd=cmd, **p)

        with attach(server, candidate, folder) as (manager, version):
            check(manager.call("state", _site="Nord")["ctx"]["demo"], "Kein Testbetrieb")
            manager.call("sim.state", _site="Nord", expect=(403,))
            server.call("state", _site="Nord", expect=(403,))
            play(server, "config", "settings", settings=dict(visits=0, seed=42, pilot=False, incidentRate=0))
            life("rules", "settings", settings=dict(automatic=False, social=True))
            first = life("wave", "wave", count=10)
            before = first["training"]
            check(before["elapsed"]==20 and len(first["inside"])==len(before["guests"])>0,
                  "Gruppenprobe ohne eindeutige Anwesende")
            devices = [d for d in before["stations"] if d["status"]=="busy" and not d["id"].startswith("mat")]
            check(devices, "Kein geeignetes Gerät belegt")
            target = max(devices, key=lambda x:len(x["queue"]))["id"]
            finance = manager.call("state", _site="Nord")["finance"]["invoices"]
        # Volles Studio. Der erste Manager ist beendet, nur der Server bleibt bestehen.
        with attach(server, ROOT, folder) as (manager, _):
            again = life("wave", "wave", count=10)
            check(again["training"]==before, "Welle doppelt verarbeitet oder Zustand beim Wechsel verloren")
            if repair is not None:
                life("fault", "training", intervention="break", target=target)
            play(server, "five", "advance", minutes=5)
            if repair:
                life("repair", "training", intervention="repair", target=target)
            check(manager.call("state", _site="Nord")["finance"]["invoices"]==finance,
                  "Eingriff verändert Rechnungen")
            play(server, "end", "advance", minutes=175)
            end = state()
            check(not end["inside"] and end["season"]["total"]==len(first["inside"]),
                  "Nicht jeder bestätigte Besuch ist abgeschlossen")
            check(not server.call("sim.state", _site="Sued")["season"]["total"], "Standort vermischt")
            summary = {k:end["season"][k] for k in ("total","completed","minutes","avgWait","motivation",
                                                    "valueCent","costCent","netCent")}
            return before, summary, target, version["managerVersion"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manager", type=Path, default=ROOT, help="Optionaler erster Manager aus einem zweiten Testpaket")
    first = parser.parse_args().manager.resolve()
    report = {}
    with tempfile.TemporaryDirectory(prefix="Studio 35 ") as temp:
        reference = None
        for key, repair in (("normal",None),("defekt",False),("reparatur",True)):
            before, summary, target, version = run(Path(temp)/key, first, repair)
            if reference is None:
                reference = before
            check(reference==before, "Abweichung bei identischen Startbedingungen")
            report[key] = summary
        check(report["reparatur"]["costCent"]==1500 and report["defekt"]["costCent"]==0,
              "Reparaturkosten nicht eindeutig")
        print(json.dumps(dict(simulation="3.5", firstManager=version, differentPackage=first!=ROOT,
                              target=target, outcomes=report), ensure_ascii=False, indent=2))


if __name__=="__main__":
    try:
        main()
    except (Failure, OSError, KeyError, ValueError) as exc:
        raise SystemExit("Studiovergleich abgebrochen. "+(str(exc) if isinstance(exc,Failure)
                          else "Paketordner und Programmstand prüfen.")) from None
