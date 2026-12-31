"""Geschlossenes Studio, gestützt auf echte Testscans und reguläre Finanzfunktionen."""
import json
import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier

from app import access, db, finance, incidents
from app.common import AppError, eligible, now, one, sim_time, today


ADMIN = dict(site="Nord", user="admin", role="admin", member_id=None, demo=True)
S2 = dict(ADMIN, site="Sued")
MEMBER = dict(ADMIN, role="member", member_id=1, user="mitglied")
GUEST = dict(MEMBER, user="gast", member_id=5)
FINANCE = dict(ADMIN, role="finance", user="finanzen")


class IncidentTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "temporary.db"
        clock = sim_time("2026-10-24T12:00:00")
        clock.__enter__()
        self.addCleanup(clock.__exit__, None, None, None)
        self.reopen()
        self.serial = 0

    def reopen(self):
        if hasattr(self, "con"):
            self.con.close()
        db.setup(self.path, demo=True, simulator=True)
        self.con = db.connect(self.path)
        self.addCleanup(self.con.close)

    def uid(self):
        self.serial += 1
        return f"test-action-{self.serial}"

    def msg(self, **fields):
        p = dict(reference=self.uid(), source="video", at=now(), reader="Eingang", window=30,
                 kind="tailgate", direction="entry", confidence=95, count=2)
        return dict(p, **fields)

    def report(self, ctx=ADMIN, **fields):
        return incidents.report(self.con, ctx, self.msg(**fields))

    def case(self, c, ctx=ADMIN):
        data = incidents.view(self.con, ctx)
        return next(x for x in data["cases"] if x["id"] == c["id"])

    def act(self, c, op, ctx=ADMIN, **fields):
        d = dict(id=c["id"], revision=c["revision"], request_id=self.uid())
        return incidents.handle(self.con, ctx, op, dict(d, **fields))

    def scan(self, cid=1, ctx=ADMIN, reader="Eingang", scenario="normal"):
        token = access.handle(self.con, ctx, "issue", dict(contract_id=cid))["token"]
        return access.handle(self.con, ctx, "scan", dict(token=token, reader=reader,
                                                       scenario=scenario, clock="12:00"))

    def ask(self):
        event = self.scan()
        return self.act(self.report(), "ask", event_id=event["id"])

    def bill(self, c, target="host", **fields):
        return self.act(c, "bill", **dict(dict(target=target, confirm="yes", amount=990), **fields))

    def sql(self, sql, *args):
        return self.con.execute(sql, args).fetchone()[0]

    def count_invoices(self):
        return self.sql("SELECT COUNT(*) FROM fin_invoices")

    def financial(self, op, **fields):
        return finance.handle(self.con, FINANCE, op, fields)

    def test_01_confirmed_only(self):
        seed = self.sql("SELECT created FROM access_events WHERE reason='Testvertrag aktiv' LIMIT 1")
        self.assertEqual(self.case(self.report(at=seed))["candidates"], [])
        self.scan(scenario="no_contact")
        self.scan(4, reader="Zweitleser")
        self.scan(11, S2)
        access.handle(self.con, ADMIN, "scan", {"token": "SMG-" + "A" * 26})
        case = self.report()
        self.assertEqual(self.case(case)["candidates"], [])
        self.assertTrue(self.case(case)["hint"])
        with self.assertRaises(AppError):
            self.act(case, "ask", event_id=1)
        self.assertEqual(self.act(case, "close")["status"], "closed")

    def test_02_utc_window_direction_and_fold(self):
        with sim_time("2026-10-25T02:15:00", fold=0):
            first = self.scan()
        with sim_time("2026-10-25T02:15:00", fold=1):
            second = self.scan(4)
            self.assertEqual(now(), "2026-10-25T01:15:00Z")
            for time, difference in (("01:15:30", -30), ("01:14:30", 30)):
                case = self.report(at="2026-10-25T" + time + "Z")
                hits = self.case(case)["candidates"]
                self.assertEqual([(h["event_id"], h["seconds"]) for h in hits], [(second["id"], difference)])
                with self.assertRaises(AppError):
                    self.act(case, "ask", event_id=first["id"])
            self.assertFalse(self.case(self.report(at="2026-10-25T01:15:31Z"))["candidates"])
            case = self.report(direction="unknown")
            self.assertFalse(self.case(case)["candidates"])
            with self.assertRaises(AppError):
                self.act(case, "ask", event_id=second["id"])

    def test_03_manual_choice_among_two_equal_timestamps(self):
        a, b = self.scan(), self.scan(4)
        case = self.report(source="witness")
        info = self.case(case)
        self.assertEqual([x["event_id"] for x in info["candidates"]], [a["id"], b["id"]])
        self.assertIsNone(info["host_id"])
        with self.assertRaises(AppError):
            self.act(case, "ask")
        case = self.act(case, "ask", event_id=b["id"], days=1)
        self.assertEqual(self.case(case)["host_id"], 4)
        self.assertEqual(self.case(case)["due"], "2026-10-25")
        self.assertEqual(incidents.view(self.con, MEMBER), {"cases": []})

    def test_04_member_inbox_privacy_and_denial(self):
        n = self.count_invoices()
        case = self.ask()
        self.assertEqual(set(self.case(case, MEMBER)), set(incidents.INBOX))
        self.assertEqual(incidents.view(self.con, GUEST), {"cases": []})
        for actor in (GUEST, FINANCE, S2, dict(MEMBER, member_id=5), dict(GUEST, member_id=1)):
            with self.assertRaises(AppError):
                self.act(case, "reply", actor, answer="refused")
        with self.assertRaises(AppError):
            self.act(case, "close", MEMBER)
        case = self.act(case, "reply", MEMBER, answer="denied")
        self.assertEqual(incidents.view(self.con, MEMBER), {"cases": []})
        with sim_time("2026-12-01T10:00:00"):
            self.assertEqual(self.case(case)["status"], "denied")
            with self.assertRaises(AppError):
                self.bill(case)
            case = self.act(case, "close")
            with self.assertRaises(AppError):
                self.bill(case)
            second = self.report(source="sensor", at=self.case(case)["at"])
            self.assertEqual(self.case(second)["candidates"], [])
            self.assertEqual(self.count_invoices(), n)

    def test_05_named_guest_regular_payment_no_admission(self):
        n = self.count_invoices()
        m = self.sql("SELECT COUNT(*) FROM members")
        case = self.act(self.ask(), "reply", MEMBER, answer="named", name="Lea Test-Gast")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM members"), m)
        for override in (dict(target="host"), dict(confirm="no"), dict(amount=1), dict(amount=True)):
            with self.assertRaises(AppError):
                self.bill(case, **dict(dict(target="guest"), **override))
        self.assertEqual(self.count_invoices(), n)
        case = self.bill(case, "guest")
        iid = case["invoice_id"]
        self.assertEqual(self.count_invoices(), n + 1)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM members"), m + 1)
        self.assertEqual(self.sql("SELECT name FROM members m JOIN fin_invoices i ON i.member_id=m.id WHERE i.id=?", iid),
                         "Lea Test-Gast")
        contract = one(self.con, "SELECT c.* FROM contracts c JOIN fin_invoices i ON i.contract_id=c.id WHERE i.id=?", (iid,))
        self.assertEqual((contract["kind"], contract["visits"], contract["status"]), ("day", 0, "consumed"))
        self.assertFalse(eligible(contract, today()))
        self.assertEqual(self.sql("SELECT SUM(amount) FROM fin_ledger WHERE invoice_id=?", iid), 990)
        self.assertEqual(self.financial("pay", invoice_id=iid, method="card")["status"], "paid")
        self.assertTrue(self.case(case)["paid"])
        self.assertEqual(self.case(case)["open_amount"], 0)
        with self.assertRaises(AppError):
            access.handle(self.con, ADMIN, "issue", {"contract_id": contract["id"]})
        self.assertNotIn("Lea Test-Gast", json.dumps(self.con.execute("SELECT detail FROM audit").fetchall(), default=tuple))
        self.assertEqual([h["action"] for h in self.case(case)["history"]], ["report", "ask", "named", "bill"])

    def test_06_deadline_berlin_no_automatic_billing(self):
        n = self.count_invoices()
        case = self.ask()
        self.assertEqual(self.case(case)["due"], "2026-10-26")
        with sim_time("2026-10-25T23:59:59"):
            self.assertEqual(self.case(case)["status"], "asked")
            with self.assertRaises(AppError):
                self.bill(case)
        with sim_time("2026-10-26T00:00:00"):
            self.assertEqual(now(), "2026-10-25T23:00:00Z")
            self.assertEqual(self.case(case)["status"], "expired")
            self.assertEqual(self.case(case)["history"][-1], {"action": "expired", "at": now()})
            self.assertEqual(self.case(case, MEMBER)["status"], "expired")
            self.assertEqual(self.count_invoices(), n)
            with self.assertRaises(AppError):
                self.bill(case, "guest")
            case = self.bill(case)
            self.assertEqual(self.sql("SELECT member_id FROM fin_invoices WHERE id=?", case["invoice_id"]), 1)
            self.assertEqual(self.count_invoices(), n+1)
            self.assertEqual(self.case(case)["target"], "host")
            self.assertEqual([x["action"] for x in self.case(case)["history"]],
                             ["report", "ask", "expired", "bill"])

    def test_07_late_reply_before_release(self):
        case = self.ask()
        with sim_time("2026-10-27T00:00:00"):
            late = self.act(case, "reply", MEMBER, answer="named", name="Karl Test")
            with self.assertRaises(AppError):
                self.bill(case)
            with self.assertRaises(AppError):
                self.bill(late)
            self.assertEqual(self.bill(late, "guest")["status"], "billed")

    def test_08_refusal_dunning_dispute_and_credit(self):
        case = self.bill(self.act(self.ask(), "reply", answer="refused"))
        iid = case["invoice_id"]
        self.assertEqual(self.sql("SELECT member_id FROM fin_invoices WHERE id=?", iid), 1)
        with sim_time("2026-10-25T09:30:00"):
            self.financial("run")
            draft = "SELECT id FROM fin_mail WHERE invoice_id=? AND status='entwurf'"
            first = self.sql(draft, iid)
            self.financial("dispute", invoice_id=iid)
            self.assertTrue(self.case(case)["dispute"])
            with self.assertRaises(AppError):
                self.financial("dispatch", message_id=first)
            with self.assertRaises(AppError):
                self.financial("pay", invoice_id=iid, method="card")
            self.financial("run")
            self.assertIsNone(one(self.con, draft, (iid,)))
            self.financial("dispute", invoice_id=iid)
            self.financial("run")
            self.financial("dispatch", message_id=self.sql(draft, iid))
            self.assertEqual(self.case(case)["stage"], 1)
            self.financial("cancel", invoice_id=iid)
            self.assertTrue(self.case(case)["credited"])
            self.assertFalse(self.case(case)["paid"])
            self.assertEqual(self.case(case)["open_amount"], 0)

    def test_09_restart_idempotency_stale_and_conflicting_references(self):
        p = self.msg()
        case = incidents.report(self.con, ADMIN, p)
        self.assertTrue(incidents.report(self.con, ADMIN, p)["duplicate"])
        with self.assertRaises(AppError):
            incidents.report(self.con, ADMIN, dict(p, count=3))
        asked = self.act(case, "ask", event_id=self.scan()["id"])
        with self.assertRaises(AppError):
            self.act(case, "close")
        answer = self.act(asked, "reply", answer="refused")
        key = self.uid()
        billed = self.bill(answer, request_id=key)
        n = self.count_invoices()
        self.reopen()
        self.assertTrue(incidents.report(self.con, ADMIN, p)["duplicate"])
        retry = self.bill(answer, request_id=key)
        self.assertTrue(retry["duplicate"])
        self.assertEqual(retry["invoice_id"], billed["invoice_id"])
        with self.assertRaises(AppError):
            self.bill(answer, request_id=key, amount=991)
        with self.assertRaises(AppError):
            self.bill(answer)
        with self.assertRaises(AppError):
            self.bill(billed)
        self.assertEqual(self.count_invoices(), n)

    def test_10_duplicate_source_cannot_charge_same_passage(self):
        first = self.ask()
        event = self.case(first)["event_id"]
        other = self.report(source="sensor")
        for _ in range(2):
            self.assertEqual(self.case(other)["candidates"], [])
            with self.assertRaises(AppError):
                self.act(other, "ask", event_id=event)
            if first["status"] == "asked":
                first = self.bill(self.act(first, "reply", answer="refused"))

    def test_11_role_site_simulator_checks(self):
        m = self.report()
        event = self.scan(11, S2)
        case = self.report(S2)
        self.assertNotEqual(case["id"], m["id"])
        with self.assertRaises(AppError):
            self.act(case, "close")
        self.assertEqual(self.case(case, S2)["candidates"][0]["member_id"], 11)
        case = self.act(case, "ask", S2, event_id=event["id"])
        case = self.act(case, "reply", S2, answer="refused")
        result = self.act(case, "bill", S2, target="host", amount=990, confirm="yes")
        self.assertEqual(self.sql("SELECT site FROM fin_invoices WHERE id=?", result["invoice_id"]), "Sued")
        for actor in (dict(ADMIN, demo=False), dict(ADMIN, site="Berlin"), FINANCE,
                      dict(ADMIN, user="service"), dict(ADMIN, role="tech", user="technik"),
                      dict(ADMIN, user="service", role="service")):
            self.assertEqual(incidents.view(self.con, actor), {})
            with self.assertRaises(AppError):
                self.report(actor)
            with self.assertRaises(AppError):
                self.act(m, "close", actor)
        self.con.execute("DELETE FROM meta WHERE key='sim.slot'")
        self.assertFalse(incidents.view(self.con, ADMIN))
        with self.assertRaises(AppError):
            self.report()

    def test_12_reject_unknown_fields_and_bad_values(self):
        for fields in (dict(host_id=1), dict(video="data"), dict(at="2026-02-30T12:00:00Z"),
                       dict(at="2026-10-24T12:00:00"), dict(confidence=101), dict(source="unknown"),
                       dict(reference="bad"), dict(window=True), dict(direction="exit"), dict(count=-1)):
            with self.assertRaises(AppError):
                self.report(**fields)
        c = self.report()
        event = self.scan()["id"]
        for days in (True, 31, 0, -1):
            with self.assertRaises(AppError):
                self.act(c, "ask", event_id=event, days=days)
        case = self.act(c, "ask", event_id=event)
        for fields in (dict(name="1 Test"), dict(name="<script>"), dict(name="Test", guest_id=2),
                       dict(name="T"), dict(name="Name\nX"), dict(name="X"*81)):
            with self.assertRaises(AppError):
                self.act(case, "reply", answer="named", **fields)
        with self.assertRaises(AppError):
            self.act(case, "report")

    def test_13_rollback_after_guest_creation(self):
        case = self.act(self.ask(), "reply", answer="named", name="Test Gast")
        n = self.sql("SELECT COUNT(*) FROM members")
        key = self.uid()
        self.con.execute("BEGIN IMMEDIATE")
        self.con.execute("""CREATE TEMP TRIGGER simulate_error BEFORE INSERT ON fin_invoices
                         BEGIN SELECT RAISE(ABORT, 'test'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.bill(case, "guest", request_id=key)
        self.assertTrue(self.con.in_transaction)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM members"), n)
        self.assertEqual(self.case(case)["status"], "named")
        self.con.execute("DROP TRIGGER simulate_error")
        self.assertEqual(self.bill(case, "guest", request_id=key)["status"], "billed")
        self.con.rollback()
        self.assertEqual(self.case(case)["status"], "named")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM members"), n)

    def test_14_tariff_and_changed_evidence(self):
        case = self.act(self.ask(), "reply", answer="refused")
        self.con.execute("UPDATE tariffs SET enabled=0 WHERE id=7")
        with self.assertRaises(AppError):
            self.bill(case)
        self.assertEqual(self.case(self.report())["amount"], 0)
        self.con.execute("UPDATE tariffs SET enabled=1,price=999 WHERE id=7")
        with self.assertRaises(AppError):
            self.bill(case)
        self.con.execute("UPDATE tariffs SET price=990 WHERE id=7")
        self.con.execute("UPDATE access_events SET pending=1 WHERE id=?", (self.case(case)["event_id"],))
        with self.assertRaises(AppError):
            self.bill(case)
        self.assertEqual(self.case(case)["status"], "refused")

    def test_15_competing_releases(self):
        case = self.act(self.ask(), "reply", answer="refused")
        n = self.count_invoices()
        barrier = Barrier(2)

        def release(key):
            with closing(db.connect(self.path)) as conn, sim_time("2026-10-24T12:00:00"), conn:
                barrier.wait(timeout=10)
                conn.execute("BEGIN IMMEDIATE")
                try:
                    return incidents.handle(conn, ADMIN, "bill",
                                            dict(id=case["id"], revision=case["revision"], request_id=key,
                                                 amount=990, target="host", confirm="yes"))["status"]
                except AppError:
                    return "rejected"

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(release, (self.uid(), self.uid())))
        self.assertCountEqual(results, ["billed", "rejected"])
        self.assertEqual(self.count_invoices(), n+1)

    def test_16_no_sepa_mandate_refund_then_manual_review(self):
        case = self.bill(self.act(self.ask(), "reply", answer="refused"))
        iid = case["invoice_id"]
        contract = self.sql("SELECT contract_id FROM fin_invoices WHERE id=?", iid)
        with self.assertRaises(AppError):
            self.financial("mandate", contract_id=contract)
        with self.assertRaises(AppError):
            self.financial("pay", invoice_id=iid, method="sepa")
        payment = self.financial("pay", invoice_id=iid, method="card")
        self.assertTrue(self.case(case)["paid"])
        with self.assertRaises(AppError):
            self.financial("return", attempt_id=payment["attempt_id"])
        self.financial("refund", attempt_id=payment["attempt_id"])
        self.assertEqual(self.case(case)["open_amount"], 990)
        self.assertFalse(self.case(case)["paid"])
        with sim_time("2026-10-25T10:00:00"):
            self.financial("run")
            self.assertFalse(one(self.con, "SELECT id FROM fin_mail WHERE invoice_id=?", (iid,)))
            self.financial("release", invoice_id=iid)
            self.financial("run")
            draft = one(self.con, "SELECT id FROM fin_mail WHERE invoice_id=? AND status='entwurf'", (iid,))
            self.assertTrue(draft)
            self.financial("dispatch", message_id=draft["id"])
            self.assertEqual(self.case(case)["stage"], 1)



    def day(self, site=ADMIN, start="15:00", end="16:00"):
        from app import studio
        studio.handle(self.con, site, "tariff", dict(name="Nachmittag",kind="day",
                      price=1500,fee=200,open_from=start,open_to=end))

    def test_change_between_passage_and_notice_or_after_notice(self):
        event = self.scan()
        instant = now()
        count = self.count_invoices()
        case = self.act(self.act(self.report(), "ask", event_id=event["id"]),"reply",answer="refused")
        self.assertEqual(self.case(case)["amount"],990)
        with sim_time("2026-10-24T12:05:00"):
            self.day()
        self.reopen()
        with sim_time("2026-10-24T12:10:00"):
            late = self.report(at=instant)
            self.assertEqual(self.case(late)["amount"],0)
            self.assertEqual(self.case(case)["amount"],0)
            with self.assertRaises(AppError):
                self.bill(case)
            self.assertEqual(self.count_invoices(),count)

    def test_delayed_day_fee_never_bills_replacement_rate(self):
        event = self.scan()
        instant = now()
        with sim_time("2026-10-24T12:05:00"):
            self.day()
        with sim_time("2026-10-24T12:10:00"):
            case = self.act(self.act(self.report(at=instant), "ask", event_id=event["id"]),"reply",answer="refused")
            count = self.count_invoices()
            for price in (990,1700):
                with self.assertRaises(AppError):
                    self.bill(case, amount=price)
            self.assertEqual(self.count_invoices(),count)

    def test_delayed_unchanged_daily_bill_and_other_site(self):
        event = self.scan()
        instant = now()
        direct = self.case(self.report())
        with sim_time("2026-10-24T12:05:00"):
            self.day(S2)
        with sim_time("2026-10-24T12:10:00"):
            late = self.report(at=instant)
            self.assertEqual(self.case(late)["amount"],direct["amount"])
            case = self.act(self.act(late, "ask", event_id=event["id"]),"reply",answer="refused")
            count = self.count_invoices()
            self.bill(case)
            self.assertEqual(self.count_invoices(),count+1)
            self.assertEqual(self.sql("SELECT visits FROM contracts WHERE status='consumed'"),0)

    def test_only_one_day_tariff_with_valid_hours_and_fee(self):
        from app import studio
        with sim_time("2026-10-24T11:00:00"):
            self.day(start="12:00",end="13:00")
        self.assertEqual(self.case(self.report())["amount"],0)
        with sim_time("2026-10-24T11:30:00"):
            studio.handle(self.con,ADMIN,"toggle_tariff",dict(id=7))
        self.assertEqual(self.case(self.report(at="2026-10-24T09:59:59Z"))["amount"],0)
        event = self.scan()
        billable = self.report()
        offer = self.case(billable)
        self.assertEqual(offer["amount"],1700)
        self.assertEqual(offer["rate"]["fee"],200)
        self.assertEqual(offer["rate"]["open_from"],"12:00")
        case = self.act(self.act(billable,"ask",event_id=event["id"]),"reply",answer="refused")
        with sim_time("2026-10-24T13:00:00"):
            self.assertEqual(self.case(self.report())["amount"],0)
            result = self.bill(case,amount=1700)
            self.assertEqual(self.sql("SELECT amount FROM fin_invoices WHERE id=?",result["invoice_id"]),1700)

    def test_day_toggle_and_restore_in_same_second_requires_review(self):
        from app import studio
        case = self.act(self.ask(),"reply",answer="refused")
        with sim_time("2026-10-24T12:01:00"):
            for _ in range(2):
                studio.handle(self.con,ADMIN,"toggle_tariff",dict(id=7))
            with self.assertRaises(AppError):
                self.bill(case)
            self.assertEqual(self.case(self.report())["amount"],0)


if __name__ == "__main__":
    unittest.main()
