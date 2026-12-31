"""Nur Wegwerfdaten. Keine laufenden Profile, externen Partner oder produktiven Geräte."""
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

from app import recovery317 as restore, server_backup as backup, providers_state
from app.daemon315 import serve
from app.common import SITES
from restore import lock_database


@unittest.skipUnless(backup.available(),'Sicherungsbibliothek fehlt')
class Recovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.seed = Path(temp.name).resolve()
        cls.password = secrets.token_urlsafe(27)
        cls.base = int(time.time())-7200
        with serve(cls.seed) as live:
            m = live.service
            token = m.request('','setup',dict(password=cls.password))['session']
            m.request(token,'remote.report',dict(_site=SITES[0],kind='help',request_id='rueckspiel-317-1'))
        backup.create_key(cls.seed/'server.key')
        (cls.seed/'sicherungen').mkdir(mode=0o700)
        cls.snapshot(cls.seed,cls.seed/'sicherungen'/'alt.studioarchiv',cls.base)

    @staticmethod
    def snapshot(root, destination, stamp):
        stage = backup.stage_backup(root/'bestand')
        stage.created = stamp
        return backup.seal_backup(stage,destination,root/'server.key')

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name).resolve()
        self.root = self.folder/'privater Test Ä'
        self.target = self.folder/'neuer Stand'
        shutil.copytree(self.seed,self.root)
        self.vault = self.root/'sicherungen'
        self.key = self.root/'server.key'
        self.original = self.vault/'alt.studioarchiv'
        self.main = self.root/'bestand'/'manager.sqlite3'
        self.partner = self.main.with_name('partner.sqlite3')
        self.ident = (self.root/'profil.id').read_text('ascii')

    def result(self,code,**kw):
        report = restore.run(self.root,**kw)
        self.assertEqual(report['code'],code,report)
        self.assertEqual(report['ok'],code in ('BACKUP_OK','BACKUP_FALLBACK'))
        self.assertEqual(report,restore.status(self.root))
        self.assertFalse(list(self.root.glob('.probe317-*')))
        for private in (self.ident,str(self.root),self.password,'alt.studioarchiv'):
            self.assertNotIn(private,json.dumps(report))
        return report

    def change(self,script):
        with closing(sqlite3.connect(self.main)) as db:
            db.executescript(script)

    def test_artifacts_both_sites_and_revocations(self):
        self.change("""
            INSERT INTO meta VALUES('team.1.cert.test','ignore'),('alarm.1.out.test','ignore');
            INSERT INTO ai_keys(active) VALUES(1);
            INSERT INTO ai_cases(status) VALUES('pending');
            INSERT INTO contracts(id,site,start) VALUES(1,'Nord','2026-01-01');
            INSERT INTO access_tickets VALUES('test','Nord',1,1,2,0);
            INSERT INTO access_proofs(used) VALUES(0);
            INSERT OR REPLACE INTO fin_rules(site,automatic) VALUES('Nord',1);
        """)
        with closing(providers_state.open_journal(self.partner)) as peer,peer:
            for k in ('checkins','latest','payments'):
                providers_state.Bucket(peer,k).put('test',True)
        newer = self.snapshot(self.root,self.vault/'anderer Name.studioarchiv',self.base+1)
        os.utime(self.original,(self.base+300,self.base+300))
        existing = {p:p.read_bytes() for p in (self.main,self.partner,self.original,self.key)}
        result = self.result('BACKUP_OK',target=self.target)
        self.assertEqual(result['createdAt'],newer['createdAt'])
        self.assertTrue(result['retained'] and result['ready'])
        for path,raw in existing.items():
            self.assertEqual(path.read_bytes(),raw)
        self.assertFalse((self.target/'laufend.json').exists())
        self.assertFalse((self.target/'server.key').exists())
        with closing(sqlite3.connect(self.target/'bestand'/'partner.sqlite3')) as peer:
            self.assertEqual(peer.execute('SELECT bucket FROM journal').fetchall(),[('payments',)])
        with closing(sqlite3.connect(self.target/'bestand'/'manager.sqlite3')) as db:
            self.assertIsNone(db.execute("SELECT 1 FROM meta WHERE key GLOB 'team.1.*' OR key GLOB 'alarm.1.*'").fetchone())
            self.assertEqual(db.execute("SELECT used FROM access_tickets").fetchone(),(1,))
            self.assertEqual(db.execute("SELECT used FROM access_proofs").fetchone(),(1,))
            self.assertEqual(db.execute("SELECT active FROM ai_keys").fetchone(),(0,))
            self.assertEqual(db.execute("SELECT status FROM ai_cases").fetchone(),('expired',))
            self.assertIsNone(db.execute("SELECT 1 FROM fin_rules WHERE automatic<>0").fetchone())
            self.assertEqual([r[0] for r in db.execute("SELECT site FROM audit WHERE action='Wiederherstellung' ORDER BY id")],list(SITES))
        with serve(self.target) as trial:
            token = trial.service.request('','login',dict(login='admin',password=self.password))['session']
            for site,n in zip(SITES,(1,0)):
                self.assertEqual(len(trial.service.request(token,'remote.board',dict(_site=site))['cases']),n)

    def test_corrupt_newest_and_fresh_second_directory(self):
        # Nur Archiv, Profilkennung und separat übertragener Schlüssel am zweiten Testort.
        self.root = self.folder/'zweiter Rechner'
        self.root.mkdir(mode=0o700)
        shutil.copyfile(self.seed/'profil.id',self.root/'profil.id')
        damaged = self.vault/'neu.studioarchiv'
        damaged.write_bytes(self.original.read_bytes()[:-1])
        result = self.result('BACKUP_FALLBACK',target=self.target,key=self.key,vault=self.vault)
        self.assertTrue(result['fallback'] and result['retained'])
        self.assertEqual((result['checked'],result['rejected']),(2,1))
        self.assertFalse((self.root/'bestand').exists())

    def test_authentic_but_unstartable_latest(self):
        self.change("""INSERT OR REPLACE INTO meta VALUES('server.1.daily.Nord','{"day":"9999-12-31"}');""")
        self.snapshot(self.root,self.vault/'neu.studioarchiv',self.base+100)
        report = self.result('BACKUP_FALLBACK')
        self.assertEqual((report['checked'],report['rejected']),(2,1))
        self.assertEqual(report['createdAt'],backup.verify_backup(self.original,self.key)['createdAt'])
        self.assertFalse(report['retained'])

    def test_wrong_profile_and_future(self):
        self.original.unlink()
        self.change("UPDATE meta SET value='abcdef1234567890' WHERE key='profile.instance';")
        self.snapshot(self.root,self.vault/'fremd.studioarchiv',self.base+1)
        self.result('BACKUP_PROFILE',target=self.target)
        self.assertFalse(self.target.exists())
        self.change("UPDATE meta SET value='"+self.ident+"' WHERE key='profile.instance';")
        self.snapshot(self.root,self.vault/'zukunft.studioarchiv',int(time.time())+7200)
        self.result('BACKUP_PROFILE',target=self.target)
        self.assertFalse(self.target.exists())

    def test_no_archives_or_no_enabled_admin(self):
        self.original.unlink()
        self.assertEqual(self.result('BACKUP_EMPTY')['checked'],0)
        self.change("UPDATE users SET enabled=0 WHERE role='admin';")
        self.snapshot(self.root,self.original,self.base+1)
        self.assertEqual(self.result('BACKUP_EMPTY')['rejected'],1)
        self.assertFalse((self.root/'laufend.json').exists())

    def test_wrong_key_and_no_valid_archive(self):
        other = self.root/'falsch.key'
        backup.create_key(other)
        self.result('BACKUP_INVALID',key=other,vault=self.vault,target=self.target)
        self.assertFalse(self.target.exists())
        self.original.write_bytes(b'keine Sicherung')
        self.result('BACKUP_INVALID',target=self.target)
        self.assertFalse(self.target.exists())
        self.result('BACKUP_KEY',key=self.key)

    def test_target_never_overwritten(self):
        for target in (self.root,self.target,self.folder/'belegt'):
            if not target.exists():
                target.mkdir(mode=0o700)
            self.result('BACKUP_EXISTS',target=target)
        self.assertEqual(list(self.target.iterdir()),[])
        for target in (self.root/'leer',self.vault/'neu',self.folder/'fehlt'/'ziel'):
            self.result('BACKUP_TARGET',target=target)
            self.assertFalse(target.exists())

    @unittest.skipIf(os.name=='nt','NTFS-Rechte am Testrechner prüfen')
    def test_no_symlinks_or_shared_target(self):
        self.target.symlink_to(self.folder/'noch-frei')
        self.result('BACKUP_EXISTS',target=self.target)
        (self.vault/'link.studioarchiv').symlink_to(self.original)
        result = self.result('BACKUP_FALLBACK')
        self.assertEqual(result['rejected'],1)
        other = self.folder/'offen'
        other.mkdir()
        other.chmod(0o755)
        self.result('BACKUP_TARGET',target=other/'ziel')

    @unittest.skipIf(os.name=='nt','NTFS-Rechte am Testrechner prüfen')
    def test_indirect_target_and_private_lock(self):
        link = self.folder/'link'
        link.symlink_to(self.folder,target_is_directory=True)
        self.result('BACKUP_TARGET',target=link/'zweiter Versuch')
        self.assertFalse((link/'zweiter Versuch').exists())
        (self.root/'rueckspiel317').symlink_to(self.folder/'ausserhalb')
        self.assertEqual(restore.run(self.root)['code'],'BACKUP_IO')
        self.assertFalse((self.folder/'ausserhalb.run').exists())

    def test_busy_and_report_binding(self):
        self.assertIsNone(restore.status(self.root))
        report = self.result('BACKUP_OK')
        with lock_database(self.root/'rueckspiel317'):
            self.assertEqual(restore.run(self.root)['code'],'BACKUP_BUSY')
        self.assertEqual(report,restore.status(self.root))
        path = self.root/restore.REPORT
        self.assertNotIn(self.ident,path.read_text())
        original = json.loads(path.read_text())
        for change in (dict(profile='andere'),dict(path='geheim'),dict(at='ungültig'),
                       dict(code='fremd'),dict(checked='Test'),dict(fallback=True)):
            path.write_text(json.dumps(dict(original,**change)))
            self.assertIsNone(restore.status(self.root))

    def test_cli_and_dry_run(self):
        script = Path(__file__).resolve().parents[1]/'rueckspiel317.py'
        for status in (0,1):
            proc = subprocess.run([sys.executable,'-B',str(script),'--root',str(self.root),'--json'],
                                  capture_output=True,timeout=40)
            self.assertEqual(proc.returncode,status,proc.stderr)
            self.assertEqual(proc.stderr,b'')
            data = json.loads(proc.stdout)
            self.assertEqual(data,restore.status(self.root))
            self.assertEqual(data['ready'],status==0)
            self.assertFalse(data['retained'])
            self.assertNotIn(self.ident.encode(),proc.stdout)
            if not status:
                self.original.unlink()
        self.assertFalse(list(self.root.glob('.probe317-*')))
