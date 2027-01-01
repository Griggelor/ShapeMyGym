"""Kursregeln im portablen Betrieb und Vergleich mit einem privaten PostgreSQL-Prüfcluster."""
from concurrent.futures import ThreadPoolExecutor
import threading
from contextlib import closing
from dataclasses import replace
import os
from pathlib import Path
import tempfile
import unittest

from app import db, member, pgkurse331 as courses, pgspeicher330 as pg
from app.common import AppError, SITES, sim_time
from app.server import Service


START = "2026-03-29T18:00"
LIVE = unittest.skipUnless(os.environ.get("SMG_PG_LAB"), "Separater PostgreSQL-Prüfjob")


def command(cid, revision, intent, rid):
    return dict(id=cid, revision=revision, intent=intent, request_id=rid, version=1)


class PortableContract(unittest.TestCase):
    def test_member_context_and_admin_boundaries(self):
        lab = pg.Lab("1"*32, 1)
        ctx = dict(role="member", demo=True, user="kurs-1", member_id=7, site="Nord")
        self.assertEqual(courses.Account.from_context(lab, ctx), courses.Account(lab, "Nord", "kurs-1", 7))
        for field, values in (("role", ("service", "admin", None)), ("demo", (False, 1, None)),
                              ("site", ("*", "West", None)), ("user", ("", "a/b", "x"*49, None)),
                              ("member_id", (True, 0, -1, 10**18, "7", None))):
            for value in values:
                with self.subTest(field=field, value=value), self.assertRaises(AppError) as rejected:
                    courses.Account.from_context(lab, {**ctx, field: value})
                self.assertEqual((rejected.exception.status, rejected.exception.code), (403, "ACCESS_DENIED"))
        for action, args in ((courses.prepare, ([], [])), (courses.snapshot, ()),
                             (courses.set_enabled, ("Nord", "kurs-1", False))):
            with self.assertRaises(AppError) as rejected:
                action(lab, "service", *args)
            self.assertEqual(rejected.exception.status, 403)

    def test_strict_commands(self):
        body = command(1, 0, "book", "Ab.1_:2-")
        self.assertEqual(courses._command(body), (1, "book", 0, "Ab.1_:2-"))
        self.assertEqual(courses._command(command(10**18-1, 2**63-2, "cancel", "x"*100)),
                         (10**18-1, "cancel", 2**63-2, "x"*100))
        for key in body:
            with self.subTest(missing=key), self.assertRaises(AppError):
                courses._command({k: v for k, v in body.items() if k != key})
        for field, values in (("id", (True, 0, "1", 10**18)), ("version", (True, 2, "1")),
                              ("revision", (False, -1, 1.0, 2**63-1)), ("intent", ("unbook", None)),
                              ("request_id", (None, "x"*7, "x"*101, "probe/01", "probe-01\n")),
                              ("_site", ("Sued",)), ("member_id", (7,)), ("actor", ("kurs-2",))):
            for value in values:
                with self.subTest(field=field, value=value), self.assertRaises(AppError):
                    courses._command({**body, field: value})

    def test_choices_require_current_revision_and_consent(self):
        for roster, expected in (([], "book"), ([9], "wait"), ([1], "cancel"), ([9, 1], "cancel")):
            view = courses._view(1, START, 1, 3, roster, 1)
            member.check_booking(view, 3, expected)
            for other in {"book", "wait", "cancel"} - {expected}:
                with self.assertRaises(AppError):
                    member.check_booking(view, 3, other)
            for revision in (2, 4, 3.0):
                with self.assertRaises(AppError):
                    member.check_booking(view, revision, expected)

    def test_reconstruct_places_and_receipts(self):
        stamp = "2026-03-27T09:00:00Z"
        # Die frühere Bestätigung eines inzwischen gesperrten Kontos bleibt gültig.
        first = ("Nord", 1, 7, "a", "probe-01", "book", 1, 1, stamp)
        wait = ("Nord", 1, 8, "b", "probe-01", "wait", 2, 2, stamp)
        cancel = ("Nord", 1, 7, "a", "probe-02", "cancel", 3, 2, stamp)
        stand = courses.Stand((("Nord", 1, START, 1, 3),),
                              (("Nord", "a", 7, False), ("Nord", "b", 8, True)),
                              (("Nord", 1, 8, 2),), (first, wait, cancel))
        courses.verify(stand, 2)
        for pos, index, value in ((0, 0, "Sued"), (0, 1, 2), (0, 2, 8), (0, 3, "b"),
                                  (1, 5, "book"), (1, 6, 3), (2, 4, first[4]),
                                  (2, 7, 1), (2, 7, 3), (0, 7, True), (2, 4, "kurz"), (0, 8, "unbekannt")):
            records = list(stand.receipts)
            row = records[pos]
            records[pos] = row[:index] + (value,) + row[index+1:]
            with self.subTest(change=(pos, index, value)), self.assertRaises(AppError):
                courses.verify(replace(stand, receipts=tuple(records)), 2)
        for patch in (dict(receipts=(first, cancel)), dict(receipts=(first, wait)),
                      dict(courses=(("Nord", 1, START, 1, 2),)), dict(accounts=stand.accounts[:1]),
                      dict(courses=(("Nord", 1, "2026-02-31T18:00", 1, 3),)),
                      dict(courses=(("Nord", 1, START, 0, 3),)),
                      dict(places=()), dict(places=(("Nord", 1, 8, 1),))):
            with self.subTest(patch=patch), self.assertRaises(AppError):
                courses.verify(replace(stand, **patch), 2)


