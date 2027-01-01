"""Geführte Schichten in einer flüchtigen, getrennten Laborumgebung."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
import unittest

from app import sim_engine, sim_shifts, simulator
from app.common import AppError
from app.db import connect
from tests import test_lab3


class Shifts(unittest.TestCase):
    def setUp(self):
        self.f=f=test_lab3.Laboratory()
        self.addCleanup(f.doCleanups)
        f.setUp()
        cfg=f.call()["events36"]
        f.life("event_settings",revision=cfg["revision"],cancelArrivals=True,
               settings=dict(cfg["settings"],mode="test",telemetry=True,counter=True,
                             visits=0,automatic=False,pilot=False,incidentRate=0,wear=False,
                             returnRate=0,social=False,perDay=0))

    def control(self,action="start",code="rush",revision=0,**params):
        if action=="start":
            params.setdefault("seed",42)
        return self.f.cmd("sim.life",cmd="series",action=action,code=code,revision=revision,**params)["series"]

    def test_idle_legacy_and_invalid_input(self):
        initial=self.f.call()["series"]
        self.assertEqual(len(initial["plans"]),3)
        for args in (dict(seed=True),dict(seed=0),dict(seed=1000000),dict(seed="42"),
                     dict(revision=True),dict(code=[]),dict(action="unknown"),dict(action="next"),
                     dict(action="cancel"),dict(steps=[]),dict(token=self.f.login("service"))):
            with self.subTest(args=list(args)),self.assertRaises(AppError):
                self.control(**args)
        self.assertEqual(self.f.call()["series"],initial)
        with closing(connect(self.f.path)) as db:
            self.assertNotIn("shifts38",simulator.read(db,"sim.game2.Nord"))

    def test_old_pause_profile_requires_fresh_lab(self):
        with self.assertRaises(AppError):
            self.control(replayProfile="unknown")
        self.control()
        self.control("cancel",revision=1)
        with self.assertRaises(AppError):
            self.control(revision=2,replayProfile="studio39")
        self.assertEqual(self.control(revision=2)["attempts"],2)

    def test_start_replay_and_retry_after_manager_restart(self):
        initial=self.f.call()["events36"]["settings"]
        before=self.control(request_id="start-request-38")
        self.assertEqual(before["active"]["elapsed"],0)
        self.assertEqual(self.control(request_id="start-request-38"),before)
        self.assertEqual(self.f.call()["events36"]["settings"],initial)
        with self.assertRaises(AppError):
            self.control(code="club",request_id="start-request-38")
        with self.assertRaises(AppError):
            self.control(revision=1)
        a=self.control("next",revision=1,request_id="next-request-38")
        self.f.launch()
        self.assertEqual(self.control("next",revision=1,request_id="next-request-38"),a)
        self.assertEqual(a["active"]["metrics"]["visits"],2)
        self.assertEqual(self.f.call(site="Sued")["series"]["attempts"],0)

    def test_seed_controls_planned_guests_but_preserves_profile(self):
        a=self.control()["active"]
        self.control("cancel",revision=1)
        b=self.control(revision=2)["active"]
        self.control("cancel",revision=3)
        c=self.control(revision=4,seed=43)["active"]
        self.assertEqual(a["steps"],b["steps"])
        self.assertNotEqual(b["steps"],c["steps"])
        self.assertEqual(b["profile"],c["profile"])
        self.assertEqual(self.f.call()["game"]["seed"],42)

    def test_cancel_stops_pending_group_and_leaves_prior_visitors(self):
        self.control()
        run=self.control("next",revision=1)
        stopped=self.control("cancel",revision=run["revision"])
        self.assertEqual(stopped["history"][0]["status"],"cancelled")
        self.assertEqual(stopped["history"][0]["elapsed"],1)
        self.assertEqual(len(self.f.call()["inside"]),2)
        self.f.play("advance",minutes=40)
        self.assertEqual(self.f.call()["series"],stopped)
        self.assertEqual(self.f.call()["game"]["counts"]["visits"],2)
        self.assertEqual(self.f.call("ops.view")["mailTotal"],0)

    def test_fast_forward_exact_terminal_minute_and_independent_mission(self):
        self.f.life("campaign",action="start",code="rush",revision=0)
        self.control()
        self.f.play("advance",minutes=130)
        view=self.f.call()
        self.assertIsNone(view["series"]["active"])
        r=view["series"]["history"][0]
        self.assertEqual(r["elapsed"],120)
        self.assertEqual(r["asOf"],r["dueAt"])
        self.assertEqual(r["metrics"]["visits"],10)
        self.assertEqual(r["metrics"]["missed"],3)
        self.assertEqual(view["campaign"]["active"]["left"],50)
        self.assertEqual(self.f.call("ops.view")["mailTotal"],1)
        self.assertNotIn("member_id",json.dumps(r))
        self.assertNotIn("@",json.dumps(r))
        self.f.play("advance",minutes=50)
        self.assertEqual(self.f.call()["series"]["history"][0],r)

    def test_machine_and_post_at_precise_minutes_with_decision(self):
        self.control()
        self.f.play("advance",minutes=8)
        m=self.f.call()
        self.assertEqual(next(x for x in m["training"]["stations"] if x["id"]=="run1")["hold"],"broken")
        self.assertEqual(self.f.call("ops.view")["mailTotal"],0)
        r=self.control("next",revision=m["series"]["revision"])["active"]
        self.assertEqual(r["elapsed"],11)
        self.assertEqual(r["steps"][2]["status"],"received")
        case=m["life"]["cases"][0]
        self.f.life("resolve",id=case["id"],choice=case["choices"][0]["id"])
        r=self.f.call()["series"]
        self.assertEqual(r["active"]["metrics"]["on_time"],1)
        self.assertEqual(r["active"]["decisions"],[dict(offset=11,cmd="resolve",id=case["id"],choice="coach")])
        self.assertEqual(self.control("finish",revision=r["revision"])["history"][0]["metrics"]["missed"],2)

    def test_gate_presents_real_extra_and_no_synthetic_mail(self):
        self.control(code="gate")
        self.f.play("advance",minutes=6)
        a=self.f.call()
        self.assertEqual(a["life"]["unregistered"],1)
        self.assertEqual(a["life"]["cases"][0]["kind"],"tailgate")
        self.assertEqual(a["life"]["booked"]+1,a["life"]["physical"])
        self.control("finish",code="gate",revision=a["series"]["revision"])
        self.assertEqual(self.f.call("ops.view")["mailTotal"],0)

    def test_club_generates_post_on_selected_site_only(self):
        self.control(code="club")
        r=self.control("finish",code="club",revision=1)["history"][0]
        self.assertEqual((r["elapsed"],r["metrics"]["visits"]),(150,12))
        self.assertEqual([x["status"] for x in r["steps"] if x["type"]=="mail"],["received","received"])
        self.assertEqual(self.f.call("ops.view")["mailTotal"],2)
        self.assertEqual(self.f.call("ops.view",site="Sued")["mailTotal"],0)

    def test_parallel_decisions_advance_once(self):
        self.control()
        def execute(i):
            try:
                self.control("next",revision=1,request_id="parallel-shift-38-"+str(i))
            except AppError:
                return False
            return True
        with ThreadPoolExecutor(3) as pool:
            self.assertEqual(sum(pool.map(execute,range(3))),1)
        self.assertEqual(self.f.call()["series"]["active"]["elapsed"],1)

    def test_history_bound_and_stale_cancel(self):
        for i in range(10):
            self.control(revision=i*2)
            v=self.control("cancel",revision=i*2+1)
        self.assertEqual([x["number"] for x in v["history"]],list(range(10,2,-1)))
        self.control(revision=20)
        with self.assertRaises(AppError):
            self.control("cancel",revision=19)

    def test_saturated_case_queue_marks_blocked_step(self):
        for _ in range(sim_shifts.sim_life.MAX_OPEN):
            self.f.life("spawn",kind="pause")
        self.control()
        self.f.play("advance",minutes=8)
        self.assertEqual(self.f.call()["series"]["active"]["steps"][1]["status"],"blocked")

    def test_year_boundary_and_daylight_saving_endpoints(self):
        def set_clock(stamp,elapsed):
            with closing(connect(self.f.path)) as db,db:
                state=simulator.read(db,"sim.game2.Nord")
                state.update(at=stamp,elapsed=elapsed,primed=True)
                simulator.write(db,"sim.game2.Nord",state)
        set_clock("2026-03-29T01:00",0)
        self.assertEqual(self.control()["active"]["dueAt"],"2026-03-29T04:00+02:00")
        self.control("cancel",revision=1)
        set_clock("2026-10-25T01:00",0)
        self.assertEqual(self.control(revision=2)["active"]["dueAt"],"2026-10-25T02:00+01:00")
        self.control("cancel",revision=3)
        set_clock("2026-12-27T09:00",366*sim_engine.MINUTES-119)
        with self.assertRaises(AppError):
            self.control(revision=4)
