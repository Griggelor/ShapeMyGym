"""Verbundvertrag 1. Der Simulator besitzt das Testnetz, die Verwaltung nur den HTTP-Adapter."""
from contextlib import contextmanager
import http.client
import json
import os
from pathlib import Path
import tempfile
import unittest

from app import db, finance, providers, providers_wire as wire
from app.common import AppError, one
from tests.ersatz import substitute


class RecordingSocket:
    def __init__(self, respond):
        self.respond = respond
        self.actions = []

    def shutdown(self, side):
        self.actions.append(("shutdown", side))

    def settimeout(self, value):
        self.actions.append(("timeout", value))

    def recv(self, size):
        self.actions.append(("recv", size))
        return self.respond(size)


class LoopbackResponse(unittest.TestCase):
    def test_write_side_closes_before_discard_and_total_is_bounded(self):
        import socket
        from app import loopback_http
        conn = RecordingSocket(bytes)
        with substitute(loopback_http, "monotonic", lambda: 0):
            loopback_http._finish_rejection(conn)
        self.assertEqual(conn.actions[0], ("shutdown", socket.SHUT_WR))
        self.assertEqual(sum(name=="shutdown" for name, _ in conn.actions), 1)
        self.assertEqual(sum(n for name, n in conn.actions if name == "recv"), 16384)

    def test_tls_rejection_flushes_before_discard_and_keeps_transport_intact(self):
        from app import loopback_http, team316
        from types import SimpleNamespace
        conn = RecordingSocket(bytes)
        output = SimpleNamespace(write=lambda b:conn.actions.append(("reply", json.loads(b))),
                                 flush=lambda:conn.actions.append(("flush", None)))
        handler = SimpleNamespace(connection=conn, wfile=output, send_response=lambda code:None,
                                  send_header=lambda k,v:None, end_headers=lambda:None, close_connection=False)
        with substitute(loopback_http, "monotonic", lambda:0):
            team316.Transport.reply(handler, 403, {"status":"abgelehnt"})
        self.assertEqual(conn.actions[:2], [("reply", {"status":"abgelehnt"}), ("flush", None)])
        self.assertTrue(handler.close_connection)
        self.assertNotIn("shutdown", [name for name, _ in conn.actions])
        self.assertEqual(sum(n for name,n in conn.actions if name == "recv"), 16384)
        conn.actions.clear()
        team316.Transport.reply(handler, 200, {"ok":True})
        self.assertEqual(conn.actions, [("reply", {"ok":True})])

    def test_discard_uses_one_deadline_for_all_reads(self):
        from app import loopback_http
        conn = RecordingSocket(lambda size: b"x")
        clock = iter([0, .04, .11])
        with substitute(loopback_http, "monotonic", lambda: next(clock)):
            loopback_http._finish_rejection(conn)
        self.assertEqual([name for name, _ in conn.actions], ["shutdown", "timeout", "recv"])
        self.assertAlmostEqual(conn.actions[1][1], .06)


