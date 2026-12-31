"""Ausfallprobe ohne PostgreSQL. Nur temporäre Startbelege und simulierte Werkzeugantworten."""
from contextlib import ExitStack, contextmanager
from dataclasses import replace
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest

from scripts import pgausfall332 as failure
from scripts import pgwechsel330 as switch
from tests.ersatz import environment, substitute


class Failover(unittest.TestCase):
    def setUp(self):
        self.source = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.target = self.source/"standby"
        self.marker = self.source/"pgwechsel330.start"
        for root, pid in ((self.source, 12345), (self.target, 12346)):
            data = root/"data"
            data.mkdir(parents=True)
            (data/"postmaster.pid").write_bytes(
                str(pid).encode()+b"\n"+os.fsencode(data)+b"\n1234567\n5432\n")
        self.pid = self.source/"data"/"postmaster.pid"
        self.lab = switch.pg.Lab("1"*32, 1)
        self.enterContext(substitute(switch, "_tool", self.forbid))
        self.enterContext(substitute(switch.pg, "_transaction", self.forbid))

    def forbid(self, *args, **kwargs):
        self.fail("Kein Prozess- oder Datenbankzugriff in der portablen Prüfung")

    def test_existing_laboratory_is_never_used(self):
        with environment({"SMG_PG_LAB": str(self.source)}), self.assertRaises(RuntimeError):
            failure.run()
        self.assertFalse(self.marker.exists())

    def test_start_record_is_exclusive_and_bound_to_process(self):
        stamp = failure._record(self.source)
        self.assertEqual(stamp, self.marker.read_bytes())
        self.assertEqual(stamp.splitlines(), self.pid.read_bytes().splitlines()[:3])
        switch._owned(self.source)
        self.pid.write_bytes(self.pid.read_bytes().replace(b"1234567", b"1234568"))
        with self.assertRaises(RuntimeError):
            switch._owned(self.source)
        with self.assertRaises((OSError, RuntimeError)):
            failure._record(self.source)
        self.assertEqual(self.marker.read_bytes(), stamp)

    def test_cleanup_of_unregistered_standby_requires_proven_source(self):
        failure._record(self.source)
        marker = self.target/"pgwechsel330.start"
        def stop(path):
            self.assertEqual(path, self.target)
            switch._owned(path)
            stopped.append(path)
        for fault in ("folder", "identity", None):
            stopped = []
            def identity(path, standby):
                self.assertEqual(path, self.target if standby else self.source)
                return "other" if standby and fault == "identity" else "known"
            def laboratory():
                return self.target if fault == "folder" else self.source
            with self.subTest(fault=fault), substitute(switch.pg, "_labor", laboratory), \
                 substitute(switch, "_identity", identity), substitute(switch, "_stop", stop):
                if fault:
                    with self.assertRaises(RuntimeError):
                        failure._cleanup(self.target, self.source)
                    self.assertFalse(marker.exists())
                    self.assertFalse(stopped)
                else:
                    failure._cleanup(self.target, self.source)
                    self.assertEqual(stopped, [self.target])

    def test_only_confirmed_unclean_shutdown_counts(self):
        with self.assertRaises(RuntimeError):
            failure._crashed(self.source)
        self.pid.unlink()
        socket = self.source/".s.PGSQL.5432"
        socket.touch()
        with self.assertRaises(RuntimeError):
            failure._crashed(self.source)
        socket.unlink()
        prefix = b"Database cluster state:   "
        for state in (b"in production", b"shut down", b"shut down in recovery", b"in archive recovery",
                      b"", b"in production\n"+prefix+b"shut down"):
            calls = []
            def tool(program, *args, expected=0):
                self.assertIn(self.source/"data", args)
                calls.append((program, expected))
                if program == "pg_ctl":
                    self.assertIn("status", args)
                    return b""
                return prefix+state+b"\n"
            with self.subTest(state=state), substitute(switch, "_tool", tool):
                if state == b"in production":
                    failure._crashed(self.source)
                else:
                    with self.assertRaises(RuntimeError):
                        failure._crashed(self.source)
                self.assertEqual(calls, [("pg_ctl", 3), ("pg_controldata", 0)])

    def snapshot(self, revision=2):
        counter = switch.pg.Snapshot(1, (switch.pg.Receipt("Nord", "wechsel-00", 2, 1, 2, 1),
                                         switch.pg.Receipt("Sued", "wechsel-00", 3, 1, 3, 1)),
                                     (("Nord", 1, 2), ("Sued", 1, 3)))
        catalog, accounts, places, receipts = [], [], [], []
        for site, first, second in (("Nord", 1, 2), ("Sued", 2, 1)):
            catalog.append((site, 1, "2027-01-02T18:00", 1, revision))
            accounts.extend((site, f"probe{mid}", mid, True) for mid in (1, 2))
            if revision == 2:
                places.append((site, 1, first, 1))
            places.append((site, 1, second, 2))
            for i, mid in enumerate((first, second, first)[:revision]):
                receipts.append((site, 1, mid, f"probe{mid}", f"kurswechsel-{i}",
                                 ("book", "wait", "cancel")[i], i+1, 1, "2026-12-31T12:00:00Z"))
        classes = switch.courses.Stand(tuple(catalog), tuple(accounts), tuple(places), tuple(receipts))
        switch.pg._verify(counter)
        switch.courses.verify(classes, 1)
        return switch.Comparison(counter, classes)

    def test_both_cancellations_must_be_new_and_visible_on_the_open_connection(self):
        db, expected, pending = object(), self.snapshot(), self.snapshot(3)
        for fault in ("duplicate", "places", "receipt", None):
            events = []
            def submit(account, connection, body):
                self.assertIs(connection, db)
                self.assertEqual(body, dict(id=1, version=1, intent="cancel", revision=2,
                                            request_id="kurswechsel-2"))
                events.append((account.site, account.mid))
                answer = dict(id=1, version=1, intent="cancel", revision=3)
                return dict(answer, duplicate=True) if fault == "duplicate" else answer
            def read(connection, lab):
                self.assertIs(connection, db)
                self.assertEqual(lab, self.lab)
                events.append("read")
                if fault == "places":
                    return replace(pending, classes=replace(pending.classes, places=expected.classes.places))
                if fault == "receipt":
                    return replace(pending, classes=replace(pending.classes, receipts=pending.classes.receipts[:-1]))
                return pending
            with self.subTest(fault=fault), substitute(switch.courses.Account, "_submit", submit), \
                 substitute(switch, "_read", read):
                if fault:
                    with self.assertRaises(RuntimeError):
                        failure._open_cancellations(db, self.lab, expected)
                else:
                    failure._open_cancellations(db, self.lab, expected)
                    self.assertEqual(events, [("Nord", 1), ("Sued", 2), "read"])

    def test_connection_loss_required_and_open_transaction_never_commits(self):
        class OperationalError(Exception):
            pass
        if "psycopg" in sys.modules:
            self.addCleanup(sys.modules.__setitem__, "psycopg", sys.modules["psycopg"])
        else:
            self.addCleanup(sys.modules.pop, "psycopg", None)
        sys.modules["psycopg"] = SimpleNamespace(OperationalError=OperationalError)
        expected = self.snapshot()
        args = (self.source, self.target, self.lab, "known", "0/123", expected, b"start")
        for closed, state, valid in ((True, None, True), (False, "57P01", True), (False, "57P02", True),
                                     (False, "08006", False), (False, "active", False)):
            events = []
            def execute(sql):
                self.assertEqual(sql, "SELECT 1")
                events.append("probe")
                if state != "active":
                    error = OperationalError()
                    error.sqlstate = state
                    raise error
            connection = SimpleNamespace(execute=execute, closed=closed)
            @contextmanager
            def transaction():
                try:
                    yield connection
                except BaseException:
                    events.append("rollback")
                    raise
                self.fail("Offene Absagen würden festgeschrieben")
            def cancel(db, lab, baseline):
                self.assertIs(db, connection)
                self.assertEqual((lab, baseline), (self.lab, expected))
                events.append("pending")
            def interrupt(*values):
                self.assertEqual(values, args)
                events.append("stop")
                return 42
            with self.subTest(closed=closed, state=state), substitute(switch.pg, "_transaction", transaction), \
                 substitute(failure, "_interrupt", interrupt), substitute(failure, "_open_cancellations", cancel):
                if valid:
                    self.assertEqual(failure._break_session(*args), 42)
                else:
                    with self.assertRaises(RuntimeError):
                        failure._break_session(*args)
                self.assertEqual(events, ["pending", "stop", "probe", "rollback"])

    def test_interruption_and_promotion_require_the_same_confirmed_state(self):
        stamp = failure._record(self.source)
        failure._record(self.target)
        expected = self.snapshot()
        gates = ("replica", "lag", "counter", "receipt", "account", "owner", "caught_up", "ahead")
        for phase, extra in (("interrupt", ("source", "stamp", "folder")),
                             ("promote", ("running", "returned", "new_identity"))):
            for fault in gates + extra:
                with self.subTest(phase=phase, fault=fault):
                    self.exercise(phase, fault, stamp, expected)

    def exercise(self, phase, fault, stamp, expected):
        interrupt = phase == "interrupt"
        owner = self.source if interrupt else self.target
        events = []
        owned = switch._owned

        def verify_owner(path):
            events.append("owned")
            self.assertEqual(path, owner)
            if fault == "owner":
                raise RuntimeError("Startbeleg abweichend")
            owned(path)

        def identity(path, standby):
            kind = "source" if path == self.source else "replica" if standby else "new_identity"
            self.assertEqual((path, standby), (self.source, False) if kind == "source" else
                             (self.target, kind == "replica"))
            events.append(kind)
            return "other" if kind == fault else "known"

        def distance(path, mark):
            self.assertEqual((path, mark), (self.target, "0/123"))
            events.append("wal")
            return {"lag": 1, "ahead": -1}.get(fault, 0)

        def read_only(path, lab):
            self.assertEqual((path, lab), (self.target, self.lab))
            events.append("read")
            if fault == "counter":
                nord, sued = expected.counter.receipts
                rows = (nord, replace(sued, request_id="wechsel-01"))
                return replace(expected, counter=replace(expected.counter, receipts=rows))
            if fault == "receipt":
                return replace(expected, classes=replace(expected.classes, receipts=()))
            if fault == "account":
                disabled = (("Nord", "probe1", 1, False), *expected.classes.accounts[1:])
                return replace(expected, classes=replace(expected.classes, accounts=disabled))
            return expected

        def offline(path):
            self.assertEqual(path, self.source)
            events.append("offline")
            if fault == "running" or (fault == "returned" and events.count("offline") == 2):
                raise RuntimeError("Quelle aktiv")

        def tool(program, *args):
            self.assertEqual(program, "pg_ctl")
            self.assertIn(owner/"data", args)
            self.assertEqual(args[-1], "stop" if interrupt else "promote")
            if interrupt:
                self.assertEqual(args[args.index("-m")+1], "immediate")
            else:
                self.assertEqual(events.count("offline"), 2)
            self.assertTrue({"owned", "replica", "wal", "read"} <= set(events))
            events.append("tool")

        def laboratory():
            return self.target if fault == "folder" else self.source

        with ExitStack() as stack:
            for name, stub in (("_owned", verify_owner), ("_identity", identity), ("_distance", distance),
                               ("_read_only", read_only), ("_tool", tool)):
                stack.enter_context(substitute(switch, name, stub))
            stack.enter_context(substitute(switch.pg, "_labor", laboratory))
            stack.enter_context(substitute(failure, "_crashed", offline))
            args = (self.source, self.target, self.lab, "known", "0/123", expected)
            operation = failure._promote
            if interrupt:
                operation = failure._interrupt
                args += (stamp+b"!" if fault == "stamp" else stamp,)
            if fault in ("caught_up", "ahead"):
                operation(*args)
                self.assertEqual(events.count("tool"), 1)
                if not interrupt:
                    self.assertLess(events.index("tool"), events.index("new_identity"))
            else:
                with self.assertRaises(RuntimeError):
                    operation(*args)
                self.assertEqual(events.count("tool"), int(fault == "new_identity"))
