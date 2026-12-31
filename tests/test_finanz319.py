"""Nebenbuch und Mahnsteuerung über denselben transaktionalen Dienst wie die lokale UI."""
import concurrent.futures
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest

from app import db, finance, mollie_journal, studio
from app.common import AppError, one, sim_time
from app.server import Service


class Finanzen319(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.path = Path(td.name) / 'Übung 319.sqlite'
        self.enterContext(sim_time('2026-03-15T12:23'))
        self.restart()
        self.unpaid, self.flex = 5, 2

    def restart(self):
        self.service = Service(self.path)
        self.sessions = {login: self.service.request(None,'login',dict(login=login))['session']
                         for login in ('admin','service','technik','finanzen','mitglied')}

    def call(self, op, user='admin', site='Nord', **body):
        if op.startswith('finanz.'):
            body.setdefault('site', site)
        return self.service.request(self.sessions[user], op, dict(_site=site, **body))

    def view(self, **kw):
        return self.call('state', **kw)['finance']

    def bill(self, i=5, **kw):
        return next(b for b in self.view(**kw)['invoices'] if b['id'] == i)

    def report(self, month='2026-03', **kw):
        return self.call('finanz.summary', month=month, **kw)

    def data(self, **kw):
        r = self.report(**kw)
        request = dict(month=r['month'], digest=r['digest'])
        raw = self.call('finanz.export', **request, site=r['site'])['csv']
        return dict(**request, csv=raw)

    def closure(self, **kw):
        data = self.data(**kw)
        result = self.call('finanz.compare', **data, site=kw.get('site','Nord'))
        self.assertEqual(result['report']['abweichungen'], 0)
        return dict(**data, source=result['source'], confirmed=True, revision=self.report(**kw)['revision'])

    def manual(self, **kw):
        body = dict(invoice_id=self.unpaid, version=1, reference='KASSE-000001',
                    amount=351, method='cash', confirmed=True)
        return self.call('finanz.manual', **{**body, **kw})

    def hold(self, **kw):
        data = dict(invoice_id=self.flex, version=self.bill(self.flex)['version'],
                    reason='Rücksprache', until='2026-03-18')
        return self.call('finanz.hold', **{**data, **kw})

    def test_rights_and_explicit_site(self):
        args = self.closure()
        for user in ('mitglied','service','technik'):
            for op in ('summary','export','compare','close','hold','manual','refund'):
                with self.subTest(user=user, op=op), self.assertRaises(AppError) as err:
                    self.call('finanz.'+op, user=user)
                self.assertEqual(err.exception.status,403)
        self.assertEqual(self.report(user='finanzen')['count'],10)
        self.assertRaises(AppError, self.report, user='finanzen',site='Sued')
        self.assertRaises(AppError, self.manual, site='Sued')
        self.assertRaises(AppError, self.hold, site='Sued')
        self.assertRaises(AppError, self.service.request,self.sessions['admin'],'finanz.summary',
                          dict(_site='Sued', site='Nord', month='2026-03'))
        with sim_time('2026-04-04T20:00'):
            self.assertRaises(AppError, self.call,'finanz.close',user='finanzen',**args)
            self.assertRaises(AppError, self.call,'finanz.close',site='Sued',**args)
            self.call('finanz.close',**args)
            self.assertEqual(self.report(site='Sued')['history'],[])

    def test_format_guards(self):
        for month in ('2026-3','0000-00','2026-13','2026-04',None,1,[],{}):
            self.assertRaises(AppError,self.report,month=month)
        self.assertRaises(AppError,self.report,x='frei')
        self.assertRaises(AppError,self.call,'finanz.missing')
        self.assertEqual(self.report('2026-02')['count'],0)
        self.assertRaises(AppError,self.call,'finanz.compare',**self.data(month='2026-02'))

    def test_separate_locations_and_export(self):
        first,second = self.data(),self.data(site='Sued')
        self.assertNotEqual(first['digest'],second['digest'])
        self.assertIn('RE-00001',first['csv'])
        self.assertNotIn('RE-00001',second['csv'])
        self.assertNotIn('Neumann',first['csv'])
        self.assertNotIn('Sued',first['csv'])
        result = self.call('finanz.compare', **first)
        self.assertEqual(result['report']['shapemygym']['saldo_cent'],5480)
        self.assertEqual(result['report']['shapemygym']['anzahl'],10)
        self.assertEqual(self.report()['sums']['rueckbuchung'],4490)
        self.assertEqual(self.report()['sums']['net'],21950)

    def test_invalid_csv_does_not_echo_identifiers(self):
        data = self.data()
        raw = data['csv']
        for original,replacement in [('Nord','Sued'), ('2026-03-15','2026-03-32'),
                         ('2026-03-15','2026-04-15'),('J1;','=Niemand'),('J1;','J2;'),
                         ('6480','-6480'),('EUR','USD'), (';0;EUR',';1;EUR'),('standort','SECRET')]:
            with self.subTest(replacement=replacement),self.assertRaises(AppError) as err:
                self.call('finanz.compare', **{**data,'csv':raw.replace(original,replacement,1)})
            self.assertNotIn('Niemand',str(err.exception))
            self.assertNotIn('SECRET',str(err.exception))
        for value in (None, '', 1, 'ü'*500001):
            self.assertRaises(AppError,self.call,'finanz.compare',**{**data,'csv':value})

    def test_diff_even_with_equal_sums(self):
        data = self.data()
        raw = data['csv'].replace('J1;','TEMP;').replace('J2;','J1;').replace('TEMP;','J2;')
        data['csv'] = raw
        check = self.call('finanz.compare', **data)
        self.assertEqual(check['report']['abweichungen'],2)
        self.assertEqual(check['report']['differenz']['saldo_cent'],0)
        self.assertIn('vorgang',check['report']['details'][0]['felder'])
        with sim_time('2026-04-01T00:00'):
            self.assertRaises(AppError,self.call,'finanz.close',**data,source=check['source'],
                              confirmed=True,revision=0)
        self.assertEqual(self.report()['history'],[])

    def test_missing_and_additional_entries_without_leakage(self):
        data = self.data()
        data['csv'] = data['csv'].replace('J1;','Anonym_001;')
        check = self.call('finanz.compare', **data)
        self.assertEqual(check['report']['gruende'],dict(fehlt_shapemygym=1,fehlt_virtuagym=1,unterschiedlich=0))
        self.assertNotIn('Anonym_001',str(check))
        with closing(db.connect(self.path)) as conn:
            self.assertFalse(one(conn,"SELECT 1 FROM audit WHERE detail LIKE '%Anonym%'"))
            self.assertFalse(one(conn,"SELECT 1 FROM meta WHERE value LIKE '%Anonym%'"))

    def test_recheck_source_month_version_and_human_confirmation(self):
        data = self.closure()
        self.assertRaises(AppError,self.call,'finanz.close',**data)
        with sim_time('2026-04-01T00:00'):
            for changes in (dict(confirmed=1),dict(confirmed=False),dict(source='a'*64),
                            dict(csv=data['csv'].replace('\r\n','\n')),dict(revision=False),dict(revision=1)):
                self.assertRaises(AppError,self.call,'finanz.close',**{**data,**changes})
            answer = self.call('finanz.close', **data)
            self.assertEqual(answer['revision'],1)
            self.assertRaises(AppError,self.call,'finanz.close',**data)
            self.assertRaises(AppError,self.call,'finanz.close',**self.closure())
            self.restart()
            self.assertEqual(self.report()['history'],[answer])

    def test_revision_on_late_bookings_and_stale_preview(self):
        old = self.closure()
        with sim_time('2026-04-01T00:00'):
            first = self.call('finanz.close', **old)
        self.manual()
        self.assertEqual(self.report()['state'],'changed')
        with sim_time('2026-04-02T00:00'):
            self.assertRaises(AppError,self.call,'finanz.close',**old)
            second = self.call('finanz.close',**self.closure())
            self.assertEqual(self.report()['history'],[second,first])
            self.assertEqual(second['sums']['closing'],5129)

    def test_concurrent_close_writes_one_version(self):
        body = self.closure()
        def finish(_):
            with sim_time('2026-04-04T20:00'):
                try:
                    return self.call('finanz.close',**body)['revision']
                except AppError as exc:
                    return exc.code
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(finish,range(4)))
        self.assertEqual(results.count(1),1)
        self.assertEqual(results.count('FIN_STALE'),3)
        self.assertEqual(self.report()['revision'],1)

    def test_month_cutoff_and_carry_in_berlin(self):
        with sim_time('2026-03-31T23:59'):
            self.manual(amount=300)
        with sim_time('2026-04-01T00:00'):
            self.manual(amount=400,method='transfer',reference='BANK-000002',version=2)
            march,april = self.report(),self.report('2026-04')
            self.assertEqual(march['sums']['closing'],5180)
            self.assertEqual(april['sums']['opening'],5180)
            self.assertEqual(april['sums']['closing'],4780)
            self.assertEqual(april['sums']['manual'],400)
            self.assertEqual(self.data(month='2026-04')['csv'].count('2026-04-01'),1)

    def test_later_refund_does_not_rewrite_old_payment_or_fees(self):
        aid = self.call('finance.pay',invoice_id=5,method='card',fee=30)['attempt_id']
        march = self.report()
        with sim_time('2026-04-01T00:00'):
            self.call('finanz.close',**self.closure())
            self.call('finance.refund',attempt_id=aid)
            self.assertEqual(self.report()['sums'],march['sums'])
            self.assertEqual(self.report()['state'],'closed')
            april = self.report('2026-04')['sums']
            self.assertEqual(april['erstattung'],990)
            self.assertEqual(april['fees'],0)
            self.assertEqual(april['net'],-990)
            self.assertEqual(march['sums']['afterFees'],march['sums']['net']-30)

    def test_partial_refund_chargeback_and_reversal(self):
        aid = self.call('finance.pay',invoice_id=5,method='card',fee=17)['attempt_id']
        ctx = dict(role='finance',site='Nord',user='finanzen')
        with closing(db.connect(self.path)) as conn, conn:
            conn.execute('BEGIN IMMEDIATE')
            mollie_journal.record(conn,ctx,aid,{},dict(chb_1=150,re_1=200))
            mollie_journal.record(conn,ctx,aid,dict(chb_1=150,re_1=200),dict(chb_1=-150,re_1=200))
        r = self.report()
        self.assertEqual(r['sums']['aufhebung'],150)
        self.assertEqual(r['sums']['rueckbuchung'],4640)
        self.assertEqual(r['sums']['erstattung'],200)
        self.assertEqual(r['sums']['fees'],17)
        self.assertEqual(r['sums']['closing'],4690)
        self.assertEqual(r['issues'],[dict(invoice=5,reason='review')])

    def test_credit_is_not_a_refund(self):
        self.call('finance.cancel',invoice_id=1)
        z = self.report()['sums']
        self.assertEqual(z['credit'],6480)
        self.assertEqual(z['unpaid'],5480)
        self.assertEqual(z['gutschrift'],6480)
        self.assertEqual(z['erstattung'],0)
        self.assertEqual(z['closing'],-1000)
        self.call('finance.refund',attempt_id=1)
        self.assertEqual(self.report()['sums']['credit'],0)
        self.assertEqual(self.report()['sums']['erstattung'],6480)

    def test_unsettled_payment_blocks_archive_but_unpaid_alone_does_not(self):
        aid=self.call('finance.start',invoice_id=5,method='card')['attempt_id']
        self.assertEqual(self.report()['issues'][0]['reason'],'pending')
        self.call('finance.finish',attempt_id=aid,result='unknown')
        self.assertEqual(self.report()['issues'][0]['reason'],'unknown')
        self.assertRaises(AppError,self.manual,version=self.bill()['version'])
        with sim_time('2026-04-01T00:00'):
            preview = self.closure()
            self.assertRaises(AppError,self.call,'finanz.close',**preview)
            self.call('finance.finish',attempt_id=aid,result='failed')
            self.assertEqual(self.report()['issueCount'],0)
            self.assertEqual(self.call('finanz.close',**self.closure())['sums']['unpaid'],5480)

    def test_dispute_or_ledger_corruption_prevents_closing(self):
        self.call('finance.dispute',invoice_id=5)
        self.assertEqual(self.report()['issues'][0]['reason'],'dispute')
        self.call('finance.dispute',invoice_id=5)
        with closing(db.connect(self.path)) as conn:
            conn.execute('UPDATE fin_invoices SET paid=100 WHERE id=5')
        self.assertEqual(self.report()['issues'][0]['reason'],'balance')
        with sim_time('2026-04-01T00:00'):
            self.assertRaises(AppError,self.call,'finanz.close',**self.closure())
        with closing(db.connect(self.path)) as conn:
            conn.execute("UPDATE fin_ledger SET code='Fremd' WHERE id=1")
        self.assertRaises(AppError,self.report)

    def test_attempt_disagrees_with_ledger(self):
        with closing(db.connect(self.path)) as conn:
            conn.execute("UPDATE fin_attempts SET status='failed' WHERE id=1")
        self.assertEqual(self.report()['issues'],[dict(invoice=1,attempt=1,reason='amount')])

    def test_manual_rolls_back_if_audit_is_unavailable(self):
        self.hold(invoice_id=5,version=1)
        with closing(db.connect(self.path)) as conn:
            conn.execute("""CREATE TRIGGER stop_manual BEFORE INSERT ON audit
                WHEN NEW.action='finanz.manual' BEGIN SELECT RAISE(ABORT,'STOP'); END""")
            self.assertRaises(sqlite3.IntegrityError,self.manual,amount=990,version=2)
            self.assertEqual(self.bill()['version'],2)
            self.assertTrue(self.bill()['hold'])
            self.assertEqual(self.report()['sums']['manual'],0)
            conn.execute('DROP TRIGGER stop_manual')
        self.assertFalse(self.manual(amount=990,version=2)['duplicate'])
        self.assertEqual(self.bill()['open'],0)

    def test_manual_duplicate_after_restart_conflicts_and_reversal(self):
        first=self.manual(user='finanzen')
        self.restart()
        self.assertTrue(self.manual(reference='kasse-000001')['duplicate'])
        self.assertEqual(self.bill()['open'],639)
        for changes in (dict(amount=300), dict(method='transfer'),dict(invoice_id=2)):
            self.assertRaises(AppError,self.manual,**changes)
        self.assertEqual(self.view()['summary']['manual'],351)
        self.assertEqual(self.view()['summary']['provider'],21950)
        self.assertIn(';Bar;-351;0;EUR;Manuell',self.call('finance.export')['csv'])
        self.assertEqual(self.view()['attempts'][0]['reference'],'KASSE-000001')
        self.assertNotIn('KASSE-000001',str(self.view(user='mitglied')))
        self.assertRaises(AppError,self.call,'finance.refund',attempt_id=first['attempt_id'])
        data = dict(attempt_id=first['attempt_id'],invoice_id=5,version=2,confirmed=True)
        for bad in (dict(confirmed=1),dict(invoice_id=2),dict(version=1),dict(attempt_id=1)):
            self.assertRaises(AppError,self.call,'finanz.refund',**{**data,**bad})
        self.assertFalse(self.call('finanz.refund',**data)['duplicate'])
        self.assertTrue(self.call('finanz.refund',**data)['duplicate'])
        self.assertEqual(self.manual()['status'],'refunded')
        self.assertEqual(self.report()['sums']['manual'],0)
        self.assertEqual(self.bill()['paid'],0)

    def test_manual_parallel_duplicate(self):
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
            result = list(pool.map(lambda _: self.manual(), range(5)))
        self.assertEqual(len({r['attempt_id'] for r in result}),1)
        self.assertEqual(sum(r['duplicate'] for r in result),4)
        self.assertEqual(self.bill()['paid'],351)
        with closing(db.connect(self.path)) as conn:
            self.assertEqual(one(conn,"SELECT COUNT(*) n FROM audit WHERE action='finanz.manual'")['n'],1)

    def test_manual_validation_and_authorization(self):
        for invalid in [dict(confirmed=1),dict(confirmed=False),dict(reference=''),dict(reference='Konto !'),
                        dict(reference=['bad']), dict(amount=0),dict(amount=True),dict(amount=991),
                        dict(method='card'),dict(method=[]),dict(version=True),dict(version=2)]:
            self.assertRaises(AppError,self.manual,**invalid)
        self.assertRaises(AppError,self.call,'finance.pay',invoice_id=5,method='cash')
        self.assertRaises(AppError,self.call,'finance.pay',invoice_id=5,method='card',
                          request_id='manual:Nord:KASSE-000001')
        self.call('finance.dispute',invoice_id=5)
        self.assertRaises(AppError,self.manual,version=self.bill()['version'])
        self.assertEqual(self.bill()['paid'],0)

    def test_manual_blocked_for_partner_and_simulator(self):
        for key in ('profile.v1','sim.slot'):
            with closing(db.connect(self.path)) as conn:
                conn.execute("INSERT INTO meta VALUES (?, 'local')",(key,))
                self.assertRaises(AppError,self.manual)
                conn.execute('DELETE FROM meta WHERE key=?',(key,))
        self.assertEqual(self.report()['sums']['manual'],0)

    def test_server_local_manual_and_reversal_across_restart(self):
        from app.daemon315 import serve
        import secrets
        root = self.path.parent/'Zentrale'
        password = secrets.token_urlsafe(24)
        with serve(root) as h:
            s = h.service
            token = s.request('', 'setup', dict(password=password))['session']
            with closing(db.connect(s.path)) as conn, conn:
                conn.execute('BEGIN IMMEDIATE')
                mid=studio.create_member(conn,'Nord',dict(name='Testkonto Studio',
                               email='konto@example.invalid',birth='1990-01-01'))
                studio.open_contract(conn,dict(role='admin',member_id=None,site='Nord',user='admin'),
                              dict(member_id=mid,tariff_id=2,request_id='vertrag-319-probe',confirm='yes'))
            self.assertTrue(s.request(token,'state',dict(_site='Nord'))['server315'])
            args = dict(site='Nord',_site='Nord',invoice_id=1,confirmed=True)
            body = dict(**args,version=1,amount=4490,method='transfer',reference='BANK-00001')
            entry = s.request(token,'finanz.manual',dict(body))
            self.assertEqual(s.request(token,'state',dict(_site='Nord'))['finance']['summary']['manual'],4490)
        with serve(root) as h:
            s = h.service
            token = s.request('','login',dict(login='admin',password=password))['session']
            self.assertTrue(s.request(token,'finanz.manual',dict(body))['duplicate'])
            self.assertRaises(AppError,s.request,token,'finance.refund',dict(_site='Nord',attempt_id=entry['attempt_id']))
            s.request(token,'finanz.refund',dict(**args,version=2,attempt_id=entry['attempt_id']))
            journal=s.request(token,'finanz.summary',dict(site='Nord',_site='Nord',month='2026-03'))
            self.assertEqual(journal['sums']['manual'],0)
            self.assertEqual(journal['sums']['erstattung'],4490)

    def test_hold_invalidates_draft_remains_after_followup_and_restart(self):
        self.call('finance.run')
        mid=self.view()['messages'][0]['id']
        self.hold()
        self.assertRaises(AppError,self.call,'finance.dispatch',message_id=mid)
        self.assertEqual(self.view()['summary']['drafts'],0)
        self.restart()
        with sim_time('2026-03-20T14:00'):
            self.call('finance.run')
            self.assertEqual(self.bill(2)['hold']['until'],'2026-03-18')
            self.assertFalse(any(m['invoice_id']==2 and m['status']=='entwurf' for m in self.view()['messages']))
            self.hold(reason='Freigabe',until='')
            self.assertRaises(AppError,self.hold,reason='Freigabe',until='')
            self.call('finance.run')
            draft=next(m for m in self.view()['messages'] if m['invoice_id']==2 and m['status']=='entwurf')
            self.call('finance.dispatch',message_id=draft['id'])
            self.assertRaises(AppError,self.call,'finance.dispatch',message_id=draft['id'])
            self.assertEqual(self.bill(2)['stage'],1)

    def test_hold_validation_partial_and_complete(self):
        for bad in (dict(until='2026-03-14'),dict(until='2027-03-16'),dict(reason='Freitext'),
                    dict(version=0),dict(reason='Freigabe',until='')):
            self.assertRaises(AppError,self.hold,**bad)
        self.hold(invoice_id=5,version=1)
        self.assertNotIn('hold',self.bill(5,user='mitglied'))
        self.assertRaises(AppError,self.hold,invoice_id=5,version=1,reason='Freigabe',until='')
        self.manual(version=2)
        self.assertTrue(self.bill()['hold'])
        self.call('finance.pay',method='card',invoice_id=5)
        with closing(db.connect(self.path)) as conn:
            self.assertIsNone(finance.hold(conn,5))

    def test_hold_does_not_cancel_sepa_and_manual_input_blocked(self):
        self.call('finance.mandate',contract_id=2)
        self.call('finance.sepa_notice',invoice_id=2)
        announced=self.bill(2)['announced']
        self.assertTrue(announced)
        self.hold()
        self.assertEqual(self.bill(2)['announced'],announced)
        self.assertRaises(AppError,self.manual,invoice_id=2,version=self.bill(2)['version'])
        with sim_time(announced+'T09:00'):
            self.call('finance.run')
            self.assertEqual(self.bill(2)['paid'],4490)

    def test_changed_rules_and_stale_dispute_cannot_release_old_draft(self):
        self.call('finance.run')
        mid,version = self.view()['messages'][0]['id'],self.bill(2)['version']
        self.call('finance.rules',lead=14,first_day=2,second_day=6,final_day=12)
        self.assertRaises(AppError,self.call,'finance.dispatch',message_id=mid)
        self.assertRaises(AppError,self.call,'finance.dispute',invoice_id=2,version=version)
        self.assertEqual(self.call('finance.run')['drafts'],1)
        self.assertNotEqual(self.view()['messages'][0]['id'],mid)

    def test_duplicate_day_and_hold_checked_again_at_dispatch(self):
        self.call('finance.run')
        msg=self.view()['messages'][0]['id']
        self.call('finance.dispatch',message_id=msg)
        with closing(db.connect(self.path)) as conn:
            # Simuliert eine alte Vorlage aus einem fehlerhaften Bestand.
            finance._notify(conn,self.bill(2),'Erste Mahnung','2026-03-15',stage=2)
            mid=self.view()['messages'][0]['id']
            self.assertRaises(AppError,self.call,'finance.dispatch',message_id=mid)
            conn.execute("INSERT INTO meta VALUES (?,?)",(finance.HOLD+'2','{"until":"2026-03-18"}'))
            with sim_time('2026-03-16T08:00'):
                self.assertRaises(AppError,self.call,'finance.dispatch',message_id=mid)
        self.assertEqual(self.bill(2)['stage'],1)
