"""Reparatur, Zustandswechsel und Freigabe mit temporären Verwaltungsbeständen."""
from concurrent.futures import ThreadPoolExecutor
import json
import unittest

from app import operations, server
from app.common import berlin, sim_time, AppError
from tests import test_operations36, test_lab3
import restore


class Repairs(unittest.TestCase):
    def setUp(self):
        fixture = self.f = test_operations36.Operations()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        self.call = fixture.call
        fixture.device()
        self.task = self.device()["task_id"]

    def device(self,**kwargs):
        return self.call(**kwargs)["devices"][0]

    def assign(self,**kwargs):
        args = dict(step="assign",code="run1",task_id=self.task,deviceRevision=1,assetRevision=0,
                    contractor="Nord Service",due="2026-12-29",note="Schalter prüfen")
        return self.call("repair",**dict(args,**kwargs))

    def step(self,order,step="report",**kwargs):
        args = dict(code="run1",step=step,id=order["id"],revision=order["revision"],
                    deviceRevision=order["deviceRevision"],note="Prüfvermerk")
        if step=="report":
            args["proof"]="Werkstatt-1"
        return self.call("repair",**dict(args,**kwargs))

    def history(self,**kwargs):
        result = self.f.app.request(self.f.users["admin"],"ops.dossier",
                                    dict(_site="Nord",code="run1",**kwargs))
        return result["records"]

    def test_calendar_and_verified_acceptance(self):
        ordered = self.assign()
        device = self.device()
        self.assertEqual(self.task,device["task_id"])
        self.assertEqual(device["repair"]["state"],"assigned")
        due, = [x for x in self.call(user="technik")["calendar"] if x["kind"]=="repair"]
        self.assertEqual((due["date"],due["id"]),("2026-12-29",ordered["id"]))
        positive = self.f.device("ok")
        reported = self.step(ordered,deviceRevision=positive["revision"])
        self.assertEqual(self.device()["status"],"broken")
        self.assertEqual(self.device()["reported"],"ok")
        self.assertRaises(AppError,self.call,"release",code="run1",revision=2,inspected=True,note="Ausweichen")
        self.assertRaises(AppError,self.step,reported,"accept",inspected=1)
        result = self.step(reported,"accept",inspected=True,user="technik",note="Interner Nachweis")
        self.assertEqual((result["revision"],result["deviceRevision"],result["state"]),(3,3,"accepted"))
        self.assertEqual(self.device()["status"],"ok")
        self.assertIsNone(self.device()["task_id"])
        self.assertNotIn("repair",self.device())
        self.assertFalse(any(x["kind"]=="repair" for x in self.call()["calendar"]))
        self.assertNotIn("Interner Nachweis",json.dumps(self.call(user="service")))
        self.assertEqual(self.f.scalar(f"SELECT status FROM tasks WHERE id={self.task}"),"Erledigt")
        logs = self.history()
        self.assertEqual([x["step"] for x in logs],["accept","report","assign"])
        self.assertEqual(logs[0]["actor"],"technik")
        self.assertEqual(logs[0]["proof"],"Werkstatt-1")
        self.assertEqual(self.f.scalar("SELECT COUNT(*) FROM audit WHERE detail LIKE '%Werkstatt-1%'"),0)

    def test_actor_and_site_authorization(self):
        for name in ("service","mitglied","finanzen","team2"):
            with self.subTest(user=name),self.assertRaises(AppError):
                self.assign(user=name)
        job = self.assign(user="technik")
        r = self.step(job,user="technik")
        self.assertEqual(self.device(user="technik")["repair"]["proof"],"Werkstatt-1")
        for payload in (self.call(user="service"),self.call("devices"),self.call(site="Sued")):
            msg = json.dumps(payload)
            self.assertNotIn("Nord Service",msg)
            self.assertNotIn("Werkstatt-1",msg)
            self.assertNotIn('"repair"',msg)
        self.f.device(site="Sued")
        self.assertRaises(AppError,self.assign,site="Sued")
        self.assertRaises(AppError,self.step,r,"accept",site="Sued",inspected=True)
        self.assertEqual(self.device()["repair"]["revision"],2)
        self.assertNotIn("repair",self.device(site="Sued"))

    def test_malformed_requests_do_not_change_asset(self):
        for bad in (dict(task_id=True),dict(assetRevision=-1),dict(deviceRevision=True),
                    dict(contractor=" "),dict(note=""),dict(due="2026-12-26"),
                    dict(due="2026-13-30"),dict(proof="zu früh"),dict(step=[])):
            with self.subTest(bad=bad),self.assertRaises(AppError):
                self.assign(**bad)
        job = self.assign()
        for bad in (dict(proof=" "),dict(proof="A\nB"),dict(id=True),dict(inspected=True),dict(revision=0)):
            with self.subTest(bad=bad),self.assertRaises(AppError):
                self.step(job,**bad)
        self.assertRaises(AppError,self.step,job,"accept",inspected=True)
        self.assertRaises(AppError,self.step,job,"rework")
        self.assertEqual(len(self.history()),1)

    def test_revision_on_site_and_serial_replacement(self):
        self.call("asset",code="run1",revision=0,responsible="Technik",serial="LB-1")
        self.assertRaises(AppError,self.assign)
        order = self.assign(assetRevision=1)
        self.assertRaises(AppError,self.call,"asset",code="run1",revision=1,responsible="Technik",
                          serial="LB-2",reason="Tausch")
        self.call("asset",code="run1",revision=1,responsible="Spätschicht",serial="LB-1")
        report = self.step(order)
        self.step(report,"accept",inspected=True)
        self.call("asset",code="run1",revision=2,responsible="Technik",serial="LB-2",reason="Tausch")
        jobs = [x for x in self.history() if x["entry"]=="repair"]
        self.assertEqual([(x["serial"],x["assetRevision"]) for x in jobs],[("LB-1",1)]*3)

    def test_no_order_for_available_or_unknown_device(self):
        self.assertRaises(AppError,self.assign,code="run2")
        self.call("release",code="run1",revision=1,inspected=True,note="Geprüft")
        self.assertRaises(AppError,self.assign,deviceRevision=2)
        self.assertEqual(self.history(),[])

    def test_rework_needs_fresh_proof(self):
        report = self.step(self.assign())
        job = self.step(report,"rework",note="Kontaktschwäche")
        self.assertEqual(job["state"],"rework")
        self.assertRaises(AppError,self.step,job,"accept",inspected=True)
        self.assertRaises(AppError,self.step,job,proof=" werkstatt-1 ")
        self.assertRaises(AppError,self.step,report,"accept",inspected=True)
        report = self.step(job,proof="Werkstatt-2")
        self.step(report,"accept",inspected=True)
        self.assertEqual([r["revision"] for r in self.history()],[5,4,3,2,1])
        self.assertEqual([r["proof"] for r in self.history() if r["step"]=="report"],
                         ["Werkstatt-2","Werkstatt-1"])

    def test_new_fault_after_report_reopens_once(self):
        order = self.assign()
        self.f.device("ok",request_id="alte-meldung-0001")
        self.assertRaises(AppError,self.step,order)
        r = self.step(order,deviceRevision=2)
        self.f.device("broken",request_id="neuer-fehler-0001")
        self.assertTrue(self.f.device("broken",request_id="neuer-fehler-0001")["duplicate"])
        self.assertTrue(self.f.device("ok",request_id="alte-meldung-0001")["duplicate"])
        self.assertEqual(self.device()["reported"],"broken")
        self.assertEqual(self.device()["repair"]["state"],"rework")
        self.assertRaises(AppError,self.step,r,"accept",deviceRevision=3,inspected=True)
        self.f.device("ok")
        job = self.device()["repair"]
        self.assertEqual(self.task,self.device()["task_id"])
        self.assertEqual(job["revision"],3)
        self.assertEqual(self.history()[0]["step"],"fault")
        second = self.step(job,deviceRevision=4,proof="Werkstatt-2")
        self.step(second,"accept",inspected=True)
        self.assertEqual(self.device()["status"],"ok")

    def test_failed_calendar_inspection_reopens_pending_acceptance(self):
        self.step(self.assign())
        plan = self.f.plan(code="run1")
        self.call("complete",id=plan["id"],revision=1,result="failed",performedBy="Prüfdienst",note="Befund")
        self.assertEqual(self.device()["repair"]["state"],"rework")
        self.assertEqual(self.device()["task_id"],self.task)
        self.assertEqual(self.history()[0]["step"],"fault")

    def test_cancel_keeps_task_and_hold(self):
        job = self.assign()
        self.assertRaises(AppError,self.step,job,"cancel")
        self.step(job,"cancel",confirmed=True,note="Lieferant ausgefallen")
        self.assertNotIn("repair",self.device())
        self.assertEqual(self.device()["status"],"broken")
        self.assertEqual(self.device()["task_id"],self.task)
        other = self.assign(contractor="Ersatzteam")
        self.assertNotEqual(job["id"],other["id"])
        self.assertRaises(AppError,self.step,job)
        self.assertEqual(self.history()[1]["step"],"cancel")

    def test_repeated_delivery_restart_new_fault(self):
        receipt = self.assign(request_id="auftrag-neu-0001")
        report = self.step(receipt,request_id="bericht-neu-0001")
        self.step(report,"accept",inspected=True,request_id="abnahme-neu-0001")
        self.f.login()
        self.f.device()
        later = self.device()
        self.assertNotEqual(later["task_id"],self.task)
        self.assertTrue(self.assign(request_id="auftrag-neu-0001")["duplicate"])
        self.assertTrue(self.step(receipt,request_id="bericht-neu-0001")["duplicate"])
        self.assertTrue(self.step(report,"accept",inspected=True,request_id="abnahme-neu-0001")["duplicate"])
        self.assertRaises(AppError,self.step,report,"accept",inspected=True,request_id="abnahme-neu-0001",user="technik")
        self.assertRaises(AppError,self.assign,request_id="auftrag-neu-0001",contractor="Anderer Dienstleister")
        self.assertEqual(self.device(),later)
        self.assertEqual(self.device()["status"],"broken")
        self.assertRaises(AppError,self.assign,deviceRevision=3)
        new = self.assign(deviceRevision=3,task_id=later["task_id"])
        self.assertRaises(AppError,self.step,new)
        self.assertNotEqual(receipt["id"],new["id"])

    def test_concurrent_assignments_and_reports(self):
        # Die Geschäftsuhr ist pro Thread lokal. Alle Beteiligten bearbeiten
        # denselben Auftrag vor seiner Frist, unabhängig vom Datum des Testhosts.
        start = berlin()
        def attempt(i):
            with sim_time(start.isoformat(), fold=start.fold):
                try:
                    return self.assign(request_id=f"parallel-job-38-{i}")
                except AppError:
                    return None

        def reply(_):
            with sim_time(start.isoformat(), fold=start.fold):
                return self.step(jobs[0],request_id="wiederholung-38")
        with ThreadPoolExecutor(4) as pool:
            jobs = list(filter(None,pool.map(attempt,range(5))))
            self.assertEqual(len(jobs),1)
            replies = list(pool.map(reply,range(5)))
        self.assertEqual(sum(not x["duplicate"] for x in replies),1)
        self.assertEqual(len(self.history()),2)

    def test_repair_backup_restore_and_replay(self):
        job = self.assign()
        report = self.step(job,request_id="testbericht-38")
        backup = self.f.path.parent/"Sicherungen"/server.backup(self.f.path)
        self.step(report,"accept",inspected=True)
        restore.restore_backup(self.f.path,backup)
        self.f.login()
        self.assertTrue(self.step(job,request_id="testbericht-38")["duplicate"])
        self.assertEqual(self.device()["repair"]["state"],"reported")
        self.assertEqual(self.device()["status"],"broken")
        self.assertEqual(len(self.history()),2)

    def test_atomic_acceptance_rollback(self):
        report = self.step(self.assign())
        with test_lab3.injected_failure(operations,"_finish_task",RuntimeError):
            self.assertRaises(RuntimeError,self.step,report,"accept",inspected=True,request_id="abnahme-38-neu")
        self.assertEqual(self.device()["repair"]["state"],"reported")
        self.assertEqual(len(self.history()),2)
        self.assertEqual(self.device()["status"],"broken")
        self.assertFalse(self.step(report,"accept",inspected=True,request_id="abnahme-38-neu")["duplicate"])

    def test_deadline_and_fold_in_berlin(self):
        with sim_time("2026-10-25T02:25",fold=0):
            order = self.assign(due="2026-11-02")
            self.assertFalse(any(x["kind"]=="repair" for x in self.call()["calendar"]))
            self.assertTrue(any(x["kind"]=="repair" for x in self.call(month="2026-11")["calendar"]))
        with sim_time("2026-10-25T02:25",fold=1):
            self.step(order)
        self.assertEqual([r["fold"] for r in self.history()],[1,0])

    def test_approval_reaches_connected_training_place(self):
        lab = test_lab3.Laboratory()
        self.addCleanup(lab.doCleanups)
        lab.setUp()
        event = lab.call()["events36"]
        lab.life("event_settings",settings=dict(event["settings"],telemetry=True),
                 revision=event["revision"],cancelArrivals=False)
        lab.cmd("ops.signal",code="bike",status="broken")
        machine = next(x for x in lab.call("ops.view")["devices"] if x["code"]=="bike")
        base = dict(code="bike",deviceRevision=machine["revision"],note="Prüfung")
        job = lab.cmd("ops.repair",**base,step="assign",assetRevision=0,task_id=machine["task_id"],
                      contractor="Testservice",due="2026-12-28")
        report = lab.cmd("ops.repair",**base,step="report",id=job["id"],revision=1,proof="NS-102")
        def station():
            return next(s for s in lab.call()["training"]["stations"] if s["id"]=="bike")
        self.assertEqual(station()["hold"],"broken")
        lab.cmd("ops.repair",**base,step="accept",id=job["id"],revision=report["revision"],inspected=True)
        self.assertFalse(station()["hold"])


if __name__=="__main__":
    unittest.main()
