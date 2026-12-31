"""Besuchsverläufe ohne Manager, Außenkontakte oder persistente Testdaten."""
from datetime import datetime, timedelta
import json
import unittest

from app import sim_engine, sim_life, sim_training as floor, simulator, sim_season
from app.common import sim_time, AppError


class Studio:
    def __init__(self, *, n=0, site="Nord", social=False, at="2026-12-27T09:00"):
        self.world = dict(site=site, device={}, inside=[], config=simulator.DEFAULT.copy(), goals=[], events=[], seq=0)
        self.game = dict(sim_engine.initial(), at=at, life=dict(sim_life.initial(), social=social))
        self.start = datetime.fromisoformat(at)
        self.log = []
        for mid in range(1, n+1):
            self.arrive(mid)
        self.sync()

    def arrive(self, mid, auto=True, trip=None):
        self.world["inside"].append(dict(name=f"Test {mid}", member_id=mid, contract_id=mid+10,
                                         zone="desk", locker=None, trip=mid if trip is None else trip,
                                         workout=auto, kind="wellpass" if mid%2 else "monthly"))

    @property
    def life(self):
        return self.game["life"]

    def emit(self, event, data):
        self.log.append((event, data))
        if event == "training.end":
            sim_season.finish(self.game, data, self.emit)

    def sync(self):
        with sim_time(self.game["at"], self.game["elapsed"]*60):
            floor.sync(self.game, self.world, self.life, self.emit)

    def advance(self, minutes, single=False):
        stop = self.game["elapsed"] + minutes
        while self.game["elapsed"] < stop:
            tick = self.game["elapsed"]+1 if single else min([stop] + floor.deadlines(self.game))
            self.game.update(at=(self.start + timedelta(minutes=tick)).isoformat(timespec="minutes"),
                             elapsed=tick)
            self.sync()

    def act(self, op, target):
        with sim_time(self.game["at"], self.game["elapsed"]*60):
            floor.action(self.game, self.world, self.life, self.emit, op, target)

    def data(self):
        return floor.view(self.game, self.world, self.life)

    def guest(self, mid):
        return next(g for g in self.data()["guests"] if g["member_id"] == mid)

    def station(self, sid):
        return next(g for g in self.data()["stations"] if g["id"] == sid)

    def endings(self):
        return [v for k, v in self.log if k == "training.end"]

    def roundtrip(self):
        self.game, self.world = json.loads(json.dumps([self.game, self.world]))


