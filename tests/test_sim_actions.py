"""Vertrags-, Buchungs- und Leserbrücke gegen lokale Fachdienste."""
import json
from pathlib import Path
import tempfile
import unittest

from app import access, db, finance, sim_actions, studio
from app.common import today


class Fachbruecke(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "simulation.sqlite3"
        db.setup(path)
        self.db = db.connect(path)
        self.addCleanup(self.db.close)
        self.ctx = dict(user="admin", role="admin", demo=True, site="Nord", member_id=None)

    def call(self, operation, cid=1, config=None, **data):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            return sim_actions.perform(self.db, self.ctx, operation, dict(contract_id=cid, **data), config or {})

    def person(self, cid):
        return next(p for p in sim_actions.people(self.db, self.ctx) if p["id"] == cid)

    def sql(self, stmt, *args):
        return self.db.execute(stmt, args).fetchone()[0]

    def test_demo_admin_and_site_required(self):
        for changed in (dict(user="service"), dict(role="tech"), dict(site="DrittesStudio"), dict(demo=False)):
            ctx = dict(self.ctx, **changed)
            with self.assertRaises(ValueError):
                sim_actions.people(self.db, ctx)
            with self.assertRaises(ValueError):
                sim_actions.courses(self.db, ctx)
        with self.assertRaisesRegex(ValueError, "Schreibtransaktion"):
            sim_actions.perform(self.db, self.ctx, "new", {}, {})
        for op in ("visit", "pay", "link", "checkin", "resolve", "book", "refund"):
            with self.assertRaisesRegex(ValueError, "Datensatz"):
                self.call(op, 15)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM access_tickets"), 0)

    def test_signup_to_entry_every_tariff(self):
        for kind in studio.KINDS:
            with self.subTest(kind=kind):
                new = self.call("new", name="Mika Test", kind=kind)
                cid = new["contract_id"]
                p = self.person(cid)
                self.assertEqual((p["name"], p["kind"]), ("Mika Test", kind))
                self.assertTrue(p["active"])
                self.assertTrue(self.sql("SELECT 1 FROM docs WHERE contract_id=?", cid))
                if kind in access.PARTNERS:
                    self.assertIsNone(new["invoice_id"])
                else:
                    self.assertGreater(p["balance"], 0)
                    self.assertEqual(self.call("visit", cid)["stage"], "issue")
                    self.assertEqual(self.call("pay", cid)["balance"], 0)
                self.assertTrue(self.call("visit", cid)["allowed"])

    def test_available_tariff_versions_only(self):
        studio.handle(self.db, self.ctx, "tariff", dict(kind="week", name="Woche Preis 2", price=2142,
                      fee=500, open_from="05:00", open_to="23:00"))
        cid = self.call("new", kind="week")["contract_id"]
        self.assertEqual(self.person(cid)["balance"], 2642)
        studio.handle(self.db, self.ctx, "toggle_tariff", {"id": 8})
        tid = self.sql("SELECT tariff_id FROM contracts WHERE id=?", cid)
        studio.handle(self.db, self.ctx, "toggle_tariff", {"id": tid})
        before = self.sql("SELECT COUNT(*) FROM members")
        with self.assertRaisesRegex(ValueError, "Tarif"):
            self.call("new", kind="week")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM members"), before)
        self.assertEqual(self.person(cid)["tariff"], "Woche Preis 2")

    def test_unpaid_contract_denied_before_reader(self):
        before = self.sql("SELECT COUNT(*) FROM access_events")
        event = self.call("visit", 2)
        self.assertEqual((event["decision"], event["event_id"], event["called"]), ("denied", None, 0))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM access_events"), before)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM audit WHERE action='sim.issue.denied'"), 1)

    def test_imported_qr_is_authoritative(self):
        qr = access.handle(self.db, self.ctx, "issue", {"contract_id": 4})["token"]
        event = self.call("scan", 2, {"reader": "Zweitleser"}, qr=qr + "\r\n")
        self.assertEqual((event["contract_id"], event["member_id"], event["allowed"]), (4, 4, True))
        self.assertEqual(self.sql("SELECT reader FROM access_events WHERE id=?", event["event_id"]), "Zweitleser")
        self.assertNotIn(qr, json.dumps(event))
        self.assertNotIn(qr, str(list(self.db.execute("SELECT detail FROM audit"))))
        self.assertFalse(self.call("scan", 2, {"protocol": "qr"}, qr=qr)["allowed"])
        self.assertEqual(self.person(4)["visits"], 9)
        unknown = self.call("scan", qr="SMG-" + "A" * 26)
        self.assertEqual((unknown["contract_id"], unknown["member_id"], unknown["allowed"]),
                         (None, None, False))
        with self.assertRaisesRegex(ValueError, "Testcode"):
            self.call("scan", qr="kein Freitext")

    def test_expired_ticket_does_not_change_portal_code(self):
        code = access.handle(self.db, self.ctx, "issue", {"contract_id": 4})["token"]
        event = self.call("expired", 4)
        self.assertIn("abgelaufen", event["reason"])
        self.assertEqual(self.person(4)["visits"], 10)
        self.assertTrue(self.call("scan", qr=code)["allowed"])

    def test_wrong_site_and_replay(self):
        wrong = self.call("foreign", 4)
        self.assertEqual((wrong["event_site"], wrong["decision"]), ("Sued", "denied"))
        self.assertIsNone(self.sql("SELECT member_id FROM access_events WHERE id=?", wrong["event_id"]))
        self.assertEqual(self.person(4)["visits"], 10)
        result = self.call("replay", 4, {"protocol": "qr"})
        self.assertTrue(result["allowed"])
        self.assertEqual((result["replay"]["decision"], result["replay"]["called"]), ("denied", 0))
        self.assertNotEqual(result["event_id"], result["replay"]["id"])
        self.assertEqual(self.person(4)["visits"], 9)

    def test_pause_between_issue_and_scan(self):
        code = access.handle(self.db, self.ctx, "issue", {"contract_id": 1})["token"]
        studio.handle(self.db, self.ctx, "change", {"id": 1, "action": "pause", "from": today(), "to": today()})
        self.assertFalse(self.person(1)["active"])
        self.assertIn("pausiert", self.call("scan", qr=code)["reason"])
        self.assertIn("Ruhezeit", self.call("visit")["reason"])

    def test_u18_clock_and_protocol_validation(self):
        for settings in (dict(reader="Hintertür"), dict(protocol="live"), dict(clock="25:63"),
                         dict(scenario="???")):
            with self.assertRaises(ValueError):
                self.call("visit", 3, settings)
            self.assertEqual(self.sql("SELECT COUNT(*) FROM access_tickets"), 0)
        for clock in ("22:00", "05:59"):
            self.assertFalse(self.call("visit", 3, {"clock": clock})["allowed"])
        self.assertTrue(self.call("visit", 3, {"clock": "05:59"}, clock="06:00")["allowed"])

    def test_partner_link_checkin_and_portal_request(self):
        settings = {"autoCheckin": False}
        self.assertIn("verknüpft", self.call("visit", 5, settings)["reason"])
        with self.assertRaisesRegex(ValueError, "verknüpfen"):
            self.call("checkin", 5)
        self.call("link", 5)
        self.assertTrue(self.person(5)["linked"])
        self.assertIn("Check-in fehlt", self.call("visit", 5, settings)["reason"])
        self.call("checkin", 5)
        self.assertTrue(self.person(5)["proof"])
        code = access.handle(self.db, self.ctx, "issue", {"contract_id": 5})["token"]
        denial = self.call("scan", 6, {"epassi": "denied", "wellpass": "normal"}, qr=code)
        self.assertEqual((denial["called"], denial["decision"]), (1, "denied"))
        accepted = self.call("visit", 5, settings)
        self.assertTrue(accepted["allowed"] and accepted["first_visit"])
        self.assertFalse(self.person(5)["proof"])
        self.assertEqual(self.call("visit", 5)["called"], 0)

    def test_partner_timeout_and_resolution(self):
        event = self.call("visit", 6, {"scenario": "late"})
        self.assertEqual((event["decision"], event["allowed"]), ("unclear", False))
        self.assertEqual(self.person(6)["pending"], event["event_id"])
        self.assertEqual(self.call("visit", 6)["called"], 0)
        with self.assertRaisesRegex(ValueError, "klären"):
            self.call("checkin", 6)
        with self.assertRaisesRegex(ValueError, "geändert"):
            self.call("resolve", 6, event_id=event["event_id"] + 1, resolution="failed")
        self.call("resolve", 6, event_id=event["event_id"], resolution="failed")
        self.assertFalse(self.person(6)["proof"])
        self.assertTrue(self.call("visit", 6)["allowed"])

    def test_contact_and_once_only_compensation(self):
        first = self.call("visit", 4, {"scenario": "no_contact"})
        self.assertEqual((first["decision"], first["allowed"], first["pending"]), ("granted", False, 1))
        self.assertEqual(self.person(4)["visits"], 9)
        self.call("resolve", 4, resolution="failed")
        self.assertEqual(self.person(4)["visits"], 10)
        with self.assertRaisesRegex(ValueError, "offener"):
            self.call("resolve", 4, resolution="failed")
        self.assertEqual(self.person(4)["visits"], 10)

    def test_alarm_requires_used(self):
        event = self.call("visit", 4, scenario="open_alarm")
        self.assertTrue(event["allowed"])
        with self.assertRaisesRegex(ValueError, "Türschluss"):
            self.call("resolve", 4, resolution="failed")
        self.call("resolve", 4, resolution="used")
        self.assertIsNone(self.person(4)["pending"])
        self.assertEqual(self.person(4)["visits"], 9)

    def test_partial_unknown_and_confirmation(self):
        self.assertEqual(self.call("pay", 2, amount=2000)["balance"], 2490)
        self.assertFalse(self.call("visit", 2)["allowed"])
        attempt = self.call("pay", 2, {"payment": "unknown", "method": "paypal"})
        self.assertEqual((attempt["status"], self.person(2)["busy"]), ("unknown", "unknown"))
        for op in ("pay", "refund"):
            with self.assertRaisesRegex(ValueError, "Zahlungsstatus"):
                self.call(op, 2)
        self.call("confirm", 2)
        self.assertTrue(self.person(2)["paid"])
        self.assertTrue(self.call("visit", 2)["allowed"])
        with self.assertRaisesRegex(ValueError, "offener"):
            self.call("confirm", 2)

    def test_failure_refund_and_review(self):
        for amount in (True, 1.1, -30, 991):
            with self.assertRaises(ValueError):
                self.call("pay", 7, amount=amount)
        self.call("pay", 7, {"payment": "pending"})
        self.assertEqual(self.call("fail", 7)["status"], "failed")
        self.assertEqual(self.call("pay", 7, {"payment": "failed"})["balance"], 990)
        self.call("pay", 7)
        self.assertTrue(self.person(7)["refundable"])
        self.assertEqual(self.call("refund", 7)["balance"], 990)
        self.assertTrue(self.person(7)["review"])
        with self.assertRaisesRegex(ValueError, "Beleg ist gesperrt"):
            self.call("pay", 7)
        self.call("clear_payment", 7)
        self.assertEqual(self.call("pay", 7)["balance"], 0)
        self.assertTrue(self.call("visit", 7)["allowed"])
        self.assertIn("Guthaben", self.call("visit", 7)["reason"])

    def test_sepa_debit_return(self):
        cid = self.call("new", kind="flex")["contract_id"]
        finance.handle(self.db, self.ctx, "rules", dict(lead=0, first_day=1, second_day=7, final_day=14))
        finance.handle(self.db, self.ctx, "mandate", dict(contract_id=cid))
        finance.handle(self.db, self.ctx, "run", {})
        self.assertTrue(self.person(cid)["paid"])
        result = self.call("refund", cid)
        self.assertEqual((result["status"], result["balance"]), ("returned", 4490))
        self.assertFalse(self.call("visit", cid)["allowed"])

    def test_course_order_and_cross_site(self):
        self.db.execute("UPDATE courses SET capacity=1 WHERE site='Nord'")
        with self.assertRaisesRegex(ValueError, "Standort"):
            self.call("book", 1, course_id=2)
        self.assertEqual(self.call("book", 1)["position"], 1)
        with self.assertRaisesRegex(ValueError, "Schon"):
            self.call("book", 7)
        self.assertIn("Warteliste", self.call("book", 4)["reason"])
        self.call("unbook", 7)
        self.assertEqual(sim_actions.courses(self.db, self.ctx)[0]["bookings"], [4])
        with self.assertRaisesRegex(ValueError, "Keine Anmeldung"):
            self.call("unbook", 1)
