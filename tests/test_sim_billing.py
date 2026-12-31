"""Echte Belege, Zahlungen, Rückgaben und Mahnentwürfe auf Wegwerf-Spielständen."""
import json
import tempfile
import unittest
from contextlib import closing, contextmanager
from datetime import date, timedelta
from pathlib import Path

from app import db, finance, providers, sim_actions, sim_billing, simulator, studio
from app.common import AppError, SITES, now, one, rows, sim_time


class Spielbeitraege(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "spiel-1.sqlite3"
        self.start = date(2028, 1, 31)
        with sim_time(f"{self.start}T08:30"):
            db.setup(self.path, simulator=True)
        self.conn = db.connect(self.path)
        self.addCleanup(lambda: self.conn.close())
        self.ctx = dict(user="admin", role="admin", site="Nord", member_id=None, demo=True)
        self.state = dict(day=1, seed=111, returnRate=0, pilot=True)
        self.trace = []

    def emit(self, kind, data):
        self.trace.append((kind, data))

    @contextmanager
    def at(self, day):
        time = "T08:30" if day == 1 else "T00:00"
        stamp = f"{self.start + timedelta(days=day-1)}{time}"
        with self.conn, sim_time(stamp):
            self.conn.execute("BEGIN IMMEDIATE")
            yield

    def advance(self, day):
        with self.at(day):
            self.state["day"] = day
            stamp = now()
            sim_billing.daily(self.conn, self.ctx, self.state, self.emit)
            self.assertEqual(stamp, now())
            simulator.write(self.conn, "probe."+self.ctx["site"], self.state)
        return self.state["billing"]

    def subset(self, kind):
        return [data for key, data in self.trace if key == "billing."+kind]

    def ledger(self, iid):
        return [tuple(x) for x in self.conn.execute(
            "SELECT code,amount,attempt_id FROM fin_ledger WHERE invoice_id=? ORDER BY id", (iid,))]

    def messages(self, iid):
        return rows(self.conn, "SELECT * FROM fin_mail WHERE invoice_id=? ORDER BY id", (iid,))

    def test_isolated_both_sites_restart_repeated_day_and_trace_allowlist(self):
        for site in SITES:
            self.ctx["site"] = site
            self.state.pop("billing", None)
            self.trace.clear()
            first = self.advance(1)
            iid, aid = first["pilotInvoice"], first["pilotAttempt"]
            self.assertEqual(self.ledger(iid), [("Erstbeitrag",4490,None), ("Zahlung",-4490,aid)])
            self.assertEqual(first["queue"], [dict(return_day=2, attempt_id=aid)])
            self.assertEqual(finance.rules(self.conn,site)["lead"],14)
            notice = self.messages(iid)[0]
            self.assertEqual((notice["created"],notice["planned"],notice["status"]),
                             ("2028-01-17T08:00:00Z", "2028-01-31", "ausgeführt"))
            self.assertEqual(one(self.conn,"SELECT updated FROM fin_attempts WHERE id=?",(aid,))["updated"],
                             "2028-01-31T07:30:00Z")
            self.conn.close()
            self.conn = db.connect(self.path)
            self.state = simulator.read(self.conn,"probe."+site)
            self.assertEqual(self.advance(1),first)
            self.advance(2)
            self.advance(2)
            self.advance(3)
            self.assertEqual(self.ledger(iid)[-1],("Rücklastschrift",4490,aid))
            self.assertEqual(len(self.ledger(iid)),3)
            self.assertFalse(finance.is_paid(self.conn,first["pilotContract"]))
            self.assertEqual(self.messages(iid)[1]["status"],"entwurf")
            self.assertEqual([x["stage"] for x in self.subset("draft") if x["pilot"]], [1])
            self.assertEqual(len(self.subset("return")),1)
            for _, data in self.trace:
                self.assertTrue(all(type(v) is int for v in data.values()))
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM members WHERE name='Musterfall SEPA'").fetchone()[0],2)

    def test_reminders_keep_manual_approval_and_exact_open_amounts(self):
        iid = self.advance(1)["pilotInvoice"]
        for day in range(2, 8):
            self.advance(day)
        self.assertEqual(len(self.messages(iid)), 2)
        for day, stage in ((7,1), (8,2), (15,3)):
            self.advance(day)
            m = self.messages(iid)[-1]
            self.assertEqual((m["status"], m["stage"]), ("entwurf",stage))
            with self.at(day):
                if stage < 3:
                    finance.handle(self.conn,self.ctx,"dispatch",dict(message_id=m["id"]))
                else:
                    finance.handle(self.conn,self.ctx,"pay",dict(invoice_id=iid,amount=2000,method="card"))
                    with self.assertRaises(AppError):
                        finance.handle(self.conn,self.ctx,"dispatch",dict(message_id=m["id"]))
            if stage==2:
                for n in range(9,15):
                    self.advance(n)
                self.assertEqual(len(self.messages(iid)),3)
        self.advance(16)
        self.assertEqual(self.messages(iid)[-1]["amount"],2490)
        self.assertFalse(self.subset("settled"))
        with self.at(16):
            finance.handle(self.conn,self.ctx,"pay",dict(invoice_id=iid,method="paypal"))
        self.advance(17)
        self.assertEqual(len(self.subset("settled")),1)
        self.assertEqual(self.subset("settled")[0]["invoice_id"],iid)
        self.assertEqual(sum(r[1] for r in self.ledger(iid)),0)
        self.assertEqual([m["status"] for m in self.messages(iid)],
                         ["ausgeführt","Testpostfach","Testpostfach","storniert","storniert"])

    def test_disputed_manual_return_cannot_be_duplicated_or_chased(self):
        b = self.advance(1)
        iid = b["pilotInvoice"]
        with self.at(1):
            finance.handle(self.conn,self.ctx,"return",dict(attempt_id=b["pilotAttempt"]))
            finance.handle(self.conn,self.ctx,"dispute",dict(invoice_id=iid))
        self.advance(2)
        self.assertEqual(self.subset("skipped")[0]["code"],"ALREADY_CLOSED")
        self.assertEqual(len(self.ledger(iid)),3)
        self.assertEqual(len(self.messages(iid)),1)
        self.assertFalse(b["queue"])
        with self.at(2):
            finance.handle(self.conn,self.ctx,"dispute",dict(invoice_id=iid))
        self.advance(3)
        self.assertEqual(self.messages(iid)[1]["stage"],1)

    def test_late_provider_response_and_recovery_without_duplicate(self):
        b = self.advance(1)
        iid = b["pilotInvoice"]
        original = finance.handle
        def error_after_return(conn, ctx, op, data):
            result = original(conn,ctx,op,data)
            if op=="return":
                raise AppError("GEHEIM-Prüfmarker")
            return result
        try:
            finance.handle = error_after_return
            self.advance(2)
        finally:
            finance.handle = original
        self.assertEqual(len(self.ledger(iid)),2)
        self.assertEqual(len(b["queue"]),1)
        self.assertEqual(self.subset("skipped")[0]["code"],"RETURN_RETRY")
        self.assertNotIn("GEHEIM",json.dumps(self.trace))
        self.advance(3)
        self.assertFalse(b["queue"])
        self.assertEqual(len(self.ledger(iid)),3)
        self.assertEqual(self.messages(iid)[1]["status"],"entwurf")

    def test_real_followup_leap_year_rates_and_revocation(self):
        for site, rate in zip(SITES,(0,100)):
            self.ctx["site"] = site
            self.trace.clear()
            self.state = dict(seed=111,returnRate=rate,pilot=False)
            with self.at(1):
                for active in (False,True):
                    c = sim_actions.perform(self.conn,self.ctx,"new",dict(kind="monthly"),{})
                    cid = c["contract_id"]
                    self.assertFalse(sim_billing.enroll(self.conn,self.ctx,cid,self.emit))
                    sim_actions.perform(self.conn,self.ctx,"pay",dict(contract_id=cid),{})
                    self.assertTrue(sim_billing.enroll(self.conn,self.ctx,cid,self.emit))
                    if not active:
                        finance.handle(self.conn,self.ctx,"revoke_mandate",dict(contract_id=cid))
                    self.assertFalse(sim_billing.enroll(self.conn,self.ctx,cid,self.emit))
            for day in range(1,34):
                b = self.advance(day)
            self.assertEqual((b["debits"],b["returns"]),(1,int(rate==100)))
            self.assertFalse(b["pilotInvoice"])
            self.assertEqual(self.subset("debit")[0]["contract_id"],cid)
            iid=self.subset("debit")[0]["invoice_id"]
            self.assertEqual(self.messages(iid)[0]["planned"],"2028-02-29")
            self.assertEqual(self.ledger(iid)[0],("Folgebeitrag",3490,None))
            self.assertEqual(sum(x[1] for x in self.ledger(iid)),3490 if rate else 0)
            if rate:
                self.assertIn(self.subset("scheduled")[0]["return_day"], (31,32,33))
                self.assertEqual(self.messages(iid)[1]["status"],"entwurf")

    def test_disabled_pilot_then_no_tariff_and_modified_rules(self):
        self.state["pilot"]=False
        self.assertEqual(self.advance(1)["debits"],0)
        self.state["pilot"]=True
        with self.at(1):
            for tid in (1,2):
                studio.handle(self.conn,self.ctx,"toggle_tariff",dict(id=tid))
        self.advance(2)
        self.assertEqual(self.subset("skipped"),[dict(code="NO_TARIFF",pilot=1)])
        with self.at(2):
            studio.handle(self.conn,self.ctx,"toggle_tariff",dict(id=1))
            finance.handle(self.conn,self.ctx,"rules",dict(lead=0,first_day=2,second_day=4,final_day=6))
        iid = self.advance(3)["pilotInvoice"]
        self.assertEqual(self.ledger(iid)[0][1],6480)
        self.advance(4)
        self.assertEqual(len(self.messages(iid)),1)
        self.advance(5)
        self.assertEqual(self.messages(iid)[-1]["stage"],1)

    def test_invalid_activation_or_foreign_slot_blocked(self):
        with self.assertRaises(AppError):
            sim_billing.daily(self.conn,self.ctx,self.state,self.emit)
        with self.at(1):
            for patch in (dict(demo=False),dict(role="finance"),dict(user="technik"),dict(site="Bonn")):
                with self.assertRaises(AppError):
                    sim_billing.daily(self.conn,dict(self.ctx,**patch),self.state,self.emit)
            for patch in (dict(day=0),dict(seed=0),dict(returnRate=101),dict(returnRate=True),dict(pilot=1)):
                with self.assertRaises(AppError):
                    sim_billing.daily(self.conn,self.ctx,dict(self.state,**patch),self.emit)
        self.advance(1)
        with self.at(2), self.assertRaises(AppError):
            sim_billing.daily(self.conn,dict(self.ctx,site="Sued"),self.state,self.emit)
        plain = self.path.with_name("demo.sqlite3")
        db.setup(plain)
        with closing(db.connect(plain)) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            with self.assertRaises(AppError):
                sim_billing.daily(conn,self.ctx,self.state,self.emit)

    def test_unknown_debit_held_until_manual_resolution_via_local_process(self):
        class Offline:
            def exchange(self, request):
                raise OSError("GEHEIM-Prüfmarker")
        with providers.use(Offline(), self.ctx["site"], self.emit):
            b = self.advance(1)
            iid = b["pilotInvoice"]
            attempt = one(self.conn,"SELECT id,status FROM fin_attempts WHERE invoice_id=?",(iid,))
            self.assertEqual(attempt["status"],"unknown")
            self.assertEqual(b["debits"],0)
            self.assertFalse(b["queue"])
            self.advance(2)
            self.assertEqual(len(self.messages(iid)),1)
        with closing(providers.Backend()) as backend, providers.use(backend,self.ctx["site"],self.emit):
            with self.at(2):
                result = finance.handle(self.conn,self.ctx,"finish",
                                        dict(attempt_id=attempt["id"],result="paid"))
                self.assertEqual(result["status"],"paid")
            self.advance(3)
            self.assertEqual(b["queue"],[dict(return_day=4,attempt_id=attempt["id"])])
            self.advance(4)
            self.assertEqual(self.messages(iid)[1]["status"],"entwurf")
            self.assertEqual([d["status"] for k,d in self.trace if k=="provider" and d["op"] in ("start","finish","return")],
                             ["offline","paid","returned"])
            self.assertEqual((b["debits"],b["returns"]),(1,1))
            self.assertNotIn("GEHEIM",json.dumps(self.trace))

    def test_retry_plan_once_per_day_preserves_original_terms(self):
        calls = []
        original = providers.return_delay
        def offline(*args):
            calls.append(args)
            if len(calls) <= 2:
                raise AppError("GEHEIM-Prüfmarker")
            return original(*args)
        try:
            providers.return_delay = offline
            b = self.advance(1)
            self.state.update(seed=777,returnRate=100,pilot=False)
            self.advance(1)
            self.advance(2)
            self.advance(2)
            self.assertEqual(len(b["planning"]),1)
            self.assertFalse(b["queue"])
            self.assertEqual(b["returns"],0)
            self.advance(3)
        finally:
            providers.return_delay = original
        self.assertEqual(calls, [("Nord",111,1,0,True)] * 3)
        self.assertFalse(b["planning"] or b["queue"])
        self.assertEqual((b["debits"],b["returns"]),(1,1))
        self.assertEqual(self.subset("scheduled")[0]["return_day"],2)
        self.assertEqual(self.messages(b["pilotInvoice"])[1]["status"],"entwurf")
        self.assertEqual([x["code"] for x in self.subset("skipped")],["PLAN_RETRY"]*2)
        self.assertNotIn("GEHEIM",json.dumps(self.trace))

    def test_db_failure_rollback_and_new_start(self):
        def broken(kind, data):
            if kind=="billing.debit":
                raise OSError("Datenträger voll")
        with self.assertRaises(OSError), self.at(1):
            sim_billing.daily(self.conn,self.ctx,dict(self.state),broken)
        self.assertFalse(one(self.conn,"SELECT id FROM members WHERE name='Musterfall SEPA'"))
        self.assertTrue(self.advance(1)["pilotInvoice"])
        self.assertEqual(len(self.subset("debit")),1)


if __name__ == "__main__":
    unittest.main()
