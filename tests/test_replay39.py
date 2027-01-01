"""Schichtstudio im Wegwerflabor. Auch Dateiformat und die Grenzen zum aktuellen Spielstand prüfen."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from app import sim_replay as replay
from app.common import AppError
from scripts.schichtprobe39 import read_file
from tests import test_lab3


class Format(unittest.TestCase):
    def setUp(self):
        self.spec = replay.draft()
        self.spec["expected"] = dict(dict.fromkeys(replay.METRICS,0),base="f"*64,timeline="2"*64)

    def test_local_rehearsal_uses_authored_partner_time(self):
        from app import providers
        # Eine belegte Testmaschine verändert die vorgegebene Schicht nicht.
        # Bei gewöhnlichen Versuchen bleibt die gemessene Verzögerung maßgeblich.
        self.assertEqual(providers.reply_time(10,"normal",13),13)
        with providers.use(object(),"Nord",rehearsal=True):
            self.assertEqual(providers.reply_time(10,"normal",13),10.1)
            self.assertEqual(providers.reply_time(10,"late",10.01),12.1)
            with providers.use(object(),"Sued"):
                self.assertEqual(providers.reply_time(10,"normal",13),13)
            self.assertEqual(providers.reply_time(10,"normal",13),10.1)
        self.assertEqual(providers.reply_time(10,"normal",13),13)

    def test_strict_portable_sample(self):
        self.assertEqual(replay.parse(json.dumps(self.spec)),self.spec)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"Schichtprobe Ä.json"
            p.write_text(json.dumps(self.spec),encoding="ascii")
            self.assertEqual(read_file(p),self.spec)
            p.write_text("0"*(replay.LIMIT+1),encoding="ascii")
            with self.assertRaises(AppError):
                read_file(p)

    def test_per_scene_bounds(self):
        for code in replay.sim_shifts.PLANS:
            spec = replay.draft(code=code,seed=999999,remote=True)
            self.assertEqual(replay.validate(spec),spec)
            for x in spec["choices"]:
                x["minute"] = min(x["minute"]+replay.sim_life.SCENES[x["event"]].minutes,
                                  replay.sim_shifts.PLANS[code][1])-1
            self.assertEqual(replay.validate(spec),spec)
            spec["choices"][-1]["minute"] += 1
            with self.assertRaises(AppError):
                replay.validate(spec)

    def test_json_duplicate_keys_size_depth_unknown_fields(self):
        raw = json.dumps(self.spec)
        for text in ("", "[]", raw+" 1", " "*8193, raw+"\ud800", "["*5000+"]"*5000,
                     raw.replace('"seed": 42','"seed": 85, "seed": 42'), json.dumps(replay.draft()),
                     json.dumps(dict(self.spec,path="../spiel-1.sqlite3"))):
            with self.subTest(length=len(text)),self.assertRaises(AppError):
                replay.parse(text)

    def test_no_instructions_or_paths(self):
        for part,fields in (("start", dict(code=['gate'], day="other",profile="../start", seed=False,
                                           remote=1, site="Andere", file="x")),
                            ("expected", dict(granted=True,visits=1.5,mail="x",timeline="a",base="x"*64)),
                            ("choice",dict(event="machine2", action="inspect",cmd="sim.play",minute=False,
                                           path="x",script="stop"))):
            for key, value in fields.items():
                sample = deepcopy(self.spec)
                section = sample["choices"][0] if part=="choice" else sample[part]
                section[key] = value
                with self.subTest(field=key),self.assertRaises(AppError):
                    replay.validate(sample)
        for values in ([], self.spec["choices"]*50, self.spec["choices"][::-1]):
            with self.assertRaises(AppError):
                replay.validate(dict(self.spec, choices=values))


class Rehearsal(unittest.TestCase):
    def setUp(self):
        self.f = test_lab3.Laboratory()
        self.addCleanup(self.f.doCleanups)
        self.f.setUp()

    def probe(self, **params):
        return self.f.call("sim.rehearsal",**params)

    def test_role_site_and_clock(self):
        draft = replay.draft()
        for bad in (dict(token=self.f.login("service")), dict(site="Sued"),
                    dict(document="[]"),dict(cmd="custom"),dict(path="x")):
            with self.subTest(fields=list(bad)),self.assertRaises(AppError):
                self.probe(draft=draft,**bad)
        self.f.play("start")
        with self.assertRaises(AppError):
            self.probe(draft=draft)

    def test_rush_variant_and_restart_isolate_active_shift(self):
        self.f.cmd("sim.life",cmd="series",action="start",code="club",seed=43,revision=0)
        self.f.play("advance",minutes=16)
        current = self.f.call()
        self.assertEqual(current["series"]["active"]["elapsed"],16)
        first = self.probe(draft=replay.draft())
        file = first["file"]
        self.assertFalse(first["compared"])
        self.assertNotIn("contract",json.dumps(file))
        self.assertNotIn("member",json.dumps(file))
        self.assertNotIn("@",json.dumps(first))
        values = file["expected"]
        self.assertEqual((values["mails"],values["measured"],values["blocked"]),(1,120,112))
        self.assertEqual((values["solved"],values["visits"],values["missed"]),(3,10,0))
        self.f.launch()
        again = self.probe(document=json.dumps(file))
        self.assertTrue(again["compared"])
        self.assertEqual(again["differences"],[])
        self.assertEqual(again["frames"],first["frames"])
        self.assertEqual(again["file"],file)
        after = self.f.call()
        for key in ("series","inside","game","life","training","events36"):
            self.assertEqual(current[key],after[key])
        self.assertEqual(self.f.call("ops.view")["mailTotal"],1)
        self.assertEqual(self.f.call(site="Sued")["series"]["attempts"],0)

    def test_gate_in_suEd_with_video_and_delayed_action(self):
        s = replay.draft("gate",site="Sued",remote=True)
        s["choices"][0].update(minute=23,action="quick")
        s["choices"][1].update(action="wait")
        result = self.probe(site="Sued",draft=s)
        values = result["file"]["expected"]
        self.assertEqual(values["reports"],2)
        self.assertEqual((values["solved"],values["on_time"],values["missed"]),(3,2,1))
        self.assertIn(23,[frame["minute"] for frame in result["frames"]])
        self.assertEqual(result["decisions"][0]["offset"],23)
        self.assertEqual(self.f.call(site="Sued")["life"]["reports"],[])
        with self.assertRaises(AppError):
            self.probe(document=json.dumps(result["file"]))

    def test_new_pause_profile_keeps_legacy_timeline_distinct(self):
        raw = (Path(__file__).resolve().parents[1]/"Beispiele"/"Ansturm-Nord.json").read_text()
        old = replay.parse(raw)
        current = self.probe(draft=replay.draft())["file"]
        self.assertEqual(current["start"],dict(old["start"],profile="studio327"))
        self.assertEqual(current["choices"],old["choices"])
        for key in replay.METRICS:
            self.assertEqual(current["expected"][key],old["expected"][key],key)
        for key in ("base","timeline"):
            self.assertNotEqual(current["expected"][key],old["expected"][key],key)
        current["expected"]["timeline"] = old["expected"]["timeline"]
        self.assertEqual(self.probe(document=json.dumps(current))["differences"],["timeline"])
        self.assertEqual(self.probe(document=raw)["file"],old)

    def test_exact_differences_instead_of_accepting_wrong_expected(self):
        file = self.probe(draft=replay.draft("gate"))["file"]
        file["expected"]["solved"] = 0
        file["expected"]["timeline"] = "0"*64
        result = self.probe(document=json.dumps(file))
        self.assertEqual(set(result["differences"]),{"solved","timeline"})
        self.assertEqual(result["file"]["expected"]["solved"],4)
        self.assertEqual(result["expected"],file["expected"])
        self.assertIn("inspect",[d["cmd"] for d in result["decisions"]])

    def test_separate_probes_repeated_and_concurrent(self):
        spec = replay.draft("gate",seed=87, strategy="wait")
        with ThreadPoolExecutor(2) as pool:
            outcomes = list(pool.map(lambda _:self.probe(draft=spec), range(2)))
        self.assertEqual(outcomes[0],outcomes[1])
        self.assertEqual(outcomes[0]["decisions"],[])
        self.assertEqual(self.f.call()["series"]["attempts"],0)

    def test_club_wait_and_time_order(self):
        spec = replay.draft("club", strategy="wait")
        result = self.probe(draft=spec)
        expected = result["file"]["expected"]
        self.assertEqual((expected["visits"],expected["solved"],expected["missed"],expected["mails"]),
                         (12,0,4,2))
        times = [frame["minute"] for frame in result["frames"]]
        self.assertEqual(times,sorted(set(times)))
        self.assertEqual(times[-1],150)


if __name__=="__main__":
    unittest.main()