class AttachProvider(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "Test mit Leerzeichen ä" / "spiel-1.partner.sqlite3"

    def adapter(self):
        adapter = providers.LinkedBackend()
        self.addCleanup(adapter.close)
        return adapter

    def host(self, adapter):
        host = providers.PartnerHost(self.path, adapter.callback_port)
        self.addCleanup(host.close)
        return host

    def linked(self):
        adapter = self.adapter()
        host = self.host(adapter)
        adapter.attach(host.port, host.key)
        return adapter, host

    def test_strict_ports_key_and_unbound_adapter(self):
        a = self.adapter()
        self.assertFalse(a.alive)
        self.assertRaises(OSError, a.exchange, {})
        self.assertRaises(OSError, a.snapshot)
        self.assertEqual(a._hooks.server_address, (wire.ADDRESS, a.callback_port))
        for port in (0, -1, 65536, 1.5, True, "1234", None):
            self.assertRaises(ValueError, providers.PartnerHost, self.path, port)
            self.assertRaises(ValueError, a.attach, port, "1" * 64)
        self.assertFalse(self.path.exists())
        for key in ("", "A" * 64, "f" * 63, 1, ["a"]):
            self.assertRaises(ValueError, a.attach, 1234, key)
        self.assertRaises(ValueError, a.attach, a.callback_port, "1" * 64)

    def test_ready_is_authenticated_and_empty(self):
        a = self.adapter()
        host = self.host(a)
        self.assertNotEqual(host.pid, os.getpid())
        self.assertTrue(host.alive)
        def probe(headers, body=b"{}"):
            conn = http.client.HTTPConnection(wire.ADDRESS, host.port, timeout=3)
            try:
                conn.request("POST", "/v1/ready", body, {"Content-Type": "application/json", **headers})
                result = conn.getresponse()
                return result.status, result.read()
            finally:
                conn.close()
        token = {"X-Test-Key": host.key}
        for overrides in ({}, {"X-Test-Key": "x"}, dict(token, Origin="http://127.0.0.1")):
            self.assertEqual(probe(overrides), (403, b""))
        self.assertEqual(probe(token, b'{"name":"Test"}'), (400, b""))
        code, result = probe(token)
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(result), {"v": 1, "callback": a.callback_port})

    def test_different_callback_or_key_rejected_before_binding(self):
        first, second = self.adapter(), self.adapter()
        host = self.host(first)
        self.assertRaises(ValueError, second.attach, host.port, host.key)
        self.assertRaises(ValueError, first.attach, host.port, "0" * 64)
        self.assertFalse(first.alive or second.alive)
        self.assertRaises(OSError, first.snapshot)
        first.attach(host.port, host.key)
        self.assertTrue(first.alive)
        self.assertRaises(ValueError, first.attach, host.port, host.key)
        self.assertNotIn(host.key.encode(), first.snapshot())

    def test_probe_rejects_bad_contract_and_unexpected_fields(self):
        a, host = self.linked()
        control = a._control
        try:
            expected = dict(v=1, callback=a.callback_port)
            for result in (dict(expected, v=2), dict(expected, v=True), dict(expected, name="Test"), {}):
                a._control = lambda *args: result
                self.assertFalse(a.alive)
        finally:
            a._control = control
        self.assertTrue(a.alive and host.alive)

    def test_independent_lifetimes_and_no_local_fallback(self):
        a, host = self.linked()
        a.close()
        self.assertTrue(host.alive)
        self.assertFalse(a.alive)
        self.assertRaises(ValueError, a.attach, host.port, host.key)
        host.close()
        self.assertFalse(host.alive)
        b, current = self.linked()
        self.assertNotEqual(current.key, host.key)
        current.close()
        self.assertFalse(b.alive)
        with providers.use(b, "Nord"):
            with self.assertRaises(AppError) as failure:
                providers.return_delay("Nord", 12, 1, 0, False)
            self.assertEqual(failure.exception.code, "PROVIDER_UNAVAILABLE")

    def test_diagnostic_write_is_outside_aggregator_deadline(self):
        from app import aggregator_api as api, diagnostics as diag
        # Dieselbe HTTP-Verbindung und Frist. Nur die Diagnose schreibt in
        # diesem Test auf die Platte. Der Folgefall prüft den Partner-Commit.
        adapter = providers.Backend()
        self.addCleanup(adapter.close)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        client, write = api.Client, diag._write
        clock = [0.0]

        def delayed_write(path, data):
            clock[0] += .8
            return write(path, data)

        def measured(*args):
            return client(*args, clock=lambda: clock[0])

        with substitute(api, "Client", measured), substitute(diag, "_write", delayed_write):
            with diag.trace(self.path, "access.link") as trace:
                for site in ("Nord", "Sued"):
                    with self.subTest(site=site), providers.use(adapter, site):
                        try:
                            providers.verify(dict(id=5, member_id=5, kind="epassi", site=site), "link")
                        except AppError as error:
                            error.add_note("Transportfehler " + type(error.__context__).__name__)
                            raise
        events = diag.report(self.path, trace.ref)["events"]
        self.assertEqual([(e["step"], e["status"]) for e in events], [("mitglied", 200)] * 2)
        self.assertAlmostEqual(clock[0], 1.6)

    def test_failed_call_flushes_only_once_and_drops_no_measurement(self):
        from app import diagnostics as diag

        @diag.measured_request
        def failed(_self, method, path):
            raise TimeoutError

        self.path.parent.mkdir(parents=True, exist_ok=True)
        with diag.trace(self.path, "access.scan") as trace:
            with self.assertRaises(TimeoutError), diag.defer_partner_reports(), diag.defer_partner_reports():
                failed(None, "POST", "/checkin-validation")
            events = diag.report(self.path, trace.ref)["events"]
            self.assertEqual([(e["step"], e["code"]) for e in events], [("einlass", "PROVIDER_UNAVAILABLE")])

    def test_journal_is_empty_and_committed_before_reply(self):
        from contextlib import closing
        from app import providers_state
        adapter, host = self.linked()
        journal = Path(str(self.path) + "-journal")
        with providers.use(adapter, "Nord"):
            providers.verify(dict(id=5, member_id=5, kind="epassi", site="Nord"), "link")
        self.assertEqual(journal.stat().st_size, 0)
        with closing(providers_state.open_journal(self.path)) as db:
            rows = db.execute("SELECT COUNT(*) FROM journal").fetchone()[0]
            self.assertGreater(rows, 0)
        adapter.close()
        host.close()
        with closing(providers_state.open_journal(self.path)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM journal").fetchone()[0], rows)

    def test_real_test_profiles_and_passage(self):
        a, host = self.linked()
        events = []
        for site in ("Nord", "Sued"):
            with providers.use(a, site, lambda _, item: events.append(item)):
                for cid, network in ((5, "epassi"), (6, "wellpass")):
                    c = dict(id=cid, member_id=cid, kind=network, site=site)
                    providers.verify(c, "link")
                    providers.verify(c, "checkin", 77)
                    event = providers.admission(c, dict(id=1, issued=77), True, "normal", f"receipt-{cid}")
                    self.assertEqual((event["site"], event["network"], event["status"]), (site, network, "ok"))
        sample = dict(source="video", signal="normal", at="2026-12-27T09:00:00Z",
                      reader="Eingang", direction="entry", deferred=False, count=2)
        self.assertEqual(a.passage(sample)["status"], "reported")
        self.assertEqual(a.passage(dict(sample, signal="late")), {"status": "late"})
        self.assertNotIn(host.key, json.dumps(events))

    def test_webhook_replay_by_next_manager_and_duplicate_receipt(self):
        path = self.root / "spiel-1.verwaltung.sqlite3"
        db.setup(path, simulator=True)
        ctx = dict(site="Nord", demo=True, role="admin", user="admin", member_id=None)
        events = []

        @contextmanager
        def manager(adapter, mode):
            conn = db.connect(path)
            try:
                with providers.use(adapter, ctx["site"], lambda _, e: events.append(e), {"webhook": mode}):
                    conn.execute("BEGIN IMMEDIATE")
                    with conn:
                        yield conn
            finally:
                conn.close()

        a, host = self.linked()
        with manager(a, "lost") as conn:
            iid = one(conn, "SELECT id FROM fin_invoices WHERE contract_id=7")["id"]
            attempt = finance.handle(conn, ctx, "pay", dict(method="card", invoice_id=iid,
                                                           request_id="first-manager-test"))
            self.assertEqual(attempt["status"], "unknown")
            self.assertFalse(finance.is_paid(conn, 7))
        a.close()
        host.close()
        b, next_host = self.linked()
        with manager(b, "duplicate") as conn:
            self.assertEqual(providers.replay_webhooks(conn, ctx), dict(checked=1, booked=1, pending=0))
            self.assertEqual(providers.replay_webhooks(conn, ctx), dict(checked=0, booked=0, pending=0))
            self.assertTrue(finance.is_paid(conn, 7))
            refund = finance.handle(conn, ctx, "refund", dict(attempt_id=attempt["attempt_id"]))
            self.assertEqual(refund["status"], "refunded")
            finance.handle(conn, ctx, "release", dict(invoice_id=iid))
            again = finance.handle(conn, ctx, "pay", dict(method="paypal", invoice_id=iid,
                                                         request_id="next-manager-test"))
            self.assertEqual(again["status"], "paid")
            self.assertTrue(events[-1]["duplicate"])
        self.assertNotIn(host.key, json.dumps(events))
        self.assertNotIn(next_host.key, json.dumps(events))
        self.assertFalse(b._hooks.receipts)
