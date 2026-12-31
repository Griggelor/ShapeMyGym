"""Standortprofile im Manager und im lokalen Verbund."""
from pathlib import Path
import tempfile
import json
import unittest

from app import lab_store
from app.server import build
from app.common import AppError


class Facility(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def start(self, lab=False):
        path = lab_store.slot_path(1,self.root) if lab else self.root/'manager.sqlite3'
        self.srv = build(path,simulator=lab)
        self.addCleanup(self.srv.server_close)
        self.req = self.srv.service.request
        self.token = self.req("","login",dict(login="admin"))["session"]

    def call(self,op="state",site="Nord",**d):
        return self.req(self.token,op,dict(d,_site=site))

    def patch(self,**props):
        cur = self.call()["facility"]
        return dict(request_id="betreiberprofil-"+str(cur["revision"]),confirmed=True,
                    profile=dict(cur["profile"],**props),revision=cur["revision"])

    def test_sites(self):
        self.start()
        p = self.patch(unstaffed=True,days=11,label="Nord 1",window=22)
        source = json.dumps(p["profile"])
        self.assertEqual(self.call("studio.profilePreview",source=source)["profile"],p["profile"])
        self.assertEqual(self.call()["facility"]["revision"],0)
        self.assertFalse(self.call("studio.profileSet",**p)["repeat"])
        self.assertEqual(self.call()["facility"]["profile"]["days"],11)
        self.assertFalse(self.call(site="Sued")["facility"]["profile"]["unstaffed"])
        with self.assertRaises(AppError):
            self.call("studio.profilePreview",site="Sued",source=source)
        self.call("studio.profileSet",**self.patch(unstaffed=False))
        self.assertTrue(self.call("studio.profileSet",**p)["repeat"])
        with self.assertRaises(AppError):
            self.call("studio.profileSet",**dict(p,request_id="alte-version-1"))
        with self.assertRaises(AppError):
            self.call("studio.profileSet",**dict(p,revision=2))
        self.assertFalse(self.call()["facility"]["profile"]["unstaffed"])

    def test_input(self):
        self.start()
        good = self.patch()["profile"]
        for invalid in [dict(days=True),dict(days=31),dict(window=0),dict(unstaffed=1),
                        dict(label="Sued"),dict(label="<abc>"),dict(secret="x"),dict(site='*')]:
            with self.assertRaises(AppError):
                self.call("studio.profilePreview",source=json.dumps(dict(good,**invalid)))
        with self.assertRaises(AppError):
            self.call("studio.profilePreview",source=json.dumps(good)[:-1]+',"window":55}')
        with self.assertRaises(AppError):
            self.call("studio.profileSet",**dict(self.patch(),confirmed=False))
        self.token = self.req("","login",dict(login="service"))["session"]
        with self.assertRaises(AppError):
            self.call("studio.profileRead")

    def test_shift(self):
        self.start(True)
        self.call("studio.profileSet",**self.patch(unstaffed=True,window=42,label="Nord 1",days=11))
        self.assertEqual(self.call()["incidents"]["days"],11)
        sim = self.call("sim.state")
        self.assertTrue(sim["life"]["unstaffed"])
        self.assertTrue(sim["facilityLinked"])
        self.assertEqual(sim["life"]["window"],42)
        self.call("sim.life",cmd="settings",settings=dict(window=62),request_id="fenster-123456")
        self.assertEqual(self.call("studio.profileRead")["profile"]["window"],62)
        self.call("sim.life",cmd="passage",contract_id=4,request_id="durchgang-123456")
        with self.assertRaises(AppError):
            self.call("studio.profileSet",**self.patch(unstaffed=False,label="Nord 2"))
        self.assertEqual(self.call("studio.profileRead")["profile"]["label"],"Nord 1")
        self.assertTrue(self.call("sim.state")["life"]["unstaffed"])

    def test_split(self):
        from app.link_manager import build_manager
        from app.link_server import build_server
        from app import link_protocol as wire
        path = lab_store.slot_path(2,self.root)
        def session(srv):
            request = srv.service.request
            key = request("","login",dict(login="admin"))["session"]
            return lambda op,**data: request(key,op,dict(_site="Nord",**data))
        with build_server(path) as server, build_manager(path.with_name(wire.NAME)) as manager:
            org = session(manager)
            sim = session(server)
            self.assertTrue(org("state")["facility"]["linked"])
            profile = dict(org("studio.profileRead")["profile"],label="Nord Test",unstaffed=True)
            org("studio.profileSet",revision=0,profile=profile,confirmed=True,request_id="standort-1234")
            self.assertTrue(sim("sim.state")["life"]["unstaffed"])
            sim("sim.life",cmd="settings",settings=dict(unstaffed=False),request_id="empfang-12345")
            self.assertFalse(org("studio.profileRead")["profile"]["unstaffed"])
        with build_server(path) as server, build_manager(path.with_name(wire.NAME)) as manager:
            org = session(manager)
            self.assertEqual(org("state")["facility"]["profile"]["label"],"Nord Test")
            self.assertEqual(org("state")["facility"]["revision"],2)