class TrainingTests(unittest.TestCase):
    def assert_floor(self, sim):
        view = sim.data()
        guests = {g["member_id"]:g for g in view["guests"]}
        self.assertEqual(len(guests), len(view["guests"]))
        self.assertEqual(set(guests), {p["member_id"] for p in sim.world["inside"]})
        for person in sim.world["inside"]:
            self.assertEqual(guests[person["member_id"]]["zone"], person["zone"])
        slots = [p["locker"] for p in sim.world["inside"] if p["locker"]]
        self.assertEqual(len(slots), len(set(slots)))
        self.assertLessEqual(len(slots), sim.world["config"]["lockerCount"])
        reserved, queued = [], []
        for st in view["stations"]:
            mid = st["member_id"]
            if mid is not None:
                reserved.append(mid)
                self.assertEqual(st["status"], "busy")
                self.assertIn(guests[mid]["phase"], floor.TRAIN)
                self.assertEqual(guests[mid]["station"], st["id"])
                self.assertEqual(guests[mid]["zone"], st["zone"])
            for p in st["queue"]:
                queued.append(p)
                self.assertEqual(guests[p]["phase"], "wait")
                self.assertEqual(guests[p]["station"], st["id"])
        self.assertCountEqual(reserved, [k for k,g in guests.items() if g["phase"] in floor.TRAIN])
        self.assertCountEqual(queued, [k for k,g in guests.items() if g["phase"]=="wait"])
        self.assertTrue(all(d>view["elapsed"] for d in floor.deadlines(sim.game)))
        for g in guests.values():
            self.assertTrue(0 <= g["motivation"] <= 100)
            self.assertLessEqual(g["wait"]+g["minutes"], g["elapsed"])
            if g["phase"] == "chat":
                other = guests[g["partner"]]
                self.assertEqual((other["phase"], other["zone"], other["partner"]),
                                 ("chat", g["zone"], g["member_id"]))

    def test_visit_and_locker_lifecycle(self):
        s = Studio(n=1)
        self.assertEqual(s.guest(1)["phase"], "entry")
        s.advance(2)
        self.assertEqual(s.guest(1)["phase"], "change")
        self.assertEqual(s.world["inside"][0]["locker"], 1)
        stages = set()
        for _ in range(125):
            if not s.world["inside"]:
                break
            self.assert_floor(s)
            stages.add(s.guest(1)["phase"])
            s.advance(1)
        self.assertFalse(s.world["inside"])
        self.assertTrue({"walk", "train", "rest", "change", "leave"}.issubset(stages))
        self.assertEqual([x["reason"] for x in s.endings()], ["complete"])
        self.assertTrue(s.endings()[0]["minutes"] > 15)
        self.assertEqual(s.world["events"][0]["action"], "exit")
        self.assertIn("move", s.world["goals"])
        self.assertIn("exit", s.world["goals"])

    def test_discrete_deadlines_equal_each_minute_and_reload(self):
        a, b = [Studio(n=16, social=True) for _ in range(2)]
        for s in (a, b):
            s.world["config"]["lockerCount"] = 4
        for minutes in (10, 4, 17, 48, 77):
            a.advance(minutes)
            b.advance(minutes, single=True)
            b.roundtrip()
            b.sync()
            self.assertEqual(a.game, b.game)
            self.assertEqual(a.log, b.log)
            self.assertEqual(a.world, b.world)
        self.assertEqual(len(a.endings()), 16)

    def test_chat_has_one_interval_for_both_guests_after_jump_and_reload(self):
        for site, start, duration, rest in (("Nord",21,2,1), ("Sued",20,3,2)):
            with self.subTest(site=site):
                minute, jump, resume = [Studio(n=30,site=site,social=True) for _ in range(3)]
                minute.advance(start,single=True)
                event = next(v for k,v in minute.log if k=="training.chat")
                pair = event["member_id"],event["id"]
                for mid in pair:
                    guest = minute.guest(mid)
                    self.assertEqual((guest["phase"],guest["phaseMinutes"],guest["remaining"]),
                                     ("chat",0,duration))
                minute.advance(duration,single=True)
                jump.advance(start+duration)
                resume.advance(start+1)
                resume.roundtrip()
                resume.sync()
                resume.advance(duration-1)
                for other in (jump,resume):
                    self.assertEqual(other.game,minute.game)
                    self.assertEqual(other.log,minute.log)
                    self.assertEqual(other.world,minute.world)
                pauses = []
                for mid in pair:
                    route = minute.guest(mid)["route"]
                    self.assertEqual([r["minutes"] for r in route if r["phase"]=="chat"],[duration])
                    self.assertEqual(sum(r["minutes"] for r in route),start+duration)
                    pauses.extend(r["minutes"] for r in route if r["phase"]=="rest")
                self.assertEqual(pauses,[rest])

    def test_interrupted_chat_ends_together_without_second_bonus(self):
        for interruption in ("redirect","disable"):
            with self.subTest(interruption=interruption):
                s = Studio(n=3,social=True)
                for g in s.game["training"]["guests"].values():
                    g.update(phase="rest",due=5)
                s.sync()
                s.advance(1)
                pair = [g["member_id"] for g in s.data()["guests"] if g["phase"]=="chat"]
                self.assertEqual(len(pair),2)
                motivation = [s.guest(mid)["motivation"] for mid in pair]
                if interruption=="redirect":
                    s.act("redirect",pair[0])
                else:
                    s.life["social"] = False
                    s.sync()
                    s.life["social"] = True
                s.roundtrip()
                s.sync()
                s.advance(1)
                self.assertEqual([s.guest(mid)["motivation"] for mid in pair],motivation)
                self.assertEqual(sum(k=="training.chat" for k,v in s.log),1)
                for mid in pair:
                    guest = s.guest(mid)
                    self.assertEqual((guest["partner"],guest["social"]),(None,1))
                    self.assertEqual([r["minutes"] for r in guest["route"] if r["phase"]=="chat"],[1])
                    self.assertEqual(sum(r["minutes"] for r in guest["route"])+guest["phaseMinutes"],2)

    def test_high_load_has_no_duplicate_training_or_locker(self):
        s = Studio(n=30, social=True)
        s.world["config"]["lockerCount"] = 8
        seen = set()
        occupancy = 0
        for _ in range(145):
            self.assert_floor(s)
            before = json.dumps([s.log, s.world, s.game])
            state = s.data()
            seen.update(g["phase"] for g in state["guests"])
            occupancy = max(occupancy, sum(st["status"]=="busy" for st in state["stations"]))
            s.sync()
            self.assertEqual(before, json.dumps([s.log, s.world, s.game]))
            s.advance(1)
        self.assertTrue({"wait","course","chat","train","leave","change"}.issubset(seen))
        self.assertGreaterEqual(occupancy, 7)
        self.assertFalse(s.world["inside"])
        self.assertEqual(len(s.endings()), 30)
        self.assertEqual(sum(r["minutes"] for r in s.endings()),
                         sum(st["busyMinutes"] for st in s.data()["stations"]))

    def test_site_specific_profiles_and_history(self):
        a, b = Studio(n=10), Studio(n=10, site="Sued")
        first = a.guest(1)
        self.assertNotEqual(first["look"], b.guest(1)["look"])
        self.assertEqual(len({x["look"] for x in a.data()["guests"]}), 10)
        self.assertGreater(len({x["duration"] for x in a.data()["guests"]}), 4)
        self.assertGreater(len({x["goal"] for x in a.data()["guests"]}), 3)
        a.advance(135)
        a.arrive(1, trip=22)
        a.sync()
        final = a.guest(1)
        self.assertEqual(first["look"], final["look"])
        self.assertEqual(first["goal"], final["goal"])
        self.assertEqual(final["visits"], 1)
        self.assertEqual(b.guest(1)["visits"], 0)

    def test_legacy_and_manual_guest(self):
        s = Studio()
        s.arrive(4, False, 8)
        s.game["agenda"] = [[2, "locker", {"member_id":4, "trip":8}],
                            [7, "move", {"member_id":4, "trip":8, "zone":"weights"}],
                            [68, "exit", {"member_id":4, "trip":8}], [80, "arrival", {}]]
        s.sync()
        row = s.guest(4)
        self.assertEqual((row["auto"], row["phase"]), (False, "idle"))
        s.advance(15)
        self.assertFalse(s.endings())
        self.assertEqual(s.world["inside"][0]["zone"], "desk")
        s.act("auto", 4)
        self.assertEqual(s.game["agenda"], [[80, "arrival", {}]])
        self.assertEqual(s.guest(4)["look"], row["look"])
        s.advance(15)
        s.world["inside"][0].update(workout=False, zone="weights")
        s.sync()
        self.assertEqual(s.guest(4)["zone"], "weights")
        self.assertFalse(s.guest(4)["auto"])
        self.assert_floor(s)
        s.advance(160)
        self.assertEqual(len(s.world["inside"]), 1)
        s.act("auto", 4)
        s.advance(10)
        self.assertEqual(len(s.endings()), 1)
        self.assertEqual(s.endings()[0]["reason"], "timeout")

    def test_departure_before_scheduled_end(self):
        s = Studio(n=1)
        s.advance(14)
        s.world["inside"].clear()
        s.sync()
        s.sync()
        s.advance(200)
        self.assertEqual([r["reason"] for r in s.endings()], ["manual"])
        self.assertTrue(all(st["status"]=="free" for st in s.data()["stations"]))
        self.assertFalse(floor.deadlines(s.game))

    def test_fault_displaces_occupant_and_reserves_once(self):
        s = Studio(n=10)
        s.advance(12)
        st = next(x for x in s.data()["stations"] if x["status"]=="busy")
        mid = st["member_id"]
        old = s.guest(mid)
        s.act("break", st["id"])
        self.assertEqual(s.station(st["id"])["status"], "broken")
        self.assertLess(s.guest(mid)["motivation"], old["motivation"])
        self.assertNotEqual(s.guest(mid)["station"], st["id"])
        self.assert_floor(s)
        with self.assertRaises(AppError):
            s.act("clean", st["id"])
        s.act("repair", st["id"])
        self.assertEqual(s.station(st["id"])["status"], "free")
        s.act("soil", st["id"])
        self.assertEqual(s.station(st["id"])["blocked"], 15)
        s.advance(14)
        self.assertEqual(s.station(st["id"])["blocked"], 1)
        s.advance(1)
        self.assertNotEqual(s.station(st["id"])["status"], "dirty")

    def test_shift_incident_and_solution(self):
        choices = []
        for detailed in (False, True):
            s = Studio(n=8)
            s.advance(12)
            guests = [g for g in s.data()["guests"] if g["zone"]=="cardio"]
            self.assertTrue(guests)
            s.life["cases"].append(dict(kind="machine", zone="cardio", id=11, due=35))
            s.sync()
            self.assertEqual(s.station("run1")["incident"], 11)
            with self.assertRaises(AppError):
                s.act("repair", "run1")
            s.life["cases"].clear()
            floor.decision(s.game, s.world, s.life, s.emit, "machine", detailed)
            s.sync()
            self.assertEqual(s.station("run1")["status"], "free")
            choices.append(sum(g["motivation"] for g in s.data()["guests"]))
        self.assertGreater(choices[1], choices[0])

    def test_actions_and_repeated_help(self):
        s = Studio(n=10)
        s.advance(12)
        p = next(g for g in s.data()["guests"] if g["phase"]=="train")
        mid = p["member_id"]
        s.act("encourage", mid)
        self.assertEqual(s.guest(mid)["motivation"], p["motivation"]+11)
        with self.assertRaises(AppError):
            s.act("encourage", mid)
        s.act("redirect", mid)
        self.assertNotEqual(p["station"], s.guest(mid)["station"])
        s.act("rest", mid)
        self.assertEqual(s.guest(mid)["phase"], "rest")
        self.assert_floor(s)
        for op, target in [("soil",3),("help",1),("clean","unknown"),("auto",True),("auto",-1),
                           ("auto",1),("rest",99),("break",{}),([],1)]:
            with self.assertRaises(AppError):
                s.act(op, target)

    def test_manually_admitted_person_is_not_an_automatic_workout(self):
        s = Studio()
        s.arrive(8, False)
        s.sync()
        s.advance(130)
        self.assertEqual(s.guest(8)["elapsed"], 130)
        self.assertEqual(s.guest(8)["phase"], "idle")
        self.assertFalse(floor.deadlines(s.game))
        s.world["inside"].clear()
        s.sync()
        self.assertEqual(s.endings(), [])
        self.assertNotIn("season", s.game)

    def test_pause_keeps_remaining_workout_minutes(self):
        for manual in (False, True):
            with self.subTest(manual=manual):
                s = Studio(n=1)
                g = s.game["training"]["guests"]["1"]
                g.update(phase="walk", due=1, zone="weights", station="bench",
                         plan=["bench"], lengths=[19], patience=12)
                s.world["inside"][0].update(zone="weights")
                s.advance(19)
                self.assertEqual(s.guest(1)["remaining"], 1)
                if manual:
                    s.world["inside"][0]["workout"] = False
                    s.sync()
                    s.act("auto", 1)
                else:
                    s.act("rest", 1)
                s.advance(20)
                self.assertEqual(s.station("bench")["busyMinutes"], 19)
                self.assertEqual(s.endings()[0]["reason"], "complete")

    def test_fifo_uses_same_minute_without_double_allocation(self):
        s = Studio(n=3)
        for g, p in zip(s.game["training"]["guests"].values(), s.world["inside"]):
            g.update(phase="walk", due=1, zone="weights", station="bench", plan=["bench"],
                     lengths=[4], patience=12)
            p.update(zone="weights")
        s.advance(1)
        self.assertEqual(s.station("bench")["member_id"], 1)
        self.assertEqual(s.station("bench")["queue"], [2, 3])
        s.advance(4)
        self.assertEqual(s.station("bench")["member_id"], 2)
        self.assertEqual(s.station("bench")["queue"], [3])
        s.advance(4)
        self.assertEqual(s.station("bench")["member_id"], 3)
        self.assertEqual(s.station("bench")["queue"], [])
        s.advance(15)
        self.assertEqual([x["wait"] for x in s.endings()], [0,4,8])
        self.assertEqual(s.station("bench")["busyMinutes"], 12)
        self.assertEqual(s.station("bench")["waitMinutes"], 12)

    def test_group_entry_three_spots_and_single_social_bonus(self):
        s = Studio(n=4, at="2026-12-27T09:16", social=True)
        for g, p in zip(s.game["training"]["guests"].values(), s.world["inside"]):
            g.update(phase="walk", due=1, zone="course", station="mat2", plan=["mat2"],
                     lengths=[15], patience=12)
            p.update(zone="course")
        s.advance(1)
        self.assertEqual(s.station("mat2")["queue"], [1,2,3,4])
        s.advance(3)
        self.assert_floor(s)
        group = [g for g in s.data()["guests"] if g["phase"]=="course"]
        self.assertEqual({g["member_id"] for g in group}, {1,2,3})
        self.assertEqual({g["remaining"] for g in group}, {15})
        self.assertTrue(all(g["social"] == 1 for g in group))
        self.assertEqual(s.guest(4)["phase"], "wait")
        s.roundtrip()
        s.sync()
        self.assertEqual(len([v for k,v in s.log if k=="training.group"]), 3)
        s.advance(7)
        s.life["cases"].append(dict(kind="coach", id=21, due=50))
        s.sync()
        self.assertTrue(all(s.station(k)["status"]=="broken" for k in floor.MATS))
        self.assert_floor(s)

    def test_lunch_and_evening_affect_plans_not_identity(self):
        morning = Studio(n=12).data()["guests"]
        lunch = Studio(n=12, at="2026-12-27T12:15").data()["guests"]
        evening = Studio(n=12, at="2026-12-27T18:45").data()["guests"]
        self.assertEqual([g["look"] for g in morning], [g["look"] for g in evening])
        self.assertLess(sum(g["duration"] for g in lunch), sum(g["duration"] for g in morning))
        self.assertGreater(sum(g["duration"] for g in evening), sum(g["duration"] for g in morning))

    def test_disruption_does_not_authorize_an_extra_visit(self):
        s = Studio(n=4)
        for sid in floor.STATIONS:
            s.act("break", sid)
        s.life["cases"].append(dict(id=23, kind="intruder", due=60))
        s.sync()
        self.assertEqual(len(s.data()["guests"]), 4)
        s.advance(60)
        self.assertFalse(s.world["inside"])
        self.assertTrue(all(r["reason"]=="waiting" for r in s.endings()))
        self.assertTrue(all(st["status"]=="free" for st in s.data()["stations"]))
        self.assertFalse(any(x.get("allowed") for x in s.world["events"]))

    def test_no_social_when_disabled(self):
        s = Studio(n=20, social=False)
        s.advance(145)
        self.assertTrue(all(v["social"] == 0 for v in s.endings()))
        self.assertFalse(any(k=="training.chat" for k,v in s.log))

    def test_repeated_visit_service_count_and_repair(self):
        s = Studio()
        for _ in range(9):
            s.arrive(1)
            s.sync()
            p = s.game["training"]["guests"]["1"]
            p.update(plan=["bench"], lengths=[12])
            s.advance(30)
        self.assertEqual(s.station("bench")["used"], 9)
        self.assertEqual(s.station("bench")["status"], "dirty")
        s.act("clean", "bench")
        self.assertEqual(s.station("bench")["status"], "free")
        s.station("bench")["queue"].append(999)
        self.assertEqual(s.station("bench")["queue"], [])


if __name__ == "__main__":
    unittest.main()
