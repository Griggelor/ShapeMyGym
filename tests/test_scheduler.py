"""Zeitsteuerung im laufenden Studio ohne Browser, Netz und echte Buchungen."""
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

from app import db, finance, scheduler
from app.common import today, SITES


class SchedulerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "Test mit Umlauten äöü #1" / "studio.sqlite3"
        db.setup(self.path)
        self.conn = db.connect(self.path)
        self.addCleanup(self.conn.close)
        self.first, self.second = SITES
        self.ctx = dict(user="finanzen", role="finance", member_id=None, site=self.first)

    def enable(self, site):
        self.conn.execute("UPDATE fin_rules SET automatic=1 WHERE site=?", (site,))

    def daily_count(self, site):
        return self.conn.execute("SELECT COUNT(*) FROM audit WHERE action='finance.daily' AND site=?",
                                 (site,)).fetchone()[0]

    def test_immediate_and_restarts(self):
        self.assertEqual(scheduler.INTERVAL, 60)
        self.enable(self.first)
        with scheduler.scheduler(self.path):
            self.assertEqual(self.daily_count(self.first), 1)
            self.assertEqual(self.daily_count(self.second), 0)
            self.assertEqual(finance.rules(self.conn, self.first)["last_run"], today())
            self.assertEqual(finance.rules(self.conn, self.second)["last_run"], "")
            self.assertEqual(self.conn.execute("SELECT actor FROM audit WHERE action='finance.daily'")
                             .fetchone()[0], "Tageslauf")
            self.assertEqual(finance.daily(self.conn, self.ctx), {})
        with scheduler.scheduler(self.path):
            self.assertEqual(self.daily_count(self.first), 1)
        self.conn.execute("UPDATE fin_rules SET last_run='2000-01-01' WHERE site=?", (self.first,))
        with scheduler.scheduler(self.path):
            self.assertEqual(self.daily_count(self.first), 2)
        self.assertEqual(self.conn.execute("SELECT count(*) FROM fin_mail WHERE status='entwurf'")
                         .fetchone()[0], 1)

    def test_offline_recurring_charge_is_booked_exactly_once(self):
        self.enable(self.first)
        self.conn.execute("UPDATE fin_rules SET lead=0 WHERE site=?", (self.first,))
        self.conn.execute("UPDATE contracts SET start=date(?, '-40 days') WHERE id=1", (today(),))
        finance.handle(self.conn, self.ctx, "mandate", {"contract_id": 1})
        for _ in range(2):
            with scheduler.scheduler(self.path):
                rows = self.conn.execute("""SELECT f.amount, f.paid, a.method, a.status
                     FROM fin_invoices f JOIN fin_attempts a ON a.invoice_id=f.id
                     WHERE f.contract_id=1 AND f.initial=0""").fetchall()
                self.assertEqual([tuple(r) for r in rows], [(3490, 3490, "sepa", "paid")])
                self.assertEqual(self.daily_count(self.first), 1)

    def test_manual_run_still_possible(self):
        self.enable(self.first)
        with scheduler.scheduler(self.path):
            result = finance.handle(self.conn, self.ctx, "run", {})
            self.assertEqual(sum(result.values()), 0)
            self.assertEqual(self.daily_count(self.first), 1)
        self.assertEqual(self.conn.execute("SELECT count(*) FROM audit WHERE action='finance.run'")
                         .fetchone()[0], 1)
        second = dict(self.ctx, site=self.second)
        self.assertEqual(finance.handle(self.conn, second, "run", {})["drafts"], 1)
        self.enable(self.second)
        with scheduler.scheduler(self.path):
            self.assertEqual(self.daily_count(self.second), 0)

    def test_failure_rolls_back_one_site_and_retries_only_that_site(self):
        for site in SITES:
            self.enable(site)
        self.conn.execute("""CREATE TRIGGER block_site BEFORE INSERT ON audit
             WHEN NEW.site='Nord' AND NEW.action='finance.daily'
             BEGIN SELECT RAISE(ABORT, 'Testfehler'); END""")
        with self.assertLogs("app.scheduler", level="ERROR") as messages:
            with scheduler.scheduler(self.path):
                self.assertEqual(finance.rules(self.conn, self.first)["last_run"], "")
                self.assertEqual(finance.view(self.conn, self.ctx)["summary"]["drafts"], 0)
                self.assertEqual(self.daily_count(self.second), 1)
        self.assertIn(self.first, messages.output[0])
        self.assertNotIn("Testfehler", messages.output[0])
        self.conn.execute("DROP TRIGGER block_site")
        with scheduler.scheduler(self.path):
            self.assertEqual(self.daily_count(self.first), 1)
            self.assertEqual(self.daily_count(self.second), 1)
            self.assertEqual(finance.view(self.conn, self.ctx)["summary"]["drafts"], 1)

    def test_tick_during_runtime_and_clean_shutdown_even_on_error(self):
        original = scheduler.INTERVAL
        scheduler.INTERVAL = 0.02
        try:
            with self.assertRaisesRegex(RuntimeError, "Testende"):
                with scheduler.scheduler(self.path):
                    self.assertEqual(self.daily_count(self.first), 0)
                    self.enable(self.first)
                    deadline = time.monotonic() + 5
                    while not self.daily_count(self.first) and time.monotonic() < deadline:
                        time.sleep(0.01)
                    self.assertEqual(self.daily_count(self.first), 1)
                    raise RuntimeError("Testende")
            self.assertFalse(any(t.name == "ShapeMyGym-Tageslauf" for t in threading.enumerate()))
        finally:
            scheduler.INTERVAL = original

    def test_concurrent_browser_and_automatic_check(self):
        self.enable(self.first)
        barrier = threading.Barrier(4, timeout=10)
        def run(n):
            barrier.wait()
            if n % 2:
                with closing(db.connect(self.path)) as conn, conn:
                    conn.execute("BEGIN IMMEDIATE")
                    finance.daily(conn, self.ctx)
            else:
                scheduler._check(self.path, threading.Event())
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(run, range(4)))
        self.assertEqual(self.daily_count(self.first), 1)
        self.assertEqual(finance.view(self.conn, self.ctx)["summary"]["drafts"], 1)

    def test_empty_database_stays_empty_without_rules(self):
        path = self.path.with_name("arbeitsbereich.sqlite3")
        db.setup(path, demo=False)
        with scheduler.scheduler(path), closing(db.connect(path)) as conn:
            for table in ("fin_rules", "fin_invoices", "audit"):
                self.assertEqual(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
