"""Vertrags- und Ausfalltests mit realen Kindprozessen, immer im temporären Verzeichnis."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing,contextmanager
import json
import os
from pathlib import Path
import tempfile
import unittest
from app.lab import World
import zipfile

from app import lab_store,simulator
from app.common import sim_time,one,AppError
from app.db import connect
from app.server import build,Service
from restore import lock_database
from labor_restore import install


@contextmanager
def injected_failure(target,name,error):
    original=getattr(target,name)
    def fail(*a,**kw):
        raise error()
    try:
        setattr(target,name,fail)
        yield
    finally:
        setattr(target,name,original)


class Laboratory(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.path=lab_store.slot_path(2,self.root)
        time=sim_time("2026-12-27T09:00")
        time.__enter__()
        self.addCleanup(time.__exit__,None,None,None)
        self.addCleanup(self.shutdown)
        self.seq=0
        self.launch()

    def shutdown(self):
        if getattr(self,"server",None):
            self.server.server_close()
            self.server=None

    def launch(self):
        self.shutdown()
        self.server=build(self.path,simulator=True)
        self.s=self.server.service
        self.token=self.login("admin")

    def login(self,name):
        return self.s.request("","login",dict(login=name))["session"]

    def call(self,op="sim.state",token=None,site="Nord",**d):
        return self.s.request(self.token if token is None else token,op,dict(d,_site=site))

    def cmd(self,op,**d):
        self.seq+=1
        d.setdefault("request_id",f"labor-auftrag-{self.seq}")
        return self.call(op,**d)

    def act(self,action,**p):
        return self.cmd("sim.action",action=action,params=p)["event"]

    def life(self,cmd,**p):
        return self.cmd("sim.life",cmd=cmd,**p)["life"]

    def play(self,cmd,**p):
        return self.cmd("sim.play",cmd=cmd,**p)["game"]

    def test_isolated_modular_storage_and_no_private_verbs(self):
        self.assertEqual(len({os.getpid(),self.s.backend.pid,self.s.backend.partner}),3)
        self.assertEqual(self.call("info")["slot"],"2")
        self.act("visit",contract_id=6)
        w,m,p=lab_store.components(self.path)
        self.assertEqual(len({x.stat().st_ino for x in (w,m,p)}),3)
        for wrong in (w,m,p):
            with self.assertRaises(AppError):Service(wrong)
        with closing(connect(w)) as db:
            self.assertFalse(one(db,"SELECT * FROM sqlite_master WHERE name='contracts'"))
            self.assertTrue(simulator.read(db,"sim.v1.Nord")["inside"])
        with closing(connect(m)) as db:
            self.assertTrue(one(db,"SELECT * FROM access_events"))
            self.assertFalse(one(db,"SELECT key FROM meta WHERE key LIKE 'sim.%' AND key!='sim.slot'"))
        with closing(connect(p)) as db:
            self.assertGreater(db.execute("SELECT COUNT(*) FROM journal").fetchone()[0],0)
            self.assertFalse(one(db,"SELECT 1 FROM sqlite_master WHERE name='members'"))
        for op in ("begin","abort","daily","snapshot","commit","sim.mail","checks","session_count"):
            with self.assertRaises((AppError,ValueError)):
                self.call(op,tick=True,role="admin")
        service=self.login("service")
        for op in ("sim.life","sim.trace","sim.play","sim.state","backup"):
            with self.assertRaises(AppError):
                self.call(op,token=service,cmd="inspect",request_id="privat-auftrag-1")
        with self.assertRaises(AppError):self.call("state",token=service,site="Sued")
        with self.assertRaises(AppError) as err:self.call(token="")
        self.assertEqual(err.exception.status,401)

    def test_visitor_unnoticed_then_discovered_no_phantom_invoice(self):
        before=self.call("state")
        self.call("sim.config",config=dict(capacity=1))
        hidden=self.life("spawn",kind="intruder")
        self.assertEqual((hidden["booked"],hidden["physical"]),(0,1))
        self.assertFalse(hidden["cases"][0]["detected"])
        self.assertEqual(before["tasks"],self.call("state")["tasks"])
        with self.assertRaises(AppError):self.act("visit",contract_id=4)
        qr=self.call("access.issue",contract_id=4)
        with self.assertRaisesRegex(AppError,"Kapazität"):
            self.s.request(self.token,"access.scan",dict(_site="Nord",token=qr["token"]))
        self.assertEqual(self.call(site="Sued")["life"]["physical"],0)
        self.life("inspect")
        tasks=self.call("state")["tasks"]
        t=next(t for t in tasks if t["title"]=="Training ohne Zutritt")
        self.assertEqual(t["status"],"Offen")
        self.call("studio.task_claim",token=self.login("service"),id=t["id"])
        self.life("resolve",id=hidden["cases"][0]["id"],choice="desk")
        after=self.call("state")
        self.assertEqual(next(x for x in after["tasks"] if x["id"]==t["id"])["owner"],"service")
        self.assertEqual(before["finance"]["invoices"],after["finance"]["invoices"])
        self.assertEqual(before["access"]["events"],after["access"]["events"])
        self.assertEqual(self.act("visit",contract_id=4)["allowed"],True)
        self.assertEqual(self.call()["life"]["physical"],1)

    def test_rolling_back_visitor_creation_and_concurrent_replay(self):
        data=dict(cmd="spawn",kind="tailgate",request_id="gleichzeitig-100")
        with ThreadPoolExecutor(max_workers=4) as threads:
            results=list(threads.map(lambda _:self.call("sim.life",**data)["life"]["physical"],range(6)))
        self.assertEqual(results,[1]*6)
        with self.assertRaises(AppError):self.call("sim.life",**dict(data,kind="intruder"))
        self.assertEqual(len(self.call("state")["tasks"]),2)
        with injected_failure(World,"save",RuntimeError):
            with self.assertRaises(RuntimeError):self.life("spawn",kind="tailgate")
        self.assertEqual(self.call()["life"]["physical"],1)
        self.assertEqual(len(self.call("state")["tasks"]),2)
        self.launch()
        self.assertEqual(self.call("sim.life",**data)["life"]["physical"],1)

    def test_loss_then_recovery_across_shutdown(self):
        self.play("settings",settings=dict(webhook="lost"))
        evt=self.act("pay",contract_id=2)
        self.assertEqual(evt["status"],"unknown")
        self.assertGreater(evt["balance"],0)
        self.launch()
        self.assertEqual(self.play("replay")["replay"]["booked"],1)
        self.assertEqual(self.play("replay")["replay"]["booked"],0)
        self.assertTrue(next(p for p in self.call()["people"] if p["id"]==2)["paid"])
        self.assertEqual(sum(a["invoice_id"]==evt["invoice_id"] and a["status"]=="paid"
                             for a in self.call("state")["finance"]["attempts"]),1)

    def test_finance_post_response_requires_manual_approval(self):
        self.life("settings",settings=dict(social=True,automatic=False))
        self.play("settings",settings=dict(visits=0))
        g=self.play("advance",minutes=1440)
        key=g["pilotInvoice"]
        self.assertEqual(g["pilotStatus"],"draft")
        self.play("advance",minutes=1440)
        letter=next(m for m in self.call("state")["finance"]["messages"] if m["invoice_id"]==key and m["stage"])
        self.assertEqual(letter["status"],"entwurf")
        self.assertFalse(any(t["kind"]=="mail.reaction" for t in self.call("sim.trace")["trace"]))
        self.call("finance.dispatch",message_id=letter["id"])
        self.play("advance",minutes=2880)
        reacts=[r["data"] for r in self.call("sim.trace")["trace"] if r["kind"]=="mail.reaction" and r["data"]["invoice_id"]==key]
        self.assertEqual(len(reacts),1)
        self.assertIn(reacts[0]["action"],("pay","partial","ignore","dispute"))

    def test_expiry_and_different_behaviour_at_second_site(self):
        self.life("settings",settings=dict(automatic=False))
        self.play("settings",settings=dict(visits=0,pilot=False))
        self.life("spawn",kind="intruder")
        self.play("advance",minutes=29)
        self.assertFalse(self.call()["life"]["cases"][0]["detected"])
        self.play("advance",minutes=1)
        self.assertTrue(self.call()["life"]["cases"][0]["detected"])
        self.play("advance",minutes=150)
        info=self.call()["life"]
        self.assertEqual((info["missed"],info["ratings"],info["physical"]),(1,1,0))
        self.assertEqual(self.call(site="Sued")["life"]["ratings"],0)
        self.assertEqual(len(self.call("state")["tasks"]),2)
        self.assertNotIn("example.invalid",json.dumps(self.call("sim.trace")))

    def test_backup_restore_pause_and_reconcile(self):
        self.call("sim.config",config=dict(bridge=True))
        self.play("settings",settings=dict(webhook="lost",visits=0,pilot=False))
        self.act("pay",contract_id=2)
        self.life("spawn",kind="intruder")
        self.play("start")
        archive=self.path.parent.parent/"Sicherungen"/self.call("backup")["name"]
        self.play("pause")
        self.life("inspect")
        self.shutdown()
        with lock_database(self.path.parent),self.assertRaises(AppError):
            install(2,archive,self.root)
        with self.assertRaises(AppError):install(1,archive,self.root)
        bad=archive.with_name("bad.zip")
        with zipfile.ZipFile(archive) as src,zipfile.ZipFile(bad,"w") as out:
            for n in src.namelist():
                out.writestr(n,b"X" if "partner" in n else src.read(n))
        with self.assertRaises(AppError):install(2,bad,self.root)
        previous=install(2,archive,self.root)
        self.assertTrue((previous/self.path.name).is_file())
        self.launch()
        s=self.call()
        self.assertFalse(s["game"]["running"] or s["config"]["bridge"] or s["life"]["cases"][0]["detected"])
        self.assertEqual(self.play("replay")["replay"]["booked"],1)

    def test_unacknowledged_writes_recover_after_kill(self):
        self.life("spawn",kind="intruder")
        before=self.call()["life"]
        with self.s.guard,closing(connect(self.path)) as db:
            tx=lab_store.begin(db)
            simulator.write(db,"sim.game2.Nord",{})
            simulator.write(db,"sim.game2.Nord",{"running":True})
            simulator.write(db,"phantom",1)
            db.execute("DELETE FROM meta WHERE key LIKE 'sim.life.%'")
            db.execute("INSERT INTO audit(action) VALUES('phantom')")
            db.commit()
            self.s.backend.proc.kill()
            self.s.backend.proc.wait(timeout=5)
        self.launch()
        self.assertEqual(before,self.call()["life"])
        with closing(connect(self.path)) as db:
            self.assertFalse(one(db,"SELECT 1 FROM audit WHERE action='phantom'"))
            self.assertFalse(simulator.read(db,"phantom"))
            self.assertFalse(one(db,"SELECT * FROM pending"))
            self.assertTrue(one(db,"SELECT key FROM meta WHERE key LIKE 'sim.life.%'"))

    def test_commit_acknowledgement_lost_after_manager_success(self):
        with injected_failure(lab_store,"recover",OSError):
            with self.assertRaises(OSError):
                self.life("spawn",kind="tailgate",request_id="ack-probe-0001")
        self.launch()
        self.assertEqual(self.call()["life"]["physical"],1)
        self.life("spawn",kind="tailgate",request_id="ack-probe-0001")
        self.assertEqual(len(self.call("state")["tasks"]),2)
        self.assertEqual(self.call()["life"]["physical"],1)

    def test_migration_from_shared_demo_preserves_source(self):
        src=self.root/"spiel-4.sqlite3"
        old=Service(src,True,True)
        key=old.request("","login",dict(login="admin"))["session"]
        old.request(key,"sim.config",dict(_site="Nord",config=dict(bridge=True)))
        old.request(key,"sim.action",dict(_site="Nord",action="visit",params=dict(contract_id=4),request_id="alt-aufnahme-1234"))
        raw=src.read_bytes()
        install(4,src,self.root,legacy=True)
        self.assertEqual(src.read_bytes(),raw)
        with self.assertRaises(AppError):install(4,src,self.root,legacy=True)
        with build(lab_store.slot_path(4,self.root),simulator=True) as new:
            token=new.service.request("","login",dict(login="admin"))["session"]
            s=new.service.request(token,"sim.state",dict(_site="Nord"))
            self.assertFalse(s["config"]["bridge"])
            self.assertEqual(s["inside"][0]["contract_id"],4)
            self.assertEqual(next(x for x in s["people"] if x["id"]==4)["visits"],9)

    def test_missing_partner_never_reseeded_for_used_slot(self):
        self.shutdown()
        partner=lab_store.components(self.path)[2]
        partner.unlink()
        with self.assertRaises(AppError):build(self.path,simulator=True)
        self.assertFalse(partner.exists())
        fresh=lab_store.slot_path(5,self.root)
        lab_store.init(fresh)
        with build(fresh,simulator=True) as http:self.assertTrue(http.service.backend.alive)

    def test_denied_then_physically_inside_without_credit_and_legitimate_return(self):
        for site,cid in (("Nord",2),("Sued",12)):
            denied=self.cmd("sim.action",site=site,action="visit",params=dict(contract_id=cid))["event"]
            self.assertEqual(denied["decision"],"denied")
            before=self.call("state",site=site)
            l=self.life("spawn",kind="refused",site=site)
            self.assertEqual((l["physical"],l["booked"]),(1,0))
            c=l["cases"][0]
            self.life("resolve",id=c["id"],choice="clarify",site=site)
            after=self.call("state",site=site)
            self.assertEqual(before["access"]["events"],after["access"]["events"])
            self.assertEqual(before["finance"]["invoices"],after["finance"]["invoices"])
            self.play("settings",site=site,settings=dict(webhook="duplicate"))
            self.assertEqual(self.cmd("sim.action",site=site,action="pay",params=dict(contract_id=cid))["event"]["status"],"paid")
            visit=self.cmd("sim.action",site=site,action="visit",params=dict(contract_id=cid))
            self.assertTrue(visit["event"]["allowed"])
            self.assertEqual((visit["state"]["life"]["physical"],visit["state"]["life"]["booked"]),(1,1))
            self.assertTrue(any(t["kind"]=="provider" and t["data"].get("duplicate")
                                for t in self.call("sim.trace",site=site)["trace"]))

    def test_delayed_payment_reappears_at_next_midnight(self):
        self.life("settings",settings=dict(automatic=False))
        self.play("settings",settings=dict(webhook="late",pilot=False,visits=0))
        self.play("advance",minutes=1)
        self.assertEqual(self.act("pay",contract_id=2)["status"],"unknown")
        self.play("advance",minutes=898)
        self.assertFalse(next(p for p in self.call()["people"] if p["id"]==2)["paid"])
        self.assertEqual(self.play("advance",minutes=1)["replay"]["booked"],1)
        self.assertTrue(next(p for p in self.call()["people"] if p["id"]==2)["paid"])
