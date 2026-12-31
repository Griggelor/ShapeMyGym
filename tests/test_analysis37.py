"""Monatsanalyse aus isolierten Verwaltungsbeständen mit reproduzierbarer Uhr."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
import unittest

from app import db, server
from app.common import sim_time, AppError
from tests import test_operations36
import restore


class Analysis(unittest.TestCase):
    def setUp(self):
        f=self.f=test_operations36.Operations()
        self.addCleanup(f.doCleanups)
        f.setUp()

    def report(self,month="2026-12",site="Nord",user="admin"):
        return self.f.app.request(self.f.users[user],"ops.analysis",dict(_site=site,month=month))

    def hours(self,interval="06:00-22:00",month="2026-12",**kw):
        return self.f.call("hours",month=month,**dict(dict(week=[interval]*7,exceptions={},revision=0),**kw))

    def test_calendar_exceptions_are_local_and_cascade_is_versioned(self):
        a=self.hours(exceptions={"2026-12-24":"06:00-13:00","2026-12-25":""})
        r=self.report()["current"]
        self.assertEqual(r["meter"]["open"],(24*16+7+3)*60)
        self.assertEqual(r["hours"]["revision"],a["id"])
        self.assertEqual(self.report("2027-01")["current"]["hours"]["exceptions"],{})
        self.assertFalse(self.report("2027-01")["current"]["meter"]["open"])
        self.assertIsNone(self.report("2027-01")["previous"])
        self.assertEqual(self.report(site="Sued")["current"]["hours"]["revision"],0)
        self.assertEqual(self.report("2026-11")["current"]["hours"]["source"],"")
        self.hours("08:00-17:00","2027-01",revision=a["revision"])
        self.hours("11:00-12:00",revision=a["revision"])
        self.assertEqual(self.report("2027-02")["current"]["hours"]["week"][1],"08:00-17:00")

    def test_invalid_calendar_and_duplicate_requests(self):
        for val in ("07:00-06:00","06:00-14:00,13:30-19:00","07:60-12:01","7:00-10:00","00:00-24:01",[],True):
            with self.subTest(value=val),self.assertRaises(AppError):
                self.hours(val)
        for kw in [dict(exceptions={"2027-01-02":"06:00-09:00"}),dict(revision=False),
                   dict(exceptions={"2026-12-40":""}),dict(week=[""]*6)]:
            with self.assertRaises(AppError):
                self.hours(**kw)
        self.hours(request_id="same-schedule-id")
        self.assertTrue(self.hours(request_id="same-schedule-id")["duplicate"])
        with self.assertRaises(AppError):
            self.hours(interval="",request_id="same-schedule-id")
        with self.assertRaises(AppError):
            self.hours(interval="")

    def test_site_and_role_limits(self):
        for who in ("service","technik"):
            r=self.report(user=who)
            self.assertFalse(r["canEdit"])
            self.assertNotIn("finance",r["current"])
            self.assertNotIn("finance",r["previous"])
            with self.assertRaises(AppError):
                self.hours(user=who)
        for who in ("mitglied","finanzen","team2"):
            with self.assertRaises(AppError):
                self.report(user=who)
        with self.assertRaises(AppError):
            self.report(month="2026-00")
        self.assertIsNone(self.report("1900-01")["previous"])

    def test_months_before_unix_epoch_keep_berlin_boundaries(self):
        for month, boundary in (("1900-01", "1900-02-01"), ("1969-12", "1970-01-01")):
            with self.subTest(month=month):
                result = self.report(month)
                current = result["current"]
                self.assertEqual(current["until"], boundary + "T00:00+01:00")
                self.assertEqual(current["meter"]["open"], 31 * 1440)
                self.assertFalse(current["partial"])
                if month == "1969-12":
                    self.assertEqual(result["previous"]["meter"]["open"], 30 * 1440)

    def test_parallel_revisions_allow_only_one_writer(self):
        def write(i):
            try:
                self.hours(request_id=f"new-calendar-{i}")
                return 1
            except AppError:
                return 0
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(sum(pool.map(write,range(4))),1)

    def test_midnight_and_dst_real_minutes(self):
        self.hours("01:00-04:00","2026-03")
        for month,day,n in [("2026-03","2026-03-29",120),("2026-10","2026-10-25",240)]:
            r=self.report(month)["current"]
            self.assertEqual(next(x for x in r["meter"]["days"] if x["day"]==day)["open"],n)
            self.assertEqual(r["meter"]["open"],30*180+n)
        self.assertEqual(self.report("2026-02")["current"]["meter"]["open"],28*1440)

    def test_meter_gaps_outside_partial_capacity_and_heat(self):
        self.hours("",exceptions={"2026-12-02":"06:00-06:20,06:30-07:00"})
        self.f.call("occupancy",samples=[
            dict(start="2026-12-02T05:30+01:00",minutes=60,people=3,capacity=10),
            dict(start="2026-12-02T06:35+01:00",minutes=5,people=12,capacity=6),
            dict(start="2026-12-02T06:40+01:00",minutes=5,people=0,capacity=8)])
        m=self.report()["current"]["meter"]
        self.assertEqual([m[k] for k in ("open","measured","missing","outside","peak","over")],[50,30,20,40,12,5])
        self.assertEqual(m["heat"][2][6],dict(open=50,measured=30,rate=44.4))
        self.assertEqual((m["average"],m["coverage"],m["rate"]),(4,60,44.4))
        self.assertEqual(m["peakAt"],"2026-12-02T06:35+01:00")
        self.assertIsNone(m["heat"][2][5]["rate"])
        self.assertEqual(self.f.call()["kpi"]["occupancy"]["minutes"],70)

    def test_paused_clock_distinguishes_block_start_from_duration(self):
        with sim_time("2026-12-01T00:00"):
            self.f.device()
            r=self.report()["current"]["downtime"]
            self.assertEqual((r["blocks"],r["minutes"],r["openMinutes"]),(1,0,0))
            self.assertEqual(r["devices"][0]["code"],"run1")
            self.assertFalse(self.report("2026-11")["current"]["downtime"]["blocks"])
        with sim_time("2026-12-01T00:01"):
            self.assertEqual(self.report()["current"]["downtime"]["minutes"],1)

    def test_previous_month_spring_gap_ends_at_jump(self):
        with sim_time("2026-04-29T02:30"):
            p=self.report("2026-04")["previous"]
        self.assertEqual(p["until"],"2026-03-29T03:00+02:00")
        self.assertEqual(p["meter"]["open"],28*1440+120)

    def test_partial_month_and_shorter_reference(self):
        r=self.report()
        self.assertEqual(r["previous"]["until"],"2026-11-27T09:00+01:00")
        self.assertEqual(r["current"]["meter"]["open"],26*1440+540)
        with sim_time("2026-03-31T12:15"):
            p=self.report("2026-03")["previous"]
            self.assertEqual(p["meter"]["open"],28*1440)
            self.assertFalse(p["partial"])

    def test_continuous_downtime_through_month_and_repeated_reports(self):
        self.hours("06:00-22:00")
        with sim_time("2026-11-30T21:45"):
            self.f.device()
        with sim_time("2026-12-01T04:30"):
            self.f.device(status="dirty")
        with sim_time("2026-12-01T06:05"):
            dev=self.f.device(status="ok")
        with sim_time("2026-12-01T06:20"):
            self.f.call("release",code="run1",revision=dev["revision"],note="Prüfung abgeschlossen")
        d=self.report()["current"]["downtime"]
        self.assertEqual((d["blocks"],d["minutes"],d["openMinutes"]),(0,380,20))
        self.assertEqual(self.report("2026-11")["current"]["downtime"]["minutes"],135)
        self.assertFalse(self.report(site="Sued")["current"]["downtime"]["minutes"])

    def test_summer_time_fold_downtime(self):
        with sim_time("2026-10-25T02:30",fold=0):
            dev=self.f.device()
        with sim_time("2026-10-25T02:30",fold=1):
            self.f.call("release",code="run1",revision=dev["revision"],note="Geprüft",inspected=True)
        self.assertEqual(self.report("2026-10")["current"]["downtime"]["minutes"],60)

    def test_open_fault_and_cost_from_failed_inspection(self):
        self.f.device("ok")
        with sim_time("2026-12-27T08:30"):
            a=self.f.plan(code="run1",due="2026-12-26")
            self.f.call("complete",id=a["id"],revision=1,result="failed",performedBy="Werkstatt",
                        note="Interne Störungsbeschreibung",costCent=2525)
        r=self.report()["current"]
        self.assertEqual(r["maintenance"],dict(count=1,timely=0,rate=0,failed=1))
        self.assertEqual(r["finance"]["costCent"],2525)
        self.assertEqual(r["downtime"]["openMinutes"],30)
        self.assertNotIn("Störungsbeschreibung",json.dumps(r))

    def test_ledger_matches_signed_corrections_without_cross_site(self):
        rows=[("Erstbeitrag",1300,None),("Gutschrift",-300,None),("Zahlung",-1200,1),
              ("Erstattung 1",100,1),("Rücklastschrift",130,1),("Rückbuchung 2",200,1),
              ("Rückbuchung aufgehoben 3",-200,1)]
        with closing(db.connect(self.f.path)) as conn:
            record=conn.execute("SELECT id FROM fin_invoices WHERE site='Nord' LIMIT 1").fetchone()[0]
            aid=conn.execute("""INSERT INTO fin_attempts(invoice_id,method,amount,status,created,updated)
                                 VALUES(?,'card',1200,'paid','2026-10-31T23:30:00Z','2026-10-31T23:30:00Z')""",(record,)).lastrowid
            for i,(code,amount,attempt) in enumerate(rows):
                conn.execute("INSERT INTO fin_ledger(invoice_id,code,amount,attempt_id,created) VALUES(?,?,?,?,?)",
                             (record,code,amount,aid if attempt else None,"2026-10-31T23:30:00Z"))
            conn.commit()
        cash=self.report("2026-11")["current"]["finance"]
        self.assertEqual((cash["billed"],cash["net"],cash["recovered"]),(1000,970,200))
        self.assertEqual(self.report("2026-11",site="Sued")["current"]["finance"]["net"],0)
        self.assertEqual(self.report("2026-10")["current"]["finance"]["net"],0)

    def test_restore_saves_plan_and_meter_as_one(self):
        a=self.hours("10:00-20:00")
        self.f.call("occupancy",samples=[dict(start="2026-12-02T10:00+01:00",minutes=35,people=5,capacity=20)])
        before=self.report()
        name=server.backup(self.f.path)
        self.hours("",revision=a["revision"])
        restore.restore_backup(self.f.path,self.f.path.parent/"Sicherungen"/name)
        self.f.login()
        self.assertEqual(self.report(),before)


    def test_mail_queue_durations_do_not_leak_content(self):
        with sim_time("2026-12-27T06:00"):
            message=self.f.item(body="Privater Inhalt")
            self.f.item(subject="Noch in der Warteschlange")
        with sim_time("2026-12-27T06:17"):
            self.f.call("triage",id=message["id"],category="payment")
        with sim_time("2026-12-27T07:11"):
            self.f.call("close",id=message["id"],note="Rückruf abgeschlossen")
        r=self.report(user="service")["current"]
        self.assertEqual(r["mail"],dict(incoming=2,assigned=1,closed=1,unassigned=1,pending=1,
                                        toAssignment=17,toClose=71))
        self.assertNotIn("Privater",json.dumps(r))
        self.assertNotIn("mail",self.report(user="technik")["current"])

    def test_previous_period_hides_later_actions(self):
        with sim_time("2026-11-27T07:30"):
            msg=self.f.item()
            job=self.f.plan(due="2026-11-27")
        with sim_time("2026-11-27T16:30"):
            self.f.call("triage",id=msg["id"],category="other")
            self.f.call("complete",id=job["id"],revision=1,note="Erledigt")
        previous=self.report()["previous"]
        self.assertEqual(previous["mail"]["unassigned"],1)
        self.assertEqual(previous["maintenance"]["count"],0)
        self.assertEqual(self.report("2026-11")["current"]["maintenance"]["count"],1)
