"""Lastschriftlauf, konkurrierende Zugriffe und vollständige Auszüge ohne externe Partner."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import unittest

from app.common import AppError, SITES, sim_time
from scripts import mandatsprobe330 as probe
from tests import test_listen3221 as base


class Mandate(base.Data):
    def setUp(self):
        self.enterContext(sim_time(probe.CLOCK))
        super().setUp()

    def test_no_active_mandates_needs_no_history_scan(self):
        for site in SITES:
            summary, queries, _, _ = probe.measured_run(self.service,site)
            self.assertEqual((queries,summary["notices"],summary["debits"]),(0,0,0))

    def test_single_lookup_and_measurement_rollback(self):
        for site,count in zip(SITES,(40,400)):
            probe.seed(self.service,site,count)
            before = self.call(site=site)["finance"]
            expected, queries, _, _ = probe.measured_run(self.service,site)
            self.assertEqual(queries,1)
            self.assertEqual(expected["notices"],count*9//10)
            self.assertEqual(before,self.call(site=site)["finance"])
            self.assertEqual(expected,self.call("finance.run",site=site))

    def test_role_and_site_boundaries(self):
        ids = {site:probe.seed(self.service,site,10) for site in SITES}
        for site,other in (SITES,SITES[::-1]):
            original = self.page("mandates",site=site)
            with self.assertRaises(AppError):
                self.call("finance.revoke_mandate",site=other,contract_id=ids[site][1])
            self.assertEqual(original,self.page("mandates",site=site))
        with self.assertRaises(AppError):
            self.call("finance.revoke_mandate",user="mitglied",contract_id=ids["Nord"][1])
        with self.assertRaises(AppError):
            self.page("mandates",site="Sued",user="finanzen")
        self.assertFalse(any(m["contract_id"] in ids["Nord"]
                             for m in self.call(user="mitglied")["finance"]["mandates"]))

    def test_failed_attempt_only_blocks_its_own_invoice(self):
        for site in SITES:
            target = probe.seed(self.service,site,2)[0]
            self.call("finance.rules",site=site,lead=0,first_day=1,second_day=7,final_day=14)
            with sim_time("2027-01-30T09:00"):
                self.call("finance.run",site=site)
                invoices = [i for i in self.call(site=site)["finance"]["invoices"]
                            if i["contract_id"]==target]
                self.assertEqual([(i["period"],i["open"]) for i in invoices],
                                 [("2027-01-30",0),("2026-12-30",probe.PRICE)])
                # Eine ausdrückliche Vorankündigung bleibt auch nach dem Fehlschlag möglich.
                self.call("finance.sepa_notice",site=site,invoice_id=target,version=invoices[1]["version"])
                self.assertEqual(self.call("finance.run",site=site)["debits"],1)
                self.assertEqual(self.call("finance.run",site=site)["debits"],0)
                self.assertEqual(self.page("invoice",site=site,invoice=target)["invoices"][0]["open"],0)

    def test_competing_debit_runs(self):
        self.tokens["leitung2"] = self.service.request("","login",dict(login="admin"))["session"]
        for site in SITES:
            ids = probe.seed(self.service,site,40)
            self.assertEqual(self.call("finance.run",site=site)["notices"],36)
            start = Barrier(2,timeout=30)

            def debit(user):
                with sim_time(probe.DUE):
                    start.wait()
                    return self.call("finance.run",site=site,user=user)["debits"]

            with ThreadPoolExecutor(2) as pool:
                self.assertEqual(sorted(pool.map(debit,("admin","leitung2"))),[0,36])
            with sim_time(probe.DUE):
                attempts = self.call(site=site)["finance"]["attempts"]
            actual = sorted(a["invoice_id"] for a in attempts if a["status"]=="paid" and a["invoice_id"] in ids)
            self.assertEqual(actual,[i for i in ids if i%10])


class Probe(unittest.TestCase):
    def test_both_sites_concurrent_revocation_reissue_and_export(self):
        rows = probe.run(40)
        self.assertEqual([r["site"] for r in rows],list(SITES))
        for r in rows:
            self.assertEqual((r["members"],r["mandates"],r["debits"],r["queries"]),(40,80,36,1))
            self.assertGreaterEqual(r["entries"],76)
