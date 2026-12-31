"""A3.5 vom Monatsbeitrag bis zum Ausgleich, mit temporärer SQLite-Datenbank."""
import csv
import io
import tempfile
import unittest
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path

from app import db, finance
from app.common import addmonths
from app.server import Service


class AcceptanceFinance(unittest.TestCase):
    def test_a3_5_return_partial_payment_dispute_and_final_settlement(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / "arbeitsbereich.sqlite3"
        service = Service(path, demo=False)
        session = service.request("", "setup", {"password": "NurFürDenLokalenTest!"})["session"]

        def call(op, **data):
            return service.request(session, op, dict(_site="Nord", **data))

        def state():
            return call("state")["finance"]

        member = call("studio.member", name="A3 Testperson", email="a35@example.invalid")["id"]
        # Dasselbe Mitglied hat zwei Firmenfitness-Zugänge und genau ein privates Abo.
        def contract(tariff):
            return call("studio.contract", member_id=member, tariff_id=tariff,
                        confirm="yes", request_id=f"a35-vertrag-{tariff}")

        private = contract(1)
        for partner in (5, 6):
            self.assertIsNone(contract(partner)["invoice_id"])
        initial = state()["invoices"][0]
        self.assertEqual(initial["amount"], 6480)
        call("finance.pay", invoice_id=initial["id"], method="card")
        call("finance.mandate", contract_id=private["id"])

        # Nur den Stichtag fortschreiben. Alle Buchungen durchlaufen den Anwendungsdienst.
        due = addmonths(date.fromisoformat(initial["due"]), 1)
        self.addCleanup(setattr, finance, "today", finance.today)
        day = due - timedelta(days=14)
        finance.today = lambda: day.isoformat()
        self.assertEqual(call("finance.run"), dict(issued=1, notices=1, debits=0, drafts=0))
        notice = state()["messages"][0]
        self.assertEqual((notice["amount"], notice["planned"]), (3490, due.isoformat()))
        invoice = notice["invoice_id"]

        def current():
            return next(i for i in state()["invoices"] if i["id"] == invoice)

        day = due
        self.assertEqual(call("finance.run")["debits"], 1)
        self.assertEqual(call("finance.run")["debits"], 0)
        debit = next(a for a in state()["attempts"] if a["invoice_id"] == invoice)
        self.assertEqual((debit["method"], debit["amount"], debit["status"]), ("sepa", 3490, "paid"))
        for _ in range(2):
            call("finance.return", attempt_id=debit["id"])
        self.assertEqual(current()["open"], 3490)
        partial = call("finance.pay", invoice_id=invoice, method="card", amount=2000,
                       request_id="a35-teilzahlung")
        self.assertEqual((current()["paid"], current()["open"]), (2000, 1490))

        day = due + timedelta(days=1)
        self.assertEqual(call("finance.run")["drafts"], 1)
        first = state()["messages"][0]
        self.assertEqual((first["invoice_id"], first["amount"], first["status"]), (invoice, 1490, "entwurf"))
        call("finance.dispute", invoice_id=invoice)
        day = due + timedelta(days=8)
        self.assertEqual(call("finance.run"), dict(issued=0, notices=0, debits=0, drafts=0))
        self.assertEqual((current()["status"], state()["summary"]["drafts"]), ("Widerspruch", 0))
        with self.assertRaises(ValueError):
            call("finance.dispatch", message_id=first["id"])

        call("finance.dispute", invoice_id=invoice)
        self.assertEqual(call("finance.run")["drafts"], 1)
        second = state()["messages"][0]
        self.assertNotEqual(first["id"], second["id"])
        self.assertEqual((second["stage"], second["amount"]), (1, 1490))
        final = dict(invoice_id=invoice, method="paypal", amount=1490, request_id="a35-ausgleich")
        payment = call("finance.pay", **final)
        self.assertEqual(call("finance.pay", **final), payment)
        with self.assertRaises(ValueError):
            call("finance.dispatch", message_id=second["id"])
        self.assertEqual(call("finance.run"), dict(issued=0, notices=0, debits=0, drafts=0))

        result = state()
        self.assertEqual((current()["status"], current()["paid"], current()["open"]), ("Bezahlt", 3490, 0))
        self.assertEqual((result["summary"]["open"], result["summary"]["drafts"]), (0, 0))
        self.assertEqual({i["contract_id"] for i in result["invoices"]}, {private["id"]})
        self.assertEqual({m["invoice_id"] for m in result["messages"]}, {invoice})
        self.assertCountEqual([m["status"] for m in result["messages"]],
                              ["ausgeführt", "storniert", "storniert"])
        self.assertCountEqual([(a["method"], a["amount"], a["status"]) for a in result["attempts"]
                               if a["invoice_id"] == invoice],
                              [("sepa", 3490, "returned"), ("card", 2000, "paid"), ("paypal", 1490, "paid")])

        # Gegenbuchung und ursprünglicher Einzug tragen dieselbe Vorgangsnummer.
        expected = [("Folgebeitrag", 3490, None), ("Zahlung", -3490, debit["id"]),
                    ("Rücklastschrift", 3490, debit["id"]), ("Zahlung", -2000, partial["attempt_id"]),
                    ("Zahlung", -1490, payment["attempt_id"])]
        with closing(db.connect(path)) as conn:
            ledger = conn.execute("SELECT code,amount,attempt_id FROM fin_ledger "
                                  "WHERE invoice_id=? ORDER BY id", (invoice,))
            self.assertEqual([tuple(row) for row in ledger], expected)
        export = call("finance.export")
        self.assertEqual(export["balance"], 0)
        report = csv.DictReader(io.StringIO(export["csv"].lstrip("\ufeff")), delimiter=";")
        lines = [r for r in report if r["Rechnung"] == str(invoice)]
        self.assertEqual([(r["Vorgang"], int(r["Soll minus Haben in Cent"])) for r in lines],
                         [(code, cents) for code, cents, _ in expected])
        self.assertEqual([r["Zahlart"] for r in lines], ["", "SEPA", "SEPA", "Kreditkarte", "PayPal"])


if __name__ == "__main__":
    unittest.main()
