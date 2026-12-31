"""Prüfung der eigenständigen Beobachtung einer bereits laufenden Kontrollstelle."""
from contextlib import redirect_stdout
import io
from pathlib import Path
import tempfile
import threading
import time
import unittest

from scripts import netzprobe318 as check
from app.common import AppError


class Monitoring(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.data=dict(status='ready',current=None,up=2,checked=int(time.time()),history=[])
        self.addCleanup(setattr,check,'address',check.address)
        self.addCleanup(setattr,check.monitor317,'board',check.monitor317.board)
        check.address=lambda *a,**kw: {'start':'Verbund A'}
        check.monitor317.board=lambda _:self.data

    def test_require_two_fresh_successes(self):
        self.assertEqual(check.stamp(self.root),('Verbund A',()))
        for changes in (dict(status='unready'),dict(up=1),dict(current={'id':'A'}),
                        dict(checked=int(time.time())-9),dict(checked=int(time.time())+15)):
            previous=self.data
            self.data=dict(previous,**changes)
            with self.assertRaises(AppError):check.stamp(self.root)
            self.data=previous

    def test_changed_observation(self):
        first=check.stamp(self.root)
        self.data['history']=[{'id':'X'}]
        self.assertNotEqual(first,check.stamp(self.root))
        self.data['history']=[]
        check.address=lambda *a,**kw:{'start':'Verbund B'}
        self.assertNotEqual(first,check.stamp(self.root))

    def test_no_device_no_success(self):
        with redirect_stdout(io.StringIO()):
            log=check.Log(self.root/'reports',10,version=check.VERSION)
            result=check.observe(self.root/'kein_Geraet',log,threading.Event())
        self.assertFalse(result['passed'])
        self.assertFalse(result['continuous72h'])
        self.assertNotIn(str(self.root),log.path.read_text())

    def test_report_versions_not_interchangeable(self):
        with redirect_stdout(io.StringIO()):
            log=check.Log(self.root/'reports',5)
            log.put('stopped',0)
            log.file.close()
        with self.assertRaises(AppError):check.summary(log.path,version=check.VERSION)
        self.assertFalse(check.summary(log.path)['passed'])

    def test_incident_ends_test(self):
        self.addCleanup(setattr,check.geraet318,'current',check.geraet318.current)
        check.geraet318.current=lambda *args:({'fingerprint':'test'},None)
        history=iter(([],[{'id':'Vertraulicher Eintrag'}]))
        check.monitor317.board=lambda _:dict(self.data,history=next(history))
        with redirect_stdout(io.StringIO()):
            log=check.Log(self.root/'reports',259200,version=check.VERSION)
            result=check.observe(self.root,log,threading.Event())
        self.assertFalse(result['passed'])
        self.assertFalse(result['continuous72h'])
        self.assertNotIn('Vertraulicher Eintrag',log.path.read_text())
