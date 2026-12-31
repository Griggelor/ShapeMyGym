"""Vertragsproben mit getrennten Prozessen, echter HTTP-Zustellung und Wegwerf-Spielständen."""
import http.client
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from app import db, finance, providers, providers_state as state, providers_wire as wire
from app.common import AppError, one
from tests.ersatz import substitute


class Partner3(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.path = self.base / "Nord und Sued" / "prüfstand.sqlite3"
        self.manager = self.base / "spiel-1.sqlite3"
        db.setup(self.manager, simulator=True)
        self.db = db.connect(self.manager)
        self.addCleanup(self.db.close)
        self.ctx = dict(site="Nord", demo=True, role="admin", user="admin", member_id=None)
        self.iid = one(self.db, "SELECT id FROM fin_invoices WHERE contract_id=7")["id"]
        self.log = []
        self.restart(self.path)

    def restart(self, path):
        if hasattr(self, "backend"):
            self.backend.close()
        self.backend = providers.Backend(path)
        self.addCleanup(self.backend.close)

    @contextmanager
    def scope(self, site="Nord", **options):
        with providers.use(self.backend, site, lambda _, event: self.log.append(event), options):
            self.db.execute("BEGIN IMMEDIATE")
            with self.db:
                yield

    def pay(self, **args):
        return finance.handle(self.db, self.ctx, "pay", dict(invoice_id=self.iid, method="card", **args))

    def test_receipt_without_second_admission_after_ticket_expiry(self):
        from app import access
        from app.common import SITES, sim_time
        for n,site in enumerate(SITES):
            cid = n*10+6
            ctx = dict(self.ctx,site=site)
            def call(op,**data):
                return access.handle(self.db,ctx,op,data)
            with self.scope(site):
                call("link",contract_id=cid,code="123456789")
                call("checkin",contract_id=cid)
                ticket = call("issue",contract_id=cid)
                with substitute(access,"time",SimpleNamespace(time=lambda:ticket["expires"]-.05)):
                    event = call("scan",token=ticket["token"],clock="12:00")
                self.assertEqual((event["decision"],event["door"],event["pending"]),("unclear","none",1))
            self.db.close()
            self.restart(self.path)
            db.setup(self.manager,simulator=True)
            self.db = db.connect(self.manager)
            self.addCleanup(self.db.close)
            before = self.backend.snapshot()
            log = len(self.log)
            original = self.backend.exchange
            def mismatch(request):
                answer = original(request)
                self.assertEqual(request["op"],"admission_check")
                answer["result"]["receipt"] += 1
                return answer
            with substitute(self.backend,"exchange",mismatch),self.scope(site):
                with self.assertRaisesRegex(AppError,"Partnerquittung"):
                    call("resolve",id=event["id"],resolution="used")
                self.assertEqual(len(access.view(self.db,ctx)["pending"]),1)
            resolution = ("used","failed")[n]
            with self.scope(site):
                call("resolve",id=event["id"],resolution=resolution)
                with self.assertRaises(AppError):
                    call("resolve",id=event["id"],resolution=resolution)
                self.assertEqual(self.db.execute("""SELECT decision,door,first_visit,pending,resolution
                    FROM access_events WHERE id=?""",(event["id"],)).fetchone()[:],
                    ("unclear","none",1,0,resolution))
            self.assertEqual([x["op"] for x in self.log[log:]],["admission_check","admission_check"])
            self.assertEqual(self.backend.snapshot(),before)
            self.restart(self.path)
            with self.scope(site),sim_time(elapsed=300):
                call("checkin",contract_id=cid)
                fresh = call("issue",contract_id=cid)["token"]
                result = call("scan",token=fresh,clock="12:00")
                self.assertEqual((result["door"],result["first_visit"]),("opened",False))
                self.assertEqual(call("scan",token=fresh,clock="12:00")["door"],"none")
                self.assertEqual(self.db.execute("""SELECT COUNT(*) FROM access_events
                    WHERE site=? AND contract_id=? AND door='opened'""",(site,cid)).fetchone()[0],1)

    def test_late_simulation_without_partner_commit_keeps_first_visit(self):
        from app import access
        def call(op,**data):
            return access.handle(self.db,self.ctx,op,data)
        with self.scope():
            call("link",contract_id=6,code="123456789")
            call("checkin",contract_id=6)
            ticket = call("issue",contract_id=6)
            event = call("scan",token=ticket["token"],clock="12:00",scenario="late")
            call("resolve",id=event["id"],resolution="used")
        self.restart(self.path)
        with self.scope():
            call("checkin",contract_id=6)
            ticket = call("issue",contract_id=6)
            self.assertIs(call("scan",token=ticket["token"],clock="12:00")["first_visit"],True)

    def test_creation_get_and_conflicting_retries(self):
        ref = "a" * 64
        order = wire.order("paypal", ref, self.iid, 123)
        call = self.backend._mollie
        self.assertEqual(call("Nord", "", dict(order, webhookUrl="https://elsewhere.invalid"), "a")[0], 400)
        self.assertEqual(call("Nord", "", dict(order, amount=wire.money(0)), "a")[0], 400)
        code, initial, repeated = call("Nord", "", order, "a")
        self.assertEqual((code, repeated, initial["status"], initial["mode"]), (201, False, "open", "test"))
        self.assertEqual(initial["amount"], dict(currency="EUR", value="1.23"))
        self.assertEqual(call("Nord", "", order, "a"), (201, initial, True))
        self.assertEqual(call("Nord", "", dict(order, amount=wire.money(124)), "a")[0], 400)
        self.assertEqual(call("Nord", "", order, "b")[0], 409)
        path = "/" + initial["id"]
        self.assertEqual(call("Nord", path), (200, initial, False))
        self.assertEqual(call("Sued", path)[0], 404)
        self.assertEqual(call("Sued", "", order, "a")[0], 201)
        self.restart(self.path)
        self.assertEqual(self.backend._mollie("Nord", "", order, "a"), (201, initial, True))

    def test_synthetic_account_and_admission_http(self):
        visits = []
        original = self.backend._http

        def inspect(method, path, headers, body=None, binary=False):
            response = original(method, path, headers, body, binary)
            if path.startswith("/api/v2/accounts"):
                self.assertEqual(list(headers), ["x-api-key"])
                self.assertEqual(method, "POST")
                if path.endswith("/admissions"):
                    self.assertIsNone(body)
                visits.append((path, response[0], response[1]))
            return response

        self.backend._http = inspect
        c = dict(id=6, member_id=6, kind="wellpass", site="Nord")
        with self.scope():
            providers.verify(c, "link")
            providers.verify(c, "link")
            self.assertEqual(providers.admission(c, None, True, "normal", "n")["status"], "App-Check-in fehlt")
            for n in (1, 2):
                proof = dict(id=n, issued=n)
                providers.verify(c, "checkin", n)
                self.assertEqual(providers.admission(c, proof, n == 1, "normal", n)["firstAdmission"], n == 1)
        self.assertEqual([status for _, status, _ in visits], [201, 409, 403, 200, 200])
        self.assertEqual(visits[0][0], "/api/v2/accounts")
        self.assertEqual(visits[-1][0], "/api/v2/accounts/" + visits[0][2]["accountId"] + "/admissions")
        self.assertEqual(visits[2][2]["errorCode"], "admissionDeniedInAppCheckinRequired")
        self.assertEqual([x[2] for x in visits[-2:]], [{"firstAdmission": True}, {"firstAdmission": False}])
        image = self.backend.snapshot()
        for banned in (b"123456789", b"studio.invalid", self.backend._key.encode("ascii")):
            self.assertNotIn(banned, image)
        self.restart(self.path)
        with self.scope():
            denial = providers.admission(c, proof, False, "normal", "fresh")
            self.assertEqual(denial, {"status": "stale"})

    def test_live_money_path_duplicate_callbacks_and_refund(self):
        routes = []
        original = self.backend._http

        def inspect(method, path, headers, body=None, binary=False):
            if path.startswith(wire.PAYMENTS):
                self.assertTrue(headers["Authorization"].startswith("Bearer test_"))
                routes.append((method, path))
            return original(method, path, headers, body, binary)

        self.backend._http = inspect
        with self.scope(webhook="duplicate"):
            paid = self.pay(request_id="unique-test")
            self.assertEqual(paid["status"], "paid")
            self.assertTrue(self.log[-1]["duplicate"])
            self.assertEqual(self.pay(request_id="unique-test"), paid)
            self.assertTrue(finance.is_paid(self.db, 7))
            for _ in range(2):
                result = finance.handle(self.db, self.ctx, "refund", dict(attempt_id=paid["attempt_id"]))
                self.assertEqual(result["status"], "refunded")
        payment_path = routes[1][1]
        self.assertRegex(payment_path, "^/v2/payments/tr_[a-f0-9]+$")
        self.assertEqual(routes, [("POST", "/v2/payments"), ("GET", payment_path),
                                  ("GET", payment_path), ("POST", payment_path + "/refunds"),
                                  ("GET", payment_path)])
        self.assertFalse(finance.is_paid(self.db, 7))
        self.assertNotIn("unique-test", json.dumps(self.log))
        self.assertNotIn(b"unique-test", self.backend.snapshot())

    def test_lost_replay_with_fee_after_snapshot_restore(self):
        with self.scope(webhook="lost"):
            payment = self.pay(fee=12)
            self.assertEqual(payment["status"], "unknown")
            self.assertFalse(finance.is_paid(self.db, 7))
        path = self.base / "restored.sqlite3"
        path.write_bytes(self.backend.snapshot())
        self.restart(path)
        with self.scope():
            for invalid in (dict(role="service"), dict(demo=False), dict(site="Sued")):
                self.assertRaises(AppError, providers.replay_webhooks, self.db, dict(self.ctx, **invalid))
            self.assertEqual(providers.replay_webhooks(self.db, self.ctx), dict(checked=1, booked=1, pending=0))
            self.assertTrue(finance.is_paid(self.db, 7))
            self.assertEqual(providers.replay_webhooks(self.db, self.ctx), dict(checked=0, booked=0, pending=0))
        result = one(self.db, "SELECT fee FROM fin_attempts WHERE id=?", (payment["attempt_id"],))
        self.assertEqual(result["fee"], 12)
        self.assertNotIn(self.backend._key, json.dumps(self.log))

    def test_late_decline_does_not_authorize_or_block_fresh_attempt(self):
        with self.scope(webhook="late", payment="failed"):
            self.assertEqual(self.pay()["status"], "unknown")
        with self.scope(site="Sued"):
            self.assertEqual(providers.replay_webhooks(self.db, dict(self.ctx, site="Sued"))["checked"], 0)
        with self.scope():
            self.assertEqual(providers.replay_webhooks(self.db, self.ctx), dict(checked=1, booked=1, pending=0))
            self.assertFalse(finance.is_paid(self.db, 7))
            self.assertEqual(self.pay()["status"], "paid")

    def test_replay_does_not_invent_final_state(self):
        with self.scope(payment="pending"):
            self.assertEqual(self.pay()["status"], "pending")
            self.assertEqual(providers.replay_webhooks(self.db, self.ctx), dict(checked=1, pending=1, booked=0))
            self.assertFalse(finance.is_paid(self.db, 7))

    def test_bad_get_cannot_authorize_and_is_recoverable(self):
        original = self.backend._mollie

        def corrupt(site, path, *args):
            status, result, duplicate = original(site, path, *args)
            if path and not args:
                result["mode"] = "live"
            return status, result, duplicate

        self.backend._mollie = corrupt
        with self.scope():
            self.assertEqual(self.pay()["status"], "unknown")
            self.assertFalse(finance.is_paid(self.db, 7))
            self.assertRaises(AppError, providers.replay_webhooks, self.db, self.ctx)
            self.backend._mollie = original
            self.assertEqual(providers.replay_webhooks(self.db, self.ctx)["booked"], 1)

    def test_no_unrequested_or_forged_callbacks_and_scope(self):
        for key in ("wrong", wire.credential(self.backend._key, "Nord", "hook")):
            for body in ("id=tr_" + "f"*22, "status=paid", "id=tr_x&id=tr_y"):
                conn = http.client.HTTPConnection(wire.ADDRESS, self.backend._hooks.server_port, timeout=2)
                try:
                    conn.request("POST", wire.HOOK_PATH, body,
                                 {"X-Test-Key": key, "Content-Type": "application/x-www-form-urlencoded"})
                    self.assertEqual(conn.getresponse().status, 400)
                finally:
                    conn.close()
        for method, path in (("GET", "/v2/payments/tr_" + "f"*22),
                             ("POST", wire.ACCOUNTS + "a"*32 + "/admissions")):
            self.assertEqual(self.backend._http(method, path, {})[0], 401)
            self.assertEqual(self.backend._http(method, path, {"Origin": "null"})[0], 403)
        self.assertEqual(self.backend._http("POST", "/v1/snapshot", {}, {})[0], 403)

    def test_isolated_image_and_rejection_of_foreign_db(self):
        self.assertRaises(OSError, providers.Backend, self.manager)
        self.assertRaises(OSError, providers.Backend, self.base / "Nord und Sued")
        self.assertEqual(self.db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        file = self.base / "copy.sqlite3"
        file.write_bytes(self.backend.snapshot())
        backup = sqlite3.connect(file)
        try:
            self.assertEqual(backup.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(backup.execute("PRAGMA application_id").fetchone()[0], state.APPLICATION_ID)
            self.assertEqual(backup.execute("PRAGMA user_version").fetchone()[0], state.SCHEMA)
            self.assertEqual(backup.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall(),
                             [("journal",)])
            backup.execute("PRAGMA user_version=9")
            backup.commit()
        finally:
            backup.close()
        self.assertRaises(OSError, providers.Backend, file)
        self.restart(None)
        self.assertRaises(ValueError, self.backend.snapshot)

    def test_direct_admission_once_and_only_at_right_site(self):
        c = dict(id=6, member_id=6, kind="wellpass", site="Nord")
        path = wire.ACCOUNTS + wire.account("Nord", 6) + "/admissions"

        def direct(site):
            auth = {"x-api-key": wire.credential(self.backend._key, site, "wellpass")}
            return self.backend._http("POST", path, auth)

        with self.scope():
            providers.verify(c, "link")
            self.assertEqual(direct("Sued")[0], 404)
            self.assertEqual(direct("Nord")[0], 403)
            providers.verify(c, "checkin", 1)
        self.restart(self.path)
        self.assertEqual(direct("Nord")[:2], (200, {"firstAdmission": True}))
        self.assertEqual(direct("Nord")[0], 403)
        with self.scope():
            providers.verify(c, "checkin", 2)
        self.assertEqual(direct("Nord")[:2], (200, {"firstAdmission": False}))

    def test_partner_refuses_orphan_attempts_but_can_refund_seed(self):
        with self.scope():
            foreign = dict(method="card", id=789, invoice_id=self.iid, amount=100, status="pending",
                           request_id="not-created")
            self.assertEqual(providers.payment("Nord", foreign, "paid"), "unknown")
            foreign.update(status="paid")
            self.assertRaises(AppError, providers.payment, "Nord", foreign, "refunded")
            preexisting = one(self.db, "SELECT id FROM fin_attempts WHERE status='paid' AND invoice_id=1")
            result = finance.handle(self.db, self.ctx, "refund", dict(attempt_id=preexisting["id"]))
            self.assertEqual(result["status"], "refunded")

    def test_legacy_install_keeps_pending_and_previous_visits_but_invalidates_tickets(self):
        from app import access, lab_store
        from app.common import sim_time
        from labor_restore import install

        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            pending = finance.handle(self.db, self.ctx, "start",
                                     dict(invoice_id=self.iid, method="card", request_id="old-technical-id"))
            access.handle(self.db, self.ctx, "link", dict(contract_id=6, code="123456789"))
            access.handle(self.db, self.ctx, "checkin", dict(contract_id=6))
            first = access.handle(self.db, self.ctx, "issue", dict(contract_id=6))
            event = access.handle(self.db, self.ctx, "scan", dict(token=first["token"], clock="12:00"))
            self.assertTrue(event["first_visit"])
            access.handle(self.db, self.ctx, "checkin", dict(contract_id=6))
            old = access.handle(self.db, self.ctx, "issue", dict(contract_id=6))
        self.db.close()
        original = self.manager.read_bytes()
        install(1, self.manager, self.base, legacy=True)
        self.assertEqual(self.manager.read_bytes(), original)
        _, manager, peer = lab_store.components(lab_store.slot_path(1, self.base))
        self.db = db.connect(manager)
        self.addCleanup(self.db.close)
        self.restart(peer)
        self.assertNotIn(b"old-technical-id", self.backend.snapshot())
        self.assertNotIn(old["token"].encode("ascii"), self.backend.snapshot())
        with self.scope():
            self.assertFalse(one(self.db, "SELECT 1 FROM access_proofs WHERE used=0"))
            self.assertFalse(one(self.db, "SELECT 1 FROM access_tickets WHERE used=0"))
            invalid = access.handle(self.db, self.ctx, "scan", dict(token=old["token"], clock="12:00"))
            self.assertEqual(invalid["door"], "none")
            self.assertFalse(finance.is_paid(self.db, 7))
            self.assertEqual(providers.replay_webhooks(self.db, self.ctx), dict(checked=1, booked=0, pending=1))
            result = finance.handle(self.db, self.ctx, "finish", dict(attempt_id=pending["attempt_id"], result="paid"))
            self.assertEqual(result["status"], "paid")
            self.assertTrue(finance.is_paid(self.db, 7))
            with sim_time(elapsed=300):
                access.handle(self.db, self.ctx, "checkin", dict(contract_id=6))
                current = access.handle(self.db, self.ctx, "issue", dict(contract_id=6))
                event = access.handle(self.db, self.ctx, "scan", dict(token=current["token"], clock="12:00"))
                self.assertEqual((event["door"], event["first_visit"]), ("opened", False))

    def test_offline_revocation_also_clears_the_partner_side(self):
        c = dict(id=6, member_id=6, kind="wellpass", site="Nord")
        with self.scope():
            providers.verify(c, "link")
            providers.verify(c, "checkin", 1)
        backup = self.base / "paused.sqlite3"
        backup.write_bytes(self.backend.snapshot())
        peer = state.open_journal(backup)
        try:
            state.revoke_checkins(peer)
        finally:
            peer.close()
        self.restart(backup)
        key = wire.credential(self.backend._key, "Nord", "wellpass")
        path = wire.ACCOUNTS + wire.account("Nord", 6) + "/admissions"
        self.assertEqual(self.backend._http("POST", path, {"x-api-key": key})[0], 403)
        with self.scope():
            result = providers.admission(c, dict(id=1, issued=1), True, "normal", "old-proof")
            self.assertEqual(result, dict(status="stale"))
