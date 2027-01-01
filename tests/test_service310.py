"""Abgrenzung von Serviceanliegen, Gerätesperre und Reparatur in Wegwerfbeständen."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import hashlib
import json
import unittest

from app import db, operations, server
from app.common import sim_time, AppError
from tests import test_member38
import restore


class Service(unittest.TestCase):
    def setUp(self):
        m=self.m=test_member38.Members()
        self.addCleanup(m.doCleanups)
        m.setUp()
        self.f,self.call,self.app=m.f,m.ops,m.app
        self.f.device("ok")
        self.target=m.triage(m.send()["id"])

    def report(self,**other):
        payload=dict(self.target,code="run1",action="report",status="broken",deviceRevision=1,
                     confirmed=True,followups=0,note="Vertraulicher Bezug")
        return self.call("serviceLink",**dict(payload,**other))

    def view(self,**kw):
        return next(x for x in self.call(**kw)["mail"] if x["id"]==self.target["id"])

    def case(self,**kw):
        return self.view(**kw)["service"]

    def device(self):
        return self.call()["devices"][0]

    def assign(self,**kw):
        x=self.device()
        payload=dict(code=x["code"],step="assign",task_id=x["task_id"],deviceRevision=x["revision"],
                     assetRevision=0,contractor="Werkstatt intern",due="2026-12-29",note="Technik intern")
        return self.call("repair",**dict(payload,**kw))

    def step(self,order,step,**kw):
        return self.call("repair",code="run1",step=step,id=order["id"],revision=order["revision"],
                         deviceRevision=self.device()["revision"],note="Auftragsnotiz",**kw)

    def test_existing_hold_never_auto_linked(self):
        self.f.device()
        x=self.device()
        self.assertNotIn("service",self.view())
        self.assertRaises(AppError,self.report,deviceRevision=x["revision"])
        args=dict(self.target,action="attach",code="run1",confirmed=True,note="Geprüft",followups=0,
                  deviceRevision=x["revision"],hold=x["task_id"])
        self.assertRaises(AppError,self.call,"serviceLink",**dict(args,hold=self.target["task_id"]))
        self.call("serviceLink",**args)
        self.assertEqual(self.case()["phase"],"blocked")
        self.assertEqual(self.device(),x)
        self.assertRaises(AppError,self.call,"serviceLink",**dict(args,serviceVersion=self.case()["version"]))

    def test_member_app_linked_hold_and_repair_never_leak(self):
        self.report()
        x=self.device()
        self.assertNotEqual(x["task_id"],self.target["task_id"])
        self.assertEqual(self.case()["hold"],x["task_id"])
        order=self.assign()
        report=self.step(order,"report",proof="Beleg-4711")
        self.assertEqual(self.case()["repairId"],order["id"])
        self.assertEqual(self.case(user="service")["phase"],"reported")
        self.assertNotIn("repairId",self.case(user="service"))
        for text in ("Werkstatt intern","Beleg-4711","Auftragsnotiz","Technik intern"):
            self.assertNotIn(text,json.dumps(self.call(user="service")))
        self.assertNotIn("Vertraulicher Bezug",json.dumps(self.call(user="technik")))
        self.assertNotIn("Ruckelt",json.dumps(self.call(user="technik")))
        self.assertNotIn("Vertraulicher Bezug",json.dumps(self.f.app.request(self.f.users["admin"],"state",{"_site":"Nord"})["tasks"]))
        self.step(report,"accept",inspected=True)
        self.assertEqual(self.case()["phase"],"accepted")
        self.assertFalse(self.case()["current"])
        self.assertEqual(self.view()["state"],"assigned")
        inbox=self.app("inbox",id=self.target["id"])["items"][0]
        self.assertNotIn("service",inbox)
        self.assertNotIn("repairId",inbox)
        self.assertFalse(inbox.get("reply"))

    def test_rework_release_and_new_hold_are_distinct(self):
        self.report()
        order=self.assign()
        self.step(order,"report",proof="Beleg-4711")
        self.f.device()
        self.assertEqual(self.case()["phase"],"rework")
        self.f.device("ok")
        x=self.device()
        self.assertEqual(self.case()["phase"],"rework")
        self.step(x["repair"],"cancel",confirmed=True)
        self.assertEqual(self.case()["phase"],"cancelled")
        self.call("release",code=x["code"],revision=x["revision"],note="Geprüft",inspected=True)
        self.assertEqual(self.case()["phase"],"released")
        self.f.device()
        second=self.assign()
        c=self.case()
        self.assertEqual(c["phase"],"released")
        self.assertTrue(c["anotherHold"])
        self.assertNotEqual(c.get("repairId"),second["id"])
        self.assertNotEqual(c["hold"],self.device()["task_id"])

    def test_correction_is_versioned_and_never_releases_device(self):
        self.report()
        self.f.device("ok",code="run2",name="Laufband 2")
        c=self.case()
        args=dict(self.target,action="detach",code="run1",deviceRevision=2,confirmed=True,followups=0,
                  note="Zweite Station",hold=c["hold"],serviceVersion=c["version"])
        self.call("serviceLink",**args)
        self.assertRaises(AppError,self.call,"serviceLink",**args)
        self.assertEqual(self.case()["phase"],"detached")
        self.assertRaises(AppError,self.report,code="run2")
        self.report(code="run2",serviceVersion=self.case()["version"])
        self.assertEqual(self.case()["code"],"run2")
        self.assertEqual(self.call()["kpi"]["blocked"],2)
        self.assertEqual([x["action"] for x in self.case()["history"]],["report","detach","report"])

    def test_stale_review_and_stale_close_are_rejected(self):
        self.m.reviewed(self.target)
        self.report()
        self.assertTrue(self.view()["needsReview"])
        self.assertRaises(AppError,self.m.post,self.target)
        old=self.case()["version"]
        self.call("draft",**self.target,revision=2,reviewed=True,serviceVersion=old)
        self.assertFalse(self.view()["needsReview"])
        self.assign()
        self.assertRaises(AppError,self.call,"draft",**self.target,revision=3,reviewed=True,serviceVersion=old)
        self.assertRaises(AppError,self.m.post,self.target,revision=3)
        self.assertRaises(AppError,self.call,"close",id=self.target["id"],note="Geprüft",serviceVersion=old)
        new=self.case()["version"]
        self.call("draft",**self.target,revision=3,reviewed=True,serviceVersion=new)
        self.m.post(self.target,revision=4)
        self.assertEqual(self.app("inbox")["items"][0]["reply"]["body"],"Die Technik prüft das Laufband.")
        self.call("close",id=self.target["id"],note="Rückmeldung erfolgt",serviceVersion=new)
        self.assertEqual(self.view()["state"],"closed")
        self.assertTrue(self.device()["repair"])

    def test_member_followup_and_actor_are_rechecked(self):
        self.m.reviewed(self.target)
        self.m.post(self.target)
        self.app("read",id=self.target["id"],revision=1,request_id="read-310-1")
        self.app("followup",id=self.target["id"],revision=1,request_id="followup-310",body="Beim Start")
        self.assertRaises(AppError,self.report)
        self.report(user="service",followups=1,request_id="meldung-310")
        with closing(db.connect(self.f.path)) as conn, conn:
            conn.execute("UPDATE tasks SET owner='andere' WHERE id=?",(self.target["task_id"],))
        self.assertRaises(AppError,self.report,user="service",followups=1,request_id="meldung-310")
        self.assertNotIn("service",self.view(user="service"))
        self.assertTrue(self.case(user="admin"))

    def test_category_site_role_and_payload_validation(self):
        for role in ("mitglied","finanzen","technik"):
            self.assertRaises(AppError,self.report,user=role)
        self.assertRaises(AppError,self.report,user="team2",site="Sued")
        for extra in [dict(status="ok"),dict(note=" "),dict(confirmed=1),dict(action="unknown"),dict(hold=1),
                      dict(deviceRevision=True),dict(code="run2"),dict(followups=False),dict(request_id="xx")]:
            self.assertRaises(AppError,self.report,**extra)
        self.assertEqual(self.device()["status"],"ok")
        target=self.m.triage(self.m.send(topic="other")["id"],category="other")
        self.assertRaises(AppError,self.report,**target)

    def test_transaction_rollback_on_link_error(self):
        original=operations._save
        def fail(db,site,family,key,value):
            if family=="serviceLog":
                raise AppError("Fehler nach der Meldung")
            return original(db,site,family,key,value)
        try:
            operations._save=fail
            self.assertRaises(AppError,self.report,request_id="auftrag-retry")
        finally:
            operations._save=original
        self.assertNotIn("service",self.view())
        self.assertEqual(self.device()["status"],"ok")
        self.assertEqual(self.device()["revision"],1)
        self.assertFalse(self.report(request_id="auftrag-retry")["duplicate"])

    def test_parallel_updates_and_duplicate_receipts(self):
        def attempt(n):
            with sim_time("2026-12-27T09:00"):
                try:
                    return self.report(request_id="meldung-parallel-"+str(n))
                except AppError:
                    return None
        with ThreadPoolExecutor(2) as pool:
            result=list(pool.map(attempt,range(2)))
        self.assertEqual(len([r for r in result if r]),1)
        win=next(i for i,r in enumerate(result) if r)
        self.assertEqual(attempt(win),dict(result[win],duplicate=True))
        self.assertEqual(self.device()["revision"],2)
        self.assertEqual(len(self.case()["history"]),1)
        self.assertRaises(AppError,self.report,user="service",request_id="meldung-parallel-"+str(win))

    def test_restart_and_recovered_reference(self):
        self.report(request_id="meldung-restart")
        order=self.assign()
        before=self.case()
        backup=self.f.path.parent/"Sicherungen"/server.backup(self.f.path)
        self.f.login()
        self.assertEqual(before,self.case())
        self.assertTrue(self.report(request_id="meldung-restart")["duplicate"])
        self.step(order,"cancel",confirmed=True)
        self.assertEqual(self.case()["phase"],"cancelled")
        restore.restore_backup(self.f.path,backup)
        with self.assertRaisesRegex(AppError,"Postfachabgleich"):
            self.f.login()
        plan=restore.review_plan(self.f.path)
        self.assertEqual(plan["studios"]["Sued"],{})
        self.assertEqual(list(plan["studios"]["Nord"]),[str(self.target["id"])])
        item=plan["studios"]["Nord"][str(self.target["id"])]
        self.assertEqual(item["mitglied"],1)
        plan["bestaetigt"]=True
        def approve(action):
            item["entscheidung"]=action
            raw=json.dumps(plan).encode()
            restore.reconcile(self.f.path,raw,hashlib.sha256(raw).hexdigest())
        # Der bestehende Reparaturauftrag muss mit dem Hinweis verbunden bleiben.
        with self.assertRaisesRegex(AppError,"Einzelhinweise"):
            approve("entfernen")
        with self.assertRaisesRegex(AppError,"Postfachabgleich"):
            self.f.login()
        approve("behalten")
        self.f.login()
        self.assertEqual(before,self.case())

    def test_connected_lab_transfers_new_hold(self):
        from tests import test_lab3
        lab=test_lab3.Laboratory()
        self.addCleanup(lab.doCleanups)
        lab.setUp()
        event=lab.call()["events36"]
        lab.life("event_settings",settings=dict(event["settings"],telemetry=True),
                 revision=event["revision"],cancelArrivals=False)
        def station():
            return next(s for s in lab.call()["training"]["stations"] if s["id"]=="bike")
        who=lab.login("mitglied")
        message=lab.cmd("member.message",version=1,token=who,topic="device",subject="Rad",body="Riemen")
        target=lab.cmd("ops.triage",id=message["id"],category="device",member_id=1,
                       confirmed=True,code="bike")
        device=next(d for d in lab.call("ops.view")["devices"] if d["code"]=="bike")
        self.assertFalse(station()["hold"])
        lab.cmd("ops.serviceLink",id=message["id"],task_id=target["task_id"],code="bike",
                action="report",status="broken",deviceRevision=device["revision"],confirmed=True,
                note="Bezug geprüft",followups=0)
        self.assertEqual(station()["hold"],"broken")
        self.assertNotIn("service",lab.call("member.home",token=who,version=1)["mailbox"]["items"][0])
