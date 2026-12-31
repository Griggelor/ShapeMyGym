"""Serverseitige Freigabe und Lebenszyklus von Akten und Verträgen, nur Wegwerfdaten."""
import concurrent.futures
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import timedelta
from pathlib import Path

from app import vertrag319
from app.common import AppError, addmonths, iso, one, rows, sim_time, today
from app.db import connect
from app.server import Service


class Vertrag319(unittest.TestCase):
    def setUp(self):
        self.enterContext(sim_time("2024-01-31T23:59:55"))
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(folder) / "Änderungen.db"
        self.restart()
        self.n = 0

    def restart(self):
        self.service = Service(self.path)
        self.tokens = {}

    def call(self, operation, *, user="admin", site="Nord", **fields):
        if user not in self.tokens:
            self.tokens[user] = self.service.request("", "login", {"login": user})["session"]
        return self.service.request(self.tokens[user], operation, dict(_site=site, **fields))

    def item(self, key, rid, **scope):
        return next(v for v in self.call("state", **scope)[key] if v["id"] == rid)

    def draft(self, action, rid=1, *, site="Nord", user="admin", **changes):
        rec = self.item("members" if action == "edit" else "contracts", rid, site=site, user=user)
        self.n += 1
        data = dict(id=rid, action=action, revision=rec["revision319"], request_id="probe-319-%04d" % self.n)
        if action == "edit":
            data.update((k, rec[k]) for k in ("name", "email", "birth", "guardian"))
        data.update(changes)
        return data

    def preview(self, action, rid=1, *, site="Nord", user="admin", **changes):
        data = self.draft(action, rid, site=site, user=user, **changes)
        p = self.call("vertrag.preview", site=site, user=user, **data)
        return p, dict(data, confirm="yes", proof=p["proof"])

    def change(self, action, rid=1, *, user="admin", site="Nord", **changes):
        p, data = self.preview(action, rid, user=user, site=site, **changes)
        result = self.call("vertrag.apply", user=user, site=site, **data)
        self.assertEqual(result, dict(id=rid, repeat=False))
        return p

    def query(self, sql, *args):
        with closing(connect(self.path)) as db:
            return rows(db, sql, args)

    def test_preview_is_read_only_normalized_and_rejects_old_clients(self):
        old = self.call("state")
        p, data = self.preview("edit", name="  Test   Korrektur ", email="GRUPPE@example.INVALID")
        self.assertEqual(p["changes"]["email"], ["test1@example.invalid", "gruppe@example.invalid"])
        self.assertEqual(p["contracts"], [1, 7])
        self.assertFalse(self.query("SELECT key FROM meta WHERE key LIKE 'vertrag.%'"))
        for payload in [dict(data, confirm=False), dict(data, proof=""), dict(data, proof="0"*64),
                        dict(data, proof=52), dict(data, email="a@b.invalid"), dict(data, extra=True),
                        dict(data, request_id="ab"), dict(data, request_id="andere-auftragsnummer")]:
            with self.assertRaises(AppError):
                self.call("vertrag.apply", **payload)
        with self.assertRaises(AppError):
            self.call("studio.member", id=1, name="Ungeprüft", email="heimlich@example.invalid")
        for key in ["members", "contracts", "docs", "log"]:
            self.assertEqual(self.call("state")[key], old[key])
        self.call("vertrag.apply", **data)
        self.assertEqual(self.item("members", 1, user="mitglied")["email"], "gruppe@example.invalid")
        after = self.call("state")
        for state in (old, after):
            for contract in state["contracts"]:
                contract.pop("revision319")
        self.assertEqual(old["contracts"], after["contracts"])
        self.assertEqual(old["docs"], after["docs"])
        self.assertNotIn("Korrektur", json.dumps(after["log"]))
        self.assertNotIn("gruppe@", json.dumps(self.query("SELECT * FROM meta WHERE key LIKE 'vertrag.%'")))
        self.assertIn("email", after["log"][0]["detail"])

    def test_actor_site_and_role_rechecked_on_apply(self):
        p, data = self.preview("edit", name="Beispiel")
        for who in ("finanzen", "technik", "mitglied", "gast", "service"):
            with self.assertRaises(AppError):
                self.call("vertrag.apply", user=who, **data)
        with self.assertRaises(AppError):
            self.call("vertrag.apply", site="Sued", **data)
        for who in ("finanzen", "technik", "mitglied"):
            with self.assertRaises(AppError):
                self.call("vertrag.preview", user=who, **self.draft("cancel"))
        self.change("edit", 11, user="team2", site="Sued", name="Nur in Sued")
        self.assertEqual(self.item("members", 11, site="Sued")["name"], "Nur in Sued")
        self.assertNotIn("revision319", self.item("members", 1, user="mitglied"))
        self.assertNotIn("revision319", self.item("contracts", 1, user="finanzen"))
        self.assertEqual(self.item("members", 1)["name"], "Mara Neumann")

    def test_identity_matches_import_and_shared_family_addresses(self):
        for name in ("MARA neumann", " MAra   Neumann "):
            with self.assertRaises(AppError) as duplicate:
                self.call("studio.member", name=name, email="TEST1@example.invalid", birth="1999-01-31")
            self.assertEqual(duplicate.exception.code, "MEMBER_EXISTS")
        mid = self.call("studio.member", name="Familie", email="test1@example.invalid", birth="1999-01-31")["id"]
        with self.assertRaises(AppError):
            self.preview("edit", mid, name="mara neumann")
        self.change("edit", mid, name="Andere Person")
        csv = "Name;E-Mail;Geburtstag;Vertreter\nAndere  Person;TEST1@example.invalid;1999-01-31;\n"
        self.assertEqual(self.call("studio.import", csv=csv)["duplicates"], 1)
        self.call("studio.member", site="Sued", name="Mara Neumann",
                  email="test1@example.invalid", birth="1999-01-31")

    def test_u18_birthday_task_and_contract_snapshot(self):
        mid = self.call("studio.member", name="A", email="u18@example.invalid", guardian="Eltern",
                        birth="2007-01-31")["id"]
        cid = self.call("studio.contract", member_id=mid, tariff_id=3, guardian="yes", confirm="yes",
                        request_id="u18probe")["id"]
        for invalid in [dict(birth=""), dict(guardian=""), dict(birth="2006-01-31"),
                        dict(birth="2008-02-01")]:
            with self.assertRaises(AppError):
                self.preview("edit", mid, **invalid)
        p = self.change("edit", mid, birth="2008-01-31", guardian="Vertretung")
        due = str(addmonths(iso("2008-01-31"), 216) - timedelta(days=30))
        self.assertEqual(p["birthday"]["due"], due)
        self.assertEqual(self.query("SELECT due FROM tasks WHERE member_id=?", mid), [{"due": due}])
        self.assertEqual(self.item("contracts", cid)["holder"], "Eltern")
        self.call("studio.task", member_id=mid, title="Volljährigkeit und Anschlusstarif prüfen", due=due)
        with self.assertRaisesRegex(AppError, "eindeutig"):
            self.preview("edit", mid, birth="2007-06-02")

    def test_no_birth_conflicts_with_active_or_planned_tariffs(self):
        for birth in ("", "2008-01-31"):
            with self.assertRaises(AppError):
                self.preview("edit", birth=birth)
        self.change("edit", birth="2006-01-31")
        self.assertEqual(self.item("members", 1)["birth"], "2006-01-31")

    def test_revision_account_and_berlin_day_invalidate_pending_changes(self):
        data = self.draft("edit", name="Vorgemerkt")
        _, commit = self.preview("edit", name="Vorgemerkt")
        with sim_time("2024-02-01T00:00:00"), self.assertRaises(AppError):
            self.call("vertrag.apply", **commit)
        self.change("edit", user="service", name="Änderung im Service")
        with self.assertRaises(AppError):
            self.call("vertrag.preview", **data)
        with self.assertRaises(AppError):
            self.call("vertrag.apply", **commit)
        self.assertEqual(self.item("members", 1)["name"], "Änderung im Service")

    def test_changed_contract_or_invoice_requires_fresh_preview(self):
        _, old = self.preview("edit", name="Verträge prüfen")
        self.call("studio.contract", member_id=1, tariff_id=7, confirm="yes", request_id="weitere-karte")
        with self.assertRaises(AppError):
            self.call("vertrag.apply", **old)
        _, old = self.preview("cancel", 7)
        bill = self.query("SELECT id FROM fin_invoices WHERE contract_id=7")[0]["id"]
        self.call("finance.pay", invoice_id=bill, method="paypal")
        with self.assertRaises(AppError):
            self.call("vertrag.apply", **old)
        self.assertEqual(self.item("contracts", 7)["status"], "active")

    def test_owner_change_requires_fresh_contract_preview(self):
        _, d = self.preview("cancel", 2)
        self.change("edit", 2, name="Korrigierter Name")
        with self.assertRaisesRegex(AppError, "geändert"):
            self.call("vertrag.apply", **d)
        self.assertEqual(self.item("contracts", 2)["status"], "active")

    def test_prepared_pause_skips_only_eligible_period_and_resumes(self):
        p = self.change("pause", **{"from": "2024-02-29", "to": "2024-03-30"})
        self.assertEqual(p["removed"], ["2024-02-29"])
        self.assertEqual(p["price"], 3490)
        self.assertTrue(p["valid"])
        self.assertEqual(p["review"], [])
        plan = lambda: [r["period"] for r in self.call("state")["finance"]["plan"] if r["contract_id"] == 1]
        self.assertNotIn("2024-02-29", plan())
        self.assertIn("2024-03-31", plan())
        p = self.change("resume")
        self.assertEqual(p["added"], ["2024-02-29"])
        self.assertIn("2024-02-29", plan())
        self.assertFalse(self.item("contracts", 1)["pause_from"])
        with self.assertRaises(AppError):
            self.preview("resume")

    def test_pause_today_revokes_scan_and_keeps_invoice_review_on_release(self):
        code = self.call("access.issue", contract_id=1)["token"]
        p = self.change("pause", **{"from": today(), "to": "2024-03-04"})
        self.assertFalse(p["valid"])
        self.assertEqual(len(p["review"]), 1)
        self.assertNotEqual(self.call("access.scan", token=code, clock="12:00")["door"], "opened")
        with self.assertRaises(AppError):
            self.call("access.issue", contract_id=1, user="mitglied")
        bill = self.query(
            "SELECT * FROM fin_invoices WHERE contract_id=1")
        self.assertEqual(bill[0]["review"], "Vertragsänderung prüfen")
        with sim_time("2024-03-01T08:00:00"):
            p = self.change("resume", user="service")
            self.assertNotIn("review", p)
            self.assertTrue(p["valid"])
            self.assertEqual(self.item("contracts", 1)["pause_to"], "2024-02-29")
            self.assertEqual(bill, self.query("SELECT * FROM fin_invoices WHERE contract_id=1"))
            self.assertTrue(self.call("access.issue", contract_id=1, user="mitglied")["token"])
            self.call("finance.run")
            self.assertFalse(self.query("SELECT * FROM fin_invoices WHERE contract_id=1 AND period='2024-02-29'"))
            self.assertEqual(self.call("state", user="mitglied")["docs"][0]["kind"], "Pause verkürzt")

    def test_following_pause_cannot_rebill_earlier_skipped_periods(self):
        self.change("pause", **{"from": "2024-02-29", "to": "2024-03-01"})
        with sim_time("2024-03-02T08:00:00"):
            self.call("studio.change", id=1, action="pause", **{"from": "2024-03-15", "to": "2024-04-04"})
        self.restart()
        with sim_time("2024-04-05T07:00:00"):
            self.change("pause", **{"from": "2024-04-15", "to": "2024-04-30"})
            self.change("resume")
            dates = [i["period"] for i in self.call("state")["finance"]["plan"] if i["contract_id"] == 1]
            self.assertNotIn("2024-02-29", dates)
            self.assertNotIn("2024-03-31", dates)
            self.assertIn("2024-04-30", dates)
        with sim_time("2024-05-01T10:00:00"):
            self.call("finance.run")
            self.assertEqual(self.query("SELECT period FROM fin_invoices WHERE contract_id=1 ORDER BY period"),
                             [{"period": "2024-01-31"}, {"period": "2024-04-30"}])

    def test_existing_invoice_review_is_not_replaced_by_pause(self):
        with closing(connect(self.path)) as db:
            db.execute("UPDATE fin_invoices SET review='Zahlung klären' WHERE contract_id=1")
            db.commit()
        self.change("pause", **{"from": today(), "to": today()})
        self.assertEqual(self.query("SELECT review FROM fin_invoices WHERE contract_id=1"),
                         [{"review": "Zahlung klären"}])

    def test_cancel_keep_end_day_and_resume_on_last_day(self):
        p = self.change("cancel", 2)
        self.assertEqual(p["end"], "2024-02-28")
        self.assertEqual(p["removed"][0], "2024-03-23")
        self.assertEqual(self.item("contracts", 2)["status"], "cancelled")
        with sim_time("2024-02-29T00:00:00"):
            self.assertFalse(self.item("contracts", 2)["valid"])
            with self.assertRaises(AppError):
                self.preview("continue", 2)
        with sim_time("2024-02-28T23:59:59"):
            self.assertTrue(self.item("contracts", 2)["valid"])
            p = self.change("continue", 2)
            self.assertEqual(p["end"], "")
            self.assertIn("2024-03-23", p["added"])
            self.assertEqual(self.item("contracts", 2)["status"], "active")

    def test_pause_does_not_overrun_cancellation_or_disappear_on_continuation(self):
        self.change("pause", 2, **{"from": "2024-02-01", "to": "2024-03-08"})
        with self.assertRaises(AppError):
            self.preview("cancel", 2)
        self.change("cancel", 2, end="2024-03-08")
        self.change("continue", 2)
        self.assertEqual(self.item("contracts", 2)["pause_to"], "2024-03-08")
        self.change("resume", 2)
        self.change("cancel", 2)
        with self.assertRaises(AppError):
            self.preview("pause", 2, **{"from": "2024-02-01", "to": "2024-02-29"})

    def test_switch_and_purchase_retry_compare_entire_request(self):
        purchase = dict(member_id=1, tariff_id=7, confirm="yes", request_id="vertrag-v319")
        first = self.call("studio.contract", **purchase)
        self.assertEqual(first["invoice_id"], self.call("studio.contract", **purchase)["invoice_id"])
        for extra in [dict(holder="Neu"), dict(coupon="ANDERS"), dict(start="2024-02-29"),
                      dict(payer="Neu"), dict(confirm="no")]:
            with self.assertRaisesRegex(AppError, "Abschlussreferenz"):
                self.call("studio.contract", **dict(purchase, **extra))
        change = dict(id=2, tariff_id=1, request_id="wechsel-v319", confirm="yes")
        other = self.call("studio.switch", **change)
        self.restart()
        repeated = self.call("studio.switch", **change)
        self.assertTrue(repeated["repeat"])
        self.assertEqual(repeated["id"], other["id"])
        with self.assertRaisesRegex(AppError, "Abschlussreferenz"):
            self.call("studio.switch", **change, holder="Neu")
        with self.assertRaisesRegex(AppError, "Anschlussvertrag"):
            self.preview("continue", 2)
        self.assertEqual(len(self.query("SELECT id FROM docs WHERE contract_id=2")), 1)

    def test_disallow_resurrecting_card_revocation_or_conflicting_successor(self):
        self.change("cancel", 7)
        with self.assertRaises(AppError):
            self.preview("continue", 7)
        self.call("studio.change", id=1, action="revoke", confirm="yes")
        for action in ("resume", "continue", "cancel"):
            with self.assertRaises(AppError):
                self.preview(action)
        self.change("cancel", 2)
        _, pending = self.preview("continue", 2)
        self.call("studio.contract", member_id=2, tariff_id=2, start="2024-02-29",
                  confirm="yes", request_id="followup")
        with self.assertRaisesRegex(AppError, "Anschlussvertrag"):
            self.call("vertrag.apply", **pending)

    def test_database_error_rolls_back_every_side_effect_and_allows_retry(self):
        _, d = self.preview("pause", **{"from": today(), "to": today()})
        with closing(connect(self.path)) as db:
            db.execute("""CREATE TRIGGER stop_doc BEFORE INSERT ON docs
                       BEGIN SELECT RAISE(ABORT, 'Test'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.call("vertrag.apply", **d)
        with closing(connect(self.path)) as db:
            self.assertFalse(one(db, "SELECT pause_from FROM contracts WHERE id=1")["pause_from"])
            self.assertFalse(one(db, "SELECT review FROM fin_invoices WHERE contract_id=1")["review"])
            self.assertFalse(one(db, "SELECT * FROM meta WHERE key LIKE 'vertrag.%'"))
            db.execute("DROP TRIGGER stop_doc")
        self.assertFalse(self.call("vertrag.apply", **d)["repeat"])

    def test_concurrent_retry_once_receipt_survives_restart(self):
        _, d = self.preview("cancel", 2)
        def run(_):
            with sim_time("2024-01-31T23:59:55"):
                return self.call("vertrag.apply", **d)["repeat"]

        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            self.assertEqual(sorted(pool.map(run, range(4))), [False, True, True, True])
        self.restart()
        self.addCleanup(setattr, vertrag319, "_PREVIEW_KEY", vertrag319._PREVIEW_KEY)
        vertrag319._PREVIEW_KEY = b"x"*32
        self.assertTrue(self.call("vertrag.apply", **d)["repeat"])
        with self.assertRaises(AppError):
            self.call("vertrag.apply", **dict(d, end="2024-06-11"))
        self.assertEqual(len(self.query("SELECT id FROM docs WHERE contract_id=2")), 1)
        self.assertEqual(len(self.query("SELECT id FROM audit WHERE action='Kündigung'")), 1)


if __name__ == "__main__":
    unittest.main()
