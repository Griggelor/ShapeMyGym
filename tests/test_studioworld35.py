"""Durchgängige Proben mit getrennter Welt-, Verwaltungs- und Partnerdatenbank."""
import json
import unittest
from app.common import AppError
from tests import test_lab3


class Studiowelt(unittest.TestCase):
    def fresh(self):
        f = test_lab3.Laboratory()
        self.addCleanup(f.doCleanups)
        f.setUp()
        f.play("settings", settings=dict(visits=0, seed=42, incidentRate=0, pilot=False, speed=1))
        f.life("settings", settings=dict(automatic=True, social=True, rate=0))
        return f

    def group(self, f, **kw):
        return f.cmd("sim.life", cmd="wave", count=10, **kw)

    def act(self, f, intervention, target, **kw):
        return f.cmd("sim.life", cmd="training", intervention=intervention, target=target, **kw)

    def consistent(self, s):
        t = s["training"]
        guests = {g["member_id"]:g for g in t["guests"]}
        self.assertEqual(len(guests), len(t["guests"]))
        self.assertEqual(set(guests), {g["member_id"] for g in s["inside"]})
        self.assertEqual(s["game"]["at"], t["at"])
        occupied = []
        for st in t["stations"]:
            mid = st["member_id"]
            if mid is not None:
                self.assertEqual(st["status"], "busy")
                self.assertEqual(guests[mid]["station"], st["id"])
                occupied.append(mid)
            for waiting in st["queue"]:
                self.assertEqual(guests[waiting]["phase"], "wait")
        self.assertCountEqual(occupied, [k for k,g in guests.items() if g["phase"] in ("train","course")])

    def test_wave_repeated_command_restart_and_trace(self):
        f = self.fresh()
        kw = {"request_id":"studiowelt-wave-310"}
        s = self.group(f, **kw)
        self.consistent(s)
        self.assertGreaterEqual(len(s["training"]["guests"]), 8)
        self.assertEqual(s["game"]["counts"]["visits"], 10)
        self.assertEqual(self.group(f, **kw)["training"], s["training"])
        with self.assertRaises(AppError):
            f.cmd("sim.life", cmd="wave", count=4, **kw)
        f.launch()
        self.assertEqual(self.group(f, **kw)["training"], s["training"])
        self.assertFalse(f.call(site="Sued")["training"]["guests"])
        log = json.dumps(f.call("sim.trace"), ensure_ascii=False)
        self.assertIn("training.wave", log)
        for g in s["training"]["guests"]:
            self.assertNotIn(g["name"], log)

    def test_support_maintenance_kept_out_of_invoices(self):
        f = self.fresh()
        s = self.group(f)
        invoices = f.call("state")["finance"]["invoices"]
        st = next(x for x in s["training"]["stations"] if x["status"]=="busy")
        mid = st["member_id"]
        change = self.act(f, "encourage", mid, request_id="training-support-1")
        item = lambda u: next(g for g in u["training"]["guests"] if g["member_id"]==mid)
        self.assertGreater(item(change)["motivation"], item(s)["motivation"])
        self.assertEqual(change["season"], self.act(f, "encourage", mid, request_id="training-support-1")["season"])
        with self.assertRaises(AppError):
            self.act(f, "encourage", mid)
        for action, expected in (("break","broken"),("repair","free"),("soil","dirty"),("clean","free")):
            r = self.act(f, action, st["id"])
            self.consistent(r)
            device = next(x for x in r["training"]["stations"] if x["id"]==st["id"])
            self.assertEqual(device["status"], expected)
        self.assertGreater(r["season"]["costCent"], change["season"]["costCent"])
        self.assertEqual(invoices, f.call("state")["finance"]["invoices"])
        self.assertFalse("training" in f.call("state"))

    def test_fast_forward_matches_incremental_steps(self):
        def run(steps):
            f = self.fresh()
            self.group(f)
            out = []
            for n in steps:
                s = f.cmd("sim.play", cmd="advance", minutes=n)
                self.consistent(s)
                if s["training"]["elapsed"] in (60, 200):
                    out.append((s["training"], s["season"], s["game"]["counts"]))
            self.assertEqual(len(out), 2)
            self.assertEqual(len(s["inside"]), 0)
            self.assertEqual(s["season"]["total"], s["game"]["counts"]["granted"])
            return out
        self.assertEqual(run([40, 140]), run([5]*36))

    def test_legacy_visit_remains_manual_until_opt_in(self):
        f = self.fresh()
        f.act("visit", contract_id=6)
        f.play("advance", minutes=1440)
        s = f.call()
        self.consistent(s)
        guest, = s["training"]["guests"]
        self.assertFalse(guest["auto"])
        self.assertEqual(s["season"]["total"], 0)
        r = self.act(f, "auto", guest["member_id"])
        self.assertTrue(r["training"]["guests"][0]["auto"])
        f.play("advance", minutes=180)
        self.assertFalse(f.call()["inside"])
        self.assertEqual(f.call()["season"]["total"], 1)

    def test_permissions_unstaffed_and_invalid_target(self):
        f = self.fresh()
        with self.assertRaises(AppError):
            self.group(f, token=f.login("service"))
        for bad in (True, 5, "4", 10000):
            with self.assertRaises(AppError):
                f.cmd("sim.life", cmd="wave", count=bad)
        f.life("settings", settings=dict(unstaffed=True))
        s = self.group(f)
        mid = s["inside"][0]["member_id"]
        for op, target in (("encourage",mid),("rest",mid),("redirect",mid),("clean","xyz"),("break",[])):
            with self.assertRaises(AppError):
                self.act(f, op, target)
        self.assertEqual(s["season"], f.call()["season"])

    def test_pre35_autonomous_visits_continue_until_taken_over(self):
        from tests.test_partner_https import replace
        from app import lab, sim_engine
        f = self.fresh()
        # Die frühere Steuerung plant drei einzelne Termine je Gast.
        with replace(lab.World, "visit_plan", sim_engine.Game.visit_plan):
            old = self.group(f)
        self.assertTrue(all(g["legacy"] for g in old["training"]["guests"]))
        mid = old["inside"][-1]["member_id"]
        f.launch()
        f.act("move", member_id=mid, zone="course")
        f.play("advance", minutes=130)
        r = f.call()
        self.assertEqual(len(r["inside"]), 1)
        self.assertEqual(r["inside"][0]["member_id"], mid)
        self.assertEqual(r["inside"][0]["zone"], "course")
        self.assertFalse(r["training"]["guests"][0]["legacy"])
        self.assertFalse(r["season"]["total"])

    def test_aggregate_queue_and_routes_across_reload(self):
        f = self.fresh()
        self.group(f)
        s = f.cmd("sim.play", cmd="advance", minutes=15)
        self.assertTrue(any(g["route"] for g in s["training"]["guests"]))
        self.assertEqual(sum(g["wait"] for g in s["training"]["guests"]),
                         sum(d["waitMinutes"] for d in s["training"]["stations"]))
        self.assertTrue(all(len(g["route"])<=16 for g in s["training"]["guests"]))
        f.launch()
        self.assertEqual(f.call()["training"], s["training"])
        f.play("advance", minutes=180)
        s = f.call()
        self.assertGreater(sum(d["waitMinutes"] for d in s["training"]["stations"]), 0)
        self.assertEqual(sum(d["busyMinutes"] for d in s["training"]["stations"]), s["season"]["minutes"])
