"""Kopien zweier Studios und die temporäre Ablage der Übernahmeprüfung."""
from contextlib import contextmanager, closing
from copy import deepcopy
import hashlib
import http.client
import json
import os
from pathlib import Path
import shutil
import tempfile
import threading
import unittest

from app import server_backup as backup, uebernahme321 as transfer, uebernahmeprobe321 as probe
from app.uebernahme321 import Source, check
import uebernahme321 as viewer


@contextmanager
def replace(module,attr,fn):
    old=getattr(module,attr)
    setattr(module,attr,fn)
    try:yield
    finally:setattr(module,attr,old)


def snapshot(root):
    return {p.relative_to(root):(p.stat().st_mtime_ns,hashlib.sha256(p.read_bytes()).digest())
            for p in root.rglob('*') if p.is_file()}


class Transfer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.base=Path(temp.name)/'Bestand'
        a,b=probe.seed(cls.base)
        cls.files=[p.relative_to(cls.base) for p in (a,b)]

    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp=Path(temp.name)
        self.root=self.tmp/'Server Ä'
        shutil.copytree(self.base,self.root)
        self.a,self.b=[self.root/p for p in self.files]
        self.x=Source(self.root,self.a)
        self.y=Source(self.root,self.b)

    def test_source_only_is_not_a_business_clearance(self):
        first=check(self.x)
        self.assertEqual(first['code'],'MATCH',first)
        second=check(self.y)
        self.assertEqual(second['code'],'REVIEW',second)
        self.assertEqual(second['mode'],'RESTORE')
        self.assertTrue(second['partnerJournal'])
        for site in ('Nord','Sued'):
            self.assertTrue(second['sites'][site]['unchanged'])
        self.assertIn('UNKNOWN',second['sites']['Sued']['blockers'])
        self.assertNotIn('UNKNOWN',second['sites']['Nord']['blockers'])

    def test_changed_journal_pause_hold_and_unknown(self):
        state=snapshot(self.tmp)
        data=check(self.x,self.y)
        self.assertEqual(data['code'],'DIFFERENT',data)
        self.assertLess(data['beforeAt'],data['afterAt'])
        self.assertFalse(data['partnerJournal'])
        ma,team2=[data['sites'][site] for site in ('Nord','Sued')]
        self.assertEqual(ma['delta']['openCent'],-1175)
        self.assertEqual(team2['before']['openCent'],team2['after']['openCent'])
        self.assertEqual(team2['after']['openCent'],8980)
        self.assertEqual([team2['delta'][k] for k in ('pauses','holds','unknown')],[1,1,1])
        self.assertIn('UNASSIGNED',team2['blockers'])
        self.assertEqual(snapshot(self.tmp),state)

    def test_export_is_compact_and_does_not_expose_details(self):
        data=check(self.x,self.y)
        raw=json.dumps(data)
        for word in ('@','Archiv Test','PROBE-ARCHIV','Vertragspartner','server.key','offene-zuordnung',
                     self.root.name,(self.root/'profil.id').read_text()):
            self.assertNotIn(word,raw)
        self.assertEqual(transfer.compact(dict(data,path=str(self.root))),data)
        for key,val in (('code','MATCH'),('partnerJournal',1),('excludedPhotos',[True,0]),('mode','OTHER'),
                        ('beforeAt','2026-02-31T12:23:00Z'),('durationMs',False)):
            self.assertIsNone(transfer.compact(dict(data,**{key:val})),key)
        bad=deepcopy(data)
        bad['sites']['Sued']['after']['unknown']=0
        self.assertIsNone(transfer.compact(bad))
        self.assertNotIn('sites',transfer.compact(dict(data,code='CHANGED')))

    def test_second_archive_after_change_of_key(self):
        alternate=self.tmp/'Ersatz'
        alternate.mkdir(mode=0o700)
        key=alternate/'server.key'
        shutil.copyfile(self.root/'profil.id',alternate/'profil.id')
        vault=alternate/'sicherungen'
        vault.mkdir(mode=0o700)
        backup.create_key(key)
        backup.restore_backup(self.b,alternate/'bestand',self.y.key)
        backup.create_backup(alternate/'bestand',vault/'ersatz.studioarchiv',key)
        data=check(self.y,Source(alternate))
        self.assertEqual(data['code'],'REVIEW',data)
        self.assertTrue(all(v['unchanged'] for v in data['sites'].values()))

    def test_different_profile_is_rejected(self):
        alt=self.tmp/'Fremd'
        shutil.copytree(self.root,alt)
        (alt/'profil.id').write_bytes(b'1234567890abcdef')
        self.assertEqual(check(self.x,Source(alt,alt/self.files[0]))['code'],'PROFILE')
        self.assertEqual(check(Source(alt,alt/self.files[0]))['code'],'PROFILE')

    def test_wrong_and_missing_key_fail_closed(self):
        bad=self.root/'Zweiter.key'
        backup.create_key(bad)
        self.assertEqual(check(Source(self.root,self.a,bad))['code'],'ARCHIVE')
        bad.unlink()
        self.assertEqual(check(Source(self.root,self.a,bad))['code'],'KEY')

    def test_no_fallback_to_older_unverified_stand(self):
        folder=self.root/'sicherungen'
        folder.mkdir(mode=0o700,exist_ok=True)
        for p in folder.iterdir():
            if p.suffix.lower()=='.studioarchiv':p.unlink()
        self.assertEqual(check(Source(self.root))['code'],'EMPTY')
        shutil.copyfile(self.a,folder/'Eins.studioarchiv')
        shutil.copyfile(self.a,folder/'Zwei.studioarchiv')
        self.assertEqual(check(Source(self.root))['code'],'MATCH')
        (folder/'Drei.studioarchiv').write_bytes(b'Stand unklar')
        self.assertEqual(check(Source(self.root))['code'],'ARCHIVE')
        self.assertEqual(check(self.x)['code'],'MATCH')

    def test_same_second_different_content_needs_explicit_choice(self):
        folder=self.root/'sicherungen'
        folder.mkdir(mode=0o700,exist_ok=True)
        for p in folder.iterdir():
            if p.suffix.lower()=='.studioarchiv':p.unlink()
        moment=transfer.time.time()-5
        with replace(backup.time,'time',lambda:moment):
            backup.create_backup(self.root/'bestand',folder/'Eins.studioarchiv',self.x.key)
            backup.create_backup(self.root/'bestand',folder/'Zwei.studioarchiv',self.x.key)
        self.assertEqual(check(Source(self.root))['code'],'AMBIGUOUS')
        self.assertEqual(check(Source(self.root,folder/'Zwei.studioarchiv'))['code'],'REVIEW')

    def test_future_archive_requires_clock_check(self):
        moment=transfer.time.time()+7200
        with replace(backup.time,'time',lambda:moment):
            future=self.b.parent/'future.studioarchiv'
            backup.create_backup(self.root/'bestand',future,self.x.key)
        self.assertEqual(check(Source(self.root,future))['code'],'CLOCK')

    @unittest.skipIf(os.name=='nt','Unix-Dateirechte und Links')
    def test_links_permissions_and_temporary_destination(self):
        link=self.a.parent/'link.studioarchiv'
        link.symlink_to(self.a)
        self.assertEqual(check(Source(self.root,link))['code'],'ARCHIVE')
        link.unlink()
        os.link(self.b,link)
        self.assertEqual(check(self.y)['code'],'ARCHIVE')
        self.root.chmod(0o755)
        self.assertEqual(check(self.x)['code'],'IO')
        self.root.chmod(0o700)
        with replace(tempfile,'gettempdir',lambda:str(self.root)):
            self.assertEqual(check(self.x)['code'],'IO')

    def test_space_cancel_and_cleanup(self):
        self.assertEqual(check(self.x,cancel=lambda:True)['code'],'CANCELLED')
        stats=shutil.disk_usage(self.tmp)
        with replace(shutil,'disk_usage',lambda p:stats._replace(free=0)):
            self.assertEqual(check(self.x)['code'],'SPACE')
        with replace(tempfile,'gettempdir',lambda:str(self.tmp)):
            before=snapshot(self.tmp)
            cancelled=threading.Event()
            run=transfer.business.compare
            def wrapped(*a,**kw):
                result=run(*a,**kw)
                cancelled.set()
                return result
            with replace(transfer.business,'compare',wrapped):
                data=check(self.x,self.y,cancel=cancelled.is_set)
            self.assertEqual(data['code'],'CANCELLED')
            self.assertNotIn('sites',data)
            self.assertEqual(before,snapshot(self.tmp))
            self.assertEqual(list(self.tmp.iterdir()),[self.root])

    def test_inventory_changes_discard_complete_report(self):
        run=transfer.business.compare
        def wrapped(*a,**kw):
            result=run(*a,**kw)
            self.a.write_bytes(self.b.read_bytes())
            return result
        with replace(transfer.business,'compare',wrapped):
            data=check(self.x,self.y)
        self.assertEqual(data['code'],'CHANGED')
        self.assertNotIn('sites',data)

    def test_window_rejects_bad_report(self):
        state=check(self.x,self.y)
        def fake(*args,**kw):return dict(state,mode='RESTORE')
        with viewer.viewer(self.x,self.y,executor=fake) as srv:
            srv.review.request(dict(op='run',revision=0))
            srv.review.job.join(5)
            self.assertEqual(srv.review.state,'failed')
            self.assertIsNone(srv.review.report)

    def test_window_does_not_accept_source_changes(self):
        with viewer.viewer(self.x,self.y) as srv:
            th=threading.Thread(target=srv.serve_forever,args=(.01,))
            th.start()
            try:
                headers={'Origin':'http://'+srv.addr,'X-Start':srv.secret,'Content-Type':'application/json'}
                with closing(http.client.HTTPConnection(srv.addr,timeout=5)) as c:
                    c.request('POST','/review',json.dumps(dict(op='run',revision=0,root='xyz')),headers)
                    r=c.getresponse()
                    self.assertEqual(r.status,400)
                    self.assertNotIn(b'xyz',r.read())
                self.assertIsNone(srv.review.job)
            finally:
                srv.shutdown()
                th.join()
