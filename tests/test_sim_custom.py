"""Selbst zusammengestellte Prüffolgen, mit Wegwerfdaten pro Aufruf."""
import json
from pathlib import Path
import tempfile
import unittest

from app import sim_custom
from app.common import SITES
from app.server import Service


def step(action, expect, number=1, **optional):
    return dict(action=action, expect=expect, number=number, **optional)


class CustomCases(unittest.TestCase):
    def both(self, steps, config=None):
        for site in SITES:
            with self.subTest(site=site):
                out = sim_custom.run(steps, site, config)
                self.assertTrue(out["passed"], out["steps"][-1])
                self.assertEqual(len(steps), out["checks"])
                self.assertTrue(all(x["passed"] for x in out["steps"]))
                self.assertNotRegex(json.dumps(out), "SMG-|TEST-EP|123456789|example.invalid")

    def test_catalog(self):
        c = sim_custom.catalog()
        self.assertEqual(set(c["actions"]), set(c["options"]))
        self.assertTrue(set(c["needsNumber"]) <= c["actions"].keys())
        self.assertTrue(all(options and set(options) <= c["expectations"].keys()
                            for options in c["options"].values()))
        c["options"]["visit"].clear()
        self.assertIn("granted", sim_custom.catalog()["options"]["visit"])
        self.assertNotIn("scan", c["actions"])

    def test_validation(self):
        good = step("visit", "granted")
        invalid = [[], [good] * 31, 0, [None], [dict(good, number=True)], [dict(good, number="4")],
                   [dict(good, number=8)], [dict(good, qr="x")], [dict(good, clock="24:00")],
                   [dict(good, scenario="zzz")], [dict(good, seconds=100)], [dict(good, action="login")],
                   [dict(good, expect="locked")], [dict(good, action=[])], [dict(good, expect={})],
                   [dict(good, member_id=5)], [dict(good, path="../studio.sqlite3")],
                   [step("pay", "paid", amount=False)], [step("advance", "alarm", seconds=3601)]]
        for steps in invalid:
            with self.assertRaises(ValueError):
                sim_custom.run(steps, "Nord")
        with self.assertRaises(ValueError):
            sim_custom.run([good], "fremd")
        with self.assertRaises(ValueError):
            sim_custom.run([good], "Sued", {"url": "unbekannt"})

    def test_discrepancy_stops_sequence(self):
        result = sim_custom.run([step("visit", "granted", 7), step("pay", "paid", 7)], "Nord")
        self.assertFalse(result["passed"])
        self.assertEqual(result["checks"], 1)
        self.assertIn("Erstzahlung", result["steps"][0]["actual"])

    def test_sequence_uses_isolated_state(self):
        cfg = {"payment": "unknown", "bridge": True, "channel": "lokal"}
        actions = [step("pay", "unknown", 7), step("pay", "blocked", 7), step("confirm", "paid", 7),
                   step("visit", "opened", 7), step("move_weights", "ok", 7), step("locker", "occupied", 7),
                   step("exit", "ok", 7), step("visit", "denied", 7)]
        for _ in range(2):
            self.both(actions, cfg)
        self.assertTrue(cfg["bridge"])

    def test_time_and_partner(self):
        self.both([step("visit", "denied", 3), step("visit", "granted", 3, clock="06:00"),
                   step("visit", "denied", 6, clock="12:00"), step("link", "ok", 6),
                   step("checkin", "ok", 6), step("visit", "unclear", 6, clock="12:00"),
                   step("resolve_failed", "ok", 6), step("checkin", "ok", 6),
                   step("visit", "granted", 6, clock="12:00", scenario="normal")],
                  {"clock": "05:59", "autoCheckin": False, "wellpass": "lost"})

    def test_reader(self):
        self.both([step("expired", "denied", 4), step("foreign", "denied", 4),
                   step("visit", "no_contact", 4, scenario="no_contact"), step("resolve_failed", "ok", 4),
                   step("replay", "rejected_copy", 1), step("move_cardio", "ok", 1),
                   step("exit", "ok", 1), step("exit", "blocked", 1)])

    def test_card_balance_and_missing_repeat(self):
        self.both([step("visit", "no_contact", 4, scenario="no_contact"),
                   step("resolve_failed", "visits_10", 4)])
        self.both([step("visit", "visits_9", 4, scenario="stuck"),
                   step("resolve_failed", "visits_10", 4)])
        self.both([step("replay", "visits_9", 4)])
        failed = sim_custom.run([step("replay", "rejected_copy", 7)], "Nord")
        self.assertFalse(failed["passed"])
        self.assertIn("Kein zweiter Scan", failed["steps"][0]["actual"])
        for n in (1, 4):
            self.assertFalse(sim_custom.run([step("visit", "visits_10", n)], "Sued")["passed"])

    def test_alarm_and_transport(self):
        self.both([step("hold", "unlocked"), step("wifi_off", "offline"), step("advance", "alarm"),
                   step("wifi_on", "notified"), step("close", "quiet"), step("emergency", "alarm"),
                   step("reset", "blocked"), step("visit", "blocked"), step("release", "unlocked"),
                   step("reset", "locked")], {"alarmSeconds": 280})

    def test_partial_and_booking(self):
        self.both([step("pay", "paid", 2, amount=300), step("visit", "denied", 2),
                   step("pay", "paid", 2), step("visit", "granted", 2), step("book", "ok", 2),
                   step("book", "blocked", 2), step("move_course", "ok", 2), step("unbook", "ok", 2)])

    def test_limits(self):
        self.both([step("power_on", "locked")] * 30)
        self.both([step("visit", "granted", 1), step("visit", "blocked", 4),
                   step("exit", "ok", 1), step("visit", "granted", 4)], {"capacity": 1})

    def test_api_uses_same_configuration_but_separate_studio(self):
        with tempfile.TemporaryDirectory() as tmp:
            server = Service(Path(tmp) / "labor.sqlite3", simulator=True)
            admin = server.request("", "login", {"login": "admin"})["session"]
            for site in SITES:
                view = server.request(admin, "sim.config", dict(_site=site, config={"scenario": "no_contact"}))
                args = dict(_site=site, steps=[step("visit", "no_contact", 4), step("resolve_failed", "visits_10", 4)])
                with self.assertRaisesRegex(ValueError, "Einstellungen"):
                    server.request(admin, "sim.custom", dict(args, revision=view["revision"]-1))
                report = server.request(admin, "sim.custom", dict(args, revision=view["revision"]))
                self.assertTrue(report["passed"], report["steps"])
                self.assertEqual(report["revision"], view["revision"])
                self.assertEqual(server.request(admin, "sim.state", dict(_site=site)), view)
