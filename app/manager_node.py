"""Verwaltungsprozess. Privater JSON-Kanal, keine SQL-, Datei- oder URL-Parameter."""
import base64
import os
from pathlib import Path
import secrets
import sys
import json
from contextlib import closing, nullcontext
from . import diagnostics as diag, providers, sim_actions, sim_billing, studio, access, finance
from .common import SITES, ensure, one, rows, sim_time, today, AppError
from .db import connect
from .errors import describe
from .server import Service
from .lab_store import image

PUBLIC=("info","login","logout","register","setup")


class Node:
    def __init__(self,path,backend):
        self.path=path
        self.service=Service(path,True,simulator=True)
        # Gemeinsamer Fachkern mit dem normalen Start. Keine Spielwelt im Verwaltungsprozess.
        self.service.simulator=False
        self.provider=backend
        self.rehearsal=False
        self.db=connect(path)
        self.ctx=None
        self.before_commit=None
        self.backup_ready=False

    def begin(self,d):
        db=self.db
        ensure(not self.ctx and not db.in_transaction)
        self.backup_ready=False
        if d["op"]!="ai.infer":
            db.execute("BEGIN IMMEDIATE")
        if d.get("tick"):
            ctx=dict(site=d["site"],role="admin",user="admin",member_id=None,demo=True)
            sim_actions._guard(db,ctx)
        else:
            ctx=self.service.context(db,d["session"],d["site"])
        self.ctx=self.service.journal_context(ctx,d.get("session"),d["op"])
        return ctx

    def process(self,verb,d,emit):
        db=self.db
        if verb=="abort":
            db.rollback()
            self.before_commit=None
            self.ctx=None
            self.backup_ready=False
            return
        if verb=="commit":
            ensure(self.ctx)
            if d.get("receipt"):
                ensure(db.in_transaction)
                db.execute("INSERT OR REPLACE INTO meta VALUES('lab.receipt',?)",(d["receipt"],))
            if self.before_commit is not None:
                self.before_commit()
            db.commit()
            self.before_commit=None
            self.ctx=None
            return
        if verb=="receipt":
            return (one(db,"SELECT value FROM meta WHERE key='lab.receipt'") or {}).get("value")
        if verb=="session_count":
            return len(self.service.sessions)
        if verb=="snapshot":
            ensure(self.backup_ready and not self.ctx and not db.in_transaction)
            self.backup_ready=False
            return [base64.b64encode(x).decode("ascii") for x in (image(db),self.provider.snapshot())]
        if verb=="begin":
            return self.begin(d)
        if verb=="public":
            ensure(d["op"] in PUBLIC and not self.ctx)
            with sim_time(**d["clock"]):
                return self.service.request(d["session"],d["op"],d["data"])
        ensure(self.ctx)
        site=self.ctx["site"]
        # Fachliche Ablehnungen einzelner Besuche dürfen keine halben Datensätze hinterlassen.
        unit=sim_billing._step(db) if db.in_transaction else nullcontext()
        with sim_time(**d["clock"]),providers.use(self.provider,site,emit,config=d["options"],
                rehearsal=self.rehearsal and verb=="perform" and d["body"]["action"]=="visit"),unit:
            return self.command(verb,d["body"],emit)

    def command(self,verb,p,emit):
        db,ctx=self.db,self.ctx
        site=ctx["site"]
        if verb=="dispatch":
            ans=self.service.dispatch(db,ctx,p["op"],p["data"])
            if p["op"]=="backup":self.backup_ready=True
            return ans
        if verb=="access":
            ensure(p["op"] in ("scan","kapri","resolve"))
            ans=access.handle(db,ctx,p["op"],p["data"])
            meta=one(db,"""SELECT e.contract_id,e.member_id,e.reason,m.name FROM access_events e
                         LEFT JOIN members m ON m.id=e.member_id AND m.site=e.site
                         WHERE e.id=? AND e.site=?""",(ans["id"],site)) if p["op"]!="resolve" else None
            return [ans,meta]
        sim_actions._guard(db,ctx)
        if verb=="sense":
            return self.provider.passage(p)
        if verb=="incident":
            from . import incidents
            return incidents.report(db,ctx,p)
        if verb=="people":return sim_actions.people(db,ctx)
        if verb=="roster":
            from .simulator import roster
            return roster(db,ctx)
        if verb=="pilot":
            from .sim_engine import pilot_status
            return pilot_status(db,site,p["invoice"])
        if verb=="candidate":
            from .sim_engine import candidate
            return candidate(db,site,**p)
        if verb=="perform":
            return sim_actions.perform(db,ctx,p["action"],p["params"],p["config"])
        if verb=="enroll":
            return sim_billing.enroll(db,ctx,p["cid"],emit)
        if verb=="daily":
            sim_billing.daily(db,ctx,p,emit)
            return p["billing"]
        if verb=="replay":
            return providers.replay_webhooks(db,ctx)
        if verb=="settle":
            return providers.settle_month(db,ctx,p["period"],discrepancy=p["discrepancy"])
        if verb=="task":
            studio.handle(db,ctx,"task",dict(title=p["title"]))
            return db.execute("SELECT MAX(id) FROM tasks WHERE site=?",(site,)).fetchone()[0]
        if verb=="done":
            task=one(db,"SELECT status,owner FROM tasks WHERE id=? AND site=?",(p["task"],site))
            if task and task["status"]=="Offen" and task["owner"] in (None,"",ctx["user"]):
                studio.handle(db,ctx,"task_toggle",dict(id=p["task"]))
                return True
            return False
        if verb=="lead":
            studio.handle(db,ctx,"lead",dict(name="Probetraining Empfehlung "+str(p["id"]),
                email="gast-"+secrets.token_hex(8)+"@example.invalid",day=today(),consent="yes"))
            return
        if verb=="mail":
            return rows(db,"""SELECT m.id,m.invoice_id,i.amount-i.paid-i.credit balance
                      FROM fin_mail m JOIN fin_invoices i ON i.id=m.invoice_id
                      JOIN contracts c ON c.id=i.contract_id AND c.site=i.site
                      WHERE m.id>? AND m.status='Testpostfach' AND i.site=? AND m.stage>0
                      AND c.request_id LIKE 'sim-%' AND i.dispute=0 AND i.review=''
                      AND m.stage=i.stage AND i.amount>i.paid+i.credit ORDER BY m.id""",(p["after"],site))
        if verb=="react":
            if p["act"]=="dispute":
                finance.handle(db,ctx,"dispute",dict(invoice_id=p["invoice_id"]))
                return dict(status="dispute")
            return finance.handle(db,ctx,"pay",dict(invoice_id=p["invoice_id"],amount=p["amount"],
                                   request_id="gast-post-"+str(p["id"]),method="card"))
        if verb=="checks":
            return dict(invoices=rows(db,"SELECT id,amount,paid,credit FROM fin_invoices WHERE site=?",(site,)),
                        entries=rows(db,"""SELECT l.invoice_id,l.amount FROM fin_ledger l JOIN fin_invoices i
                                   ON i.id=l.invoice_id WHERE i.site=?""",(site,)),
                        reports=rows(db,"SELECT period FROM access_reports WHERE site=?",(site,)),
                        integrity=db.execute("PRAGMA integrity_check").fetchone()[0])
        raise AppError("Unbekannter Verwaltungsauftrag.")


