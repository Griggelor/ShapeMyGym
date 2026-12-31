"""Archivvergleich mit Wegwerfkopien, unterschiedlichen Zeilenformaten und beiden Studios."""
from contextlib import closing
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from app import abgleich321 as compare, db, finance, finanz319, leitung319, mollie_journal, parteien321, studio
from app.common import sim_time, today


class Business(unittest.TestCase):
    def setUp(self):
        self.enterContext(sim_time('2026-03-15T12:23'))
        self.temp = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(self.temp)/'Übung.sqlite'
        db.setup(self.path)
        self.a = self.enterContext(closing(db.connect(self.path)))
        self.b = self.enterContext(closing(sqlite3.connect(':memory:',isolation_level=None)))
        self.a.backup(self.b)
        self.m = dict(site='Nord',role='admin',user='admin',member_id=None)
        self.o = dict(self.m,site='Sued')

    def result(self,left=None,right=None):
        left,right=left or self.a,right or self.b
        before=[(d.in_transaction,d.total_changes,d.row_factory) for d in (left,right)]
        result=compare.compare(left,right)
        self.assertEqual(compare.compact(result),result)
        self.assertEqual(compare.compact(json.loads(json.dumps(result))),result)
        self.assertEqual(before,[(d.in_transaction,d.total_changes,d.row_factory) for d in (left,right)])
        self.assertEqual(list(result),['Nord','Sued'])
        for bad in ('Geheim','Vertraulich','KASSE-000001','Testkonto','example.invalid','Mara','Neumann','Testdaten-001'):
            self.assertNotIn(bad,json.dumps(result,ensure_ascii=False))
        return result

    def error(self,code,**kw):
        with self.assertRaises(compare.ComparisonError) as err:
            compare.compare(self.a,self.b,**kw)
        self.assertEqual(err.exception.code,code)
        self.assertEqual(str(err.exception),code)

    def test_exact_demo_aggregates_and_existing_partner_review(self):
        self.a.execute('PRAGMA query_only=ON')
        self.b.execute('PRAGMA query_only=ON')
        for entry in self.result().values():
            self.assertTrue(entry['unchanged'])
            self.assertEqual(entry['before'],entry['after'])
            self.assertEqual(entry['delta'],{})
            self.assertEqual(entry['records'],{})
            self.assertEqual(entry['fields'],{})
            self.assertEqual(entry['review'],['partnerChecks'])
            self.assertEqual(entry['blockers'],['PARTNER_CHECK'])
            summary=entry['after']
            self.assertEqual((summary['invoiceCent'],summary['paidCent'],summary['openCent']),(27430,21950,5480))
            self.assertEqual((summary['invoices'],summary['attempts'],summary['contracts']),(5,4,7))

    def test_current_contract_has_complete_reference(self):
        path=Path(self.temp)/'neu.sqlite'
        db.setup(path,False)
        with closing(db.connect(path)) as other:
            mid=studio.create_member(other,'Nord',dict(name='Testkonto',birth='1990-04-04',email='privat@example.invalid'))
            studio.open_contract(other,self.m,dict(member_id=mid,tariff_id=2,request_id='Testdaten-001',confirm='yes'))
            self.assertEqual(self.result(other,other)['Nord']['blockers'],[])
            other.execute("DELETE FROM meta WHERE key='vertrag.v1.abschluss.1'")
            summary=self.result(other,other)
            self.assertTrue(summary['Nord']['unchanged'])
            self.assertEqual(summary['Nord']['blockers'],['LEGACY'])
            self.assertEqual(summary['Sued']['blockers'],[])

    def test_incomplete_legacy_contract_and_unassigned_party(self):
        self.b.execute("UPDATE contracts SET request_id='Testdaten-001' WHERE id=2")
        self.b.execute("DELETE FROM participants WHERE contract_id=2")
        single=self.result()['Nord']
        self.assertEqual(single['delta'],dict(oldReferences=1,missingPartners=1,incomplete=1))
        self.assertIn('LEGACY',single['blockers'])
        self.assertIn('PARTNERS',single['blockers'])
        self.assertEqual(single['fields']['contracts'],dict(holder=1,payer=1,request_id=1))
        self.assertTrue(self.result()['Sued']['unchanged'])

    def test_equal_and_opposite_ledger_errors_do_not_cancel(self):
        self.b.execute("""UPDATE fin_ledger SET amount=amount+CASE invoice_id WHEN 6 THEN 1 ELSE -1 END
                          WHERE invoice_id IN (6,7) AND code='Erstbeitrag'""")
        result=self.result()
        self.assertTrue(result['Nord']['unchanged'])
        entry=result['Sued']
        self.assertFalse(entry['unchanged'])
        self.assertEqual(entry['delta'],dict(individualDifferences=2))
        self.assertEqual(entry['records'],{'journal':dict(added=0,removed=0,changed=2)})
        self.assertEqual(entry['fields'],{'journal':{'amount':2}})
        self.assertIn('LEDGER',entry['blockers'])
        self.assertEqual(self.result(self.b,self.b)['Sued']['after']['individualDifferences'],2)

    def test_reassigned_payment_hidden_in_site_total(self):
        first,second=self.b.execute("SELECT id FROM fin_attempts WHERE id IN (1,2) ORDER BY id").fetchall()
        self.b.execute("UPDATE fin_ledger SET attempt_id=NULL WHERE attempt_id=? AND code='Zahlung'",first)
        self.b.execute("UPDATE fin_ledger SET attempt_id=? WHERE attempt_id=? AND code='Zahlung'",(first[0],second[0]))
        self.b.execute("UPDATE fin_ledger SET attempt_id=? WHERE attempt_id IS NULL AND code='Zahlung'",second)
        entry=self.result()['Nord']
        self.assertNotIn('journalCent',entry['delta'])
        self.assertIn('PAYMENT',entry['blockers'])
        self.assertEqual(entry['fields']['journal'],{'attempt_id':2})

    def test_amount_orientation_refund_and_fees(self):
        self.b.execute('UPDATE fin_attempts SET fee=17 WHERE id=1')
        self.b.execute('UPDATE fin_invoices SET credit=amount WHERE id=1')
        finance._book(self.b,1,'Gutschrift',-6480)
        data=self.result()['Nord']['after']
        self.assertEqual((data['openCent'],data['refundCent'],data['journalCent']),(5480,6480,-1000))
        self.assertEqual(data['feeCent'],17)
        self.assertEqual(data['individualDifferences'],0)
        self.assertEqual(data['attemptDifferences'],0)
        self.assertEqual(self.result(self.b,self.a)['Nord']['delta']['refundCent'],-6480)

    def test_unsettled_payment_with_and_without_provider(self):
        self.b.execute("""INSERT INTO fin_attempts(invoice_id,amount,method,status,request_id,created,updated)
                  VALUES(10,461,'card','unknown','Vertraulich','2026-03-15T12:00:00Z','2026-03-15T12:00:00Z')""")
        self.b.execute("""INSERT INTO fin_attempts(invoice_id,amount,method,status,request_id,created,updated)
                  VALUES(7,499,'paypal','pending','Geheim','2026-03-15T12:00:00Z','2026-03-15T12:00:00Z')""")
        self.b.execute("INSERT INTO meta VALUES('mollie.id.10','tr_Geheim')")
        entry=self.result()['Sued']
        data=entry['after']
        self.assertEqual((data['unknownCent'],data['pendingCent'],data['unassigned']),(461,499,1))
        self.assertEqual(data['openCent'],5480)
        self.assertEqual(entry['records']['attempts']['added'],2)
        self.assertTrue({'UNKNOWN','PENDING','UNASSIGNED'}<=set(entry['blockers']))
        self.assertEqual(self.result(self.b,self.b)['Sued']['blockers'][0],'PENDING')

    def test_attempt_ref_only_is_detected(self):
        self.b.execute("INSERT INTO meta VALUES('mollie.id.1','tr_Vertraulich')")
        entry=self.result()['Nord']
        self.assertNotIn('attempts',entry['delta'])
        self.assertEqual(entry['fields']['attempts'],{'provider':1})
        self.assertFalse(entry['unchanged'])

    def test_amount_correction_requires_matching_metadata(self):
        self.b.execute("INSERT INTO meta VALUES('mollie.corrections.1',?)",(json.dumps({'re_Geheim':200}),))
        self.assertIn('PAYMENT',self.result()['Nord']['blockers'])
        self.b.execute('UPDATE fin_invoices SET paid=paid-200 WHERE id=1')
        finance._book(self.b,1,'Erstattung 2',200,1)
        data=self.result()['Nord']['after']
        self.assertEqual((data['attemptDifferences'],data['individualDifferences'],data['openCent']),(0,0,5680))

    def test_partial_refunds_with_same_sum_and_reversed_chargeback(self):
        corrections=dict(re_1=200,re_2=300,chb_1=-150)
        mollie_journal.record(self.a,self.m,1,{},corrections)
        self.a.backup(self.b)
        self.assertEqual(self.result()['Nord']['after']['attemptDifferences'],0)
        altered=dict(corrections,re_1=201,re_2=299)
        self.b.execute("UPDATE meta SET value=? WHERE key='mollie.corrections.1'",(json.dumps(altered),))
        compared=self.result()['Nord']
        self.assertEqual(compared['delta'],dict(attemptDifferences=1))
        self.assertIn('PAYMENT',self.result(self.b,self.b)['Nord']['blockers'])
        self.b.execute("UPDATE meta SET value=? WHERE key='mollie.corrections.1'",
                       (json.dumps(dict(corrections,chb_1=-149)),))
        self.assertIn('PAYMENT',self.result()['Nord']['blockers'])

    def test_missing_or_malformed_provider_reference(self):
        self.b.execute("INSERT INTO meta VALUES('mollie.id.1','tr_')")
        self.assertIn('INCOMPLETE',self.result()['Nord']['blockers'])
        self.b.execute("UPDATE meta SET value='tr_893' WHERE key='mollie.id.1'")
        self.b.execute("INSERT INTO meta VALUES('mollie.id.3','tr_893')")
        self.assertIn('INCOMPLETE',self.result(self.b,self.b)['Nord']['blockers'])

    def test_ledger_sign_or_malformed_format_detected(self):
        self.b.execute("UPDATE fin_ledger SET code='Geheim' WHERE id=1")
        self.assertIn('LEDGER',self.result()['Nord']['blockers'])
        self.b.execute("UPDATE fin_ledger SET amount='Vertraulich' WHERE id=1")
        self.error('DATA')

    def test_overflow_limit_instead_of_rounded_output(self):
        self.b.execute('UPDATE fin_attempts SET amount=? WHERE id=1',(2**53,))
        self.error('LIMIT')

    def test_dunning_mail_hold_and_invoice_review(self):
        finance.handle(self.a,self.m,'run',{})
        self.a.backup(self.b)
        mid=self.a.execute("SELECT id FROM fin_mail WHERE status='entwurf'").fetchone()[0]
        finance.handle(self.a,self.m,'dispatch',dict(message_id=mid))
        entry=self.result(self.b,self.a)['Nord']
        self.assertEqual(entry['before']['drafts'],1)
        self.assertEqual(entry['after']['stages'],1)
        self.assertEqual(entry['fields']['mail'],{'status':1})
        self.assertEqual(entry['after']['incomplete'],0)
        self.a.backup(self.b)
        version=self.a.execute('SELECT version FROM fin_invoices WHERE id=2').fetchone()[0]
        finanz319.handle(self.a,self.m,'finanz.hold',dict(site='Nord',invoice_id=2,version=version,
                          until=today(),reason='Rücksprache'))
        entry=self.result(self.b,self.a)['Nord']
        self.assertEqual(entry['delta'],{'holds':1})
        self.assertEqual(entry['records']['holds']['added'],1)
        self.a.execute("UPDATE fin_invoices SET dispute=1,review='Geheim' WHERE id=2")
        self.assertTrue({'DISPUTE','REVIEW'}<=set(self.result(self.b,self.a)['Nord']['blockers']))

    def test_manual_payment_and_hold_only_in_own_studio(self):
        finanz319.handle(self.a,self.m,'finanz.manual',dict(site='Nord',invoice_id=5,version=1,
                           confirmed=True,method='transfer',amount=355,reference='KASSE-000001'))
        version=self.a.execute('SELECT version FROM fin_invoices WHERE id=7').fetchone()[0]
        finanz319.handle(self.a,self.o,'finanz.hold',dict(site='Sued',invoice_id=7,version=version,
                          until=today(),reason='Zahlungszusage'))
        compared=self.result(self.b,self.a)
        self.assertEqual(compared['Nord']['after']['openCent'],5125)
        self.assertEqual(compared['Sued']['after']['openCent'],5480)
        self.assertEqual(compared['Sued']['after']['holds'],1)
        self.assertEqual(compared['Nord']['after']['holds'],0)
        self.assertNotIn('PAYMENT',compared['Nord']['blockers'])

    def test_closing_preserved_and_revision_gap_or_wrong_sums_reported(self):
        def action(op,**extra):
            return finanz319.handle(self.a,self.m,'finanz.'+op,dict(site='Nord',month='2026-03',**extra))
        with sim_time('2026-04-02T18:44'):
            digest=action('summary')['digest']
            csv=action('export',digest=digest)['csv']
            source=action('compare',digest=digest,csv=csv)['source']
            entry=action('close',source=source,digest=digest,csv=csv,confirmed=True,revision=0)
        change=self.result(self.b,self.a)['Nord']
        self.assertEqual(change['delta'],{})
        self.assertEqual(change['records'],{'closings':dict(added=1,removed=0,changed=0)})
        self.a.backup(self.b)
        key='finanz319.month.Nord.2026-03.'
        entry['sums']['closing']+=1
        self.b.execute('UPDATE meta SET value=? WHERE key=?',(json.dumps(entry),key+'00000001'))
        self.assertIn('INCOMPLETE',self.result(self.b,self.b)['Nord']['blockers'])
        entry['sums']['closing']-=1
        entry['revision']=2
        self.b.execute('UPDATE meta SET key=?,value=? WHERE key=?',
                       (key+'00000002',json.dumps(entry),key+'00000001'))
        self.assertIn('INCOMPLETE',self.result(self.b,self.b)['Nord']['blockers'])

    def test_dunning_without_matching_stage_and_sepa_without_mandate(self):
        self.b.execute('UPDATE fin_invoices SET stage=1 WHERE id=2')
        self.b.execute('UPDATE fin_mail SET mandate_id=NULL WHERE invoice_id=7')
        compared=self.result(self.b,self.b)
        for entry in compared.values():
            self.assertTrue(entry['unchanged'])
            self.assertIn('INCOMPLETE',entry['blockers'])

    def test_task_urgency_and_changed_responsibility(self):
        leitung319.handle(self.a,self.m,'leitung.create',dict(location='Sued',title='Vertraulich',
                           owner='admin',due=today(),urgent=True,request_id='aufgaben-probe-321'))
        entry=self.result(self.b,self.a)['Sued']
        self.assertEqual(entry['delta'],dict(tasks=1,openTasks=1,urgentTasks=1))
        self.a.backup(self.b)
        self.b.execute("UPDATE tasks SET title='Geheim',owner='Geheim' WHERE id=3")
        change=self.result()['Sued']
        self.assertEqual(change['fields']['tasks'],{'title':1,'owner':1})
        self.assertFalse(change['unchanged'])
        self.assertEqual(change['delta'],{})

    def test_partner_probes_match_status_and_member(self):
        self.b.execute("INSERT INTO meta VALUES('wp.link.Nord.6','6')")
        self.b.execute("INSERT INTO meta VALUES('wp.card.Sued.16','6')")
        self.b.execute("UPDATE access_events SET pending=1 WHERE site='Nord' AND kind='wellpass'")
        result=self.result()
        self.assertEqual(result['Nord']['after']['partnerChecks'],3)
        self.assertEqual(result['Nord']['after']['orphaned'],0)
        self.assertEqual(result['Sued']['after']['orphaned'],1)
        self.assertIn('ORPHAN',result['Sued']['blockers'])

    def test_valid_history_and_invalid_pause_are_reported(self):
        self.b.execute("UPDATE contracts SET pause_from='2026-04-05',pause_to='2026-04-10' WHERE id=2")
        self.b.execute("INSERT INTO meta VALUES('vertrag.v1.pausen.Nord.2.2026-03-09',?)",
                       (json.dumps(['2026-03-09','2026-03-10']),))
        entry=self.result()['Nord']
        self.assertEqual(entry['delta'],{'pauses':1,'pastPauses':1})
        self.assertEqual(entry['fields']['contracts'],dict(pause_from=1,pause_to=1))
        self.b.execute("INSERT INTO meta VALUES('vertrag.v1.pausen.Nord.2.2026-03-10',?)",
                       (json.dumps(['2026-03-10','2026-03-11']),))
        self.assertIn('INCOMPLETE',self.result()['Nord']['blockers'])
        self.b.execute("UPDATE meta SET value='[]' WHERE key LIKE 'vertrag.v1.pausen.%'")
        self.assertEqual(self.result()['Nord']['after']['incomplete'],2)

    def test_party_history_more_than_nine_versions_actor_and_cutoffs(self):
        original=self.a.execute('SELECT holder,payer FROM participants WHERE contract_id=2').fetchone()
        old=dict(original)
        for v in range(1,12):
            new=dict(holder='Geheim',payer='Geheim '+str(v))
            parteien321.save(self.a,self.m,dict(site='Nord',contract_id=2,version=v,reason='Schreibfehler',
                             before=old,after=new,invoiceThrough=2,mandateThrough=1))
            old=new
        entry=self.result(self.b,self.a)['Nord']
        self.assertEqual(entry['delta'],{'partyChanges':11})
        self.assertEqual(entry['fields']['contracts'],dict(holder=1,payer=1))
        self.assertEqual(entry['records']['partyChanges']['added'],11)
        self.assertNotIn('documents',entry['records'])
        self.a.execute("DELETE FROM audit WHERE detail='V-2 · Version 11'")
        self.assertIn('INCOMPLETE',self.result(self.a,self.a)['Nord']['blockers'])
        self.a.execute("DELETE FROM meta WHERE key='vertrag.v1.parteien.Nord.2.5'")
        self.assertIn('INCOMPLETE',self.result(self.a,self.a)['Nord']['blockers'])
        self.a.execute("DELETE FROM meta WHERE key GLOB 'vertrag.v1.parteien.*'")
        self.assertIn('INCOMPLETE',self.result(self.a,self.a)['Nord']['blockers'])

    def test_same_total_field_changes_and_document(self):
        self.b.execute("INSERT INTO docs(site,member_id,contract_id,kind,created,body) VALUES('Nord',2,2,'Abschluss','2026-03-16T00:00:00Z','Geheim')")
        self.b.execute("UPDATE participants SET payer='Vertraulich' WHERE contract_id=2")
        self.b.execute("UPDATE fin_invoices SET due='2026-04-01' WHERE id=2")
        entry=self.result()['Nord']
        self.assertEqual(entry['delta'],{})
        self.assertFalse(entry['unchanged'])
        self.assertEqual(entry['fields'],{'contracts':{'payer':1},'invoices':{'due':1}})
        self.assertEqual(entry['records']['documents'],dict(added=1,removed=0,changed=0))

    def test_sorted_insert_delete_without_artificial_followup_changes(self):
        self.b.execute("DELETE FROM tasks WHERE id=1")
        self.b.execute("INSERT INTO tasks(id,site,title,status) VALUES(500,'Nord','Testkonto','Offen')")
        entry=self.result()['Nord']
        self.assertEqual(entry['records']['tasks'],dict(added=1,removed=1,changed=0))
        self.assertEqual(entry['delta'],{})
        self.assertNotIn('tasks',entry['fields'])

    def test_change_in_last_of_twenty_thousand_tasks(self):
        self.a.execute('BEGIN')
        studios=('Nord','Sued')
        keys=range(3,20003)
        self.a.executemany("INSERT INTO tasks(id,site,title,status) VALUES(?,?,'Vertraulich','Offen')",
                           ((i,studios[(i-1)%2]) for i in keys))
        self.a.executemany("INSERT INTO meta(key,value) VALUES(?,?)",
                           ((f'ops.v1.{studios[(i-1)%2]}.task319.{i}',json.dumps(dict(id=i,n=1,urgent=i%5==0)))
                            for i in keys))
        self.a.commit()
        self.a.backup(self.b)
        self.b.execute("UPDATE tasks SET title='Geheim' WHERE id=20002")
        self.a.execute("PRAGMA query_only=ON")
        self.b.execute("PRAGMA query_only=ON")
        result=self.result()
        self.assertTrue(result['Nord']['unchanged'])
        self.assertEqual(result['Sued']['fields'],dict(tasks=dict(title=1)))
        self.assertEqual(result['Sued']['delta'],{})
        for data in result.values():
            self.assertEqual(data['after']['tasks'],10001)
            self.assertEqual(data['after']['urgentTasks'],2000)
            self.assertEqual(data['after']['incomplete'],0)
        self.assertLess(len(json.dumps(result)),4096)

    def test_invalid_or_foreign_references(self):
        self.b.execute("UPDATE fin_invoices SET member_id=12 WHERE id=2")
        self.assertIn('ORPHAN',self.result()['Nord']['blockers'])
        self.b.execute("INSERT INTO meta VALUES('mollie.id.999','Geheim')")
        self.error('DATA')

    def test_rows_without_site_cannot_disappear(self):
        self.b.execute("UPDATE members SET site='Vertraulich' WHERE id=1")
        self.error('DATA')

    def test_ledger_without_invoice_cannot_disappear(self):
        self.b.execute("INSERT INTO fin_ledger(invoice_id,amount,code,created) VALUES(999,100,'Geheim','2026-03-15T12:00:00Z')")
        self.error('DATA')

    def test_schema_or_closed_connection(self):
        self.b.execute('DROP TABLE fin_mail')
        self.error('SCHEMA')
        self.b.close()
        self.error('IO')

    def test_abort_while_reading_and_change_during_comparison(self):
        calls=[]
        def stop():
            calls.append(0)
            return len(calls)>20
        self.error('CANCELLED',cancel=stop)
        calls.clear()
        def mutate():
            calls.append(0)
            if len(calls)==12:
                self.b.execute("UPDATE tasks SET owner='Geheim' WHERE id=1")
        self.error('CHANGED',cancel=mutate)
        self.assertFalse(self.result()['Nord']['unchanged'])

    def test_rollback_and_open_transaction_preserved(self):
        self.b.execute('BEGIN')
        self.b.execute("UPDATE tasks SET owner='Geheim' WHERE id=1")
        self.assertFalse(self.result()['Nord']['unchanged'])
        self.assertTrue(self.b.in_transaction)
        self.b.rollback()
        self.assertTrue(self.result()['Nord']['unchanged'])

    def test_strict_report_reconstruction(self):
        self.b.execute("UPDATE members SET name='Geheim' WHERE id=1")
        actual=self.result()
        for key,value in [('unchanged',True),('delta',dict(unknown=0)),('blockers',[]),
                          ('fields',{'members':{'Geheim':1}}),('review',['Geheim']),
                          ('records',{'members':dict(changed=True,added=0,removed=0)})]:
            invalid=deepcopy(actual)
            invalid['Nord'][key]=value
            self.assertIsNone(compare.compact(invalid),key)
        actual['Nord']['before']['paidCent']=False
        self.assertIsNone(compare.compact(actual))
        for bad in ({},None,'',[],dict(Nord={})):
            self.assertIsNone(compare.compact(bad))

    def test_compact_rejects_impossible_record_totals_and_hidden_amounts(self):
        self.b.execute("UPDATE members SET name='Geheim' WHERE id=1")
        original=self.result()
        for label in ('unknownCent','pendingCent','holds','stages','pauses'):
            invalid=deepcopy(original)
            for side in ('before','after'):
                invalid['Nord'][side][label]=100
            self.assertIsNone(compare.compact(invalid),label)
        original['Nord']['records']['members']['changed']=100
        original['Nord']['fields']['members']['name']=100
        self.assertIsNone(compare.compact(original))

    def test_valid_unknown_content_is_never_copied(self):
        report=self.result()
        report['Nord']['private']='Geheim'
        self.assertNotIn('Geheim',str(compare.compact(report)))
        data=compare.compact(report)
        report['Nord']['after']['members']=704
        self.assertEqual(data['Nord']['after']['members'],6)
