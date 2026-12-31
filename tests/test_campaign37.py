"""Spielwertung, Fristen, Auftragswiederholung und unabhängige Standorte."""
import json
import unittest

from app import sim_campaign as game, sim_engine
from app.common import AppError
from tests import test_lab3


class Goals(unittest.TestCase):
    def setUp(self):
        self.s = sim_engine.initial()
        self.events = []
        self.emit = lambda kind, row:self.events.append((kind,row))

    def control(self, action="start", code="rush", **kw):
        body = dict(cmd="campaign",action=action,code=code,revision=game.view(self.s)["revision"])
        game.control(self.s, {**body,**kw}, self.emit)

    def test_idle_legacy_view_is_read_only(self):
        before=json.dumps(self.s,sort_keys=True)
        a=game.view(self.s)
        self.assertEqual(len(a["chapters"]),5)
        self.assertEqual(a["stars"],0)
        self.assertIsNone(a["active"])
        self.assertEqual(game.deadlines(self.s),[])
        game.checkpoint(self.s,self.emit)
        self.assertEqual(json.dumps(self.s,sort_keys=True),before)
        self.assertFalse(self.events)

    def test_start_rejects_running_invalid_or_duplicate_without_write(self):
        self.s["running"]=True
        with self.assertRaises(AppError):
            self.control()
        self.s["running"]=False
        for opts in [dict(action="unknown"),dict(code=None),dict(code=[]),dict(revision=False),
                     dict(revision=1),dict(stars=4)]:
            with self.subTest(opts=opts),self.assertRaises(AppError):
                self.control(**opts)
        self.assertNotIn("campaign",self.s)
        self.control()
        with self.assertRaises(AppError):
            self.control(code="care")
        with self.assertRaises(AppError):
            self.control("finish")
        with self.assertRaises(AppError):
            self.control("abandon",code="club")
        with self.assertRaises(AppError):
            self.control("abandon",revision=0)
        self.assertEqual(len(self.events),1)

    def test_compulsory_goal_baseline_records_and_restart(self):
        totals=dict(completed=9,minutes=1234)
        self.s["season"]=dict(totals=totals)
        self.control()
        totals.update(minutes=2234)
        active=game.view(self.s)["active"]
        self.assertTrue(active["goals"][1]["done"])
        self.assertEqual(active["stars"],0)
        totals.update(completed=13)
        self.control("finish")
        self.assertEqual(game.view(self.s)["stars"],2)
        self.control()
        self.assertFalse(any(g["done"] for g in game.view(self.s)["active"]["goals"]))
        totals.update(completed=17)
        self.control("finish")
        self.assertEqual(game.view(self.s)["stars"],2)
        self.control()
        totals.update(completed=25,minutes=2600)
        self.control("finish")
        view=game.view(self.s)
        self.assertEqual([x["stars"] for x in view["history"]],[3,1,2])
        self.assertEqual(view["rank"],"Schrittmacher")
        self.assertEqual(view["stars"],3)
        view["history"][0]["goals"][0]["value"]=0
        self.assertTrue(game.view(self.s)["history"][0]["goals"][0]["value"])

    def test_changed_profile_stays_practice_until_next_attempt(self):
        self.control(code="care")
        self.s["events36"]={"mode":"test"}
        game.checkpoint(self.s,self.emit)
        self.s["events36"]={"mode":"game"}
        self.s["life"]={"solved":2,"on_time":2,"replies":1}
        game.checkpoint(self.s,self.emit)
        self.control("finish",code="care")
        data=game.view(self.s)
        self.assertEqual(data["stars"],0)
        self.assertEqual(data["chapters"][1]["testBest"],3)
        self.control(code="care")
        self.assertFalse(game.view(self.s)["active"]["practice"])

    def test_archived_station_usage_survives_sale_and_repurchase(self):
        self.s["training"]=dict(stations={"run3":{"used":9},"run1":{"used":44}})
        self.control(code="expansion")
        del self.s["training"]["stations"]["run3"]
        self.s["build"]={"archive":{"run3":{"used":12}},"operating":0,"ownership":{},
                         "purchases":72000,"proceeds":56000,"revision":0,"orders":{},"journal":[]}
        self.s["training"]["stations"]["bells2"]={"used":1}
        self.assertEqual(game.view(self.s)["active"]["goals"][0]["value"],4)
        self.control("abandon",code="expansion")
        self.assertEqual(game.view(self.s)["stars"],0)

    def test_campaign_tiers_history_cap_and_model_margin(self):
        totals=dict(completed=0,minutes=0,social=0,returning=0,valueCent=0,costCent=0)
        self.s["season"]=dict(totals=totals,activeDays=0,regulars=0)
        self.control()
        totals.update(completed=8,minutes=270)
        self.control("finish")
        self.control(code="care")
        self.s["life"] = dict(solved=2,on_time=2,replies=1)
        self.control("finish",code="care")
        self.control(code="expansion")
        self.s["training"] = dict(stations=dict(run3=dict(used=8)))
        totals.update(completed=20)
        self.control("finish",code="expansion")
        self.control(code="club")
        self.s["season"].update(activeDays=5)
        totals.update(returning=12,social=32)
        self.control("finish",code="club")
        self.control(code="legend")
        totals.update(completed=240,valueCent=75000)
        self.s["season"].update(regulars=12)
        self.control("finish",code="legend")
        for _ in range(13):
            self.control()
            self.control("abandon")
        v=game.view(self.s)
        self.assertEqual(v["stars"],15)
        self.assertEqual(v["rank"],"Legende")
        self.assertEqual(v["more"],0)
        self.assertEqual(len(v["history"]),12)
        self.assertEqual(v["attempts"],18)
        self.control(code="legend")
        totals.update(valueCent=155000,costCent=5300)
        v=game.view(self.s)
        self.assertEqual(v["active"]["goals"][2]["value"],74700)
        self.assertFalse(v["active"]["goals"][2]["done"])

    def test_dst_in_both_directions_and_year_limit(self):
        for stamp,due in [("2026-03-29T01:00","2026-03-29T05:00+02:00"),
                          ("2026-10-25T01:00","2026-10-25T03:00+01:00")]:
            self.s["at"]=stamp
            self.control()
            self.assertEqual(game.view(self.s)["active"]["dueAt"],due)
            self.control("abandon")
        self.s["elapsed"]=game.MAX_TIME-180
        with self.assertRaises(AppError):
            self.control(code="club")
        self.control()
        self.assertEqual(game.deadlines(self.s),[game.MAX_TIME])
        self.s["elapsed"]=game.MAX_TIME
        game.checkpoint(self.s,self.emit)
        game.checkpoint(self.s,self.emit)
        self.assertEqual(game.deadlines(self.s),[])
        self.assertEqual(game.view(self.s)["history"][0]["reason"],"timeout")
        self.assertEqual(len(self.events),6)


