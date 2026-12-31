"""Private Übungsbestände für Teilzahlungen, Vertragsgrenzen und den Monatsabschluss."""
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from app import db, finance, finanz319
from app.common import AppError, SITES, sim_time
from app.server import Service
from scripts import mandatsprobe330
from tests.ersatz import substitute
from tests import test_finanz319

# Standort, Beleg der offenen Tageskarte, Vertrag des Flex-Abos.
CASES = (('Nord', 5, 2), ('Sued', 10, 12))


class Finanzen348(unittest.TestCase):
    # Derselbe echte Dienst und Rückvergleich wie im bestehenden Abnahmelauf.
    setUp = test_finanz319.Finanzen319.setUp
    restart = test_finanz319.Finanzen319.restart
    call = test_finanz319.Finanzen319.call
    view = test_finanz319.Finanzen319.view
    bill = test_finanz319.Finanzen319.bill
    report = test_finanz319.Finanzen319.report
    data = test_finanz319.Finanzen319.data
    closure = test_finanz319.Finanzen319.closure

    def ledger(self, aid):
        with closing(db.connect(self.path)) as conn:
            return [r[0] for r in conn.execute(
                'SELECT amount FROM fin_ledger WHERE attempt_id=? ORDER BY id', (aid,))]

    def test_refund_waits_for_second_attempt_replay_stays_possible(self):
        for site, iid, _ in CASES:
            pay = dict(site=site, invoice_id=iid, method='card')
            first = self.call('finance.pay', amount=351, **pay)['attempt_id']
            other = self.call('finance.start', amount=639, **pay)['attempt_id']
            for state in ('pending', 'unknown'):
                if state == 'unknown':
                    self.call('finance.finish', site=site, attempt_id=other, result=state)
                    self.restart()
                with self.assertRaises(AppError) as error:
                    self.call('finance.refund', site=site, attempt_id=first)
                self.assertEqual(error.exception.code, 'PAYMENT_BUSY')
                bill = self.bill(iid, site=site)
                self.assertEqual((bill['paid'], bill['open'], bill['pending']), (351, 639, True))
                self.assertEqual(self.ledger(first), [-351])
                page = self.service.request(self.sessions['admin'], 'finanz.page',
                                            dict(_site=site, kind='payments', version=1))['finance']
                self.assertTrue(next(i for i in page['invoices'] if i['id'] == iid)['pending'])
            self.call('finance.finish', site=site, attempt_id=other, result='failed')
            refund = self.call('finance.refund', site=site, attempt_id=first)
            self.assertEqual(refund['status'], 'refunded')
            self.call('finance.release', site=site, invoice_id=iid)
            self.call('finance.start', **pay)
            self.assertEqual(self.call('finance.refund', site=site, attempt_id=first), refund)
            self.assertEqual(self.call('finance.finish', site=site, attempt_id=first, result='paid'), refund)
            self.assertEqual(self.ledger(first), [-351, 351])

    def test_fee_repeated_with_and_without_explicit_value(self):
        for site, iid, _ in CASES:
            data = dict(site=site, invoice_id=iid, amount=351, method='card', request_id='fee-'+site)
            first = self.call('finance.pay', **data, fee=17)
            self.restart()
            aid = first['attempt_id']
            for op, args in [('finance.pay', data), ('finance.finish', dict(
                    site=site, attempt_id=aid, result='paid'))]:
                self.assertEqual(self.call(op, **args, fee='17'), first)
                self.assertEqual(self.call(op, **args), first)
                for fee in (0, 25):
                    with self.assertRaises(AppError) as err:
                        self.call(op, **args, fee=fee)
                    self.assertEqual((err.exception.status, err.exception.field), (409, 'fee'))
            self.assertEqual(self.ledger(aid), [-351])
            self.assertEqual(self.call('finance.export', site=site)['fees'], 17)
            self.call('finance.refund', site=site, attempt_id=aid)
            self.assertRaises(AppError, self.call, 'finance.pay', **data, fee=25)
            self.assertEqual(self.call('finance.pay', **data)['status'], 'refunded')

    def test_mandate_last_day_revoke_and_follow_on(self):
        for site, _, cid in CASES:
            change = self.call('studio.change', site=site, id=cid, action='cancel', confirm='yes')
            self.assertEqual(change['end'], '2026-04-14')
            successor = self.call('studio.contract', site=site, member_id=cid, tariff_id=cid,
                                  request_id='next-'+site, start='2026-04-15', confirm='yes')['id']
            with sim_time('2026-04-14T23:59:59'):
                self.assertTrue(self.call('finance.mandate', site=site, contract_id=successor)['active'])
                self.assertTrue(self.call('finance.mandate', site=site, contract_id=cid)['active'])
            with sim_time('2026-04-15T00:00:00'):
                self.assertFalse(self.call('finance.revoke_mandate', site=site, contract_id=cid)['active'])
                self.assertRaises(AppError, self.call, 'finance.mandate', site=site, contract_id=cid)
                self.call('finance.run', site=site)
                view = self.view(site=site)
                self.assertTrue(any(i['contract_id'] == successor and i['announced'] for i in view['invoices']))
                self.assertFalse(any(m['contract_id'] == cid and not m['revoked'] for m in view['mandates']))
                self.assertFalse(any(i['contract_id'] == cid and i['announced'] for i in view['invoices']))
                # Alte Forderungen bleiben unabhängig vom neuen Mandat einzeln begleichbar.
                old = next(i for i in view['invoices'] if i['contract_id'] == cid and i['initial'])
                self.assertEqual(self.call('finance.pay', site=site, invoice_id=old['id'],
                                           method='card')['status'], 'paid')

    def refund(self, site, iid, payment, refund):
        with sim_time(payment):
            aid = self.call('finance.pay', site=site, invoice_id=iid, method='card')['attempt_id']
            self.call('finance.cancel', site=site, invoice_id=iid)
        with sim_time(refund):
            self.call('finance.refund', site=site, attempt_id=aid)
        return aid

    def reject_close(self, site, iid, aid):
        with sim_time('2026-04-04T12:00'):
            report = self.report(site=site)
            self.assertIn(dict(invoice=iid, attempt=aid, reason='chronology'), report['issues'])
            self.assertRaises(AppError, self.call, 'finanz.close', site=site, **self.closure(site=site))
            self.assertEqual(self.report(site=site)['revision'], 0)

    def test_refund_before_payment(self):
        for site, iid, _ in CASES:
            aid = self.refund(site, iid, '2026-03-18T12:00', '2026-03-17T12:00')
            self.reject_close(site, iid, aid)

    def test_refund_before_payment_across_month_boundary(self):
        for site, iid, _ in CASES:
            aid = self.refund(site, iid, '2026-04-01T00:00', '2026-03-31T23:59:59')
            self.reject_close(site, iid, aid)

    def test_return_before_payment(self):
        for site, _, cid in CASES:
            iid = next(i['id'] for i in self.view(site=site)['invoices'] if i['contract_id'] == cid)
            with sim_time('2026-03-18T12:00'):
                self.call('finance.rules', site=site, lead=0, first_day=1, second_day=7, final_day=14)
                self.call('finance.mandate', site=site, contract_id=cid)
                self.call('finance.sepa_notice', site=site, invoice_id=iid)
                aid = self.call('finance.pay', site=site, invoice_id=iid, method='sepa')['attempt_id']
            with sim_time('2026-03-17T12:00'):
                self.call('finance.return', site=site, attempt_id=aid)
            self.reject_close(site, iid, aid)

    def test_journal_order_breaks_ties_in_same_second(self):
        for site, iid, _ in CASES:
            stamp = '2026-03-18T12:00'
            aid = self.refund(site, iid, stamp, stamp)
            self.assertEqual(self.report(site=site)['issueCount'], 0)
            with closing(db.connect(self.path)) as conn:
                conn.execute("""UPDATE fin_ledger SET id=(SELECT MAX(id)+1 FROM fin_ledger)
                    WHERE attempt_id=? AND code='Zahlung'""", (aid,))
            self.reject_close(site, iid, aid)

    def test_intermonth_refund(self):
        for site, iid, _ in CASES:
            self.refund(site, iid, '2026-03-31T23:59:59', '2026-04-01T00:00')
            with sim_time('2026-05-01T12:00'):
                for month, expected in [('2026-03', 0), ('2026-04', 990)]:
                    data = self.closure(site=site, month=month)
                    closed = self.call('finanz.close', site=site, **data)
                    self.assertEqual(closed['sums']['erstattung'], expected)

    def test_month_reads_allow_other_site_write_close_still_reserves_writer(self):
        original = finanz319._month
        with sim_time('2026-04-04T12:00'), closing(db.connect(self.path)) as writer:
            body = self.closure()
            writer.execute('PRAGMA busy_timeout=0')
            def inspect(conn, site, month):
                self.assertTrue(conn.in_transaction)
                with writer:
                    if op == 'finanz.close':
                        with self.assertRaises(sqlite3.OperationalError):
                            writer.execute('BEGIN IMMEDIATE')
                    else:
                        writer.execute('BEGIN IMMEDIATE')
                        finance.handle(writer, dict(site='Sued', role='admin', user='admin'),
                                       'pay', dict(invoice_id=10, amount=100, method='card'))
                return original(conn, site, month)
            with substitute(finanz319, '_month', inspect):
                for op in ('finanz.summary', 'finanz.compare', 'finanz.close'):
                    fields = {k:v for k,v in body.items() if k in finanz319._FORMAT[op]}
                    self.call(op, **fields)
            self.assertEqual(self.bill(10, site='Sued')['paid'], 200)
            self.assertEqual(self.report()['revision'], 1)

    def test_grouped_month_scale(self):
        samples = []
        for n in (500, 1000):
            with TemporaryDirectory() as folder, sim_time(mandatsprobe330.CLOCK):
                service = Service(Path(folder)/'probe.sqlite')
                for site in SITES:
                    mandatsprobe330.seed(service, site, n)
                current = {}
                with closing(db.connect(service.path)) as conn:
                    for site in SITES:
                        steps = 0
                        def count():
                            nonlocal steps
                            steps += 1000
                            return 0
                        conn.set_progress_handler(count, 1000)
                        info, records, _ = finanz319._month(conn, site, '2026-12')
                        conn.set_progress_handler(None, 0)
                        self.assertEqual((len(records), info['issueCount']), (n+10, 0))
                        self.assertEqual(info['sums']['closing'], 5480+n*mandatsprobe330.PRICE)
                        current[site] = steps
                samples.append(current)
        for site in SITES:
            self.assertGreater(samples[0][site], 0)
            self.assertLessEqual(samples[1][site], 3*samples[0][site])
