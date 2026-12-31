"""Integrationstests über die gleichen Aufrufe wie im Browser, in Wegwerf-Datenbanken."""
from contextlib import closing
from datetime import timedelta
import http.client
import json
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest

from app.common import today, berlin, addmonths, one
from app.db import connect
from app.server import Service, build


class Studio(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file=Path(tmp.name)/'Test für Studio.sqlite3'
        self.s=Service(self.file)
        self.admin=self.login("admin")
        self.tomorrow=str(berlin().date()+timedelta(days=1))

    def login(self,name,**extra):
        return self.s.request('',"login",dict(login=name,**extra))['session']

    def call(self,op,user=None,site='Nord',**d):
        return self.s.request(user or self.admin,op,dict(d,_site=site))

    def person(self,name='Ada Beispiel'):
        return self.call('studio.member',name=name,email=name.split()[0]+'@example.invalid')['id']

    def book(self,mid,tid=1,request='erste',**extra):
        return self.call('studio.contract',member_id=mid,tariff_id=tid,confirm='yes',request_id=request,**extra)

    def test_from_signup_to_one_time_admission(self):
        mid=self.person()
        result=self.book(mid)
        cid=result['id']
        self.assertTrue(self.book(mid)['repeat'])
        state=self.call('state')
        self.assertEqual(len([d for d in state['docs'] if d['member_id']==mid]),1)
        with closing(connect(self.file)) as conn:
            amount=one(conn,'SELECT amount FROM fin_invoices WHERE contract_id=?',(cid,))['amount']
            self.assertEqual(amount,6480)
        with self.assertRaisesRegex(ValueError,'Erstzahlung'):
            self.call('access.issue',contract_id=cid)
        self.call('finance.pay',invoice_id=result['invoice_id'],method='card')
        code=self.call('access.issue',contract_id=cid)['token']
        self.assertEqual(self.call('access.scan',token=code,clock='12:00')['door'],'opened')
        self.assertEqual(self.call('access.scan',token=code)['called'],0)
        self.call('studio.change',action='revoke',id=cid,confirm='yes')
        with self.assertRaises(ValueError):self.call('access.issue',contract_id=cid)

    def test_self_registration_is_limited_and_atomic(self):
        d=dict(site="Sued",role="admin",login="mia-test",password="Lokales-Testkonto-01",
               name="Mia Test",birth="1990-09-01",email="mia@example.invalid",consent="yes")
        account=self.s.request('',"register",d.copy())
        self.assertEqual(account['role'],'member')
        key=account['session']
        state=self.call('state',key,'Sued')
        self.assertEqual(len(state["members"]),1)
        self.assertEqual(state["users"],[])
        with self.assertRaises(ValueError):self.call("state",key)
        with self.assertRaises(ValueError):self.call("studio.member",key,"Sued")
        with self.assertRaises(sqlite3.IntegrityError):
            self.s.request('',"register",dict(d,email="dup@example.invalid"))
        self.assertFalse(any(m["email"]=="dup@example.invalid" for m in self.call("state",site="Sued")['members']))
        res=self.book(state['ctx']['member_id'],12,user=key,site="Sued")
        self.call("finance.pay",key,"Sued",invoice_id=res['invoice_id'],method='paypal')
        self.assertTrue(self.call('access.issue',key,"Sued",contract_id=res['id'])['token'])

    def test_modes_roles_and_change_credentials(self):
        s=Service(self.file.with_name("leer.db"),False)
        self.assertTrue(s.request('','info',{})['fresh'])
        with self.assertRaises(ValueError):s.request('','login',{'login':'admin'})
        with self.assertRaises(ValueError):s.request('','setup',{'password':'test'})
        pw="Kennwort zum Test"
        key=s.request("","setup",dict(password=pw))['session']
        with self.assertRaises(ValueError):s.request("","setup",dict(password=pw))
        self.assertEqual(s.request(key,"state",dict(_site="Nord"))['members'],[])
        s.request(key,'studio.password',dict(_site='Nord',old=pw,password=pw+'!'))
        with self.assertRaises(PermissionError):s.request(key,"state",dict(_site="Nord"))
        self.assertEqual(s.request('',"login",dict(login='admin',password=pw+'!'))['role'],'admin')

    def test_roles_and_members_are_isolated(self):
        for login in ['admin','service','technik','finanzen','gast','mitglied','wellpass','team2']:
            site='Sued' if login=='team2' else 'Nord'
            key=self.login(login)
            view=self.call("state",key,site)
            self.assertEqual(view["ctx"]["site"],site)
            if login=='technik':self.assertFalse(view['members'] or view['finance'])
            if login!='admin':
                with self.assertRaises(ValueError):self.call('backup',key,site)
                with self.assertRaises(ValueError):self.call('state',key,'Nord' if site=='Sued' else 'Sued')
        mine=self.login("mitglied")
        with self.assertRaises(ValueError):self.book(2,7,user=mine)
        with self.assertRaises(ValueError):self.call('studio.change',mine,id=2,action='revoke',confirm='yes')
        with self.assertRaises(ValueError):self.call('studio.note',member_id=11,body="falscher Standort")

    def test_account_revoked_invalidates_old_sessions(self):
        self.call('studio.user',role='service',login='team',password="Demo Kennwort")
        k=self.login("team",password="Demo Kennwort")
        self.call('studio.toggle_user',login='team')
        self.call('studio.toggle_user',login='team')
        with self.assertRaises(PermissionError):self.call("state",k)
        self.call("logout")
        with self.assertRaises(PermissionError):self.call("state")

    def test_u18_and_guardian(self):
        birth=addmonths(berlin().date(),-17*12).isoformat()
        mid=self.call('studio.member',name='U18 Beispiel',email='teen@example.invalid',birth=birth,guardian='Eltern Test')['id']
        with self.assertRaises(ValueError):self.book(mid,1)
        with self.assertRaises(ValueError):self.book(mid,3)
        self.book(mid,3,guardian='yes')
        self.assertTrue(any(t['member_id']==mid for t in self.call('state')['tasks']))

    def test_pause_cancel_and_switch_are_transactional(self):
        mid=self.person()
        cid=self.book(mid,2)['id']
        self.call('studio.change',action="pause",id=cid,**{'from':today(),'to':self.tomorrow})
        self.assertFalse(self.call('state')['contracts'][0]['valid'])
        with self.assertRaises(ValueError):self.book(mid,1,'noch_ein_abo')
        with self.assertRaises(ValueError):
            self.call("studio.switch",id=cid,tariff_id=9999,request_id="neu",confirm="yes")
        self.assertEqual(self.call("state")['contracts'][0]['status'],'active')
        self.call("studio.switch",id=cid,tariff_id=1,request_id="neu",confirm="yes")
        new,prev=self.call("state")['contracts'][:2]
        self.assertEqual(prev['status'],'cancelled')
        self.assertGreater(new["start"],prev['end'])

    def test_participants_dont_confer_entry_and_shared_email(self):
        mid=self.person()
        second=self.call("studio.member",name="Max Beispiel",email="ada@example.invalid")["id"]
        self.assertNotEqual(mid,second)
        self.book(mid,holder="Vertrag Test",payer="Zahlung Test")
        state=self.call("state")
        self.assertEqual(len(state["members"]),8)
        self.assertIn("Zahlung Test",state["docs"][0]["body"])
        self.assertEqual(state["contracts"][0]["holder"],"Vertrag Test")
        self.assertEqual(state["contracts"][0]["member_id"],mid)
        self.assertFalse(any(c["member_id"]==second for c in state["contracts"]))

    def test_setup_idempotent_and_modes_locked(self):
        Service(self.file)
        self.assertEqual(len(self.call("state")["members"]),6)
        with self.assertRaises(ValueError):Service(self.file,demo=False)

    def test_claim_task(self):
        k=self.login("service")
        task=self.call("state")["tasks"][0]["id"]
        self.call("studio.task_claim",k,id=task)
        self.assertEqual(self.call("state")["tasks"][0]["owner"],"service")
        with self.assertRaises(ValueError):self.call("studio.task_claim",self.login("finanzen"),id=task)
        self.call("studio.task_claim",id=task)
        self.assertEqual(self.call("state")["tasks"][0]["owner"],"")

    def test_import_checksum_no_duplicate_and_rollback(self):
        raw='Name;E-Mail;Geburtstag;Vertreter\nKlara;klara@example.invalid;;\nKlara;KLARA@example.invalid;;\n'
        preview=self.call('studio.import',csv=raw)
        self.assertEqual((preview['count'],preview['duplicates']),(1,1))
        with self.assertRaises(ValueError):self.call('studio.import',csv=raw+" ",commit=preview['checksum'])
        self.call('studio.import',csv=raw,commit=preview['checksum'])
        with self.assertRaises(ValueError):self.call('studio.import',csv=raw)
        self.assertEqual(len(self.call('state')['members']),7)

    def test_lead_notes_and_courses_waitlist(self):
        self.call('studio.lead',day=today(),name='Tom Test',email='tom@example.invalid',consent='yes')
        lead=self.call("state")['leads'][0]['id']
        self.call('studio.convert',id=lead)
        with self.assertRaises(ValueError):self.call('studio.convert',id=lead)
        self.call('studio.plan',member_id=1,body="Testplan")
        self.call('studio.note',member_id=1,body="Intern")
        self.call('studio.course',title='Probetraining',coach='Silke',kind='Kurs',starts=self.tomorrow+'T13:00',capacity=1)
        k=self.login('mitglied')
        v=self.call('state',k)
        self.assertFalse(v['notes'])
        self.assertEqual(v['plans'][0]['body'],'Testplan')
        cid=v['courses'][0]['id']
        self.call('studio.book',id=cid,member_id=5,intent="book",revision=0,request_id="kurs-test-01")
        self.call('member.booking',k,id=cid,version=1,intent="wait",revision=1,request_id="kurs-test-02")
        self.assertEqual(self.call('state',k)['courses'][0]['position'],2)
        course=self.call('state')['courses'][0]
        self.call('studio.unbook',id=cid,member_id=5,intent="cancel",revision=course["revision"],
                  booking_id=course["bookings"][0]["booking_id"],request_id="kurs-test-03")
        self.assertEqual(self.call('state',k)['courses'][0]['position'],1)

    def test_coupons_once_and_tariff_snapshot(self):
        mid=self.person()
        self.call('studio.coupon',code='GUT',cents=990,expires=self.tomorrow)
        cid=self.book(mid,7,coupon="gut")['id']
        with self.assertRaises(ValueError):self.book(mid,7,'next',coupon='GUT')
        self.call('studio.toggle_tariff',id=7)
        with self.assertRaises(ValueError):self.book(mid,7,'future')
        self.assertTrue(self.call('access.issue',contract_id=cid)['token'])


class Web(unittest.TestCase):
    def test_http_boundaries_and_session(self):
        with tempfile.TemporaryDirectory() as tmp, build(Path(tmp)/'http.db') as srv:
            worker=threading.Thread(target=srv.serve_forever)
            worker.start()
            def request(data=None,path='/api',**overrides):
                headers={'Origin':'http://'+srv.addr,'X-Start':srv.secret,'Content-Type':'application/json',**overrides}
                with closing(http.client.HTTPConnection(srv.addr,timeout=5)) as client:
                    client.request('GET' if data is None else 'POST',path,None if data is None else json.dumps(data),headers)
                    resp=client.getresponse()
                    return resp.status,resp.read()
            try:
                self.assertEqual(request(path='/')[0],200)
                self.assertEqual(request(path='/static/../studio.py')[0],404)
                self.assertEqual(request(path='/',Host="example.invalid")[0],403)
                self.assertEqual(request(dict(op='info'),Origin="https://example.invalid")[0],403)
                self.assertEqual(request(dict(op='info'),**{'X-Start':'unbekannt'})[0],403)
                self.assertEqual(request(dict(op='state',_site='Nord'))[0],401)
                token=json.loads(request(dict(op='login',login='admin'))[1])['session']
                self.assertEqual(request(dict(op='state',_site='Nord'),**{'X-Session':token})[0],200)
            finally:
                srv.shutdown()
                worker.join(5)
