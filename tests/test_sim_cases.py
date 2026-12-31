"""Vertrag, Fehlerberichte und Isolation der interaktiven Abnahmeszenarien."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import tempfile
import unittest

from app import sim_cases
from app.server import Service


class SimCases(unittest.TestCase):
    def test_catalog(self):
        items = sim_cases.catalog()
        self.assertGreaterEqual(len(items), 40)
        self.assertEqual(len(items), len({i["id"] for i in items}))
        for item in items:
            self.assertRegex(item["id"], "^[a-z0-9-]+$")
            self.assertTrue(item["title"] and item["group"] and item["expected"])
            self.assertIn(item["zone"], {"entry", "reader", "door", "desk", "cardio", "weights",
                                         "course", "lockers", "emergency", "exit"})
        items[0]["id"] = "ersetzt"
        self.assertNotEqual(sim_cases.catalog()[0]["id"], "ersetzt")

    def test_invalid_input_fails_before_initialization(self):
        for key, site in [("unbekannt", "Nord"), (None, "Nord"), ([], "Sued"),
                          ("new-visit", "beide"), ("new-visit", None), ("new-visit", "../fremd")]:
            with self.assertRaises(ValueError):
                sim_cases.run(key, site)

    def verify_site(self, site):
        for case in sim_cases.catalog():
            with self.subTest(case=case["id"], site=site):
                result = sim_cases.run(case["id"], site)
                self.assertTrue(result["passed"], result["actual"])
                self.assertEqual(result["id"], case["id"])
                self.assertEqual(result["site"], site)
                self.assertEqual(result["expected"], case["expected"])
                self.assertGreaterEqual(result["duration_ms"], 0)
                self.assertGreaterEqual(result["checks"], 2)
                self.assertEqual(result["checks"], len(result["steps"]))
                for step in result["steps"]:
                    self.assertTrue(step["passed"])
                    self.assertEqual(step["actual"], step["expected"])
                report = json.dumps(result, ensure_ascii=False)
                for secret in ("SMG-", "123456789", "TEST-EP", "example.invalid", "Lokales Testprofil"):
                    self.assertNotIn(secret, report)

    def test_nord(self):
        self.verify_site("Nord")

    def test_sued(self):
        self.verify_site("Sued")

    def test_failure_is_visible_even_without_assert_statements(self):
        def wrong(probe):
            probe.check("Kontrollwert", 99, 100)

        self.addCleanup(sim_cases._CASES.pop, "falscher-wert")
        sim_cases._case("falscher-wert", "Negativprobe", "Test", "100")(wrong)
        result = sim_cases.run("falscher-wert", "Nord")
        self.assertFalse(result["passed"])
        self.assertIn("erwartet 100, erhalten 99", result["actual"])
        self.assertFalse(result["steps"][0]["passed"])

    def test_unexpected_error_is_sanitized_and_cleaned_up(self):
        folders = []

        def error(probe):
            folders.append(probe.path.parent)
            raise RuntimeError("Vertraulicher Inhalt")

        self.addCleanup(sim_cases._CASES.pop, "fehler")
        sim_cases._case("fehler", "Negativprobe", "Test", "erfolgreich")(error)
        report = sim_cases.run("fehler", "Sued")
        self.assertFalse(report["passed"])
        self.assertIn("RuntimeError", report["actual"])
        self.assertNotIn("Vertraulicher Inhalt", json.dumps(report))
        self.assertFalse(folders[0].exists())

    def test_live_studio_unchanged_and_case_access_restricted(self):
        with tempfile.TemporaryDirectory() as tmp:
            server = Service(Path(tmp) / "spiel.sqlite3", simulator=True)
            admin = server.request("", "login", {"login": "admin"})["session"]
            op = dict(_site="Nord", id="new-visit")
            for login in ("mitglied", "service", "technik", "finanzen"):
                key = server.request("", "login", {"login": login})["session"]
                with self.assertRaisesRegex(ValueError, "Laborleitung"):
                    server.request(key, "sim.case", op.copy())
            server.request(admin, "sim.config", dict(_site="Nord", config={"clock": "01:40"}))
            before = server.request(admin, "sim.state", {"_site": "Nord"})
            result = server.request(admin, "sim.case", op.copy())
            self.assertTrue(result["passed"], result["actual"])
            after = server.request(admin, "sim.state", {"_site": "Nord"})
            for field in ("events", "inside", "seq", "people", "config", "courses", "stats", "goals"):
                self.assertEqual(before[field], after[field], field)

    def test_concurrent_runs_keep_studios_isolated(self):
        with ThreadPoolExecutor(max_workers=3) as pool:
            jobs = [pool.submit(sim_cases.run, "card-retry", site)
                    for site in ("Nord", "Sued", "Nord")]
        for job in jobs:
            report = job.result()
            self.assertTrue(report["passed"], report["actual"])
            self.assertEqual(report["steps"][-1]["actual"], "9")
