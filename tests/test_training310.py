"""Bestätigte Übungen, Tagesreihen und Vorlagen nur im eigenen Konto."""
from concurrent.futures import ThreadPoolExecutor
from unittest import TestCase
from app.common import sim_time, AppError
from tests import test_workout39 as old

LIFT, RIDE = old.LIFT, old.RIDE


class Progress(TestCase):
    def setUp(self):
        fixture = self.training = old.Workout()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        self.call, self.log, self.read = fixture.call, fixture.log, fixture.read
        self.complete = fixture.complete

    def stats(self, days=7, **data):
        return self.call("progress", days=days, **data)

    def test_strict_scope_version_and_selection(self):
        self.complete(LIFT)
        key = self.stats()["selected"]
        for role in ("admin", "technik", "finanzen", "service", "team2"):
            self.assertRaises(AppError, self.stats, user=role, location="Sued" if role=="team2" else "Nord")
        self.assertFalse(self.stats(user="gast")["points"])
        self.assertRaises(AppError, self.stats, user="gast", exercise=key)
        self.assertRaises(AppError, self.stats, location="Sued")
        self.assertRaises(AppError, self.stats, member_id=5)
        self.assertRaises(AppError, self.stats, version=True)
        for days in (0, 27, True, 28.0, "7", None):
            self.assertRaises(AppError, self.stats, days)
        for choice in ("", "T", True, None, "A"*64, "0"*64):
            self.assertRaises(AppError, self.stats, exercise=choice)

    def test_no_phantom_series_for_open_discarded_or_old_workouts(self):
        with sim_time("2026-09-10T09:00"):
            self.complete(RIDE)
        self.log("start")
        self.log("add", **LIFT)
        self.assertFalse(self.stats(84)["points"])
        self.log("discard", confirmed=True)
        s = self.stats(84)
        self.assertEqual(len(s["daily"]),84)
        self.assertEqual(s["previous"],dict(elapsed=0, count=1))
        self.assertEqual(s["points"],[])
        self.assertIsNone(s["selected"])

    def test_boundary_days_and_future_excluded(self):
        for stamp in ("13T23:59","14T00:00","20T23:59","21T00:00","27T09:00","27T09:01"):
            with sim_time("2026-12-"+stamp):
                self.complete(LIFT)
        s = self.stats()
        self.assertEqual([x["count"] for x in s["daily"]],[1,0,0,0,0,0,1])
        self.assertEqual(s["previous"]["count"],2)
        self.assertEqual([x["date"] for x in s["points"]],["2026-12-21","2026-12-27"])
        self.assertEqual(self.stats(28)["exercises"][0]["sessions"],5)

    def test_timeline_counts_cross_midnight_and_dst_pause(self):
        with sim_time("2026-10-24T23:50"):
            self.log("start")
            self.log("add", **RIDE)
        with sim_time("2026-10-25T02:25",fold=0):
            self.log("pause")
        with sim_time("2026-10-25T02:25",fold=1):
            self.log("resume")
        with sim_time("2026-10-25T03:00"):
            self.log("finish", confirmed=True)
            data = self.stats()
            self.assertEqual(data["daily"][-1],dict(date="2026-10-25",count=1,elapsed=190*60))
            self.assertEqual(data["daily"][-2]["count"],0)
            self.assertEqual(data["points"][0]["seconds"],480)

    def test_many_entries_per_day_and_unicode_names(self):
        self.complete(dict(LIFT,name=" Rücken  "), dict(LIFT,name="RÜCKEN",grams=28500),
                      dict(RIDE,name="Rücken"))
        self.complete(dict(LIFT,name="rücken"), dict(RIDE,name="Rücken",meters=0))
        data = self.stats()
        self.assertEqual(len(data["exercises"]),2)
        self.assertEqual(data["daily"][-1]["count"],2)
        keys = {x["kind"]:x["key"] for x in data["exercises"]}
        a,b = [self.stats(exercise=keys[k])["points"][0] for k in ("strength","cardio")]
        self.assertEqual(a,dict(date="2026-12-27",count=2,sets=3,maxGrams=28500,reps=30))
        self.assertEqual(b,dict(date="2026-12-27",count=2,sets=2,seconds=960,meters=2500))

    def test_progress_across_pages_uses_only_finished_sessions(self):
        for day in range(10,27):
            with sim_time(f"2026-12-{day}T08:00"):
                self.complete(LIFT)
        self.log("start")
        self.log("add",**LIFT)
        self.assertEqual(len(self.read()["history"]),6)
        self.assertEqual(len(self.stats(28)["points"]),17)
        self.assertEqual(len(self.stats()["points"]),6)
        self.assertEqual(self.stats()["previous"]["count"],7)

    def test_isolated_second_site_and_exercise_token(self):
        manager = self.training.fixture.f
        manager.users["team2-training"] = manager.app.request("", "register", dict(
            site="Sued", login="team2-training", name="Oli Probe", email="oli310@example.invalid",
            password="Nur lokal fuer Tests 310", birth="1990-10-12", consent="yes"))["session"]
        second = dict(user="team2-training",location="Sued")
        first = self.complete(LIFT)
        self.assertRaises(AppError,self.log,"start",template_id=first,**second)
        self.log("start",**second)
        self.log("add",**dict(LIFT,reps=8),**second)
        self.log("finish",confirmed=True,**second)
        self.assertNotEqual(self.stats(**second)["selected"],self.stats()["selected"])
        self.assertEqual(self.stats(**second)["points"][0]["reps"],8)
        self.assertEqual(self.stats()["points"][0]["reps"],10)
        self.assertRaises(AppError,self.stats,exercise=self.stats()["selected"],**second)

    def test_frequently_used_exercise_stays_visible_at_selection_limit(self):
        for offset in (0,60):
            self.complete(*(dict(LIFT,name=f"Station {offset+i}") for i in range(60)))
        self.complete(RIDE)
        self.complete(RIDE)
        report = self.stats()
        self.assertTrue(report["truncated"])
        self.assertEqual(len(report["exercises"]),120)
        self.assertEqual(report["exercises"][0]["name"],"Rad")
        self.assertEqual(report["points"][0]["count"],2)
        self.assertEqual(report["daily"][-1]["count"],4)

    def test_template_only_from_own_finished_session(self):
        identifier = self.complete(LIFT,RIDE)
        for ref in (0,True,None,-1,str(identifier),identifier+1):
            self.assertRaises(AppError,self.log,"start",template_id=ref)
        self.assertRaises(AppError,self.log,"start",template_id=identifier,user="gast")
        self.assertIsNone(self.read(user="gast")["active"])
        self.assertIsNone(self.read()["active"])
        self.assertRaises(AppError,self.read,withTemplate=1)

    def test_template_is_opt_in_and_does_not_count_suggestions(self):
        identifier = self.complete(LIFT,RIDE)
        self.log("start", template_id=identifier)
        ordinary = self.read()["active"]
        self.assertEqual(ordinary["entries"],[])
        self.assertNotIn("template",ordinary)
        active = self.read(withTemplate=True)["active"]
        self.assertEqual(active["template"]["total"],2)
        self.assertEqual(active["template"]["id"],identifier)
        self.assertEqual(len(active["template"]["pending"]),2)
        self.assertRaises(AppError,self.log,"finish",confirmed=True)
        self.assertEqual(self.stats()["daily"][-1]["count"],1)
        self.log("discard",confirmed=True)
        self.log("start")
        self.assertNotIn("template",self.read(withTemplate=True)["active"])

    def test_template_inputs_confirmed_individually_and_history_unchanged(self):
        identifier = self.complete(LIFT,RIDE)
        self.log("start",template_id=identifier)
        template = self.read(withTemplate=True)["active"]["template"]
        n = template["pending"][0]["number"]
        self.assertRaises(AppError,self.log,"add",suggestion=n,**RIDE)
        self.assertRaises(AppError,self.log,"add",suggestion=n+3,**LIFT)
        self.log("add",suggestion=n,**dict(LIFT,reps=7))
        self.assertRaises(AppError,self.log,"add",suggestion=n,**LIFT)
        self.log("finish", confirmed=True)
        new,old_session = self.read(withTemplate=True)["history"]
        self.assertNotIn("template",new)
        self.assertEqual(new["summary"][0]["reps"],7)
        self.assertEqual(len(new["entries"]),1)
        self.assertEqual(old_session["entries"],template["pending"])

    def test_restart_remove_and_reoffer(self):
        identifier = self.complete(LIFT,LIFT)
        self.log("start",template_id=identifier)
        ref = self.read(withTemplate=True)["active"]["template"]["pending"][0]["number"]
        self.log("add",suggestion=ref,**LIFT)
        self.training.fixture.f.login()
        active = self.read(withTemplate=True)["active"]
        self.assertEqual(len(active["template"]["pending"]),1)
        self.log("remove",number=active["entries"][0]["number"],confirmed=True)
        self.assertEqual(self.read(withTemplate=True)["active"]["template"]["pending"][0]["number"],ref)
        self.log("add",suggestion=ref,**LIFT)
        self.assertEqual(len(self.read()["active"]["entries"]),1)

    def test_duplicate_suggestion_with_same_request_returns_receipt(self):
        identifier = self.complete(LIFT,RIDE)
        started = self.log("start",template_id=identifier)
        ref = self.read(withTemplate=True)["active"]["template"]["pending"][0]["number"]
        def add(_):
            with sim_time("2026-12-27T09:05"):
                return self.call("logWorkout",step="add",id=started["id"],revision=started["revision"],
                                 suggestion=ref,request_id="vorlage-test-parallel",**LIFT)
        with ThreadPoolExecutor(max_workers=2) as pool:
            receipts = list(pool.map(add, range(2)))
        self.assertEqual(sum(r.get("duplicate",False) for r in receipts),1)
        active = self.read(withTemplate=True)["active"]
        self.assertEqual(len(active["entries"]),1)
        self.assertEqual(len(active["template"]["pending"]),1)
