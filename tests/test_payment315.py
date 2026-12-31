"""Entkopplung von Zahlungen und Zutritt. Ausschließlich lokale Testdaten."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from pathlib import Path
import subprocess
import sys
import tempfile
from threading import Event
import unittest

from app.common import AppError, sim_time
from app.db import ROOT, connect
from app.errors import SessionExpired
from app.mollie_api import Order
from app.partner_manager import PartnerService
from app.providers_wire import signature

SITE = "Nord"
OTHER = "Sued"
CLOCK = "2026-12-29T12:15"

# Nur der selbst gestartete Testprozess bricht ab. Die lokale Gegenstelle hat
# bereits geantwortet, der Manager konnte die Zahlungskennung noch nicht speichern.
CUT = """
import os, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from app.common import sim_time
from app.partner_manager import PartnerService
with sim_time(sys.argv[3]):
    service = PartnerService(Path(sys.argv[2]), {"version":1,"mode":"local"})
    session = service.request("", "login", {"login":"finanzen"})["session"]
    client = service.backend.pay["Nord"]
    create = client.create
    def submit(*args, **kwargs):
        create(*args, **kwargs)
        os._exit(47)
    client.create = submit
    service.request(session, "finance.pay", dict(_site="Nord", invoice_id=int(sys.argv[4]),
                    method="card", amount=990, request_id="zahlung-315"))
