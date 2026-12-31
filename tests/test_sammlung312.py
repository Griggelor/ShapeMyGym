"""Schichtsammlungen und Unterschiede im Simulator. Nur synthetische Wegwerfstände."""
from contextlib import redirect_stdout, contextmanager
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from app import sim_replay
from app.common import AppError
from scripts import sammlung312 as series


@contextmanager
def observe(name, result=None):
    """Einen Aufruf beobachten, ohne externe Prozesse oder zusätzliche Testmodule."""
    original = getattr(series, name)
    calls = []
    def record(*args, **kwargs):
        calls.append(True)
        return result
    setattr(series, name, record)
    try:
        yield calls
    finally:
        setattr(series, name, original)


def sample(site="Nord"):
    return series.read_collection(series.ROOT/"Beispiele"/f"Reihe-{site}.json")


class Collection(unittest.TestCase):
    def setUp(self):
        self.base = sample()

    def test_sites_and_strategies(self):
        for site in ("Nord", "Sued"):
            bundle = sample(site)
            self.assertEqual(len(bundle["runs"]), 3)
            for run in bundle["runs"]:
                self.assertEqual(run["start"]["site"], site)
                self.assertEqual(run["start"]["remote"], site == "Sued")
                self.assertEqual(set(run["expected"]), set(series.CHECKS))
                self.assertEqual(len(run["expected"]), 21)

    def test_named_series_min_max(self):
        for title in ("Zutritt 1", "Geräte 2", "Stoßzeit 13", "Betreuung 27", "Wartezeiten 99", "Ferndienst 999"):
            for n in (2, 4):
                runs = (self.base["runs"]*2)[:n]
                series.validate(dict(self.base, name=title, runs=runs, selected=n-1))

    def test_invalid_key_version_size_index_and_names(self):
        for key, values in (("name", [0, "Test 3", "Zutritt 01", "Geräte 0", "Geräte 1000", "Zutritt 4\n"]),
                            ("format", ["studio.replay.1", "studio.collection.2", 1]),
                            ("selected", [-1, 3, 0.0, False, "1"]),
                            ("runs", [None, 1, [], self.base["runs"][:1], self.base["runs"]*2]),
                            ("manager", ["./Pfad"])):
            for value in values:
                with self.subTest(key=key), self.assertRaises(AppError):
                    series.validate(dict(self.base, **{key:value}))

    def test_all_inputs_checked_before_first_start(self):
        for field, value in (("site", "Sued"), ("seed", 7), ("remote", True), ("code", "club"),
                             ("profile", "studio40"), ("day", "2026-12-02")):
            bundle = deepcopy(self.base)
            bundle["runs"][-1]["start"][field] = value
            with self.subTest(field=field), observe("process") as spawn:
                with self.assertRaisesRegex(AppError, "Lauf 3"):
                    series.verify(bundle)
                self.assertEqual(spawn, [])

    def test_malformed_actions_or_values(self):
        for part, patch_data in (("choice", {"minute": 100}), ("choice", {"action": "start"}),
                                 ("choice", {"event": "heat"}), ("expected", {"mails": True}),
                                 ("expected", {"base": "a"*63}), ("expected", {"hidden": [1]})):
            bundle = deepcopy(self.base)
            run = bundle["runs"][1]
            (run["expected"] if part == "expected" else run["choices"][0]).update(patch_data)
            with self.subTest(part=part), self.assertRaisesRegex(AppError, "Lauf 2"):
                series.validate(bundle)
        del bundle["runs"][1]["expected"]
        with self.assertRaises(AppError):
            series.validate(bundle)

    def test_utf8_export_and_compact_reimport(self):
        bundle = dict(self.base, name="Geräte 5")
        with TemporaryDirectory() as d:
            p = Path(d)/"Test Ä.json"
            for opts in (dict(indent=2), dict(separators=(",", ":"))):
                p.write_bytes(json.dumps(bundle, ensure_ascii=False, **opts).replace("\n","\r\n").encode())
                self.assertEqual(series.read_collection(p), bundle)

    def test_oversize_duplicates_and_ambiguous_values(self):
        raw = json.dumps(self.base, indent=2)
        with TemporaryDirectory() as d:
            p = Path(d)/"Sammlung.json"
            for content in ("x", "[", "["*1500, raw+" "*series.MAX_BYTES,
                            raw.replace('"selected": 2', '"selected": 2, "selected": 2'),
                            raw.replace('"seed": 42', '"seed": 42, "seed": 42'),
                            raw.replace('"seed": 42', '"seed": 42.0'), raw.replace('"selected": 2','"selected": -0')):
                p.write_bytes(content.encode())
                with self.assertRaises(AppError):
                    series.read_collection(p)

    def test_report_does_not_replace_existing_file_or_run(self):
        with TemporaryDirectory() as d:
            p = Path(d)/"Bericht.json"
            p.write_text("Test", encoding="utf-8")
            with redirect_stdout(StringIO()), observe("verify") as check:
                self.assertEqual(series.main(["--bericht",str(p)]), 1)
                self.assertEqual(check, [])
            self.assertEqual(p.read_text(encoding="utf-8"), "Test")


