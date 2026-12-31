"""Erkennung unvollständiger Proben sowie reduzierte und rollenabhängige Betriebsanzeigen."""
import io
import json
from contextlib import redirect_stdout
from datetime import datetime,timezone,timedelta
from pathlib import Path
import tempfile
import time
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

    def test_no_stale_success(self):
        record=dict(ok=True,code='OK',at='2026-01-01T10:00:00Z',latest=now(),sameDevice=True,
                    freeMiB=100,total=1,copied=1,unchanged=0,rejected=0,empty=0,kept=1,bytes=100)
        store.write_report(self.root/ops.SIGNAL,dict(stamp=int(time.time()),task='idle',mirror=True,port=1))
        store.write_report(self.root/store.INFO,record)
        self.assertTrue(ops.maintenance_fault(self.root))
        self.assertFalse(ops.overview(self.root)['archive']['fresh'])