"""


class PaymentInterleave(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)/"manager.sqlite3"
        self.clock = sim_time(CLOCK)
        self.clock.__enter__()
        self.addCleanup(self.clock.__exit__, None, None, None)
        self.start()
        self.addCleanup(lambda: self.manager.backend.close())
        invoices = self.call("state")["finance"]["invoices"]
        self.invoice = next(i["id"] for i in invoices if i["contract_id"] == 7)
        self.order = Order("card", signature([self.manager.studio, SITE, "zahlung-315"]), self.invoice, 990)

    def start(self):
        self.manager = PartnerService(self.path, {"version":1,"mode":"local"})
        self.client = self.manager.backend.pay[SITE]
        self.finance = self.login("finanzen")
        self.staff = self.login("team2")

    def login(self, name):
        return self.manager.request("", "login", {"login":name})["session"]

    def call(self, operation, **params):
        return self.manager.request(self.finance, operation, dict(_site=SITE, **params))

    def pay(self, request_id="zahlung-315"):
        return self.call("finance.pay", invoice_id=self.invoice, method="card",
                         amount=990, request_id=request_id)

    def check_visit(self):
        def team2(op, **params):
            return self.manager.request(self.staff, op, dict(_site=OTHER, **params))
        code = team2("access.issue", contract_id=11)["token"]
        self.assertEqual(team2("access.scan", token=code)["decision"], "granted")
        self.assertEqual(team2("access.scan", token=code)["decision"], "denied")

    def journal(self):
        with closing(connect(self.path)) as db:
            rows = db.execute("SELECT id,status FROM fin_attempts WHERE invoice_id=?", (self.invoice,)).fetchall()
            self.assertEqual(len(rows), 1)
            aid, status = rows[0]
            pid = self.manager._identity(db, aid)
            values = [r[0] for r in db.execute(
                "SELECT amount FROM fin_ledger WHERE attempt_id=? ORDER BY id", (aid,))]
        return aid, pid, status, values

    @contextmanager
    def hold(self, obj, key, work):
        """Erste Antwort gezielt anhalten. Nur eine erfolgreiche Freigabe beendet das Warten."""
        ready, release = Event(), Event()
        raw = getattr(obj, key)
        calls = []

        def intercept(*args, **kwargs):
            calls.append(1)
            first = len(calls) == 1
            reply = raw(*args, **kwargs)
            if first:
                ready.set()
                if not release.wait(12):
                    raise AssertionError("Andere Fachoperation wartet auf den Partner")
            return reply

        def run():
            with sim_time(CLOCK):
                return work()

        with ThreadPoolExecutor(max_workers=1) as pool:
            setattr(obj, key, intercept)
            task = pool.submit(run)
            try:
                self.assertTrue(ready.wait(8), "Testantwort fehlt")
                # Eine zweite Verbindung kann zeitgleich eine Schreibtransaktion starten.
                with closing(connect(self.path)) as check:
                    check.execute("PRAGMA busy_timeout=1000")
                    check.execute("BEGIN IMMEDIATE")
                    check.rollback()
                yield task, calls
                self.assertFalse(task.done(), "Testantwort wurde vorzeitig freigegeben")
            finally:
                release.set()
                setattr(obj, key, raw)

    def test_submit_does_not_block_scan_and_only_first_caller_sends(self):
        with self.hold(self.client, "create", self.pay) as (task, calls):
            repeated = self.pay()
            self.assertEqual(repeated["status"], "pending")
            with self.assertRaises(AppError) as error:
                self.pay("anderer-auftrag")
            self.assertEqual(error.exception.code, "PAYMENT_BUSY")
            self.check_visit()
        self.assertEqual(task.result(), repeated)
        self.assertEqual(len(calls), 1)
        self.assertEqual(self.journal()[2:], ("pending", []))

    def test_interrupted_after_send_restart_keeps_one_attempt(self):
        self.manager.backend.close()
        child = subprocess.run([sys.executable, "-B", "-X", "utf8", "-c", CUT,
                                str(ROOT), str(self.path), CLOCK, str(self.invoice)],
                               cwd=self.path.parent, capture_output=True, timeout=30)
        self.assertEqual(child.returncode, 47, child.stderr)
        self.start()
        aid, pid, status, ledger = self.journal()
        self.assertEqual((pid, status, ledger), (None, "pending", []))
        self.client.create = lambda *a, **k: self.fail("zweiter Zahlungsauftrag")
        self.assertEqual(self.pay()["attempt_id"], aid)
        with self.assertRaises(AppError):
            self.pay("wiederholung")
        # Der lokale Testpartner kann dieselbe Kennung wieder aus der Referenz bestimmen.
        self.manager.backend.simulate_result(SITE, self.order, "paid")
        self.assertEqual(self.call("finance.refresh", attempt_id=aid)["status"], "paid")
        aid2, pid, status, ledger = self.journal()
        self.assertEqual((aid2, status, ledger), (aid, "paid", [-990]))
        self.assertEqual(self.manager.receive(SITE, pid), 200)
        self.assertEqual(self.journal()[3], [-990])

    def test_outdated_status_cannot_undo_payment(self):
        aid = self.pay()["attempt_id"]
        with self.hold(self.client, "reconcile", lambda: self.call("finance.refresh", attempt_id=aid)) as (task, _):
            self.check_visit()
            self.assertEqual(self.call("finance.probe", attempt_id=aid, result="paid")["status"], "paid")
        self.assertEqual(task.result()["status"], "paid")
        self.assertEqual(self.journal()[2:], ("paid", [-990]))

    def test_webhook_overlap_and_delayed_correction_after_reversal(self):
        aid = self.pay()["attempt_id"]
        pid = self.journal()[1]
        self.manager.backend.simulate_result(SITE, self.order, "paid")
        notify = lambda: self.manager.receive(SITE, pid)
        with self.hold(self.client, "reconcile", notify) as (task, _):
            self.check_visit()
            self.assertEqual(notify(), 200)
            self.assertEqual(self.manager.receive(OTHER, pid), 404)
        self.assertEqual(task.result(), 200)
        self.assertEqual(self.journal()[3], [-990])
        self.call("finance.probe", attempt_id=aid, result="returned", amount=301)
        with self.hold(self.client, "reconcile", notify) as (task, _):
            self.call("finance.probe", attempt_id=aid, result="reversed")
        self.assertEqual(task.result(), 200)
        self.assertEqual(notify(), 200)
        self.assertEqual(self.journal()[2:], ("paid", [-990, 301, -301]))

    def test_logout_between_submission_and_acknowledgement(self):
        with self.hold(self.client, "create", self.pay) as (task, _):
            self.call("logout")
        with self.assertRaises(SessionExpired):
            task.result()
        aid, pid, status, ledger = self.journal()
        self.assertTrue(pid)
        self.assertEqual((status, ledger), ("pending", []))
        self.manager.backend.simulate_result(SITE, self.order, "paid")
        self.assertEqual(self.manager.receive(SITE, pid), 200)
        self.assertEqual(self.journal(), (aid, pid, "paid", [-990]))

    def test_access_revoked_during_manual_refresh_blocks_booking(self):
        aid = self.pay()["attempt_id"]
        self.manager.backend.simulate_result(SITE, self.order, "paid")
        with self.hold(self.client, "reconcile", lambda: self.call("finance.refresh", attempt_id=aid)) as (task, _):
            with closing(connect(self.path)) as db:
                db.execute("UPDATE users SET enabled=0,version=version+1 WHERE login='finanzen'")
        with self.assertRaises(SessionExpired):
            task.result()
        self.assertEqual(self.journal()[2:], ("pending", []))
        self.assertEqual(self.manager.receive(SITE, self.journal()[1]), 200)
        self.assertEqual(self.journal()[3], [-990])

    def test_mandate_rechecks_account_and_allows_visit(self):
        fetch = lambda: self.call("finance.mandateCheck", scenario="valid")
        with self.hold(self.manager.backend.local, "_http", fetch) as (task, _):
            self.check_visit()
            self.call("logout")
        with self.assertRaises(SessionExpired):
            task.result()

    def test_probe_releases_lock_before_simulated_reply(self):
        aid = self.pay()["attempt_id"]
        simulate = lambda: self.call("finance.probe", attempt_id=aid, result="paid")
        with self.hold(self.manager.backend, "simulate_result", simulate) as (task, _):
            self.check_visit()
            self.assertEqual(self.journal()[2:], ("pending", []))
        self.assertEqual(task.result()["status"], "paid")
        self.assertEqual(self.journal()[3], [-990])
