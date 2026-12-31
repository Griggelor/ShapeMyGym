"""Replikationsabstand mit synthetischen Quittungen prüfen, ohne Datenbankprozesse."""
from contextlib import ExitStack, nullcontext
from dataclasses import replace
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from scripts import pgabstand333 as lag, pgausfall332 as failure
from scripts import pgwechsel330 as switch
from tests.ersatz import substitute


def snapshot(revision):
    """Je Standort ein fester Platz, ab Revision 2 eine ausdrückliche Warteliste."""
    catalog, accounts, places, receipts, totals, counters = [], [], [], [], [], []
    for i, site in enumerate(("Nord", "Sued")):
        catalog.append((site, 1, "2027-01-02T18:00", 1, revision))
        accounts.extend((site, f"probe{mid}", mid, True) for mid in (1, 2))
        total = 0
        order = (1, 2) if site == "Nord" else (2, 1)
        for n, mid in enumerate(order[:revision]):
            units = 2 + i + 2*n
            total += units
            counters.append(switch.pg.Receipt(site, f"wechsel-0{n}", units, n+1, total, 1))
            places.append((site, 1, mid, n+1))
            receipts.append((site, 1, mid, f"probe{mid}", f"kurswechsel-{n}",
                             ("book", "wait")[n], n+1, 1, "2026-12-31T12:00:00Z"))
        totals.append((site, revision, total))
    counter = switch.pg.Snapshot(1, tuple(counters), tuple(totals))
    classes = switch.courses.Stand(tuple(catalog), tuple(accounts), tuple(places), tuple(receipts))
    switch.pg._verify(counter)
    switch.courses.verify(classes, 1)
    return switch.Comparison(counter, classes)


