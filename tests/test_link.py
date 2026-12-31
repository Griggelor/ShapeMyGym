"""Vertragsprüfungen der beiden unabhängig startbaren Anwendungen."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from app import lab_store, link_protocol as wire
from app.common import sim_time,AppError
from app.link_manager import build_manager
from app.link_server import build_server
from labor_restore import install


class Link(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        time=sim_time("2026-03-26T14:12")
        time.__enter__()
        self.addCleanup(time.__exit__,None,None,None)
        self.root=Path(tmp.name)
        self.path=lab_store.slot_path(2,self.root)
        self.link=self.path.with_name(wire.NAME)
        self.server=build_server(self.path,start_day="2026-03-26")
        self.addCleanup(self.server.server_close)
        self.hub=self.server.service.backend
        self.n=0

    def attach(self):
        self.manager=build_manager(self.link)
        self.addCleanup(self.manager.server_close)
        self.sim=self.server.service.request
        self.org=self.manager.service.request
        self.skey=self.sim("","login",dict(login="admin"))["session"]
        self.mkey=self.org("","login",dict(login="admin"))["session"]

    def call(self,op="state",site="Nord",**d):
        manager=not op.startswith('sim.')
        return (self.org if manager else self.sim)(self.mkey if manager else self.skey,op,dict(d,_site=site))

    def action(self,op,**d):
        self.n+=1
        d.setdefault("request_id",f"verbindungstest-{self.n}")
        return self.call(op,**d)

    def test_mobile_deadline_during_split_commit_and_receipt(self):
        from app.manager_node import Node
        from tests.ersatz import substitute
        from scripts.mobileprobe39 import Phone
        self.attach()
        pairing=self.manager.pairing
        portal=self.org("","login",dict(login="mitglied"))["session"]
        clock=[100.]
        pairing.clock=lambda:clock[0]
        def phone():
            return Phone(pairing.control(portal,"devices.pair",dict(_site="Nord",label="Probe")))
        client=phone()
        self.call("studio.course",starts="2026-03-27T12:15",kind="Kurs",
                  capacity=1,title="Zeitgrenze",coach="Test")
        course=next(x for x in client.call("home")["courses"] if x["title"]=="Zeitgrenze")
        params=dict(id=course["id"],revision=course["revision"],request_id="labor-350-test",intent="book")
        original=Node.command
        def at_deadline(node,verb,data,emit):
            value=original(node,verb,data,emit)
            if verb=="dispatch" and data["op"]=="member.booking":
                clock[0]+=900
            return value
        with substitute(Node,"command",at_deadline):
            client.call("booking",status=401,**params)
        self.assertEqual(pairing.control(portal,"devices.account",dict(_site="Nord"))["items"],[])
        new=phone()
        self.assertEqual(new.call("receipt",request_id=params["request_id"])["status"],"unconfirmed")
        self.assertEqual(new.course(course["id"])["revision"],course["revision"])
        first=new.call("booking",**params)
        self.assertEqual(new.course(course["id"])["position"],1)
        again=phone()
        self.assertEqual(again.call("receipt",request_id=params["request_id"])["status"],"confirmed")
        self.assertEqual(again.call("booking",**params)["revision"],first["revision"])
        self.assertEqual(self.manager.service.checks,{})

    def test_persistent_start_day_across_dst_and_new_manager(self):
        self.attach()
        self.assertEqual(self.call()["today"],"2026-03-26")
        self.action("sim.play",cmd="settings",settings=dict(pilot=False,visits=0))
        self.action("sim.play",cmd="advance",minutes=4*1440)
        self.assertEqual(self.call()["today"],"2026-03-30")
        self.assertEqual(self.call("state","Sued")["today"],"2026-03-26")
        self.manager.server_close()
        self.server.server_close()
        with self.assertRaises(AppError):build_server(self.path,start_day="2026-05-01")
        with self.assertRaises(AppError):build_server(lab_store.slot_path(4,self.root),start_day="2026-02-29")
        self.server=build_server(self.path)
        self.addCleanup(self.server.server_close)
        self.attach()
        self.assertEqual(self.call()["today"],"2026-03-30")
        self.assertEqual(self.call("state","Sued")["today"],"2026-03-26")

    def test_saved_date_before_first_connection(self):
        self.server.server_close()
        with sim_time("2027-01-19T13:22"):
            self.server=build_server(self.path)
            self.addCleanup(self.server.server_close)
            self.attach()
            for site in ("Nord","Sued"):
                self.assertEqual(self.call("state",site)["today"],"2026-03-26")

    def test_waiting_game_has_no_manager_or_partner(self):
        self.assertTrue(self.link.is_file())
        self.assertFalse(any(f.exists() for f in lab_store.components(self.path)[1:]))
        self.assertFalse(self.server.service.link_status()["online"])
        with self.assertRaises(AppError) as error:self.server.service.request("","login",dict(login="admin"))
        self.assertEqual(error.exception.status,503)
        self.server.server_close()
        self.assertFalse(self.link.exists())
        with self.assertRaises(AppError):build_manager(self.link)

    def test_protocol_version_missing_feature_slot_and_copied_link(self):
        config=wire.read_link(self.link)
        for override in (dict(v=2),dict(v=True),dict(storage=2),dict(features=["access.v1"]),
                         dict(location="Übung"),dict(slot="1")):
            msg=dict(config,type="attach",webPort=38741,callback=38742,managerVersion="0.2.1",
                     webKey="w"*36,location=wire.location_tag(self.link))
            msg.update(override)
            with closing(wire.connect(config["port"])) as sock,sock.makefile("rb") as reader:
                wire.send(sock,msg)
                self.assertEqual(wire.read(reader)["type"],"reject")
        other=lab_store.slot_path(2,self.root/"Kopie").with_name(wire.NAME)
        other.parent.mkdir(parents=True)
        other.write_bytes(self.link.read_bytes())
        with self.assertRaises(AppError):build_manager(other)
        self.assertFalse(any(f.exists() for f in lab_store.components(self.path)[1:]))
        self.attach()
        self.assertEqual(self.server.service.link_status()["generation"],1)

    def test_no_response_for_invalid_key_and_no_local_path_parameters(self):
        config=wire.read_link(self.link)
        with closing(wire.connect(config["port"])) as sock,sock.makefile("rb") as reader:
            wire.send(sock,dict(config,type="attach",key="z"*64))
            self.assertEqual(reader.read(1),b"")
        self.link.write_text(json.dumps(dict(config,path="test.sqlite3")))
        with self.assertRaises(AppError):build_manager(self.link)
        self.link.write_text(json.dumps(config))
        self.attach()
        self.assertEqual(self.manager.service.path,lab_store.components(self.path)[1])

    def test_same_manager_exclusive_other_origin_and_roles(self):
        self.attach()
        with self.assertRaisesRegex(AppError,"bereits verbunden"):build_manager(self.link)
        for fn,token,op in [(self.sim,self.mkey,"sim.state"),(self.org,self.skey,"state"),
                            (self.org,self.mkey,"sim.config"),(self.sim,self.skey,"finance.run")]:
            with self.assertRaises(AppError) as ex:fn(token,op,dict(_site="Nord"))
            self.assertIn(ex.exception.status,(401,403))
        member=self.org("","login",dict(login="mitglied"))["session"]
        with self.assertRaises(AppError):self.org(member,"state",dict(_site="Sued"))
        with self.assertRaises(AppError):self.org(member,"backup",dict(_site="Nord"))
        self.assertEqual(self.server.service.link_status()["peer"],self.manager.url)
        self.assertEqual(self.manager.service.link_status()["peer"],self.server.url)
        self.assertNotIn("index.html",self.server.assets)
        self.assertNotIn("sim/index.html",self.manager.assets)
        self.assertTrue(self.call()["ctx"]["demo"])

    def test_manual_reattach_sessions_and_closed_manager(self):
        self.attach()
        old=self.mkey
        first=self.server.service.link_status()
        self.action("sim.action",action="visit",params=dict(contract_id=4))
        self.manager.server_close()
        self.assertFalse(self.server.service.link_status()["online"])
        self.assertFalse(self.server.service.link_status()["peer"])
        self.attach()
        self.assertEqual(self.server.service.link_status()["generation"],2)
        self.assertNotEqual(first["peer"],self.server.service.link_status()["peer"])
        with self.assertRaises(AppError):self.org(old,"state",dict(_site="Nord"))
        self.assertEqual(len(self.call("sim.state")["inside"]),1)
        self.assertFalse(self.call("sim.state","Sued")["inside"])

    def test_trial_and_custom_run_on_candidate_and_leave_game_alone(self):
        self.attach()
        self.action("sim.action",action="visit",params=dict(contract_id=4))
        # Die Versuchsdaten müssen im tatsächlich gekoppelten Manager entstehen.
        # Der Wechsel auf einen eingebauten Ersatz wäre hier nicht zu erkennen, daher
        # zusätzlich die Aufrufe des verbundenen Dienstes für beide Proben zählen.
        seen=[]
        original=self.hub.call
        def count(verb,*a,**d):
            seen.append(verb)
            return original(verb,*a,**d)
        self.hub.call=count
        for op,params in [("sim.case",dict(id="new-visit")),
                          ("sim.custom",dict(revision=0,steps=[dict(action="visit",number=4,expect="visits_9")]))]:
            seen.clear()
            r=self.call(op,**params)
            self.assertTrue(r["passed"],r)
            self.assertEqual((r["managerVersion"],r["generation"]),(wire.MANAGER_VERSION,1))
            self.assertIn("trial.call",seen)
            self.assertIn("trial.end",seen)
        live=self.call("sim.state")
        self.assertEqual(len(live["inside"]),1)
        self.assertEqual(next(p["visits"] for p in live["people"] if p["id"]==4),9)

    def test_concurrent_replay_updates_one_ticket(self):
        self.attach()
        def visit(_):
            return self.call("sim.life",cmd="passage",contract_id=4,request_id="admission-same-0001")
        self.action("sim.life",cmd="settings",settings=dict(unstaffed=True))
        with ThreadPoolExecutor(4) as pool:
            result=list(pool.map(visit,range(4)))
        self.assertTrue(all(r["life"]["physical"]==2 for r in result))
        self.assertEqual(len(self.call()["incidents"]["cases"]),1)
        self.assertEqual(next(p["visits"] for p in result[0]["people"] if p["id"]==4),9)

    def test_cross_mode_backup_restores_all_three_stores_without_keys(self):
        self.attach()
        self.action("sim.life",cmd="settings",settings=dict(unstaffed=True,detection="video"))
        self.action("sim.life",cmd="passage",contract_id=4)
        backup=self.root/"daten"/"Labor3"/"Sicherungen"/self.call("backup")["name"]
        log=json.dumps(self.call("diagnostics",export=True))
        with zipfile.ZipFile(backup) as z:
            self.assertEqual(len(z.namelist()),4)
            self.assertNotIn(wire.NAME,z.namelist())
            data=b"".join(z.read(name) for name in z.namelist())
            for key in [wire.read_link(self.link)["key"],self.hub.ticket,self.skey,self.mkey,
                        self.server.secret,self.manager.secret,self.hub.partner.key]:
                self.assertNotIn(key,log)
                self.assertNotIn(key.encode(),data)
        self.manager.server_close()
        self.server.server_close()
        with tempfile.TemporaryDirectory() as restored:
            install(2,backup,Path(restored))
            from app.server import build
            with build(lab_store.slot_path(2,Path(restored)),simulator=True) as classic:
                r=classic.service.request
                token=r("","login",dict(login="admin"))["session"]
                self.assertEqual(r(token,"sim.state",dict(_site="Nord"))["life"]["physical"],2)
                self.assertEqual(len(r(token,"state",dict(_site="Nord"))["incidents"]["cases"]),1)
