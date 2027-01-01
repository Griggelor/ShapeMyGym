"""Lokale Vergleichsprobe mit Wegwerfdaten. Zehn gleichzeitige Aufgaben in zwei Teststudios."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, ExitStack
from math import ceil
from pathlib import Path
import json
import platform
import sys
import tempfile
from threading import Barrier, BrokenBarrierError
from time import perf_counter

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import db, operations
from app.common import sim_time, SITES
from app.server import Service
from scripts.mandatsprobe330 import seed, verify_export
from tests.test_message_photo314 import frame

CLOCK="2026-12-30T12:30"
ROUNDS=16
MEASUREMENTS=("Buchung","Hinweis","Mandat","Buchhaltung","Sicherung")


def check(ok):
    if not ok:
        raise ValueError("Die fachliche Gegenprüfung ist fehlgeschlagen.")


def stats(times):
    ordered=sorted(times)
    # Auch in der kompakten Laufzeit ohne die optionalen Dezimalmodule.
    n=len(ordered)
    middle=(ordered[(n-1)//2]+ordered[n//2])/2
    return dict(n=n,median=round(middle,2),
                p95=round(ordered[ceil(.95*len(ordered))-1],2),
                p99=round(ordered[ceil(.99*len(ordered))-1],2),maximum=round(max(ordered),2))


def measure(number):
    with tempfile.TemporaryDirectory() as tmp,sim_time(CLOCK):
        path=Path(tmp)/"studio.sqlite3"
        services=[Service(path) for _ in range(number)]
        jobs=[]
        for i,site in enumerate(SITES):
            contract=seed(services[0],site,250)[0]
            with closing(db.connect(path)) as conn:
                for j,role in enumerate(("member","member","finance","finance","admin")):
                    name="probe"+str(i)+str(j)
                    member=i*10+1+j if role=="member" else None
                    conn.execute("INSERT INTO users(login,role,site,member_id,demo) VALUES(?,?,?,?,1)",
                                 (name,role,site,member))
                    service=services[(i+j)%number]
                    token=service.request("","login",dict(login=name))["session"]
                    jobs.append((service,token,i,j,contract))
        # Ein Kunde je Aufgabe und Standort. Zwei Arbeitsthreads je Dienst.
        photo=frame(160,120)
        arrivals=Barrier(len(jobs)+1,timeout=60)
        def work(job,requested,order):
            service,token,i,j,contract=job
            site=SITES[i]
            def call(op,**data):
                return service.request(token,op,dict(_site=site,**data))
            with sim_time(CLOCK):
                started=perf_counter()
                if j==0:
                    response=call("member.booking",version=1,id=i+1,intent="book" if (order//2)%2==0 else "cancel",
                                  revision=order//2,request_id="probe-book-"+str(order//2))
                elif j==1:
                    response=call("member.message",version=1,request_id="probe-mail-"+str(order//2),
                                  topic="device",subject="Rad",body="Pedal prüfen",photo=photo)
                elif j==2:
                    response=call("finance.mandate" if order%2 else "finance.revoke_mandate",contract_id=contract)
                elif j==3:
                    response=call("finance.export")
                else:
                    response=call("backup")
                return (started-requested)*1000,(perf_counter()-requested)*1000,response

        def user(job):
            calls=[]
            try:
                for n in range(ROUNDS):
                    arrivals.wait()
                    future=pools[services.index(job[0])].submit(work,job,perf_counter(),n)
                    calls.append(future.result())
            except BaseException:
                arrivals.abort()
                raise
            return calls

        with ExitStack() as stack:
            pools=[stack.enter_context(ThreadPoolExecutor(2)) for s in services]
            clients=stack.enter_context(ThreadPoolExecutor(len(jobs)))
            pending=[clients.submit(user,j) for j in jobs]
            begin=perf_counter()
            try:
                for n in range(ROUNDS):
                    arrivals.wait()
                results=[future.result() for future in pending]
            except BrokenBarrierError:
                for future in pending:
                    error=future.exception()
                    if error and not isinstance(error,BrokenBarrierError):
                        raise error
                raise
            elapsed=perf_counter()-begin
        for (_,_,i,j,_),rows in zip(jobs,results):
            replies=[r[2] for r in rows]
            if j in (0,1):
                for a,b in zip(replies[::2],replies[1::2]):
                    check(not a.get("duplicate") and b==dict(a,duplicate=True))
                if j==1:check(len({r["id"] for r in replies})==ROUNDS//2)
            if j==2:check(all(r["active"]==bool(n%2) for n,r in enumerate(replies)))
            if j==3:
                for r in replies:verify_export(services[0],SITES[i],r)
            if j==4:
                for r in replies:check((path.parent/"Sicherungen"/r["name"]).is_file())
        with closing(db.connect(path)) as conn:
            for site in SITES:
                check(len(list(operations._all(conn,site,"appReceipt")))==ROUNDS)
            check(not conn.execute("SELECT COUNT(*) FROM bookings").fetchone()[0])
            check(conn.execute("PRAGMA quick_check").fetchone()[0]=="ok")
        check(len(list((path.parent/"Sicherungen").glob("*.sqlite3")))==2*ROUNDS)
        all_rows=[x for r in results for x in r]
        return dict(dienste=number,nutzer=len(jobs),fehler=0,sekunden=round(elapsed,3),
                    vorgaengeProSekunde=round(len(all_rows)/elapsed,1),gesamtMs=stats([r[1] for r in all_rows]),
                    wartezeitMs=stats([r[0] for r in all_rows]),
                    teilzeitenMs={name:stats([r[1] for rows in results[j::5] for r in rows])
                                  for j,name in enumerate(MEASUREMENTS)})


if __name__=="__main__":
    print(json.dumps(dict(architektur=platform.machine(),system=platform.system(),python=platform.python_version(),vergleich=[measure(i) for i in (1,2)])))
