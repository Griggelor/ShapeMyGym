"""Verlauf und Kosten einer Saison. Isolierte Spielstände ohne Partneranfragen."""
from copy import deepcopy
from datetime import date, timedelta
import json
import unittest

from app import sim_season as season, sim_life


class SeasonTests(unittest.TestCase):
    def setUp(self):
        self.events = []
        self.game = dict(day=1, at="2026-03-27T09:00", visits=2, seed=42, elapsed=0, life=sim_life.initial())
        self.game["life"].update(automatic=False, social=False)

    def emit(self, kind, event):
        self.events.append((kind, event))

    def visit(self, mid=1, **change):
        row = dict(member_id=mid, contract_id=1000+mid, name=f"Testgast {mid}", kind="monthly",
                   duration=60, wait=0, minutes=30, sessions=3, social=0, motivation=90,
                   reason="complete", start=self.game["at"])
        row.update(change)
        return season.finish(self.game, row, self.emit)

    def day(self, n):
        when = date(2026, 3, 26) + timedelta(days=n)
        self.game.update(day=n, at=f"{when}T09:00", elapsed=(n-1)*1440)
        season.daily(self.game, self.emit)

    def view(self):
        return season.view(self.game)

    def test_existing_world_first_read_and_detached_views(self):
        old = deepcopy(self.game)
        self.assertEqual(self.view()["total"], 0)
        self.assertEqual(season.profile(self.game, 1)["chance"], 50)
        self.assertEqual(old, self.game)
        self.visit()
        snap = deepcopy(self.game)
        ui = self.view()
        for field in ("history", "bands", "goals", "favorites", "recent"):
            ui[field][0].clear()
        season.profile(self.game, 1)["visits"] = 0
        self.assertEqual(snap, self.game)
        self.assertNotIn("Testgast", json.dumps(self.events))

    def test_integer_economy_is_independent_of_real_billing(self):
        self.game["billing"] = dict(pilotInvoice=91, outstanding=990)
        original = deepcopy(self.game)
        self.visit(motivation=100, minutes=50)                       # 500
        self.visit(2, motivation=60, minutes=20, wait=4)             # 280
        self.visit(3, reason="early", minutes=20, wait=4, motivation=60)  # 140
        self.visit(4, minutes=4)                                    # 0
        self.visit(5, minutes=5, wait=15, motivation=35)            # 0
        for op, cost in (("repair", 1500), ("clean", 250), ("break", 0), ("soil", 0),
                         ("encourage", 100), ("redirect", 50), ("rest", 50), ("auto", 0)):
            target = 42 if op in ("encourage", "redirect", "rest", "auto") else "bike"
            self.assertEqual(season.expense(self.game, op, target, self.emit), cost)
        v = self.view()
        self.assertEqual((v["valueCent"], v["costCent"], v["netCent"]), (920, 1950, -1030))
        self.assertEqual(v["history"][0]["netCent"], -1030)
        self.assertEqual(len([e for k, e in self.events if k == "season.cost"]), 5)
        self.assertEqual(original, {k: v for k, v in self.game.items() if k != "season"})

    def test_three_distinct_days_not_three_scans(self):
        for hour in (8, 11, 19):
            self.visit(start=f"2026-03-27T{hour:02d}:00")
        self.assertEqual((self.view()["regulars"], self.view()["returning"]), (0, 0))
        self.day(2)
        self.visit()
        self.day(3)
        self.visit()
        self.visit(start="2026-03-29T12:15")
        self.assertEqual((self.view()["regulars"], self.view()["returning"]), (1, 2))
        self.assertEqual(self.view()["returnRate"], 33)
        self.assertEqual(season.profile(self.game, 1)["days"], 3)
        self.day(4)
        self.visit()
        self.assertEqual((self.view()["regulars"], self.view()["returning"]), (1, 3))

    def test_midnight_and_clock_shift_use_start_time_and_end_billing_day(self):
        self.day(2)
        self.visit(1, start="2026-03-28T07:00")
        # Am Kalenderwechsel verarbeitet die Uhr erst die letzte Minute, dann daily().
        self.game["at"] = "2026-03-29T00:00"
        self.visit(2, start="2026-03-28T23:10")
        self.day(3)
        self.visit(1, start="2026-03-28T23:42")
        self.visit(1, start="2026-03-29T01:49", duration=40)
        self.visit(3, start="2026-03-29T12:00")
        self.visit(4, start="2026-03-29T17:00")
        self.visit(5, start="2026-03-29T06:00")
        self.assertEqual(season.profile(self.game, 2)["lastDay"], 2)
        self.assertEqual(season.profile(self.game, 1)["days"], 2)
        self.assertEqual([x["total"] for x in self.view()["history"]], [2, 5])
        self.assertEqual([x["total"] for x in self.view()["bands"]], [1, 2, 1, 3])

    def test_zero_activity_cannot_generate_regulars_or_experience(self):
        for day in range(1, 5):
            self.day(day)
            self.visit(minutes=0, sessions=0, reason="waiting")
        status = self.view()
        self.assertEqual((status["regulars"], status["returning"], status["level"]), (0, 0, 1))
        self.assertEqual(status["valueCent"], 0)
        self.assertEqual(status["favorites"], [])
        self.assertNotIn("0 Minuten", status["recent"][0]["text"])
        self.assertEqual(season.profile(self.game, 1)["days"], 0)

    def test_paused_training_keeps_its_original_day(self):
        self.day(1)
        self.visit()
        self.day(5)
        self.visit(start="2026-03-27T23:59", reason="manual")
        self.assertEqual(season.profile(self.game, 1)["days"], 1)
        self.assertEqual(season.profile(self.game, 1)["lastDay"], 1)
        self.assertEqual(self.view()["history"][-1]["total"], 1)

    def test_unregistered_people_earn_nothing(self):
        old = deepcopy(self.game)
        self.assertIsNone(self.visit(-5))
        self.assertIsNone(self.visit(0))
        self.assertEqual(self.game, old)
        self.assertEqual(self.events, [])

    def test_social_preferences_never_add_remove_or_reassign_contracts(self):
        self.visit(1, motivation=15, wait=11, reason="frustrated")
        self.visit(2, motivation=100, social=1)
        ids = [1001, 1003, 1002]
        self.assertEqual(season.prefer(self.game, ids), ids)
        self.game["life"]["social"] = True
        self.assertEqual(season.prefer(self.game, ids), [1002, 1003, 1001])
        self.assertEqual(ids, [1001, 1003, 1002])
        self.assertEqual(season.prefer(self.game, [1003, 1014]), [1003, 1014])
        self.assertEqual(season.prefer(self.game, []), [])
        self.assertEqual(season.prefer(self.game, [1001]), [1001])

    def test_board_posts_switch_and_decision_effect(self):
        self.game["life"]["social"] = True
        self.game["life"].update(mood=40, reputation=35)
        self.visit(1, motivation=75, social=2)
        self.game["life"].update(mood=95, reputation=95)
        self.visit(2, motivation=75, social=2)
        p = lambda mid: season.profile(self.game, mid)["chance"]
        self.assertGreater(p(2), p(1))
        self.assertFalse(any(self.visit(i) for i in range(3, 33)))
        self.game["life"].update(automatic=True)
        self.assertFalse(any(self.visit(i, reason="manual") for i in range(33, 63)))
        good, bad = [], []
        for mid in range(63, 180):
            if mid % 2:
                rating = self.visit(mid, motivation=95, social=2)
                if rating:
                    good.append(rating)
            else:
                rating = self.visit(mid, motivation=18, wait=12, reason="waiting")
                if rating:
                    bad.append(rating)
        self.assertTrue(good and bad)
        self.assertTrue(all(r["stars"] == 5 and "mit anderen" in r["text"] for r in good))
        self.assertTrue(all(r["stars"] <= 2 and "12 Minuten" in r["text"] for r in bad))
        self.assertNotIn("Testgast", json.dumps(good+bad))
        world = dict(site="Nord", inside=[], config=dict(capacity=30))
        life = self.game["life"]
        sim_life.training_review(life, self.game, world, self.emit, bad[0])
        entry = life["reviews"][0]
        self.assertEqual(entry["alias"], bad[0]["author"])
        self.assertEqual(entry["stars"], bad[0]["stars"])
        self.assertEqual(life["ratings"], 1)
        self.assertEqual(self.events[-1][1]["source"], "training")

    def test_weekly_goal_freezes_until_next_week_and_awards_once(self):
        self.day(1)
        self.game["visits"] = 4
        for person in range(1, 12):
            self.visit(person)
        goal = self.view()["goals"][0]
        self.assertEqual((goal["current"], goal["target"], goal["done"]), (11, 6, True))
        self.assertEqual(self.view()["level"], 2)
        self.day(8)
        next_goal = self.view()["goals"][0]
        self.assertNotEqual(next_goal["title"], goal["title"])
        self.assertEqual((next_goal["current"], next_goal["target"], next_goal["done"]), (0, 12, False))
        self.visit(13, wait=4)
        self.visit(14, wait=3)
        self.assertEqual(self.view()["goals"][0]["current"], 1)
        goals = [m["kind"] for k, m in self.events if k == "season.goal"]
        self.assertEqual(goals, ["week", "completed"])

    def test_months_of_progress_are_bounded_and_reproducible_across_save(self):
        def simulate(restore):
            self.setUp()
            self.game["life"].update(automatic=True, social=True)
            reviews = []
            for n in range(1, 100):
                self.day(n)
                for guest in range(1, 7):
                    reviews.append(self.visit(guest, motivation=85, wait=1, social=guest % 2))
                    if restore:
                        self.game = json.loads(json.dumps(self.game, sort_keys=True))
                self.day(n)
            return self.view(), self.events, reviews
        a = simulate(False)
        b = simulate(True)
        self.assertEqual(a, b)
        status, events, reviews = a
        self.assertEqual(status["level"], 6)
        self.assertEqual(status["regulars"], 6)
        self.assertEqual(len(status["recent"]), 8)
        self.assertEqual(len(status["history"]), 14)
        self.assertTrue(all(x["done"] for x in status["goals"][1:]))
        self.assertEqual(len([k for k, _ in events if k == "season.day"]), 98)
        self.assertTrue(any(reviews))

    def test_retired_guests_preserve_history_and_active_pool_survives(self):
        self.game["pool"] = {"monthly": [1001, 1085]}
        for mid in range(1, 1840):
            self.visit(mid)
        data = self.game["season"]
        self.assertLessEqual(len(data["members"]), season.MAX_PROFILES)
        self.assertIn("85", data["members"])
        self.assertIn("1", data["members"])
        retired = int(next(iter(data["archive"])))
        self.assertEqual(season.profile(self.game, retired)["days"], 1)
        self.day(2)
        self.visit(retired)
        self.day(3)
        self.visit(retired)
        self.assertEqual(self.view()["regulars"], 1)
        self.assertEqual(self.view()["favorites"][0]["member_id"], retired)
        self.assertNotIn(str(retired), data["archive"])

    def test_canceled_goals_zero_day_and_migrated_profile(self):
        self.game.update(day=80, visits=0)
        self.day(80)
        self.day(81)
        self.assertEqual(self.view()["days"], 2)
        self.assertEqual(self.view()["level"], 1)
        self.assertEqual(self.view()["goals"][0]["current"], 0)
        self.assertFalse(self.view()["goals"][0]["done"])
        self.assertEqual(self.view()["returnRate"], 0)
        self.assertEqual(self.view()["history"][0]["day"], 80)
        self.assertEqual(self.view()["favorites"], [])
