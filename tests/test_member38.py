"""Mitglieder-API v1 und Freigabeweg in einer isolierten Verwaltung."""
from concurrent.futures import ThreadPoolExecutor
import json
import unittest

from app.common import sim_time, AppError
from tests import test_operations36


class Members(unittest.TestCase):
    def setUp(self):
        f = self.f = test_operations36.Operations()
        self.addCleanup(f.doCleanups)
        f.setUp()
        self.login_extra()
        self.ops = f.call
        self.seq = 0

    def login_extra(self):
        for login in ("gast","wellpass"):
            self.f.users[login] = self.f.app.request("","login",dict(login=login))["session"]

    def call(self,op,user="mitglied",location="Nord",**d):
        return self.f.app.request(self.f.users[user],op,dict(d,_site=location))

    def app(self,action="home",**d):
        d.setdefault("version",1)
        if action in ("message","booking") and "request_id" not in d:
            self.seq += 1
            d["request_id"] = f"mitglied-app-38-{self.seq}"
        return self.call("member."+action,**d)

    def send(self,**other):
        return self.app("message",**dict(dict(topic="device",subject="Laufband 1",body="Ruckelt beim Start"),**other))

    def triage(self,mid,**other):
        args = dict(id=mid,category="device",member_id=1,confirmed=True,note="Interne Zuordnung",user="service")
        receipt = self.ops("triage",**dict(args,**other))
        return dict(id=mid,task_id=receipt["task_id"])

    def reviewed(self,target):
        self.ops("draft",**target,body="Die Technik prüft das Laufband.",revision=0)
        self.ops("draft",**target,reviewed=True,revision=1)

    def post(self,target,**other):
        args = dict(target,revision=2,confirmed=True,user="service")
        return self.ops("postReply",**dict(args,**other))

    def course(self):
        self.call("studio.course",user="admin",title="Feierabend",coach="Team Nord",
                  starts="2026-12-28T15:00",kind="Kurs",capacity=1)
        return next(x for x in self.app()["courses"] if x["title"]=="Feierabend")

    def book(self,course,intent="book",**other):
        args = dict(id=course["id"],revision=course["revision"],intent=intent)
        return self.app("booking",**dict(args,**other))

    def test_staff_cannot_impersonate_member_and_member_cannot_switch_site(self):
        for who in ("admin","service","technik","finanzen","team2"):
            site = "Sued" if who=="team2" else "Nord"
            for action in ("home","inbox","booking","message"):
                with self.subTest(user=who,action=action),self.assertRaises(AppError) as err:
                    self.app(action,user=who,location=site)
                self.assertEqual(err.exception.status,403)
        for action in ("home","inbox","message","booking"):
            self.assertRaises(AppError,self.app,action,location="Sued")
        self.assertRaises(AppError,self.app,member_id=5)
        self.assertRaises(AppError,self.app,"inbox",member_id=1)
        self.assertRaises(AppError,self.call,"member.home")
        for version in (0,2,True,1.0,"1",None):
            self.assertRaises(AppError,self.app,version=version)
        self.assertRaises(AppError,self.app,"unknown")

    def test_home_projection_contains_only_personal_visible_fields(self):
        self.call("studio.plan",user="admin",member_id=1,body="Alter Plan")
        self.call("studio.plan",user="admin",member_id=1,body="Neuer Plan")
        self.call("studio.plan",user="admin",member_id=5,body="Plan einer anderen Person")
        self.call("studio.note",user="admin",member_id=1,body="Interne Notiz")
        page = self.app()
        self.assertEqual(set(page),{"version","site","at","firstName","passes","visits","plan","courses","mailbox"})
        self.assertEqual((page["version"],page["site"],page["firstName"]),(1,"Nord","Mara"))
        self.assertEqual(page["plan"]["body"],"Neuer Plan")
        self.assertEqual(set(page["plan"]),{"body","created"})
        self.assertEqual({x["id"] for x in page["passes"]},{1,7})
        for item in page["passes"]:
            self.assertEqual(set(item),{"id","title","network","start","end","visits","hours","reason"})
        for item in page["visits"]:
            self.assertEqual(set(item),{"visits","day"})
        for item in page["courses"]:
            self.assertEqual(set(item),{"id","title","starts","coach","capacity","booked",
                                        "revision","position","waiting"})
        raw = json.dumps(page,ensure_ascii=False)
        for hidden in ("test1@example.invalid","test5@example.invalid","Neumann","Alter Plan","Interne Notiz",
                       "Plan einer anderen Person","member_id","contract_id","invoice_id","actor","token"):
            self.assertNotIn(hidden,raw)
        self.assertEqual(self.app(user="gast")["plan"]["body"],"Plan einer anderen Person")
        self.assertEqual(self.app(user="wellpass")["passes"][0]["network"],"wellpass")

    def test_invalid_requests_have_no_effect(self):
        for args in (dict(topic="invalid"),dict(topic=[]),dict(subject=""),dict(subject="A\nB"),
                     dict(body=" "),dict(body="A"*2001),dict(body="a\0b"),dict(member_id=5),
                     dict(sender="test5@example.invalid"),dict(request_id="kurz"),dict(version=False)):
            with self.subTest(args=list(args)),self.assertRaises(AppError):
                self.send(**args)
        self.assertEqual(self.ops()["mailTotal"],0)
        self.assertEqual(self.app("inbox"),dict(items=[],next=None))
        for bad in (-1,0,False,"12"):
            self.assertRaises(AppError,self.app,"inbox",before=bad)

    def test_new_account_at_second_site_gets_its_own_courses_and_mailbox(self):
        registration = self.f.app.request("","register",dict(
            site="Sued",login="test-team2-38",name="Ari Beispiel",email="ari38@example.invalid",
            password="Nur lokal fuer Tests 38",birth="1990-10-12",consent="yes"))
        self.f.users["test-team2-38"] = registration["session"]
        second = dict(user="test-team2-38",location="Sued")
        page = self.app(**second)
        self.assertEqual((page["firstName"],page["site"],page["passes"]),("Ari","Sued",[]))
        self.assertRaises(AppError,self.app,user="test-team2-38")
        self.assertRaises(AppError,self.book,self.app()["courses"][0],**second)
        self.book(page["courses"][0],**second)
        self.send(**second)
        self.assertEqual(self.app(**second)["courses"][0]["position"],1)
        self.assertEqual(self.app()["courses"][0]["booked"],0)
        self.assertEqual(self.ops(site="Sued",user="team2")["mailTotal"],1)
        self.assertFalse(self.ops()["mail"])
        self.assertFalse(self.app()["mailbox"]["items"])

    def test_request_identity_replay_after_restart_and_same_id_other_member(self):
        rid = "mitglied-38-wiederholung"
        original = self.send(request_id=rid)
        guest = self.send(request_id=rid,user="gast")
        self.assertNotEqual(guest["id"],original["id"])
        self.assertEqual(self.ops()["mailTotal"],2)
        self.f.login()
        self.login_extra()
        self.assertEqual(self.send(request_id=rid),dict(original,duplicate=True))
        self.assertRaises(AppError,self.send,request_id=rid,body="Geändert")
        self.assertRaises(AppError,self.book,self.app()["courses"][0],request_id=rid)
        for user,mid in (("mitglied",original["id"]),("gast",guest["id"])):
            item, = self.app("inbox",user=user)["items"]
            self.assertEqual(item["id"],mid)
        self.assertEqual(self.ops()["mailTotal"],2)

    def test_only_app_messages_in_mailbox_even_with_same_email_and_membership(self):
        original = self.send()
        external = self.f.item(subject="Laufband 1",body="Ruckelt beim Start")
        self.assertNotEqual(original["id"],external["id"])
        target = self.triage(external["id"])
        self.reviewed(target)
        self.assertRaises(AppError,self.post,target)
        self.assertNotIn("published",self.ops()["mail"][0])
        item, = self.app()["mailbox"]["items"]
        self.assertEqual(item["id"],original["id"])
        self.assertEqual(item["body"],"Ruckelt beim Start")
        self.assertEqual(set(item),{"id","subject","received","state","body"})
        self.assertEqual(self.app("inbox",user="gast")["items"],[])
        self.assertFalse(self.ops(site="Sued")["mail"])

    def test_app_message_bound_to_sender_in_management(self):
        mid = self.send()["id"]
        mail, = self.ops()["mail"]
        self.assertEqual((mail["appMember"],mail["member_id"],mail["sender"]),(1,1,"test1@example.invalid"))
        for changes in (dict(member_id=5),dict(member_id=None),dict(member_id=True),dict(confirmed=False),
                        dict(member_id=11),dict(site="Sued",user="admin")):
            with self.subTest(changes=changes),self.assertRaises(AppError):
                self.triage(mid,**changes)
        self.assertEqual(self.app("inbox")["items"][0]["state"],"new")
        target = self.triage(mid)
        self.assertEqual(self.f.scalar(f"SELECT member_id FROM tasks WHERE id={target['task_id']}"),1)
        self.assertEqual(self.app("inbox")["items"][0]["state"],"assigned")
        self.assertNotIn("Interne Zuordnung",json.dumps(self.app()))

    def test_internal_versions_never_reach_member_and_only_confirmed_current_reply_is_published(self):
        before = self.f.scalar("SELECT COUNT(*) FROM fin_mail")
        target = self.triage(self.send()["id"])
        self.assertRaises(AppError,self.post,target)
        self.ops("draft",**target,body="Interner Vorabtext",revision=0)
        self.assertRaises(AppError,self.post,target,revision=1)
        self.ops("draft",**target,reviewed=True,revision=1)
        self.assertNotIn("Interner Vorabtext",json.dumps(self.app()))
        for bad in (dict(revision=1),dict(confirmed=False),dict(confirmed=1),dict(task_id=target["task_id"]+1),
                    dict(body="Ersatztext"),dict(recipient="test5@example.invalid"),dict(send=True)):
            with self.subTest(bad=bad),self.assertRaises(AppError):
                self.post(target,**bad)
        self.ops("draft",**target,body="Freigegebener Text",revision=2)
        self.assertRaises(AppError,self.post,target,revision=2)
        self.assertRaises(AppError,self.post,target,revision=3)
        self.ops("draft",**target,reviewed=True,revision=3)
        self.assertRaises(AppError,self.post,target,revision=2)
        self.assertNotIn("reply",self.app("inbox")["items"][0])
        receipt = self.post(target,revision=4,request_id="publikation-38-eindeutig")
        self.assertEqual(receipt["revision"],4)
        self.assertRaises(AppError,self.post,target,revision=4)
        self.assertRaises(AppError,self.ops,"draft",**target,body="Nachtrag",revision=4)
        self.ops("close",id=target["id"],note="Interner Schlusssatz")
        self.assertEqual(self.post(target,revision=4,request_id="publikation-38-eindeutig"),
                         dict(receipt,duplicate=True))
        response, = self.app("inbox")["items"]
        self.assertEqual(response["state"],"closed")
        self.assertEqual(set(response["reply"]),{"at","body"})
        self.assertEqual(response["reply"]["body"],"Freigegebener Text")
        self.assertEqual(self.app("inbox"),self.app()["mailbox"])
        self.assertFalse(self.app("inbox",user="gast")["items"])
        for text in ("Interner Vorabtext","Interner Schlusssatz","Interne Zuordnung","reviewed","actor","task_id"):
            self.assertNotIn(text,json.dumps(response))
        self.assertEqual(self.f.scalar("SELECT COUNT(*) FROM fin_mail"),before)
        self.assertEqual(self.f.scalar("SELECT COUNT(*) FROM audit WHERE detail LIKE '%Freigegebener Text%'"),0)

    def test_authorization_and_task_reassignment_before_publish(self):
        target = self.triage(self.send()["id"])
        self.reviewed(target)
        for user in ("mitglied","gast","finanzen","technik","team2"):
            with self.subTest(user=user),self.assertRaises(AppError):
                self.post(target,user=user)
        self.call("studio.task_claim",user="admin",id=target["task_id"])
        self.assertRaises(AppError,self.post,target)
        self.assertNotIn("reply",self.app("inbox")["items"][0])
        self.call("studio.task_claim",user="admin",id=target["task_id"])
        self.call("studio.task_claim",user="service",id=target["task_id"])
        self.post(target)
        self.assertIn("reply",self.app("inbox")["items"][0])

    def test_closed_without_release_prevents_late_publish(self):
        target = self.triage(self.send()["id"])
        self.reviewed(target)
        self.ops("close",id=target["id"],note="Abschluss vor einer Antwort")
        self.assertRaises(AppError,self.post,target)
        self.assertNotIn("reply",self.app("inbox")["items"][0])

    def test_two_parallel_publishers_get_only_one_new_release(self):
        target = self.triage(self.send()["id"])
        self.reviewed(target)
        def attempt(i):
            try:
                return self.post(target,request_id=f"parallel-antwort-{i}")
            except AppError:
                return None
        with ThreadPoolExecutor(max_workers=4) as pool:
            successful = list(filter(None,pool.map(attempt,range(4))))
        self.assertEqual(len(successful),1)
        self.assertEqual(len(self.app("inbox")["items"]),1)
        self.assertEqual(self.f.scalar("SELECT COUNT(*) FROM audit WHERE action='ops.postReply'"),1)

    def test_mailbox_pagination_is_stable_across_new_arrival(self):
        ids = [self.send(subject=f"Testfall {n}")["id"] for n in range(32)]
        recent = self.app("inbox")
        self.assertEqual(len(recent["items"]),30)
        self.send(subject="Neue Nachricht")
        older = self.app("inbox",before=recent["next"])
        self.assertEqual([x["id"] for x in recent["items"]+older["items"]],list(reversed(ids)))
        self.assertIsNone(older["next"])

    def test_course_waitlist_promotion_and_cancellation(self):
        course = self.course()
        first = self.book(course,request_id="reservierung-38-mara")
        self.assertEqual(self.book(course,request_id="reservierung-38-mara"),dict(first,duplicate=True))
        guest = self.app(user="gast")["courses"][0]
        self.assertEqual((guest["position"],guest["booked"],guest["waiting"]),(0,1,0))
        self.assertRaises(AppError,self.book,guest,user="gast")
        self.book(guest,intent="wait",user="gast")
        queued = self.app(user="gast")["courses"][0]
        self.assertEqual((queued["position"],queued["waiting"]),(2,1))
        own = self.app()["courses"][0]
        self.assertEqual((own["position"],own["waiting"]),(1,0))
        self.book(own,intent="cancel")
        promoted = self.app(user="gast")["courses"][0]
        self.assertEqual((promoted["position"],promoted["waiting"]),(1,0))
        self.assertRaises(AppError,self.book,queued,intent="cancel",user="gast")
        self.book(promoted,intent="cancel",user="gast")
        self.assertEqual(self.app()["courses"][0]["booked"],0)
        self.assertTrue(self.book(course,request_id="reservierung-38-mara")["duplicate"])
        self.assertEqual(self.app()["courses"][0]["booked"],0)

    def test_staff_changes_invalidate_selection_even_after_restore_of_capacity(self):
        item = self.course()
        self.call("studio.book",user="service",id=item["id"],member_id=5,
                  revision=item["revision"],intent="book",request_id="team-buchen-38")
        self.assertRaises(AppError,self.book,item)
        full = self.app()["courses"][0]
        self.assertRaises(AppError,self.book,item,intent="wait")
        course=next(c for c in self.call("state",user="service")["courses"] if c["id"]==item["id"])
        self.call("studio.unbook",user="service",id=item["id"],member_id=5,
                  revision=full["revision"],intent="cancel",request_id="team-storno-38",
                  booking_id=course["bookings"][0]["booking_id"])
        self.assertRaises(AppError,self.book,full,intent="wait")
        self.assertRaises(AppError,self.book,item)
        fresh = self.app()["courses"][0]
        self.assertEqual((fresh["position"],fresh["booked"],fresh["revision"]),(0,0,2))
        self.book(fresh)
        self.assertEqual(self.app()["courses"][0]["position"],1)

    def test_course_boundary_and_forged_target(self):
        item = self.course()
        for bad in (dict(member_id=5),dict(intent="wait"),dict(intent="cancel"),dict(intent="other"),
                    dict(id=2),dict(id=False),dict(revision=False),dict(revision=-1)):
            with self.subTest(bad=bad),self.assertRaises(AppError):
                self.book(item,**bad)
        with sim_time("2026-12-28T15:00"):
            self.assertFalse(any(c["id"]==item["id"] for c in self.app()["courses"]))
            self.assertRaises(AppError,self.book,item)
        self.assertEqual(self.f.scalar("SELECT COUNT(*) FROM bookings"),0)

    def test_noop_unbook_preserves_course_revision_and_member_selection(self):
        item = self.course()
        result = self.call("studio.unbook",user="service",id=item["id"],member_id=5,
                           revision=item["revision"],intent="cancel",request_id="team-leer-38",booking_id=None)
        self.assertTrue(result["ok"])
        self.assertEqual(self.app()["courses"][0],item)
        self.book(item)
        self.assertEqual(self.app()["courses"][0]["position"],1)

    def test_two_members_racing_for_one_place_never_create_silent_waitlist_entry(self):
        item = self.course()
        def attempt(user):
            with sim_time("2026-12-27T09:00"):
                try:
                    return self.book(item,user=user,request_id="letzter-platz-38")
                except AppError:
                    return None
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(attempt,("mitglied","gast")))
        self.assertEqual(sum(bool(x) for x in results),1)
        self.assertEqual(self.f.scalar("SELECT COUNT(*) FROM bookings"),1)
        views = [self.app(user=x)["courses"][0] for x in ("mitglied","gast")]
        self.assertEqual(sorted(x["position"] for x in views),[0,1])
        self.assertEqual([x["waiting"] for x in views],[0,0])

    def test_initial_payment_qr_and_access_are_consistent(self):
        def ticket():
            return next(c for c in self.app()["passes"] if c["id"]==7)
        self.assertEqual(ticket()["reason"],"Erstzahlung offen")
        self.assertRaises(AppError,self.call,"access.issue",contract_id=7)
        self.assertRaises(AppError,self.call,"access.issue",contract_id=5)
        self.assertRaises(AppError,self.call,"access.issue",contract_id=11)
        invoices = self.call("state",user="admin")["finance"]["invoices"]
        invoice = next(i for i in invoices if i["contract_id"]==7)
        payment = self.call("finance.pay",invoice_id=invoice["id"],method="card",request_id="zahlung-38-karte")
        self.assertEqual(payment["status"],"paid")
        self.assertEqual(ticket()["reason"],"")
        issued = self.call("access.issue",contract_id=7)
        self.assertTrue(issued["qr"] and issued["ttl"]>0)
        self.assertNotIn(issued["token"],json.dumps(self.app()))
        self.assertRaises(AppError,self.call,"access.scan",user="gast",token=issued["token"])
        original = sum(x["visits"] for x in self.app()["visits"])
        self.assertEqual(self.call("access.scan",token=issued["token"])["decision"],"granted")
        self.assertEqual(self.call("access.scan",token=issued["token"])["decision"],"denied")
        self.assertEqual(sum(x["visits"] for x in self.app()["visits"]),original+1)
        self.assertEqual((ticket()["visits"],ticket()["reason"]),(0,"Besuche aufgebraucht"))
        self.assertRaises(AppError,self.call,"access.issue",contract_id=7)
        with sim_time("2027-01-03T09:00"):
            self.assertEqual(self.app()["visits"],[])


if __name__=="__main__":
    unittest.main()
