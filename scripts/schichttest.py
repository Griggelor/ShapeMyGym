"""Alle Entscheidungen mit dem Verwaltungszustand vergleichen. Ausschließlich Wegwerfdaten."""
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.common import sim_time,ensure,SITES
from app.server import build


def run():
    report={"sites":{},"decisions":0}
    with tempfile.TemporaryDirectory() as temp,sim_time("2026-12-27T09:00"),build(
            Path(temp)/"spiel-1.sqlite3",simulator=True) as srv:
        service=srv.service
        session=service.request("","login",dict(login="admin"))["session"]
        for site in SITES:
            seq=0
            def call(op="state",**data):
                return service.request(session,op,dict(_site=site,**data))
            def shift(cmd,**data):
                nonlocal seq
                seq+=1
                return call("sim.life",cmd=cmd,request_id=f"schichtprobe-{seq}",**data)["life"]
            life=shift("settings",settings={"social":True,"automatic":False})
            account=call()
            first=set(t["id"] for t in account["tasks"])
            visits=len(account["access"]["events"])
            invoices=account["finance"]["invoices"]
            records=[]
            for item in life["catalog"]:
                for ix in range(2):
                    life=shift("spawn",kind=item["kind"])
                    case=life["cases"][0]
                    if item["hidden"]:
                        ensure(not case["detected"] and len(call()["tasks"])==len(first),"Vorzeitige Meldung.")
                        case=shift("inspect")["cases"][0]
                    pending=call()
                    new=[t for t in pending["tasks"] if t["id"] not in first]
                    ensure(len(new)==1 and new[0]["status"]=="Offen" and new[0]["title"]==case["title"],
                           "Aufgabe passt nicht zum Vorfall.")
                    task=new[0]["id"]
                    first.add(task)
                    action=case["choices"][ix]["id"]
                    life=shift("resolve",id=case["id"],choice=action)
                    ensure(not life["cases"] and not life["physical"],"Belegung nach Lösung fehlerhaft.")
                    review=life["reviews"][0]
                    life=shift("reply",id=review["id"],choice=review["choices"][ix]["id"])
                    account=call()
                    ensure(next(t for t in account["tasks"] if t["id"]==task)["status"]=="Erledigt",
                           "Verwaltung hat die Aufgabe nicht abgeschlossen.")
                    ensure(life["reviews"][0]["reply"] and life["replies"]==len(records)+1,"Board prüfen.")
                    ensure(account["finance"]["invoices"]==invoices and len(account["access"]["events"])==visits,
                           "Unbeabsichtigter Beleg oder Scan.")
                    records.append(dict(kind=item["kind"],choice=action,task=task,stars=review["stars"]))
            ensure(len(account["leads"])==life["referrals"] and life["referrals"]>0,"Empfehlungen prüfen.")
            ensure(life["solved"]==len(records)==60,"Katalog unvollständig.")
            report["sites"][site]=dict(solved=len(records),reviews=life["ratings"],replies=life["replies"],
                                      leads=life["referrals"],cases=records)
            report["decisions"]+=len(records)
    return dict(report,passed=True)


if __name__=="__main__":
    result=run()
    if "--json" in sys.argv:print(json.dumps(result,ensure_ascii=False,indent=2))
    else:
        for site,r in result["sites"].items():
            print(site,r["solved"],"Entscheidungen und erledigte Aufgaben,",r["replies"],"Antworten,",r["leads"],"Empfehlungen")
        print("Alle Schichtproben bestanden. Keine Änderungen an Spielständen.")
