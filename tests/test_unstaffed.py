"""Verbundtests für die Nachtschicht mit echten Kindprozessen und eigenen Spielständen."""
from contextlib import closing
from pathlib import Path
import tempfile
import json
import unittest

from app import lab_store, simulator, passage
from app.db import connect
from app.common import sim_time, AppError
from app.server import build
from labor_restore import install


class Night(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.path=lab_store.slot_path(1,self.root)
        t=sim_time("2026-12-27T16:53")
        t.__enter__()
        self.addCleanup(t.__exit__,None,None,None)
        self.addCleanup(self.stop)
        self.n=0
        self.launch()
        self.change("sim.play",cmd="settings",settings=dict(visits=0,pilot=False))
        self.settings(unstaffed=True,automatic=False)

    def launch(self):
        self.stop()
        self.server=build(self.path,simulator=True)
        self.request=self.server.service.request
        self.token=self.login("admin")

    def login(self,name):
        return self.request("","login",dict(login=name))["session"]

    def stop(self):
        if getattr(self,"server",None):
            self.server.server_close()
            self.server=None

    def call(self,op="state",site="Nord",token=None,**d):
        return self.request(token or self.token,op,dict(d,_site=site))

    def change(self,op,**d):
        self.n+=1
        d.setdefault("request_id",f"nacht-testlauf-{self.n}")
        return self.call(op,**d)

    def life(self,cmd,**d):
        return self.change("sim.life",cmd=cmd,**d)["life"]

    def settings(self,**d):
        return self.life("settings",settings=d)

    def advance(self,minutes):
        return self.change("sim.play",cmd="advance",minutes=minutes)["life"]

    def cases(self,**d):
        return self.call(**d)["incidents"]["cases"]

    def act(self,c,op,**data):
        return self.change("incidents."+op,id=c["id"],revision=c["revision"],**data)

    def ask(self,c,days=2):
        return self.act(c,"ask",event_id=c["candidates"][0]["event_id"],days=days)

    def bill(self,c,target="host",**kwargs):
        return self.act(c,"bill",target=target,confirm="yes",amount=990,**kwargs)

    def test_video_identification_expiry_draft_dispute_payment(self):
        self.settings(detection="video")
        life=self.life("passage",contract_id=4)
        self.assertEqual((life["physical"],life["booked"],life["unregistered"]),(2,1,1))
        case,=self.cases()
        self.assertEqual((case["at"],case["source"],case["count"]),("2026-12-27T08:00:00Z","video",2))
        self.assertEqual(case["candidates"][0]["member_id"],4)
        self.assertEqual(self.cases(site="Sued"),[])
        a=self.ask(case)
        with self.assertRaises(AppError):self.bill(a)
        self.assertEqual(self.advance(1440)["physical"],1)
        self.assertEqual(self.cases()[0]["status"],"asked")
        self.advance(1440)
        c=self.cases()[0]
        self.assertEqual(c["status"],"expired")
        self.assertIsNone(c["invoice_id"])
        invoice=self.bill(c,request_id="night-charge-001")["invoice_id"]
        self.assertTrue(self.bill(c,request_id="night-charge-001")["duplicate"])
        self.assertEqual(self.cases()[0]["open_amount"],990)
        self.advance(1440)
        def drafts():
            return [x for x in self.call()["finance"]["messages"] if x["invoice_id"]==invoice and x["status"]=="entwurf"]
        self.assertEqual(len(drafts()),1)
        self.change("finance.dispute",invoice_id=invoice)
        self.assertEqual(drafts(),[])
        self.assertTrue(self.cases()[0]["dispute"])
        self.change("finance.dispute",invoice_id=invoice)
        self.change("finance.pay",method="card",invoice_id=invoice)
        self.assertTrue(self.cases()[0]["paid"])

    def test_named_from_member_portal_without_game_identity_or_new_ticket(self):
        self.life("passage",contract_id=1)
        self.ask(self.cases()[0])
        token=self.login("mitglied")
        member,=self.cases(token=token)
        self.assertNotIn("candidates",member)
        self.assertFalse(self.cases(token=self.login("gast")))
        a=self.act(member,"reply",answer="named",name="Fiona Beispiel",token=token)
        with self.assertRaises(AppError):self.bill(a)
        b=self.bill(a,"guest")
        p,=[x for x in self.call("sim.state")["people"] if x["invoice_id"]==b["invoice_id"]]
        self.assertFalse(p["active"])
        self.assertEqual(p["visits"],0)
        self.assertNotIn("Fiona",json.dumps(self.call("sim.trace")))
        self.assertNotIn("Fiona",json.dumps(self.call("sim.state")["life"]))

    def test_partner_visit_with_fault_then_two_distinct_admissions(self):
        for cid,network in ((5,"epassi"),(6,"wellpass")):
            self.call("sim.config",config={network:"lost"})
            with self.assertRaises(AppError):self.life("passage",contract_id=cid)
            self.call("sim.config",config={network:"normal"})
            self.life("passage",contract_id=cid)
            c=self.cases()[0]
            self.assertEqual([x["member_id"] for x in c["candidates"]],[cid])
            self.advance(1)
        self.assertEqual(len(self.cases()),2)
        self.assertEqual(self.call("sim.state")["life"]["physical"],4)

    def test_consumed_ticket_cannot_be_revoked_or_used_for_admission(self):
        self.life("passage",contract_id=1)
        token=self.login("mitglied")
        c=self.act(self.ask(self.cases()[0]),"reply",answer="refused",token=token)
        iid=self.bill(c)["invoice_id"]
        cid=next(x["id"] for x in self.call("sim.state")["people"] if x["invoice_id"]==iid)
        for t in (token,self.token):
            with self.assertRaises(AppError):
                self.call("studio.change",id=cid,action="revoke",confirm="yes",token=t)
        self.assertEqual(self.cases()[0]["open_amount"],990)
        self.change("finance.pay",method="card",invoice_id=iid)
        with self.assertRaises(AppError):
            self.call("access.issue",contract_id=cid,token=token)
        self.assertTrue(self.cases()[0]["paid"])

    def test_waiting_witness_and_physical_resolution_separate(self):
        self.settings(detection="witness")
        a=self.life("passage",contract_id=4)
        self.assertEqual(a["cases"][0]["evidence"],"waiting")
        self.assertFalse(self.cases())
        with self.assertRaises(AppError):self.settings(unstaffed=False)
        b=self.life("inspect")["cases"][0]
        self.assertEqual(self.cases()[0]["source"],"witness")
        self.assertEqual(len(self.life("inspect")["reports"]),1)
        self.life("resolve",id=b["id"],choice=b["choices"][0]["id"])
        self.assertEqual(self.settings(unstaffed=False)["physical"],1)
        self.assertEqual(self.cases()[0]["status"],"open")

    def test_faults_no_accidental_matching(self):
        self.settings(signal="uncertain")
        self.life("passage",contract_id=4)
        alarm=self.life("false_alarm")
        self.assertTrue(alarm["reports"][0]["false_alarm"])
        self.assertEqual(alarm["physical"],2)
        for k in ("side_entry","refused"):
            self.settings(signal="normal")
            self.life("spawn",kind=k)
        self.assertEqual(len(self.cases()),4)
        for c in self.cases():
            self.assertFalse(c["candidates"])
            with self.assertRaises(AppError):self.act(c,"ask",event_id=5)
        for signal in ("missed","offline"):
            self.settings(signal=signal)
            c=self.life("spawn",kind="intruder")["cases"][-1]
            self.assertEqual(c["evidence"],signal)
        self.assertEqual(len(self.cases()),4)
        self.life("inspect")
        self.assertEqual(len(self.cases()),6)

    def test_delayed_original_time_reader_and_snapshot(self):
        self.settings(signal="late",window=1,detection="video")
        self.life("passage",contract_id=4)
        self.change("sim.config",config=dict(reader="Zweitleser"))
        self.advance(9)
        self.assertFalse(self.cases())
        archive=self.path.parent.parent/"Sicherungen"/self.call("backup")["name"]
        self.life("inspect")
        self.assertEqual(self.cases()[0]["source"],"witness")
        self.stop()
        install(1,archive,self.root)
        self.launch()
        self.assertFalse(self.cases())
        self.advance(1)
        c,=self.cases()
        self.assertEqual((c["reader"],c["source"],c["window"]),("Eingang","video",1))
        self.assertEqual(c["candidates"][0]["seconds"],0)
        self.assertEqual(c["history"][0]["at"],"2026-12-27T08:10:00Z")
        self.advance(20)
        self.assertEqual(self.cases(),[c])

    def test_denial_duplicate_and_ambiguous_window(self):
        with self.assertRaises(AppError):self.life("passage",contract_id=2)
        self.assertFalse(self.cases())
        for _ in range(2):
            l=self.life("passage",contract_id=4,request_id="idempotent-visit")
            self.assertEqual(l["physical"],2)
        with self.assertRaises(AppError):self.life("passage",contract_id=4)
        self.change("sim.action",action="visit",params=dict(contract_id=1))
        c,=self.cases()
        self.assertEqual(len(c["candidates"]),2)
        self.assertIsNone(c["host_id"])
        self.assertIsNone(c["invoice_id"])

    def test_invalid_inputs_and_unsupported_channels(self):
        for d in (dict(window=True),dict(window=301),dict(window=0),dict(followRate=-1),
                  dict(detection="webcam"),dict(signal="stream"),dict(unstaffed=1)):
            with self.assertRaises(AppError):self.settings(**d)
        for op in ("sense","incident","sim.incident","incidents.report"):
            with self.assertRaises(ValueError):self.call(op)
        with self.assertRaises(AppError):self.life("passage",contract_id=True)
        with self.assertRaises(AppError):self.life("passage",contract_id=4,guest_name="Gast")
        with self.assertRaises(AppError):self.life("false_alarm",token=self.login("mitglied"))
        self.assertFalse(self.cases())

    def test_generated_visits_reach_real_manager(self):
        self.settings(automatic=True,rate=0,followRate=100)
        self.change("sim.play",cmd="settings",settings=dict(visits=10,incidentRate=0))
        result=self.change("sim.play",cmd="advance",minutes=840)
        granted=result["game"]["counts"]["granted"]
        self.assertGreater(granted,0)
        self.assertEqual(len(self.cases()),granted)
        self.assertTrue(all(c["status"]=="open" and c["candidates"] for c in self.cases()))

    def test_no_sensor_data_except_counts(self):
        p=dict(at="2026-12-27T18:35:12Z",source="video",count=2,reader="Eingang",
               direction="entry",signal="normal",deferred=False)
        self.assertEqual(passage.analyze(p)["status"],"reported")
        for d in (dict(name="X"),dict(member_id=4),dict(frames=[]),dict(at="now"),dict(count=True)):
            with self.assertRaises(ValueError):passage.analyze(dict(p,**d))

    def test_legacy_life_state_survives(self):
        self.stop()
        with closing(connect(self.path)) as db,db:
            key="sim.game2.Nord"
            game=simulator.read(db,key)
            for k in ("unstaffed","reports","window","signal","detection","followRate"):
                game["life"].pop(k)
            game.pop("primed")
            simulator.write(db,key,game)
        self.launch()
        life=self.call("sim.state")["life"]
        self.assertFalse(life["unstaffed"])
        self.assertFalse(life["automatic"])
        self.settings(unstaffed=True)
        self.life("passage",contract_id=4)
        self.launch()
        self.assertEqual(self.cases()[0]["id"],1)
