"""Lokale Ferndienstproben auf Wegwerfdatenbanken, immer ohne Kontaktdienste."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from itertools import count
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from app import remote315
from app.common import AppError, sim_time
from app.db import connect, setup


USERS = {
    "admin": ("admin", "*"),
    "frueh": ("service", "Nord"),
    "spaet": ("service", "Nord"),
    "technik": ("tech", "Nord"),
    "team2": ("service", "Sued"),
    "finanzen": ("finance", "Nord"),
    "mitglied": ("member", "Nord"),
    "demo": ("admin", "*"),
}


def context(user, site=None):
    role, studio = USERS[user]
    return dict(user=user, role=role, site=site or ("Nord" if studio=="*" else studio),
                demo=user=="demo")


class RemoteTest(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)/"manager.sqlite3"
        self.ids = count(1)
        self.restart()
        with self.db() as db:
            db.executemany("INSERT INTO users(login,role,site,demo) VALUES(?,?,?,?)",
                [(name, role, site, name=="demo") for name, (role, site) in USERS.items() if name!="demo"])

    def add_demo_for_role_check(self):
        # Nur für die Prüfung am laufenden Dienst. Ein gemischter Bestand muss
        # beim Neustart abgewiesen werden.
        with self.db() as db:
            db.execute("INSERT INTO users(login,role,site,demo) VALUES('demo','admin','*',1)")

    def restart(self):
        setup(self.path, demo=False, profile="server-local")

    @contextmanager
    def db(self):
        with closing(connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            yield db

    def request(self, op, user="admin", case=None, *, site=None, **data):
        if case is not None:
            data.update(id=case["id"], revision=case["revision"])
        if op!="board":
            data.setdefault("request_id", f"remote-test-{next(self.ids)}")
        with self.db() as db:
            return remote315.handle(db, context(user, site), "remote."+op, data)

    def rejected(self, status, *args, **kwargs):
        with self.assertRaises(AppError) as err:
            self.request(*args, **kwargs)
        self.assertEqual(err.exception.status, status)

    def tick(self, ts):
        with self.db() as db:
            return remote315.tick(db, now_ts=ts)

    def plan(self, **args):
        data = dict(revision=0, primary="frueh", backup="technik", seconds=10)
        return self.request("roster", **{**data, **args})["roster"]

    def audit(self):
        with self.db() as db:
            return [r[0] for r in db.execute(
                "SELECT action FROM audit WHERE action LIKE 'Ferndienst%' ORDER BY id")]

    def test_handover_requires_second_ack_before_closing(self):
        self.add_demo_for_role_check()
        case = self.request("report", "technik", kind="help")["case"]
        self.assertEqual(case["target"], "frueh")
        self.rejected(400, "close", "admin", case, outcome="resolved")
        self.rejected(403, "ack", "spaet", case)
        accepted = self.request("ack", "frueh", case)["case"]
        self.assertEqual(accepted["owner"], "frueh")
        self.assertIsNone(accepted["due"])
        self.rejected(409, "ack", "admin", case)
        self.rejected(403, "close", "spaet", accepted, outcome="resolved")
        self.rejected(403, "handover", "spaet", accepted, to="technik")
        for invalid in ("frueh", "team2", "mitglied", "finanzen", "demo"):
            self.rejected(400, "handover", "frueh", accepted, to=invalid)
        pending = self.request("handover", "frueh", accepted, to="spaet")["case"]
        self.assertEqual((pending["state"], pending["owner"]), ("handover", "frueh"))
        self.rejected(400, "close", "frueh", pending, outcome="resolved")
        self.rejected(403, "ack", "frueh", pending)
        taken = self.request("ack", "spaet", pending)["case"]
        self.rejected(403, "close", "frueh", taken, outcome="resolved")
        self.rejected(400, "close", "spaet", taken, outcome="ohne Prüfung")
        closed = self.request("close", "spaet", taken, outcome="checked")["case"]
        self.assertEqual(closed["owner"], "spaet")
        self.assertEqual([e["event"] for e in closed["events"]],
                         ["report", "ack", "handover", "ack", "close"])
        self.assertEqual(self.request("board")["summary"], dict(open=0, waiting=0, escalated=0))
        self.assertEqual(self.request("board")["cases"], [closed])
        self.assertEqual(len(self.audit()), 5)

    def test_exact_deadlines_survive_restart(self):
        self.plan()
        with sim_time("2026-03-29T01:59:55"):
            first = self.request("report", kind="reader")["case"]
            self.assertEqual(first["due"]-first["created"], 10)
            self.assertEqual(self.tick(first["due"]-1)["changed"], 0)
        self.restart()
        with sim_time("2026-03-29T03:00:05"):
            self.assertEqual(self.tick(first["due"]), dict(open=1, waiting=1, escalated=1, changed=1))
            card = self.request("board")["cases"][0]
            self.assertEqual((card["target"], card["level"], card["due"]),
                             ("technik", 1, first["due"]+10))
            self.rejected(403, "ack", "frueh", card)
            self.assertEqual(self.tick(card["due"]-1)["changed"], 0)
        self.restart()
        with sim_time("2026-03-29T03:00:15"):
            self.assertEqual(self.tick(card["due"])["changed"], 1)
            lead = self.request("board")["cases"][0]
            self.assertEqual((lead["level"], lead["target"], lead["due"]), (2, "", None))
            self.rejected(403, "ack", "technik", lead)
            self.assertEqual(self.tick(card["due"]+20)["changed"], 0)
            accepted = self.request("ack", "admin", lead)["case"]
            self.assertEqual(accepted["state"], "accepted")
            self.assertEqual(self.tick(card["due"]+300), dict(open=1, waiting=0, escalated=0, changed=0))

    def test_missed_intervals_are_caught_up_once(self):
        self.plan()
        case = self.request("report", kind="passage")["case"]
        self.restart()
        self.assertEqual(self.tick(case["due"]+86400)["changed"], 1)
        self.restart()
        self.assertEqual(self.tick(case["due"]+86401)["changed"], 0)
        waiting = self.request("board")["cases"][0]
        self.assertEqual([e["event"] for e in waiting["events"]], ["report", "backup", "lead"])
        self.assertEqual(len(self.audit()), 4)

    def test_expired_handover_keeps_owner_until_ack(self):
        self.plan()
        case = self.request("report", kind="help")["case"]
        accepted = self.request("ack", "frueh", case)["case"]
        pending = self.request("handover", "frueh", accepted, to="spaet")["case"]
        self.tick(pending["due"])
        self.restart()
        backup = self.request("board")["cases"][0]
        self.assertEqual((backup["state"], backup["target"], backup["owner"]),
                         ("handover", "technik", "frueh"))
        self.rejected(403, "ack", "spaet", backup)
        self.assertEqual(self.request("ack", "technik", backup)["case"]["owner"], "technik")

    def test_clock_fall_back_and_stale_ack(self):
        self.plan()
        with sim_time("2026-10-25T02:59:55", fold=0):
            case = self.request("report", kind="equipment")["case"]
        with sim_time("2026-10-25T02:00:05", fold=1):
            self.rejected(409, "ack", "frueh", case)
            waiting = self.request("board")["cases"][0]
            self.assertEqual(waiting["target"], "technik")
            self.assertEqual(self.request("ack", "technik", waiting)["case"]["owner"], "technik")
            self.assertEqual(self.audit().count("Ferndienst · Ersatzkontakt"), 1)

    def test_changed_plan_applies_to_new_cases_only(self):
        plan = self.plan(request_id="plan-request-1")
        self.assertEqual(self.plan(request_id="plan-request-1"), plan)
        old = self.request("report", kind="reader")["case"]
        self.rejected(409, "roster", primary="spaet", backup="admin", revision=0, seconds=60)
        self.plan(revision=1, primary="spaet", backup="frueh", seconds=45)
        new = self.request("report", kind="help")["case"]
        self.assertEqual((new["target"],new["backup"],new["seconds"]), ("spaet","frueh",45))
        self.assertEqual(self.tick(old["due"])["changed"], 1)
        self.assertEqual(self.request("board")["cases"][0]["target"], "technik")

    def test_inactive_accounts_and_single_admin(self):
        self.plan()
        case = self.request("report", kind="contact")["case"]
        self.request("ack", "frueh", case)
        with self.db() as db:
            db.execute("UPDATE users SET enabled=0 WHERE login='frueh'")
        self.rejected(403, "board", "frueh")
        waiting = self.request("board")["cases"][0]
        self.assertEqual([e["event"] for e in waiting["events"]][-2:], ["lost", "backup"])
        self.assertEqual(waiting["owner"], "")
        self.assertEqual(waiting["target"], "technik")
        with self.db() as db:
            db.execute("UPDATE users SET enabled=0 WHERE login!='admin'")
        self.assertEqual(self.request("board")["cases"][0]["level"], 2)
        direct = self.request("report", kind="help")["case"]
        self.assertEqual(direct["level"], 2)
        single = self.request("report", site="Sued", kind="help")["case"]
        self.assertEqual((single["target"],single["backup"]), ("admin",""))
        self.assertEqual(self.tick(single["due"])["changed"], 1)
        self.assertEqual(self.request("board", site="Sued")["cases"][0]["level"], 2)

    def test_roles_and_sites(self):
        self.add_demo_for_role_check()
        for who in ("finanzen", "mitglied", "demo"):
            self.rejected(403, "board", who)
            self.rejected(403, "report", who, kind="help")
        self.rejected(403, "board", site="*")
        self.rejected(403, "board", "frueh", site="Sued")
        self.rejected(403, "board", "team2", site="Nord")
        self.rejected(403, "roster", "technik", primary="frueh", backup="admin", revision=0, seconds=60)
        self.rejected(400, "roster", primary="team2", backup="admin", revision=0, seconds=60)
        case = self.request("report", kind="help", request_id="same-at-two-sites")["case"]
        self.assertEqual(self.request("board", "team2")["cases"], [])
        self.assertEqual(self.request("board", "team2")["contacts"], {"admin":"admin", "team2":"service"})
        for who in ("admin","team2"):
            self.rejected(409, "ack", who, case, site="Sued")
        other = self.request("report", "team2", kind="help", request_id="same-at-two-sites")["case"]
        self.assertNotEqual(case["id"], other["id"])
        self.request("ack", "team2", other)
        with self.db() as db:
            self.assertEqual(remote315.summary(db,context("admin"))["waiting"], 1)
            self.assertEqual(remote315.summary(db,context("admin","Sued"))["waiting"], 0)
            with self.assertRaises(AppError):
                remote315.summary(db,dict(context("frueh"),role="admin"))
            with self.assertRaises(AppError):
                remote315.summary(db,dict(context("demo"),demo=False))
        self.assertEqual(self.tick(case["due"])["open"], 2)

    def test_duplicate_after_restart_returns_latest_state(self):
        rid = "write-remote-1"
        case = self.request("report", kind="help", request_id=rid)["case"]
        accepted = self.request("ack", "admin", case, request_id="write-remote-2")["case"]
        closed = self.request("close", "admin", accepted, outcome="resolved", request_id="write-remote-3")["case"]
        self.restart()
        prior = self.request("report", kind="help", request_id=rid)
        self.assertTrue(prior["repeat"])
        self.assertEqual(prior["case"], closed)
        self.assertTrue(self.request("ack", "admin", case, request_id="write-remote-2")["repeat"])
        self.assertTrue(self.request("close", "admin", accepted, outcome="resolved",
                                     request_id="write-remote-3")["repeat"])
        self.rejected(409, "report", kind="equipment", request_id=rid)
        self.rejected(409, "report", "technik", kind="help", request_id=rid)
        self.assertEqual(len(self.audit()), 3)

    def test_interrupted_transaction_does_not_leave_receipt(self):
        payload = dict(request_id="interrupted-request", kind="help")
        with self.assertRaises(RuntimeError), self.db() as db:
            remote315.handle(db, context("admin"), "remote.report", payload)
            raise RuntimeError("Probe vor Commit")
        self.restart()
        self.assertEqual(self.audit(), [])
        self.assertEqual(self.request("board")["cases"], [])
        self.assertFalse(self.request("report", **payload)["repeat"])
        self.assertTrue(self.request("report", **payload)["repeat"])
        self.assertEqual(len(self.audit()), 1)

    def test_simultaneous_submission_and_ack(self):
        def report(_):
            return self.request("report", kind="help", request_id="concurrent-case")
        def claim(who):
            try:
                return self.request("ack", who, case)["case"]["state"]
            except AppError as exc:
                return exc.status
        with ThreadPoolExecutor(4) as pool:
            result = list(pool.map(report, range(4)))
            case = result[0]["case"]
            self.assertEqual(sum(r["repeat"] for r in result), 3)
            self.assertEqual({r["case"]["id"] for r in result}, {case["id"]})
            self.assertCountEqual(pool.map(claim, ["admin","frueh"]), ["accepted", 409])
        self.assertEqual(len(self.audit()), 2)

    def test_invalid_requests_and_profiles(self):
        self.rejected(400, "board", now_ts=1)
        self.rejected(400, "report", kind="help", phone="unzulässig")
        self.rejected(400, "report", kind="unknown")
        self.rejected(400, "report", kind="help", request_id="kurz")
        for seconds in (9, 3601, 60.5, True):
            self.rejected(400, "roster", primary="frueh", backup="technik", seconds=seconds, revision=0)
        self.rejected(400, "roster", primary="frueh", backup="frueh", seconds=20, revision=0)
        self.rejected(400, "roster", primary="frueh", backup="admin", seconds=20, revision=False)
        self.assertEqual(self.audit(), [])
        with closing(connect(self.path)) as db, self.assertRaises(AppError):
            remote315.tick(db)
        demo = self.path.with_name("demo.sqlite3")
        setup(demo, demo=True)
        with closing(connect(demo)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            with self.assertRaises(AppError):
                remote315.tick(db)
            with self.assertRaises(AppError):
                remote315.handle(db, context("admin"), "remote.board", {})
