"""Erkennung unvollständiger Proben sowie reduzierte und rollenabhängige Betriebsanzeigen."""
import io
import json
from contextlib import redirect_stdout
from datetime import datetime,timezone,timedelta
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace
import secrets
import unittest

from app import betrieb317 as ops,archiv317 as store,monitor317
from app.common import AppError,SITES,now
from app.daemon315 import serve
from scripts.dauerlauf317 import Log,summary


class Report(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.path=self.root/'Versuch.jsonl'
        self.at=datetime(2026,12,29,tzinfo=timezone.utc)

    def simulate(self,times,days=3,finish=True,drift=0):
        with self.path.open('w') as f:
            def write(phase,n,t,delta=0):
                stamp=self.at+timedelta(seconds=t+delta)
                data=dict(version='3.17',at=stamp.isoformat(),targetSeconds=days*86400,
                          cycles=n,elapsed=t,state=phase)
                f.write(json.dumps(data)+'\n')
            write('starting',0,0)
            for i,t in enumerate(times,1):write('cycle',i,t)
            if finish:write('passed',i,t,drift)
        return summary(self.path)

    def test_synthetic_72h_report(self):
        self.assertTrue(self.simulate(range(0,259201,30))['continuous72h'])

    def test_missing_end_and_too_short(self):
        self.assertFalse(self.simulate([0,30,60],finish=False)['passed'])
        self.assertFalse(self.simulate([0,30,60])['passed'])

    def test_gap_and_clock_jump(self):
        self.assertEqual(self.simulate([0,30,92])['reason'],'Zeitlücke oder Uhrsprung')
        self.assertEqual(self.simulate([0,30],drift=60)['reason'],'Zeitlücke oder Uhrsprung')

    def test_stopped_or_partial(self):
        with redirect_stdout(io.StringIO()):
            log=Log(self.root,60)
            log.cycles=1
            log.put('cycle',0)
            with self.assertRaises(RuntimeError):log.finish(10)
            log.put('stopped',2)
            log.file.close()
        self.assertFalse(summary(log.path)['passed'])
        with log.path.open('a') as f:f.write('{"state":"passed"')
        self.assertFalse(summary(log.path)['passed'])

    def test_role_and_no_database_values(self):
        with serve(self.root,betrieb317=True) as server:
            service=server.service
            pw=secrets.token_urlsafe(27)
            token=service.request('','setup',dict(password=pw))['session']
            service.request(token,'studio.user',dict(_site=SITES[0],role='service',login='teamtest',password=pw))
            key=service.request('','login',dict(login='teamtest',password=pw))['session']
            for site in SITES:
                view=service.request(token,'server.status',dict(_site=site))['operations']
                for x in (pw,key,token,str(self.root),service.studio):self.assertNotIn(x,json.dumps(view))
            with self.assertRaises(AppError):service.request(key,'server.status',dict(_site=SITES[0]))
            self.assertNotIn('server',service.request(key,'state',dict(_site=SITES[0])))

    def test_watch_does_not_ignore_failures(self):
        marker=self.root/ops.SIGNAL
        self.assertFalse(ops.maintenance_fault(self.root))
        base=dict(stamp=int(time.time()),task='idle',mirror=False,port=18737)
        store.write_report(marker,base)
        self.assertFalse(ops.maintenance_fault(self.root))
        store.write_report(marker,dict(base,task='failure'))
        self.assertTrue(ops.maintenance_fault(self.root))
        store.write_report(marker,dict(base,stamp=int(time.time())-55))
        self.assertTrue(ops.maintenance_fault(self.root))
        store.write_report(marker,base)
        (self.root/store.TAG).touch(mode=0o600)
        self.assertTrue(ops.maintenance_fault(self.root))

    def test_lost_or_damaged_report(self):
        base=dict(stamp=int(time.time()),task='restore',mirror=False,port=18737)
        store.write_report(self.root/ops.SIGNAL,base)
        (self.root/'sicherung.aktiv').touch(mode=0o600)
        self.assertFalse(ops.maintenance_fault(self.root))
        store.write_report(self.root/ops.SIGNAL,dict(base,task='idle'))
        self.assertTrue(ops.maintenance_fault(self.root))
        store.write_report(self.root/ops.SIGNAL,base)
        store.write_report(self.root/ops.recovery317.REPORT,dict(ok=True))
        self.assertTrue(ops.maintenance_fault(self.root))

    def test_archive_capacity(self):
        for count,state in ((3686,'normal'),(3687,'warning'),(4096,'full'),(4097,'blocked')):
            with self.subTest(count=count):
                store.write_report(self.root/ops.SIGNAL,dict(stamp=int(time.time()),task='idle',
                    mirror=True,port=1,initial=False,archives=count,freeMiB=512))
                store.write_report(self.root/store.INFO,dict(ok=True,code='OK',at=now(),latest=now(),
                    sameDevice=False,freeMiB=256,total=1,copied=1,unchanged=0,rejected=0,
                    empty=0,kept=1,bytes=100,targetCount=count))
                before={p.name:p.read_bytes() for p in self.root.iterdir() if p.is_file()}
                report=ops.overview(self.root)
                for side,free in (('sourceCapacity',512),('mirrorCapacity',256)):
                    self.assertEqual(report[side],dict(count=count,limit=4096,state=state,
                        freeMiB=free,seconds=max(0,4096-count)*900))
                self.assertEqual(before,{p.name:p.read_bytes() for p in self.root.iterdir() if p.is_file()})
        for unknown in (None,-1,True,"abc"):
            self.assertIsNone(ops.capacity(unknown,0))

    def test_setup_and_age_at_both_targets(self):
        profile=secrets.token_hex(8)
        (self.root/'profil.id').touch(mode=0o600)
        (self.root/'profil.id').write_text(profile)
        def signal(initial):
            store.write_report(self.root/ops.SIGNAL,dict(stamp=int(time.time()),task='idle',
                               mirror=True,port=1,initial=initial))
        def reports(source,copy):
            r=ops.recovery317._report()
            if source:
                r.update(ok=True,code='BACKUP_OK',ready=True,createdAt=source,checked=1)
            else:
                r.update(code='BACKUP_EMPTY')
            a=dict(ok=bool(copy),code='OK' if copy else 'EMPTY',at=now(),latest=copy,sameDevice=True,
                   freeMiB=100,total=1,copied=int(bool(copy)),unchanged=0,rejected=0,
                   empty=int(not copy),kept=int(bool(copy)),bytes=100 if copy else 0)
            ops.recovery317._publish(self.root,profile,r)
            store.write_report(self.root/store.INFO,a)
        signal(True)
        reports(None,None)
        self.assertFalse(ops.maintenance_fault(self.root))
        signal(False)
        reports(now(),now())
        self.assertFalse(ops.maintenance_fault(self.root))
        old=(datetime.now(timezone.utc)-timedelta(hours=1)).strftime('%Y-%m-%dT%H:%M:%SZ')
        for bad in (None,old):
            for name in ('rehearsal','archive'):
                with self.subTest(name=name,old=bool(bad)):
                    reports(bad,now()) if name=='rehearsal' else reports(now(),bad)
                    self.assertTrue(ops.maintenance_fault(self.root))
                    row=ops.overview(self.root)[name]
                    self.assertTrue(row['reportFresh'])
                    self.assertFalse(row['dataFresh'])
                    self.assertFalse(row['fresh'])
        reports(now(),now())
        self.assertFalse(ops.maintenance_fault(self.root))

    def test_setup_retry_clears_only_the_recovered_task(self):
        from betrieb317 import Maintenance
        profile=secrets.token_hex(8)
        (self.root/'profil.id').touch(mode=0o600)
        (self.root/'profil.id').write_text(profile)
        (self.root/'sicherung.aktiv').touch(mode=0o600)
        folder=self.root/'sicherungen'
        folder.mkdir(mode=0o700)
        archive=folder/'test.studioarchiv'
        archive.touch(mode=0o600)
        worker=Maintenance(self.root,0,None)
        worker.configured=True
        worker.previous=((archive.name,0,archive.stat().st_mtime_ns),)
        worker.next_check=time.monotonic()+3600
        def finish(task,code):
            worker.task=task
            worker.process=SimpleNamespace(poll=lambda:code)
            worker.tick()
            worker.publish()
        # Die vor Einrichtung begonnene Leerprobe endet erst nach dem Einrichten.
        report=ops.recovery317._report()
        report.update(code='BACKUP_EMPTY')
        ops.recovery317._publish(self.root,profile,report)
        finish('restore',1)
        self.assertEqual(worker.task,'failure')
        finish('restore',0)
        self.assertEqual(worker.task,'failure')
        report.update(ok=True,code='BACKUP_OK',ready=True,createdAt='2000-01-01T00:00:00Z',checked=1)
        ops.recovery317._publish(self.root,profile,report)
        finish('restore',0)
        self.assertEqual(worker.task,'failure')
        report.update(createdAt=now())
        ops.recovery317._publish(self.root,profile,report)
        finish('restore',0)
        self.assertEqual(worker.task,'idle')
        self.assertFalse(ops.maintenance_fault(self.root))
        worker.mirror=self.root/'zweitziel'
        finish('copy',1)
        finish('restore',0)
        self.assertEqual(worker.task,'failure')
        self.assertTrue(ops.maintenance_fault(self.root))
        store.write_report(self.root/store.INFO,dict(ok=True,code='OK',at=now(),latest=now(),
            sameDevice=False,freeMiB=100,total=1,copied=1,unchanged=0,rejected=0,empty=0,kept=1,bytes=100))
        finish('copy',0)
        self.assertEqual(worker.task,'idle')
        self.assertFalse(ops.maintenance_fault(self.root))

    def test_maintenance_observes_committed_setup_after_restart(self):
        from betrieb317 import Maintenance
        with serve(self.root) as server:
            observer=Maintenance(self.root,0,None)
            observer.publish()
            self.assertTrue(ops.state(self.root)['initial'])
            server.service.request('','setup',dict(password=secrets.token_urlsafe(27)))
            for worker in (observer,Maintenance(self.root,0,None)):
                worker.publish()
                self.assertFalse(ops.state(self.root)['initial'])

    def test_no_stale_success(self):
        record=dict(ok=True,code='OK',at='2026-01-01T10:00:00Z',latest=now(),sameDevice=True,
                    freeMiB=100,total=1,copied=1,unchanged=0,rejected=0,empty=0,kept=1,bytes=100)
        store.write_report(self.root/ops.SIGNAL,dict(stamp=int(time.time()),task='idle',mirror=True,port=1))
        store.write_report(self.root/store.INFO,record)
        self.assertTrue(ops.maintenance_fault(self.root))
        self.assertFalse(ops.overview(self.root)['archive']['fresh'])
