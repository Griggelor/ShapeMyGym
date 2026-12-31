"""Private, temporäre Zweitziele auf demselben Testrechner und getrennte Profilzuordnung."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import secrets
import shutil
import tempfile
import time
import unittest

from app import archiv317 as store,server_backup as backup
from app.daemon315 import serve
from app.betrieb317 import fresh,overview
from app.common import AppError,now
from restore import lock_database
from tests.ersatz import substitute


class StatusReport(unittest.TestCase):
    delays = [.01,.02,.04,.08,.16]

    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.path = root/'anlauf320.json'
        store.write_report(self.path,dict(stamp=1,started=False))
        self.before = self.path.read_bytes()
        self.updated = dict(stamp=2,started=True)

    def exercise(self,codes,*,success):
        errors = []
        for code in codes:
            error = PermissionError("Statusdatei belegt")
            if code is not None:
                error.winerror = code
            errors.append(error)
        attempts,waits = [],[]
        replace = os.replace

        def publish(source,destination):
            source = Path(source)
            self.assertEqual(Path(destination),self.path)
            self.assertEqual(source.parent,self.path.parent)
            self.assertNotEqual(source,self.path)
            self.assertEqual(self.path.read_bytes(),self.before)
            self.assertEqual(json.loads(source.read_bytes()),self.updated)
            attempts.append(source)
            if len(attempts)<=len(errors):
                raise errors[len(attempts)-1]
            replace(source,destination)

        def pause(seconds):
            self.assertEqual(self.path.read_bytes(),self.before)
            self.assertEqual(len(attempts),len(waits)+1)
            waits.append(seconds)

        with substitute(os,'replace',publish),substitute(time,'sleep',pause):
            if success:
                store.write_report(self.path,self.updated)
                self.assertEqual(json.loads(self.path.read_bytes()),self.updated)
            else:
                with self.assertRaises(PermissionError) as caught:
                    store.write_report(self.path,self.updated)
                self.assertIs(caught.exception,errors[-1])
                self.assertEqual(self.path.read_bytes(),self.before)
        self.assertEqual(len(attempts),len(errors)+int(success))
        self.assertEqual(len(set(attempts)),1)
        self.assertEqual(waits,self.delays[:len(attempts)-1])
        self.assertEqual(list(self.path.parent.iterdir()),[self.path])

    def test_temporary_sharing_conflicts_allow_last_attempt(self):
        self.exercise([5,32,33,5,32],success=True)

    def test_permanent_conflict_preserves_previous_report(self):
        self.exercise([32]*6,success=False)

    def test_unrelated_errors_stop_immediately(self):
        for codes in ([None],[2],[32,112]):
            with self.subTest(codes=codes):
                self.exercise(codes,success=False)

    @unittest.skipUnless(os.name=='nt','Windows-Dateifreigabe')
    def test_windows_reader_releases_file_on_first_retry(self):
        waits = []
        with self.path.open('rb') as reader:
            def release(seconds):
                if not waits:
                    self.assertEqual(reader.read(),self.before)
                    reader.close()
                waits.append(seconds)
            with substitute(time,'sleep',release):
                store.write_report(self.path,self.updated)
            if not waits:
                self.assertEqual(reader.read(),self.before)
        self.assertEqual(json.loads(self.path.read_bytes()),self.updated)
        self.assertEqual(list(self.path.parent.iterdir()),[self.path])
        if not waits:
            self.skipTest('Das Dateisystem erlaubt den Austausch trotz geöffnetem Lesezugriff.')
        self.assertEqual(waits,self.delays[:len(waits)])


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

    def test_mixed_case_replicate_and_rehearse(self):
        from app import archiv320,recovery317
        (self.vault/'leer.studioarchiv').unlink()
        key=self.root/'server.key'
        snapshot=backup.stage_backup(self.root/'bestand')
        snapshot.created-=3600
        backup.seal_backup(snapshot,self.vault/'alt.StudioArchiv',key)
        current=self.vault/'echt.studioarchiv'
        moved=self.vault/'neu.STUDIOARCHIV'
        current.rename(moved)
        self.assertEqual(set(store.inventory(self.root)),set(archiv320._inventory(self.vault,None)))
        first=self.run_copy()
        self.assertEqual((first['copied'],first['total']),(2,2))
        self.assertEqual({f.read_bytes() for f in self.target.glob('*.studioarchiv')},
                         {f.read_bytes() for f in self.vault.iterdir()})
        checked=recovery317.run(self.root)
        self.assertTrue(checked['ok'])
        self.assertEqual((checked['checked'],checked['createdAt']),(2,first['latest']))
        again=self.run_copy()
        self.assertEqual((again['unchanged'],again['copied']),(2,0))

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
