"""App-Dialoge mit ausschließlich synthetischen Testkonten und Wegwerfbestand."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
import unittest

from app import db
from app.common import sim_time, AppError
from tests import test_member38


class Dialog(unittest.TestCase):
    def setUp(self):
        m=self.m=test_member38.Members()
        self.addCleanup(m.doCleanups)
        m.setUp()
        self.ops,self.app,self.f=m.ops,m.app,m.f
        self.id=m.send()["id"]
        self.target=m.triage(self.id)
        self.task=self.target["task_id"]
        m.reviewed(self.target)
        m.post(self.target,request_id="dialog-freigabe-1")
        self.n=0

    def send(self,action,**kw):
        self.n+=1
        args=dict(id=self.id,request_id=f"dialog-auftrag-{self.n}",revision=1)
        if action=="followup":
            args["body"]="Nur beim Start <Test>."
        return self.app(action,**dict(args,**kw))

    def view(self):
        return self.app("inbox",id=self.id)["items"][0]

    def first_round(self):
        self.send("read")
        return self.send("followup",request_id="dialog-dieser-auftrag")

    def test_only_explicit_opening_changes_receipt(self):
        for x in (self.app()["mailbox"]["items"][0],self.app("inbox")["items"][0],self.view()):
            self.assertTrue(x["unread"])
            self.assertEqual(x["revision"],1)
        self.assertNotIn("opened",self.ops()["mail"][0]["published"])
        self.assertRaises(AppError,self.send,"followup")
        with sim_time("2027-10-31T02:16",fold=1):
            first=self.send("read",request_id="dialog-geoeffnet")
        self.assertEqual(self.send("read",request_id="dialog-geoeffnet"),dict(first,duplicate=True))
        self.assertTrue(self.send("read")["alreadyRead"])
        released=self.ops()["mail"][0]["published"]
        self.assertEqual((released["opened"],released["openedFold"]),("2027-10-31T02:16",1))
        self.assertFalse(self.view()["unread"])

    def test_new_draft_review_and_release_required_after_each_followup(self):
        self.first_round()
        mail=self.ops()["mail"][0]
        self.assertEqual((mail["state"],mail["draft"],mail["draftBase"]),("assigned",None,2))
        self.assertNotIn("published",mail)
        self.assertTrue(self.view()["waiting"])
        self.assertFalse(self.view()["unread"])
        self.assertEqual(self.view()["reply"],self.view()["history"][0]["reply"])
        self.assertRaises(AppError,self.m.post,self.target)
        self.assertTrue(self.m.post(self.target,request_id="dialog-freigabe-1")["duplicate"])
        self.assertRaises(AppError,self.ops,"draft",**self.target,revision=2,reviewed=True)
        self.assertRaises(AppError,self.ops,"draft",**self.target,revision=0,body="Alte Ansicht")
        self.ops("draft",**self.target,revision=2,body="Vertraulicher Vorabtext")
        self.assertRaises(AppError,self.m.post,self.target,revision=3)
        self.ops("draft",**self.target,revision=3,body="Vielen Dank.")
        self.ops("draft",**self.target,revision=4,reviewed=True)
        self.assertNotIn("Vielen Dank.",json.dumps(self.view()))
        self.m.post(self.target,revision=5)
        self.assertTrue(self.view()["unread"])
        self.assertFalse(self.view()["waiting"])
        self.assertEqual(self.view()["revision"],2)
        self.assertEqual(self.view()["reply"]["body"],"Vielen Dank.")
        self.assertRaises(AppError,self.send,"read",revision=1)
        self.send("read",revision=2)
        self.assertRaises(AppError,self.send,"followup",revision=1)
        self.send("followup",revision=2,body="Danke zurück.")
        self.assertEqual([x["body"] for x in self.view()["history"]],["Nur beim Start <Test>.","Danke zurück."])
        self.assertEqual(self.ops()["mailTotal"],1)
        self.assertNotIn("history",self.app("inbox")["items"][0])
        for private in ("Vertraulicher Vorabtext","actor","reviewed","task_id","member_id","opened","Interne Zuordnung"):
            self.assertNotIn(private,json.dumps(self.view()))

    def test_staff_close_requires_current_followup_count(self):
        self.first_round()
        for bad in ({},dict(followups=0),dict(followups=True),dict(followups=2)):
            self.assertRaises(AppError,self.ops,"close",id=self.id,note="Erledigt",**bad)
        self.ops("close",id=self.id,note="Vertrauliches Detail",followups=1)
        self.assertEqual(self.view()["state"],"closed")
        self.assertNotIn("Vertrauliches Detail",json.dumps(self.view()))
        self.assertRaises(AppError,self.ops,"draft",**self.target,revision=2,body="Zu spät")
        self.assertRaises(AppError,self.send,"followup")

    def test_closed_replies_can_be_opened_without_reopening_task(self):
        self.ops("close",id=self.id,note="Abschluss vor erster Öffnung")
        self.send("read")
        self.assertFalse(self.view()["unread"])
        self.assertRaises(AppError,self.send,"followup")
        self.assertEqual(self.f.scalar(f"SELECT status FROM tasks WHERE id={self.task}"),"Erledigt")

    def test_existing_task_reactivates_without_new_owner_or_new_mail(self):
        self.m.call("studio.task_claim",user="service",id=self.task)
        self.m.call("studio.task_toggle",user="service",id=self.task)
        before=self.f.scalar("SELECT COUNT(*) FROM tasks")
        self.first_round()
        self.assertEqual(self.f.scalar("SELECT COUNT(*) FROM tasks"),before)
        self.assertEqual(self.f.scalar(f"SELECT status FROM tasks WHERE id={self.task}"),"Offen")
        self.assertEqual(self.f.scalar(f"SELECT owner FROM tasks WHERE id={self.task}"),"service")
        self.assertEqual(self.ops()["kpi"]["openMail"],1)
        self.assertEqual(self.ops()["kpi"]["mails"],1)

    def test_no_access_by_matching_email_other_member_staff_or_site(self):
        ext=self.f.item()["id"]
        self.m.triage(ext)
        self.assertEqual(next(m for m in self.ops()["mail"] if m["id"]==self.id)["matches"],[])
        for bad in (dict(id=ext),dict(user="gast"),dict(user="admin"),dict(user="service"),
                    dict(user="technik"),dict(user="finanzen"),dict(location="Sued"),
                    dict(user="team2",location="Sued"),dict(member_id=1),dict(sender="test1@example.invalid")):
            with self.subTest(bad=bad):
                self.assertRaises(AppError,self.app,"inbox",**dict(dict(id=self.id),**bad))
                self.assertRaises(AppError,self.send,"read",**bad)
                self.assertRaises(AppError,self.send,"followup",**bad)
        self.assertTrue(self.view()["unread"])

    def test_disallow_invalid_extras_and_incorrect_turn(self):
        for bad in (dict(id=False),dict(request_id=""),dict(request_id=1),dict(revision=True),dict(revision="1"),
                    dict(revision=0),dict(revision=1.0),dict(version=True),dict(send=True),dict(body="X")):
            self.assertRaises(AppError,self.send,"read",**bad)
        self.assertRaises(AppError,self.app,"inbox",id=self.id,before=3)
        self.send("read")
        for bad in (dict(body=""),dict(body=" \t"),dict(body="x"*2001),dict(body="x\0x"),dict(body=False),
                    dict(revision=False),dict(confirmed=True),dict(send=True),dict(task_id=self.task)):
            self.assertRaises(AppError,self.send,"followup",**bad)
        self.assertEqual(self.view()["history"],[])

    def test_stale_link_rejects_followup_without_side_effects(self):
        self.send("read")
        with closing(db.connect(self.f.path)) as conn:
            conn.execute("UPDATE tasks SET member_id=5 WHERE site='Nord' AND id=?",(self.task,))
            conn.commit()
        self.assertRaises(AppError,self.send,"followup")
        self.assertEqual(self.view()["history"],[])

    def test_owner_change_revokes_access_to_replies_and_conversation(self):
        self.m.call("studio.task_claim",user="admin",id=self.task)
        self.assertNotIn("published",self.ops(user="service")["mail"][0])
        self.first_round()
        self.assertNotIn("history",self.ops(user="service")["mail"][0])
        self.assertIn("history",self.ops(user="admin")["mail"][0])
        self.assertRaises(AppError,self.ops,"draft",**self.target,revision=2,body="Änderung",user="service")
        self.assertRaises(AppError,self.ops,"close",id=self.id,note="Zu früh",followups=1,user="service")
        self.assertEqual(len(self.view()["history"]),1)

    def test_restart_same_receipt_different_payload_no_text_in_audit_or_task(self):
        before=self.f.scalar("SELECT COUNT(*) FROM fin_mail")
        sent=self.first_round()
        self.f.login()
        self.assertEqual(self.send("followup",request_id="dialog-dieser-auftrag"),dict(sent,duplicate=True))
        self.assertRaises(AppError,self.send,"followup",request_id="dialog-dieser-auftrag",body="Anderer Text")
        self.assertEqual(len(self.view()["history"]),1)
        self.assertEqual(self.f.scalar("SELECT COUNT(*) FROM fin_mail"),before)
        self.assertEqual(self.f.scalar("SELECT COUNT(*) FROM audit WHERE detail LIKE '%Nur beim Start%'"),0)
        self.assertEqual(self.f.scalar("SELECT COUNT(*) FROM tasks WHERE title LIKE '%Nur beim Start%'"),0)
        self.assertNotIn("Nur beim Start",json.dumps(self.ops(includeMail=False)))
        self.assertNotIn("Nur beim Start",json.dumps(self.ops(user="technik")))

    def test_parallel_followups_accepted_exactly_once(self):
        self.send("read")
        def attempt(i):
            try:
                return self.app("followup",id=self.id,revision=1,request_id=f"dialog-race-{i}",body=f"Runde {i}")
            except AppError:
                return None
        with ThreadPoolExecutor(max_workers=4) as threads:
            self.assertEqual(len(list(filter(None,threads.map(attempt,range(4))))),1)
        self.assertEqual(len(self.view()["history"]),1)
        self.assertEqual(self.f.scalar("SELECT COUNT(*) FROM audit WHERE action='member.followup'"),1)

    def test_other_site_has_an_independent_dialog(self):
        team2=self.f.app.request("","register",dict(
            site="Sued",login="neu-team2-39",name="Ari Beispiel",email="ari39@example.invalid",
            password="Nur lokal fuer Tests 39",birth="1990-10-12",consent="yes"))
        self.f.users["neu-team2-39"]=team2["session"]
        side=dict(location="Sued",user="neu-team2-39")
        team=dict(site="Sued",user="team2")
        mid=self.m.send(**side)["id"]
        item=self.ops(**team)["mail"][0]
        target=self.m.triage(mid,member_id=item["appMember"],**team)
        self.ops("draft",**target,body="Frage in Sued",revision=0,**team)
        self.ops("draft",**target,reviewed=True,revision=1,**team)
        self.m.post(target,**team)
        self.assertRaises(AppError,self.send,"read",id=mid)
        self.send("read",id=mid,**side)
        self.send("followup",id=mid,body="Antwort in Sued",**side)
        self.assertTrue(self.view()["unread"])
        self.assertNotIn("Sued",json.dumps(self.ops()["mail"]))
        self.assertEqual(self.ops(**team)["mail"][0]["history"][0]["body"],"Antwort in Sued")
