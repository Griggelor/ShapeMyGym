"""Vergleichsstände der Finanzlisten an zwei Arbeitsplätzen mit temporären Daten."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from threading import Event
from tests.ersatz import substitute

from app import db, finance, finanzlisten3221
from app.common import AppError, SITES, sim_time, today
from app.server import Service
from tests import listen3221, test_listen3221 as base


CLOCK = "2026-12-30T09:00"


class Listen(base.Data):
    def setUp(self):
        self.enterContext(sim_time(CLOCK))
        super().setUp()
        self.tokens["leitung2"]=self.service.request("","login",dict(login="admin"))["session"]
        for site in SITES:
            listen3221.seed(self.service,site)

    def test_legacy_and_invalid(self):
        old=self.page("bills",offset=25)
        self.assertNotIn("snapshot",old["page"])
        self.assertNotIn("changed",old["page"])
        for bad in (None,False,0,[],{},"a"*63,"A"*64,"a"*65,"a"*63+"\n"):
            with self.subTest(token=bad), self.assertRaises(AppError):
                self.page("bills",snapshot=bad)
        for kind,params in (("summary",{}),("mandates",{}),("bills",{"offset":25}),
                            ("dunning",{"holdOffset":25})):
            with self.subTest(kind=kind), self.assertRaises(AppError):
                self.page(kind,snapshot="",**params)
        token=self.page("bills",snapshot="")["page"]["snapshot"]
        for user,kind,params in (("mitglied","bills",{}),("technik","payments",{}),
                                 ("finanzen","member",{"member":1}),("finanzen","bills",{"site":"Sued"})):
            with self.assertRaises(AppError) as err:
                self.page(kind,user=user,snapshot=token,**params)
            self.assertEqual(err.exception.status,403)

    def test_selection_and_restart(self):
        page=self.page("bills",snapshot="")["page"]
        self.assertFalse(page["changed"])
        token=page["snapshot"]
        self.assertRegex(token,r"^[0-9a-f]{64}$")
        self.service=Service(self.path)
        self.tokens["admin"]=self.service.request("","login",dict(login="admin"))["session"]
        same=self.page("bills",snapshot=token,offset=25,filter="alle")["page"]
        self.assertEqual(same,dict(page,offset=25))
        for kind,kwargs in (("payments",{}),("bills",dict(site="Sued")),("bills",dict(filter="offen"))):
            other=self.page(kind,snapshot=token,offset=25,**kwargs)["page"]
            self.assertTrue(other["changed"])
            self.assertEqual(other["offset"],0)
            self.assertNotEqual(other["snapshot"],token)
        with sim_time("2026-12-31T00:01"):
            self.assertTrue(self.page("bills",snapshot=token,offset=25)["page"]["changed"])

    def test_equal_totals_and_other_site(self):
        for site,other in (SITES,SITES[::-1]):
            with self.subTest(site=site):
                original=self.page("bills",site=site,snapshot="")
                unaffected=self.page("bills",site=other,snapshot="")["page"]
                target=next(i for i in original["invoices"] if i["open"] and i["initial"])
                self.call("finance.dispute",site=site,user="leitung2",invoice_id=target["id"],
                          version=target["version"])
                actual=self.call(site=site,financeView=base.query("bills",offset=25,
                    snapshot=original["page"]["snapshot"]))["finance"]
                self.assertEqual(actual["summary"],original["summary"])
                self.assertEqual(actual["page"]["total"],original["page"]["total"])
                self.assertNotEqual(actual["invoices"],original["invoices"])
                self.assertTrue(actual["page"]["changed"])
                self.assertEqual(actual["page"]["offset"],0)
                stable=self.page("bills",site=other,snapshot=unaffected["snapshot"],offset=25)
                self.assertEqual(stable["page"],dict(unaffected,offset=25))

    def test_write_inside_read_transaction(self):
        # Den Schreibzugriff exakt zwischen der Summenabfrage und der Seitenauswahl
        # abschließen. Die alte Seite muss vollständig zum alten Stand gehören.
        before=self.call()["finance"]
        original=self.page("payments",snapshot="")["page"]
        reached,release=Event(),Event()
        summary=finanzlisten3221._summary

        def paused(*args):
            result=summary(*args)
            reached.set()
            self.assertTrue(release.wait(15))
            return result

        def read():
            with sim_time(CLOCK):
                return self.page("payments",snapshot=original["snapshot"],offset=25)

        with substitute(finanzlisten3221,"_summary",paused),ThreadPoolExecutor(1) as pool:
            future=pool.submit(read)
            try:
                self.assertTrue(reached.wait(15))
                paid=self.call("finance.pay",user="finanzen",method="card",invoice_id=5)
                self.assertEqual(paid["status"],"paid")
            finally:
                release.set()
            old=future.result(timeout=15)
        self.assertEqual(old["page"],dict(original,offset=25))
        self.assertEqual(old["attempts"],before["attempts"][25:50])
        self.assertEqual(old["summary"],before["summary"])
        changed=self.page("payments",snapshot=original["snapshot"],offset=50)
        self.assertTrue(changed["page"]["changed"])
        self.assertEqual(changed["page"]["offset"],0)
        self.assertEqual(changed["attempts"][0]["id"],paid["attempt_id"])
        self.assertEqual(changed["summary"],self.call()["finance"]["summary"])

    def test_rollback_and_hidden_payment(self):
        first=self.page("payments",snapshot="")
        token=first["page"]["snapshot"]
        with closing(db.connect(self.path)) as conn:
            conn.execute("BEGIN")
            conn.execute("UPDATE fin_attempts SET status='failed' WHERE id=1")
            conn.rollback()
        self.assertEqual(first,self.page("payments",snapshot=token))
        # Nur die älteste sichtbare Bezeichnung ändern. Anzahl, Beträge,
        # Status und Versionen der Belege bleiben dabei gleich.
        with closing(db.connect(self.path)) as conn:
            conn.execute("""UPDATE fin_attempts SET request_id='test:berichtigt' WHERE id=(
                SELECT MIN(a.id) FROM fin_attempts a JOIN fin_invoices i ON i.id=a.invoice_id
                WHERE i.site='Nord' AND a.method='transfer')""")
        new=self.page("payments",snapshot=token,offset=25)
        self.assertTrue(new["page"]["changed"])
        self.assertEqual(new["attempts"],first["attempts"])
        self.assertEqual(new["summary"],first["summary"])

    def test_dunning_resets_both_offsets(self):
        ids=[i["id"] for i in self.call()["finance"]["invoices"] if i["open"]]
        with closing(db.connect(self.path)) as conn:
            conn.executemany("INSERT INTO meta VALUES(?,?)",[(finance.HOLD+str(i),
                json.dumps(dict(reason="Kulanz",until=today()))) for i in ids])
        first=self.page("dunning",snapshot="")["page"]
        def second():
            return self.page("dunning",offset=25,holdOffset=25,snapshot=first["snapshot"])["page"]
        page=second()
        self.assertEqual((page["offset"],page["holds"]["offset"]),(25,25))
        with closing(db.connect(self.path)) as conn:
            conn.execute("UPDATE meta SET value=? WHERE key=?",
                         (json.dumps(dict(reason="Rücksprache",until=today())),finance.HOLD+str(ids[-1])))
        new=second()
        self.assertTrue(new["changed"])
        self.assertEqual((new["offset"],new["holds"]["offset"]),(0,0))

    def test_invoice_and_member(self):
        with closing(db.connect(self.path)) as conn:
            conn.executemany("""INSERT INTO fin_attempts(invoice_id,method,amount,status,created,updated)
              VALUES(5,'card',50,'failed',?,?)""",[(today(),today())]*40)
        invoice=self.page("invoice",invoice=5,snapshot="")["page"]
        member=self.page("member",member=1,snapshot="")["page"]
        self.call("finance.cancel",user="finanzen",invoice_id=5,version=1)
        for old,params in ((invoice,dict(invoice=5)),(member,dict(member=1))):
            self.assertGreater(old["total"],25)
            new=self.page(old["kind"],snapshot=old["snapshot"],offset=25,**params)
            self.assertTrue(new["page"]["changed"])
            self.assertEqual(new["page"]["offset"],0)
            self.assertEqual(new["summary"],self.call()["finance"]["summary"])
