"""Serverversuch mit eigenen, ausschließlich temporären Standorten."""
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
import secrets
import sqlite3
import tempfile
import time
import unittest

from app import studio
from app.common import sim_time, one, AppError, SITES, TZ
from app.daemon315 import Admission, daily, serve, private_db, validate_existing, Engine
from app.db import setup, pw_hash
from app.errors import SessionExpired
from app.server import Service


class Store(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root=Path(folder.name).resolve()
        self.path=self.root/'bestand'/'manager.sqlite3'
        self.password=secrets.token_urlsafe(24)

    def test_calendar_72_hours_fall_back(self):
        # 72 Stunden UTC über das doppelte Berliner 02-Uhr-Fenster. Zwei Studios.
        setup(self.path,False,profile='server-local')
        with closing(private_db(self.path)) as db:
            with sim_time('2026-09-10T12:00'),db:
                db.execute('BEGIN IMMEDIATE')
                for i,site in enumerate(SITES):
                    mid=studio.create_member(db,site,dict(name='Testkonto Studio',
                               email=f'test{i}@example.invalid',birth='1990-01-01'))
                    studio.open_contract(db,dict(role='admin',member_id=None,site=site,user='admin'),
                              dict(member_id=mid,tariff_id=i*10+2,request_id='vertrag-315-probe-'+site,confirm='yes'))
            start=datetime(2026,10,23,22,tzinfo=timezone.utc)
            for h in range(72):
                at=(start+timedelta(hours=h)).astimezone(TZ)
                with sim_time(at.replace(tzinfo=None).isoformat(),fold=at.fold),db:
                    db.execute('BEGIN IMMEDIATE')
                    for site in SITES:
                        row=daily(db,site)
                        self.assertEqual(row['day'],at.date().isoformat())
                        self.assertEqual(daily(db,site),row)
            for site in SITES:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM audit WHERE action='server.daily' AND site=?",(site,)).fetchone()[0],3)
                self.assertEqual(db.execute("SELECT COUNT(*),SUM(amount) FROM fin_invoices WHERE site=?",(site,)).fetchone()[:],(2,8980))
            self.assertEqual(db.execute("SELECT COUNT(*) FROM fin_attempts").fetchone()[0],0)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM fin_mail WHERE status!='entwurf'").fetchone()[0],0)
            with sim_time('2026-10-24T10:00'),self.assertRaises(AppError):
                daily(db,SITES[0])

    def test_daily_rollback_and_retry(self):
        setup(self.path,False,profile='server-local')
        with closing(private_db(self.path)) as db:
            db.execute("CREATE TRIGGER stop_daily BEFORE INSERT ON audit WHEN NEW.action='server.daily' BEGIN SELECT RAISE(ABORT,'STOP'); END")
            with self.assertRaises(sqlite3.IntegrityError),db:
                db.execute('BEGIN IMMEDIATE')
                daily(db,SITES[0])
            self.assertIsNone(one(db,"SELECT * FROM meta WHERE key LIKE 'server.1.daily.%'"))
            db.execute('DROP TRIGGER stop_daily')
            with db:
                db.execute('BEGIN IMMEDIATE')
                daily(db,SITES[0])
                daily(db,SITES[0])
            self.assertEqual(one(db,"SELECT count(*) n FROM audit WHERE action='server.daily'")['n'],1)

    def test_profile_and_roles(self):
        with serve(self.root) as h:
            self.assertEqual(h.server_address[0],'127.0.0.1')
            s=h.service
            info=s.request('','info',{})
            self.assertTrue(info['server315'] and info['fresh'])
            self.assertFalse(info['simulator'] or info['demo'])
            with self.assertRaises(AppError):s.request('','login',dict(login='admin'))
            token=s.request('','setup',dict(password=self.password))['session']
            with self.assertRaises(AppError):s.request('','setup',dict(password=self.password))
            for site in SITES:
                state=s.request(token,'state',dict(_site=site))
                self.assertFalse(state['server']['enabled'])
                self.assertEqual(state['remote']['open'],0)
                self.assertFalse(state['members'])
            with self.assertRaises(AppError):s.request(token,'backup',dict(_site=SITES[0]))
            with self.assertRaises(AppError):s.request(token,'server.backup',dict(_site=SITES[0],request_id='test-backup-315'))
            with closing(private_db(self.path)) as db,db:
                db.execute("INSERT INTO users(login,role,site,password_hash) VALUES('team','service','Sued',?)",(pw_hash(self.password),))
            staff=s.request('','login',dict(login='team',password=self.password))['session']
            view=s.request(staff,'state',dict(_site='Sued'))
            self.assertNotIn('server',view)
            self.assertIn('remote',view)
            for op,loc in [('remote.board','Nord'),('server.status','Sued'),('server.backup','Sued')]:
                with self.assertRaises(AppError) as err:s.request(staff,op,dict(_site=loc))
                self.assertEqual(err.exception.status,403)
        with serve(self.root) as after:
            with self.assertRaises(SessionExpired):after.service.request(token,'server.status',dict(_site='Nord'))
            self.assertFalse(after.service.request('','info',{})['fresh'])

    def test_new_start_and_exclusive_lock(self):
        with serve(self.root):
            with self.assertRaises(AppError) as err,serve(self.root):self.fail('Doppelstart')
            self.assertEqual(err.exception.code,'START_BUSY')
        (self.root/'bestand').rename(self.root/'fehlend')
        with self.assertRaises(AppError),serve(self.root):self.fail('Neuanlage')
        self.assertFalse(self.path.exists())

    def test_refuse_different_or_partial_pair(self):
        with serve(self.root):pass
        (self.root/'profil.id').write_text('0'*16)
        with self.assertRaises(AppError):validate_existing(self.path.parent)
        (self.root/'profil.id').unlink()
        self.path.with_name('partner.sqlite3').unlink()
        with self.assertRaises(AppError):validate_existing(self.path.parent)

    def test_refuse_demo(self):
        Service(self.path,True)
        self.path.with_name('partner.sqlite3').write_bytes(b'test')
        with self.assertRaises(AppError),serve(self.root):self.fail('Demoprofil')

    def test_snapshot_when_idle_only(self):
        gate=Admission()
        with gate.operation():
            with gate.operation():
                self.assertIsNone(gate.stage(None))
                self.assertEqual(gate.active,2)
            self.assertEqual(gate.active,1)
        gate.finish()
        with self.assertRaises(AppError),gate.operation():self.fail('Beendet')

    def test_worker_health(self):
        class Fake:
            path=self.path
        e=Engine(Fake())
        self.assertFalse(e.health()['ready'])
        e.pulse=time.monotonic()
        self.assertTrue(e.health()['ready'])
        e.pay_pulse-=181
        self.assertFalse(e.health()['ready'])
        e.pay_pulse=time.monotonic()
        e.key=self.root/'probe.key'
        self.assertTrue(e.health()['backupStale'])
        e.backup_ok=time.monotonic()
        self.assertTrue(e.health()['ready'])
        e.copy_pulse-=250
        self.assertTrue(e.stalled())

    def test_error_and_recovery(self):
        setup(self.path,False,profile='server-local')
        class Fake:
            path=self.path
        e=Engine(Fake())
        e.pulse=time.monotonic()
        def bad():raise ValueError('test')
        self.assertFalse(e._checked('remote',bad))
        self.assertFalse(e.health()['ready'])
        before=dict(e.failures)
        self.assertFalse(e._checked('remote',bad))
        self.assertEqual(before,e.failures)
        self.assertTrue(e._checked('remote',lambda:None))
        self.assertTrue(e.health()['ready'])
