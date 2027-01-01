"""Nur Wegwerfprofile, verschlüsselte Beispieldaten und lokale Rückspielproben."""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

from app import archiv317 as mirror, archiv320 as plan, server_backup as backup
from app.common import TZ
from app.daemon315 import serve


@contextmanager
def exchange(obj, name, changed):
    original = getattr(obj, name)
    setattr(obj, name, changed)
    try:
        yield
    finally:
        setattr(obj, name, original)


def utc(stamp):
    return datetime.fromtimestamp(stamp, timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def tree(folder):
    """Erkennt auch das Erzeugen und anschließende Entfernen einer Datei im Archivordner."""
    return {str(p.relative_to(folder)): (p.lstat().st_mtime_ns, p.lstat().st_ino,
                    hashlib.sha256(p.read_bytes()).digest() if p.is_file() and not p.is_symlink() else None)
            for p in (folder,*folder.rglob('*'))}


class Calendar(unittest.TestCase):
    def test_exact_hours_in_spring_and_fall(self):
        for at in (datetime(2026,3,29,12,tzinfo=TZ),datetime(2026,10,25,12,tzinfo=TZ)):
            start = at.astimezone(timezone.utc)-timedelta(days=1)
            self.assertEqual(plan.bucket(start.astimezone(TZ),at)[0],'recent')
            self.assertEqual(plan.bucket((start-timedelta(seconds=1)).astimezone(TZ),at)[0],'day')
            self.assertRaises(ValueError,plan.bucket,at+timedelta(seconds=1),at)
            self.assertRaises(ValueError,plan.bucket,at.replace(tzinfo=None),at)

    def test_calendar_boundaries_and_new_year_week(self):
        at = datetime(2027,2,12,23,59,tzinfo=TZ)
        for days,kind in ((30,'day'),(31,'week'),(84,'week'),(85,'old')):
            self.assertEqual(plan.bucket(at-timedelta(days=days),at)[0],kind)
        left = datetime(2026,12,31,23,59,tzinfo=TZ)
        right = datetime(2027,1,1,0,1,tzinfo=TZ)
        self.assertEqual(plan.bucket(left,at),plan.bucket(right,at))

    def test_equal_seconds_and_failed_representative(self):
        at = datetime(2026,12,17,14,tzinfo=timezone.utc)
        seq = [0,0,0,1,3,24,49,50,51,200,800,801,5000]
        unique = {n:(n,dict(createdAt=utc((at-timedelta(hours=h)).timestamp()),tested=False))
                  for n,h in enumerate(seq)}
        source = dict(info=plan._blank(),unique=unique)
        plan._plan(source,source,at,lambda path,_: path not in (0,6))
        self.assertEqual(source['info']['failedStarts'],2)
        self.assertEqual(source['info']['older'],utc((at-timedelta(hours=1)).timestamp()))
        self.assertEqual([r['reason'] for _,r in unique.values()],
                         ['failed','recovery','recovery','recovery','recent','recent','failed',
                          'day','review','day','week','review','review'])

    def test_limit_with_case_insensitive_suffix(self):
        class Fake:
            def __init__(self,num):
                self.num=num
            def iterdir(self):
                return (Path(f'Archiv-{i}.STUDIOARCHIV') for i in range(self.num))
        with exchange(plan,'_identity',lambda _: (0,)*7):
            self.assertEqual(len(plan._inventory(Fake(4096),None)),4096)
            with self.assertRaises(plan._Stop) as err:
                plan._inventory(Fake(4097),None)
            self.assertEqual(str(err.exception),'LIMIT')

    def test_compact_filters_untrusted_details_and_extra_fields(self):
        result=plan.preview('nicht-aufgerufen',cancel=lambda:True)
        result['private']='Testkonto'
        result['source']['private']='Testkonto'
        result['details']={'private':'Testkonto'}
        short=plan.compact(result)
        self.assertNotIn('Testkonto',json.dumps(short))
        self.assertEqual(short['code'],'CANCELLED')
        for change in (dict(at='2026-02-31T12:00:00Z'),dict(durationMs=True),dict(code='test'),
                       dict(code='OK',ok=True),dict(sameDevice=1),dict(source=[]),dict(ok=0),
                       dict(durationMs=2**53),dict(requiredBytes=23)):
            self.assertIsNone(plan.compact({**result,**change}),change)
        for change in (dict(freeBytes=-1),dict(files=4),dict(older='2026-10-10T12:00:00Z'),
                       dict(latest='Text'),dict(valid=True),dict(review=1),dict(tested=2)):
            self.assertIsNone(plan.compact(dict(result,source={**result['source'],**change})))
        for data in (None, '', [], {}, {'source':1}):
            self.assertIsNone(plan.compact(data))


@unittest.skipUnless(backup.available(),'Sicherungsbibliothek fehlt')
class Archive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.pool=Path(temp.name).resolve()
        cls.seed=cls.pool/'Quelle'
        cls.seed.mkdir(mode=0o700)
        cls.password=secrets.token_urlsafe(27)
        key=cls.seed/'server.key'
        backup.create_key(key)
        vault=cls.seed/'sicherungen'
        vault.mkdir(mode=0o700)
        with serve(cls.seed):
            pass
        cls.base=int(time.time())-100*86400
        cls.make(cls.pool/'leer.studioarchiv',cls.base-400)
        with serve(cls.seed) as live:
            token=live.service.request('','setup',dict(password=cls.password))['session']
            live.service.request(token,'remote.report',dict(_site='Nord',kind='help',request_id='archiv-320-nord'))
            live.service.request(token,'remote.report',dict(_site='Sued',kind='help',request_id='archiv-320-team2'))
        for i in range(3):
            cls.make(vault/f'Privat{i}.studioarchiv',cls.base-i*100)
        cls.make(cls.pool/'gleich.studioarchiv',cls.base)
        cls.make(cls.pool/'aktuell.studioarchiv',int(time.time())-40)
        cls.make(cls.pool/'morgen.studioarchiv',int(time.time())+86400)
        cls.make(cls.pool/'fremd.studioarchiv',cls.base+500,
                 "UPDATE meta SET value='abcdef1234567890' WHERE key='profile.instance'")
        cls.make(cls.pool/'defekt.studioarchiv',cls.base+600,
                 """INSERT OR REPLACE INTO meta VALUES('server.1.daily.Sued','{"day":"9999-12-31"}')""")

    @classmethod
    def make(cls,path,stamp,change=None):
        stage=backup.stage_backup(cls.seed/'bestand')
        stage.created=stamp
        if change:
            with stage.copies[0] as db:
                db.execute(change)
        backup.seal_backup(stage,path,cls.seed/'server.key')

    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home=Path(temp.name).resolve()
        self.root=self.home/'Studio Übung'
        shutil.copytree(self.seed,self.root)
        self.vault=self.root/'sicherungen'
        self.new=self.vault/'Privat0.studioarchiv'
        self.old=self.vault/'Privat2.studioarchiv'
        self.key=self.root/'server.key'
        self.target=self.home/'Zweiter Ordner'
        self.target.mkdir(mode=0o700)
        self.ident=(self.root/'profil.id').read_text('ascii')

    def mirrored(self):
        mirror.bind(self.root,self.target)
        self.assertTrue(mirror.replicate(self.root,self.target)['ok'])

    def run_plan(self,expected,*,target=None,cancel=None):
        before=tree(self.home)
        result=plan.preview(self.root,target,cancel=cancel)
        self.assertEqual(result['code'],expected,result)
        self.assertEqual(result['ok'],expected in ('OK','LOCAL'))
        self.assertEqual(tree(self.home),before)
        short=plan.compact(result)
        self.assertIsNotNone(short)
        self.assertNotIn('details',short)
        for item in (self.ident,str(self.root),str(self.target),self.password,'Privat0','server.key','Stand-'):
            self.assertNotIn(item,json.dumps(result,ensure_ascii=False))
        return result

    def dest(self,file):
        return self.target/('Stand-'+hashlib.sha256(file.read_bytes()).hexdigest()+'.studioarchiv')

    def test_local_two_real_rehearsals_keep_singles_and_old(self):
        self.new.rename(self.new.with_suffix('.STUDIOARCHIV'))
        os.utime(self.old,(time.time(),time.time()))
        r=self.run_plan('LOCAL')
        self.assertIsNone(r['target'])
        self.assertEqual(r['source']['latest'],utc(self.base))
        self.assertEqual(r['source']['older'],utc(self.base-100))
        self.assertEqual(r['source']['tested'],2)
        self.assertEqual(r['source']['protected'],3)
        self.assertEqual(r['source']['standalone'],3)
        self.assertEqual(r['source']['reviewBytes'],0)

    def test_linked_old_copies_and_report_read_only(self):
        self.mirrored()
        r=self.run_plan('OK',target=self.target)
        self.assertTrue(r['sameDevice'])
        self.assertEqual(r['missingBytes'],0)
        self.assertEqual(r['requiredBytes'],64*1024*1024)
        for name in ('source','target'):
            self.assertEqual(r[name]['tested'],2)
            self.assertEqual(r[name]['protected'],2)
            self.assertEqual(r[name]['review'],1)
            self.assertEqual(r[name]['reviewBytes'],self.old.stat().st_size)
        self.assertEqual(r['source']['latest'],r['target']['latest'])

    def test_reserve_from_real_report_changes_neither_archive(self):
        self.mirrored()
        report=plan.compact(self.run_plan("OK",target=self.target))
        before=(tree(self.root),tree(self.target))
        command=[sys.executable,"-B","scripts/archivreserve354.py","--archiv-mib","16","--reserve-mib","128"]
        proc=subprocess.run(command,input=json.dumps(report).encode(),capture_output=True,timeout=30)
        self.assertEqual(proc.returncode,1)
        result=json.loads(proc.stdout)
        self.assertIn("GEMEINSAMER_SPEICHER",result["gruende"])
        self.assertFalse(result["loeschfreigabe"])
        self.assertEqual(result["ablagen"]["Zentrale"]["geschuetzt"],2)
        self.assertEqual(result["ablagen"]["Zweitziel"]["vorherigerStart"],report["target"]["older"])
        self.assertEqual(before,(tree(self.root),tree(self.target)))

    def test_same_second_and_byte_duplicate_not_two_points(self):
        self.old.unlink()
        (self.vault/'Privat1.studioarchiv').unlink()
        shutil.copyfile(self.pool/'gleich.studioarchiv',self.vault/'gleich.studioarchiv')
        shutil.copyfile(self.new,self.vault/'doppelt.studioarchiv')
        r=self.run_plan('LIMITED')['source']
        self.assertEqual((r['files'],r['valid'],r['duplicates'],r['tested'],r['protected']),(3,2,1,2,3))
        self.assertIsNone(r['older'])

    def test_invalid_newer_and_unstartable_newer_never_displace_good(self):
        (self.vault/'später.studioarchiv').write_bytes(self.new.read_bytes()[:-1])
        for extra in ('defekt.studioarchiv','leer.studioarchiv','morgen.studioarchiv','fremd.studioarchiv'):
            shutil.copyfile(self.pool/extra,self.vault/extra)
        r=self.run_plan('REJECTED')['source']
        self.assertEqual((r['latest'],r['older']),(utc(self.base),utc(self.base-100)))
        self.assertEqual((r['empty'],r['rejected'],r['failedStarts'],r['tested']),(1,3,1,2))
        self.assertEqual((r['files'],r['protected'],r['review']),(8,8,0))

    def test_empty_and_no_admin(self):
        for p in self.vault.iterdir():
            p.unlink()
        self.assertEqual(self.run_plan('EMPTY')['source']['files'],0)
        shutil.copyfile(self.pool/'leer.studioarchiv',self.vault/'leer.studioarchiv')
        self.assertEqual(self.run_plan('EMPTY')['source']['empty'],1)

    def test_empty_newer_than_real_stands_blocks_review(self):
        self.mirrored()
        stage=backup.stage_backup(self.seed/'bestand')
        with stage.copies[0] as db:
            db.execute('UPDATE users SET enabled=0')
        backup.seal_backup(stage,self.vault/'neuer-leer.studioarchiv',self.key)
        r=self.run_plan('LIMITED',target=self.target)
        self.assertEqual(r['source']['empty'],1)
        self.assertEqual(r['source']['review'],0)
        self.assertEqual(r['target']['review'],0)

    def test_target_only_remains_protected(self):
        self.mirrored()
        self.old.unlink()
        r=self.run_plan('OK',target=self.target)
        self.assertEqual(r['target']['standalone'],1)
        self.assertEqual(r['target']['protected'],3)
        self.assertIn('single',[item['reason'] for item in r['details']['target']])

    def test_target_fallback_and_standalone(self):
        self.mirrored()
        self.dest(self.new).write_bytes(b'Beschaedigt')
        r=self.run_plan('REJECTED',target=self.target)
        self.assertEqual(r['target']['latest'],utc(self.base-100))
        self.assertEqual(r['target']['older'],utc(self.base-200))
        self.assertEqual(r['target']['rejected'],1)
        self.assertEqual(r['source']['review'],0)
        self.assertEqual(r['missingBytes'],self.new.stat().st_size)

    def test_target_requires_content_name_even_with_valid_bytes(self):
        self.mirrored()
        self.dest(self.new).rename(self.target/'Umbenannt.studioarchiv')
        r=self.run_plan('REJECTED',target=self.target)
        self.assertIn('name',[item['reason'] for item in r['details']['target']])
        self.assertEqual(r['target']['protected'],3)

    def test_target_missing_and_byte_budget_exact(self):
        mirror.bind(self.root,self.target)
        shutil.copyfile(self.new,self.vault/'gleiches Original.studioarchiv')
        expected=sum((self.vault/f'Privat{i}.studioarchiv').stat().st_size for i in range(3))
        usage=shutil.disk_usage
        for delta,code in ((-1,'SPACE'),(0,'LIMITED')):
            def space(path):
                free=expected+plan.MIN_FREE+delta
                return usage(path)._replace(free=free) if Path(path)==self.target else usage(path)
            with exchange(shutil,'disk_usage',space):
                r=self.run_plan(code,target=self.target)
            self.assertEqual(r['missingBytes'],expected)
            self.assertEqual(r['requiredBytes'],expected+plan.MIN_FREE)
            self.assertEqual(r['shortfallBytes'],-delta)
            self.assertEqual(r['source']['standalone'],3)
            self.assertEqual(r['source']['duplicates'],1)

    def test_bound_but_omitted_and_wrong_target(self):
        mirror.bind(self.root,self.target)
        self.run_plan('LIMITED')
        other=self.home/'Falsches Ziel'
        other.mkdir(mode=0o700)
        bogus=other/mirror.TAG
        bogus.touch(mode=0o600)
        bogus.write_text('a'*64)
        self.run_plan('TARGET',target=other)
        self.run_plan('TARGET',target=self.vault)
        self.target.rename(self.home/'abgezogen')
        self.run_plan('TARGET',target=self.target)
        self.assertFalse(self.target.exists())

    def test_key_and_missing_source_not_created(self):
        self.key.rename(self.root/'alt.key')
        self.run_plan('KEY')
        backup.create_key(self.key)
        self.assertEqual(self.run_plan('REJECTED')['source']['rejected'],3)
        shutil.rmtree(self.vault)
        self.run_plan('IO')
        self.assertFalse(self.vault.exists())

    def test_allow_only_regular_direct_files(self):
        try:
            os.link(self.new,self.vault/'Hardlink.studioarchiv')
        except OSError:
            self.skipTest('Hardlinks nicht verfügbar')
        (self.vault/'Ordner.studioarchiv').mkdir()
        r=self.run_plan('REJECTED')['source']
        self.assertEqual(r['rejected'],3)
        self.assertEqual(r['latest'],utc(self.base-100))

    @unittest.skipIf(os.name=='nt','Windows-Verknüpfungen erfordern gesonderte Rechte')
    def test_symlink_and_indirect_directory(self):
        (self.vault/'Verweis.studioarchiv').symlink_to(self.old)
        self.assertEqual(self.run_plan('REJECTED')['source']['rejected'],1)
        real=self.root
        self.root=self.home/'alias'
        self.root.symlink_to(real,target_is_directory=True)
        self.run_plan('IO')

    @unittest.skipIf(os.name=='nt','Windows-Berechtigungen separat abnehmen')
    def test_insecure_permissions_and_nested_temp(self):
        self.vault.chmod(0o755)
        self.run_plan('IO')
        self.vault.chmod(0o700)
        self.key.chmod(0o644)
        self.run_plan('KEY')
        self.key.chmod(0o600)
        previous=os.environ.get('TMPDIR')
        try:
            os.environ['TMPDIR']=str(self.root)
            self.run_plan('IO')
        finally:
            if previous is not None:
                os.environ['TMPDIR']=previous
            else:
                del os.environ['TMPDIR']

    def test_abort_before_and_during_rehearsal_then_retry(self):
        before=self.run_plan('CANCELLED',cancel=lambda:True)
        self.assertFalse(before['details'])
        started=[]
        original=plan.restore._start
        def start(path,profile):
            started.append(path)
            original(path,profile)
        with exchange(plan.restore,'_start',start):
            stopped=self.run_plan('CANCELLED',cancel=lambda:bool(started))
        self.assertEqual(len(started),1)
        self.assertFalse(started[0].exists())
        self.assertFalse(stopped['details'])
        self.assertEqual(self.run_plan('LOCAL')['source']['tested'],2)

    def test_competing_publication_aborts_before_work(self):
        (self.vault/'.shapemygym-test.part').write_bytes(b'in Arbeit')
        self.assertFalse(self.run_plan('CHANGED')['details'])

    def test_inventory_replaced_during_check(self):
        original=plan._trial
        def changed(*args):
            result=original(*args)
            self.old.write_bytes(b'Andere Datei')
            return result
        with exchange(plan,'_trial',changed):
            r=plan.preview(self.root)
        self.assertEqual(r['code'],'CHANGED')
        self.assertFalse(r['details'])
        self.assertEqual(self.old.read_bytes(),b'Andere Datei')

    def test_swapped_medium_even_with_matching_tag(self):
        self.mirrored()
        original=plan._trial
        def replace(*args):
            result=original(*args)
            saved=self.home/'beiseite'
            if not saved.exists():
                self.target.rename(saved)
                shutil.copytree(saved,self.target)
            return result
        with exchange(plan,'_trial',replace):
            r=plan.preview(self.root,self.target)
        self.assertEqual(r['code'],'CHANGED')
        self.assertFalse(r['details'])

    def test_private_cli_read_only(self):
        before=tree(self.home)
        run=subprocess.run([sys.executable,'-B',str(Path(__file__).resolve().parents[1]/'archiv320.py'),
                            '--root',str(self.root),'--json'],capture_output=True,timeout=90,check=True)
        self.assertFalse(run.stderr)
        self.assertEqual(tree(self.home),before)
        r=json.loads(run.stdout)
        self.assertEqual(r,plan.compact(r))
        self.assertEqual(r['code'],'LOCAL')
        self.assertNotIn('details',r)
