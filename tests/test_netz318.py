"""Direktverbindung zwischen getrennten Testadressen. Kein Datenverkehr aus dem Rechner."""
from contextlib import closing
import http.client
import json
from pathlib import Path
import secrets
import shutil
import socket
import ssl
import tempfile
import threading
import unittest

from app import monitor317,netz318
from app.alarm316 import address
from app.common import AppError,SITES
from app.daemon315 import serve
from app.team316 import context,exchange,fingerprint
from betrieb316 import child,finish
from betrieb317 import station
from scripts.serverprobe315 import exchange as local,ready
from scripts.teamprofil316 import create,executable,native_supported
from scripts.verbundprobe316 import until
from team316 import bridge

HERE='127.0.0.1'
SERVER='127.0.0.2'
OTHER='127.0.0.3'
M,O=SITES


class Routes(unittest.TestCase):
    def test_local_default(self):
        self.assertEqual(netz318.validate(),(HERE,()))
        with self.assertRaises(AppError):netz318.validate(HERE,[OTHER])

    def test_private_and_test_networks(self):
        self.assertEqual(netz318.validate(SERVER,[HERE]),(SERVER,(HERE,)))
        for addr in ('10.0.0.2','172.16.0.1','172.31.255.254','192.168.10.1'):
            peers=['10.0.0.5','192.168.10.7']
            self.assertEqual(netz318.validate(addr,peers),(addr,tuple(peers)))

    def test_canonical_addresses_only(self):
        for addr in ('0.0.0.0','::1','localhost','192.0.2.1','172.15.255.254','172.32.0.1','169.254.1.1',
                     '10.0.0.255','192.168.1.0','10.0.0.1/32','127.1','127.0.0.1:8080',' 127.0.0.1',
                     '10.0.0.01','127.0.0.1\n','',None,1,True,{},['127.0.0.1']):
            with self.subTest(addr=addr),self.assertRaises(AppError):netz318.host(addr)

    def test_explicit_restricted_peers(self):
        for invalid in (None,(),[SERVER],[HERE,HERE],HERE,['10.1.1.1'],[OTHER,'192.0.2.1'],
                        ['127.0.0.'+str(i) for i in range(10,19)]):
            with self.subTest(peers=invalid),self.assertRaises(AppError):netz318.validate(SERVER,invalid)
        with self.assertRaises(AppError):netz318.validate('10.0.0.1',[HERE])

    def test_early_failure_no_new_profile(self):
        with tempfile.TemporaryDirectory() as loc:
            test=Path(loc)/'Verbund'
            with self.assertRaises(AppError),station(test,threading.Event(),bind=SERVER):pass
            with self.assertRaises(AppError),monitor317.observer(test,test/'Profil',1,host='localhost'):pass
            with self.assertRaises(AppError),serve(test,bind=SERVER,peers=[HERE]):pass
            self.assertFalse(test.exists())


