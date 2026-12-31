"""Reproduzierbare 35-Tage-Probe mit zwei Standorten und beiliegendem Testnetz."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.common import sim_time,ensure,SITES
from app.server import build


def check(source,site,week,game):
    ledger=Counter()
    for entry in source["entries"]:
        ledger[entry["invoice_id"]]+=entry["amount"]
    bills=source["invoices"]
    for invoice in bills:
        iid=invoice["id"]
        balance=invoice["amount"]-invoice["paid"]-invoice["credit"]
        ensure(balance==ledger[iid],f"{site}, Woche {week}, Beleg {iid} · Saldo weicht vom Journal ab.")
    ensure(set(ledger)<={b["id"] for b in bills},"Verwaiste Buchungen.")
    b=source["billing"]
    ensure(source["integrity"]=="ok","Datenbankintegrität prüfen.")
    ensure(game["pilotStatus"]=="draft" and b["pilotInvoice"],"Erinnerungsentwurf fehlt.")
    ensure(game["counts"]["errors"]==0 and not b["planning"],"Offene Störung im Testbetrieb.")
    ensure(b["debits"]==b["returns"]+len(b["queue"]),"Einzüge sind unvollständig zugeordnet.")
    ensure(game["counts"]["visits"]==game["counts"]["granted"],"Unerwartete Ablehnung im Normalprofil.")
    ensure(game["day"]==week*7+1 and not game["running"],"Spieluhr prüfen.")
    return dict(week=week,at=game["at"],checked=len(bills),visits=game["counts"]["visits"],
                contracts=game["counts"]["new"],debits=b["debits"],returns=b["returns"],
                pending=len(b["queue"]),drafts=b["drafts"],balance=sum(ledger.values()))


def run(verbose):
    report=dict(start="2026-12-27T09:00",seed=42,visits=20,returnRate=100,incidentRate=0,sites={})
    with tempfile.TemporaryDirectory() as temp,sim_time(report["start"]),build(
            Path(temp)/"spiel-1.sqlite3",simulator=True) as srv:
        service=srv.service
        session=service.request("","login",dict(login="admin"))["session"]
        for site in SITES:
            report["sites"][site]=[]
            service.request(session,"sim.play",dict(_site=site,cmd="settings",request_id="monat-start-01",
                settings={k:report[k] for k in ("seed","visits","returnRate","incidentRate")}))
            service.request(session,"sim.life",dict(_site=site,cmd="settings",request_id="monat-life-01",
                settings={"automatic":False,"social":False}))
            for week in range(1,6):
                game=service.request(session,"sim.play",dict(_site=site,cmd="advance",minutes=10080,
                                     request_id=f"monat-woche-{week}"))["game"]
                source=service.check(session,site)
                row=check(source,site,week,game)
                report["sites"][site].append(row)
                if verbose:
                    print(f"{site:10} Woche {week}   {row['visits']:4} Ankünfte   {row['checked']:4} Belegsalden geprüft   OK",flush=True)
            ensure(all(game["counts"]["kinds"].values()),"Unvollständiger Kundenmix.")
            ensure(sum(r["period"]=="2026-12" for r in source["reports"])==2,"Beide Partnerberichte erforderlich.")
        report.update(passed=True)
    return report


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json",action="store_true",help="Ergebnisse als JSON ausgeben")
    args=parser.parse_args()
    result=run(not args.json)
    print(json.dumps(result,ensure_ascii=False,indent=2) if args.json else "Beide 35-Tage-Läufe erfolgreich. Kein Spielstand verändert.")
