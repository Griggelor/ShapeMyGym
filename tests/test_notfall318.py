"""Ersatz nur in privaten Wegwerfprofilen. Beide Standorte und lokaler Zahlungsanbieter."""
from contextlib import closing
import json
import os
from pathlib import Path
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest

from app import notfall318 as emergency, server_backup as backup
from app.common import AppError,SITES
from app.daemon315 import serve
from app.errors import SessionExpired
from restore import lock_database


@unittest.skipUnless(backup.available(),'Sicherung nicht verfügbar')
class Emergency(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.seed=Path(temp.name).resolve()
        cls.pw=secrets.token_urlsafe(27)
        cls.ts=int(time.time())-120
        with serve(cls.seed) as live:
            m=live.service
            cls.token=m.request('','setup',dict(password=cls.pw))['session']
            def call(op,site=SITES[0],**kw):
                return m.request(cls.token,op,dict(_site=site,**kw))
            cls.cases={}
            for site in SITES:
                cls.cases[site]=call('remote.report',site,kind='help',request_id='ersatz-318-'+site)['case']['id']
            call('studio.user',role='service',login='testdienst',password=cls.pw)
            member=call('studio.member',name='Testperson Nord',email='probe@example.invalid',birth='1990-01-01')
            contract=call('studio.contract',member_id=member['id'],tariff_id=4,request_id='vertrag-318-01',confirm='yes')
            payment=call('finance.pay',invoice_id=contract['invoice_id'],method='card',amount=8990,
                         request_id='zahlung-318-01')
            cls.attempt=payment['attempt_id']
            assert payment['status']=='pending'
        with closing(sqlite3.connect(cls.seed/'bestand'/'manager.sqlite3')) as db:
            db.executescript("""
              INSERT INTO meta VALUES('team.1.cert.test','ignore'),('alarm.1.out.test','ignore');
              INSERT INTO ai_keys(active,digest) VALUES(1,'old');
              INSERT INTO ai_cases(status) VALUES('pending');
              INSERT INTO access_tickets VALUES('test','Nord',1,1,2,0);
              INSERT INTO access_proofs(used) VALUES(0);
              INSERT INTO access_links VALUES('Nord',1,'wellpass','former','testing');
            """)
        backup.create_key(cls.seed/'server.key')
        (cls.seed/'sicherungen').mkdir(mode=0o700)
        cls.snapshot(cls.seed,cls.seed/'sicherungen'/'A.studioarchiv',cls.ts)

    @staticmethod
    def snapshot(root,dest,stamp):
        stage=backup.stage_backup(root/'bestand')
        stage.created=stamp
        return backup.seal_backup(stage,dest,root/'server.key')

    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder=Path(temp.name).resolve()
        self.root=self.folder/'Quelle Ä'
        self.target=self.folder/'Neuer Bestand'
        shutil.copytree(self.seed,self.root)
        self.main=self.root/'bestand'/'manager.sqlite3'
        self.partner=self.main.with_name('partner.sqlite3')
        self.key=self.root/'server.key'
        self.vault=self.root/'sicherungen'
        self.archive=self.vault/'A.studioarchiv'
        self.ident=(self.root/'profil.id').read_text('ascii')
        self.new=secrets.token_urlsafe(27)

    def verify(self,code,**kw):
        report=emergency.run(kw.pop('root',self.root),target=kw.pop('target',self.target),**kw)
        self.assertEqual(report['code'],code,report)
        self.assertEqual(report['ok'],code in ('NOTFALL_READY','NOTFALL_REVIEW','NOTFALL_CREATED'))
        self.assertEqual(report['promoted'],code=='NOTFALL_CREATED')
        for s in (str(self.folder),self.pw,self.new,self.ident,'testdienst','Testperson','A.studioarchiv'):
            self.assertNotIn(s,json.dumps(report))
        self.assertFalse(list(self.folder.glob('.notfall318-*')))
        return report

    def approve(self,code,ref,**kw):
        params=dict(offline=True,password=self.new,confirm=ref)
        params.update(kw)
        return self.verify(code,**params)

    def test_trial_and_promote_from_separate_media(self):
        old={p:p.read_bytes() for p in (self.main,self.partner,self.archive,self.key)}
        second=self.folder/'Andere Maschine'
        second.mkdir(mode=0o700)
        shutil.copyfile(self.root/'profil.id',second/'profil.id')
        moved=self.folder/'Zweitkopie'
        shutil.copytree(self.vault,moved)
        separate=self.folder/'separat.key'
        shutil.copy2(self.key,separate)
        opts=dict(root=second,key=separate,vault=moved)
        trial=self.verify('NOTFALL_READY',**opts)
        self.assertTrue(trial['ready'])
        self.assertFalse(self.target.exists())
        self.assertEqual(trial['sites'][SITES[0]],dict(members=1,cases=1,contacts=0,payments=1))
        self.assertEqual(trial['sites'][SITES[1]],dict(members=0,cases=1,contacts=0,payments=0))
        approved=self.approve('NOTFALL_CREATED',trial['reference'],**opts)
        self.assertEqual(approved['disabled'],1)
        self.assertEqual(approved['reference'],trial['reference'])
        for p,raw in old.items(): self.assertEqual(p.read_bytes(),raw)
        self.assertFalse((second/'bestand').exists())
        self.assertEqual((self.target/'profil.id').read_text('ascii'),self.ident)
        self.assertNotEqual((self.target/'server.key').read_bytes(),self.key.read_bytes())
        fresh=next((self.target/'sicherungen').glob('*.studioarchiv'))
        self.assertEqual(backup.verify_backup(fresh,self.target/'server.key')['profile'],'server-local')
        with self.assertRaises(backup.BackupError):
            backup.verify_backup(fresh,self.key)
        with closing(sqlite3.connect(self.target/'bestand'/'manager.sqlite3')) as db:
            self.assertIsNone(db.execute("SELECT 1 FROM meta WHERE key GLOB 'team.1.*' OR key GLOB 'alarm.1.*'").fetchone())
            self.assertEqual(db.execute("SELECT enabled,password_hash FROM users WHERE login='testdienst'").fetchone(),(0,''))
            self.assertEqual(db.execute("SELECT active,digest FROM ai_keys").fetchone(),(0,None))
            self.assertEqual(db.execute("SELECT status FROM ai_cases").fetchone(),('expired',))
            self.assertEqual(db.execute("SELECT used FROM access_tickets").fetchone(),(1,))
            self.assertEqual(db.execute("SELECT used FROM access_proofs").fetchone(),(1,))
            self.assertFalse(db.execute("SELECT 1 FROM access_links").fetchone())
            self.assertEqual(db.execute("SELECT COUNT(*) FROM audit WHERE action='Notfallwechsel'").fetchone(),(2,))
        with serve(self.target) as live:
            m=live.service
            for login in ('admin','testdienst'):
                with self.assertRaises(AppError):
                    m.request('','login',dict(login=login,password=self.pw))
            with self.assertRaises(SessionExpired):
                m.request(self.token,'remote.board',dict(_site=SITES[0]))
            auth=m.request('','login',dict(login='admin',password=self.new))['session']
            for site in SITES:
                entries=m.request(auth,'remote.board',dict(_site=site))['cases']
                self.assertEqual([self.cases[site]],[c['id'] for c in entries])
            verified=m.request(auth,'finance.probe',dict(_site=SITES[0],attempt_id=self.attempt,result='paid'))
            self.assertEqual(verified['status'],'paid')
        with serve(self.target,key=self.target/'server.key',vault=self.target/'sicherungen') as live:
            m=live.service
            auth=m.request('','login',dict(login='admin',password=self.new))['session']
            again=m.request(auth,'finance.refresh',dict(_site=SITES[0],attempt_id=self.attempt))
            self.assertEqual(again['status'],'paid')
            until=time.monotonic()+15
            while not m.engine.last_backup and time.monotonic()<until:
                time.sleep(.1)
            self.assertTrue(m.engine.last_backup)
        with closing(sqlite3.connect(self.target/'bestand'/'manager.sqlite3')) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM fin_attempts').fetchone(),(1,))
            self.assertEqual(db.execute('SELECT COUNT(*) FROM fin_ledger WHERE attempt_id=?',(self.attempt,)).fetchone(),(1,))
        self.assertGreaterEqual(len(list((self.target/'sicherungen').glob('*.studioarchiv'))),2)
        self.approve('BACKUP_EXISTS',trial['reference'],**opts)

    def test_wrong_password_or_approval(self):
        ref=self.verify('NOTFALL_READY')['reference']
        self.approve('NOTFALL_OFFLINE',ref,offline=False)
        self.approve('NOTFALL_PASSWORD',ref,password='kurz')
        self.approve('NOTFALL_PASSWORD',ref,password=self.pw)
        self.approve('NOTFALL_CONFIRM',ref,target=self.folder/'Anderes Ziel')
        self.assertFalse(self.target.exists())

    def test_different_archive_same_timestamp(self):
        ref=self.verify('NOTFALL_READY')['reference']
        self.archive.unlink()
        self.snapshot(self.root,self.archive,self.ts)
        self.approve('NOTFALL_CONFIRM',ref,accept_risk=True)
        self.assertFalse(self.target.exists())

    def test_stale(self):
        self.archive.unlink()
        self.snapshot(self.root,self.archive,self.ts-3600)
        result=self.verify('NOTFALL_REVIEW')
        self.assertTrue(result['stale'])
        self.assertFalse(result['fallback'])
        self.approve('NOTFALL_RISK',result['reference'])
        self.assertFalse(self.target.exists())

    def test_corruption_requires_new_approval(self):
        (self.vault/'B.studioarchiv').write_bytes(b'defekt')
        trial=self.verify('NOTFALL_REVIEW')
        self.assertTrue(trial['fallback'])
        self.assertFalse(trial['stale'])
        self.approve('NOTFALL_RISK',trial['reference'])
        self.assertFalse(self.target.exists())
        self.approve('NOTFALL_CREATED',trial['reference'],accept_risk=True)

    def test_unstartable_latest(self):
        with closing(sqlite3.connect(self.main)) as db,db:
            db.execute("INSERT OR REPLACE INTO meta VALUES('server.1.daily.Nord',?)",(json.dumps({'day':'9999-12-31'}),))
        self.snapshot(self.root,self.vault/'B.studioarchiv',self.ts+1)
        trial=self.verify('NOTFALL_REVIEW')
        self.assertEqual((trial['fallback'],trial['rejected'],trial['checked']),(True,1,2))
        self.assertEqual(trial['createdAt'],backup.verify_backup(self.archive,self.key)['createdAt'])

    def test_lock_and_liveness(self):
        for name in ('zentrale318','betrieb','bestand','rueckspiel317','zweitkopie317'):
            with lock_database(self.root/name):
                self.verify('BACKUP_BUSY')
        (self.root/'laufend.json').write_text('{}')
        self.verify('NOTFALL_OFFLINE')
        self.assertFalse(self.target.exists())

    def test_incomplete_or_wrong_source(self):
        self.verify('BACKUP_KEY',key=self.key)
        self.verify('BACKUP_KEY',key=self.vault/'falsch',vault=self.vault)
        (self.root/'profil.id').write_text('0'*16)
        self.verify('BACKUP_PROFILE')
        self.archive.unlink()
        self.verify('BACKUP_EMPTY')
        self.assertFalse(self.target.exists())

    def test_never_overwrite_existing(self):
        self.target.mkdir(mode=0o700)
        self.verify('BACKUP_EXISTS')
        self.assertFalse(list(self.target.iterdir()))
        self.verify('BACKUP_TARGET',target=self.root/'neu')
        self.verify('BACKUP_TARGET',target=self.vault/'neu')
        self.verify('BACKUP_TARGET',target=self.folder/'unbekannt'/'neu')

    @unittest.skipIf(os.name=='nt','NTFS separat prüfen')
    def test_aliases_and_shared_parent(self):
        link=self.folder/'Umleitung'
        link.symlink_to(self.folder,target_is_directory=True)
        self.verify('BACKUP_TARGET',target=link/'neu')
        shared=self.folder/'geteilt'
        shared.mkdir()
        shared.chmod(0o755)
        self.verify('BACKUP_TARGET',target=shared/'neu')
        (self.root/'zentrale318.run').symlink_to(self.folder/'alt')
        self.verify('BACKUP_IO')
        self.assertFalse((self.folder/'alt').exists())

    def test_account_reactivation(self):
        new=secrets.token_urlsafe(26)
        options=dict(site=SITES[0],login='testdienst',admin_password=self.new,password=new)
        def renew(code,**kw):
            result=emergency.renew_account(self.target,**dict(options,**kw))
            self.assertEqual(result['code'],code)
            self.assertEqual(result['ok'],code=='NOTFALL_RENEWED')
            self.assertNotIn('testdienst',json.dumps(result))
        self.approve('NOTFALL_CREATED',self.verify('NOTFALL_READY')['reference'])
        with lock_database(self.target/'betrieb'):
            renew('BACKUP_BUSY')
        renew('NOTFALL_ACCOUNT',site=SITES[1])
        renew('NOTFALL_ACCOUNT',admin_password=self.pw)
        renew('NOTFALL_ACCOUNT',login='admin')
        renew('NOTFALL_PASSWORD',password=self.new)
        renew('NOTFALL_RENEWED')
        renew('NOTFALL_ACCOUNT')
        with serve(self.target) as live:
            m=live.service
            user=m.request('','login',dict(login='testdienst',password=new))['session']
            with self.assertRaises(AppError):
                m.request(user,'remote.board',dict(_site=SITES[1]))
            self.assertEqual(len(m.request(user,'remote.board',dict(_site=SITES[0]))['cases']),1)

    def test_cli_probe_and_refuse_visible_password(self):
        cmd=[sys.executable,'-B',str(Path(__file__).resolve().parents[1]/'notfall318.py'),
             '--root',str(self.root),'--target',str(self.target),'--json']
        def cli(*args):
            res=subprocess.run([*cmd,*args],input=b'',capture_output=True,timeout=60)
            self.assertNotIn(str(self.root).encode(),res.stdout+res.stderr)
            return res.returncode,json.loads(res.stdout)
        rc,probe=cli()
        self.assertEqual(rc,0)
        self.assertEqual(probe['code'],'NOTFALL_READY')
        rc,out=cli('--offline','--confirm',probe['reference'])
        self.assertEqual(rc,1)
        self.assertEqual(out['code'],'NOTFALL_PASSWORD')
        self.assertFalse(self.target.exists())
