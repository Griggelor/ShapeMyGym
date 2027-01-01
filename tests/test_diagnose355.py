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

    def test_slow_disk_keeps_all_five_references(self):
        from concurrent.futures import ThreadPoolExecutor
        from contextlib import contextmanager
        from threading import Barrier
        from time import sleep
        with TemporaryDirectory() as name:
            path=Path(name)/"probe.sqlite3"
            self.assertTrue(diag.report(path)["available"])
            gate=Barrier(5,timeout=10)
            original=diag._open

            @contextmanager
            def delayed(target):
                with original(target) as db:
                    sleep(.13)
                    yield db

            def call(_):
                gate.wait()
                with diag.trace(path,"remote.board") as t:
                    t.record("api","start","BEGIN",level="INFO")
                return t.ref

            with substitute(diag,"_open",delayed), ThreadPoolExecutor(5) as pool:
                refs=list(pool.map(call,range(5)))
            self.assertEqual(len(set(refs)),5)
            for ref in refs:
                events=diag.report(path,ref)["events"]
                self.assertEqual([e["code"] for e in events],["BEGIN"])
            self.assertNotIn(diag.store_path(path).absolute(),diag._WAITING)

    def test_sqlite_lock_does_not_block_second_file_or_leak_slot(self):
        import sqlite3
        from contextlib import closing
        with TemporaryDirectory() as name:
            a,b=Path(name)/"a.db",Path(name)/"b.db"
            self.assertTrue(diag.report(a)["available"])
            with closing(sqlite3.connect(diag.store_path(a))) as holder:
                holder.execute("BEGIN EXCLUSIVE")
                with diag.trace(a,"remote.board") as request:
                    request.record("api","start","BEGIN",level="INFO")
                self.assertFalse(request.available)
                self.assertNotIn(diag.store_path(a).absolute(),diag._WAITING)
                with diag.trace(b,"remote.board") as other:
                    other.record("api","start","BEGIN",level="INFO")
                self.assertEqual([e["code"] for e in diag.report(b,other.ref)["events"]],["BEGIN"])
                self.assertFalse(diag.report(a)["available"])
            self.assertTrue(diag.report(a)["available"])
            self.assertEqual(diag.report(a,request.ref)["events"],[])
            self.assertNotIn(diag.store_path(a).absolute(),diag._WAITING)

    def test_separate_files_and_timeout_release_the_queue(self):
        with TemporaryDirectory() as name:
            a,b=Path(name)/"a.db",Path(name)/"b.db"
            with diag._turn(diag.store_path(a)):
                self.assertTrue(diag.report(b)["available"])
                self.assertFalse(diag.report(a)["available"])
            self.assertTrue(diag.report(a)["available"])
            self.assertNotIn(diag.store_path(a).absolute(),diag._WAITING)
