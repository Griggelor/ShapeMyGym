"""Betriebliche Daten nur im eigenständigen Manager mit Wegwerfbestand."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import tempfile
import unittest

from app import db, server
from app.common import sim_time, AppError
import restore


class Operations(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "Betrieb Ä" / "studio.sqlite3"
        self.serial = 0
        self.enterContext(sim_time("2026-12-27T09:00"))
        self.login()

    def login(self):
        self.app = server.Service(self.path)
        self.users = {name:self.app.request("", "login", {"login":name})["session"]
                      for name in ("admin","service","technik","mitglied","finanzen","team2")}

    def call(self, cmd="view", *, user="admin", site="Nord", **data):
        if cmd not in ("view","devices") and "request_id" not in data:
            self.serial += 1
            data["request_id"] = f"betrieb-auftrag-{self.serial}"
        return self.app.request(self.users[user],"ops."+cmd,dict(data,_site=site))

    def item(self, **kw):
        return self.call("mail",**dict(dict(sender="test1@example.invalid",subject="Pause",
                                           body="Bitte diesen Sommer pausieren."),**kw))

    def device(self, status="broken", **kw):
        return self.call("signal",**dict(dict(code="run1",name="Laufband 1",status=status),**kw))

    def plan(self, **kw):
        return self.call("plan",**dict(dict(title="Routine",kind="inspection",
                                           due="2026-12-31",months=1),**kw))

    def scalar(self,sql):
        with closing(db.connect(self.path)) as conn:
            return conn.execute(sql).fetchone()[0]

    def test_mail_to_task_close_leaves_contract_unchanged(self):
        before = self.scalar("SELECT status FROM contracts WHERE id=1")
        mail = self.item(subject="Kündigung",body="Bitte meinen Vertrag beenden.")
        inbox = self.call()
        self.assertEqual(inbox["kpi"]["openMail"],1)
        item, = inbox["mail"]
        self.assertEqual(item["category"],"cancel")
        self.assertEqual(item["matches"],[{"id":1,"name":"Mara Neumann"}])
        self.assertIsNone(item["member_id"])
        self.assertEqual(item["id"],mail["id"])
        with self.assertRaises(AppError):
            self.call("close",id=mail["id"],note="Vorzeitig")
        with self.assertRaises(AppError):
            self.call("triage",id=mail["id"],member_id=1,category="cancel",confirmed=False)
        assigned = self.call("triage",id=mail["id"],member_id=1,category="cancel",user="service",confirmed=True,
                             due="2026-12-28",note="Identität separat bestätigt")
        with self.assertRaises(AppError):
            self.call("triage",id=mail["id"],member_id=1,category="cancel")
        task = next(x for x in self.call()["calendar"] if x["kind"]=="task" and x["id"]==assigned["task_id"])
        self.assertEqual(task["date"],"2026-12-28")
        self.assertNotIn(item["body"],task["title"])
        self.call("close",id=mail["id"],note="Kunde bittet um Rückruf")
        after = self.call()
        self.assertEqual((after["kpi"]["openMail"],after["mail"][0]["state"]),(0,"closed"))
        self.assertFalse(any(x["kind"]=="task" and x["id"]==assigned["task_id"] for x in after["calendar"]))
        self.assertEqual(before,self.scalar("SELECT status FROM contracts WHERE id=1"))
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM audit WHERE detail LIKE '%Vertrag beenden%'"),0)

    def test_eml_plain_mime_text_only(self):
        text = ("From: Test <test1@example.invalid>\r\n"
                "Subject: =?utf-8?q?K=C3=BCndigung?=\r\nMessage-ID: <abcd@example.invalid>\r\n"
                "Content-Type: multipart/alternative; boundary=alt\r\n\r\n"
                "--alt\r\nContent-Type: text/plain; charset=utf-8\r\n"
                "Content-Transfer-Encoding: quoted-printable\r\n\r\nGr=C3=BC=C3=9Fe\r\n"
                "--alt\r\nContent-Type: text/html\r\n\r\n<a href='http://example.invalid'>Link</a>\r\n"
                "--alt--\r\n")
        first = self.call("mail",eml=text)
        retry = self.item(sender="TEST1@example.invalid",message_id="<abcd@example.invalid>",
                          subject="Kündigung",body="Grüße")
        self.assertTrue(retry["duplicate"])
        self.assertEqual(first["id"],retry["id"])
        self.assertEqual(self.call()["mail"][0]["body"],"Grüße")
        with self.assertRaises(AppError):
            self.item(message_id="<abcd@example.invalid>",body="Falscher Inhalt")
        self.assertEqual(self.call()["mailTotal"],1)

    def test_mail_malformed_or_ambiguous(self):
        for eml in ("", "From: invalid\n\nText",
                    "From: a@example.invalid\nFrom: b@example.invalid\nSubject: Test\n\nhi",
                    "From: A <a@example.invalid>\nSubject: Test\nContent-Type: text/html\n\n<script>x</script>",
                    "From: A <a@example.invalid>\nSubject: Test\nContent-Type: text/plain\nContent-Disposition: attachment\n\nx",
                    "From: A <a@example.invalid>\nSubject: Test\nContent-Transfer-Encoding: base64\n\n!!!!",
                    "From: a@example.invalid, b@example.invalid\nSubject: Test\n\nx"):
            with self.subTest(eml=eml), self.assertRaises(AppError):
                self.call("mail",eml=eml)
        for data in (dict(sender="a@b.c\nBcc: other@demo.invalid"),dict(subject="a\nb"),
                     dict(body="a"*6001),dict(body=""),dict(body="A\0B"),dict(extra=1)):
            with self.assertRaises(AppError):
                self.item(**data)
        self.assertEqual(self.call()["mailTotal"],0)

    def test_two_sites_same_external_message_and_foreign_member(self):
        m = self.item(message_id="same")
        other = self.item(message_id="same",site="Sued",user="team2")
        self.assertNotEqual(other["id"],m["id"])
        self.assertEqual(self.call(site="Sued",user="team2")["mail"][0]["matches"],[])
        with self.assertRaises(AppError):
            self.call("triage",id=m["id"],category="payment",member_id=11,confirmed=True)
        with self.assertRaises(AppError):
            self.call("triage",id=m["id"],category="payment",site="Sued",user="team2")
        with self.assertRaises(AppError):
            self.call(site="Sued",user="service")
        self.assertEqual(self.call()["mail"][0]["state"],"new")

    def test_permissions_and_technical_projection(self):
        m = self.item(body="Kundenanliegen privat")
        self.call("triage",id=m["id"],category="complaint")
        self.device(note="Störungsnotiz")
        for role in ("mitglied","finanzen"):
            for action in ("view","devices","mail","signal","triage","complete","release"):
                with self.assertRaises(AppError) as err:
                    self.call(action,user=role)
                self.assertEqual(err.exception.status,403)
        with self.assertRaises(AppError):
            self.item(user="technik")
        with self.assertRaises(AppError):
            self.plan(user="service")
        view = self.call(user="technik")
        self.assertNotIn("Kundenanliegen",json.dumps(view))
        self.assertIsNone(view["kpi"]["openMail"])
        self.assertFalse(view["can"]["mail"])
        self.assertFalse(any(item["kind"]=="task" for item in view["calendar"]))
        self.assertNotIn("Störungsnotiz",json.dumps(self.call("devices")))

    def test_journal_replay_conflicts_restart_and_restore(self):
        first = self.device(request_id="device-start-358")
        self.item()
        p = self.plan(code="run1")
        before = self.call()
        backup = self.path.parent/"Sicherungen"/server.backup(self.path)
        self.call("complete",id=p["id"],revision=1,note="Prüfprotokoll erstellt")
        restore.restore_backup(self.path,backup)
        self.login()
        self.assertEqual(self.call(),before)
        replay = self.device(request_id="device-start-358")
        self.assertTrue(replay["duplicate"])
        self.assertEqual(replay["id"],first["id"])
        with self.assertRaises(AppError):
            self.device("ok",request_id="device-start-358")
        self.assertEqual(self.call()["devices"][0]["revision"],1)

    def test_two_parallel_request_forms_only_one_result(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            result = list(pool.map(lambda i:self.item(request_id="mail-run-%d"%(i%3)), range(9)))
        self.assertEqual(len({x["id"] for x in result}),1)
        self.assertEqual(sum(not x["duplicate"] for x in result),1)
        self.assertEqual(self.call()["mailTotal"],1)
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM audit WHERE action='ops.mail'"),1)

    def test_signal_then_check_requires_explicit_release(self):
        self.device("ok")
        fault = self.device(user="service")
        self.call("signal",code="run1",status="offline")
        device, = self.call()["devices"]
        self.assertEqual(device["status"],"offline")
        with self.assertRaises(AppError):
            self.call("release",code="run1",revision=device["revision"],note="Fehlt")
        ok = self.device("ok")
        device, = self.call()["devices"]
        self.assertEqual((device["status"],device["reported"]),("offline","ok"))
        with self.assertRaises(AppError):
            self.call("release",code="run1",revision=fault["revision"],note="Veraltet")
        with self.assertRaises(AppError):
            self.call("release",code="run1",revision=ok["revision"],note="   ")
        with self.assertRaises(AppError):
            self.call("release",code="run1",revision=ok["revision"],note="Versuch",user="service")
        self.call("release",code="run1",revision=ok["revision"],note="Abgenommen",user="technik")
        latest = self.call()
        self.assertEqual(latest["kpi"]["blocked"],0)
        self.assertEqual(latest["devices"][0]["events"][0]["kind"],"release")
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM tasks WHERE title LIKE 'Gerät %'"),1)
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM tasks WHERE title LIKE 'Gerät %' AND status='Offen'"),0)
        with self.assertRaises(AppError):
            self.device(name="Umbenennung")

    def test_manual_review_does_not_change_other_site_or_complete_plan(self):
        self.device()
        self.device(site="Sued",status="dirty")
        self.plan(code="run1")
        with self.assertRaises(AppError):
            self.call("release",code="run1",revision=1,note="Prüfung",inspected=1)
        self.call("release",code="run1",revision=1,note="Prüfung",inspected=True)
        self.assertEqual(self.call()["kpi"]["blocked"],0)
        self.assertEqual(self.call(site="Sued")["kpi"]["blocked"],1)
        self.assertEqual(self.call()["kpi"]["due"],1)
        self.assertEqual(self.call()["kpi"]["completed"],0)

    def test_january_february_anchor_leap_and_stale_submission(self):
        p = self.plan(due="2028-01-31")
        self.assertEqual(self.call(month="2028-02")["calendar"][0]["date"],"2028-02-29")
        with sim_time("2028-01-31T23:59"):
            a = self.call("complete",id=p["id"],revision=p["revision"],note="Prüfung OK")
            self.assertEqual(a["next"],"2028-02-29")
            with self.assertRaises(AppError):
                self.call("complete",id=p["id"],revision=2,note="Erneuter Klick")
        with sim_time("2028-02-29T02:10"):
            with self.assertRaises(AppError):
                self.call("complete",id=p["id"],revision=1,note="Veraltet")
            b = self.call("complete",id=p["id"],revision=2,note="Prüfung OK")
            self.assertEqual(b["next"],"2028-03-31")
            self.assertEqual(self.call()["kpi"]["completed"],1)
            self.assertEqual(self.call()["history"][0]["due"],"2028-02-29")

    def test_calendar_forecast_overdue_and_once(self):
        p = self.plan(due="2026-02-01",months=2)
        q = self.plan(title="Einmalige Prüfung",due="2026-12-04",months=0)
        view = self.call()
        self.assertEqual(view["kpi"]["overdue"],2)
        self.assertEqual(view["kpi"]["due"],1)
        start = next(x for x in view["calendar"] if x["kind"]=="forecast")
        self.assertEqual(start["date"],"2026-12-01")
        result = self.call("complete",id=p["id"],revision=1,note="Prüfung nachgeholt")
        self.assertEqual(result["next"],"2027-02-01")
        self.call("complete",id=q["id"],revision=1,note="Durchgeführt")
        self.assertEqual(len(self.call()["plans"]),1)
        self.assertEqual(len(self.call()["history"]),2)
        with self.assertRaises(AppError):
            self.call("complete",id=q["id"],revision=2,note="Noch einmal")

    def test_month_kpi_distinguishes_door_confirmation_and_resolved_cases(self):
        with closing(db.connect(self.path)) as conn:
            conn.execute("DELETE FROM access_events")
            for site,decision,door,resolution,mid in (
                ("Nord","granted","opened","",1),("Nord","granted","stuck","used",1),
                ("Nord","granted","no_contact","",2),("Nord","denied","none","",1),
                ("Nord","granted","no_contact","failed",3),("Nord","unclear","none","",None),
                ("Sued","granted","opened","",11)):
                conn.execute("""INSERT INTO access_events(site,member_id,created,day,decision,door,resolution)
                                VALUES(?,?,'2026-12-26T23:15:00Z','2026-12-27',?,?,?)""",
                             (site,mid,decision,door,resolution))
            conn.execute("INSERT INTO bookings(site,member_id,course_id) VALUES('Nord',1,1)")
        kpi = self.call()["kpi"]
        self.assertEqual([kpi[k] for k in ("entries","visitors","denied")],[2,1,1])
        self.assertEqual(kpi["hours"],[2]+[0]*23)
        self.assertEqual([kpi[k] for k in ("classes","booked","places","fillRate")],[1,1,8,13])
        self.assertIsNone(self.call(month="2027-01")["kpi"]["fillRate"])

    def test_stop_plan_keeps_previous_results_and_removes_forecasts(self):
        p = self.plan()
        self.call("complete",id=p["id"],revision=1,note="Prüfung erledigt")
        op = dict(id=p["id"],revision=2,note="Gerät stillgelegt")
        with self.assertRaises(AppError):
            self.call("stopPlan",**op,user="service")
        with self.assertRaises(AppError):
            self.call("stopPlan",**dict(op,revision=1))
        with self.assertRaises(AppError):
            self.call("stopPlan",**dict(op,note=""))
        self.call("stopPlan",**op,user="technik")
        v = self.call()
        self.assertEqual(len(v["history"]),1)
        self.assertEqual(v["kpi"]["completed"],1)
        self.assertEqual(v["stopped"][0]["note"],op["note"])
        self.assertEqual(v["plans"],[])
        self.assertFalse(any(c["kind"]=="forecast" for c in self.call(month="2027-02")["calendar"]))
        with self.assertRaises(AppError):
            self.call("complete",**op)

    def test_schema_input_and_read_only_projection(self):
        for d in (dict(month="1900-13"),dict(month="202612"),dict(month="2000-2"),dict(month=True),
                  dict(month="2240-01"),dict(offset=-2),dict(offset=False),dict(includeMail=0)):
            with self.assertRaises(AppError):
                self.call(**d)
        for d in (dict(months=121),dict(months=True),dict(code="unknown"),dict(kind="random"),
                  dict(due="2026-02-29"),dict(title="")):
            with self.assertRaises(AppError):
                self.plan(**d)
        for d in (dict(code="run/../2"),dict(code=""),dict(status=0),dict(name="")):
            with self.assertRaises(AppError):
                self.device(**d)
        self.assertEqual(self.call(month="1900-01")["plans"],[])
        self.assertEqual(self.call(month="2150-12")["devices"],[])
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM meta WHERE key LIKE 'ops.v1.%'"),0)

    def test_newest_and_privacy_pagination(self):
        for n in range(52):
            self.item(message_id=f"message-{n}")
        self.assertEqual(self.call()["mailTotal"],52)
        self.assertEqual(len(self.call()["mail"]),50)
        self.assertEqual(len(self.call(offset=50)["mail"]),2)
        self.assertEqual(self.call(includeMail=False)["mail"],[])
        self.assertEqual(self.call(includeMail=False)["kpi"]["mails"],52)
        self.assertEqual(self.call(site="Sued")["kpi"]["mails"],0)
        self.assertEqual(self.call(month="2027-01")["kpi"]["mails"],0)
        self.assertEqual(self.call(month="2027-01")["kpi"]["openMail"],52)

    def test_device_reference_in_mail_is_reviewed_and_site_bound(self):
        self.device(status="ok")
        self.device(status="ok",code="other",site="Sued")
        message = self.item(subject="Laufband",body="Das Gerät quietscht.")
        for category,code in (("other","run1"),("device","other")):
            with self.assertRaises(AppError):
                self.call("triage",id=message["id"],category=category,code=code)
        self.call("triage",id=message["id"],category="device",code="run1")
        s = self.call()
        self.assertEqual(s["mail"][0]["code"],"run1")
        self.assertEqual(s["devices"][0]["status"],"ok")
        self.assertEqual(s["kpi"]["blocked"],0)
