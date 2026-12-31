"""Reine, reproduzierbare Fachtests der Spielwelt ohne externe Partner oder Datenbanken."""
from copy import deepcopy
from datetime import datetime
import json
import unittest

from app import sim_life as life
from app.common import AppError, TZ


class Shift:
    def __init__(self, start="2026-03-28T09:00", site="Nord", seed=42):
        self.epoch = datetime.fromisoformat(start).replace(tzinfo=TZ).timestamp()
        self.world = dict(site=site, inside=[], config=dict(capacity=10))
        self.game = dict(seed=seed, visits=20, elapsed=0, at=start)
        self.data = life.initial()
        self.trace = []
        self.effects = []

    def emit(self, event, data):
        self.trace.append((event, data))

    def apply(self, cmd, **d):
        effects = life.apply(self.data, self.game, self.world, dict(cmd=cmd, **d), self.emit)
        self.effects.extend(effects)
        return effects

    def settings(self, **patch):
        self.apply("settings", settings=patch)

    def advance(self, minutes, arrival=None):
        target = self.game["elapsed"] + minutes
        local = datetime.fromtimestamp(self.epoch + target * 60, TZ)
        self.game.update(at=local.strftime("%Y-%m-%dT%H:%M"), fold=local.fold, elapsed=target)
        effects = life.tick(self.data, self.game, self.world, self.emit, arrival)
        self.effects.extend(effects)
        return effects

    def view(self):
        return life.view(self.data, self.game, self.world)


