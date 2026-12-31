"""Fachgrenze von Geräteakte, Prüfplan und Meldung. Nur flüchtige Daten."""
from concurrent.futures import ThreadPoolExecutor
import json
import unittest

from app import server
from app.common import sim_time, AppError
from tests import test_operations36, test_lab3
import restore


class AssetRecords(unittest.TestCase):
    def setUp(self):
        fixture = self.f = test_operations36.Operations()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        self.call = fixture.call
        fixture.device("ok")

    def profile(self,**changes):
        args = dict(code="run1",serial="LB-2330",revision=0,responsible="Werkstatt",
                    contractor="Nordservice",note="Die blaue Markierung")
        return self.call("asset",**dict(args,**changes))

    def dossier(self,user="admin",site="Nord",**changes):
        return self.f.app.request(self.f.users[user],"ops.dossier",
                                  dict(dict(_site=site,code="run1"),**changes))

    def report(self,plan,**changes):
        entry = dict(id=plan["id"],revision=plan["revision"],result="passed",
                     performedBy="Testbetrieb",costCent=19009,assetRevision=1,note="Prüfprotokoll")
        return self.call("complete",**dict(entry,**changes))

    def test_asset_revision_separate_from_signal_and_conflict_guard(self):
        rr = self.profile(request_id="asset-version-one")
        self.assertEqual(rr["revision"],1)
        self.f.device()
        self.assertTrue(self.profile(request_id="asset-version-one")["duplicate"])
        self.assertEqual(self.call("devices")["devices"][0]["revision"],2)
        with self.assertRaises(AppError):
            self.profile(request_id="asset-version-one",note="Kollision")
        with self.assertRaises(AppError):
            self.profile(note="Alte Version")
        self.profile(revision=1,responsible="Team Zwei")
        self.assertEqual(self.dossier()["profile"]["responsible"],"Team Zwei")
        self.assertEqual(len(self.dossier()["records"]),2)
        self.assertEqual(self.call()["kpi"]["blocked"],1)

    def test_duplicate_serial_and_swap_reason(self):
        self.profile()
        self.f.device("ok",code="run2",name="Laufband 2")
        with self.assertRaises(AppError):
            self.profile(code="run2",serial="lb-2330")
        with self.assertRaises(AppError):
            self.profile(revision=1,serial="LB-4120")
        with self.assertRaises(AppError):
            self.profile(revision=1)
        self.profile(revision=1,serial="LB-4120",reason="Tausch am Platz")
        log=self.dossier()["records"]
        self.assertEqual([x["serial"] for x in log],["LB-4120","LB-2330"])
        self.assertEqual(log[0]["previousSerial"],"LB-2330")
        self.assertEqual(log[0]["reason"],"Tausch am Platz")

    def test_identity_site_and_handover(self):
        self.profile()
        self.assertRaises(AppError,self.dossier,site="Sued")
        self.f.device("ok",site="Sued")
        self.assertFalse(self.dossier(site="Sued")["records"])
        self.profile(site="Sued",responsible="Team Sued")
        self.assertEqual(self.dossier()["profile"]["responsible"],"Werkstatt")
        self.assertEqual(self.dossier(site="Sued")["profile"]["responsible"],"Team Sued")
        with self.assertRaises(AppError):
            self.dossier(site="Sued",user="technik")
        for kwargs in (dict(revision=False),dict(serial="\n"),dict(serial="S\t2"),
                       dict(contractor="x"*101),dict(unknown=0),dict(note=123)):
            with self.subTest(kwargs=kwargs), self.assertRaises(AppError):
                self.profile(**dict(dict(revision=1),**kwargs))

    def test_permissions_and_projection(self):
        self.profile(user="technik")
        p = self.f.plan(code="run1")
        self.report(p,user="technik")
        self.assertEqual(self.dossier(user="technik")["records"][0]["costCent"],19009)
        for role in ("service","mitglied","finanzen"):
            for action in ("asset","dossier","assign"):
                with self.assertRaises(AppError) as err:
                    self.call(action,user=role)
                self.assertEqual(err.exception.status,403)
        for view in (self.call("devices"),self.call(user="service")):
            s = json.dumps(view)
            for private in ("LB-2330","Nordservice","Markierung","costCent","Testbetrieb","Werkstatt"):
                self.assertNotIn(private,s)

    def test_cost_precision_missing_values_and_stale_device(self):
        self.profile()
        p=self.f.plan(code="run1")
        for invalid in (dict(costCent=12.50),dict(costCent=True),dict(costCent="0"),dict(costCent=-1),
                        dict(costCent=10_000_000),dict(result="unbekannt"),dict(performedBy=""),
                        dict(assetRevision=True),dict(note=" "),dict(unknown="")):
            with self.subTest(invalid=invalid), self.assertRaises(AppError):
                self.report(p,**invalid)
        self.assertFalse(self.call()["history"])
        self.profile(revision=1,serial="Nr-2",reason="Tausch")
        with self.assertRaises(AppError):
            self.report(p)
        with self.assertRaises(AppError):
            self.call("complete",id=p["id"],revision=1,note="Test",result="passed",performedBy="Team")
        self.report(p,assetRevision=2,costCent=0)
        q=self.f.plan(title="Wartung",code="run1")
        self.report(q,assetRevision=2,costCent=None,result="advisory")
        history=self.call()["history"]
        self.assertIsNone(history[0]["costCent"])
        self.assertEqual(history[1]["costCent"],0)
        self.assertEqual(self.call()["kpi"]["blocked"],0)

    def test_report_and_serial_at_completion_survive_replacement(self):
        self.profile()
        p=self.f.plan(code="run1",leadDays=10)
        before=self.f.scalar("SELECT COUNT(*) FROM fin_invoices")
        self.report(p,request_id="wartung-final-01")
        self.profile(revision=1,serial="LB-2323",reason="Austausch",contractor="Süd")
        self.assertTrue(self.report(p,request_id="wartung-final-01")["duplicate"])
        self.assertEqual(self.f.scalar("SELECT COUNT(*) FROM fin_invoices"),before)
        rec=self.call()["history"][0]
        self.assertEqual((rec["assetRevision"],rec["serial"],rec["contractor"],rec["costCent"]),
                         (1,"LB-2330","Nordservice",19009))
        self.assertEqual([r["entry"] for r in self.dossier()["records"]],["asset","report","asset"])

    def test_failed_result_blocks_once_and_passed_is_no_release(self):
        self.profile()
        for title,result in (("Uno","failed"),("Due","failed"),("Tre","passed")):
            self.report(self.f.plan(code="run1",title=title),result=result)
        self.assertEqual(self.call()["kpi"]["blocked"],1)
        rec=self.call()["history"]
        self.assertEqual(rec[1]["task_id"],rec[2]["task_id"])
        self.assertEqual(self.f.scalar("SELECT COUNT(*) FROM tasks WHERE title LIKE 'Gerät %'"),1)
        x=self.call("devices")["devices"][0]
        with self.assertRaises(AppError):
            self.call("release",code="run1",revision=x["revision"],note="Ungeprüft")
        self.f.device("ok")
        self.assertEqual(self.call()["kpi"]["blocked"],1)
        self.call("release",code="run1",revision=x["revision"]+1,note="Geprüft")
        self.assertEqual(self.call()["kpi"]["blocked"],0)
        self.assertEqual(self.call()["history"][1]["result"],"failed")

    def test_studio_result_and_legacy_note(self):
        p=self.f.plan()
        self.report(p,assetRevision=0,result="failed")
        self.assertEqual(self.f.scalar("SELECT COUNT(*) FROM tasks WHERE title LIKE 'Mangel im Studio%'"),1)
        self.assertEqual(self.call()["kpi"]["blocked"],0)
        q=self.f.plan(title="Weitere Prüfung")
        self.call("complete",id=q["id"],revision=1,note="Übergangsformat")
        record=self.call()["history"][0]
        self.assertEqual(record["result"],"recorded")
        self.assertIsNone(record["costCent"])
        self.assertNotIn("task_id",record)

    def test_deadlines_assignment_redaction_and_effective_anchor(self):
        self.profile()
        p=self.f.plan(code="run1",leadDays=3)
        for lead in (True,-1,366,1.2):
            with self.assertRaises(AppError):
                self.f.plan(code="run1",title="Weitere Prüfung",leadDays=lead)
        plan=self.call()["plans"][0]
        self.assertEqual((plan["priority"],plan["responsible"],plan["remainingDays"]),("later","Werkstatt",4))
        changed=self.call("assign",id=p["id"],revision=1,responsible="Team Ost",leadDays=4)
        self.assertEqual(self.call()["plans"][0]["priority"],"soon")
        self.assertNotIn("responsible",self.call(user="service")["plans"][0])
        with self.assertRaises(AppError):
            self.report(p)
        with sim_time("2026-12-31T23:59"):
            self.assertEqual(self.call()["plans"][0]["priority"],"today")
        with sim_time("2027-01-01T00:00"):
            self.assertEqual(self.call()["plans"][0]["priority"],"late")
            r=self.report(changed)
            self.assertEqual(r["next"],"2027-01-31")
        self.assertEqual(self.call()["plans"][0]["responsible"],"Team Ost")
        log=self.dossier()["records"]
        self.assertEqual((log[1]["entry"],log[1]["oldResponsible"]),("assign","Werkstatt"))

    def test_pagination_new_entries_do_not_shift_pages(self):
        for i in range(25):
            self.profile(revision=i,note=f"Änderung {i}")
        current = self.dossier()
        self.profile(revision=25,note="Neueste Änderung")
        older = self.dossier(before=current["before"])
        revisions = [x["revision"] for x in current["records"]+older["records"]]
        self.assertEqual(revisions,list(range(25,0,-1)))
        self.assertIsNone(older["before"])
        self.assertRaises(AppError,self.dossier,before=0)

    def test_concurrent_retries_backup_and_restart(self):
        with ThreadPoolExecutor(max_workers=4) as executor:
            results=list(executor.map(lambda i:self.profile(request_id="akte-anlage-37"),range(5)))
        self.assertEqual(sum(not x["duplicate"] for x in results),1)
        p=self.f.plan(code="run1")
        self.report(p,result="failed")
        original=self.dossier()
        copy=self.f.path.parent/"Sicherungen"/server.backup(self.f.path)
        self.profile(revision=1,note="Später")
        restore.restore_backup(self.f.path,copy)
        self.f.login()
        self.assertEqual(self.dossier(),original)
        self.assertTrue(self.profile(request_id="akte-anlage-37")["duplicate"])
        self.assertEqual(self.call()["kpi"]["blocked"],1)

    def test_failed_observation_flows_into_training(self):
        lab=test_lab3.Laboratory()
        self.addCleanup(lab.doCleanups)
        lab.setUp()
        event=lab.call()["events36"]
        lab.life("event_settings",settings=dict(event["settings"],telemetry=True),
                 revision=event["revision"],cancelArrivals=False)
        plan=lab.cmd("ops.plan",code="bike",kind="inspection",title="Probelauf",due="2026-12-27",months=0)
        lab.cmd("ops.complete",id=plan["id"],revision=1,result="failed",performedBy="Service",
                note="Kurbel blockiert",costCent=3100)
        station=next(s for s in lab.call()["training"]["stations"] if s["id"]=="bike")
        self.assertEqual((station["physical"],station["hold"],station["status"]),("ok","broken","broken"))
