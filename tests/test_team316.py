"""Echte TLS-Verbindungen im isolierten Wegwerfbestand. Kein realer Teamzugang."""
from contextlib import closing
import http.client
import json
from pathlib import Path
import secrets
import ssl
import tempfile
import threading
import time
import unittest

from app.common import AppError, SITES
from app.daemon315 import serve
from app.server_backup import available, create_key, create_backup, restore_backup
from app.team316 import HOST,context,exchange,fingerprint
from scripts.teamprofil316 import create, executable, native_supported, validate_pair
from team316 import bridge

M,O=SITES


@unittest.skipUnless(native_supported() or executable(),'OpenSSL für temporäre Testzertifikate erforderlich')
class TeamTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.folder=Path(temp.name)/'Profile Ä'
        cls.catalog=create(cls.folder)
        cls.fp=cls.catalog[0]['device']
        cls.client=context(cls.folder/'Team-01',False)
        cls.other=context(cls.folder/'Team-02',False)

    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)/'Versuch'
        stack=serve(self.root,team=self.folder/'Server')
        h=stack.__enter__()
        self.addCleanup(stack.__exit__,None,None,None)
        self.s=h.service
        self.port=self.s.team.port
        self.pw=secrets.token_urlsafe(27)
        self.manager=self.s.request('','setup',dict(password=self.pw))['session']

    def manager_call(self,op,site=M,**d):
        return self.s.request(self.manager,op,dict(d,_site=site))

    def grant(self,user='admin',site=M,fp=None,rid='erlaubnis-316',hours=8):
        return self.manager_call('team.grant',site,device=fp or self.fp,request_id=rid,user=user,hours=hours)

    def api(self,op,session='',site=M,want=200,client=None,**d):
        code,data=exchange(client or self.client,self.port,session,dict(d,op=op,_site=site))
        self.assertEqual(code,want,list(data.keys()))
        return data

    def login(self,**params):
        return self.api('login',login=params.pop('login','admin'),password=params.pop('password',self.pw),**params)

    def test_scoped_login_and_logout(self):
        self.assertEqual(fingerprint(self.folder/'Team-01'/'station.crt'),self.fp)
        self.login(want=401)
        self.grant(site=O)
        self.login(want=401,password=secrets.token_urlsafe(10))
        auth=self.login()
        self.assertEqual(auth['site'],O)
        key=auth['session']
        self.api('remote.board',key,M,want=403)
        self.api('remote.board',key,O,client=self.other,want=401)
        self.api('remote.board',self.manager,O,want=401)
        self.assertNotIn(key,self.s.sessions)
        for op in ('state','finance.run','access.scan','server.backup','devices.list','remote.roster','team.grant','setup'):
            self.api(op,key,O,want=403)
        self.api('logout',key,O)
        self.api('remote.board',key,O,want=401)

    def test_scope_and_version(self):
        self.manager_call('studio.user',O,login='sonne',password=self.pw,role='tech')
        with self.assertRaises(AppError):self.grant('sonne',M)
        self.grant('sonne',O)
        staff=self.s.request('','login',dict(login='sonne',password=self.pw))['session']
        for op in ('team.list','team.grant','team.revoke'):
            with self.assertRaises(AppError):self.s.request(staff,op,dict(_site=O))
        key=self.login(login='sonne')['session']
        self.api('remote.board',key,O)
        self.manager_call('studio.toggle_user',O,login='sonne')
        self.api('remote.board',key,O,want=401)
        self.manager_call('studio.toggle_user',O,login='sonne')
        self.login(login='sonne',want=401)
        self.assertFalse(self.manager_call('team.list',O)['devices'][0]['active'])

    def test_device_receipts_and_revocation(self):
        self.assertFalse(self.grant()['repeat'])
        self.assertTrue(self.grant()['repeat'])
        with self.assertRaises(AppError):self.grant(site=O)
        with self.assertRaises(AppError):self.grant(site=O,rid='anderer-standort')
        key=self.login()['session']
        old=self.manager_call('team.list')['devices'][0]
        revoke=dict(id=old['id'],device=self.fp,request_id='sperren-316-1')
        with self.assertRaises(AppError):self.manager_call('team.revoke',O,**revoke)
        self.manager_call('team.revoke',M,**revoke)
        self.api('remote.board',key,want=401)
        self.assertTrue(self.grant()['repeat'])
        self.login(want=401)
        self.grant(rid='erlaubnis-neu-316')
        self.assertTrue(self.manager_call('team.revoke',M,**revoke)['repeat'])
        self.api('remote.board',key,want=401)
        revoke.update(request_id='sperren-316-2')
        with self.assertRaises(AppError):self.manager_call('team.revoke',M,**revoke)
        self.assertTrue(self.login()['session'])

    def test_preflight_invalid_profile_and_expired_certificate(self):
        from contextlib import redirect_stdout
        import betrieb316,io
        from betrieb316 import profiles_ready
        import shutil
        validate_pair(self.folder)
        foreign=self.root/'other'
        create(foreign,number=1)
        shutil.copyfile(self.folder/'Team-01'/'ca.crt',foreign/'Team-01'/'ca.crt')
        with self.assertRaises(ssl.SSLCertVerificationError):validate_pair(foreign)
        def expired(folder):
            raise ssl.SSLCertVerificationError('certificate has expired')
        original=betrieb316.validate_pair
        try:
            betrieb316.validate_pair=expired
            with self.assertRaises(AppError):profiles_ready(self.folder,True)
            with redirect_stdout(io.StringIO()):self.assertFalse(profiles_ready(self.folder,False))
        finally:betrieb316.validate_pair=original

    def test_authority_rotation_invalidates_existing_grants(self):
        self.grant()
        token=self.login()['session']
        self.s.team.authority='0'*64
        self.api('team.me',token,want=401)
        self.login(want=401)
        self.assertFalse(self.manager_call('team.list')['devices'][0]['active'])

    def test_expiry_and_next_session(self):
        for hours in (0,-1,25,True):
            with self.assertRaises(AppError):self.grant(hours=hours)
        self.grant()
        first=self.login()['session']
        second=self.login()['session']
        self.api('team.me',first,want=401)
        self.api('team.me',second)
        self.s.team.sessions[second]=(*self.s.team.sessions[second][:2],time.monotonic()-1)
        self.api('team.me',second,want=401)
        with self.s.engine.transaction() as db:
            k='team.1.cert.'+self.fp
            record=json.loads(db.execute('SELECT value FROM meta WHERE key=?',(k,)).fetchone()[0])
            record['until']=int(time.time())-10
            db.execute('UPDATE meta SET value=? WHERE key=?',(json.dumps(record),k))
        self.login(want=401)

    def test_remote_and_duplicates(self):
        self.grant()
        token=self.login()['session']
        req=dict(kind='reader',request_id='team-316-report')
        case=self.api('remote.report',token,**req)['case']
        self.assertTrue(self.api('remote.report',token,**req)['repeat'])
        self.assertEqual(self.manager_call('remote.board',O)['summary']['open'],0)
        self.assertEqual(self.manager_call('remote.board',M)['summary']['open'],1)
        ack=self.api('remote.ack',token,id=case['id'],revision=case['revision'],request_id='team-316-ack1')
        self.assertEqual(ack['case']['state'],'accepted')
        self.api('remote.close',token,id=case['id'],revision=case['revision'],outcome='checked',
                 request_id='team-316-close',want=409)
        self.api('remote.close',token,id=case['id'],revision=ack['case']['revision'],outcome='checked',
                 request_id='team-316-close')
        self.assertEqual(self.manager_call('remote.board')['summary']['open'],0)

    def test_no_client_cert_or_foreign_ca(self):
        self.grant()
        other=self.root/'foreign'
        create(other,number=1)
        missing=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        missing.load_verify_locations(cafile=str(self.folder/'Server'/'ca.crt'))
        for ctx in (missing,context(other/'Team-01',False),context(self.folder/'Server',False)):
            with self.assertRaises((OSError,http.client.HTTPException)):self.login(client=ctx)
        self.assertTrue(self.login()['session'])

    def test_rate_limit_separate_from_local(self):
        self.grant()
        for _ in range(5):self.login(password='Falsch',want=401)
        self.login(want=429)
        self.assertEqual(self.s.failures,[])
        self.manager_call('team.list')

    def test_team_account_budget_is_independent_of_device(self):
        self.grant()
        self.grant(fp=self.catalog[1]['device'],rid='team343-zweites-geraet')
        window=self.s.team.attempts
        window.clock=lambda:11
        for _ in range(5):window.reserve(('team',M,'admin'))
        self.login(want=429)
        self.login(client=self.other,want=429)
        self.assertFalse(self.s.failures)
        self.manager_call('team.list')
        window.clock=lambda:71
        self.assertTrue(self.login(client=self.other)['session'])

    def test_own_loopback_bridge(self):
        self.grant()
        with bridge(self.folder/'Team-01',self.port) as client:
            worker=threading.Thread(target=client.serve_forever,args=(.1,),daemon=True)
            worker.start()
            try:
                def post(path,op,start,origin=None):
                    with closing(http.client.HTTPConnection(HOST,client.server_port,timeout=10)) as conn:
                        conn.request('POST',path,json.dumps(dict(op=op,_site=M,login='admin',password=self.pw)),
                            {'Origin':origin or 'http://'+client.addr,'X-Start':start,'Content-Type':'application/json'})
                        r=conn.getresponse()
                        return r.status,r.read()
                self.assertEqual(post('/api','login','')[0],403)
                self.assertEqual(post('/api','login',client.secret,'https://example.invalid')[0],403)
                self.assertEqual(post('/api','state',client.secret)[0],403)
                code,result=post('/api','login',client.secret)
                self.assertEqual(code,200)
                self.assertNotIn(self.pw.encode(),result)
                self.assertNotIn(b'PRIVATE KEY',result)
            finally:client.shutdown();worker.join()

    @unittest.skipUnless(available(),'Sicherungsbibliothek fehlt')
    def test_restore_clears_grants_and_outbox(self):
        self.grant()
        key=self.root/'key'
        archive=self.root/'test.studioarchiv'
        create_key(key)
        with self.s.engine.transaction() as db:
            db.execute("INSERT INTO meta VALUES('alarm.1.test','1')")
        from app.server_backup import seal_backup
        snap=None
        for _ in range(100):
            snap=self.s.admission.stage(self.root/'bestand')
            if snap is not None:break
            time.sleep(.02)
        self.assertIsNotNone(snap)
        seal_backup(snap,archive,key)
        new=self.root/'wiederhergestellt'
        new.mkdir(mode=0o700)
        restore_backup(archive,new/'bestand',key)
        with serve(new,team=self.folder/'Server') as h:
            with h.service.engine.transaction() as db:
                self.assertFalse(db.execute("SELECT 1 FROM meta WHERE key GLOB 'team.1.*' OR key GLOB 'alarm.1.*'").fetchone())
            code,_=exchange(self.client,h.service.team.port,'',dict(op='login',_site=M,login='admin',password=self.pw))
            self.assertEqual(code,401)
