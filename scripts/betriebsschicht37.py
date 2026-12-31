"""Abnahme einer Schicht mit zwei Managerwechseln, Kampagne und technischem Befund."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.betriebsprobe36 import SITE, OTHER, life, world, state, view, write
from scripts.generationstest import ROOT, Failure, attach, check, one, play, process


def probe(folder,previous):
    with process(ROOT, folder, "server",seed_date="2026-12-01") as server:
        with attach(server,previous,folder) as (first,v):
            initial=world(server)
            cfg=initial["events36"]
            check(cfg["supported"] and state(first)["ctx"]["demo"],"Manager mit Betriebsmodul erforderlich")
            settings=dict(cfg["settings"],mode="game",counter=True,telemetry=True,pilot=False,automatic=False,
                          seed=42,visits=0,wear=False,incidentRate=0,perDay=0,returnRate=0)
            life(server,"event_settings","profile37",revision=cfg["revision"],settings=settings,cancelArrivals=True)
            life(server,"campaign","rush37",code="rush",action="start",revision=initial["campaign"]["revision"])
            life(server,"event_fire","request37",type="mail",kind="device",delay=8)
            snapshot=life(server,"wave","group37",count=10)
            check(snapshot["campaign"]["active"]["left"]==160,"Spielzeit der Gruppe")
            mail=one(view(first)["mail"],category="device")
            tid=write(first,"triage","triage37",id=mail["id"],category="device",code="run1")["task_id"]
            task=dict(id=mail["id"],task_id=tid)
            check(len(snapshot["inside"])==10,"Anzahl erfolgreich eingelassener Gäste")
            reference=state(first)["finance"]["invoices"]
        with attach(server,ROOT,folder) as (mgr,new):
            check(world(server)["campaign"]==snapshot["campaign"],"Mission nach Managerwechsel")
            check(view(mgr)["mailTotal"]==1,"Mailverlust oder Mehrfachzustellung")
            write(mgr,"draft","response37",**task,revision=0,body="Wir prüfen die gemeldete Störung.")
            write(mgr,"hours","hours37",month="2026-12",week=["06:00-22:00"]*7,exceptions={},revision=0)
            write(mgr,"asset","asset37",code="run1",revision=0,serial="LF-37",responsible="Team Technik",
                  contractor="Werkstatt",note="Erstes Laufband")
            p=write(mgr,"plan","check37",code="run1",title="Laufgurt prüfen",due="2026-12-01",
                    months=1,kind="inspection",responsible="Team Technik",leadDays=5)
            defect=dict(id=p["id"],revision=1,note="Antrieb beanstandet",result="failed",
                        performedBy="Werkstatt",assetRevision=1,costCent=12500)
            write(mgr,"complete","report37",**defect)
            station=one(world(server)["training"]["stations"],id="run1")
            check(station["physical"]=="ok" and station["hold"]=="broken","Befund erreicht Karte")
            play(server,"hold37","advance",minutes=35)
            write(mgr,"signal","fixed37",code="run1",status="ok")
            dev=one(view(mgr)["devices"],code="run1")
            check(dev["status"]=="broken" and dev["reported"]=="ok","Freigabe übersprungen")
        with attach(server,ROOT,folder) as (mgr,_):
            check(write(mgr,"complete","report37",**defect)["duplicate"],"Prüfbericht doppelt gespeichert")
            check(write(mgr,"draft","response37",**task,revision=0,body="Wir prüfen die gemeldete Störung.")["duplicate"],
                  "Entwurf doppelt gespeichert")
            write(mgr,"draft","review37",**task,revision=1,reviewed=True)
            write(mgr,"release","approval37",code="run1",revision=dev["revision"],note="Prüflauf dokumentiert")
            check(not one(world(server)["training"]["stations"],id="run1")["hold"],"Freigabe fehlt")
            write(mgr,"close","close37",id=mail["id"],note="Technischer Befund geklärt")
            play(server,"end37","advance",minutes=125)
            final=world(server)
            current=mgr.call("ops.analysis",_site=SITE)["current"]
            check(current["downtime"]["openMinutes"]==35 and current["downtime"]["blocks"]==1,
                  "Sperrzeit oder Zahl der Sperren")
            check(current["meter"]["measured"]==180 and current["meter"]["open"]==360,
                  "Dauer der Zählintervalle")
            check(current["maintenance"]["failed"]==1 and current["finance"]["costCent"]==12500,
                  "Prüfbericht in der Monatsanalyse")
            check(current["mail"]["closed"]==1 and current["mail"]["toAssignment"]==12 and
                  current["mail"]["toClose"]==47,"Zeitachse der Mail")
            check(state(mgr)["finance"]["invoices"]==reference,"Verwaltungskosten haben Belege verändert")
            check(not view(mgr,OTHER)["mail"] and not world(server,OTHER)["campaign"]["attempts"],
                  "Übergriff auf zweiten Standort")
            result=final["campaign"]["history"][0]
            check(result["minutes"]==180 and result["stars"]>=1 and not result["practice"],
                  "Kein Kampagnenabschluss in der Wertung")
            return dict(passed=True,initialManager=v["managerVersion"],manager=new["managerVersion"],
                        switches=2,minutes=result["minutes"],stars=result["stars"],meter=current["meter"]["measured"],
                        coverage=current["meter"]["coverage"],blockedMinutes=current["downtime"]["openMinutes"],
                        costCent=current["finance"]["costCent"],assignmentMinutes=current["mail"]["toAssignment"],
                        closeMinutes=current["mail"]["toClose"],otherSiteUnchanged=True,invoicesUnchanged=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manager",type=Path,default=ROOT,help="Vertrauenswürdiges lokales Paket ab Version 3.6")
    args=parser.parse_args()
    try:
        with tempfile.TemporaryDirectory(prefix="Schicht 37 ") as tmp:
            print(json.dumps(probe(Path(tmp),args.manager.resolve()),indent=2))
    except Failure as exc:
        raise SystemExit("Schichtprobe fehlgeschlagen. "+str(exc)) from None
    except Exception:
        raise SystemExit("Schichtprobe fehlgeschlagen. Lokale Laufzeit und Paketpfad prüfen.") from None
