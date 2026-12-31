"""Verbundgrenzen, lokale Oberfläche, verschlüsselte Übergaben und Wiederholungen."""
from contextlib import closing
from datetime import datetime,timezone
from http.client import HTTPConnection
from pathlib import Path
import tempfile
import json
import secrets
import socket
import time
import unittest
from types import SimpleNamespace

from app import zentrale318 as center,geraet318 as device
from app import erneuerung318 as cert
from app import betrieb317 as ops
from app.common import AppError,TZ
from app.archiv317 import write_report
from einrichtung318 import wizard,Setup
from scripts.verbundprobe318 import config
from restore import lock_database


class Base(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base=Path(tmp.name).resolve()
        self.root=base/'Server'
        self.devices=base/'Client'
        self.default=config(center.LOCAL)


class Checks(Base):
    def test_strict_settings(self):
        for change in (dict(team=True),dict(team='3456'),dict(monitor=0),dict(monitor=65536),
                       dict(team=self.default['monitor']),dict(x='extra'),dict(bind='0.0.0.0'),
                       dict(bind='8.8.8.8'),dict(maintenance='yes'),dict(peers='alle')):
            with self.subTest(change=change),self.assertRaises(AppError):
                center.validate(dict(self.default,**change))

    def test_consent_before_write(self):
        with self.assertRaises(AppError):center.save(self.root,config('127.0.0.2'),None,1)
        self.assertFalse(self.root.exists())

    def test_port_taken(self):
        with closing(socket.socket()) as s:
            s.bind((center.LOCAL,self.default['team']))
            s.listen()
            with self.assertRaisesRegex(AppError,'belegt'):
                center.save(self.root,self.default,None)
        self.assertFalse((self.root/center.CONFIG).exists())

    def test_storage_and_library(self):
        self.root.mkdir(mode=0o700)
        available=center.server_backup.available
        usage=center.shutil.disk_usage
        try:
            center.server_backup.available=lambda:False
            with self.assertRaisesRegex(AppError,'Sicherung'):center.preflight(self.root,self.default)
            center.server_backup.available=available
            center.shutil.disk_usage=lambda p:SimpleNamespace(free=center.MIN_FREE-1)
            with self.assertRaisesRegex(AppError,'Speicher'):center.preflight(self.root,self.default)
        finally:
            center.server_backup.available=available
            center.shutil.disk_usage=usage

    def test_offline_guard_and_concurrency(self):
        rec=center.save(self.root,self.default,None)
        with lock_database(self.root/'zentrale318'),self.assertRaises(AppError):
            center.save(self.root,self.default,rec['revision'])
        with self.assertRaises(AppError):center.save(self.root,self.default,None)
        self.assertEqual(center.load(self.root),rec)
        new=center.save(self.root,self.default,rec['revision'])
        self.assertNotEqual(new['revision'],rec['revision'])
        with self.assertRaises(AppError):center.save(self.root,self.default,rec['revision'])

    def test_duplicate_private_config_fields(self):
        self.root.mkdir(mode=0o700)
        p=self.root/center.CONFIG
        p.write_text('{"value":{}, "value":{}}')
        p.chmod(0o600)
        with self.assertRaises(AppError):center.load(self.root,True)

    def test_schedule_berlin(self):
        plan=dict(self.default,maintenance=True)
        for month,utc in [(1,2),(7,1)]:
            for minute in (0,14,15,48):
                t=datetime(2026,month,8,utc,minute,tzinfo=timezone.utc)
                self.assertEqual(center.scheduled(plan,dict(state='due'),t),minute<15)
                self.assertFalse(center.scheduled(plan,dict(state='ready'),t))
                self.assertFalse(center.scheduled(self.default,dict(state='due'),t))

    def test_redacted_no_stale_success(self):
        value=config('127.0.0.2')
        center.save(self.root,value,None,True)
        center.announce(self.root,value,cert.inspect_profiles(self.root),True)
        view=center.redacted(self.root)
        self.assertTrue(view['active'] and view['renewed'] and view['lan'])
        self.assertNotIn('127.',json.dumps(view))
        self.assertNotIn('fingerprint',json.dumps(view))
        write_report(self.root/center.SIGNAL,{'at':int(time.time())-55})
        self.assertFalse(center.redacted(self.root)['active'])
        write_report(self.root/ops.SIGNAL,dict(stamp=int(time.time()),task='idle',mirror=False,port=1))
        self.assertTrue(ops.maintenance_fault(self.root))

    def test_no_launch_without_matching_revision(self):
        setup=Setup(self.root,self.devices)
        setup.action(dict(op='save',settings=self.default,revision=None,confirm=False))
        with self.assertRaises(AppError):setup.action(dict(op='launch',revision=None))
        self.assertFalse(setup.launch.is_set())
        setup.deadline=0
        with self.assertRaises(AppError):setup.action(dict(op='state'))

    def test_browser_only_local_secret(self):
        with wizard(self.root,self.devices) as srv:
            def post(changes=None,body=b'{"op":"state"}',path='/setup'):
                h={'X-Start':srv.secret,'Origin':'http://'+srv.addr,'Content-Type':'application/json'}
                h.update(changes or {})
                with closing(HTTPConnection(center.LOCAL,srv.server_port,timeout=10)) as c:
                    c.request('POST',path,body,h)
                    reply=c.getresponse()
                    result=reply.read()
                    self.assertNotIn(srv.secret.encode(),result)
                    self.assertEqual(reply.getheader('Cache-Control'),'no-store')
                    return reply.status
            self.assertEqual(post(),200)
            for h in ({'Origin':'null'},{'Host':'example.invalid'},{'X-Start':''},{'Content-Type':'text/plain'}):
                self.assertGreaterEqual(post(h),400)
            self.assertEqual(post(path='/api'),403)
            self.assertEqual(post(body=b'{"op":"state","op":"export"}'),400)
            self.assertEqual(post(body=b'{"op":"save","root":"../x"}'),403)
            self.assertFalse(self.root.exists())


class Transfer(Base):
    def setUp(self):
        super().setUp()
        center.save(self.root,self.default,None)
        self.data=device.export(self.root,'Team-01')
    def send(self,data=None,role='Team-01',replace=False):
        data=data or self.data
        return device.install(self.devices,data['file'],data['code'],role,replace)

    def test_private_transfer(self):
        p=self.data
        self.assertNotIn('PRIVATE KEY',json.dumps(p))
        self.assertNotIn(str(self.root),json.dumps(p))
        self.assertNotIn(p['code'],p['file'])
        self.assertFalse(self.send()['repeat'])
        self.assertTrue(self.send()['repeat'])
        info,profile=device.current(self.devices,'Team-01')
        self.assertEqual(set(x.name for x in profile.iterdir()),set(device.PARTS))
        self.assertEqual(device.inventory(self.devices),[info])
        self.assertEqual(info['fingerprint'],p['info']['fingerprint'])
        self.assertNotIn(p['code'],json.dumps(device.inventory(self.devices)))

    def test_changed_bytes_wrong_code(self):
        f=self.data['file']
        garbled=f[:40]+('A' if f[40]!='A' else 'B')+f[41:]
        for d in (dict(file=garbled),dict(code=secrets.token_urlsafe(32)),dict(file='*'),dict(file=f[:-5])):
            with self.assertRaises(AppError):self.send(dict(self.data,**d))
        self.assertFalse(self.devices.exists())

    def test_reject_arbitrary_and_confused_roles(self):
        for role in ('Kontrolle','Team-02','..','Server',None):
            with self.assertRaises(AppError):self.send(role=role)
        with self.assertRaises(AppError):device.export(self.root,'Server')
        self.assertFalse(self.devices.exists())

    def test_replace_and_protect_pin(self):
        self.send()
        old,path=device.current(self.devices,'Team-01')
        cert.ensure_profiles(self.root,force=True)
        new=device.export(self.root,'Team-01')
        with self.assertRaises(AppError):self.send(new)
        self.send(new,replace=True)
        info,nextpath=device.current(self.devices,'Team-01')
        self.assertNotEqual(path,nextpath)
        self.assertNotEqual(info['fingerprint'],old['fingerprint'])
        (nextpath/'server.sha256').unlink()
        with self.assertRaises(AppError):device.current(self.devices,'Team-01')
        self.assertTrue(device.inventory(self.devices)[0]['invalid'])

    def test_no_transfer_through_symlink(self):
        if not hasattr(Path,'symlink_to'):return
        try:self.devices.symlink_to(self.root,target_is_directory=True)
        except OSError:return
        with self.assertRaises(AppError):self.send()
        self.assertFalse((self.root/'Team-01').exists())

    def test_control_has_separate_authority(self):
        self.send()
        c=device.export(self.root,'Kontrolle')
        self.send(c,'Kontrolle')
        ia,a=device.current(self.devices,'Team-01')
        ib,b=device.current(self.devices,'Kontrolle')
        self.assertNotEqual((a/'ca.crt').read_bytes(),(b/'ca.crt').read_bytes())
        self.assertNotEqual(ia['port'],ib['port'])
