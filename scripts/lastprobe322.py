"""Größe und Zeit für Verwaltung, Post und Einstellungen, ausschließlich temporäre Testdaten."""
from contextlib import closing
from datetime import date
import json
from pathlib import Path
import sys
import tempfile
from time import perf_counter

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import db, operations
from app.server import Service
from app.common import SITES, addmonths, sim_time


def measure():
    with tempfile.TemporaryDirectory() as root,sim_time("2026-12-30T09:00"):
        path=Path(root)/"studio.sqlite3"
        service=Service(path)
        key=service.request("","login",dict(login="admin"))["session"]
        with closing(db.connect(path)) as conn:
            conn.execute("BEGIN")
            for idx,site in enumerate(SITES):
                for i in range(2000):
                    owner=idx*10+1
                    due=addmonths(date(1850,1,1),i).isoformat()
                    stamp=due+"T10:00:00Z"
                    iid=conn.execute("""INSERT INTO fin_invoices(site,member_id,contract_id,period,
                        initial,due,amount,paid,created) VALUES(?,?,?,?,0,?,100,100,?)""",
                        (site,owner,owner,due,due,stamp)).lastrowid
                    aid=conn.execute("""INSERT INTO fin_attempts(invoice_id,method,amount,status,
                        created,updated) VALUES(?,'transfer',100,'paid',?,?)""",(iid,stamp,stamp)).lastrowid
                    conn.execute("INSERT INTO fin_ledger(invoice_id,code,amount,created) VALUES(?,'Folgebeitrag',100,?)",
                                 (iid,stamp))
                    conn.execute("INSERT INTO fin_ledger(invoice_id,code,amount,attempt_id,created) VALUES(?,'Zahlung',-100,?,?)",
                                 (iid,aid,stamp))
                    mid=idx*10000+i+1
                    operations._save(conn,site,"mail",mid,dict(id=mid,sender="probe@example.invalid",subject="Test",
                        received="2026-12-29T08:30",state="new",body="A"*500,member_id=None,task_id=None,category="other"))
            conn.commit()
        results={}
        for site in SITES:
            report=results[site]={}
            baseline=None
            queries={
                "state":("state",{}),
                "summary":("state",dict(taskView="summary",financeView=dict(kind="summary",version=1))),
                "bills":("state",dict(taskView="summary",financeView=dict(kind="bills",version=1))),
                "payments":("state",dict(taskView="summary",financeView=dict(kind="payments",version=1,offset=1975))),
                "invoice":("finanz.page",dict(kind="invoice",invoice=1 if site=="Nord" else 6,version=1)),
                "ops.view":("ops.view",{}),
                "ops.filtered":("ops.view",dict(mailFilter="closed")),
                "studio.profileCatalog":("studio.profileCatalog",{}),
            }
            for label,(op,params) in queries.items():
                times=[]
                for _ in range(7):
                    start=perf_counter()
                    answer=service.request(key,op,dict(_site=site,**params))
                    size=len(json.dumps(answer,ensure_ascii=False,allow_nan=False).encode())
                    times.append(1000*(perf_counter()-start))
                if label=="state":
                    baseline=answer["finance"]
                    assert len(baseline["invoices"])==2005
                    assert len(baseline["attempts"])>=2000
                elif op=="ops.view":
                    assert answer["mailTotal"]==2000 and answer["kpi"]["openMail"]==2000
                    assert len(answer["mail"])==(50 if label=="ops.view" else 0)
                elif op=="studio.profileCatalog":
                    assert answer["storage"]["invoices"]==2005
                else:
                    part=answer["finance"]
                    assert part["summary"]==baseline["summary"]
                    assert len(part["invoices"])<=25 and len(part["attempts"])<=25
                    if label=="summary":assert not part["attempts"] and not part["invoices"]
                    if label=="bills":assert part["invoices"]==baseline["invoices"][:25]
                    if label=="payments":assert part["attempts"]==baseline["attempts"][1975:2000]
                    if label=="invoice":assert part["invoices"][0] in baseline["invoices"]
                report[label]=dict(bytes=size,medianMs=round(sorted(times)[3],2))
        return results


if __name__=="__main__":
    print(json.dumps(measure(),indent=2))
