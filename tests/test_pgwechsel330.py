"""Portable Prüfungen der Freigabereihenfolge. Keine Server oder Werkzeuge starten."""
import os
from contextlib import nullcontext
from pathlib import Path
import tempfile
import unittest

from scripts import pgwechsel330 as switch
from tests.ersatz import environment, substitute


class SwitchGuard(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.target = self.root/"standby"
        self.data = self.root/"data"
        self.data.mkdir()
        self.pid = self.data/"postmaster.pid"
        self.marker = self.root/"pgwechsel330.start"

    def test_explicit_ownership_and_same_start_required(self):
        start = b"12345\n"+os.fsencode(self.data)+b"\n1234567\n"
        self.pid.write_bytes(start+b"5432\n")
        with self.assertRaises(RuntimeError):
            switch._owned(self.root)
        self.marker.write_bytes(start)
        switch._owned(self.root)
        self.pid.write_bytes(start.replace(b"1234567",b"1234568"))
        with substitute(switch,"_tool",lambda *args:self.fail("Unerwarteter Werkzeugeinsatz")),self.assertRaises(RuntimeError):
            switch._stop(self.root)

    def test_stopped_requires_removed_socket_and_clean_shutdown(self):
        called = []
        def tool(program,*args,expected=0):
            called.append((program,expected))
            return b"Database cluster state:   in production\n"
        with substitute(switch,"_tool",tool):
            marker = self.root/".s.PGSQL.5432"
            marker.touch()
            with self.assertRaises(RuntimeError):
                switch._stopped(self.root)
            self.assertFalse(called)
            marker.unlink()
            with self.assertRaises(RuntimeError):
                switch._stopped(self.root)
        self.assertEqual(called,[("pg_ctl",3),("pg_controldata",0)])
        def clean(program,*args,expected=0):
            return b"Database cluster state:   shut down\n"
        with substitute(switch,"_tool",clean):
            switch._stopped(self.root)

    def test_promotion_gates(self):
        for fault in ("running","identity","behind","different","returned",None):
            with self.subTest(fault=fault):
                actions = []
                def stop_check(root):
                    actions.append("offline")
                    if fault=="running" or (fault=="returned" and actions.count("offline")==2):
                        raise RuntimeError("Noch in Betrieb")
                def identity(root,standby):
                    actions.append("standby" if standby else "new")
                    return "foreign" if fault=="identity" else "known"
                def distance(target,mark):
                    actions.append("wal")
                    return 1 if fault=="behind" else 0
                def snapshot(target,lab):
                    actions.append("data")
                    return 2 if fault=="different" else 1
                def promote(program,*args):
                    self.assertEqual((program,args[-1]),("pg_ctl","promote"))
                    actions.append("promote")
                with substitute(switch,"_stopped",stop_check),substitute(switch,"_identity",identity), \
                     substitute(switch,"_distance",distance),substitute(switch,"_read_only",snapshot), \
                     substitute(switch,"_tool",promote):
                    args=(self.root,self.target,None,"known","0/01",1)
                    if fault is None:
                        switch._promote(*args)
                        self.assertEqual(actions,["offline","standby","wal","data","offline","promote","new"])
                    else:
                        with self.assertRaises(RuntimeError):
                            switch._promote(*args)
                        self.assertNotIn("promote",actions)

    def test_environment_restored_after_error(self):
        with environment({"SMG_PG_LAB":str(self.root)}):
            with self.assertRaises(RuntimeError),switch._at(self.target):
                self.assertEqual(os.environ["SMG_PG_LAB"],str(self.target))
                raise RuntimeError("Testabbruch")
            self.assertEqual(os.environ["SMG_PG_LAB"],str(self.root))

    def test_only_read_only_sqlstate_counts(self):
        class FakeConnection:
            transaction = staticmethod(nullcontext)
        class Rejection(Exception):
            def __init__(self,code):
                self.sqlstate = code
        lab = switch.pg.Lab("1"*32,2)
        order = switch.pg.Order("Nord","rueckkehr-01",3,2)
        for state in ("25006","SM001","23505","08006",None):
            def submit(db,key,generation,request):
                self.assertEqual((key,generation,request),(lab.key,2,order))
                if state:
                    raise Rejection(state)
            with self.subTest(state=state),substitute(switch.pg,"_submit",submit):
                if state=="25006":
                    switch._reject_write(FakeConnection(),lab,order)
                else:
                    with self.assertRaises(Rejection if state else RuntimeError):
                        switch._reject_write(FakeConnection(),lab,order)

    def test_return_never_reuses_existing_directory(self):
        (self.data/"global").mkdir()
        (self.data/"global"/"pg_control").write_bytes(b"alte Quelle")
        (self.root/"returning").mkdir()
        with substitute(switch,"_stopped",lambda root:None),substitute(switch,"_identity",lambda *a:"known"), \
             substitute(switch,"_tool",lambda *args:self.fail("Kein Clusterstart erlaubt")):
            with self.assertRaises(FileExistsError):
                switch._rebuild(self.root,self.target,"known",None,None)
        self.assertEqual((self.data/"global"/"pg_control").read_bytes(),b"alte Quelle")

    def test_return_aborts_and_cleans_only_new_directory(self):
        (self.data/"global").mkdir()
        control = self.data/"global"/"pg_control"
        control.write_bytes(b"alte Quelle")
        stopped = []
        replica = self.root/"returning"
        def fail(primary,copy,*args):
            self.assertEqual((primary,copy),(self.target,replica))
            self.assertEqual(os.environ["SMG_PG_LAB"],str(primary))
            (copy/"data").mkdir()
            (copy/"data"/"postmaster.pid").touch()
            raise RuntimeError("Verbindung unterbrochen")
        def tool(program,*args):
            stopped.append((program,args[1],args[-1]))
        with environment({"SMG_PG_LAB":str(self.root)}),substitute(switch,"_stopped",lambda root:None), \
             substitute(switch,"_identity",lambda *a:"known"),substitute(switch,"_follow",fail), \
             substitute(switch,"_tool",tool):
            with self.assertRaisesRegex(RuntimeError,"Verbindung unterbrochen"):
                switch._rebuild(self.root,self.target,"known",None,None)
            self.assertEqual(os.environ["SMG_PG_LAB"],str(self.root))
        self.assertEqual(stopped,[("pg_ctl",replica/"data","stop")])
        self.assertEqual(control.read_bytes(),b"alte Quelle")

    def test_cleanup_attempts_both_even_after_target_failure(self):
        actions = []
        self.pid.touch()
        def fail(source,target,identity):
            (target/"data").mkdir()
            (target/"data"/"postmaster.pid").touch()
            raise RuntimeError("Testabbruch")
        def stop_target(program,*args):
            actions.append(args[1])
            raise RuntimeError("Stopp fehlgeschlagen")
        with substitute(switch.pg,"_labor",lambda:self.root),substitute(switch,"_owned",lambda path:None), \
             substitute(switch,"_identity",lambda *args:"test"),substitute(switch,"_exercise",fail), \
             substitute(switch,"_tool",stop_target),substitute(switch,"_stop",lambda path:actions.append(path/"data")):
            with self.assertRaises(RuntimeError):
                switch.run()
        self.assertEqual(actions,[self.target/"data",self.data])
