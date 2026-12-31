"""Private Beobachtung des Testverbunds. Keine externen Zugriffe."""
from contextlib import closing
import http.client
import json
from pathlib import Path
import tempfile
import time
import unittest

from app import monitor317 as m
from app.common import AppError
from scripts.teamprofil316 import create, executable, native_supported
from tests.test_alarm316 import running


def ref(item):
    return {f:item[f] for f in ("id","revision")}


def wait_for(predicate):
    end = time.monotonic()+8
    while time.monotonic()<end:
        if predicate():return True
        time.sleep(.04)
    return False


class Events(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.inbox = m.Inbox(self.root)
        self.t = int(time.time())-600
        self.elapsed = 0

    def send(self,*steps):
        for kind in steps:
            self.t += 2
            self.elapsed += 2
            self.inbox.sample(kind,self.t,monotonic=self.elapsed)
        return self.inbox.board()

    def test_onset_and_recovery(self):
        self.assertIsNone(self.send("offline","offline","ready","channel","unready")["current"])
        initial = self.send("offline")["current"]
        self.assertEqual(initial["kind"],"offline")
        self.assertEqual(self.send("ready","server","ready")["current"],initial)
        final = self.send("ready")
        self.assertIsNone(final["current"])
        self.assertEqual(final["history"][0]["id"],initial["id"])
        self.assertEqual(len(self.send("ready")["history"]),1)

    def test_repeated_ack_and_restart(self):
        item = self.send(*["server"]*3)["current"]
        self.inbox.ack(ref(item))
        ack = self.inbox.board()["current"]
        self.assertTrue(ack["ack"])
        self.inbox = m.Inbox(self.root)
        self.inbox.ack(ref(item))
        self.assertEqual(self.send(*["server"]*20)["current"],ack)
        self.send("ready","ready")
        with self.assertRaises(AppError):self.inbox.ack(ref(item))
        later = self.send(*["server"]*4)["current"]
        self.assertNotEqual(item["id"],later["id"])
        self.assertIsNone(later["ack"])

    def test_clock_changes_do_not_move_escalation(self):
        for jump in (-60,60):
            item=self.send(*["offline"]*3)["current"]
            self.t+=jump
            self.assertEqual(self.send(*["offline"]*9)["current"],item)
            escalated=self.send("offline")["current"]
            self.assertEqual((escalated["revision"],escalated["level"]),(2,1))
            self.assertEqual(self.send("offline")["current"],escalated)
            self.inbox.ack(ref(escalated))
            self.assertIsNotNone(self.send("ready")["current"]["ack"])
            self.assertIsNone(self.send("ready")["current"])

    def test_open_unacknowledged_alarm_after_restart(self):
        self.send(*["channel"]*3)
        self.inbox=m.Inbox(self.root)
        self.assertEqual(self.send("channel")["current"]["level"],1)
        self.assertEqual(self.send("channel")["current"]["revision"],2)

    def test_superseded_revision(self):
        item = self.send(*["tls"]*3)["current"]
        self.assertEqual(self.send(*["tls"]*9)["current"]["revision"],1)
        later = self.send("tls")["current"]
        self.assertEqual(later["level"],1)
        self.assertEqual(later["revision"],2)
        with self.assertRaises(AppError) as err:self.inbox.ack(ref(item))
        self.assertEqual(err.exception.status,409)
        for invalid in [dict(ref(later),other=True),dict(ref(later),revision=True),{"id":"invalid"}]:
            with self.assertRaises(AppError):self.inbox.ack(invalid)
        self.inbox.ack(ref(later))
        self.assertTrue(self.inbox.board()["current"]["ack"])

    def test_lost_storage_no_silent_reset(self):
        self.inbox.path.unlink()
        with self.assertRaises(AppError):self.inbox.board()
        with self.assertRaises(AppError):m.Inbox(self.root)
        self.assertFalse(self.inbox.path.exists())

    def test_stalled_local_process(self):
        self.send("ready")
        self.inbox.updated -= 100
        self.assertEqual(self.inbox.board()["status"],"storage")

    def test_missing_and_stale_status(self):
        self.assertFalse(m.status(self.root)["enabled"])
        marker = self.root/m.SIGNAL
        current = int(time.time())
        m.publish(marker,dict(last=current-60,seen=current))
        self.assertTrue(m.status(self.root)["enabled"])
        self.assertFalse(m.status(self.root)["connected"])
        m.publish(marker,dict(last=current-60,seen=current-60))
        self.assertFalse(m.status(self.root)["enabled"])
        marker.write_text("invalid")
        self.assertFalse(m.status(self.root)["connected"])


@unittest.skipUnless(native_supported() or executable(),"Keine lokale Profilunterstützung")
class Monitor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.profiles = Path(tmp.name).resolve()/"Prüfprofile"
        create(cls.profiles,number=1)
        cls.server = cls.profiles/"Server"
        cls.device = cls.profiles/"Team-01"
        cls.client = m.context(cls.device,False)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.watch = self.root/"station"

    def test_mutual_tls_single_status(self):
        with running(self.root) as alarm,m.sender(self.root,self.server,0) as srv:
            self.assertFalse(m.status(self.root)["connected"])
            # Kontrollierter Empfänger meldet die Betriebszustände. Die Fallliste bleibt lokal.
            alarm.inbox.probe = lambda: None
            alarm.inbox.sample(None,int(time.time()))
            self.assertEqual(m.probe(self.client,srv.server_port),"ready")
            self.assertTrue(wait_for(lambda:m.status(self.root)["connected"]))
            self.assertIsNotNone(m.status(self.root)["last"])
            for state,normal in [("unready","unready"),("offline","server"),("storage","channel")]:
                alarm.inbox.probe = lambda s=state:s
                alarm.inbox.sample(state,int(time.time()))
                with closing(http.client.HTTPSConnection(m.HOST,srv.server_port,context=self.client,timeout=4)) as conn:
                    conn.request("GET","/v1/status")
                    r = conn.getresponse()
                    self.assertEqual(r.status,200)
                    self.assertEqual(json.loads(r.read()),{"status":normal})
        self.assertFalse(m.status(self.root)["enabled"])

    def test_blocked_reader_or_stale_supervision(self):
        from app.aufsicht317 import FILE,NAMES
        with running(self.root) as alarm,m.sender(self.root,self.server,0) as srv:
            alarm.inbox.probe = lambda: None
            alarm.inbox.sample(None,int(time.time()))
            items = [dict(name=name,state="running",reason="ok",restarts=0,retry=0) for name in NAMES]
            for state,offset,expected in [("running",0,"ready"),("blocked",0,"unready"),
                                          ("running",60,"unready"),("running",0,"ready")]:
                items[2]["state"] = state
                m.publish(self.root/FILE,dict(services=items,at=int(time.time())-offset))
                self.assertEqual(m.probe(self.client,srv.server_port),expected)

    def test_separate_profiles(self):
        other = self.root/"Teamprofile"
        create(other,number=1)
        with self.assertRaises(AppError),m.sender(self.root,other/"Server",0):pass
        with m.sender(self.root,self.server,0) as srv:
            self.assertEqual(m.probe(m.context(other/"Team-01",False),srv.server_port),"tls")
            self.assertFalse(m.status(self.root)["connected"])
            srv.device="0"*64
            self.assertEqual(m.probe(self.client,srv.server_port),"tls")
            self.assertFalse(m.status(self.root)["connected"])

    def test_no_team_or_manager_routes(self):
        with m.sender(self.root,self.server,0) as srv:
            for method,path in (("GET","/board"),("POST","/v1/team"),("POST","/ack"),("GET","/health/ready")):
                with closing(http.client.HTTPSConnection(m.HOST,srv.server_port,context=self.client,timeout=4)) as conn:
                    conn.request(method,path)
                    r = conn.getresponse()
                    self.assertEqual(r.status,403)
                    self.assertEqual(json.loads(r.read()),{})
            self.assertFalse(m.status(self.root)["connected"])

    def test_independent_observer_and_origin(self):
        with m.sender(self.root,self.server,0) as srv,m.observer(self.watch,self.device,srv.server_port) as gui:
            self.assertTrue(wait_for(lambda:m.board(self.watch)["status"]=="channel"))
            for _ in range(3):gui.inbox.sample("channel",int(time.time()))
            data = ref(m.board(self.watch)["current"])
            def call(path,origin,secret):
                with closing(http.client.HTTPConnection(m.HOST,gui.server_port,timeout=4)) as conn:
                    conn.request("POST",path,json.dumps(data),{"Content-Type":"application/json",
                                 m.HEADER:secret,"Origin":origin})
                    response = conn.getresponse()
                    response.read()
                    return response.status
            local = "http://"+gui.addr
            self.assertEqual(call("/ack","https://invalid.example",gui.secret),403)
            self.assertEqual(call("/ack",local,"invalid"),403)
            self.assertEqual(call("/delivery",local,gui.secret),403)
            self.assertIsNone(m.board(self.watch)["current"]["ack"])
            self.assertEqual(call("/ack",local,gui.secret),200)
            self.assertTrue(m.board(self.watch)["current"]["ack"])
        self.assertFalse((self.watch/"laufend.json").exists())
        self.assertEqual(m.probe(self.client,srv.server_port),"offline")

    def test_reject_manager_folder_and_double_start(self):
        (self.root/"profil.id").write_text("test")
        with self.assertRaises(AppError),m.observer(self.root,self.device,1):pass
        with m.observer(self.watch,self.device,1):
            with self.assertRaises(AppError),m.observer(self.watch,self.device,1):pass