class CourseFlow(unittest.TestCase):
    def test_sqlite_reference(self):
        self.compare(None)

    @LIVE
    def test_postgres_matches_sqlite(self):
        self.compare(pg.Lab.create("admin"))

    def compare(self, lab):
        with tempfile.TemporaryDirectory() as folder, sim_time("2026-03-27T10:00"):
            service = Service(Path(folder) / "kurs.sqlite3")
            admin = service.request("", "login", dict(login="admin"))["session"]
            tokens, bindings, catalog = {}, {}, []
            with closing(db.connect(service.path)) as conn:
                # Nur die Testkonfiguration erhält einen Einzelplatz und neue Demozugänge.
                conn.execute("UPDATE courses SET capacity=1")
                for site in SITES:
                    course, = service.request(admin, "state", dict(_site=site))["courses"]
                    self.assertEqual(course["starts"], START)
                    catalog.append((site, course["id"], START, 1))
                    for i in range(3):
                        user = f"probe-{site.lower()}-{i}"
                        mid = service.request(admin, "studio.member", dict(
                            _site=site, name=user, email=user+"@example.invalid"))["id"]
                        conn.execute("INSERT INTO users(login,role,site,member_id,demo) VALUES(?,'member',?,?,1)",
                                     (user, site, mid))
                        token = service.request("", "login", dict(login=user))["session"]
                        tokens[site, i] = token
                        bindings[site, i] = service.context(conn, token, site)
                    other = next(s for s in SITES if s != site)
                    with self.assertRaises(AppError) as rejected:
                        service.context(conn, tokens[site, 0], other)
                    self.assertEqual(rejected.exception.status, 403)
            if lab:
                courses.prepare(lab, "admin", catalog,
                                [(c["site"], c["user"], c["member_id"]) for c in bindings.values()])
            for site, cid, _, _ in catalog:
                with self.subTest(site=site):
                    clients = [courses.Account.from_context(lab, bindings[site, i]) for i in range(3)] if lab else []
                    self.sequence(service, site, cid, [tokens[site, i] for i in range(3)], clients)
            if lab:
                snapshot = courses.snapshot(lab, "admin")
                self.assertEqual(len(snapshot.receipts), 6 * len(SITES))
                self.assertEqual(len(snapshot.places), 2 * len(SITES))

    def sequence(self, service, site, cid, tokens, clients):
        def send(i, body, *, rejected=False, repeat=False):
            def sqlite():
                return service.request(tokens[i], "member.booking", dict(body, _site=site))
            calls = [sqlite]
            if clients:
                calls.append(lambda: clients[i].submit(body))
            for call in calls:
                if rejected:
                    with self.assertRaises(AppError) as error:
                        call()
                    self.assertEqual((error.exception.status, error.exception.code), (400, "RULE"))
                else:
                    answer = dict(id=cid, intent=body["intent"], revision=body["revision"]+1, version=1)
                    if repeat:
                        answer["duplicate"] = True
                    self.assertEqual(call(), answer)

        def check(revision, roster):
            for i, token in enumerate(tokens):
                view, = service.request(token, "member.home", dict(_site=site, version=1))["courses"]
                pos = roster.index(i)+1 if i in roster else 0
                expected = dict(id=cid, starts=START, revision=revision, capacity=1, booked=len(roster),
                                position=pos, waiting=max(0, pos-1))
                self.assertEqual({key: view[key] for key in expected}, expected)
                if clients:
                    self.assertEqual(clients[i].courses(), [expected])

        first = command(cid, 0, "book", "auftrag-01")
        join = command(cid, 1, "wait", "auftrag-01")
        send(0, first)
        send(1, first, rejected=True)  # Veraltet, keine automatische Warteliste und kein Beleg.
        send(1, dict(first, revision=1), rejected=True)
        check(1, [0])
        send(1, join)
        send(2, command(cid, 2, "wait", "auftrag-01"))
        check(3, [0, 1, 2])
        send(1, command(cid, 3, "cancel", "auftrag-02"))
        check(4, [0, 2])
        send(1, command(cid, 4, "wait", "auftrag-03"))
        check(5, [0, 2, 1])
        cancel = command(cid, 5, "cancel", "auftrag-02")
        send(0, dict(cancel, request_id=first["request_id"]), rejected=True)
        send(0, cancel)
        send(0, first, repeat=True)
        send(1, join, repeat=True)
        send(0, cancel, repeat=True)
        check(6, [2, 1])
        with sim_time(START):
            send(2, command(cid, 6, "cancel", "auftrag-02"), rejected=True)
            send(0, first, repeat=True)
            self.assertFalse(service.request(tokens[0], "member.home", dict(_site=site, version=1))["courses"])
            if clients:
                self.assertEqual(clients[0].courses(), [])

    @LIVE
    def test_account_scope_and_revocation(self):
        lab = pg.Lab.create("admin")
        courses.prepare(lab, "admin", [(s, cid, START, 1) for s in SITES for cid in (1, 2)],
                        [("Nord", "a", 7), ("Nord", "b", 8), ("Sued", "a", 8)])
        north = courses.Account(lab, "Nord", "a", 7)
        south = courses.Account(lab, "Sued", "a", 8)
        first = command(1, 0, "book", "auftrag-01")
        with sim_time("2026-03-27T10:00"):
            saved = north.submit(first)
            self.assertEqual(south.submit(first), saved)
            with self.assertRaises(AppError) as conflict:
                north.submit(dict(first, id=2))
            self.assertEqual(conflict.exception.status, 400)
            courses.set_enabled(lab, "admin", "Nord", "a", False)
            before = courses.snapshot(lab, "admin")
            for denied in (north, replace(north, site="Sued"), replace(north, actor="b"),
                           replace(south, actor="b")):
                for action, args in ((denied.courses, ()), (denied.submit, (first,)),
                                     (denied.submit, (command(2, 0, "book", "auftrag-02"),))):
                    with self.assertRaises(AppError) as rejected:
                        action(*args)
                    self.assertEqual((rejected.exception.status, rejected.exception.code), (403, "ACCESS_DENIED"))
            self.assertEqual(south.submit(first), dict(saved, duplicate=True))
            self.assertEqual(courses.snapshot(lab, "admin"), before)
            courses.set_enabled(lab, "admin", "Nord", "a", True)
            self.assertEqual(north.submit(first), dict(saved, duplicate=True))

    @LIVE
    def test_two_targets_during_bookings_and_controlled_return(self):
        source = pg.Lab.create("admin", writer_id="a"*32)
        targets = ("b"*32, "c"*32)
        courses.prepare(source, "admin", [(s, 1, START, 1) for s in SITES],
                        [(s, "probe", 1) for s in SITES])
        initial = courses.checkpoint(source, "admin")
        booking = command(1, 0, "book", "auftrag-01")
        cancel = command(1, 1, "cancel", "auftrag-02")
        held = threading.Barrier(3, timeout=15)
        release = threading.Event()

        class Held(courses.Account):
            def _before_commit(self):
                held.wait()
                if not release.wait(25):
                    raise RuntimeError("Freigabe der Buchungen fehlt.")

        def book(site):
            with sim_time("2026-03-27T10:00"):
                return Held(source, site, "probe", 1).submit(booking)

        def compete(pool, expected):
            ready = threading.Barrier(2, timeout=15)
            def attempt(target):
                ready.wait()
                try:
                    return courses.handover(source, "admin", target, expected)
                except AppError as error:
                    return error.code
            futures = [pool.submit(attempt, target) for target in targets]
            return [future.result(timeout=20) for future in futures]

        with ThreadPoolExecutor(max_workers=4) as pool:
            writes = [pool.submit(book, s) for s in SITES]
            try:
                held.wait()
                self.assertEqual(compete(pool, initial), ["LAB_LOCKED"]*2)
            finally:
                release.set()
            for future in writes:
                self.assertEqual(future.result(timeout=15)["revision"], 1)
            # Nacheinander müssen beide denselben veralteten Stand erkennen.
            # Bei Gleichzeitigkeit könnte die andere Prüfung selbst die Zeile halten.
            for target in targets:
                with self.assertRaises(AppError) as error:
                    courses.handover(source, "admin", target, initial)
                self.assertEqual(error.exception.code, "CHECKPOINT_MISMATCH")
            current = courses.checkpoint(source, "admin")
            self.assertEqual(len(current.bookings.receipts), 2)
            results = compete(pool, current)
        winners = [i for i, result in enumerate(results) if isinstance(result, pg.Lab)]
        self.assertEqual(len(winners), 1)
        index, = winners
        active = results[index]
        self.assertEqual(active, pg.Lab(source.key, 2, targets[index]))
        self.assertIn(results[1-index], ("LAB_LOCKED", "STALE_WRITER"))
        loser = replace(active, writer_id=targets[1-index])
        self.assertEqual(courses.snapshot(active, "admin"), current.bookings)

        def denied(call, *args):
            with self.assertRaises(AppError) as error:
                call(*args)
            self.assertEqual((error.exception.status,error.exception.code), (503,"STALE_WRITER"))

        with sim_time("2026-03-27T10:00"):
            for site in SITES:
                order = pg.Order(site, "einheiten-01", 0, 7)
                for lab in (source, loser, replace(active, writer_id=""), replace(source, generation=2)):
                    old = courses.Account(lab, site, "probe", 1)
                    denied(old.submit, booking)
                    denied(old.submit, cancel)
                    denied(lab.writer("service", site).submit, order)
                account = courses.Account(active, site, "probe", 1)
                self.assertTrue(account.submit(booking)["duplicate"])
                self.assertEqual(account.submit(cancel)["revision"], 2)
            lagging = courses.checkpoint(active, "admin")
            for site in SITES:
                receipt, repeated = active.writer("service",site).submit(pg.Order(site,"einheiten-01",0,7))
                self.assertFalse(repeated)
                self.assertEqual((receipt.generation,receipt.total),(2,7))
            with self.assertRaises(AppError) as error:
                courses.handover(active, "admin", source.writer_id, lagging)
            self.assertEqual(error.exception.code, "CHECKPOINT_MISMATCH")
            final = courses.checkpoint(active, "admin")
            returned = courses.handover(active, "admin", source.writer_id, final)
            self.assertEqual(returned, replace(source, generation=3))
            self.assertEqual(courses.snapshot(returned, "admin"), final.bookings)
            for site in SITES:
                again = command(1, 2, "book", "auftrag-03")
                for lab in (source, active, loser):
                    denied(courses.Account(lab,site,"probe",1).submit, again)
                account = courses.Account(returned, site, "probe", 1)
                for prior in (booking, cancel):
                    self.assertTrue(account.submit(prior)["duplicate"])
                self.assertEqual(account.submit(again)["revision"], 3)
                original, repeat = returned.writer("service",site).submit(pg.Order(site,"einheiten-01",0,7))
                self.assertTrue(repeat)
                self.assertEqual(original, pg.Receipt(site,"einheiten-01",7,1,7,2))
            result = courses.checkpoint(returned, "admin")
            self.assertEqual(result.units.receipts, final.units.receipts)
            self.assertEqual(result.bookings.places, tuple((s,1,1,3) for s in SITES))
            self.assertEqual([(r[0],r[5],r[6],r[7]) for r in result.bookings.receipts],
                             [(s,intent,n,n) for s in SITES for n,intent in enumerate(("book","cancel","book"),1)])