def send(**result):
    sys.stdout.buffer.write(json.dumps(dict(v=1,**result),allow_nan=False,separators=(",",":")).encode("ascii")+b"\n")
    sys.stdout.buffer.flush()


def main():
    path,peer=map(Path,sys.argv[1:3])
    hello=json.loads(sys.stdin.buffer.readline())
    with closing(providers.Backend(peer)) as provider:
        with sim_time(**hello["clock"]):
            node=Node(path,provider)
            node.rehearsal=hello.get("rehearsal") is True
        with closing(node.db):
            send(pid=os.getpid(),partner=provider.pid)
            for raw in sys.stdin.buffer:
                msg=json.loads(raw)
                ensure(msg["v"]==1)
                events=[]
                def emit(kind,data):
                    events.append([kind,data])
                with diag.trace(path,msg["op"]) as t:
                    if msg.get("support"):t.ref=msg["support"]
                    try:
                        with diag.defer_partner_reports():
                            result=node.process(msg["verb"],msg["data"],emit)
                        send(result=result,events=events,online=provider.alive)
                    except Exception as exc:
                        issue=describe(exc,t.op)
                        if issue.status>=500:
                            t.record("database","execute",issue.code,level="ERROR",exc=exc,status=issue.status)
                        send(error=dict(message=str(issue),code=issue.code,field=issue.field,
                                        line=issue.line,status=issue.status),online=provider.alive)


if __name__=="__main__":
    main()
