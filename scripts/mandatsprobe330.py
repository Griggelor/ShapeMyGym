"""Mitglieder, Mandatswechsel und Lastschriftlauf mit isolierten Testdaten für beide Studios."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import csv
import io
import os
from pathlib import Path
import sys
import tempfile
from threading import Barrier
from time import perf_counter

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import db, finance
from app.common import AppError, SITES, sim_time, today
from app.server import Service


CLOCK = "2026-12-30T09:00"
DUE = "2027-01-13T09:00"
PRICE = 3490


def check(ok, label):
    if not ok:
        raise ValueError(label)


def seed(service, site, count):
    """Pro Mitglied ein Vertrag, ein altes und ein aktives Mandat sowie ein offener Erstbeitrag."""
    start = 100000 * (SITES.index(site) + 1)
    ids = range(start, start + count)
    tariff = 10 * SITES.index(site) + 1
    stamp = "2026-12-30T06:00:00Z"
    with closing(db.connect(service.path)) as conn, conn:
        conn.execute("BEGIN")
        conn.executemany("INSERT INTO members(id,site,name,email,created) VALUES(?,?,?,?,?)",
                         ((i,site,f"Testkonto {i}",f"test{i}@example.invalid",stamp) for i in ids))
        conn.executemany("""INSERT INTO contracts(id,site,member_id,tariff_id,tariff_name,kind,price,fee,start,
            visits,created,original_price) VALUES(?,?,?,?,'Monatstest','monthly',?,0,?,-1,?,?)""",
                         ((i,site,i,tariff,PRICE,today(),stamp,PRICE) for i in ids))
        conn.executemany("INSERT INTO participants VALUES(?,?,?)",
                         ((i,f"Testkonto {i}",f"Testkonto {i}") for i in ids))
        conn.executemany("INSERT INTO fin_mandates(contract_id,created,revoked) VALUES(?,?,?)",
                         ((i,stamp,"2026-12-30T06:05:00Z") for i in ids))
        conn.executemany("INSERT INTO fin_mandates(contract_id,created) VALUES(?,?)",
                         ((i,"2026-12-30T06:10:00Z") for i in ids))
        conn.executemany("""INSERT INTO fin_invoices(id,site,member_id,contract_id,period,initial,due,amount,created)
            VALUES(?,?,?,?,?,1,?,?,?)""", ((i,site,i,i,today(),today(),PRICE,stamp) for i in ids))
        conn.executemany("INSERT INTO fin_ledger(invoice_id,code,amount,created) VALUES(?,'Erstbeitrag',?,?)",
                         ((i,PRICE,stamp) for i in ids))
        # Ein gescheiterter Kartenvorgang lässt die Lastschrift zu. Nach einem
        # fehlgeschlagenen Einzug braucht es eine bewusste neue Ankündigung.
        conn.executemany("""INSERT INTO fin_attempts(invoice_id,method,amount,status,created,updated)
            VALUES(?,?,?,'failed',?,?)""", ((i,"card" if i%10 else "sepa",PRICE,stamp,stamp) for i in ids))
    return ids


def measured_run(service, site):
    """SQLite-Arbeit am unveränderten Ausgangsbestand messen. Die Probe wird zurückgerollt."""
    steps = queries = 0

    def trace(sql):
        nonlocal queries
        if "fin_attempts" in sql and "'returned'" in sql and "'failed'" in sql:
            queries += 1

    def progress():
        nonlocal steps
        steps += 1000
        return 0

    with closing(db.connect(service.path)) as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.set_trace_callback(trace)
        conn.set_progress_handler(progress,1000)
        begin = perf_counter()
        result = finance.handle(conn,dict(role="admin",site=site,user="admin"),"run",{})
        elapsed = (perf_counter()-begin)*1000
        conn.rollback()
    return result, queries, steps, round(elapsed,2)


def verify_export(service, site, report):
    records = list(csv.reader(io.StringIO(report["csv"]),delimiter=";"))
    body = records[1:-1]
    with closing(db.connect(service.path)) as conn:
        reference = [tuple(row) for row in conn.execute("""SELECT l.id,i.id,i.contract_id,l.amount
            FROM fin_ledger l JOIN fin_invoices i ON l.invoice_id=i.id WHERE i.site=? ORDER BY l.id""",(site,))]
    check(all(r[0]==site for r in body) and records[-1][:2]==[site,"Kontrollsumme"],"CSV-Standort")
    check(reference==[(int(r[1]),int(r[3]),int(r[4]),int(r[8])) for r in body],"CSV-Buchungen unvollständig")
    check(sum(r[3] for r in reference)==report["balance"]==int(records[-1][8]),"CSV-Saldo")
    return len(body)


def compete(service, reader, writers, site, other, cid, active):
    def page(kind="mandates", location=site, **params):
        return service.request(reader,"finanz.page",dict(_site=location,version=1,kind=kind,**params))["finance"]

    op = "finance.mandate" if active else "finance.revoke_mandate"
    old = page()
    token = page("bills",snapshot="")["page"]["snapshot"]
    foreign = page("bills",other,snapshot="")
    start = Barrier(3,timeout=30)

    def write(session):
        with sim_time(CLOCK):
            start.wait()
            try:
                reply = service.request(session,op,dict(_site=site,contract_id=cid))
            except AppError as error:
                expected = "Dieses Mandat besteht bereits." if active else "Kein aktives Mandat."
                check(str(error)==expected,"Unerwartete Ablehnung des zweiten Zugangs")
                return False
            check(reply==dict(contract_id=cid,active=active),"Mandatsänderung nicht bestätigt")
            return True

    with ThreadPoolExecutor(2) as pool:
        jobs = [pool.submit(write,session) for session in writers]
        start.wait()
        during = page()
        check(sum(job.result(timeout=30) for job in jobs)==1,"Mandatsänderung mehrfach oder gar nicht wirksam")
    new = page()
    check(old!=new and during in (old,new),"Mandate und Beitragsvorschau stammen aus verschiedenen Ständen")
    check(sum(not m["revoked"] for m in new["mandates"] if m["contract_id"]==cid)==int(active),
          "Anzahl aktiver Mandate nach paralleler Änderung")
    plan = [r for r in new["plan"] if r["contract_id"]==cid]
    check(plan and all(r["mandate"] is active for r in plan),"Mandatsstatus der Vorschau")
    fresh = page("bills",offset=25,snapshot=token)["page"]
    check(fresh["changed"] and fresh["offset"]==0 and fresh["snapshot"]!=token,
          "Unbemerkter Mandatswechsel zwischen den Belegseiten")
    check(foreign==page("bills",other,snapshot=""),"Mandatswechsel verändert fremden Standort")


def exercise(service, reader, writers, site, other, ids):
    def call(op, **params):
        return service.request(reader,op,dict(_site=site,**params))

    reference = call("state")
    check({m["id"] for m in reference["members"] if m["id"]>=100000}==set(ids),"Mitgliederbestand")
    check(all(m["site"]==site for m in reference["members"]),"Mitglieder eines anderen Standorts")
    overview = call("finanz.page",version=1,kind="mandates")["finance"]
    for field in ("mandates","plan","summary"):
        check(overview[field]==reference["finance"][field],"Abweichende Mandatsansicht")
    sample = [m for m in overview["mandates"] if m["contract_id"]>=100000]
    for revoked in (True,False):
        check(sorted(m["contract_id"] for m in sample if bool(m["revoked"])==revoked)==list(ids),
              "Fehlendes oder fremdes Mandat")
    plan = [r for r in overview["plan"] if r["contract_id"]>=100000]
    check(len(plan)==3*len(ids) and all(r["mandate"] and r["amount"]==PRICE for r in plan),
          "Mandatsvorschau unvollständig")
    for day in ("2027-01-30","2027-02-28","2027-03-30"):
        check(sorted(r["member_id"] for r in plan if r["period"]==day)==list(ids),"Monatsende der Vorschau")

    before = call("finance.export")
    verify_export(service,site,before)
    preview, queries, steps, elapsed = measured_run(service,site)
    expected = {i for i in ids if i%10}
    check(queries==1,"Frühere SEPA-Fehler nicht in genau einer Abfrage gelesen")
    check(call("finance.run")==preview and preview["notices"]==len(expected)
          and not preview["debits"],"Unplausible Vorankündigungen")
    # Widerruf entwertet die erste Ankündigung. Die erneute Erteilung braucht eine neue.
    for active in (False,True):
        compete(service,reader,writers,site,other,ids[1],active)
    check(call("finance.run")["notices"]==1,"Vorankündigung nach Wiedererteilung")
    check(call("finance.export")==before,"Mandatswechsel hat den Export verändert")
    with sim_time(DUE):
        check(call("finance.run")["debits"]==len(expected),"Fällige Lastschriften")
        export = call("finance.export")
        check(not call("finance.run")["debits"] and call("finance.export")==export,
              "Doppelter Einzug bei erneutem Beitragslauf")
        settled = call("state")["finance"]["attempts"]
        actual = [a for a in settled if a["invoice_id"]>=100000 and a["status"]=="paid"]
        check(sorted(a["invoice_id"] for a in actual)==sorted(expected)
              and all(a["method"]=="sepa" and a["amount"]==PRICE for a in actual),
              "Fehlender, doppelter oder unzulässiger Testeinzug")
        entries = verify_export(service,site,export)
    return dict(site=site,members=len(ids),mandates=len(sample),debits=len(actual),entries=entries,
                queries=queries,steps=steps,milliseconds=elapsed)


def run(count=2000):
    with tempfile.TemporaryDirectory(prefix="ShapeMyGym Mandate ") as root,sim_time(CLOCK):
        service = Service(Path(root)/"studio.sqlite3")
        data = {site:seed(service,site,count) for site in SITES}
        with closing(db.connect(service.path)) as conn:
            conn.execute("INSERT INTO users(login,role,site,demo) VALUES('mandat-sued','finance','Sued',1)")

        def login(name):
            return service.request("","login",dict(login=name))["session"]

        reader = login("admin")
        result = []
        for (site,other),name in zip((SITES,SITES[::-1]),("finanzen","mandat-sued")):
            writers = [login("admin"),login(name)]
            result.append(exercise(service,reader,writers,site,other,data[site]))
        return result


if __name__=="__main__":
    lines = ["## Mitglieder und Lastschriftmandate","",
             "Zusätzliche Testkonten mit aktiven und widerrufenen Mandaten. CSV enthält auch den Demobestand.","",
             "| Standort | Mitglieder | Mandate | Testeinzüge | CSV-Buchungen | Abfragen früherer SEPA-Fehler | SQLite-Schritte ca. | Vorankündigung (ms) |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for row in run():
        lines.append("| "+" | ".join(map(str,row.values()))+" |")
    text = "\n".join(lines)+"\n"
    print(text)
    if os.environ.get("GITHUB_ACTIONS")=="true":
        with open(os.environ["GITHUB_STEP_SUMMARY"],"a",encoding="utf-8") as file:
            file.write(text)
