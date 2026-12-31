"""Vertrag zwischen dem lokalen Vorschaufenster und der lesenden Archivprüfung."""
from contextlib import closing
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest

import archiv320 as view
from app import archiv320


class ArchiveViewer(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)/'Privat'
        self.open = threading.Event()
        self.calls = []
        ctx = view.viewer(self.root, self.root/'Ziel', self.run_preview)
        self.s = ctx.__enter__()
        self.addCleanup(ctx.__exit__, None, None, None)
        thread = threading.Thread(target=self.s.serve_forever,args=(.01,))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.s.shutdown)
        self.addCleanup(self.open.set)

    def run_preview(self, root, target, *, cancel):
        self.calls.append((root, target))
        if not self.open.wait(5):
            raise TimeoutError()
        report = archiv320.preview(root)
        report['path'] = str(root)
        return report

    def request(self, data=None, path='/review', code=200, **custom):
        headers={'Origin':'http://'+self.s.addr,'X-Start':self.s.secret,'Content-Type':'application/json'}
        headers.update(custom)
        raw=json.dumps(data).encode() if data is not None else None
        with closing(http.client.HTTPConnection(view.LOCAL,self.s.server_port,timeout=4)) as c:
            c.request('POST' if data is not None else 'GET',path,raw,headers)
            response=c.getresponse()
            self.assertEqual(response.status,code)
            payload=response.read()
            self.assertNotIn(str(self.root).encode(),payload)
            self.assertNotIn(self.s.secret.encode(),payload)
            return json.loads(payload) if data is not None else payload

    def test_only_viewer_assets(self):
        for url in ('/','/archiv.css','/archiv.js','/marke.svg'):
            self.assertTrue(self.request(path=url))
        self.request(path='/review',code=404)
        self.request(path='/',Host='localhost',code=403)

    def test_only_window_protocol_accepts_state(self):
        for headers in ({'Origin':'null'},{'X-Start':''},{'Host':'localhost'},{'Cookie':'x'},{'X-Session':'x'}):
            self.request(dict(op='state'),code=403,**headers)
        self.assertTrue(self.request(dict(op='state'))['mirror'])

    def test_rejected_post_completes_response_before_close(self):
        # Bei einer frühen Ablehnung kann der POST-Inhalt noch unterwegs sein.
        # Der Client muss die vollständige Antwort auch unter Windows erhalten.
        from tests.ersatz import substitute
        from app import loopback_http

        finished = threading.Event()
        original = loopback_http._finish_rejection

        def finish(conn):
            original(conn)
            finished.set()

        with substitute(loopback_http, "_finish_rejection", finish):
            reply = self.request(dict(op='state'), code=403, Origin='null')
            self.assertEqual(reply, {"error": "Auftrag abgewiesen. Bitte neu laden."})
            self.assertTrue(finished.wait(2), "Abgewiesener Auftrag wurde sofort geschlossen")
        self.assertEqual(self.calls, [])
        self.assertTrue(self.request(dict(op='state'))['mirror'])

    def test_only_read_job_with_current_revision(self):
        for req in (dict(op='run',revision=0,target='neu'),dict(op='run',revision=False),
                    dict(op='delete',revision=0),dict(op='state',path='x')):
            self.request(req,code=400)
        self.assertEqual(self.request(dict(op='run',revision=0))['state'],'running')
        for rev in (0,1):
            self.request(dict(op='run',revision=rev),code=409)
        self.open.set()
        self.s.review.job.join(5)
        res=self.request(dict(op='state'))
        self.assertEqual(res['state'],'done')
        self.assertNotIn('path',res['report'])
        self.assertFalse(res['report']['ok'])
        self.assertFalse(self.root.exists())
        self.assertEqual(self.calls,[(self.root,self.root/'Ziel')])

    def test_cancel_no_partial_report_then_repeat(self):
        self.request(dict(op='run',revision=0))
        self.assertEqual(self.request(dict(op='stop',revision=1))['state'],'stopping')
        self.open.set()
        self.s.review.job.join(5)
        self.assertEqual(self.request(dict(op='state')),dict(state='cancelled',revision=2,report=None,mirror=True))
        self.request(dict(op='run',revision=2))
        self.s.review.job.join(5)
        self.assertEqual(self.request(dict(op='state'))['state'],'done')
        self.assertEqual(len(self.calls),2)

    def test_closed_stays_closed(self):
        self.request(dict(op='run',revision=0))
        self.request(dict(op='close',revision=1))
        self.open.set()
        self.s.review.job.join(5)
        self.assertEqual(self.s.review.state,'closed')
        self.assertIsNone(self.s.review.report)
        self.request(dict(op='state'),code=403)

    def test_incomplete_or_expired(self):
        self.s.review.executor=lambda *a,**kw:{'path':str(self.root)}
        self.request(dict(op='run',revision=0))
        self.s.review.job.join(5)
        self.assertEqual(self.request(dict(op='state'))['state'],'failed')
        self.s.review.deadline=0
        self.request(dict(op='state'),code=403)