class ReplicationGap(unittest.TestCase):
    def setUp(self):
        self.lab = switch.pg.Lab("1"*32, 1)
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.source = root/"source"
        self.target = root/"standby"
        self.baseline = snapshot(1)
        self.expected = snapshot(2)
        # Die Rückmeldungen treffen nach Auftrag ein, die Tabellen sind nach Standort sortiert.
        north, north_wait, south, south_wait = self.expected.classes.receipts
        self.confirmed = tuple(row[:-1] for row in (north, south, north_wait, south_wait))
        self.enterContext(substitute(switch, "_tool", self.forbid))
        self.enterContext(substitute(switch.pg, "_transaction", self.forbid))

    def forbid(self, *args, **kwargs):
        self.fail("Kein Prozess- oder Datenbankzugriff in der portablen Prüfung")

    def test_only_first_confirmations_are_recorded(self):
        def submit(account, body):
            self.assertEqual(account.lab, self.lab)
            answer = dict(id=body["id"], intent=body["intent"], version=1, revision=body["revision"]+1)
            return dict(answer, duplicate=True) if repeat else answer
        with substitute(switch.courses.Account, "_submit", self.forbid), \
             substitute(switch.courses.Account, "submit", submit):
            repeat = False
            self.assertEqual(lag._confirm(self.lab, 0) + lag._confirm(self.lab, 1), self.confirmed)
            repeat = True
            with self.assertRaises(RuntimeError):
                lag._confirm(self.lab, 1)

    def test_receipts_are_bound_to_actual_orders(self):
        confirmed = self.confirmed
        self.assertEqual(lag._missing(self.baseline, confirmed), confirmed[2:])
        self.assertEqual(lag._missing(self.expected, confirmed), ())
        first, *rest = self.expected.classes.receipts
        for field, value in enumerate(("West", 2, 2, "probe2", "anderer-auftrag", "wait", 2, 2)):
            changed = first[:field]+(value,)+first[field+1:]
            state = replace(self.expected.classes, receipts=(changed, *rest))
            with self.subTest(field=field), self.assertRaises(RuntimeError):
                lag._missing(replace(self.expected, classes=state), confirmed)
        duplicate = replace(self.expected.classes, receipts=(first, first, *rest))
        with self.assertRaises(RuntimeError):
            lag._missing(replace(self.expected, classes=duplicate), confirmed)
        for invalid in (confirmed[:-1], confirmed+(confirmed[0],)):
            with self.assertRaises(RuntimeError):
                lag._missing(self.expected, invalid)

    def test_distance_and_receipts_are_independent_requirements(self):
        for distance in (0, -1):
            lag._check_data(distance, self.expected, self.expected, self.confirmed)
        one_missing = replace(self.expected, classes=replace(
            self.expected.classes, receipts=self.expected.classes.receipts[:-1]))
        first, *others = self.expected.classes.receipts
        updated = (first[:-1]+("2026-12-31T12:00:01Z",), *others)
        changed_time = replace(self.expected, classes=replace(self.expected.classes, receipts=updated))
        for distance, state, missing in ((1, self.expected, ()), (2, self.baseline, self.confirmed[2:]),
                                         (0, one_missing, self.confirmed[-1:]),
                                         (-1, self.baseline, self.confirmed[2:]),
                                         (0, changed_time, ()),
                                         (0, replace(self.expected, counter=self.baseline.counter), ())):
            with self.subTest(distance=distance, missing=len(missing)), self.assertRaises(lag.Incomplete) as denied:
                lag._check_data(distance, state, self.expected, self.confirmed)
            self.assertEqual((denied.exception.distance, denied.exception.missing), (distance, missing))
        with self.assertRaises(RuntimeError):
            lag._check_data(0, self.baseline, self.baseline, self.confirmed)
        for invalid in (False, None, 0.0, "0"):
            with self.assertRaises(RuntimeError):
                lag._check_data(invalid, self.expected, self.expected, self.confirmed)

    def test_standby_rejects_both_valid_waitlist_requests(self):
        class ReadOnly(Exception):
            sqlstate = "25006"
        def execute(sql):
            self.assertEqual(sql.strip().lower(), "show transaction_read_only")
            return SimpleNamespace(fetchone=lambda: (mode,))
        db = SimpleNamespace(execute=execute, transaction=nullcontext)
        def submit(account, connection, body):
            self.assertIs(connection, db)
            self.assertEqual(body, dict(id=1, version=1, intent="wait", revision=1, request_id="kurswechsel-1"))
            self.assertEqual(account.lab, self.lab)
            attempts.append((account.site, account.mid))
            if reject:
                raise ReadOnly
        def scope(root):
            self.assertEqual(root, self.target)
            return nullcontext()
        for mode, reject in (("on", True), ("on", False), ("off", True)):
            attempts = []
            with self.subTest(mode=mode, reject=reject), substitute(switch, "_at", scope), \
                 substitute(switch.pg, "_transaction", lambda: nullcontext(db)), \
                 substitute(switch.courses.Account, "_submit", submit):
                if mode == "on" and reject:
                    lag._read_only(self.target, self.lab)
                    self.assertEqual(attempts, [("Nord", 2), ("Sued", 1)])
                else:
                    with self.assertRaises(RuntimeError):
                        lag._read_only(self.target, self.lab)
                    if mode == "off":
                        self.assertFalse(attempts)

    def test_refusal_proves_positive_lag_and_unchanged_roles(self):
        args = (self.source, self.target, self.lab, "known", "0/123", self.baseline,
                self.expected, self.confirmed)
        for fault in ("source", "owner", "identity", "receiving", "paused", "caught_up",
                      "current", "counter", "writable", "returned", "changed", None):
            events = []
            def offline(source):
                self.assertEqual(source, self.source)
                events.append("offline")
                if fault == "source" or (fault == "returned" and events.count("offline") == 2):
                    raise RuntimeError("Quelle aktiv")
            def owned(target):
                self.assertEqual(target, self.target)
                events.append("owned")
                if fault == "owner":
                    raise RuntimeError("Startbeleg abweichend")
            def replay(target):
                self.assertEqual(target, self.target)
                events.append("replay")
                return True, "paused" if fault == "paused" else "not paused", fault == "receiving"
            def identity(target, standby):
                self.assertEqual((target, standby), (self.target, True))
                events.append("standby")
                return "other" if fault == "identity" else "known"
            def distance(target, mark):
                self.assertEqual((target, mark), (self.target, "0/123"))
                events.append("wal")
                return 0 if fault == "caught_up" else 15
            def read(target, lab):
                self.assertEqual((target, lab), (self.target, self.lab))
                events.append("read")
                if fault == "current" or (fault == "changed" and events.count("read") == 2):
                    return self.expected
                if fault == "counter":
                    return replace(self.baseline, counter=self.expected.counter)
                return self.baseline
            def read_only(target, lab):
                self.assertEqual((target, lab), (self.target, self.lab))
                events.append("readonly")
                if fault == "writable":
                    raise RuntimeError("Kopie hat den Auftrag angenommen")
            with self.subTest(fault=fault), ExitStack() as stack:
                for name, stub in (("_identity", identity), ("_distance", distance), ("_read_only", read),
                                   ("_stopped", offline), ("_owned", owned), ("_replay", replay)):
                    stack.enter_context(substitute(switch, name, stub))
                stack.enter_context(substitute(lag, "_read_only", read_only))
                if fault:
                    with self.assertRaises(RuntimeError):
                        lag._refuse(*args)
                else:
                    self.assertEqual(lag._refuse(*args), (15, 2))
                    self.assertLess(events.index("read"), events.index("readonly"))
                    self.assertEqual(events[events.index("readonly")+1:], ["offline", "read"])
                    self.assertTrue({"offline", "owned", "standby", "replay", "wal", "read", "readonly"}
                                    <= set(events))

    def test_offline_start_record_matches_server_identity_role_and_shutdown(self):
        identity = "123456789"
        for root, standby in ((self.source, False), (self.target, True)):
            data = root/"data"
            data.mkdir(parents=True)
            pid = data/"postmaster.pid"
            pid.write_bytes(b"12345\n"+os.fsencode(data)+b"\n1234567\n5432\n")
            stamp = failure._record(root)
            pid.unlink()
            signal = data/"standby.signal"
            if standby:
                signal.touch()
            for fault in ("marker", "pid", "socket", "signal", "identity", "state", None):
                def tool(program, *args, expected=0):
                    self.assertIn(data, args)
                    if program == "pg_ctl":
                        self.assertEqual((args[-1], expected), ("status", 3))
                        return b""
                    self.assertEqual(program, "pg_controldata")
                    cluster = "987654321" if fault == "identity" else identity
                    recovery = standby != (fault == "state")
                    state = "shut down in recovery" if recovery else "shut down"
                    return (f"Database system identifier:  {cluster}\n"
                            f"Database cluster state:      {state}\n").encode()
                socket = root/".s.PGSQL.5432"
                if fault == "pid":
                    pid.touch()
                if fault == "socket":
                    socket.touch()
                if fault == "signal":
                    signal.unlink() if standby else signal.touch()
                proof = stamp+b"!" if fault == "marker" else stamp
                with self.subTest(standby=standby, fault=fault), substitute(switch, "_tool", tool):
                    if fault:
                        with self.assertRaises(RuntimeError):
                            lag._offline(root, standby, identity, proof)
                    else:
                        lag._offline(root, standby, identity, proof)
                pid.unlink(missing_ok=True)
                socket.unlink(missing_ok=True)
                if fault == "signal":
                    signal.touch() if standby else signal.unlink()

    def test_return_preserves_roles_and_rechecks_after_both_retries(self):
        source, target = self.source, self.target
        db = SimpleNamespace(execute=lambda sql: SimpleNamespace(fetchone=lambda: ("0/123",)))
        pg = SimpleNamespace(Lab=SimpleNamespace(create=lambda role: self.lab),
                             _transaction=lambda: nullcontext(db))
        for fault in ("source", "standby", "after_retry", "identity", None):
            events = []
            def identity(node, standby):
                self.assertEqual(node, target if standby else source)
                return "other" if fault == "identity" and "retry" in events else "known"
            def restart(node, standby, cluster, stamp):
                self.assertEqual((node, cluster, stamp), (target, "known", b"B") if standby else
                                 (source, "known", b"A"))
                events.append("copy" if standby else "primary")
            def read(node, lab):
                self.assertEqual((node, lab), (target, self.lab))
                if "primary" not in events or fault == "standby":
                    return self.baseline
                events.append("copy_checked")
                return self.expected
            def snapshot_after_start(lab):
                if "primary" not in events or fault == "source" or (fault == "after_retry" and "retry" in events):
                    return self.baseline
                return self.expected
            def retry(account, revision, repeat):
                self.assertEqual((account.mid, revision, repeat), (2 if account.site == "Nord" else 1, 1, True))
                events.append("retry")
            with self.subTest(fault=fault), ExitStack() as stack:
                # Die Sperrentscheidung selbst wird oben separat geprüft.
                for module, methods in (
                    (switch, dict(pg=pg, _identity=identity, _snapshot=snapshot_after_start,
                                  _locked=lambda *a: self.expected, _copy_and_start=lambda *a: None,
                                  _await=lambda predicate, reason: self.assertTrue(predicate()),
                                  _replay=lambda node: (True, "not paused", True), _distance=lambda *a: 0,
                                  _read_only=read, _submit_course=retry, _positions=lambda *a: None)),
                    (switch.courses, dict(prepare=lambda *a: None)),
                    (failure, dict(_record=lambda node: b"B")),
                    (lag, dict(_confirm=lambda lab, i: self.confirmed[2*i:2*i+2],
                               _halt=lambda *a: None, _restart=restart, _refuse=lambda *a: (15, 2)))):
                    for name, stub in methods.items():
                        stack.enter_context(substitute(module, name, stub))
                if fault:
                    with self.assertRaises(RuntimeError):
                        lag._exercise(source, target, b"A")
                else:
                    result = lag._exercise(source, target, b"A")
                    self.assertTrue(result["uebernahme_verweigert"] and result["aufgeholt"])
                    self.assertEqual((result["generation"], result["kursquittungen"]), (1, 4))
                    self.assertEqual(events, ["copy", "primary", "copy_checked", "retry", "retry", "copy_checked"])
