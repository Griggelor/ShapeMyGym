"""Schreibvorgänge für die Diagnose zählen. Alle fachlichen Anfragen bleiben unverändert."""
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from app import diagnostics as diag
from app.daemon315 import serve
from scripts.dauerprobe329 import Probe
from tests.ersatz import substitute


class Diagnose(unittest.TestCase):
    def test_six_http_calls_keep_all_events_and_immediate_changes(self):
        with TemporaryDirectory() as name, serve(Path(name)/"Dienst") as server:
            worker=Thread(target=server.serve_forever)
            worker.start()
            try:
                probe=Probe(dict(port=server.server_port,start=server.secret),False)
                probe.setup()
                batches=[]
                write=diag._write_records

                def record(path,rows):
                    if rows[0]["op"] in ("remote.report","server.status","remote.board"):
                        batches.append((rows[0]["ref"],tuple(r["code"] for r in rows)))
                    return write(path,rows)

                with substitute(diag,"_write_records",record):
                    self.assertEqual(probe.sample(0),[])
                    self.assertEqual(Counter(codes for _,codes in batches),
                                     Counter({("BEGIN",):6,("COMMIT","OK"):6}))
                    refs={ref for ref,_ in batches}
                    self.assertEqual(len(refs),6)
                    for ref in refs:
                        events=diag.report(server.service.path,ref)["events"]
                        self.assertEqual([r["code"] for r in events],["OK","COMMIT","BEGIN"])
                    batches.clear()
                    result=probe.request("remote.report",kind="reader",request_id="diagnose-355-neu")
                    self.assertFalse(result["repeat"])
                    self.assertEqual([codes for _,codes in batches],[("BEGIN",),("COMMIT",),("OK",)])
            finally:
                server.shutdown()
                worker.join()

    def test_interrupt_and_nested_trace_do_not_lose_completion(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"studio.sqlite3"
            with self.assertRaises(InterruptedError):
                with diag.trace(path,"remote.board") as parent:
                    parent.record("database","commit","COMMIT",level="INFO",read_only_commit=True)
                    with diag.trace(path,"finance.pay") as child:
                        child.record("database","commit","COMMIT",level="INFO",read_only_commit=True)
                        self.assertEqual(diag.report(path,child.ref)["events"][0]["code"],"COMMIT")
                    self.assertIs(diag.current(),parent)
                    raise InterruptedError
            self.assertEqual([r["code"] for r in diag.report(path,parent.ref)["events"]],["COMMIT"])

    def test_slow_reply_and_diagnostics_unavailable(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"studio.sqlite3"
            with diag.trace(path,"server.status") as trace:
                trace.record("database","commit","COMMIT",level="INFO",read_only_commit=True)
                trace.record("server","finish","SLOW")
                trace.record("server","finish","OK",level="INFO")
                self.assertEqual([r["code"] for r in diag.report(path,trace.ref)["events"]],["OK","SLOW","COMMIT"])
            with diag.trace(path,"server.status") as trace:
                trace.record("database","commit","COMMIT",level="INFO",read_only_commit=True)
                with substitute(diag,"_write_records",lambda *a:False):
                    trace.record("api","reply","UNEXPECTED",level="ERROR")
                self.assertFalse(trace.available)
