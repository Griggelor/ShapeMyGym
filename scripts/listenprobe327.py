"""Parallele Finanzvorgänge und vollständiger Seitenvergleich in einer temporären Demo."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import os
from pathlib import Path
import sys
import tempfile
from threading import Barrier
from time import perf_counter

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import db
from app.common import sim_time, SITES
from app.server import Service
from tests import listen3221


CLOCK = "2026-12-30T09:00"
ROWS = {"bills":"invoices", "payments":"attempts", "dunning":"messages"}


def check(condition,message):
    if not condition:
        raise ValueError(message)


def measure(service,reader,writer,site,other):
    durations=[]

    def full():
        return service.request(reader,"state",dict(_site=site))["finance"]

    def page(kind,start=0,token="",where=site,**params):
        begin=perf_counter()
        result=service.request(reader,"finanz.page",dict(_site=where,version=1,kind=kind,
            offset=start,snapshot=token,**params))["finance"]
        if where==site:
            durations.append(1000*(perf_counter()-begin))
        return result

    def verify(data,kind,reference,start,changed,**params):
        part=data["page"]
        label=f"{site} · {kind} · {start}"
        items=reference[ROWS[kind]]
        if params.get("filter")=="offen":
            items=[item for item in items if item["open"]]
        check(part["site"]==site and part["kind"]==kind and part["offset"]==start
              and part["limit"]==25 and part["total"]==len(items) and part["changed"] is changed,
              label+" – unerwartete Seitenauswahl.")
        check(data["summary"]==reference["summary"],label+" – abweichende Summen.")
        check(data[ROWS[kind]]==items[start:start+25],label+" – abweichender Inhalt oder Reihenfolge.")

    def race(kind,op,body,**params):
        old=full()
        first=page(kind,**params)
        verify(first,kind,old,0,False,**params)
        token=first["page"]["snapshot"]
        untouched=page(kind,where=other,**params)
        start=Barrier(2,timeout=30)

        def write():
            with sim_time(CLOCK):
                start.wait()
                return service.request(writer,op,dict(_site=site,**body))

        with ThreadPoolExecutor(1) as pool:
            future=pool.submit(write)
            start.wait()
            during=page(kind,25,token,**params)
            result=future.result(timeout=30)
        current=full()
        # Die beiden Transaktionen dürfen in beliebiger Reihenfolge beginnen.
        if during["page"]["changed"]:
            verify(during,kind,current,0,True,**params)
        else:
            verify(during,kind,old,25,False,**params)
            check(during["page"]["snapshot"]==token,"Abweichender Vergleichsstand vor der Buchung.")
        after=page(kind,25,token,**params)
        verify(after,kind,current,0,True,**params)
        check(after["page"]["snapshot"]!=token,"Änderung ohne neuen Vergleichsstand.")
        check(untouched==page(kind,where=other,**params),other+" – standortfremde Änderung.")
        return result

    before=full()
    check(len(before["invoices"])==2005 and len(before["attempts"])>=2000 and len(before["messages"])>=2000,
          site+" – Testbestand nicht vollständig.")
    bill=next(i for i in before["invoices"] if i["initial"] and i["open"] and not i["review"])
    paid=race("bills","finance.pay",dict(invoice_id=bill["id"],method="card",
              request_id="listenprobe-"+site),filter="offen")
    check(paid["status"]=="paid","Zahlung nicht bestätigt.")
    current=next(i for i in full()["invoices"] if i["id"]==bill["id"])
    check(current["open"]==0,"Beleg nach Zahlung noch offen.")
    race("payments","finance.cancel",dict(invoice_id=bill["id"],version=current["version"]))
    reversed_payment=race("dunning","finance.refund",dict(attempt_id=paid["attempt_id"]))
    check(reversed_payment["status"]=="refunded","Erstattung nicht bestätigt.")

    reference=full()
    final=next(i for i in reference["invoices"] if i["id"]==bill["id"])
    check(final["credit"]==final["amount"] and final["paid"]==0,"Storno nicht vollständig.")
    pages=0
    for kind,key in ROWS.items():
        token=""
        seen=set()
        for start in range(0,len(reference[key]),25):
            data=page(kind,start,token)
            verify(data,kind,reference,start,False)
            token=token or data["page"]["snapshot"]
            check(token and token==data["page"]["snapshot"],"Vergleichsstand ist nicht stabil.")
            seen.update(i["id"] for i in data[key])
            pages+=1
        check(len(seen)==len(reference[key]),site+" – fehlende oder doppelte Einträge in "+kind)
    # Die portable Linux-Laufzeit kommt ohne die Decimal-Erweiterung von statistics aus.
    durations.sort()
    n=len(durations)
    median=(durations[(n-1)//2]+durations[n//2])/2
    return (site,pages,len(reference["invoices"]),len(reference["attempts"]),len(reference["messages"]),
            round(median,2))


def run():
    with tempfile.TemporaryDirectory() as root,sim_time(CLOCK):
        service=Service(Path(root)/"studio.sqlite3")
        for site in SITES:
            listen3221.seed(service,site,2000)
        # Die Demo hat nur in Nord bereits einen Finanzzugang.
        with closing(db.connect(service.path)) as conn:
            conn.execute("INSERT INTO users(login,role,site,demo) VALUES('finanzprobe','finance','Sued',1)")
        def login(name):
            return service.request("","login",dict(login=name))["session"]
        reader=login("admin")
        return [measure(service,reader,login(user),site,other)
                for (site,other),user in zip((SITES,SITES[::-1]),("finanzen","finanzprobe"))]


if __name__=="__main__":
    lines=["## Finanzlisten mit gleichzeitigem Buchungszugriff","",
           "Zahlung, Storno und Erstattung je Standort, danach Abgleich mit der Gesamtansicht.","",
           "| Standort | Geprüfte Seiten nach Abschluss | Belege | Zahlungen | Mahnpost | Seitenabruf Median (ms) |",
           "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for row in run():
        lines.append("| "+" | ".join(map(str,row))+" |")
    text="\n".join(lines)+"\n"
    print(text)
    if os.environ.get("GITHUB_ACTIONS")=="true":
        with open(os.environ["GITHUB_STEP_SUMMARY"],"a",encoding="utf-8") as file:
            file.write(text)
