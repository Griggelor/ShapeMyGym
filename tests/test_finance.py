"""Geschäftsfälle mit der Event-Historie und echten lokalen Transaktionen."""
import concurrent.futures
import tempfile
import unittest
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
from contextlib import contextmanager

from app import db, finance as f
from app.common import one, rows, today, addmonths

@contextmanager
def temporary_response(obj,name,return_value=None,side_effect=None):
    """Ersetzt lokale Abhängigkeiten ohne asyncio oder externe Pakete."""
    prior=getattr(obj,name)
    calls=[]
    def stub(*args,**kwargs):
        calls.append(args)
        return return_value if side_effect is None else side_effect[len(calls)-1]
    setattr(obj,name,stub)
    try:
        yield calls
    finally:
        setattr(obj,name,prior)

class Finance(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.path=Path(td.name)/'finance.sqlite'
        db.setup(self.path)
        self.c=db.connect(self.path)
        self.addCleanup(self.c.close)
        self.ctx=dict(site='Nord',role='admin',user='admin',member_id=None)
        self.member={**self.ctx,'role':'member','member_id':1,'user':'mitglied'}
        self.team2={**self.ctx,'site':'Sued'}
        self.unpaid=self.invoice(7)['id']
        self.arrears=self.invoice(2)['id']

    def invoice(self,cid):
        return one(self.c,"SELECT * FROM fin_invoices WHERE contract_id=? AND initial=1",(cid,))

    def call(self,op,ctx=None,**data):
        self.c.execute('BEGIN IMMEDIATE')
        try:
            r=f.handle(self.c,ctx or self.ctx,op,data)
            self.c.commit()
            return r
        except Exception:
            self.c.rollback()
            raise

    def v(self,ctx=None):
        return f.view(self.c,ctx or self.ctx)

    def test_initial_and_free(self):
        self.assertEqual(self.invoice(1)['amount'],6480)
        self.assertEqual(self.v()['summary']['open'],5480)
        self.assertTrue(f.is_paid(self.c,5))
        self.assertFalse(f.is_paid(self.c,2))
        self.assertFalse(f.is_paid(self.c,7))
        self.assertIsNone(self.invoice(5))
        c=one(self.c,'SELECT * FROM contracts WHERE id=1')
        self.assertEqual(f.issue_initial(self.c,self.ctx,c),self.invoice(1)['id'])
        self.assertEqual(len(self.v()['invoices']),5)

    def test_roles(self):
        for role in ['service','tech']:
            ctx={**self.ctx,'role':role}
            self.assertEqual(self.v(ctx),{})
            self.assertRaises(ValueError,self.call,'export',ctx)
        self.assertEqual({i['member_id'] for i in self.v(self.member)['invoices']},{1})
        for op in ('export','refund','dispatch','run','start','return','dispute','cancel'):
            self.assertRaises(ValueError,self.call,op,self.member,invoice_id=self.unpaid)
        self.assertRaises(ValueError,self.call,'pay',self.member,invoice_id=self.arrears,method='paypal')
        self.assertRaises(ValueError,self.call,'pay',self.team2,invoice_id=self.unpaid,method='card')
        self.assertRaises(ValueError,self.call,'mandate',self.team2,contract_id=1)
        self.assertRaises(ValueError,self.call,'dispute',self.team2,invoice_id=self.arrears)
        self.assertRaises(ValueError,self.call,'rules',{**self.ctx,'role':'finance'})

    def test_no_duplicate_settlement(self):
        data={'invoice_id':self.unpaid,'method':'paypal','request_id':'same'}
        pay=self.call('pay',self.member,**data)
        self.assertTrue(f.is_paid(self.c,7))
        self.assertEqual(self.call('pay',self.member,**data),pay)
        self.assertEqual(self.call('finish',attempt_id=pay['attempt_id'],result='paid'),pay)
        self.assertEqual(self.v()['summary']['paypal'],990)
        self.assertRaises(ValueError,self.call,'pay',**data,amount=600)

    def test_unknown_status_blocks_retries(self):
        aid=self.call('start',method='card',invoice_id=self.unpaid)['attempt_id']
        self.call('finish',attempt_id=aid,result='unknown')
        self.assertRaises(ValueError,self.call,'pay',method='paypal',invoice_id=self.unpaid)
        self.assertRaises(ValueError,self.call,'finish',self.team2,attempt_id=aid,result='paid')
        self.assertFalse(f.is_paid(self.c,7))
        self.call('finish',attempt_id=aid,result='failed')
        self.call('pay',method='card',invoice_id=self.unpaid)
        self.assertTrue(f.is_paid(self.c,7))

    def test_credit_after_return_and_dispute(self):
        self.call('run')
        mail=self.v()['messages'][0]
        self.assertEqual(mail['invoice_id'],self.arrears)
        self.call('pay',invoice_id=self.arrears,amount=2000,method='card')
        self.assertEqual(self.invoice(2)['paid'],2000)
        self.assertRaises(ValueError,self.call,'dispatch',message_id=mail['id'])
        self.call('dispute',invoice_id=self.arrears)
        self.assertEqual(self.call('run')['drafts'],0)
        self.call('dispute',invoice_id=self.arrears)
        self.assertEqual(self.call('run')['drafts'],1)
        self.call('pay',invoice_id=self.arrears,method='paypal')
        self.assertEqual(self.v()['summary']['drafts'],0)
        self.assertTrue(f.is_paid(self.c,2))

    def test_dunning_cadence(self):
        self.call('run')
        mid=self.v()['messages'][0]['id']
        self.call('dispatch',message_id=mid)
        self.assertEqual(self.call('run')['drafts'],0)
        self.assertEqual(self.invoice(2)['stage'],1)
        self.assertRaises(ValueError,self.call,'dispatch',message_id=mid)
        change=(date.fromisoformat(today())+timedelta(days=1)).isoformat()
        with temporary_response(f,'today',return_value=change):
            self.call('run')
            drafts=[m for m in self.v()['messages'] if m['invoice_id']==self.arrears and m['status']=='entwurf']
            self.assertEqual([x['stage'] for x in drafts],[2])

    def test_no_double_monthly_debit(self):
        self.call('mandate',self.member,contract_id=1)
        due=addmonths(date.fromisoformat(today()),1)
        with temporary_response(f,'today',return_value=str(due-timedelta(days=14))):
            self.call('run')
            n=next(n for n in self.v()['messages'] if n['status']=='angekündigt')
            self.assertEqual(n['amount'],3490)
            self.assertEqual(n['planned'],str(due))
            self.assertRaises(ValueError,self.call,'pay',invoice_id=n['invoice_id'],method='sepa')
        with temporary_response(f,'today',return_value=str(due)):
            self.assertEqual(self.call('run')['debits'],1)
            self.assertEqual(self.call('run')['debits'],0)
            a=next(x for x in self.v()['attempts'] if x['invoice_id']==n['invoice_id'])
            self.call('return',attempt_id=a['id'])
            self.call('return',attempt_id=a['id'])
            self.assertEqual(self.call('run')['debits'],0)
            self.assertTrue(f.is_paid(self.c,1))
            self.call('pay',invoice_id=n['invoice_id'],amount=2000,method='card')
            self.assertEqual(f._balance(f._inv(self.c,self.ctx,n['invoice_id'])),1490)

    def test_mandate_revocation(self):
        self.call('mandate',contract_id=1)
        due=addmonths(date.fromisoformat(today()),1)
        with temporary_response(f,'today',return_value=str(due-timedelta(days=10))):
            self.call('run')
            self.call('revoke_mandate',self.member,contract_id=1)
            self.assertFalse(any(m['status']=='angekündigt' for m in self.v()['messages']))
        with temporary_response(f,'today',return_value=str(due+timedelta(days=10))):
            self.assertEqual(self.call('run')['debits'],0)

    def test_month_end_pause_cancel(self):
        c=dict(kind='monthly',start='2024-01-31',end='2024-04-30',status='cancelled',
               pause_from='2024-03-01',pause_to='2024-03-31')
        self.assertEqual(list(f._periods(c,date(2025,1,1))),['2024-02-29','2024-04-30'])

    def test_review_changed_contract(self):
        c=one(self.c,'SELECT * FROM contracts WHERE id=1')
        c['pause_from']=c['start']
        c['pause_to']=c['start']
        f.reschedule(self.c,self.ctx,c)
        self.assertEqual(self.invoice(1)['review'],'Vertragsänderung prüfen')
        self.call('release',invoice_id=self.invoice(1)['id'])
        self.assertFalse(self.invoice(1)['review'])

    def test_revocation_and_refund(self):
        c=one(self.c,'SELECT * FROM contracts WHERE id=1')
        f.revoke(self.c,self.ctx,c)
        f.revoke(self.c,self.ctx,c)
        self.assertEqual(self.v()['summary']['refund'],6480)
        self.assertFalse(f.is_paid(self.c,1))
        aid=next(a['id'] for a in self.v()['attempts'] if a['invoice_id']==self.invoice(1)['id'])
        self.call('refund',attempt_id=aid)
        self.call('refund',attempt_id=aid)
        self.assertEqual(self.v()['summary']['refund'],0)
        self.assertEqual(self.v()['summary']['open'],5480)

    def test_late_payment_after_revocation(self):
        aid=self.call('start',invoice_id=self.unpaid,method='card')['attempt_id']
        f.revoke(self.c,self.ctx,one(self.c,'SELECT * FROM contracts WHERE id=7'))
        self.call('finish',result='paid',attempt_id=aid)
        self.assertEqual(self.v()['summary']['refund'],990)
        self.assertFalse(f.is_paid(self.c,7))

    def test_csv_balance(self):
        self.call('pay',invoice_id=self.unpaid,method='paypal',fee=28)
        ex=self.call('export')
        self.assertEqual(ex['fees'],28)
        self.assertIn('PayPal',ex['csv'])
        self.assertNotIn('Sued',ex['csv'])
        self.assertEqual(ex['balance'],4490)
        self.assertEqual(ex['balance'],self.v()['summary']['open'])

    def test_invalid_payments(self):
        for amount in (True,1.5,-1,'abc',0,None,991):
            self.assertRaises(ValueError,self.call,'pay',invoice_id=self.unpaid,method='card',amount=amount)
        self.assertRaises(ValueError,self.call,'pay',invoice_id=self.unpaid,method='sepa')
        self.assertRaises(ValueError,self.call,'pay',invoice_id=self.unpaid,method='card',fee=1020)
        self.assertFalse(f.is_paid(self.c,7))
        self.assertIsNone(f._busy(self.c,self.unpaid))

    def test_automatic_once(self):
        self.assertFalse(f.daily(self.c,self.ctx))
        self.call('rules',lead=14,first_day=1,second_day=7,final_day=15,automatic=1)
        self.assertEqual(f.daily(self.c,self.ctx)['drafts'],1)
        self.assertFalse(f.daily(self.c,self.ctx))
        self.assertFalse(f.daily(self.c,self.team2))
        self.assertRaises(ValueError,self.call,'rules',lead=10,first_day=2,second_day=1,final_day=4)

    def test_concurrent_payment(self):
        def purchase(_):
            with closing(db.connect(self.path)) as conn:
                conn.execute('BEGIN IMMEDIATE')
                try:
                    r=f.handle(conn,self.member,'pay',dict(invoice_id=self.unpaid,method='paypal'))
                except ValueError:
                    conn.rollback()
                    return False
                conn.commit()
                return r['status']=='paid'
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
            self.assertEqual(sum(pool.map(purchase,range(5))),1)
        self.assertEqual(self.v()['summary']['paypal'],990)

    def test_pending_attempt_cannot_be_confirmed_by_member(self):
        data={'invoice_id':self.unpaid,'method':'card','request_id':'same'}
        self.call('start',**data)
        self.assertEqual(self.call('pay',self.member,**data)['status'],'pending')
        self.assertFalse(f.is_paid(self.c,7))

    def test_explicit_reannouncement_after_return(self):
        self.call('rules',lead=0,first_day=1,second_day=7,final_day=15)
        self.call('mandate',contract_id=2)
        self.assertEqual(self.call('run')['debits'],0)
        self.call('sepa_notice',invoice_id=self.arrears)
        self.assertEqual(self.call('run')['debits'],1)
        self.assertTrue(f.is_paid(self.c,2))

class MollieTestAdapter(unittest.TestCase):
    def setUp(self):
        from app.finance_mollie import TestClient
        self.client=TestClient('test_'+'a'*28)
        self.example={'id':'tr_T01','mode':'test','status':'paid','amount':{'currency':'EUR','value':'34.90'},
                      'metadata':{'reference':'TEST-A01'}}

    def test_key_and_ref(self):
        from app.finance_mollie import TestClient
        for key in ('','live_'+'a'*28,'test_abc',None):
            self.assertRaises(ValueError,TestClient,key)
        self.assertRaises(ValueError,self.client.verify,'tr_123/../x','TEST-A01',3490)
        self.assertRaises(ValueError,self.client.payment,'TEST-A01',3490,'card','http://example.invalid')

    def test_status_checks(self):
        for mismatch in ({'mode':'live'},{'amount':{'currency':'USD','value':'34.90'}},
                         {'metadata':{'reference':'TEST-OTHER'}},{'id':'tr_T02'}):
            with temporary_response(self.client,'_api',return_value={**self.example,**mismatch}):
                self.assertRaises(ValueError,self.client.verify,'tr_T01','TEST-A01',3490)
        with temporary_response(self.client,'_api',return_value=self.example):
            self.assertEqual(self.client.verify('tr_T01','TEST-A01',3490)['status'],'paid')

    def test_sepa_follows_valid_mandate(self):
        m=dict(mode='test',id='mdt_01',status='valid',method='directdebit')
        with temporary_response(self.client,'_api',side_effect=[m,self.example]) as mock:
            self.client.payment('TEST-A01',3490,'sepa',customer='cst_123',mandate='mdt_01')
            body=mock[-1][1]
            self.assertEqual(body['sequenceType'],'recurring')
            self.assertEqual(body['mandateId'],'mdt_01')
            self.assertNotIn('redirectUrl',body)
        with temporary_response(self.client,'_api',return_value={**m,'status':'invalid'}) as mock:
            self.assertRaises(ValueError,self.client.payment,'TEST-A01',3490,'sepa',None,'cst_123','mdt_01')
            self.assertEqual(len(mock),1)

    def test_first_payment_and_card(self):
        with temporary_response(self.client,'_api',return_value=self.example) as mock:
            self.client.payment('TEST-A01',3490,'paybybank','https://example.invalid','cst_123')
            self.assertEqual(mock[-1][1]['sequenceType'],'first')
            self.client.payment('TEST-A01',3490,'creditcard','https://example.invalid')
            self.assertNotIn('sequenceType',mock[-1][1])
            self.assertEqual(mock[-1][2],'smg-pay-TEST-A01')

if __name__=='__main__':
    unittest.main()
