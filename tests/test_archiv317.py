"""Private, temporäre Zweitziele auf demselben Testrechner und getrennte Profilzuordnung."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import secrets
import shutil
import tempfile
import unittest

from app import archiv317 as store,server_backup as backup
from app.daemon315 import serve
from app.betrieb317 import fresh,overview
from app.common import AppError,now
from restore import lock_database


@unittest.skipUnless(backup.available(),'Sicherungsbibliothek fehlt')
class Archive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.seed=Path(temp.name).resolve()
        vault=cls.seed/'sicherungen'
        vault.mkdir(mode=0o700)
        key=cls.seed/'server.key'
        backup.create_key(key)
        with serve(cls.seed):pass
        backup.create_backup(cls.seed/'bestand',vault/'leer.studioarchiv',key)
        with serve(cls.seed) as live:
            live.service.request('','setup',dict(password=secrets.token_urlsafe(27)))
        backup.create_backup(cls.seed/'bestand',vault/'echt.studioarchiv',key)

    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder=Path(temp.name).resolve()
        self.root=self.folder/'Verein Ä'
        self.vault=self.root/'sicherungen'
        self.target=self.folder/'Sicherungsziel'
        shutil.copytree(self.seed,self.root)
        self.target.mkdir(mode=0o700)
        store.bind(self.root,self.target)

    def run_copy(self):
        reply=store.replicate(self.root,self.target)
        self.assertEqual(reply,store.status(self.root))
        self.assertFalse(list(self.target.glob('*.part')))
        for x in (self.root.name,self.target.name,'server.key',(self.root/'profil.id').read_text()):
            self.assertNotIn(x,json.dumps(reply,ensure_ascii=False))
        return reply

    def test_skip_empty_duplicate_and_exclude_key(self):
        reply=self.run_copy()
        self.assertEqual((reply['copied'],reply['empty'],reply['rejected'],reply['ok']),(1,1,0,True))
        self.assertEqual(self.run_copy()['unchanged'],1)
        files=list(self.target.glob('*.studioarchiv'))
        self.assertEqual(len(files),1)
        self.assertEqual(files[0].read_bytes(),(self.vault/'echt.studioarchiv').read_bytes())
        self.assertEqual(len(list(self.target.iterdir())),2)
        self.assertTrue(overview(self.root)['copyDue'])
        self.assertTrue(fresh(reply['at'],60))

    def test_lost_medium_and_wrong_medium(self):
        holding=self.folder/'verschoben'
        self.target.rename(holding)
        self.assertEqual(self.run_copy()['code'],'TARGET')
        self.assertFalse(self.target.exists())
        self.target.mkdir(mode=0o700)
        p=self.target/store.TAG
        p.touch(mode=0o600);p.write_text('a'*64)
        self.assertEqual(self.run_copy()['code'],'TARGET')
        self.assertEqual(list(self.target.iterdir()),[p])

    def test_damage_no_replacement(self):
        self.assertTrue(self.run_copy()['ok'])
        dest=next(self.target.glob('*.studioarchiv'))
        dest.write_bytes(b'beschaedigt')
        self.assertEqual(self.run_copy()['code'],'REJECTED')
        self.assertEqual(dest.read_bytes(),b'beschaedigt')
        self.assertEqual(self.run_copy()['rejected'],1)

    def test_other_profile_same_key(self):
        other=self.folder/'fremd'
        with serve(other) as h:h.service.request('','setup',dict(password=secrets.token_urlsafe(27)))
        backup.create_backup(other/'bestand',self.vault/'fremd.studioarchiv',self.root/'server.key')
        (self.vault/'defekt.studioarchiv').write_bytes(b'fehler')
        reply=self.run_copy()
        self.assertEqual((reply['copied'],reply['rejected'],reply['empty'],reply['ok']),(1,2,1,False))
        self.assertEqual(len(list(self.target.glob('*.studioarchiv'))),1)

    def test_no_rebind_or_nesting(self):
        for target in (self.root,self.target,self.vault,self.folder):
            with self.assertRaises((AppError,backup.BackupError)):store.bind(self.root,target)
        with lock_database(self.root/'zweitkopie317'):
            with self.assertRaises(AppError):store.replicate(self.root,self.target)

    def test_empty_only(self):
        (self.vault/'echt.studioarchiv').unlink()
        report=self.run_copy()
        self.assertEqual(report['code'],'EMPTY')
        self.assertFalse(report['ok'])
        self.assertEqual(report['copied'],0)

    def test_read_only_plan(self):
        t=datetime(2026,12,17,14,tzinfo=timezone.utc)
        seq=[t-timedelta(hours=h) for h in (0,1,3,7,49,50,51,200,800,801,5000)]
        self.assertEqual(store.retention(seq,t),7)
        self.assertEqual(store.retention(seq[-1:],t),1)
        self.assertFalse(fresh('2099-12-17T14:00:00Z',60))
        self.assertFalse(fresh('ungültig',60))

    def test_dashboard_sanitizes(self):
        store.write_report(self.root/'betrieb317.json',dict(stamp=0,task='something',port=1,mirror=True))
        store.write_report(self.root/store.INFO,{'label':'vertraulich'})
        self.assertIsNone(store.status(self.root))
        self.assertFalse(overview(self.root)['active'])
        self.assertNotIn('vertraulich',json.dumps(overview(self.root)))
