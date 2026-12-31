"""Fachgrenze des passiven Spiegels. Keine Arbeitsbestände."""
from copy import deepcopy
from pathlib import Path
import tempfile
import threading
import unittest
from contextlib import contextmanager

@contextmanager
def temporarily(obj,field,value):
    old=getattr(obj,field)
    setattr(obj,field,value)
    try:yield
    finally:setattr(obj,field,old)
from app import twin as t
from app.common import AppError

SITE="Nord"
def sample(i=1,**overrides):
    data=dict(id=f"{i:032x}",channel="access",event="granted",profile="monthly",alias="",
              value=0,source="feed",at="2026-12-27T13:02:55Z")
    return dict(data,**overrides)

class Twin(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"spiel-1.sqlite3"
        self.m=t.Mirror(self.path,SITE)
    def change(self,cmd,**kwargs):
        return self.m.control(dict(cmd=cmd,revision=self.m.revision,**kwargs))
    def arm(self):
        self.change("configure",channels=list(t.CHANNELS),active=True)
        return self.change("key",issue=True)["token"]
    def test_strict_data(self):
        for extra in [dict(raw="a"),dict(name="test"),dict(id="xx"),dict(value=True),dict(value=1),
                      dict(at="2026-02-29T13:02:55Z"),dict(alias="abc"),dict(profile="day "),
                      dict(event="openDoor"),dict(source="mqtt"),dict(channel="unknown")]:
            with self.subTest(extra=extra),self.assertRaises(AppError):t.check_event(sample(**extra))
        with self.assertRaises(AppError):self.change("preview",document='{"site":1,"site":2}')
    def test_all_channels(self):
        k=self.arm()
        rows=[]
        for ch,(_,allowed) in t.CHANNELS.items():
            for event in allowed.split():rows.append(sample(len(rows),channel=ch,event=event))
        self.assertEqual(self.m.receive(k,t.pack(SITE,rows))["inserted"],len(rows))
        self.assertEqual(t.Mirror(self.path,SITE).rows,rows)
    def test_concurrent_retries_and_conflicting_ids(self):
        k=self.arm()
        results=[]
        def deliver():results.append(self.m.receive(k,t.pack(SITE,[sample()]))["inserted"])
        threads=[threading.Thread(target=deliver) for _ in range(10)]
        for x in threads:x.start()
        for x in threads:x.join()
        self.assertEqual((len(results),sum(results)),(10,1))
        with self.assertRaises(AppError):self.m.receive(k,t.pack(SITE,[sample(2),sample(event="denied")]))
        self.assertEqual(self.m.rows,[sample()])
    def test_key_scope_rotation_and_restart(self):
        k=self.arm()
        k2=self.change("key",issue=True)["token"]
        for token,site in [(k,SITE),(k2,"Sued"),(k2+"x",SITE)]:
            with self.assertRaises(AppError):self.m.receive(token,t.pack(site,[sample()]))
        self.m.receive(k2,t.pack(SITE,[sample()]))
        self.assertNotIn(k2,self.m.path.read_text())
        active=t.Mirror(self.path,SITE)
        self.assertFalse(active.active)
        self.assertIsNone(active.key)
        self.assertFalse(t.Mirror(self.path,"Sued").rows)
    def test_file_tampering(self):
        self.m.append([sample()])
        obj=self.m.control(dict(cmd="backup"))
        altered=deepcopy(obj)
        altered["body"]["events"][0]["event"]="denied"
        with self.assertRaises(AppError):self.change("restore",document=altered)
        self.assertEqual(self.m.rows,[sample()])
        self.m.path.write_bytes(t.wire(altered))
        with self.assertRaises(AppError):t.Mirror(self.path,SITE)
    def test_preview_clear_restore_undo_purge(self):
        self.change("configure",channels=["access"],active=False)
        doc=t.pack(SITE,[sample()])
        self.assertEqual(self.change("preview",document=doc)["inserted"],1)
        self.assertFalse(self.m.rows)
        self.change("import",document=t.wire(doc).decode())
        b=self.m.control(dict(cmd="backup"))
        self.change("clear")
        self.assertFalse(self.m.rows)
        self.change("undo")
        self.assertEqual(self.m.rows,[sample()])
        self.change("configure",channels=[],active=False)
        self.change("restore",document=b)
        self.assertEqual(self.m.channels,["access"])
        self.change("purge")
        self.assertFalse(self.m.rows)
        self.assertFalse(self.m.undo.exists())
        self.assertNotIn(sample()["id"],self.m.path.read_text())
    def test_stale_preview_and_off_only(self):
        rev=self.m.revision
        self.arm()
        with self.assertRaises(AppError):self.m.control(dict(cmd="clear",revision=rev))
        for cmd in ("clear","purge"):
            with self.assertRaises(AppError):self.change(cmd)
        with self.assertRaises(AppError):self.change("configure",active=True,channels=[])
    def test_rollback_commit_and_minimal_fields(self):
        self.arm()
        with self.assertRaises(ValueError):
            with t.collect(self.m,None):
                t.observe("physical",dict(action="new",name="Max",member_id=99))
                raise ValueError()
        self.assertEqual(self.m.rows,[])
        with t.collect(self.m,None) as sink:
            t.observe("physical",dict(action="visit",allowed=True,decision="granted",contract_id=1,
                                      member_id=99,reason="Probe",name="Max",email="example.org"))
        t.commit(sink)
        self.assertEqual(len(self.m.rows),2)
        self.assertTrue(self.m.rows[0]["alias"])
        self.assertEqual(self.m.rows[0]["alias"],self.m.rows[1]["alias"])
        self.assertNotIn("Max",self.m.path.read_text())
        self.assertNotIn("example.org",self.m.path.read_text())
        t.observe("physical",dict(action="new"))
        self.assertEqual(len(sink.rows),2)
    def test_failed_mirror_write_cannot_abort_simulation(self):
        self.arm()
        with t.collect(self.m,None) as sink:t.observe("physical",dict(action="new"))
        def fail(*args):raise OSError()
        with temporarily(self.m,"save",fail):t.commit(sink)
        self.assertEqual((self.m.rows,self.m.lost),([],1))
    def test_limit_never_displaces_on_import(self):
        with temporarily(t,"LIMIT",2):
            self.m.append([sample(),sample(2)])
            with self.assertRaises(AppError):self.m.append([sample(3)])
            self.assertEqual(self.m.rows,[sample(),sample(2)])
            self.m.append([sample(3)],local=True)
            self.assertEqual(self.m.rows,[sample(2),sample(3)])
            self.assertEqual(self.m.lost,1)
    def test_incremental_view_and_filter(self):
        self.change("configure",active=True,channels=["counter"])
        rev=self.m.revision
        self.assertNotIn("events",self.m.control(dict(cmd="view",since=rev)))
        with t.collect(self.m,None) as sink:
            t.observe("physical",dict(action="new"))
            t.observe("meter",dict(start="2026-06-02T18:24+02:00",people=5))
        t.commit(sink)
        events=self.m.control(dict(cmd="view",since=rev))["events"]
        self.assertEqual([(e["at"],e["value"]) for e in events],[("2026-06-02T16:24:00Z",5)])
    def test_source_discriminator_and_untrusted_path(self):
        key=self.arm()
        with self.assertRaises(AppError):self.m.receive(key,t.pack(SITE,[sample(source="lab")]))
        with self.assertRaises(AppError):self.change("compare",source="all",channel="all",until=1,manager="xyz")
        with self.assertRaises(AppError):self.change("configure",active=True,channels=["world","world"])
