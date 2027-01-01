"""Vertragsparteien und ursprüngliche Zuordnung in beiden Teststudios."""
import concurrent.futures
import json
import secrets
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from app import studio, vertrag319
from app.common import AppError, rows, sim_time
from app.db import connect
from app.server import Service

DAY = "2024-01-31T23:59:55"


class Parteien321(unittest.TestCase):
    def setUp(self):
        self.enterContext(sim_time(DAY))
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(folder) / "Parteien.db"
        self.restart()
        self.n = 0

    def restart(self):
        self.service = Service(self.path)
        self.tokens = {}

    def call(self, operation, *, user="admin", location="Nord", **fields):
        if user not in self.tokens:
            self.tokens[user] = self.service.request("", "login", {"login": user})["session"]
        return self.service.request(self.tokens[user], operation, dict(_site=location, **fields))

    def query(self, sql, *args):
        with closing(connect(self.path)) as db:
            return rows(db, sql, args)

    def parties(self, cid=1, **scope):
        return self.call("vertrag.parties", id=cid, **scope)

    def draft(self, cid=1, location="Nord", **changes):
        p = self.parties(cid, location=location)
        self.n += 1
        data = dict(id=cid, action="parties", revision=p["revision"], version=p["version"],
                    holder=p["holder"], payer="Neue Zuordnung", reason="Zuordnung korrigiert",
                    request_id=f"probe-321-{self.n:04d}")
        return {**data, **changes}

    def preview(self, cid=1, location="Nord", **changes):
        d = self.draft(cid, location=location, **changes)
        p = self.call("vertrag.preview", location=location, **d)
        return p, dict(d, confirm="yes", proof=p["proof"])

    def change(self, cid=1, location="Nord", **changes):
        _, data = self.preview(cid, location=location, **changes)
        result = self.call("vertrag.apply", location=location, **data)
        self.assertEqual(result, dict(id=cid, version=data["version"] + 1, repeat=False))
        return data

    def create(self):
        mid = self.call("studio.member", name="Testperson", email="neu@example.invalid")["id"]
        contract = dict(member_id=mid, tariff_id=1, holder="Alt A", payer="Alt B", confirm="yes",
                        request_id="vertragsprobe-321")
        result = self.call("studio.contract", **contract)
        return result["id"], result["invoice_id"], contract

    def test_preview_normalization_and_strict_release(self):
        before = self.parties()
        preview, payload = self.preview(holder="  Name A ", payer="Name B")
        self.assertEqual(preview["after"], {"holder": "Name A", "payer": "Name B"})
        self.assertEqual(preview["before"]["holder"], before["holder"])
        self.assertEqual(self.parties(), before)
        self.assertFalse(self.query("SELECT key FROM meta WHERE key LIKE 'vertrag.%'"))
        for changes in (dict(confirm=True), dict(confirm=""), dict(proof="0"*64), dict(reason="Schreibfehler"),
                        dict(version=1), dict(extra=1), dict(holder="Andere"), dict(payer="A"),
                        dict(request_id="andere-referenz"), dict(revision="1"*64)):
            self.assertRaises(AppError, self.call, "vertrag.apply", **{**payload, **changes})
        self.assertEqual(self.parties(), before)
        self.call("vertrag.apply", **payload)
        self.assertEqual(self.parties()["holder"], "Name A")

    def test_input_required_fields_noop_and_catalog(self):
        data = self.draft()
        for value in (None, {}, "", " ", "a"*101, "X\nY", "X\x00", [], True):
            for field in ("holder", "payer"):
                self.assertRaises(AppError, self.call, "vertrag.preview", **{**data, field: value})
        for field in data:
            self.assertRaises(AppError, self.call, "vertrag.preview", **{k:v for k,v in data.items() if k != field})
        for change in (dict(version=False), dict(version="0"), dict(reason="Frei erfunden"),
                       dict(reason={}), dict(payer=self.parties()["payer"])):
            self.assertRaises(AppError, self.call, "vertrag.preview", **{**data, **change})
        self.assertRaises(AppError, self.parties, user="admin", extra=True)

    def test_roles_scope_actor_and_same_id_at_other_site(self):
        _, payload = self.preview()
        for who in ("finanzen", "service", "technik", "mitglied", "gast"):
            for op, data in [("vertrag.parties", dict(id=1)), ("vertrag.preview", self.draft()),
                             ("vertrag.apply", payload)]:
                with self.assertRaises(AppError) as err:
                    self.call(op, user=who, **data)
                self.assertEqual(err.exception.status, 403)
        self.query("INSERT INTO users(login,role,site,demo) VALUES('leitung2','admin','Nord',1)")
        self.assertRaises(AppError, self.call, "vertrag.apply", user="leitung2", **payload)
        self.assertRaises(AppError, self.parties, 11)
        self.assertRaises(AppError, self.call, "vertrag.apply", location="Sued", **payload)
        self.change(11, location="Sued", request_id=payload["request_id"])
        self.call("vertrag.apply", **payload)
        self.assertEqual(self.parties()["history"][0]["site"], "Nord")
        self.assertEqual(self.parties(11, location="Sued")["history"][0]["site"], "Sued")
        self.assertRaises(AppError, self.call, "vertrag.apply", user="service", **payload)

    def test_profile_and_simulation_denied_before_repeat(self):
        data = self.change()
        for key, value in (("sim.slot", "probe"), ("profile.v1", "local"),
                           ("profile.v1", "sandbox"), ("profile.v1", "server-local")):
            self.query("INSERT INTO meta VALUES(?,?)", key, value)
            self.assertRaises(AppError, self.parties)
            self.assertRaises(AppError, self.call, "vertrag.apply", **data)
            self.query("DELETE FROM meta WHERE key=?", key)

    def test_original_documents_payer_member_and_export_do_not_move(self):
        cid, iid, contract = self.create()
        self.call("finance.pay", invoice_id=iid, method="card")
        self.call("finance.mandate", contract_id=cid)
        self.call("finance.revoke_mandate", contract_id=cid)
        old = self.call("state")
        csv = self.call("finance.export")
        p = self.parties(cid)
        self.assertEqual((p["warnings"], p["documents"], len(p["mandates"])), ([], 1, 1))
        self.change(cid, holder="Neu A", payer="Alt B", reason="Schreibfehler")
        self.change(cid, holder="Neu A", payer="Neu B", reason="Namensänderung")
        new = self.call("state")
        current = self.parties(cid)
        for key in ("docs", "members", "finance"):
            self.assertEqual(old[key], new[key])
        self.assertEqual(self.call("finance.export"), csv)
        self.assertTrue(self.call("studio.contract", **contract)["repeat"])
        self.assertEqual((current["holder"], current["payer"]), ("Neu A", "Neu B"))
        for item in current["mandates"] + current["invoices"]:
            self.assertEqual((item["holder"], item["payer"], item["version"]), ("Alt A", "Alt B", 0))
        self.assertIn("Alt B", new["docs"][0]["body"])
        self.assertEqual([x["version"] for x in current["history"]], [1, 2])
        for name in ("Alt A", "Alt B", "Neu A", "Neu B"):
            self.assertNotIn(name, json.dumps(new["log"]))
            self.assertNotIn(name, json.dumps(self.query("SELECT value FROM meta WHERE key LIKE 'vertrag.v1.auftrag.%'")))

    def test_member_sees_current_contract_without_private_history(self):
        self.change()
        member = self.call("state", user="mitglied")
        c = next(c for c in member["contracts"] if c["id"] == 1)
        self.assertEqual(c["payer"], "Neue Zuordnung")
        self.assertNotIn("history", c)
        self.assertEqual(member["log"], [])
        self.assertNotIn("Zuordnung korrigiert", json.dumps(member))

    def test_warning_for_missing_original_and_u18_representative_preserved(self):
        self.assertIn("Abschlussdokument", self.parties()["warnings"][0])
        before = self.query("SELECT * FROM members WHERE id=3")
        p = self.parties(3)
        self.assertIn("U18", " ".join(p["warnings"]))
        self.change(3, holder=p["holder"])
        self.assertEqual(self.query("SELECT * FROM members WHERE id=3"), before)

    def test_open_disputed_credited_payment_and_mandate_protection(self):
        cid, iid, _ = self.create()
        def blocked():
            self.assertTrue(self.parties(cid)["blocked"])
            self.assertRaises(AppError, self.preview, cid)
        blocked()
        self.call("finance.dispute", invoice_id=iid)
        blocked()
        self.call("finance.dispute", invoice_id=iid)
        aid = self.call("finance.start", invoice_id=iid, method="card")["attempt_id"]
        blocked()
        self.call("finance.finish", attempt_id=aid, result="unknown")
        blocked()
        self.call("finance.finish", attempt_id=aid, result="paid")
        self.call("finance.mandate", contract_id=cid)
        blocked()
        self.call("finance.revoke_mandate", contract_id=cid)
        self.call("finance.cancel", invoice_id=iid)
        blocked()
        self.call("finance.refund", attempt_id=aid)
        self.change(cid)
        self.assertEqual(self.parties(cid)["invoices"][0]["payer"], "Alt B")

    def test_no_partner_or_closed_contract_and_incomplete_file(self):
        self.assertRaises(AppError, self.preview, 5)
        self.assertRaises(AppError, self.preview, 6)
        self.call("studio.change", id=1, action="revoke", confirm="yes")
        self.assertTrue(self.parties()["blocked"])
        self.assertRaises(AppError, self.preview)
        with sim_time("2024-10-01T10:00:00"):
            self.assertRaises(AppError, self.preview, 4)
        self.query("DELETE FROM participants WHERE contract_id=3")
        self.assertRaises(AppError, self.parties, 3)

    def test_racing_contract_document_payment_and_midnight(self):
        _, pending = self.preview()
        with sim_time("2024-02-01T00:00:00"):
            self.assertRaises(AppError, self.call, "vertrag.apply", **pending)
        self.call("finance.mandate", contract_id=1)
        self.call("finance.revoke_mandate", contract_id=1)
        self.assertRaises(AppError, self.call, "vertrag.apply", **pending)
        _, pending = self.preview()
        self.query("INSERT INTO docs(site,member_id,contract_id,kind,body) VALUES('Nord',1,1,'Abschluss','X')")
        self.assertRaises(AppError, self.call, "vertrag.apply", **pending)
        _, pending = self.preview()
        self.query("UPDATE members SET guardian='Testperson' WHERE id=1")
        self.assertRaises(AppError, self.call, "vertrag.apply", **pending)
        _, pending = self.preview()
        self.query("UPDATE fin_invoices SET version=version+1 WHERE contract_id=1")
        self.assertRaises(AppError, self.call, "vertrag.apply", **pending)

    def test_competing_previews_including_pause(self):
        c = next(c for c in self.call("state")["contracts"] if c["id"] == 1)
        data = dict(id=1, revision=c["revision319"], request_id="pausenprobe-321", action="pause",
                    **{"from": "2024-02-01", "to": "2024-02-02"})
        p = self.call("vertrag.preview", **data)
        _, pending = self.preview()
        self.change(holder="Parallel")
        self.assertRaises(AppError, self.call, "vertrag.apply", **pending)
        self.assertRaises(AppError, self.call, "vertrag.apply", **data, proof=p["proof"], confirm="yes")

    def test_double_click_restart_and_conflicting_reuse(self):
        _, data = self.preview()
        def submit(_):
            with sim_time(DAY):
                return self.call("vertrag.apply", **data)["repeat"]
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            self.assertEqual(sorted(pool.map(submit, range(4))), [False, True, True, True])
        _, pending = self.preview(payer="Noch offen")
        self.restart()
        self.addCleanup(setattr, vertrag319, "_PREVIEW_KEY", vertrag319._PREVIEW_KEY)
        vertrag319._PREVIEW_KEY = b"x"*32
        self.assertTrue(self.call("vertrag.apply", **data)["repeat"])
        self.assertRaises(AppError, self.call, "vertrag.apply", **dict(data, payer="Anders"))
        self.assertRaises(AppError, self.call, "vertrag.apply", **pending)
        self.assertEqual(self.parties()["version"], 1)

    def test_rollback_on_failed_journal(self):
        _, data = self.preview()
        old = self.parties()
        self.query("""CREATE TRIGGER stop_party BEFORE INSERT ON audit
                    WHEN NEW.action='Vertragsparteien korrigiert' BEGIN SELECT RAISE(ABORT,'Test'); END""")
        self.assertRaises(sqlite3.IntegrityError, self.call, "vertrag.apply", **data)
        self.assertEqual(self.parties(), old)
        self.assertFalse(self.query("SELECT key FROM meta WHERE key LIKE 'vertrag.%'"))
        self.query("DROP TRIGGER stop_party")
        self.call("vertrag.apply", **data)

    def test_history_double_digits_same_second_and_missing_version(self):
        for version in range(1, 12):
            self.change(payer="Test "+str(version))
        history = self.parties()["history"]
        self.assertEqual([h["version"] for h in history], list(range(1, 12)))
        self.assertEqual(history[0]["at"], history[-1]["at"])
        self.assertEqual(self.parties()["invoices"][0]["version"], 0)
        self.query("DELETE FROM meta WHERE key='vertrag.v1.parteien.Nord.1.5'")
        self.assertRaises(AppError, self.parties)
        self.assertRaises(AppError, self.preview)

    def test_history_missing_or_detached_stops_changes(self):
        self.change()
        self.query("UPDATE participants SET holder='Andere Person' WHERE contract_id=1")
        self.assertRaises(AppError, self.parties)
        self.query("DELETE FROM meta WHERE key='vertrag.v1.parteien.Nord.1.1'")
        self.assertRaises(AppError, self.parties)

    def test_equal_but_incorrect_ledger_totals_block_change_and_stale_preview(self):
        _, payload = self.preview()
        self.query("""UPDATE fin_ledger SET amount=amount+CASE WHEN amount>0 THEN 1 ELSE -1 END
                      WHERE invoice_id=1""")
        self.assertEqual(self.query("SELECT SUM(amount) AS balance FROM fin_ledger WHERE invoice_id=1"),
                         [dict(balance=0)])
        self.assertRaises(AppError, self.call, "vertrag.apply", **payload)
        self.assertTrue(self.parties()["invoices"][0]["blocked"])
        self.assertRaises(AppError, self.preview)

    def test_missing_first_charge_but_existing_documents(self):
        cid, iid, _ = self.create()
        self.query("DELETE FROM fin_ledger WHERE invoice_id=?", iid)
        self.query("DELETE FROM fin_invoices WHERE id=?", iid)
        self.assertIn("Erstbeleg", " ".join(self.parties(cid)["blocked"]))
        self.assertRaises(AppError, self.preview, cid)

    def test_refund_reopens_original_without_new_mandate_and_next_period_can_debit(self):
        aid = self.query("SELECT id FROM fin_attempts WHERE invoice_id=1")[0]["id"]
        self.change()
        self.call("finance.refund", attempt_id=aid)
        self.call("finance.release", invoice_id=1)
        old = self.query("SELECT * FROM fin_invoices WHERE id=1")
        self.call("finance.mandate", contract_id=1)
        self.assertEqual(self.query("SELECT * FROM fin_invoices WHERE id=1"), old)
        self.assertRaises(AppError, self.call, "finance.sepa_notice", invoice_id=1)
        self.assertRaises(AppError, self.call, "finance.pay", invoice_id=1, method="sepa")
        before = self.call("state")["finance"]
        self.assertFalse(next(i for i in before["invoices"] if i["id"] == 1)["mandate"])
        self.assertEqual(self.call("finance.run")["notices"], 0)
        with sim_time("2024-02-15T10:00:00"):
            self.assertEqual(self.call("finance.run")["notices"], 1)
        with sim_time("2024-02-29T10:00:00"):
            self.assertEqual(self.call("finance.run")["debits"], 1)
            self.assertEqual(self.call("finance.run")["debits"], 0)
            p = self.parties()
            self.assertEqual([i["version"] for i in p["invoices"]], [0, 1])
            self.assertEqual([i["blocked"] for i in p["invoices"]], [True, False])
            self.assertEqual(p["invoices"][1]["payer"], p["mandates"][0]["payer"])
            self.assertEqual(p["invoices"][1]["payer"], "Neue Zuordnung")
            self.assertFalse(self.query("SELECT id FROM fin_mail WHERE invoice_id=1 AND mandate_id IS NOT NULL"))
            self.call("finance.revoke_mandate", contract_id=1)
            self.assertEqual(self.query("SELECT * FROM fin_invoices WHERE id=1"), old)
            self.call("finanz.manual", invoice_id=1, site="Nord", version=old[0]["version"],
                      amount=old[0]["amount"], method="cash", reference="TEST-321-ALT", confirmed=True)
            self.change(payer="Nachfolger")
            self.assertEqual(self.parties()["invoices"], [dict(p["invoices"][0], blocked=False), p["invoices"][1]])

    def test_return_and_second_mandate_keep_both_generations(self):
        self.call("finance.mandate", contract_id=1)
        with sim_time("2024-02-15T12:00:00"):
            self.call("finance.run")
        with sim_time("2024-02-29T12:00:00"):
            self.call("finance.run")
            self.call("finance.revoke_mandate", contract_id=1)
            self.change()
            self.call("finance.mandate", contract_id=1)
            old, new = self.parties()["mandates"]
            self.assertEqual((old["version"], new["version"]), (0, 1))
            self.assertNotEqual(old["payer"], new["payer"])
            iid = self.parties()["invoices"][-1]["id"]
            aid = self.query("SELECT id FROM fin_attempts WHERE invoice_id=?", iid)[0]["id"]
            self.call("finance.return", attempt_id=aid)
            self.assertRaises(AppError, self.call, "finance.sepa_notice", invoice_id=iid)
            self.assertRaises(AppError, self.call, "finance.start", invoice_id=iid, method="sepa")
            self.assertEqual(self.call("finance.run")["debits"], 0)
            self.assertTrue(self.parties()["invoices"][-1]["blocked"])
            self.assertEqual(self.parties()["invoices"][-1]["payer"], old["payer"])

    def test_malformed_history_blocks_sepa_and_manual_confirmation(self):
        self.change()
        self.call("finance.mandate", contract_id=1)
        self.query("UPDATE meta SET value='{}' WHERE key='vertrag.v1.parteien.Nord.1.1'")
        self.assertRaises(AppError, self.parties)
        with sim_time("2024-02-15T12:00:00"):
            self.assertEqual(self.call("finance.run")["notices"], 0)
            item = self.query("SELECT id FROM fin_invoices WHERE contract_id=1 AND initial=0")[0]
            self.assertRaises(AppError, self.call, "finance.sepa_notice", invoice_id=item["id"])

    def test_local_server_with_manual_payment_and_restart(self):
        from app.daemon315 import serve
        # Die Testuhr aus setUp gilt nur im Hauptthread. Vertrag und Server-Tageslauf
        # müssen hier dieselbe Berliner Geschäftszeit verwenden.
        self.enterContext(sim_time())
        root = self.path.parent/"Zentrale"
        password = secrets.token_urlsafe(24)
        with serve(root) as h:
            self.service = h.service
            self.tokens = {"admin": self.service.request("", "setup", dict(password=password))["session"]}
            with closing(connect(self.service.path)) as db, db:
                db.execute("BEGIN IMMEDIATE")
                mid = studio.create_member(db, "Nord", dict(name="Testkonto", email="test@example.invalid"))
                studio.open_contract(db, dict(role="admin", member_id=None, site="Nord", user="admin"),
                                     dict(member_id=mid, tariff_id=2, request_id="server321", confirm="yes"))
            self.call("finanz.manual", site="Nord", invoice_id=1, version=1, amount=4490,
                      method="transfer", reference="TEST-321-SRV", confirmed=True)
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                pool.submit(self.service.engine._visit, "Nord", False).result(timeout=10)
            self.assertEqual(len(self.parties()["invoices"]), 1)
            data = self.change(holder="Testvertrag")
        with serve(root) as h:
            self.service = h.service
            self.tokens = {"admin": self.service.request("", "login", dict(login="admin", password=password))["session"]}
            self.assertEqual(self.parties()["holder"], "Testvertrag")
            self.assertEqual(self.parties()["invoices"][0]["holder"], "Testkonto")
            self.assertTrue(self.call("vertrag.apply", **data)["repeat"])
            self.assertEqual(self.call("state")["finance"]["summary"]["manual"], 4490)


if __name__ == "__main__":
    unittest.main()
