"""Fachgrenze zwischen manuell geplanten Tests, Spielautomatik und dem Betriebsbereich."""
import unittest
from app.common import AppError
from tests import test_lab3


class EventProfiles(unittest.TestCase):
    def setUp(self):
        fixture = self.f = test_lab3.Laboratory()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()

    def model(self):
        return self.f.call()["events36"]

    def profile(self, **kw):
        cfg = self.model()
        values = dict(cfg["settings"], visits=0, automatic=False, pilot=False, mode="test", seed=42)
        values.update(kw)
        return self.f.cmd("sim.life", cmd="event_settings", revision=cfg["revision"],
                          settings=values, cancelArrivals=True)

    def advance(self, minutes):
        return self.f.cmd("sim.play", cmd="advance", minutes=minutes)

    def fire(self, kind, minutes=0, category="mail", **kw):
        return self.f.cmd("sim.life", cmd="event_fire", type=category, kind=kind, delay=minutes, **kw)

    def test_isolation_validation_and_compare_and_swap(self):
        old = self.model()
        self.assertTrue(old["supported"])
        for bad in (dict(letters=["trial","trial"]), dict(perDay=1,letters=[]), dict(scenes=["??"]),
                    dict(telemetry=1), dict(extra=0), dict(faults=[{}]), dict(seed=True), dict(perDay=True)):
            with self.subTest(bad=bad), self.assertRaises(AppError):
                self.profile(**bad)
        self.assertEqual(self.model(),old)
        self.f.play("settings",settings={"visits":33})
        with self.assertRaises(AppError):
            self.f.cmd("sim.life",cmd="event_settings",revision=old["revision"],
                       settings=old["settings"],cancelArrivals=False)
        self.profile(scenes=[])
        self.assertEqual(self.model()["settings"]["scenes"],[])
        self.assertNotEqual(self.f.call(site="Sued")["events36"]["settings"]["scenes"],[])
        with self.assertRaises(AppError):
            self.fire("cancel",token=self.f.login("service"))

    def test_scheduled_jobs_are_exact_idempotent_and_durable(self):
        self.profile(letters=[],scenes=[],reviews=False)
        self.fire("payment",5,request_id="event-probe-0001")
        self.fire("payment",5,request_id="event-probe-0001")
        self.fire("trial",4)
        self.fire("cancel",5)
        q = self.model()["queue"]
        self.assertEqual([x["due"] for x in q],[4,5,5])
        self.f.life("event_cancel",seq=q[0]["seq"])
        with self.assertRaises(AppError):
            self.f.life("event_cancel",seq=q[0]["seq"])
        self.assertEqual(self.advance(4)["events36"]["elapsed"],4)
        self.assertEqual(self.f.call("ops.view")["mailTotal"],0)
        self.f.launch()
        out = self.advance(1)["events36"]
        self.assertEqual([x["kind"] for x in out["receipts"][:2]],["cancel","payment"])
        self.assertFalse(out["queue"])
        self.f.launch()
        self.advance(10)
        self.assertEqual(self.f.call("ops.view")["mailTotal"],2)
        self.assertEqual(self.f.call("ops.view",site="Sued")["mailTotal"],0)

    def test_same_profile_mails_skip_no_slot_across_two_days(self):
        self.profile(perDay=3,letters=["trial"],faults=[],scenes=[])
        self.advance(59)
        self.assertFalse(self.f.call("ops.view")["mail"])
        self.advance(1)
        self.f.launch()
        self.advance(24*60)
        view=self.f.call("ops.view")
        self.assertEqual(view["mailTotal"],4)
        self.assertTrue(all(not x["matches"] and "Probetraining" in x["subject"] for x in view["mail"]))
        self.assertFalse(self.f.call()["life"]["cases"])
        self.assertEqual(self.f.call()["game"]["counts"]["visits"],0)

    def test_no_spontaneous_scenes_when_all_disabled_manual_still_works(self):
        self.profile(automatic=True,rate=100,scenes=[],wear=False,reviews=False,followRate=100)
        self.f.life("settings",settings={"unstaffed":True})
        self.f.life("wave",count=4)
        life=self.advance(60)["life"]
        self.assertFalse(life["cases"])
        self.assertFalse(life["reviews"])
        self.fire("machine",category="scene")
        self.assertEqual(self.f.call()["life"]["cases"][0]["kind"],"machine")

    def test_weighted_pool_obeys_single_selection(self):
        self.profile(automatic=True,rate=100,scenes=["machine"],wear=False,reviews=False)
        state=self.advance(60)
        self.assertEqual([x["kind"] for x in state["life"]["cases"]],["machine"])

    def test_device_lifecycle_and_disconnect(self):
        self.profile(telemetry=True)
        station=lambda: next(x for x in self.f.call()["training"]["stations"] if x["id"]=="bike")
        device=lambda: next(x for x in self.f.call("ops.devices")["devices"] if x["code"]=="bike")
        self.assertEqual(len(self.f.call("ops.devices")["devices"]),9)
        self.f.life("training",target="bike",intervention="break")
        self.f.life("training",target="bike",intervention="repair")
        self.assertEqual((device()["status"],station()["physical"],station()["status"]),("broken","ok","broken"))
        self.f.launch()
        self.profile(telemetry=False)
        self.assertFalse(station()["hold"])
        self.assertEqual(device()["status"],"broken")
        self.profile(telemetry=True)
        self.assertEqual(station()["hold"],"broken")
        full=next(x for x in self.f.call("ops.view")["devices"] if x["code"]=="bike")
        self.f.cmd("ops.release",code="bike",revision=full["revision"],note="Prüfung abgeschlossen")
        self.assertEqual(station()["status"],"free")
        self.assertFalse(self.f.call("ops.devices",site="Sued")["devices"])

    def test_inventory_mismatch_rolls_back_configuration(self):
        self.f.cmd("ops.signal",code="bike",name="Fremdes Gerät",status="offline")
        before=self.model()
        with self.assertRaises(AppError):
            self.profile(telemetry=True)
        self.assertEqual(self.model(),before)
        self.assertEqual(len(self.f.call("ops.devices")["devices"]),1)

    def test_limited_queue_and_unknown_triggers(self):
        for kind,n in [("cancel",10081),("trial",True),("bad",0),("pause",-1)]:
            with self.assertRaises(AppError):
                self.fire(kind,n)
        for i in range(32):
            self.fire("trial",i+1)
        with self.assertRaises(AppError):
            self.fire("trial",4)
        self.assertEqual(len(self.model()["queue"]),32)
        self.assertEqual(len(self.advance(33)["events36"]["queue"]),0)
        self.assertEqual(self.f.call("ops.view")["mailTotal"],32)


    def test_unregistered_counted_without_an_access_event_and_stops_cleanly(self):
        self.profile(counter=True)
        self.fire("intruder",category="scene")
        baseline=self.f.call("ops.view")["kpi"]["entries"]
        self.advance(4)
        self.profile(counter=False)
        self.advance(1)
        kpi=self.f.call("ops.view")["kpi"]
        self.assertEqual(kpi["entries"],baseline)
        self.assertEqual(kpi["occupancy"]["minutes"],4)
        self.assertEqual(kpi["occupancy"]["peopleMinutes"],4)
        self.assertEqual(kpi["occupancy"]["peak"],1)

    def test_missing_coach_is_not_a_physical_defect(self):
        self.profile(telemetry=True)
        self.fire("coach",category="scene")
        self.assertEqual(self.f.call("ops.view")["kpi"]["blocked"],0)
        self.assertTrue(all(x["incident"] for x in self.f.call()["training"]["stations"]
                            if x["id"].startswith("mat")))


    def test_examples_can_be_used_together(self):
        import json
        from pathlib import Path
        folder = Path(__file__).resolve().parents[1] / "Beispiele"
        example = json.loads((folder/"Post-und-Geraete.json").read_text(encoding="utf-8"))
        self.assertEqual(example["format"],"studio.events/1")
        self.f.life("event_settings",revision=self.model()["revision"],cancelArrivals=True,
                    settings=example["settings"])
        msg = self.f.cmd("ops.mail",eml=(folder/"Laufband.eml").read_text(encoding="utf-8"))
        self.f.cmd("ops.triage",id=msg["id"],category="device",code="run1")
        self.assertEqual(self.f.call("ops.view")["mail"][0]["code"],"run1")
        end = self.advance(24*60)
        self.assertEqual(end["events36"]["settings"],example["settings"])
        k = self.f.call("ops.view")["kpi"]
        self.assertEqual(k["occupancy"]["minutes"],1440)
        self.assertEqual(k["mails"],3)
