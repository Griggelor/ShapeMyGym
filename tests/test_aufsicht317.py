"""Aufsicht bei Prozessende, unklarer Verbindung und abgebrochenem Verbund."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest

from app.aufsicht317 import Slot, NAMES, FILE, LIMIT, WINDOW, status
from app.alarm316 import private_file
from app.common import AppError
from betrieb316 import ROOT, ensemble, identifiers
from restore import lock_database
from server315 import private
from scripts.verbundprobe316 import until


class Policy(unittest.TestCase):
    def test_limit_and_expiry(self):
        slot=Slot("Nord")
        t=0
        for delay in (1,2,4):
            slot.failed(t,"exit")
            self.assertEqual(slot.snapshot(t)["retry"],delay)
            self.assertEqual(slot.state,"waiting")
            t+=delay
            slot.starts.append(t)
        slot.failed(t,"exit")
        self.assertEqual((slot.state,slot.reason),("blocked","limit"))
        slot.failed(t+WINDOW,"exit")
        self.assertEqual(slot.snapshot(t+WINDOW)["retry"],1)

    def test_configuration_immediately_blocks(self):
        slot=Slot("Alarm")
        slot.failed(time.monotonic(),"config")
        self.assertEqual((slot.state,slot.reason),("blocked","config"))

    def test_manager_outage_does_not_restart_receivers(self):
        class Alive:
            def poll(self):return None
        slot=Slot("Alarm")
        slot.proc=Alive()
        for t in (1,32,63,180):
            slot.last=(t,False)
            slot.check(t)
            self.assertEqual(slot.snapshot(t)["state"],"checking")
            self.assertEqual(slot.restarts,0)
        slot.last=(181,True)
        slot.check(181)
        self.assertEqual(slot.snapshot(181)["state"],"running")

    def test_redacted_snapshot_and_age(self):
        with tempfile.TemporaryDirectory() as loc:
            root=Path(loc)
            self.assertFalse(status(root)["enabled"])
            rows=[dict(name=n,state="running",reason="ok",restarts=1,retry=0) for n in NAMES]
            def store(age=0):
                private(root/FILE,dict(at=int(time.time())-age,services=rows))
                return status(root)
            latest=store()
            self.assertEqual(latest["restarts"],len(rows))
            self.assertTrue(latest["ok"])
            self.assertFalse(store(15)["fresh"])
            self.assertFalse(store(-60)["ok"])
            rows[1]["reason"]="fremdes-feld"
            self.assertNotIn("fremdes-feld",json.dumps(store()))
            self.assertFalse(store()["fresh"])
            rows[1]["reason"]="ok"
            rows[0]["restarts"]=True
            self.assertFalse(store()["ok"])

    def test_invalid_or_linked_file_is_never_current(self):
        with tempfile.TemporaryDirectory() as loc:
            root=Path(loc)
            (root/FILE).write_bytes(b"[]"*3000)
            self.assertFalse(status(root)["fresh"])
            (root/FILE).unlink()
            (root/FILE).mkdir()
            self.assertFalse(status(root)["fresh"])


class Processes(unittest.TestCase):
    def test_crash_limit_and_healthy_sibling(self):
        with tempfile.TemporaryDirectory() as loc:
            root=Path(loc)
            with ensemble(root,threading.Event(),team_port=0,supervise=True) as (_,jobs):
                until("Erster Kontakt",lambda:status(root)["ok"])
                initial=jobs.copy()
                _,keys=identifiers(root)
                for _ in range(LIMIT):
                    old=jobs["Nord"]
                    old.kill()
                    until("Ersatzleser",lambda:jobs["Nord"] is not old and status(root)["ok"])
                    self.assertIsNotNone(old.poll())
                    newer=identifiers(root)[1]
                    self.assertNotEqual(keys["Nord"],newer["Nord"])
                    self.assertEqual(keys["Sued"],newer["Sued"])
                    keys=newer
                jobs["Nord"].kill()
                def blocked():
                    return any(s["name"]=="Nord" and s["state"]=="blocked" and s["reason"]=="limit"
                               for s in status(root)["services"])
                until("Neustartgrenze",blocked)
                snap=status(root)
                self.assertEqual(snap["restarts"],LIMIT)
                self.assertFalse(snap["ok"])
                self.assertTrue(snap["fresh"])
                for name in ("Manager","Alarm","Sued"):
                    self.assertIs(jobs[name],initial[name])
                    self.assertIsNone(jobs[name].poll())
                self.assertNotIn(keys["Nord"].encode(),private_file(root/FILE,4096))
            self.assertFalse((root/FILE).exists())
            self.assertTrue(all(j.poll() is not None for j in jobs.values()))

    def test_supervisor_dies_all_children_release_locks(self):
        program="""from pathlib import Path
import sys,threading
from betrieb316 import ensemble
with ensemble(Path(sys.argv[1]),threading.Event(),team_port=0,supervise=True):
    threading.Event().wait(80)
"""
        with tempfile.TemporaryDirectory() as loc:
            root=Path(loc)
            with subprocess.Popen([sys.executable,"-B","-c",program,loc],cwd=ROOT,
                                  stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL) as proc:
                try:
                    until("Getrennter Verbund",lambda:status(root)["ok"])
                    with self.assertRaises(AppError) as busy:
                        with lock_database(root/'bestand'):pass
                    self.assertEqual(busy.exception.code,"START_BUSY")
                finally:
                    proc.kill()
                    proc.wait(8)
            def stopped():
                paths=[root/'laufend.json',root/'alarm'/'laufend.json',root/'edge-Nord-ui.json',
                       root/'edge-Sued-ui.json']
                if any(p.exists() for p in paths):return False
                try:
                    # laufend.json verschwindet vor dem Ende des Partnerprozesses.
                    # Der Manager hält die Bestandssperre bis partner.sqlite3 geschlossen ist.
                    for lock in (root/'betrieb',root/'bestand',root/'alarm',*paths[2:]):
                        with lock_database(lock):pass
                    return True
                except AppError as exc:
                    if exc.code!="START_BUSY":raise
                    return False
            until("Verbundende ohne verwaiste Prozesse",stopped)