class StudioLife(unittest.TestCase):
    def test_unregistered_guest_never_becomes_a_real_checkin(self):
        s = Shift()
        s.world["inside"].append(dict(name="Testname", member_id=77, contract_id=80))
        untouched = deepcopy(s.world)
        self.assertEqual([], s.apply("spawn", kind="intruder"))
        v = s.view()
        self.assertEqual((1, 2, 1), (v["booked"], v["physical"], v["unregistered"]))
        case = v["cases"][0]
        self.assertEqual(v["extras"][0]["id"], case["id"])
        self.assertLess(v["extras"][0]["member_id"], 0)
        self.assertFalse(case["detected"])
        self.assertFalse(case["choices"])
        with self.assertRaises(AppError):
            s.apply("resolve", id=case["id"], choice="escort")
        self.assertEqual([dict(op="task", id=case["id"], title=case["title"])], s.apply("inspect"))
        self.assertEqual([], s.apply("inspect"))
        self.assertTrue(s.view()["extras"][0]["detected"])
        self.assertEqual([dict(op="done", id=case["id"])],
                         s.apply("resolve", id=case["id"], choice="escort"))
        with self.assertRaises(AppError):
            s.apply("resolve", id=case["id"], choice="escort")
        self.assertEqual(0, s.view()["unregistered"])
        self.assertEqual(1, s.view()["physical"])
        self.assertGreater(s.view()["xp"], 0)
        self.assertTrue(s.view()["goals"][0]["done"])
        self.assertEqual(untouched, s.world)
        self.assertNotIn("Testname", json.dumps([s.data, s.trace, s.view(), s.effects]))

    def test_immediate_detection_and_late_complaint(self):
        s = Shift()
        s.settings(automatic=False)
        self.assertEqual("task", s.apply("spawn", kind="intruder", detected=True)[0]["op"])
        self.assertEqual("task", s.apply("spawn", kind="tailgate")[0]["op"])
        self.assertEqual([], s.apply("spawn", kind="intruder"))
        self.assertEqual(3, life.unregistered(s.data))
        self.assertEqual([], s.advance(29))
        self.assertEqual(1, s.view()["cases"][1]["remaining"])
        self.assertEqual("task", s.advance(1)[0]["op"])
        self.assertTrue(all(c["detected"] and c["late"] for c in s.view()["cases"]))
        self.assertEqual(2, life.unregistered(s.data))
        self.assertEqual(1, s.view()["missed"])
        self.assertFalse(s.advance(30))
        self.assertEqual(3, s.view()["missed"])
        self.assertEqual(0, life.unregistered(s.data))
        self.assertEqual(3, s.view()["ratings"])
        self.assertEqual(1, s.view()["stars"])
        self.assertLess(s.view()["mood"], life.initial()["mood"])
        self.assertLess(s.view()["reputation"], life.initial()["reputation"])
        self.assertEqual(["task"] * 3, [op["op"] for op in s.effects])

    def test_undiscovered_entry_has_no_management_record(self):
        s = Shift(site="Sued")
        s.apply("spawn", kind="side_entry")
        s.advance(44)
        self.assertFalse(s.view()["cases"][0]["detected"])
        s.advance(1)
        self.assertFalse(s.view()["extras"])
        self.assertEqual(0, s.view()["ratings"])
        self.assertEqual([], s.effects)
        self.assertEqual("life.missed", s.trace[-1][0])
        self.assertFalse(s.trace[-1][1]["detected"])

    def test_all_scenes_have_two_distinct_working_branches(self):
        catalog = Shift().view()["catalog"]
        self.assertEqual(len(life.SCENES), len(catalog))
        self.assertGreaterEqual(len(catalog), 30)
        for item in catalog:
            for index in (0, 1):
                with self.subTest(kind=item["kind"], branch=index):
                    s = Shift()
                    s.settings(automatic=False)
                    s.apply("spawn", kind=item["kind"])
                    s.apply("inspect")
                    case = s.view()["cases"][0]
                    self.assertIn(case["zone"], {"weights", "cardio", "course", "desk", "lockers"})
                    self.assertEqual(item["minutes"], case["remaining"])
                    self.assertEqual(2, len({c["id"] for c in case["choices"]}))
                    s.apply("resolve", id=case["id"], choice=case["choices"][index]["id"])
                    self.assertEqual(["task", "done"], [op["op"] for op in s.effects])
                    self.assertEqual(1, s.view()["solved"])
                    self.assertEqual(0, s.view()["open"])
                    self.assertEqual(5 - index, s.view()["stars"])

    def test_personal_reply_retains_low_rating(self):
        s = Shift()
        s.apply("spawn", kind="machine")
        s.advance(25)
        before = s.view()
        review = before["reviews"][0]
        preview = review["choices"][0]["text"]
        self.assertEqual(2, review["stars"])
        s.apply("reply", id=review["id"], choice="personal")
        after = s.view()
        self.assertGreater(after["reputation"], before["reputation"])
        self.assertEqual(before["stars"], after["stars"])
        self.assertEqual(preview, after["reviews"][0]["reply"])
        self.assertEqual([], after["reviews"][0]["choices"])
        with self.assertRaises(AppError):
            s.apply("reply", id=review["id"], choice="short")
        self.assertEqual(after, s.view())

    def test_load_tradeoff_and_recovery(self):
        s = Shift()
        s.settings(automatic=False)
        for _ in range(life.MAX_OPEN):
            s.apply("spawn", kind="intruder", detected=True)
        self.assertGreaterEqual(s.view()["load"], 75)
        with self.assertRaises(AppError):
            s.apply("spawn", kind="queue")
        cid = s.view()["cases"][0]["id"]
        quick = deepcopy(s)
        quick.apply("resolve", id=cid, choice="escort")
        s.apply("resolve", id=cid, choice="desk")
        self.assertLess(s.view()["mood"], quick.view()["mood"])
        self.assertEqual([2, 5], [r["stars"] for r in s.view()["reviews"]])
        self.assertEqual(1, quick.view()["ratings"])
        s.advance(240)
        self.assertEqual(0, s.view()["load"])

    def test_referral_uses_one_id_and_tomorrow_appointment(self):
        s = Shift()
        s.settings(automatic=False, social=True)
        cid = s.apply("spawn", kind="buddy")[0]["id"]
        self.assertEqual([dict(op="done", id=cid), dict(op="lead", id=cid)],
                         s.apply("resolve", id=cid, choice="refer"))
        self.assertEqual(1, s.view()["referrals"])
        self.assertEqual(1, len(s.view()["friends"]))
        self.assertGreater(s.view()["demand"], 0)
        self.assertEqual(0, life.demand(s.data, 0))
        self.assertEqual(80, life.demand(s.data, 80))
        s.advance(1439)
        self.assertEqual(1, s.view()["ratings"])
        s.advance(1)
        self.assertEqual([], s.view()["friends"])
        self.assertEqual(2, s.view()["ratings"])
        self.assertEqual(1, sum(e["op"] == "lead" for e in s.effects))
        self.assertEqual(0, s.view()["physical"])

    def test_social_switch_cancels_pending_effects_and_limits_demand(self):
        s = Shift()
        s.settings(automatic=False, social=True)
        cid = s.apply("spawn", kind="community")[0]["id"]
        s.apply("resolve", id=cid, choice="match")
        self.assertEqual(1, len(s.view()["friends"]))
        s.settings(social=False)
        s.advance(1500)
        self.assertEqual([], s.view()["friends"])
        self.assertEqual(1, s.view()["ratings"])
        self.assertEqual(0, s.view()["demand"])
        self.assertEqual(0, s.view()["referrals"])
        s.settings(social=True)
        for _ in range(12):
            s.apply("spawn", kind="tailgate")
        s.advance(30)
        self.assertEqual(-6, s.view()["demand"])
        self.assertEqual(1, life.demand(s.data, 1))
        s.settings(social=False)
        self.assertEqual(0, s.view()["demand"])

    def test_auto_disabled_is_quiet(self):
        s = Shift()
        s.settings(automatic=False, rate=100)
        before = s.view()
        for _ in range(100):
            s.advance(5, dict(kind="epassi", allowed=False, member_id=42))
        s.advance(31 * 1440)
        self.assertEqual(before, s.view())
        self.assertEqual([], s.effects)
        self.assertEqual(["life.settings"], [event for event, _ in s.trace])

    def test_arrival_crowd_reacts_without_recording_input(self):
        s = Shift()
        s.world["config"]["capacity"] = 1
        s.world["inside"].append(dict(name="NIE_SPEICHERN"))
        s.settings(rate=100)
        a = dict(kind="NIE_SPEICHERN", decision="NIE_SPEICHERN", allowed=False, name="NIE_SPEICHERN")
        self.assertEqual("task", s.advance(1, a)[0]["op"])
        self.assertEqual("crowd", s.view()["cases"][0]["kind"])
        for _ in range(20):
            self.assertEqual([], s.advance(0, a))
        self.assertEqual(1, len(s.effects))
        self.assertNotIn("NIE_SPEICHERN", json.dumps([s.data, s.trace, s.view(), s.effects]))

    def test_simulation_year_is_bounded_and_can_generate_all_scenes(self):
        s = Shift(start="2026-01-01T09:00")
        s.settings(rate=100, social=True)
        for _ in range(365):
            s.advance(1440)
        self.assertEqual(set(life.SCENES), {d["kind"] for event, d in s.trace if event == "life.spawn"})
        self.assertEqual(365 * 16, s.view()["open"] + s.view()["missed"])
        self.assertEqual(life.BOARD_SIZE, len(s.view()["reviews"]))
        self.assertEqual(life.FEED_SIZE, len(s.view()["feed"]))
        self.assertGreater(s.data["ratings"], len(s.view()["reviews"]))
        self.assertLess(len(json.dumps(s.data).encode()), 35000)
        self.assertTrue(all(0 <= s.view()[k] <= 100 for k in ("mood", "reputation", "load")))

    def test_short_and_long_steps_match_after_save_across_both_dst_changes(self):
        for start in ("2026-03-28T09:00", "2026-10-24T09:00"):
            with self.subTest(start=start):
                base = Shift(start=start, site="Sued")
                base.settings(rate=88, social=True)
                cid = base.apply("spawn", kind="buddy")[0]["id"]
                base.apply("resolve", id=cid, choice="refer")
                base.apply("spawn", kind="side_entry")
                long = deepcopy(base)
                long.advance(2 * 1440)
                for i in range(2 * 1440):
                    base.advance(1)
                    if i % 23 == 0:
                        base.data = json.loads(json.dumps(base.data))
                        base.advance(0)
                self.assertEqual(long.data, base.data)
                self.assertEqual(long.trace, base.trace)
                self.assertEqual(long.effects, base.effects)
                self.assertEqual(long.view(), base.view())

    def test_seed_site_and_automatic_social_filter(self):
        def run(site, seed):
            s = Shift(site=site, seed=seed)
            s.settings(rate=100)
            s.advance(7 * 1440)
            return [d["kind"] for event, d in s.trace if event == "life.spawn"]
        a = run("Nord", 19)
        self.assertTrue(a)
        self.assertTrue(life.SOCIAL.isdisjoint(a))
        self.assertEqual(a, run("Nord", 19))
        self.assertNotEqual(a, run("Sued", 19))
        self.assertNotEqual(a, run("Nord", 20))

    def test_invalid_commands_leave_state_and_log_intact(self):
        s = Shift()
        s.apply("spawn", kind="tailgate")
        before = deepcopy(s.data)
        trace = deepcopy(s.trace)
        for cmd, params in [
            ("inspect", dict(comment="Test")),
            ("settings", dict(settings=dict(rate=True))),
            ("settings", dict(settings=dict(rate=-1))),
            ("settings", dict(settings=dict(automatic=False, rate=101))),
            ("settings", dict(settings=dict(social=1))),
            ("settings", dict(settings=dict(scale=1))),
            ("spawn", dict(kind="intruder", detected=1)),
            ("spawn", dict(kind="first", detected=False)),
            ("spawn", dict(kind=[])),
            ("resolve", dict(id=True, choice="escort")),
            ("resolve", dict(id=1, choice="arbitrary")),
            ("reply", dict(id=1, choice="personal")),
            ("delete", {}),
        ]:
            with self.subTest(cmd=cmd, params=params), self.assertRaises(AppError):
                s.apply(cmd, **params)
            self.assertEqual(before, s.data)
            self.assertEqual(trace, s.trace)


if __name__ == "__main__":
    unittest.main()
