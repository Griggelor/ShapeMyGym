"""Mitglied, Gerät, Portal und Zentrale auf Wegwerfbeständen mit echtem mTLS."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, closing
from datetime import timedelta
import json
from pathlib import Path
import secrets
import socket
import ssl
import tempfile
import threading
import unittest

from app import app319, geraet318, netz318, team316, zentrale318, server_backup
from app.common import AppError, SITES, berlin
from app.daemon315 import serve
from app.errors import SessionExpired
from mitglieder319 import bridge, configuration
from scripts.mobileprobe39 import request
from scripts.teamprofil316 import create, executable, native_supported

M,O=SITES
HOST=netz318.LOCAL


@contextmanager
def running(window):
    worker=threading.Thread(target=window.serve_forever,args=(.05,),daemon=True)
    worker.start()
    try:yield
    finally:
        window.shutdown()
        worker.join()


def course(s,admin,site=M):
    at=(berlin().date()+timedelta(days=2)).isoformat()+'T18:00'
    s.request(admin,'studio.course',dict(_site=site,starts=at,title='Rückenfit',coach='Mira',kind='Kurs',capacity=7))


def member(s,site,pw):
    return s.request('','register',dict(login=site.lower(),password=pw,site=site,
                    name=('Lena' if site==M else 'Tim')+' Test',birth='1990-08-08',
                    consent='yes',email=site.lower()+'@example.invalid'))['session']


@unittest.skipUnless(native_supported() or executable(),'OpenSSL für temporäre Testzertifikate erforderlich')
class MemberTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.folder=Path(temp.name)/'Profile Ä'
        cls.catalog=create(cls.folder)
        cls.clients=[]
        for item in cls.catalog:
            tls=team316.context(cls.folder/item['label'],False)
            tls.shapemygym_pin=team316.fingerprint(cls.folder/'Server'/'station.crt')
            cls.clients.append(tls)

    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)/'Versuch'
        self.start()
        self.pw=secrets.token_urlsafe(27)
        self.admin=self.s.request('','setup',dict(password=self.pw))['session']
        self.portal=member(self.s,M,self.pw)

    def start(self):
        self.stack=serve(self.root,team=self.folder/'Server')
        self.http=self.stack.__enter__()
        self.addCleanup(self.stack.__exit__,None,None,None)
        self.s=self.http.service
        self.port=self.s.team.port
        self.p=self.http.pairing

    def manage(self,op,site=M,**d):
        return self.s.request(self.admin,op,dict(d,_site=site))

    def grant(self,site=M,index=0,app=True):
        self.manage('team.grant',site,device=self.catalog[index]['device'],request_id=secrets.token_hex(10),
                    user='admin',hours=1,**({'app':app} if app is not None else {}))
        return self.manage('team.list',site)['devices'][0]

    def revoke(self,record):
        self.manage('team.revoke',id=record['id'],device=record['device'],request_id=secrets.token_hex(10))

    def control(self,op='devices.account',**d):
        return self.p.control(self.portal,op,dict(d,_site=M))

    def api(self,route,key='',expected=200,index=0,**payload):
        if route not in ('signin','link','logout','ticket','check'):payload.setdefault('version',1)
        status,result=app319.exchange(self.clients[index],self.port,HOST,key,route,payload)
        self.assertEqual(status,expected,(route,result.get('code')))
        return result

    def signin(self,site=M,index=0,expected=200):
        return self.api('signin',login=site,password=self.pw,index=index,expected=expected).get('device')

    def test_explicit_permission_member_only_and_revoke(self):
        self.signin(expected=401)
        old=self.grant(app=None)
        self.assertFalse(old['app'])
        self.signin(expected=401)
        self.revoke(old)
        with self.assertRaises(AppError):self.grant(app=1)
        grant=self.grant()
        self.assertTrue(grant['app'])
        self.api('signin',login='admin',password=self.pw,expected=401)
        manager_sessions=set(self.s.sessions)
        key=self.signin()
        self.assertEqual(set(self.s.sessions),manager_sessions)
        self.assertFalse(self.s.team.sessions)
        self.assertEqual(self.api('home',key)['site'],M)
        self.assertEqual(self.api('check',key),dict(active=True))
        for token in (self.portal,self.admin):self.api('home',token,401)
        with self.assertRaises(SessionExpired):self.s.request(key,'state',dict(_site=M))
        self.assertEqual(team316.exchange(self.clients[0],self.port,key,dict(op='remote.board',_site=M))[0],401)
        with self.assertRaises(SessionExpired):self.p.call(key,'member.home',dict(version=1))
        self.revoke(grant)
        self.grant()
        self.api('check',key,401)
        self.api('home',key,401)
        self.assertFalse(self.control()['items'])
        self.api('home',self.signin())

    def test_two_sites_and_account_version(self):
        self.grant()
        self.grant(O,1)
        other=member(self.s,O,self.pw)
        self.signin(O,expected=401)
        self.signin(M,1,401)
        key=self.signin(O,1)
        self.api('home',key,401)
        self.assertEqual(self.api('home',key,index=1)['site'],O)
        self.assertFalse(self.control()['items'])
        for d in ({'role':'admin'},{'_site':M},{'member_id':1},{'op':'state'},{'user':'admin'},{'session':self.portal}):
            self.api('home',key,400,1,**d)
        self.s.request(other,'studio.password',dict(_site=O,old=self.pw,password=secrets.token_urlsafe(20)))
        self.api('home',key,401,1)

    def test_one_time_code_parent_logout_and_account_lock(self):
        self.grant()
        self.grant(O,1)
        code=self.control('devices.pair',label='Testgerät')['code']
        self.api('link',index=1,expected=401,code=code)
        key=self.api('link',code=code)['device']
        self.api('link',expected=401,code=code)
        self.api('home',key)
        independent=self.signin()
        items=self.control()['items']
        self.assertEqual(len(items),2)
        self.assertEqual(sum(x['current'] for x in items),1)
        self.s.request(self.portal,'logout',{})
        self.api('home',key,401)
        self.api('home',independent)
        self.portal=self.s.request('','login',dict(login=M,password=self.pw))['session']
        item,=self.control()['items']
        self.control('devices.block',id=item['id'])
        self.api('home',independent,401)
        key=self.signin()
        mid=self.manage('state')['members'][0]['id']
        cid=self.manage('studio.contract',member_id=mid,tariff_id=5,request_id='app319-test-vertrag',confirm='yes')['id']
        self.assertEqual(self.api('ticket',key,contract_id=cid).keys(),{'qr','ttl'})
        lock=dict(request_id='app319-verlust',id='all',confirmed=True)
        self.assertEqual(self.control('devices.block',**lock)['tickets'],1)
        self.api('home',key,401)
        replacement=self.signin()
        self.assertTrue(self.control('devices.block',**lock)['duplicate'])
        self.api('home',replacement)

    def test_member_booking_mail_repeat_and_restart(self):
        self.grant()
        course(self.s,self.admin)
        key=self.signin()
        entry,=self.api('home',key)['courses']
        payload=dict(request_id='app319-kurs-1',intent='book',id=entry['id'],revision=entry['revision'])
        with ThreadPoolExecutor(2) as pool:
            result=list(pool.map(lambda _:self.api('booking',key,**payload),range(2)))
        self.assertEqual(result[0]['id'],result[1]['id'])
        self.assertEqual(self.api('home',key)['courses'][0]['position'],1)
        self.api('booking',key,expected=400,**dict(payload,intent='cancel'))
        mail=dict(request_id='app319-mail-1',topic='device',subject='Sitz',body='Die Lehne wackelt.')
        self.api('message',key,**mail)
        self.api('message',key,**mail)
        self.assertEqual(len(self.api('home',key)['mailbox']['items']),1)
        self.stack.__exit__(None,None,None)
        self.start()
        self.api('home',key,401)
        key=self.signin()
        self.assertEqual(self.api('receipt',key,request_id=mail['request_id'])['status'],'confirmed')
        self.assertEqual(self.api('home',key)['courses'][0]['position'],1)
        self.api('logout',key)
        self.api('home',key,401)

    def test_rolling_grants_for_both_sites_and_paths(self):
        self.grant()
        self.grant(O,1)
        member(self.s,O,self.pw)
        self.p.clock=lambda:10
        first=self.control('devices.pair',label='Testplatz')['code']
        # Einlösung im lokalen App-Zugang, danach Anmeldungen am Teamplatz.
        local=self.p.call('','devices.activate',dict(code=first))['device']
        self.p.call(local,'devices.logout',{})
        for _ in range(4):
            self.api('logout',self.signin())
        self.assertEqual(self.control()['items'],[])
        self.p.clock=lambda:69.99
        code=self.control('devices.pair',label='Warten')['code']
        self.api('link',expected=429,code=code)
        with self.assertRaises(AppError) as err:
            self.p.call('','devices.activate',dict(code=code))
        self.assertEqual(err.exception.status,429)
        self.assertTrue(self.control()['items'][0]['pending'])
        self.signin(expected=429)
        self.assertEqual(self.api('home',self.signin(O,1),index=1)['site'],O)
        self.p.clock=lambda:70
        new=self.api('link',code=code)['device']
        self.assertEqual(self.api('home',new)['site'],M)
        self.assertFalse(self.control()['items'][0]['pending'])

    def test_one_last_grant_across_two_authorized_desks(self):
        self.grant()
        self.grant(M,1)
        self.p.clock=lambda:10
        for _ in range(4):
            self.api('logout',self.signin())
        def connect(i):
            return app319.exchange(self.clients[i],self.port,HOST,'','signin',
                                   dict(login=M,password=self.pw))[0]
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(connect,(0,1))),[200,429])
        self.assertEqual(len(self.control()['items']),1)
        self.assertFalse(self.p.verifying)

    def test_loss_report_cancels_pending_approval_only_once(self):
        from tests.ersatz import substitute
        self.grant()
        original=app319.checkpw
        checking,finish=threading.Event(),threading.Event()
        notice=dict(request_id='app343-test-meldung',id='all',confirmed=True)
        def pause(*args):
            result=original(*args)
            checking.set()
            if not finish.wait(10):raise RuntimeError('Testzeit überschritten')
            return result
        with substitute(app319,'checkpw',pause), ThreadPoolExecutor(1) as pool:
            pending=pool.submit(self.signin,expected=401)
            try:
                self.assertTrue(checking.wait(10))
                self.assertEqual(self.control('devices.block',**notice)['items'],[])
            finally:
                finish.set()
            self.assertIsNone(pending.result(timeout=12))
        self.assertFalse(self.p.verifying)
        self.assertFalse(self.control()['items'])
        replacement=self.signin()
        self.assertTrue(self.control('devices.block',**notice)['duplicate'])
        self.api('home',replacement)

    def test_idle_boundary_rolls_back_booking_and_receipt(self):
        from tests.ersatz import substitute
        self.grant()
        course(self.s,self.admin)
        self.p.clock=lambda:10
        key=self.signin()
        entry,=self.api('home',key)['courses']
        payload=dict(request_id='app343-test-kurs',intent='book',id=entry['id'],revision=entry['revision'])
        original=self.s.dispatch
        def at_boundary(db,ctx,op,d):
            result=original(db,ctx,op,d)
            if op=='member.booking':
                self.p.clock=lambda:910
            return result
        with substitute(self.s,'dispatch',at_boundary):
            self.api('booking',key,expected=401,**payload)
        key=self.signin()
        self.assertEqual(self.api('receipt',key,request_id=payload['request_id'])['status'],'unconfirmed')
        self.assertEqual(self.api('home',key)['courses'][0]['revision'],entry['revision'])
        self.api('booking',key,**payload)
        self.assertEqual(self.api('home',key)['courses'][0]['position'],1)

    def test_database_error_does_not_extend_device_lifetime(self):
        from tests.ersatz import substitute
        self.grant()
        self.p.clock=lambda:10
        key=self.signin()
        engine=self.s.engine
        saved=engine.transaction
        @contextmanager
        def failed_commit():
            with saved() as db:
                yield db
                raise RuntimeError("Schreibprobe abgebrochen")
        self.p.clock=lambda:300
        with substitute(engine,'transaction',failed_commit), self.assertRaises(RuntimeError):
            self.s.team.members.call(self.catalog[0]['device'],key,'member.home',dict(version=1))
        self.assertEqual(self.control()['items'][0]['ttl'],610)
        self.p.clock=lambda:910
        self.api('check',key,401)

    def test_expired_portal_releases_slot_even_after_dispatch(self):
        from tests.ersatz import substitute
        self.grant()
        code=self.control('devices.pair',label='Testplatz')['code']
        key=self.api('link',code=code)['device']
        original=self.s.dispatch
        def expire(db,ctx,op,d):
            result=original(db,ctx,op,d)
            if op=='member.home':
                with self.s.guard:
                    self.s.sessions.pop(self.portal)
            return result
        with substitute(self.s,'dispatch',expire):
            self.api('home',key,401)
        self.assertFalse(self.p.devices)

    def test_account_bound_window_is_shared_with_portal(self):
        self.grant()
        budget=self.s.member_logins
        budget.clock=lambda:20
        # Vorbelegte Plätze im synthetischen Test. Keine Kennwortversuchsreihe.
        for _ in range(5):budget.member(M,M.upper())
        self.signin(expected=429)
        with self.assertRaises(AppError) as blocked:
            self.s.request('','login',dict(login=M.lower(),password=self.pw))
        self.assertEqual(blocked.exception.status,429)
        self.manage('team.list')
        self.assertEqual(self.s.failures,[])
        budget.clock=lambda:80
        self.api('home',self.signin())

    def test_idle_without_activity_despite_periodic_checks(self):
        self.grant()
        self.p.clock=lambda:4
        key=self.signin()
        self.p.clock=lambda:903
        self.api("home",key)
        self.p.clock=lambda:1802
        self.assertTrue(self.api("check",key)["active"])
        self.p.clock=lambda:1803
        self.api("check",key,401)
        self.api("home",key,401)
        self.api("home",self.signin())

    def test_throttle_expiry_restricted_protocol(self):
        self.grant()
        self.p.clock=lambda:4
        for i in range(5):self.api('link',expected=401,code='0000000000')
        self.signin(expected=429)
        self.p.clock=lambda:70
        key=self.signin()
        # Ein gleichzeitig ablaufender lokaler HTTPS-Zugang muss seine
        # eigene Sitzung ohne verschachtelte DB-Schreibsperre abmelden.
        prior=self.s.request('','login',dict(login=M,password=self.pw))['session']
        self.p.devices[b'lokal']=dict(independent=True,parent=prior,until=160)
        self.p.clock=lambda:3701
        self.api('home',key,401)
        self.assertNotIn(prior,self.s.sessions)
        for path,header,expect in (('state',{},404),('home',{'X-Session':self.admin},403),
                ('home',{'Origin':'http://127.0.0.1'},403),('home',{'Host':'fremd.invalid'},403)):
            with netz318.connection(self.clients[0],self.port) as c:
                c.request('POST','/v1/app/'+path,'{}',dict({'Content-Type':'application/json'},**header))
                self.assertEqual(c.getresponse().status,expect)

    def test_desktop_code_and_direct_no_remote_key_or_http_password(self):
        grant=self.grant()
        # Sechs reguläre Verbindungen in getrennten Zeitfenstern.
        self.p.clock=lambda:0
        ctx=self.clients[0]
        for direct,mode in ((False,'logout'),(True,'logout'),(False,'revoke'),(True,'revoke'),
                            (False,'account'),(True,'account')):
            if mode=='account':self.p.clock=lambda:60
            with bridge(ctx,self.port,HOST) as w,running(w):
                if direct:w.signin(M,self.pw)
                self.assertEqual(w.server_address[0],HOST)
                url='http://'+w.addr+'/'
                h={'X-Start':w.secret}
                for path in ('/static/main.js','/api','/static/index.html','/v1/team'):
                    self.assertEqual(request(url,path)[0],404)
                self.assertNotIn(w.secret.encode(),request(url,'/')[1])
                self.assertEqual(request(url,'/v1/signin','{}',headers=h)[0],404)
                self.assertEqual(request(url,'/v1/start','{}')[0],401)
                self.assertEqual(request(url,'/v1/start','{}',headers={**h,'Origin':'null'})[0],403)
                status,body,_=request(url,'/v1/start','{}',headers=h)
                self.assertEqual(status,200)
                if not direct:
                    self.assertFalse(json.loads(body)['connected'])
                    value=self.control('devices.pair',label='Privater Platz')['code']
                    status,body,_=request(url,'/v1/link',json.dumps(dict(code=value)),headers=h)
                    self.assertEqual(status,200)
                local=json.loads(body)['device']
                self.assertNotIn(w.remote.encode(),body)
                self.assertEqual(request(url,'/v1/start','{}',headers=h)[0],401)
                raw='{"version":1}'
                self.assertEqual(request(url,'/v1/home',raw,w.remote)[0],401)
                self.assertEqual(request(url,'/v1/home',raw,local)[0],200)
                self.api('home',local,401)
                remote=w.remote
                if mode=='logout':
                    self.assertEqual(request(url,'/v1/logout','{}',local)[0],200)
                elif mode=='revoke':
                    self.revoke(grant)
                    grant=self.grant()
                else:
                    item,=self.control()['items']
                    self.control('devices.block',id=item['id'])
                # Eine zweite Tab-Kopie besitzt noch die lokal gültige Kennung.
                stale=json.dumps(dict(version=1,request_id='kopierter-tab-319',topic='other',
                                      subject='Test',body='Dieser Eintrag muss ausbleiben.'))
                self.assertEqual(request(url,'/v1/message',stale,local)[0],401)
                self.assertEqual(request(url,'/v1/check','{}',local)[0],401)
                self.assertEqual(request(url,'/v1/home',raw,local)[0],401)
                self.assertEqual(request(url,'/v1/start','{}',headers=h)[0],401)
                self.assertFalse(self.control()['items'])
                self.api('home',remote,401)
                self.assertFalse(self.s.request(self.portal,'member.home',dict(_site=M,version=1))['mailbox']['items'])

    @unittest.skipUnless(server_backup.available(),'Verschlüsselte Übergabedatei benötigt')
    def test_device_import_second_loopback_address_and_pin(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)
            local=path/'Zentrale'
            base=path/'Import'
            address='127.0.0.2'
            with closing(socket.socket()) as a,closing(socket.socket()) as b:
                a.bind((address,0))
                b.bind((address,0))
                port=a.getsockname()[1]
                settings=dict(bind=address,peers=[HOST],team=port,monitor=b.getsockname()[1],maintenance=False)
            zentrale318.save(local,settings,None,True)
            with self.assertRaises(AppError):configuration('Team-01',root=local)
            item=geraet318.export(local,'Team-01')
            geraet318.install(base,item['file'],item['code'],'Team-01')
            with serve(local/'Versuch',team=local/'Teamprofile'/'Server',team_port=port,bind=address,peers=[HOST]) as h:
                service=h.service
                admin=service.request('','setup',dict(password=self.pw))['session']
                member(service,M,self.pw)
                service.request(admin,'team.grant',dict(_site=M,app=True,user='admin',hours=1,
                                device=item['info']['fingerprint'],request_id='app319-import'))
                cfg=configuration('Team-01',devices=base)
                with bridge(*cfg) as w:
                    w.signin(M,self.pw)
                    self.assertEqual(w.send('home',dict(version=1))[1]['site'],M)
                    cfg[0].shapemygym_pin='0'*64
                    with self.assertRaises(ssl.SSLError):w.send('home',dict(version=1))
