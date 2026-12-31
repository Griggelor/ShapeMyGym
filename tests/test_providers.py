"""Vertragsproben mit echtem Unterprozess, Loopback-Transport und Wegwerfdaten."""
import http.client
import json
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from app import access, db, finance, providers
from app.common import AppError, one, sim_time


class TestProviders(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"spiel-1.sqlite3"
        db.setup(self.path, simulator=True)
        self.conn = db.connect(self.path)
        self.addCleanup(self.conn.close)
        self.ctx = dict(site="Nord", role="admin", member_id=None, user="admin", demo=True)
        self.invoice = one(self.conn, "SELECT id FROM fin_invoices WHERE contract_id=7")["id"]
        self.trace = []
        self.new_process()

    def new_process(self):
        self.backend = providers.Backend()
        self.addCleanup(self.backend.close)

    @contextmanager
    def scope(self, **config):
        with providers.use(self.backend, "Nord", lambda k, d: self.trace.append((k, d)), config):
            self.conn.execute("BEGIN IMMEDIATE")
            with self.conn:
                yield

    def money(self, op, **data):
        return finance.handle(self.conn, self.ctx, op, data)

    def visit(self, op, **data):
        return access.handle(self.conn, self.ctx, op, data)

    def prepare(self, cid):
        self.visit("link", contract_id=cid, code="TEST-EP" if cid == 5 else "123456789")
        self.visit("checkin", contract_id=cid)
        return self.visit("issue", contract_id=cid)["token"]

    def test_child_requires_private_key_and_exits(self):
        self.assertNotEqual(self.backend.pid, os.getpid())
        self.assertTrue(self.backend.alive)
        conn = http.client.HTTPConnection("127.0.0.1", self.backend.port, timeout=3)
        self.addCleanup(conn.close)
        conn.request("POST", "/v1/exchange", b"{}", {"Content-Type": "application/json"})
        response = conn.getresponse()
        self.assertEqual((response.status, response.read()), (403, b""))
        self.backend.close()
        self.assertFalse(self.backend.alive)
        self.assertRaises(OSError, self.backend.exchange, {})

    def test_http_idempotency_scope_conflicts_and_no_secrets(self):
        req = dict(v=1, site="Nord", op="link", provider="wellpass", id="a"*64, data={"member": 6})
        first = self.backend.exchange(req)
        self.assertFalse(first["duplicate"])
        self.assertEqual(self.backend.exchange(req), dict(first, duplicate=True))
        self.assertFalse(self.backend.exchange(dict(req, site="Sued"))["duplicate"])
        with self.assertRaises(ValueError):
            self.backend.exchange(dict(req, data={"member": 67}))
        with self.assertRaises(ValueError):
            self.backend.exchange(dict(req, id="c"*64, data={"member": 6, "name": "Privat"}))
        with self.scope():
            token = self.prepare(6)
            self.visit("link", contract_id=6, code="123456789")
            self.assertTrue(self.trace[-1][1]["duplicate"])
            self.visit("scan", token=token, clock="12:00")
        raw = json.dumps(self.trace)
        for value in (token, "123456789", self.backend._key, "TEST-EP", "Nord", "Nora Hansen"):
            self.assertNotIn(value, raw)
        for kind, data in self.trace:
            self.assertEqual(kind, "provider")
            self.assertEqual(set(data), {"op", "provider", "status", "ms", "duplicate", "ref"})

    def test_partner_network_separation_and_manual_review(self):
        with self.scope(epassi="denied", wellpass="lost"):
            denial = self.visit("scan", token=self.prepare(5), clock="12:00")
            issue = self.visit("scan", token=self.prepare(6), clock="12:00")
            self.assertEqual((denial["decision"], issue["decision"], issue["pending"]), ("denied", "unclear", 1))
            self.assertEqual([(d["provider"], d["status"]) for _, d in self.trace if d["op"] == "admission"],
                             [("epassi", "denied"), ("wellpass", "lost")])
            self.visit("resolve", id=issue["id"], resolution="failed")
        with self.scope():
            grant = self.visit("scan", token=self.prepare(6), clock="12:00")
            self.assertEqual(grant["decision"], "granted")

    def test_partner_malformed_late_and_false_receipts_never_open(self):
        for fault in ("malformed", "late", "wrong_net", "wrong_site", "wrong_account", "interrupted"):
            with self.subTest(fault=fault), self.scope(epassi=fault):
                scan = self.visit("scan", token=self.prepare(5), clock="12:00")
                self.assertEqual(scan["door"], "none")
                self.assertNotEqual(scan["decision"], "granted")
                if scan["pending"]:
                    self.visit("resolve", id=scan["id"], resolution="failed")

    def test_payment_reconciliation_after_unknown_and_restart(self):
        req = dict(invoice_id=self.invoice, method="paypal", request_id="my-test-key")
        with self.scope(payment="unknown"):
            result = self.money("pay", **req)
            self.assertEqual(result["status"], "unknown")
            self.assertEqual(self.money("pay", **req), result)
            self.assertRaises(AppError, self.money, "pay", invoice_id=self.invoice, method="card")
            self.assertFalse(finance.is_paid(self.conn, 7))
        self.backend.close()
        self.new_process()
        key = result["attempt_id"]
        with self.scope(payment="failed"):
            self.assertEqual(self.money("finish", attempt_id=key, result="paid")["status"], "paid")
            self.assertTrue(finance.is_paid(self.conn, 7))
            self.money("refund", attempt_id=key)
            self.money("refund", attempt_id=key)
            self.assertFalse(finance.is_paid(self.conn, 7))
        self.assertEqual([d["status"] for _, d in self.trace], ["pending", "unknown", "paid", "refunded"])
        self.assertNotIn("my-test-key", json.dumps(self.trace))

    def test_payment_pending_failed_and_retry(self):
        with self.scope(payment="pending"):
            self.assertRaises(AppError, self.money, "pay", invoice_id=self.invoice, method="card", fee=9999)
            self.assertEqual(self.trace, [])
            result = self.money("pay", invoice_id=self.invoice, method="card")
            self.assertEqual(result["status"], "pending")
            self.money("finish", attempt_id=result["attempt_id"], result="failed")
        with self.scope(payment="failed"):
            self.assertEqual(self.money("pay", invoice_id=self.invoice, method="card")["status"], "failed")
            self.assertFalse(finance.is_paid(self.conn, 7))
        with self.scope(payment="paid"):
            self.assertEqual(self.money("pay", invoice_id=self.invoice, method="card")["status"], "paid")
            self.assertTrue(finance.is_paid(self.conn, 7))

    def test_sepa_debit_chargeback_then_reminder(self):
        with self.scope(payment="failed"):
            self.money("rules", lead=0, first_day=1, second_day=7, final_day=14)
            self.money("mandate", contract_id=2)
            iid = one(self.conn, "SELECT id FROM fin_invoices WHERE contract_id=2")["id"]
            self.money("sepa_notice", invoice_id=iid)
            self.assertEqual(self.money("run")["debits"], 1)
            aid = one(self.conn, "SELECT id FROM fin_attempts WHERE invoice_id=? AND status='paid'", (iid,))["id"]
            self.money("return", attempt_id=aid)
            self.money("return", attempt_id=aid)
            self.assertEqual(self.money("run")["drafts"], 1)
            self.assertFalse(finance.is_paid(self.conn, 2))
            self.assertEqual([d["op"] for _, d in self.trace], ["start", "finish", "return"])
            self.assertTrue(all(d["provider"] == "sepa" for _, d in self.trace))
            self.assertEqual(one(self.conn, "SELECT SUM(amount) AS saldo FROM fin_ledger WHERE invoice_id=?", (iid,))["saldo"], 4490)

    def test_network_failure_blocks_door_and_payment(self):
        with self.scope():
            ticket = self.prepare(6)
            self.backend.close()
            scan = self.visit("scan", token=ticket, clock="12:00")
            self.assertEqual((scan["decision"], scan["door"], scan["pending"]), ("unclear", "none", 1))
            self.assertRaises(AppError, self.visit, "checkin", contract_id=6)
            result = self.money("pay", invoice_id=self.invoice, method="card")
            self.assertEqual(result["status"], "unknown")
            self.assertFalse(finance.is_paid(self.conn, 7))
            self.assertRaises(AppError, self.money, "pay", invoice_id=self.invoice, method="card")
            paid = one(self.conn, "SELECT id FROM fin_attempts WHERE status='paid' AND invoice_id=1")["id"]
            self.assertRaises(AppError, self.money, "refund", attempt_id=paid)
            self.assertTrue(finance.is_paid(self.conn, 1))
            self.assertTrue(all(d["status"] == "offline" for _, d in self.trace[-4:]))

    def test_wrong_amount_fails_closed(self):
        delegate = self.backend.exchange
        def corrupt(req):
            response = delegate(req)
            if req["op"] == "finish":
                response["result"]["amount"] += 1
            return response
        self.backend.exchange = corrupt
        with self.scope():
            result = self.money("pay", invoice_id=self.invoice, method="card")
            self.assertEqual(result["status"], "unknown")
            self.assertFalse(finance.is_paid(self.conn, 7))
            self.assertEqual(self.trace[-1][1]["status"], "mismatch")
            self.backend.exchange = delegate
            self.assertEqual(self.money("finish", attempt_id=result["attempt_id"], result="paid")["status"], "paid")
            self.assertTrue(finance.is_paid(self.conn, 7))

    def test_month_reports_and_existing_demo_are_distinct(self):
        with self.scope(), sim_time("2031-02-20T12:15", 100000):
            self.visit("scan", token=self.prepare(5), clock="12:00")
            self.visit("scan", token=self.prepare(6), clock="12:00")
            self.assertRaises(AppError, providers.settle_month, self.conn, dict(self.ctx, role="tech"), "2031-02")
            self.assertRaises(AppError, providers.settle_month, self.conn, dict(self.ctx, demo=False), "2031-02")
            result = providers.settle_month(self.conn, self.ctx, "2031-02", discrepancy=True)
            self.assertEqual(result, dict(new=2, duplicates=0, visits=2, differences=2))
            other = providers.settle_month(self.conn, self.ctx, "2031-02")
            self.assertEqual((other["new"], other["duplicates"]), (0, 2))
            demo = providers.settle_month(self.conn, self.ctx, "2026-10")
            self.assertEqual((demo["new"], demo["duplicates"]), (1, 1))
            self.assertEqual(one(self.conn, "SELECT COUNT(*) AS n FROM access_reports WHERE status='open' AND site='Nord'")["n"], 3)
            self.assertEqual(one(self.conn, "SELECT COUNT(*) AS n FROM access_reports WHERE site='Sued'")["n"], 1)

    def test_monthly_review_before_and_after_settlement(self):
        def statement(period):
            return next(r for r in access.view(self.conn,self.ctx)["reports"]
                        if r["partner"]=="wellpass" and r["period"]==period)

        def original(period):
            return one(self.conn,"""SELECT * FROM access_reports WHERE site='Nord'
                        AND partner='wellpass' AND period=?""",(period,))

        for n,(when,resolution) in enumerate((("before","used"),("after","used"),("after","failed")),1):
            period = f"2031-0{n}"
            with self.scope(),sim_time(period+"-20T14:00",elapsed=n*1000):
                scan = self.visit("scan",token=self.prepare(6),clock="12:00",scenario="no_contact")
                self.assertEqual(scan["pending"],1)
                if when=="before":
                    self.visit("resolve",id=scan["id"],resolution=resolution)
            with self.scope(),sim_time(f"2031-0{n+1}-01T00:01"):
                result = providers.settle_month(self.conn,self.ctx,period)
                report = original(period)
                self.assertEqual(result.get("pending",0),int(when=="after"))
                self.assertEqual(statement(period)["preliminary"],when=="after")
                self.assertEqual((report["visits"],statement(period)["pendingVisits"]),
                                 (int(when=="before"),int(when=="after")))
                self.assertEqual(statement(period)["amendments"],[])
                if when=="after":
                    self.visit("resolve",id=scan["id"],resolution=resolution)
            self.conn.close()
            db.setup(self.path,simulator=True)
            self.conn = db.connect(self.path)
            self.addCleanup(self.conn.close)
            with self.scope(),sim_time(f"2031-0{n+1}-01T00:02"):
                for _ in range(2):
                    again = providers.settle_month(self.conn,self.ctx,period)
                    self.assertEqual((again["new"],again["duplicates"]),(0,2))
                summary = statement(period)
                self.assertEqual(summary["pendingVisits"],0)
                self.assertFalse(summary["preliminary"])
                if when=="after" and resolution=="used":
                    amendment, = summary["amendments"]
                    self.assertEqual((amendment["event"],amendment["reviewed"]),(scan["id"],""))
                    details = dict(id=report["id"],event=scan["id"],reason="Manuell abgeglichen")
                    for forbidden in (dict(self.ctx,site="Sued"),dict(self.ctx,role="service")):
                        with self.assertRaises(AppError):
                            access.handle(self.conn,forbidden,"settle",details)
                    self.visit("settle",**details)
                    with self.assertRaises(AppError):
                        self.visit("settle",**details)
                    self.assertTrue(statement(period)["amendments"][0]["reviewed"])
                else:
                    self.assertEqual(summary["amendments"],[])
                self.assertEqual(original(period),report)

    def test_context_isolated_and_scope_checked(self):
        def step(site):
            with providers.use(self.backend, site, config={"payment": "unknown" if site == "Nord" else "failed"}):
                providers.verify(dict(site=site, member_id=5, kind="epassi"), "link")
                return providers.automatic_payment("card")
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(list(pool.map(step, ["Nord", "Sued"])), ["unknown", "failed"])
        with self.scope(payment="pending"):
            self.assertRaises(AppError, providers.verify, dict(site="Sued", member_id=15, kind="epassi"), "link")
            with providers.use(None, "Sued"):
                self.assertEqual(providers.automatic_payment("card"), "paid")
            self.assertEqual(providers.automatic_payment("card"), "pending")
        self.assertFalse(providers.active())

    def test_return_plan_follows_seed_and_stays_pending_on_failure(self):
        def plan():
            return [providers.return_delay("Nord", 42, i, 50, False) for i in range(1, 11)]
        expected = [1, 0, 1, 3, 1, 2, 0, 0, 3, 0]
        self.assertEqual(plan(), expected)
        with self.scope():
            self.assertEqual(plan(), expected)
            self.assertEqual(plan(), expected)
            self.assertTrue(all(d["duplicate"] and d["op"] == "return_plan" for _, d in self.trace[-10:]))
            self.assertEqual(providers.return_delay("Nord", 42, 11, 0, True), 1)
            self.assertEqual(providers.return_delay("Nord", 42, 12, 0, False), 0)
            self.assertIn(providers.return_delay("Nord", 42, 13, 100, False), (1, 2, 3))
            self.backend.close()
            with self.assertRaises(AppError) as fault:
                providers.return_delay("Nord", 42, 14, 50, False)
            self.assertEqual(fault.exception.code, "PROVIDER_UNAVAILABLE")
        self.new_process()
        with self.scope():
            self.assertEqual(plan(), expected)

    def test_consumed_partner_proof_also_rejected_by_remote_journal(self):
        with self.scope():
            token = self.prepare(5)
            self.assertEqual(self.visit("scan", token=token, clock="12:00")["decision"], "granted")
            # Eine inkonsistente lokale Kopie darf keinen zweiten Besuch erzeugen.
            self.conn.execute("UPDATE access_proofs SET used=0 WHERE contract_id=5")
            self.conn.execute("UPDATE access_events SET instant=instant-60 WHERE contract_id=5")
            token = self.visit("issue", contract_id=5)["token"]
            result = self.visit("scan", token=token, clock="12:00")
            self.assertEqual((result["door"], result["pending"]), ("none", 1))
            self.assertEqual(self.trace[-1][1]["status"], "stale")
