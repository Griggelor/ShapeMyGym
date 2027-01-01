"""Übernahme echter, im Wegwerfstand gespielter Serien. Vergleich mit dem Labor von 3.9."""
from copy import deepcopy
from pathlib import Path
import json
import unittest

from app import sim_capture, sim_life, sim_replay, sim_shifts
from tests import test_lab3


class Transfer(unittest.TestCase):
    def setUp(self):
        self.f=f=test_lab3.Laboratory()
        self.addCleanup(f.doCleanups)
        f.setUp()

    def start(self,code="rush",site="Nord",seed=42,remote=False):
        self.site=site
        self.code=code
        cfg=self.f.call(site=site)["events36"]
        self.f.life("event_settings",site=site,revision=cfg["revision"],cancelArrivals=True,
                    settings=dict(cfg["settings"],mode="test",telemetry=True,counter=True,
                                  visits=0,automatic=False,pilot=False,incidentRate=0,wear=False,
                                  returnRate=0,social=False,perDay=0))
        if remote:
            self.f.life("settings",site=site,settings=dict(unstaffed=True,detection="video",signal="normal"))
        self.control("start",seed=seed)

    def control(self,action,**kw):
        revision=self.f.call(site=self.site)["series"]["revision"]
        return self.f.cmd("sim.life",site=self.site,cmd="series",action=action,code=self.code,
                          revision=revision,**kw)["series"]

    def finish(self):
        return self.control("finish")["history"][0]["transfer"]

    def test_decision_time_action_and_implicit_wait(self):
        self.start(seed=1021)
        self.f.play("advance",minutes=11)
        case=self.f.call()["life"]["cases"][0]
        self.f.life("resolve",id=case["id"],choice=case["choices"][1]["id"])
        result=self.finish()
        expected=sim_replay.draft(seed=1021,strategy="wait")
        expected["choices"][0].update(action="quick",minute=11)
        self.assertEqual(result,dict(draft=expected,selected=1,skipped=2,outside=0))
        state=self.f.call()
        probe=self.f.call("sim.rehearsal",draft=result["draft"])
        self.assertEqual(probe["decisions"][0]["offset"],11)
        self.assertEqual(probe["file"]["expected"]["missed"],2)
        after=self.f.call()
        for key in ("series","game","campaign","life","training"):
            self.assertEqual(state[key],after[key])

    def test_unrelated_case_of_same_kind_same_minute(self):
        self.start()
        self.f.play("advance",minutes=8)
        cases=self.f.life("spawn",kind="machine")["cases"]
        self.assertEqual(len(cases),2)
        planned,other=sorted(cases,key=lambda item:item["id"])
        self.f.life("resolve",id=other["id"],choice=other["choices"][1]["id"])
        self.f.play("advance",minutes=2)
        self.f.life("resolve",id=planned["id"],choice=planned["choices"][0]["id"])
        result=self.finish()
        self.assertEqual(result["outside"],2)
        self.assertEqual(result["draft"]["choices"][0],dict(minute=10,event="machine",action="care"))

    def test_unstaffed_sued_survives_restart(self):
        self.start("gate","Sued",22,True)
        self.f.play("advance",site=self.site,minutes=6)
        self.f.launch()
        cases=self.f.life("inspect",site=self.site)["cases"]
        case=next(x for x in cases if x["kind"]=="tailgate")
        payload=dict(site=self.site,id=case["id"],choice=case["choices"][0]["id"],request_id="transfer-retry-310")
        self.f.life("resolve",**payload)
        self.f.life("resolve",**payload)
        result=self.finish()
        expected=sim_replay.draft("gate",22,self.site,True,"wait")
        expected["choices"][0]["action"]="care"
        self.assertEqual(result,dict(draft=expected,selected=1,skipped=3,outside=1))
        self.f.launch()
        self.assertEqual(self.f.call(site=self.site)["series"]["history"][0]["transfer"],result)
        self.assertEqual(self.f.call()["series"]["history"],[])

    def test_active_cancelled_and_missing_steps(self):
        self.start("club")
        self.assertNotIn("transfer",self.f.call()["series"]["active"])
        row=self.control("cancel")["history"][0]
        self.assertEqual(set(row["transfer"]),{"reason"})

    def test_blocked_scene_is_never_an_explicit_wait(self):
        self.start()
        for _ in range(sim_life.MAX_OPEN):
            self.f.life("spawn",kind="pause")
        self.assertIn("blockiert",self.finish()["reason"])

    def test_idle_club_records_only_plan(self):
        self.start("club")
        result=self.finish()
        self.assertEqual(result["draft"],sim_replay.draft("club",strategy="wait"))
        self.assertEqual(result["skipped"],4)
        text=json.dumps(result)
        for word in ("case","user","member","task","contract","session","body","@","request_id"):
            self.assertNotIn(word,text)

    def test_legacy_replay_files_still_match(self):
        for name in ("Ansturm-Nord","Ferndienst-Sued"):
            raw=(Path(__file__).resolve().parents[1]/"Beispiele"/(name+".json")).read_text()
            spec=sim_replay.parse(raw)
            check=self.f.call("sim.rehearsal",site=spec["start"]["site"],document=raw)
            self.assertFalse(check["differences"],(name,check["differences"],check["file"]["expected"]))
            self.assertEqual(check["file"],spec)


class InvalidRecord(unittest.TestCase):
    def setUp(self):
        self.row=dict(status="finished",elapsed=120,duration=120,omitted=0,seed=42,code="rush",
                      profile=dict(unstaffed=False),steps=sim_shifts._template("rush"),decisions=[])
        self.links=[]
        for i,s in enumerate(self.row["steps"]):
            s["status"]={"group":"arrived","mail":"received","scene":"opened"}[s["type"]]
            if s["type"]=="scene":
                self.links.append(dict(at=s["offset"],event=s["kind"],case=10+i))

    def test_missing_old_or_ambiguous_link(self):
        for links in (None,[],self.links[:2],[self.links[0]]*3,list(reversed(self.links))):
            self.assertEqual(set(sim_capture.transfer("Nord",self.row,links)),{"reason"})
        for field,value in (("at",12),("case",True),("case",self.links[1]["case"]),("event","heat")):
            links=deepcopy(self.links)
            links[0][field]=value
            self.assertIn("reason",sim_capture.transfer("Nord",self.row,links))

    def test_truncated_or_unsupported(self):
        for patch in (dict(omitted=1),dict(elapsed=119),dict(seed=0),dict(seed=True)):
            self.assertIn("reason",sim_capture.transfer("Nord",dict(self.row,**patch),self.links))
        self.row["steps"][2]["status"]="unsupported"
        self.assertIn("reason",sim_capture.transfer("Nord",self.row,self.links))

    def test_unsupported_choice_bad_time_or_double_action(self):
        valid=dict(id=self.links[0]["case"],cmd="resolve",choice="coach",offset=8)
        for decisions in ([valid,valid],[dict(valid,offset=1)],[dict(valid,offset=True)],
                          [dict(valid,offset=100)],[dict(valid,choice="other")]):
            row=dict(self.row,decisions=decisions)
            self.assertIn("reason",sim_capture.transfer("Nord",row,self.links))
        self.assertIn("draft",sim_capture.transfer("Nord",dict(self.row,decisions=[valid]),self.links))
