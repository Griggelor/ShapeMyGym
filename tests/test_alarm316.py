"""Tests des unabhängigen lokalen Empfängers. Ausschließlich Wegwerfbestände."""
from contextlib import closing, contextmanager
import http.client
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest

from app import alarm316 as alarm, db, providers_state, remote315, server_backup
from app.alarm316_receiver import Inbox, receiver, HEADER
from app.common import AppError, one, sim_time


@contextmanager
def substitute_delivery(function):
    original=alarm.send
    try:
        alarm.send=function
        yield
    finally:
        alarm.send=original


def ref(item):
    return {k:item[k] for k in ("site","id","revision")}


@contextmanager
def running(root):
    with receiver(root) as httpd:
        worker=threading.Thread(target=httpd.serve_forever,args=(.05,),daemon=True)
        worker.start()
        try:
            yield httpd
        finally:
            httpd.shutdown()
            worker.join()


class TestAlarm(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.path=self.root/"bestand"/"manager.sqlite3"
        self.folder=self.root/"alarm"
        self.folder.mkdir(mode=0o700)
        db.setup(self.path, False, profile="server-local")
        with self.transaction() as cx:
            cx.execute("INSERT INTO users(login,role,site) VALUES('admin','admin','*')")
            self.studio=one(cx,"SELECT value FROM meta WHERE key='profile.instance'")["value"]
        (self.root/"profil.id").write_text(self.studio)
        self.service=self
        self.sender=alarm.Sender(self.root,self,enabled=True)

    @contextmanager
    def transaction(self):
        with closing(db.connect(self.path)) as cx,cx:
            cx.execute("BEGIN IMMEDIATE")
            yield cx

    def request(self, op="report", site="Nord", enabled=True, **details):
        ctx=dict(user="admin",role="admin",site=site,alarm=enabled)
        if op!="board":
            details.setdefault("request_id","request-fall-"+op)
        if op=="report":
            details.setdefault("kind","help")
        with self.transaction() as cx:
            return remote315.handle(cx,ctx,"remote."+op,details)

    def status(self,site="Nord"):
        with self.transaction() as cx:
            return self.sender.status(cx,site)

    def row(self):
        with self.transaction() as cx:
            return json.loads(cx.execute("SELECT value FROM meta WHERE key GLOB 'alarm.1.out.*'").fetchone()[0])

    def packet(self,*items):
        return dict(nonce="a"*32,at=int(time.time()),id=self.studio,notices=list(items))

    def test_inactive_and_transaction_rollback(self):
        self.request(enabled=False)
        self.assertEqual(self.status()["pending"],0)
        disabled=alarm.Sender(self.root,None)
        self.assertTrue(disabled.healthy())
        self.assertFalse(disabled.status(None,"Nord")["enabled"])
        self.assertEqual(disabled.step(),0)
        with self.assertRaises(RuntimeError),self.transaction() as cx:
            remote315.handle(cx,dict(user="admin",role="admin",site="Nord",alarm=True),
                             "remote.report",dict(kind="reader",request_id="aborted-report"))
            raise RuntimeError("Rollback vor Commit")
        self.assertEqual(self.status()["pending"],0)

    def test_queued_without_receiver_and_site_filter(self):
        self.request()
        self.assertTrue(self.request()["repeat"])
        with self.assertRaises(AppError):
            self.sender.step()
        self.assertEqual(self.status()["pending"],1)
        self.assertEqual(self.status("Sued")["pending"],0)
        self.sender.since-=16
        self.assertFalse(self.sender.healthy())
        self.request(site="Sued",kind="equipment")
        with running(self.root) as rx:
            self.assertEqual(self.sender.step(),2)
            self.assertTrue(self.sender.healthy())
            self.assertEqual(self.status()["pending"],0)
            cases=rx.inbox.board()["cases"]
            self.assertEqual({c["site"] for c in cases},{"Nord","Sued"})
            self.assertNotIn("admin",json.dumps(cases))

    def test_lost_reply_and_receiver_restart(self):
        case=self.request()["case"]
        deliver=alarm.send
        def drop(*args):
            deliver(*args)
            raise TimeoutError("Antwort verloren")
        with running(self.root) as first:
            with substitute_delivery(drop),self.assertRaises(TimeoutError):
                self.sender.step()
            self.assertEqual(self.status()["pending"],1)
            first.inbox.ack(ref(case))
            timestamp=first.inbox.board()["cases"][0]["ack"]
            self.assertTrue(timestamp)
        with running(self.root) as new:
            self.assertNotEqual(first.secret,new.secret)
            self.assertEqual(self.sender.step(),1)
            rows=new.inbox.board()["cases"]
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]["ack"],timestamp)
            self.assertEqual(self.request("board")["cases"][0]["state"],"waiting")

    def test_concurrent_update_during_delivery(self):
        case=self.request()["case"]
        def while_sending(root,instance,notices):
            self.assertEqual(len(notices),1)
            self.request("ack",**ref(case))
        with substitute_delivery(while_sending):
            self.assertEqual(self.sender.step(),1)
        self.assertEqual(self.status()["pending"],1)
        self.assertEqual(self.row()["state"],"accepted")

    def test_offline_close_supersedes_stale_alarm(self):
        case=self.request()["case"]
        accepted=self.request("ack",**ref(case))["case"]
        self.request("close",**ref(accepted),outcome="checked")
        self.assertEqual(self.status()["pending"],1)
        with running(self.root) as rx:
            self.sender.step()
            current=rx.inbox.board()["cases"]
            self.assertEqual([x["state"] for x in current],["closed"])
            with self.assertRaises(AppError):
                rx.inbox.ack(ref(current[0]))

    def test_distinct_acks_for_new_revision(self):
        inbox=Inbox(self.root)
        with sim_time("2026-03-29T01:59:55"):
            case=self.request()["case"]
        old=self.row()
        inbox.receive(self.packet(old))
        inbox.ack(ref(case))
        inbox.ack(ref(case))
        with self.transaction() as cx:
            remote315.tick(cx,now_ts=case["due"])
        new=self.row()
        self.assertEqual(new["level"],2)
        inbox.receive(self.packet(new))
        inbox.receive(self.packet(old))
        row=inbox.board()["cases"][0]
        self.assertEqual(row["revision"],new["revision"])
        self.assertIsNone(row["ack"])
        for request in (ref(old),dict(ref(row),site="Sued"),dict(ref(row),revision=True)):
            with self.assertRaises(AppError):
                inbox.ack(request)

    def test_profile_binding_and_atomic_invalid_batch(self):
        inbox=Inbox(self.root)
        self.request()
        item=self.row()
        for bad in [dict(item,phone="keine Daten"),dict(item,id="falsch"),dict(item,site="*"),
                    dict(item,state="send"),dict(item,level=True),dict(item,kind="other")]:
            with self.assertRaises(AppError):
                inbox.receive(self.packet(item,bad))
        for bad in [dict(self.packet(item),id="0"*16),dict(self.packet(item),at=0),
                    dict(self.packet(item),nonce="None")]:
            with self.assertRaises(AppError):
                inbox.receive(bad)
        self.assertEqual(inbox.board()["cases"],[])
        inbox.receive(self.packet(item))
        with self.assertRaises(AppError):
            inbox.receive(self.packet(dict(item,kind="reader")))
        other="a"*16 if self.studio!="a"*16 else "b"*16
        (self.root/"profil.id").write_text(other)
        with self.assertRaises(AppError):
            inbox.receive(dict(self.packet(item),id=other))

    def test_service_outage_escalation_and_clear(self):
        inbox=Inbox(self.root)
        self.assertEqual(inbox.probe(),"offline")
        inbox.sample("offline",100)
        inbox.sample("offline",102)
        self.assertEqual(inbox.board()["cases"],[])
        inbox.sample("offline",104)
        incident=inbox.board()["cases"][0]
        self.assertEqual(incident["level"],0)
        again=Inbox(self.root)
        again.sample("offline",123)
        again.sample("offline",124)
        again.sample("offline",144)
        self.assertEqual(again.board()["cases"][0]["level"],2)
        self.assertEqual(again.board()["cases"][0]["id"],incident["id"])
        again.sample(None,146)
        again.sample(None,150)
        self.assertEqual([r["state"] for r in again.board()["cases"]],["closed"])
        self.assertEqual(again.board()["status"],"ready")

    def test_confirmed_service_issue_stays_visible(self):
        inbox=Inbox(self.root)
        for t in (100,102,104):
            inbox.sample("channel",t)
        notice=inbox.board()["cases"][0]
        inbox.ack(ref(notice))
        inbox.sample("channel",145)
        current=inbox.board()["cases"][0]
        self.assertEqual((current["state"],current["revision"]),("waiting",1))
        self.assertIsNotNone(current["ack"])

    def test_stalled_monitor_cannot_confirm_new_requests(self):
        inbox=Inbox(self.root)
        inbox.sample(None,int(time.time()))
        inbox.pulse-=alarm.LAG+1
        self.assertEqual(inbox.board()["status"],"storage")
        with self.assertRaises(AppError):
            inbox.receive(self.packet())
        inbox.sample(None,int(time.time()))
        inbox.receive(self.packet())
        self.assertEqual(inbox.board()["status"],"ready")

    def test_loopback_and_separate_access(self):
        with running(self.root) as rx:
            def post(uri="/board",data=b"{}",**headers):
                with closing(http.client.HTTPConnection("127.0.0.1",rx.server_port,timeout=2)) as c:
                    c.request("POST",uri,data,{"Content-Type":"application/json",**headers})
                    result=c.getresponse()
                    return result.status,result.read()
            auth={"Origin":"http://"+rx.addr,HEADER:rx.secret}
            self.assertEqual(post(**auth)[0],200)
            for wrong in ({},dict(auth,Origin="null"),dict(auth,Host="example.invalid"),
                          dict(auth,**{HEADER:rx.pipe.hex()})):
                self.assertEqual(post(**wrong)[0],403)
            self.assertEqual(post("/delivery",**auth)[0],403)
            self.assertEqual(post("/delivery")[0],403)
            self.assertEqual(post(data=b'{"i":1,"i":2}',**auth)[0],400)
            self.assertEqual(post(data=b' '*10000,**auth)[0],400)
            self.assertEqual(post("/ack",**auth)[0],400)
            self.assertEqual(post("/remote.ack",**auth)[0],400)
            wrong=dict(alarm.address(self.folder,receiver=True),pipe="0"*64)
            with self.assertRaises(AppError),alarm.channel(wrong):
                self.fail("Fehlender Empfängernachweis")

    def test_missing_storage_and_second_instance(self):
        with receiver(self.root):
            with self.assertRaises(AppError),receiver(self.root):
                self.fail("Zweiter Empfänger")
        (self.folder/"empfang.sqlite3").unlink()
        with self.assertRaises(AppError):
            Inbox(self.root)

    @unittest.skipIf(os.name=="nt","Linux-Dateirechte")
    def test_insecure_runtime_file_and_link(self):
        key=self.folder/alarm.LIVE
        key.write_text('{"port":1234}')
        key.chmod(0o644)
        with self.assertRaises(AppError):
            alarm.address(self.folder)
        key.unlink()
        key.symlink_to(self.root/"profil.id")
        with self.assertRaises(AppError):
            alarm.address(self.folder)

    @unittest.skipUnless(server_backup.available(),"Verschlüsselungsbibliothek fehlt")
    def test_restore_never_resends_old_case(self):
        self.request()
        self.assertEqual(self.status()["pending"],1)
        providers_state.open_journal(self.path.with_name("partner.sqlite3")).close()
        key,archive,target=self.root/"key",self.root/"local.studioarchiv",self.root/"restored"
        server_backup.create_key(key)
        server_backup.create_backup(self.path.parent,archive,key)
        server_backup.restore_backup(archive,target,key)
        self.path=target/self.path.name
        self.assertEqual(self.status()["pending"],0)
        self.assertTrue(self.request()["repeat"])
        with self.transaction() as cx:
            remote315.tick(cx,now_ts=int(time.time())+600)
        self.assertEqual(self.request("board")["cases"][0]["level"],2)
        self.assertEqual(self.status()["pending"],0)
        self.request(request_id="fresh-report-316")
        self.assertEqual(self.status()["pending"],1)