@unittest.skipUnless(native_supported() or executable(),'Lokale Erzeugung von Testprofilen erforderlich.')
class Direct(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        base=Path(tmp.name).resolve()
        cls.team=base/'Team'
        cls.check=base/'Prüfung'
        create(cls.team,number=2)
        create(cls.check,number=1)
        cls.tls=context(cls.team/'Team-01',False)
        cls.control=context(cls.check/'Team-01',False)
        cls.code=fingerprint(cls.team/'Team-01'/'station.crt')

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name).resolve()
        self.root=self.base/'Verbund'
        self.secret=secrets.token_urlsafe(27)

    def test_login_scope_and_revocation(self):
        with serve(self.root,team=self.team/'Server',bind=SERVER,peers=[HERE]) as app:
            self.assertEqual(app.server_address[0],HERE)
            server=app.service.team
            self.assertEqual(server.http.server_address[0],SERVER)
            admin=app.service.request('','setup',dict(password=self.secret))['session']
            params=dict(op='login',_site=M,login='admin',password=self.secret)
            self.assertEqual(exchange(self.tls,server.port,'',params,host=SERVER)[0],401)
            app.service.request(admin,'team.grant',dict(_site=M,user='admin',hours=1,
                           device=self.code,request_id='direkt-freigabe-1'))
            rc,user=exchange(self.tls,server.port,'',params,host=SERVER)
            self.assertEqual((rc,user['site']),(200,M))
            for op,site,want in [('remote.board',M,200),('remote.board',O,403),('server.status',M,403)]:
                self.assertEqual(exchange(self.tls,server.port,user['session'],dict(op=op,_site=site),host=SERVER)[0],want)
            record=app.service.request(admin,'team.list',dict(_site=M))['devices'][0]
            app.service.request(admin,'team.revoke',dict(_site=M,device=self.code,id=record['id'],
                                request_id='direkt-widerruf-1'))
            self.assertEqual(exchange(self.tls,server.port,user['session'],dict(op='team.me',_site=M),host=SERVER)[0],401)

    def test_correct_certificates_but_unlisted_address(self):
        with serve(self.root,team=self.team/'Server',bind=SERVER,peers=[OTHER]) as app, \
             monitor317.sender(self.root,self.check/'Server',0,bind=SERVER,peers=[OTHER]) as sender:
            for tls,port in ((self.tls,app.service.team.port),(self.control,sender.server_port)):
                with socket.create_connection((SERVER,port),timeout=3,source_address=(HERE,0)) as client:
                    with self.assertRaises(OSError):
                        with tls.wrap_socket(client,server_hostname=HERE):
                            self.fail('Gegenstelle vor dem TLS-Aufbau abweisen.')
            self.assertIsNone(sender.last)

    def test_profiles_not_interchangeable(self):
        with serve(self.root,team=self.team/'Server',bind=SERVER,peers=[HERE]) as app, \
             monitor317.sender(self.root,self.check/'Server',0,bind=SERVER,peers=[HERE]) as sender:
            self.assertEqual(monitor317.probe(self.tls,sender.server_port,SERVER),'tls')
            self.assertIsNone(sender.last)
            with self.assertRaises(ssl.SSLError):
                exchange(self.control,app.service.team.port,'',dict(op='team.me',_site=M),host=SERVER)
            self.assertEqual(monitor317.probe(self.control,sender.server_port,SERVER),'channel')

    def test_additional_trust_root_rejected(self):
        # Auch eine Systemlaufzeit mit vorab geladenen weiteren CAs darf kein
        # anders ausgestelltes Serverzertifikat als Profilserver akzeptieren.
        another=context(self.team/'Team-01',False)
        another.load_verify_locations(cafile=str(self.check/'Server'/'ca.crt'))
        with monitor317.sender(self.base,self.check/'Server',0,bind=SERVER,peers=[HERE]) as sender:
            sender.team.tls.load_verify_locations(cafile=str(self.team/'Server'/'ca.crt'))
            with self.assertRaises(ssl.SSLCertVerificationError),netz318.connection(another,sender.server_port,SERVER):
                pass
            self.assertIsNone(sender.last)

    def test_checked_server_fingerprint(self):
        copied=shutil.copytree(self.check/'Team-01',self.base/'Gerät')
        pin=copied/'server.sha256'
        with monitor317.sender(self.base,self.check/'Server',0,bind=SERVER,peers=[HERE]) as sender:
            pin.write_bytes(b'0'*64)
            self.assertEqual(monitor317.probe(context(copied,False),sender.server_port,SERVER),'tls')
            self.assertIsNone(sender.last)
            pin.write_bytes(fingerprint(self.check/'Server'/'station.crt').encode('ascii'))
            self.assertEqual(monitor317.probe(context(copied,False),sender.server_port,SERVER),'channel')
            self.assertIsNotNone(sender.last)

    def test_pin_malformed_or_linked(self):
        copied=shutil.copytree(self.team/'Team-01',self.base/'Gerät')
        pin=copied/'server.sha256'
        valid=fingerprint(self.team/'Server'/'station.crt').encode('ascii')
        for raw in (b'',b'0'*63,b'0'*65,b'A'*64,b'g'*64,valid+b'\n',bytes([255])*64):
            pin.write_bytes(raw)
            with self.assertRaises(AppError):context(copied,False)
        pin.unlink()
        pin.mkdir()
        with self.assertRaises(AppError):context(copied,False)
        pin.rmdir()
        source=self.base/'ausgelagert'
        source.write_bytes(valid)
        pin.hardlink_to(source)
        with self.assertRaises(AppError):context(copied,False)
        pin.unlink()
        try:pin.symlink_to(source)
        except (NotImplementedError,OSError):return
        with self.assertRaises(AppError):context(copied,False)
        source.unlink()
        with self.assertRaises(AppError):context(copied,False)

    def test_only_local_browser_and_accepted_origin(self):
        with serve(self.root,team=self.team/'Server',bind=SERVER,peers=[HERE]) as app:
            admin=app.service.request('','setup',dict(password=self.secret))['session']
            app.service.request(admin,'team.grant',dict(_site=M,user='admin',hours=1,
                                device=self.code,request_id='direkt-freigabe-2'))
            with bridge(self.team/'Team-01',app.service.team.port,host=SERVER) as gui:
                self.assertEqual(gui.server_address[0],HERE)
                worker=threading.Thread(target=gui.serve_forever,args=(.1,),daemon=True)
                worker.start()
                try:
                    for origin,expected in [('http://'+OTHER,403),('http://'+gui.addr,200)]:
                        with closing(http.client.HTTPConnection(HERE,gui.server_port,timeout=10)) as conn:
                            payload=json.dumps(dict(op='login',_site=M,login='admin',password=self.secret))
                            conn.request('POST','/api',payload,{'Content-Type':'application/json',
                                           'X-Start':gui.secret,'Origin':origin})
                            reply=conn.getresponse()
                            self.assertEqual(reply.status,expected)
                            self.assertNotIn(self.secret.encode(),reply.read())
                finally:
                    gui.shutdown()
                    worker.join()

    def test_separate_monitor_restart_and_real_manager(self):
        # Server samt Aufsicht auf .2, Team und Prüfplatz auf .1, je eigenes Verzeichnis.
        remote=self.base/'Kontrolle'
        profile=self.base/'Prüfgerät'
        client=self.base/'Teamgerät'
        with station(self.root,threading.Event(),team_port=0,monitor_port=0,require=True,
                     bind=SERVER,peers=[HERE,OTHER]) as (info,jobs):
            ready(jobs['Manager'],self.root)
            self.assertTrue(info['teamRemote'])
            for dest,part in ((profile,'Pruefprofile'),(client,'Teamprofile')):
                dest.mkdir(mode=0o700)
                for name in ('station.crt','station.key','ca.crt'):
                    shutil.copy2(self.root/part/'Team-01'/name,dest/name)
            admin=local(info,'setup',password=self.secret)['session']
            local(info,'team.grant',admin,M,user='admin',device=fingerprint(client/'station.crt'),
                  hours=1,request_id='direkt-freigabe-3')
            rc,user=exchange(context(client,False),info['teamPort'],'',
                             dict(op='login',login='admin',password=self.secret,_site=M),host=SERVER)
            self.assertEqual((rc,user['site']),(200,M))
            def connected():
                try:
                    data=monitor317.board(remote)
                    return data['status']=='ready' and data['current'] is None
                except (ValueError,OSError,http.client.HTTPException):return False
            launches=[]
            for _ in range(2):
                watcher=child('monitor317.py','--root',remote,'--profile',profile,
                              '--host',SERVER,'--port',info['monitorPort'],quiet=True)
                try:
                    until('Getrennter Prüfplatz',connected)
                    launches.append(address(remote,receiver=True)['start'])
                    self.assertIsNone(watcher.poll())
                    self.assertFalse((remote/'bestand').exists())
                    self.assertFalse((remote/'server.key').exists())
                finally:finish(watcher)
                self.assertEqual(watcher.returncode,0)
                self.assertFalse((remote/'laufend.json').exists())
            self.assertNotEqual(*launches)
            self.assertTrue(monitor317.status(self.root)['connected'])
