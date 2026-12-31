"""Festgehaltene Monatswerte mit temporären Daten, auch nach Sicherung und Wiederanlauf."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
import unittest

from app import db, operations, server
from app.common import sim_time, AppError
from tests import test_operations36
import restore


class Reports(unittest.TestCase):
    def setUp(self):
        f=self.f=test_operations36.Operations()
        self.addCleanup(f.doCleanups)
        f.setUp()

    def read(self,month="2026-11",site="Nord",user="admin",**d):
        return self.f.app.request(self.f.users[user],"ops.report",dict(_site=site,month=month,**d))

    def publish(self,report,**d):
        return self.f.call("publishReport",**dict(dict(month=report["month"],site=report["site"],
            revision=report["revision"],note="Prüfung der Kennzahlen",preview=report["preview"],
            acknowledged=True),**d))

    def measure(self,hour=8,people=3,minutes=60):
        self.f.call("occupancy",samples=[dict(start=f"2026-11-02T{hour:02d}:00+01:00",minutes=minutes,
                                                people=people,capacity=10)])

    def test_calendar_boundary_uses_berlin(self):
        for month in ("2026-12","2027-01","2026-13","2026-0","2026-02-01"):
            with self.assertRaises(AppError):
                self.read(month)
        with sim_time("2026-11-30T23:59:59"),self.assertRaises(AppError):
            self.read()
        with sim_time("2026-12-01T00:00"):
            r=self.read()
            self.assertFalse(r["current"]["partial"])
            self.assertEqual(r["current"]["until"],"2026-12-01T00:00+01:00")
            self.assertEqual(self.publish(r)["revision"],1)

    def test_incomplete_coverage_requires_explicit_acknowledgement(self):
        r=self.read()
        self.assertIn("Keine Messung",r["warnings"][0])
        self.assertIsNone(r["current"]["meter"]["rate"])
        for bad in (False,1,"true",None):
            with self.assertRaises(AppError):
                self.publish(r,acknowledged=bad)
        self.measure(people=0)
        r=self.read()
        self.assertEqual(r["current"]["meter"]["rate"],0)
        self.assertIn("43140 offene Minuten",r["warnings"][0])
        with self.assertRaises(AppError):
            self.publish(r,acknowledged=False)
        self.publish(r)
        self.assertEqual(self.read()["saved"]["warnings"],r["warnings"])

    def test_closed_days_and_full_coverage(self):
        a=self.f.call("hours",month="2026-11",week=[""]*7,exceptions={},revision=0)
        self.assertIn("Keine Öffnungsminuten",self.read()["warnings"][0])
        self.f.call("hours",month="2026-11",week=[""]*7,exceptions={"2026-11-02":"08:00-09:00"},
                    revision=a["revision"])
        self.measure()
        r=self.read()
        self.assertEqual(r["warnings"],[])
        self.publish(r,acknowledged=False)
        self.assertEqual(self.read()["saved"]["data"]["meter"]["coverage"],100)

    def test_warnings_do_not_include_personal_messages_or_reports(self):
        with sim_time("2026-11-05T05:10"):
            self.f.item(body="Kundeninhalt bleibt im Eingang")
            q=self.f.plan(due="2026-11-06")
            self.f.call("complete",id=q["id"],revision=1,note="Vertraulicher Bericht")
        r=self.read()
        self.assertEqual(r["current"]["mail"]["incoming"],1)
        self.assertTrue(any("ohne Kostenangabe" in w for w in r["warnings"]))
        self.publish(r,note="Persönlicher Vermerk")
        data=json.dumps(self.read(),ensure_ascii=False)
        self.assertNotIn("Kundeninhalt",data)
        self.assertNotIn("Vertraulicher",data)
        self.assertNotIn("example.invalid",data)
        self.assertEqual(self.f.scalar("SELECT count(*) FROM audit WHERE detail LIKE '%Persönlicher%'"),0)

    def test_no_access_by_other_roles_or_other_site(self):
        r=self.read()
        self.publish(r)
        for role in ("technik","service","mitglied","finanzen","team2"):
            with self.assertRaises(AppError) as err:
                self.read(user=role)
            self.assertEqual(err.exception.status,403)
            with self.assertRaises(AppError) as err:
                self.publish(r,user=role)
            self.assertEqual(err.exception.status,403)
        self.assertIsNone(self.read(site="Sued")["saved"])
        with self.assertRaises(AppError):
            self.read(site="Sued",revision=1)
        with self.assertRaises(AppError):
            self.publish(r,site="Sued")
        self.assertNotEqual(self.read(site="Sued")["preview"],r["preview"])

    def test_stale_preview_and_reused_request_identifier(self):
        r=self.read()
        self.measure()
        with self.assertRaisesRegex(AppError,"geändert"):
            self.publish(r,request_id="retry-report-38")
        r=self.read()
        saved=self.publish(r,request_id="retry-report-38")
        for changed in (dict(note="Anderer Vorgang"),dict(acknowledged=False),dict(month="2026-10")):
            with self.assertRaises(AppError):
                self.publish(r,request_id="retry-report-38",**changed)
        with self.assertRaises(AppError):
            self.f.device(request_id="retry-report-38")
        self.assertEqual(saved,dict(self.publish(r,request_id="retry-report-38"),duplicate=False))

    def test_no_change_and_invalid_payloads(self):
        r=self.read()
        for bad in (dict(note=""),dict(note="x\x01"),dict(note="a"*241),dict(preview="xx"),
                    dict(revision=True),dict(revision=-1),dict(actor="admin"),dict(data=r["current"]),
                    dict(unknown=0),dict(request_id="x"),dict(site="Sued")):
            with self.subTest(bad=list(bad)), self.assertRaises(AppError):
                self.publish(r,**bad)
        self.publish(r)
        status=self.read()
        self.assertFalse(status["canSave"])
        with self.assertRaisesRegex(AppError,"bereits abgelegt"):
            self.publish(status)
        with self.assertRaisesRegex(AppError,"neuere"):
            self.publish(r)
        for wrong in (True,0,2,"1",None):
            with self.assertRaises(AppError):
                self.read(revision=wrong)
        with self.assertRaises(AppError):
            self.read(another=1)

    def test_parallel_version_control(self):
        r=self.read()
        def save(i):
            with sim_time("2026-12-27T09:00"):
                try:
                    return self.publish(r,request_id=f"parallel-38-{i}")["revision"]
                except AppError:
                    return 0
        with ThreadPoolExecutor(4) as pool:
            self.assertEqual(sum(pool.map(save,range(4))),1)
        self.assertEqual(self.f.scalar("SELECT count(*) FROM audit WHERE action='ops.publishReport'"),1)

    def test_parallel_replay(self):
        r=self.read()
        def save(i):
            with sim_time("2026-12-27T09:00"):
                return self.publish(r,request_id="parallel-38-same")
        with ThreadPoolExecutor(4) as pool:
            responses=list(pool.map(save,range(4)))
        self.assertEqual(sum(x["duplicate"] for x in responses),3)
        self.assertEqual(len({x["checksum"] for x in responses}),1)

    def test_version_chain_and_replay_after_restart(self):
        self.measure()
        r=self.read()
        start=self.publish(r,request_id="first-month-38")
        original=self.read()["saved"]
        self.measure(hour=9,people=9)
        changed=self.read()
        self.assertTrue(changed["canSave"])
        self.assertEqual(changed["differences"],["meter"])
        self.assertEqual(changed["saved"]["data"]["meter"]["rate"],30)
        self.assertEqual(changed["current"]["meter"]["rate"],60)
        self.publish(changed,note="Messung nachgereicht")
        self.f.login()
        response=self.publish(r,request_id="first-month-38")
        self.assertEqual(response,dict(start,duplicate=True))
        first=self.read(revision=1)
        self.assertEqual(first["saved"],original)
        self.assertEqual(first["revision"],2)
        self.assertFalse(first["canSave"])
        self.assertIsNone(first["preview"])
        doc=self.read()["saved"]
        self.assertEqual(doc["previous"],original["checksum"])
        self.assertEqual(doc.pop("checksum"),operations._digest(doc))

    def test_backup_restore_preserves_history_and_request_receipt(self):
        r=self.read()
        self.publish(r,request_id="backup-report-38")
        original=self.read()
        name=server.backup(self.f.path)
        self.measure()
        self.publish(self.read())
        restore.restore_backup(self.f.path,self.f.path.parent/"Sicherungen"/name)
        self.f.login()
        self.assertEqual(self.read(),original)
        self.assertTrue(self.publish(r,request_id="backup-report-38")["duplicate"])

    def assign(self,due):
        self.f.device()
        task=self.f.call()["devices"][0]["task_id"]
        return self.f.call("repair",step="assign",code="run1",task_id=task,deviceRevision=1,
                           assetRevision=0,contractor="Fiktiver Dienst",due=due,note="Vertraulicher Defekt")

    def repair(self,job,step,**d):
        return self.f.call("repair",step=step,code="run1",revision=job["revision"],
                           deviceRevision=job["deviceRevision"],id=job["id"],note="Prüfvermerk",**d)

    def test_repairs_over_month_boundaries_and_access_limits(self):
        with sim_time("2026-10-31T23:15"):
            job=self.assign("2026-11-01")
        with sim_time("2026-11-01T10:00"):
            job=self.repair(job,"report",proof="Interne Referenz")
            job=self.repair(job,"rework")
        with sim_time("2026-11-02T00:15"):
            job=self.repair(job,"report",proof="Interne Referenz 2")
            self.repair(job,"accept",inspected=True)
        old=self.read("2026-10")["current"]["repairs"]
        self.assertEqual((old["assigned"],old["open"],old["late"],old["accepted"]),(1,1,0,0))
        report=self.read()
        stats=report["current"]["repairs"]
        self.assertEqual(stats,dict(assigned=0,accepted=1,timely=0,open=0,late=0,rework=1,
                                    recurring=0,cancelled=0,toAcceptance=1500))
        self.publish(report)
        self.assertEqual(self.read()["saved"]["data"]["repairs"],stats)
        self.assertNotIn("Interne Referenz",json.dumps(self.read()))
        self.assertNotIn("Fiktiver Dienst",json.dumps(self.read()))
        self.assertFalse(self.read(site="Sued")["current"]["repairs"]["accepted"])
        def analysis(user):
            return self.f.app.request(self.f.users[user],"ops.analysis",
                {"_site":"Nord","month":"2026-11"})["current"]
        self.assertNotIn("repairs",analysis("service"))
        self.assertEqual(analysis("technik")["repairs"],stats)

    def test_repair_during_autumn_fold(self):
        with sim_time("2026-10-25T02:30",fold=0):
            job=self.assign("2026-10-25")
        with sim_time("2026-10-25T02:30",fold=1):
            job=self.repair(job,"report",proof="Auftrag 27")
            self.repair(job,"accept",inspected=True)
        stats=self.read("2026-10")["current"]["repairs"]
        self.assertEqual((stats["accepted"],stats["timely"],stats["toAcceptance"]),(1,1,60))

    def test_repair_again_and_cancel_after_closing(self):
        with sim_time("2026-11-29T19:00"):
            job=self.assign("2026-11-29")
            self.repair(job,"report",proof="Arbeit 99")
            self.f.device("broken")
        with sim_time("2026-12-01T10:30"):
            current=self.f.call()["devices"][0]["repair"]
            self.repair(current,"cancel",confirmed=True)
        stats=self.read()["current"]["repairs"]
        self.assertEqual((stats["open"],stats["late"],stats["recurring"],stats["cancelled"]),(1,1,1,0))
        stats=self.f.app.request(self.f.users["admin"],"ops.analysis",
                                 {"_site":"Nord","month":"2026-12"})["current"]["repairs"]
        self.assertEqual((stats["open"],stats["cancelled"]),(0,1))

    def test_broken_version_rejected(self):
        self.publish(self.read())
        self.measure()
        self.publish(self.read())
        key=operations._key("Nord","report.2026-11","000000000001")
        with closing(db.connect(self.f.path)) as conn:
            conn.execute("UPDATE meta SET value=replace(value,'Kennzahlen','X') WHERE key=?",(key,))
            conn.commit()
        with self.assertRaisesRegex(AppError,"beschädigt"):
            self.read()

    def test_missing_latest_rejected(self):
        self.publish(self.read())
        key=operations._key("Nord","report.2026-11","000000000001")
        with closing(db.connect(self.f.path)) as conn:
            conn.execute("DELETE FROM meta WHERE key=?",(key,))
            conn.commit()
        with self.assertRaisesRegex(AppError,"beschädigt"):
            self.read()