class Differences(unittest.TestCase):
    def setUp(self):
        self.spec = sample()["runs"][0]
        self.frame = dict(minute=8, mood=75, training={"guests":["nur für die interne Bildprüfung"]})
        self.run0 = dict(file=self.spec, frames=[self.frame])
        self.pair = [self.run0, deepcopy(self.run0)]

    def report(self, want=None):
        return series.summarize(want or self.spec, self.spec, self.pair, [self.run0, self.run0], 1)

    def test_candidate_only(self):
        self.pair[1]["file"]["expected"]["wait"] += 1
        self.pair[1]["frames"][0]["training"]["guests"].clear()
        result = self.report()
        self.assertFalse(result["passed"])
        self.assertEqual(result["firstFrameDifference"], dict(minute=8, fields=["training"]))
        self.assertEqual(set(result["betweenManagers"]), {"wait"})
        self.assertEqual(result["reference"]["againstFile"], {})
        self.assertEqual(result["candidate"]["againstFile"], result["betweenManagers"])
        self.assertEqual(result["candidate"]["deltaFromStart"], {"wait":1})
        self.assertNotIn("guests", json.dumps(result))
        self.assertNotIn("interne", json.dumps(result))

    def test_incorrect_file_even_when_managers_agree(self):
        expected = deepcopy(self.spec)
        expected["expected"]["solved"] += 1
        r = self.report(expected)
        self.assertFalse(r["passed"])
        self.assertEqual(r["betweenManagers"], {})
        self.assertEqual(set(r["reference"]["againstFile"]), {"solved"})
        self.assertEqual(r["reference"]["againstFile"], r["candidate"]["againstFile"])

    def test_differing_observation_times(self):
        earlier = [self.frame, dict(minute=12, mood=82)]
        later = [self.frame, dict(minute=11, mood=78), dict(minute=12, mood=77)]
        self.assertEqual(series.first_change(earlier, later, same_run=False), dict(minute=12, fields=["mood"]))
        self.assertEqual(series.first_change(earlier, later, same_run=True), dict(minute=11, fields=["sample"]))

    def test_action_and_change_are_distinct(self):
        after = [dict(self.frame, actions=["Technik"])]
        self.assertIsNone(series.first_change([self.frame], after, same_run=False))
        self.assertEqual(series.first_change([self.frame], after, same_run=True), dict(minute=8, fields=["actions"]))

    def test_failed_rows_and_completed_report(self):
        with TemporaryDirectory() as d:
            p = Path(d)/"Bericht.json"
            data = dict(passed=False, failedRuns=[2])
            with redirect_stdout(StringIO()), observe("verify",data):
                self.assertEqual(series.main(["--bericht",str(p)]), 1)
            self.assertEqual(json.loads(p.read_bytes()), data)

    def test_all_six_lab_runs_and_fixed_reference(self):
        for site, moods, powers in (("Nord", [67,81,87], [0,4,6]), ("Sued", [59,79,91], [-3,4,8])):
            runs = sample(site)["runs"]
            results = [sim_replay.isolated(site, {"document":json.dumps(spec)}) for spec in runs]
            self.assertTrue(all(r["compared"] and r["differences"] == [] for r in results))
            self.assertEqual([r["frames"][-1]["mood"] for r in results], moods)
            self.assertEqual([r["file"]["expected"]["reputation"] for r in results], powers)
            result = series.summarize(runs[2],runs[0],[results[2]]*2,[results[0]]*2,3)
            self.assertTrue(result["passed"])
            self.assertEqual(result["reference"]["firstImpact"]["minute"], 52 if site=="Nord" else 15)
            self.assertEqual(len(result["changedDecisions"]), 2 if site=="Nord" else 4)
            self.assertEqual(result["reference"]["deltaFromStart"]["reputation"],powers[2]-powers[0])
