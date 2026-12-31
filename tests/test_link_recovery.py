"""Reale Prozessabbrüche im getrennten Labor, ausschließlich im Testspielstand."""
from contextlib import closing, contextmanager
import os
from pathlib import Path
import queue
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest

from app import lab_store, link_protocol
from app.db import ROOT
from restore import lock_database
from scripts.generationstest import action, listen, one, play


# Nur der selbst gestartete Testmanager bricht ab. Die echte SQLite-Transaktion
# endet direkt vor oder nach dem Commit, in beiden Fällen ohne Antwort ans Labor.
CUT = """
import os, sys
sys.path.insert(0, sys.argv.pop(1))
phase = sys.argv.pop(1)
from app.manager_node import Node
import studio

original = Node.process
def process(self, verb, data, emit):
    cut = verb == "commit" and data.get("receipt")
    if cut and phase == "before":
        os._exit(47)
    result = original(self, verb, data, emit)
    if cut and phase == "after":
        os._exit(48)
    return result

Node.process = process
studio.main()
"""


class Recovery(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="ShapeMyGym Wiederanlauf ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.path = lab_store.slot_path(1, self.root)
        self.link = self.path.with_name(link_protocol.NAME)

    @contextmanager
    def start(self, mode, phase=None):
        args = [sys.executable, "-X", "utf8", "-B"]
        args += ["-c", CUT, str(ROOT), phase] if phase else [str(ROOT / "studio.py")]
        args += ["--no-browser", "--stop-on-eof"]
        if mode == "server":
            args += ["--lab-server", "--lab-root", str(self.root), "--slot", "1"]
        else:
            args += ["--lab-manager", "--link", str(self.link)]
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME")}
        env.update(SHAPEMYGYM_DB=str(self.root / "isoliert.sqlite3"),
                   TMPDIR=str(self.root), TEMP=str(self.root), TMP=str(self.root))
        with subprocess.Popen(args, cwd=self.root, env=env, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
            ready = queue.Queue()
            reader = threading.Thread(target=listen, args=(proc.stdout, mode, ready), daemon=True)
            reader.start()
            try:
                api = ready.get(timeout=20)
                self.assertIsNotNone(api, mode)
                yield proc, api
            finally:
                proc.stdin.close()
                try:
                    proc.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=4)
                    self.fail("Prozess reagiert nicht auf EOF")
                reader.join(timeout=3)

    def check_closed(self):
        self.assertFalse(self.link.exists())
        world, manager, partner = lab_store.components(self.path)
        with lock_database(world.parent), lock_database(manager):
            for path in (world, manager, partner):
                self.assertTrue(path.is_file())
                with closing(sqlite3.connect(path, timeout=1)) as db:
                    db.execute("BEGIN EXCLUSIVE")
                    self.assertEqual(db.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
                    self.assertFalse(db.execute("PRAGMA foreign_key_check").fetchall())
                    if path == world:
                        self.assertFalse(db.execute("SELECT 1 FROM pending").fetchall())
                        self.assertFalse(db.execute("SELECT 1 FROM undo").fetchall())

    def cut(self, phase):
        committed = phase == "after"
        with self.start("server") as (_, server):
            with self.start("manager", phase) as (proc, _):
                server.login()
                server.call("sim.action", _site="Nord", action="visit", params=dict(contract_id=4),
                            request_id="generation-scan", expect=(503,))
                self.assertEqual(proc.wait(timeout=8), 48 if committed else 47)
            self.assertIsNone(server.status(False)["pausedAt"]["Nord"])
            with closing(sqlite3.connect(self.path)) as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM pending").fetchone()[0], 1)
            with self.start("manager") as (_, manager):
                self.assertEqual(server.status(True)["generation"], 2)
                server.call("sim.state", _site="Nord", expect=(401,))
                server.login()
                manager.login()
                view = server.call("sim.state", _site="Nord")
                self.assertEqual(len(view["inside"]), int(committed))
                self.assertEqual(one(view["people"], id=4)["visits"], 9 if committed else 10)
                replay = action(server, "scan", "visit", contract_id=4)
                self.assertEqual(replay["duplicate"], committed)
                self.assertTrue(action(server, "scan", "visit", contract_id=4)["duplicate"])
                view = server.call("sim.state", _site="Nord")
                self.assertEqual(len(view["inside"]), 1)
                self.assertEqual(one(view["people"], id=4)["visits"], 9)
                events = manager.call("state", _site="Nord")["access"]["events"]
                self.assertEqual(one(events, door="opened", contract_id=4)["id"], replay["event"]["event_id"])
                self.assertFalse(server.call("sim.state", _site="Sued")["inside"])
        self.check_closed()

    def test_manager_lost_before_commit(self):
        self.cut("before")

    def test_manager_lost_after_commit_before_reply(self):
        self.cut("after")

    def test_hard_stop_webhook_replay_then_server_shutdown(self):
        with self.start("server") as (host, server):
            with self.start("manager") as (proc, _):
                server.login()
                play(server, "drop", "settings", settings=dict(webhook="lost", visits=0, pilot=False))
                lost = action(server, "lost", "pay", contract_id=2)["event"]
                self.assertEqual((lost["status"], lost["balance"]), ("unknown", 4490))
                # Fester Zeitschritt, damit der Abbruch nicht zufällig in einen Tick fällt.
                stopped = play(server, "step", "advance", minutes=1)["at"]
                proc.kill()
                self.assertNotEqual(proc.wait(timeout=8), 0)
            status = server.status(False)
            self.assertFalse(status["peer"])
            self.assertEqual(status["pausedAt"]["Nord"], stopped)
            with self.start("manager") as (proc, manager):
                server.login()
                manager.login()
                game = server.call("sim.state", _site="Nord")["game"]
                self.assertFalse(game["running"])
                self.assertEqual(game["at"], status["pausedAt"]["Nord"])
                for key, expected in (("retry", 1), ("again", 0)):
                    self.assertEqual(play(server, key, "replay")["replay"]["booked"], expected)
                attempts = manager.call("state", _site="Nord")["finance"]["attempts"]
                one(attempts, invoice_id=lost["invoice_id"], status="paid")
                host.stdin.close()
                self.assertEqual(host.wait(timeout=8), 0)
                self.assertEqual(proc.wait(timeout=8), 0)
        self.check_closed()
