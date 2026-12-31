"""Profilwechsel mit drei echten Testgeräten und temporären Zertifikaten auf Loopback."""
from contextlib import contextmanager
from datetime import datetime
import json
from pathlib import Path
import secrets
import shutil
import ssl
import tempfile
import time
import unittest

from app import app319, erneuerung318 as cert, geraet318 as device, monitor317, team316
from app import wechsel320 as change, zentrale318 as center
from app.common import SITES, AppError, TZ
from app.daemon315 import serve
from einrichtung318 import Setup
from restore import lock_database
from scripts.teamprofil316 import executable,native_supported
from scripts.verbundprobe318 import config
from tests.test_app319 import member
from tests.test_erneuerung318 import substitute,interrupted

T,U,C=device.ROLES
M,O=SITES


@unittest.skipUnless(native_supported() or executable(),'OpenSSL für vorübergehende Übungszertifikate erforderlich')
class Change(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.seed=Path(tmp.name).resolve()/'Alt'
        cls.old=cert.ensure_profiles(cls.seed,days=1,threshold=0)
        cls.next=cls.seed.with_name('Neu')
        cls.new=cert.ensure_profiles(cls.next)

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()/'Zentrale mit Umlaut Ä'
        self.client=self.root.with_name('Geräte')
        shutil.copytree(self.seed,self.root)
        self.cfg=config(center.LOCAL)
        self.cfg['maintenance']=True
        self.revision=secrets.token_hex(12)
        cert._write(self.root/center.CONFIG,dict(revision=self.revision,value=self.cfg))
        self.wizard=Setup(self.root,self.client)

    def copy_pair(self,dest,*,number,days):
        self.assertEqual(number,cert.SETS[dest.name])
        shutil.copytree(self.next/dest.name,dest)

    def prepare(self,hours=1):
        with substitute(cert,'create',self.copy_pair):
            return change.prepare(self.root,hours,self.revision)

    def handover(self,label=T,ref=None):
        data=device.export(self.root,label,prepared=ref)
        self.assertNotIn('PRIVATE KEY',json.dumps(data))
        self.assertNotIn(data['code'],data['file'])
        result=device.install(self.client,data['file'],data['code'],label,replace=bool(ref))
        self.assertEqual(bool(result.get('prepared')),bool(ref))
        return data

    @contextmanager
    def station(self):
        with serve(self.root,team=self.root/'Teamprofile'/'Server',team_port=self.cfg['team']) as h, \
             monitor317.sender(self.root,self.root/'Pruefprofile'/'Server',self.cfg['monitor']) as control:
            yield h.service,control

    def test_running_preparation_explicit_commit_and_both_sites(self):
        password=secrets.token_urlsafe(27)
        def grant(site,record):
            service.request(admin,'team.grant',dict(_site=site,user='admin',app=True,
                        device=record['fingerprint'],hours=1,request_id=secrets.token_hex(12)))
        def exchange(client,route,key='',**body):
            return app319.exchange(client,self.cfg['team'],center.LOCAL,key,route,body)
        self.handover(T)
        self.handover(U)
        self.handover(C)
        prior={}
        tokens={}
        with self.station() as (service,control),lock_database(self.root/'zentrale318'):
            admin=service.request('','setup',dict(password=password))['session']
            for site,label in zip(SITES,(T,U)):
                member(service,site,password)
                info,path=device.current(self.client,label)
                prior[label]=team316.context(path,False)
                grant(site,info)
                code,result=exchange(prior[label],'signin',login=site,password=password)
                self.assertEqual(code,200)
                tokens[site]=result['device']
            plan=self.prepare()
            ref=plan['id']
            for label in device.ROLES:
                before=device.current(self.client,label)
                self.handover(label,ref)
                with self.assertRaises(AppError):device.finish(self.client,label,ref)
                self.assertEqual(device.current(self.client,label),before)
            prior[C]=team316.context(device.current(self.client,C)[1],False)
            self.assertEqual(len(device.pending(self.client)),3)
            self.assertIsNone(control.last)
            with self.assertRaises(AppError):change.commit(self.root,ref)
            for site,label in zip(SITES,(T,U)):
                self.assertEqual(exchange(prior[label],'home',tokens[site],version=1)[1]['site'],site)
        self.assertEqual(change.commit(self.root,ref)['generation'],plan['generation'])
        self.assertFalse(change.commit(self.root,ref)['changed'])
        self.assertEqual(change.status(self.root)['state'],'none')
        with self.station() as (service,control):
            admin=service.request('','login',dict(login='admin',password=password))['session']
            for label in device.ROLES:
                self.assertFalse(device.finish(self.client,label,ref)['repeat'])
                self.assertTrue(device.finish(self.client,label,ref)['repeat'])
            self.assertFalse(device.pending(self.client))
            # HEAD ist eine Geräteprüfung und darf keine betriebliche Überwachung vortäuschen.
            self.assertIsNone(control.last)
            self.assertEqual(monitor317.probe(prior[C],self.cfg['monitor']),'tls')
            self.assertEqual(monitor317.probe(team316.context(device.current(self.client,C)[1],False),
                                             self.cfg['monitor']),'channel')
            for site,other,label in ((M,O,T),(O,M,U)):
                with self.assertRaises(ssl.SSLError):
                    exchange(prior[label],'home',tokens[site],version=1)
                info,path=device.current(self.client,label)
                new=team316.context(path,False)
                self.assertEqual(exchange(new,'signin',login=site,password=password)[0],401)
                grant(site,info)
                self.assertEqual(exchange(new,'home',tokens[site],version=1)[0],401)
                self.assertEqual(exchange(new,'signin',login=other,password=password)[0],401)
                status,answer=exchange(new,'signin',login=site,password=password)
                self.assertEqual(status,200)
                self.assertEqual(exchange(new,'home',answer['device'],version=1)[1]['site'],site)

    def test_due_never_automatically_replaces_pending(self):
        ref=self.prepare()['id']
        again=self.prepare()
        self.assertTrue(again['repeat'])
        with self.assertRaises(AppError):self.prepare(hours=2)
        self.assertEqual(again['id'],ref)
        with substitute(cert,'create',interrupted):
            for resume in (True,False):
                state=cert.ensure_profiles(self.root,resume=resume)
                self.assertTrue(state['prepared'])
                self.assertEqual(state['generation'],self.old['generation'])
                self.assertFalse(center.scheduled(self.cfg,state,datetime(2027,1,1,3,tzinfo=TZ)))
            with self.assertRaises(AppError):center.save(self.root,self.cfg,self.revision)
            self.assertEqual(center.load(self.root)['revision'],self.revision)
        center.announce(self.root,self.cfg,state,False)
        summary=center.redacted(self.root)
        self.assertTrue(summary['prepared'])
        self.assertNotIn(ref,json.dumps(summary))
        with self.assertRaises(AppError):change.cancel(self.root,'0'*24)
        change.cancel(self.root,ref)
        self.assertFalse(center.redacted(self.root)['prepared'])
        self.assertEqual(cert.ensure_profiles(self.root,resume=True)['generation'],self.old['generation'])
        self.assertFalse(list(self.root.glob(change.PREFIX+'*')))

    def test_expiry_and_backward_clock(self):
        self.handover()
        plan=self.prepare()
        pack=self.handover(T,plan['id'])
        for stamp in (plan['created']-1,plan['until'],plan['until']+301):
            with substitute(time,'time',lambda:stamp):
                with self.assertRaises(AppError):device.unpack(pack['file'],pack['code'])
                with self.assertRaises(AppError):change.commit(self.root,plan['id'])
                with self.assertRaises(AppError):device.export(self.root,T,prepared=plan['id'])
        with substitute(time,'time',lambda:plan['until']):
            self.assertEqual(change.status(self.root)['state'],'expired')
            self.assertTrue(device.pending(self.client)[0]['expired'])
            self.assertFalse(cert.ensure_profiles(self.root,resume=True)['changed'])
            self.assertTrue(device.finish(self.client,T,plan['id'],discard=True)['discarded'])
            change.cancel(self.root,plan['id'])
        self.assertEqual(cert.inspect_profiles(self.root)['generation'],self.old['generation'])

    def test_server_deadline_independent_of_client_clock(self):
        self.handover()
        plan=self.prepare()
        self.handover(T,plan['id'])
        old=device.current(self.client,T)
        change.commit(self.root,plan['id'])
        with self.station():
            with substitute(change,'_now',lambda:plan['until']),self.assertRaises(AppError):
                device.finish(self.client,T,plan['id'])
            self.assertEqual(device.current(self.client,T),old)
            device.finish(self.client,T,plan['id'])
        with substitute(time,'time',lambda:plan['until']+1):
            self.assertNotEqual(device.current(self.client,T),old)

    def test_wrong_role_pin_and_predecessor_fail_before_replace(self):
        self.handover(T)
        ref=self.prepare()['id']
        data=device.export(self.root,T,prepared=ref)
        for label in (U,C):
            with self.assertRaises(AppError):device.install(self.client,data['file'],data['code'],label,True)
        with self.assertRaises(AppError):
            device.install(self.root.with_name('Leer'),data['file'],data['code'],T,True)
        before,path=device.current(self.client,T)
        pin=path/'server.sha256'
        original=pin.read_bytes()
        pin.write_bytes(b'0'*64)
        with self.assertRaises(AppError):device.install(self.client,data['file'],data['code'],T,True)
        pin.write_bytes(original)
        self.assertFalse(device.pending(self.client))
        self.assertEqual(device.current(self.client,T)[0],before)
        self.assertFalse(device.install(self.client,data['file'],data['code'],T,True)['repeat'])
        self.assertTrue(device.install(self.client,data['file'],data['code'],T,True)['repeat'])
        with self.assertRaises(AppError):device.finish(self.client,T,'1'*24,discard=True)

    def test_same_second_and_later_old_export_never_override_new(self):
        self.handover()
        plan=self.prepare()
        draft=self.handover(T,plan['id'])
        with substitute(time,'time',lambda:draft['info']['issued']):
            old=device.export(self.root,T)
        with substitute(time,'time',lambda:draft['info']['issued']+5):
            later=device.export(self.root,T)
        change.commit(self.root,plan['id'])
        with self.station():
            device.finish(self.client,T,plan['id'])
            stored=device.current(self.client,T)
            for item in (old,draft,later):
                with self.assertRaises(AppError):device.install(self.client,item['file'],item['code'],T,True)
                self.assertEqual(device.current(self.client,T),stored)

    def test_lost_device_invalidates_all_prepared_files(self):
        self.handover()
        plan=self.prepare()
        self.handover(T,plan['id'])
        fresh=cert.ensure_profiles(self.root,force=True)
        self.assertNotIn(fresh['generation'],(self.old['generation'],plan['generation']))
        with self.assertRaises(AppError):change.commit(self.root,plan['id'])
        with self.station(),self.assertRaises(AppError):device.finish(self.client,T,plan['id'])
        self.assertFalse(list(self.root.glob(change.PREFIX+'*')))

    def test_resume_after_every_rename(self):
        original=cert._rename
        for stop in (1,2,3,4):
            path=self.root.with_name('Stopp-'+str(stop))
            shutil.copytree(self.root,path)
            with substitute(cert,'create',self.copy_pair):
                draft=change.prepare(path)
            counter=0
            def cut(a,b):
                nonlocal counter
                original(a,b)
                counter+=1
                if counter==stop:raise OSError('Unterbrechung')
            with substitute(cert,'_rename',cut),self.assertRaises(AppError):
                change.commit(path,draft['id'])
            self.assertEqual(change.status(path)['state'],'recovery')
            with substitute(cert,'create',interrupted):
                self.assertEqual(cert.ensure_profiles(path,resume=True)['generation'],draft['generation'])
            self.assertEqual(change.status(path)['state'],'none')
            self.assertFalse(list(path.glob(change.PREFIX+'*')))
            self.assertFalse((path/cert.JOURNAL).exists())

    def test_unfinished_preparation_never_published(self):
        def cut(dest,**params):
            if dest.name=='Pruefprofile':raise KeyboardInterrupt
            self.copy_pair(dest,**params)
        with substitute(cert,'create',cut),self.assertRaises(KeyboardInterrupt):
            change.prepare(self.root)
        info=change.status(self.root)
        self.assertEqual(info['state'],'unfinished')
        with self.assertRaises(AppError):change.commit(self.root,info['id'])
        self.assertEqual(cert.ensure_profiles(self.root,resume=True)['generation'],self.old['generation'])
        change.cancel(self.root,info['id'])
        self.assertEqual(change.status(self.root)['state'],'none')

    def test_resume_never_creates_or_replaces_expired_set(self):
        empty=self.root.with_name('Fehlt')
        with self.assertRaises(AppError):cert.ensure_profiles(empty,resume=True)
        self.assertFalse(empty.exists())
        for options in (dict(force=True),dict(confirm='0'*24)):
            with self.assertRaises(AppError):cert.ensure_profiles(self.root,resume=True,**options)
        with substitute(time,'time',lambda:min(v['expires'] for v in cert._marker(self.root).values())):
            with self.assertRaises(AppError):cert.ensure_profiles(self.root,resume=True)

    def test_unconfirmed_mutation_configuration_change_and_tamper(self):
        setup=self.wizard.action
        for hours in (True,0,73,-1,1.5):
            with self.assertRaises(AppError):change.prepare(self.root,hours)
        with lock_database(self.root/'austausch318'),self.assertRaises(AppError):change.prepare(self.root)
        with self.assertRaises(AppError):setup(dict(op='prepare',hours=1,revision=''))
        with substitute(cert,'create',self.copy_pair):
            plan=setup(dict(op='prepare',hours=1,revision=self.revision))
        for action in ('commit','cancel'):
            with self.assertRaises(AppError):setup(dict(op=action,id=plan['id'],confirmed=1))
        cert._write(self.root/center.CONFIG,dict(revision=self.revision,value={**self.cfg,'maintenance':False}))
        with self.assertRaises(AppError):change.commit(self.root,plan['id'])
        self.assertEqual(change.status(self.root)['state'],'changed')
        cert._write(self.root/center.CONFIG,dict(revision=self.revision,value=self.cfg))
        path=self.root/(change.PREFIX+plan['id'])/'Teamprofile'/'Team-02'/'station.key'
        path.write_bytes(b'Kaputt')
        with self.assertRaises(AppError):change.commit(self.root,plan['id'])
        with self.assertRaises(AppError):device.export(self.root,T,prepared=plan['id'])
        self.assertEqual(cert.inspect_profiles(self.root)['generation'],self.old['generation'])

    def test_activation_retry_after_commit_before_marker_cleanup(self):
        self.handover()
        plan=self.prepare()
        self.handover(T,plan['id'])
        change.commit(self.root,plan['id'])
        with self.station():
            with substitute(cert,'_sync',interrupted),self.assertRaises(OSError):
                device.finish(self.client,T,plan['id'])
        self.assertTrue(device.finish(self.client,T,plan['id'])['repeat'])
        self.assertFalse(device.pending(self.client))
        self.assertEqual(device.current(self.client,T)[0]['activated']['id'],plan['id'])