class CampaignLab(unittest.TestCase):
    def setUp(self):
        self.f = test_lab3.Laboratory()
        self.addCleanup(self.f.doCleanups)
        self.f.setUp()
        self.f.play("settings",settings=dict(visits=0,pilot=False,incidentRate=0,seed=42))
        self.f.life("settings",settings={"automatic":False})

    def mission(self,action="start",revision=0,code="rush",**kw):
        return self.f.cmd("sim.life",cmd="campaign",action=action,code=code,revision=revision,**kw)["campaign"]

    def test_permission_idempotence_persistence_and_independent_sites(self):
        with self.assertRaises(AppError):
            self.mission(token=self.f.login("service"))
        before=self.f.call("state")["finance"]["invoices"]
        first=self.mission(request_id="campaign-test-001")
        self.f.launch()
        self.assertEqual(self.mission(request_id="campaign-test-001"),first)
        with self.assertRaises(AppError):
            self.mission(code="care",request_id="campaign-test-001")
        self.assertFalse(self.f.call(site="Sued")["campaign"]["active"])
        self.assertEqual(self.mission("abandon",1)["history"][0]["reason"],"abandon")
        self.assertIsNone(self.mission(request_id="campaign-test-001")["active"])
        self.assertEqual(self.f.call("state")["finance"]["invoices"],before)

    def test_wave_deadline_and_frozen_outcome(self):
        self.mission()
        self.f.life("wave",count=10)
        state=self.f.cmd("sim.play",cmd="advance",minutes=159)
        active=state["campaign"]["active"]
        self.assertEqual(active["left"],1)
        self.assertEqual(active["goals"][0]["value"],state["season"]["completed"])
        self.assertGreater(active["stars"],0)
        state=self.f.cmd("sim.play",cmd="advance",minutes=5)
        view=state["campaign"]
        self.assertIsNone(view["active"])
        self.assertEqual(view["history"][0]["minutes"],180)
        self.assertEqual(view["history"][0]["endedAt"][-5:],"12:00")
        self.f.launch()
        self.f.life("wave",count=4)
        self.f.play("advance",minutes=180)
        self.assertEqual(self.f.call()["campaign"],view)

    def test_empty_day_jump_does_not_count_later_deliveries(self):
        self.f.play("advance",minutes=3)
        self.mission(code="care")
        self.f.life("event_fire",type="scene",kind="machine",delay=95)
        self.f.play("advance",minutes=100)
        row=self.f.call()["campaign"]["history"][0]
        self.assertEqual(row["endedAt"][-5:],"10:33")
        self.assertEqual(row["minutes"],90)
        self.assertEqual(row["stars"],0)
        self.assertTrue(self.f.call()["life"]["cases"])

    def test_live_profile_change_and_replay_stays_training(self):
        self.mission()
        for mode in ("test","game"):
            conf=self.f.call()["events36"]
            self.f.life("event_settings",revision=conf["revision"],cancelArrivals=False,
                        settings=dict(conf["settings"],mode=mode))
        data=self.f.call()["campaign"]
        self.assertTrue(data["active"]["practice"])
        self.assertEqual(data["revision"],2)
        with self.assertRaises(AppError):
            self.mission("abandon",1)

    def test_staff_shift_from_two_manual_events_to_three_stars(self):
        self.mission(code="care")
        for kind in ("machine","locker"):
            state=self.f.life("event_fire",type="scene",kind=kind,delay=0)
            case=state["cases"][0]
            self.f.life("resolve",id=case["id"],choice=case["choices"][0]["id"])
        review=self.f.call()["life"]["reviews"][0]
        self.f.life("reply",id=review["id"],choice=review["choices"][0]["id"])
        outcome=self.mission("finish",revision=1,code="care")
        self.assertEqual(outcome["stars"],3)
        self.assertEqual([g["value"] for g in outcome["history"][0]["goals"]],[2,2,1])
        self.assertTrue(outcome["history"][0]["record"])
