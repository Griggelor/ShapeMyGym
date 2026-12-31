"""Umbauten, Zusatzkapazität und Rückkanal im lokalen Labormodus."""
import json
import unittest

from app import sim_build as build
from app.common import AppError
from tests import test_lab3
from tests.test_training35 import Studio


def command(sim, kind, sid, **extra):
    body = dict(cmd="build", action=kind, target=sid, revision=build.view(sim.game)["revision"])
    body.update(extra)
    build.action(sim.game, sim.world, sim.life, sim.emit, body)


def complete_studio():
    s = Studio()
    s.game["events36"] = dict(mode="test", wear=False)
    for sid in build.EXTRA:
        command(s, "buy", sid)
    return s


class Construction(unittest.TestCase):
    def test_existing_world_starts_unchanged_and_view_does_not_mutate(self):
        sim = Studio(n=2)
        original = json.dumps(sim.game)
        data = build.view(sim.game)
        self.assertEqual(len(sim.data()["stations"]), 9)
        self.assertEqual((data["cashCent"], data["resaleCent"]), (85000, 0))
        data["orders"]["cardio"].clear()
        self.assertEqual(json.dumps(sim.game), original)
        self.assertEqual(build.view(sim.game)["orders"]["cardio"], ["run1", "run2", "bike"])

    def test_paused_layout_and_persistent_station_identity(self):
        s = Studio(n=5)
        s.advance(12)
        before = s.data()
        command(s, "flip", "cardio")
        command(s, "left", "bike")
        s.roundtrip()
        self.assertEqual(build.view(s.game)["orders"]["cardio"], ["run1", "run2", "bike"])
        command(s, "left", "run2")
        self.assertEqual(s.station("run2")["slot"], 0)
        self.assertEqual(before["guests"], s.data()["guests"])
        for x in before["stations"]:
            now = s.station(x["id"])
            self.assertEqual(dict(x, slot=now["slot"]), now)
        for _ in range(22):
            command(s, "flip", "weights")
        data = build.view(s.game)
        self.assertEqual(len(data["journal"]), 20)
        self.assertEqual(data["revision"], 25)
        self.assertEqual(data["cashCent"], data["openingCent"])

    def test_invalid_actions_and_stale_price_are_atomic(self):
        s = Studio()
        command(s, "buy", "run3", quoteCent=-72000)
        s.advance(1440)
        before = json.dumps(s.game)
        for op, sid, extra in [
                ("buy", "run3", {}), ("buy", "bells2", {}), ("sell", "run1", {}),
                ("flip", "studio", {}), ("flip", "cardio", dict(quoteCent=0)),
                ("buy", "mat4", dict(revision=True)), ("buy", "mat4", dict(quoteCent=True)),
                ("buy", "mat4", dict(price=12)), ("buy", "mat4", dict(quoteCent=-1)),
                ("buy", "mat4", dict(revision=0)), ("left", [], {}), ("left", "mat4", {}),
                ("sell", "run3", dict(quoteCent=57600)), ("delete", "run3", {})]:
            with self.subTest(op=op, sid=sid, extra=extra), self.assertRaises(AppError):
                command(s, op, sid, **extra)
            self.assertEqual(json.dumps(s.game), before)
        s.game["running"] = True
        with self.assertRaises(AppError):
            command(s, "sell", "run3")
        self.assertEqual(len(s.log), 1)

    def test_carrying_cost_and_resale_floor(self):
        s = Studio()
        command(s, "buy", "run3")
        initial = build.view(s.game)
        self.assertEqual((initial["cashCent"], initial["resaleCent"], initial["worthCent"]),
                         (13000, 57600, 70600))
        s.advance(720)
        self.assertEqual(build.view(s.game)["operatingCent"], 300)
        self.assertEqual(build.view(s.game)["resaleCent"], 57480)
        s.advance(1440*190-720)
        self.assertEqual(build.view(s.game)["resaleCent"], 14400)
        command(s, "sell", "run3", quoteCent=14400)
        s.advance(3*1440)
        report = build.view(s.game)
        self.assertEqual(report["cashCent"], 13000+14400-190*600)
        self.assertEqual(report["worthCent"], report["cashCent"])
        self.assertEqual(report["dailyCent"], 0)
        self.assertEqual(report["operatingCent"], 190*600)

    def test_test_credit_survives_switch_to_game(self):
        s = complete_studio()
        self.assertEqual(build.view(s.game)["cashCent"], -34000)
        s.game["events36"]["mode"] = "game"
        s.roundtrip()
        command(s, "sell", "mat4")
        with self.assertRaises(AppError):
            command(s, "buy", "mat4")
        command(s, "sell", "run3")
        command(s, "sell", "bells2")
        self.assertEqual(build.view(s.game)["cashCent"], 85000-119000//5)

    def test_real_capacity_deadline_equivalence_and_retired_totals(self):
        a, b = complete_studio(), complete_studio()
        for s in a, b:
            for mid in range(1, 25):
                s.arrive(mid)
            s.sync()
            with self.assertRaises(AppError):
                command(s, "sell", "run3")
        a.advance(17)
        a.roundtrip()
        a.advance(183)
        b.advance(200, single=True)
        self.assertEqual(a.endings(), b.endings())
        self.assertEqual(a.data(), b.data())
        self.assertEqual(len(a.endings()), 24)
        self.assertEqual(len(a.data()["stations"]), 12)
        totals = a.game["season"]["totals"]
        self.assertEqual(sum(r["busyMinutes"] for r in a.data()["stations"]), totals["minutes"])
        self.assertEqual(sum(r["waitMinutes"] for r in a.data()["stations"]), totals["wait"])
        self.assertEqual(build.view(a.game)["netCent"], totals["valueCent"]-totals["costCent"])
        for sid in build.EXTRA:
            station = a.station(sid)
            self.assertGreater(station["used"], 0)
            command(a, "sell", sid)
            command(a, "buy", sid)
            self.assertEqual(a.station(sid)["busyMinutes"], 0)
            archive = next(r for r in build.view(a.game)["retired"] if r["id"] == sid)
            for key in ("used", "busyMinutes", "waitMinutes"):
                self.assertEqual(archive[key], station[key])

    def test_capacity_example_from_the_manual(self):
        baseline = Studio()
        baseline.game["events36"] = dict(mode="test", wear=False)
        for s, expected in [(baseline, (7, 614, 541, 2355)), (complete_studio(), (12, 688, 400, 4236))]:
            s.game["seed"] = 42
            for mid in range(1, 25):
                s.arrive(mid)
            s.sync()
            s.advance(200)
            totals = s.game["season"]["totals"]
            self.assertEqual(tuple(totals[k] for k in ("completed", "minutes", "wait", "valueCent")), expected)

    def test_physical_repair_does_not_release_manager_hold(self):
        for fault, create, fix in [("broken", "break", "repair"), ("dirty", "soil", "clean")]:
            s = complete_studio()
            s.act(create, "run3")
            self.assertEqual(s.station("run3")["physical"], fault)
            with self.assertRaises(AppError):
                command(s, "sell", "run3")
            s.life["safetyHolds"] = {"run3":fault}
            s.act(fix, "run3")
            s.roundtrip()
            r = s.station("run3")
            self.assertEqual((r["physical"], r["status"], r["hold"], r["blocked"]), ("ok", fault, fault, 0))
            with self.assertRaises(AppError):
                s.act(fix, "run3")
            with self.assertRaises(AppError):
                command(s, "sell", "run3")
            s.life["safetyHolds"].clear()
            self.assertEqual(s.station("run3")["status"], "free")
            command(s, "sell", "run3")

    def test_deny_sale_while_coach_missing(self):
        s = complete_studio()
        s.life["cases"].append(dict(id=31, kind="coach", due=15))
        self.assertEqual(s.station("mat4")["incident"], 31)
        with self.assertRaises(AppError):
            command(s, "sell", "mat4")

    def test_wear_can_be_deactivated_independently(self):
        for wear in True, False:
            s = Studio(n=1)
            s.game["events36"] = dict(wear=wear)
            s.life.update(automatic=True, rate=1)
            for row in s.game["training"]["stations"].values():
                row["used"] = 8
            s.advance(150)
            self.assertGreater(len(s.endings()), 0)
            self.assertEqual(any(e == "training.fault" for e,_ in s.log), wear)

    def test_service_idempotence_persistence_and_separate_accounts(self):
        f = test_lab3.Laboratory()
        self.addCleanup(f.doCleanups)
        f.setUp()
        invoices = f.call("state")["finance"]["invoices"]
        order = dict(cmd="build", action="buy", target="run3", revision=0,
                     request_id="studio-ausbau-0001", quoteCent=-72000)
        with self.assertRaises(AppError):
            f.call("sim.life", token=f.login("service"), **order)
        before = f.call("sim.life", **order)
        f.launch()
        copy = f.call("sim.life", **order)
        self.assertEqual(len(copy["training"]["stations"]), 10)
        self.assertEqual(before["build"], copy["build"])
        self.assertEqual(copy["build"]["cashCent"], 13000)
        self.assertEqual(f.call("state")["finance"]["invoices"], invoices)
        remote = f.call(site="Sued")
        self.assertEqual(len(remote["training"]["stations"]), 9)
        self.assertEqual(remote["build"]["revision"], 0)
        f.call("sim.life", site="Sued", **dict(order, target="mat4", quoteCent=-12000))
        self.assertEqual(f.call(site="Sued")["build"]["cashCent"], 73000)
        self.assertEqual(f.call()["build"], copy["build"])
        with self.assertRaises(AppError):
            f.call("sim.life", **dict(order, target="mat4"))
        with self.assertRaises(AppError):
            f.call("sim.life", **dict(order, request_id="studio-ausbau-0002"))
