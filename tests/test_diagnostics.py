"""Through the real loopback handler, never the default database."""
import http.client
import json
import sqlite3
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

from app import access, diagnostics as diag, scheduler
from app.server import build

PRIVATE = "TESTWERT_X7Y9_niemals_ausgeben"


class Diagnostics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.path = Path(tmp.name)/"probe.db"
        cls.srv = build(cls.path)
        cls.addClassCleanup(cls.srv.server_close)
        worker = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        worker.start()
        cls.addClassCleanup(worker.join)
        cls.addClassCleanup(cls.srv.shutdown)

    def setUp(self):
        self.session = ""
        self.session = self.post("login",login="admin")[1]["session"]

    def send(self, body, mime="application/json"):
        with closing(http.client.HTTPConnection(self.srv.addr, timeout=6)) as c:
            c.request("POST","/api",body,{"Origin":"http://"+self.srv.addr,"X-Start":self.srv.secret,
                                         "Content-Type":mime,"X-Session":self.session})
            response = c.getresponse()
            data = json.loads(response.read())
            if response.status >= 400:
                self.assertEqual(response.getheader("X-Support-ID"), data["ref"])
                self.assertNotIn(PRIVATE,json.dumps(data))
            return response.status,data

    def post(self,operation,**fields):
        return self.send(json.dumps(dict(op=operation,_site="Nord",**fields)).encode())

    def events(self, result):
        status, data = self.post("diagnostics",ref=result["ref"],export=True)
        self.assertEqual(status,200)
        self.assertTrue(data["available"])
        self.assertTrue(data["events"])
        self.assertTrue(all(x["ref"]==result["ref"] for x in data["events"]))
        self.assertNotIn(PRIVATE,json.dumps(data))
        return data["events"]

    def test_bad_json_and_unsupported_media(self):
        for raw, code in ((b'{"op":', "JSON_SYNTAX"),(b'{"op":"info","op":"login"}',"JSON_DUPLICATE"),
                          (b'{"op":"info","foo":NaN}',"JSON_NUMBER"),(b'{"op":"info","foo":1e900}',"JSON_NUMBER"),
                          (b'{"foo":"\\ud800"}',"TEXT_ENCODING"), (b'\xff',"TEXT_ENCODING"),(b'[]',"JSON_OBJECT")):
            with self.subTest(code=code):
                status,result = self.send(raw)
                self.assertEqual((status,result["code"]),(400,code))
                self.assertEqual(self.events(result)[0]["step"],"decode")
        self.assertEqual(self.send(b'{}',"text/plain")[0],415)
        self.assertEqual(self.send(b'')[0],413)

    def test_line_field_and_rollback(self):
        raw = "Name;E-Mail;Geburtstag;Vertreter\nTest;"+PRIVATE+";;\n"
        status,result = self.post("studio.import",csv=raw)
        self.assertEqual((status,result["field"],result["line"]),(400,"email",2))
        events=self.events(result)
        self.assertEqual([x["code"] for x in events],["MEMBER_EMAIL","ROLLBACK","BEGIN"])
        self.assertEqual(events[0]["line"],2)
        self.assertTrue(any(x.startswith("app.studio:") for x in events[0]["frames"]))

    def test_report_and_reader_hint(self):
        raw = ";".join(access.COLUMNS)+"\nNord;epassi;2026-03;2;1;1;"+PRIVATE+";500;500"
        _,result=self.post("access.preview",csv=raw)
        self.assertEqual((result["field"],result["line"],result["code"]),("satz_cent",2,"REPORT_NUMBER"))
        self.assertIn("Cent",result["error"])
        _,result=self.post("access.kapri",raw=access.kapri_payload("Nord",PRIVATE))
        self.assertEqual(result["code"],"KAPRI_QR")
        self.assertEqual(self.events(result)[0]["field"],"raw")
        _,result=self.post("access.kapri",raw='{"msgArg":{}, "msgArg":{}}')
        self.assertEqual(result["code"],"JSON_DUPLICATE")

    def test_protected_diagnostics_and_bad_ref(self):
        admin=self.session
        for role in ("service","mitglied","finanzen","technik"):
            self.session=self.post("login",login=role)[1]["session"]
            status,result=self.post("diagnostics",export=True)
            self.assertEqual(status,403)
            self.assertNotIn("events",result)
        self.session=""
        self.assertEqual(self.post("diagnostics")[0],401)
        self.session=admin
        self.assertEqual(self.post("diagnostics",ref=PRIVATE)[0],400)

    def test_numeric_amount_and_invalid_fee(self):
        inv=next(i for i in self.post("state")[1]["finance"]["invoices"] if i["open"] and i["contract_id"]==7)
        for args,code in ((dict(amount=PRIVATE),"PAYMENT_AMOUNT"),(dict(amount=1,fee=15),"PAYMENT_FEE")):
            status,result=self.post("finance.pay",method="card",invoice_id=inv["id"],**args)
            self.assertEqual((status,result["code"]),(400,code))
            self.assertIn("ROLLBACK",[x["code"] for x in self.events(result)])
        check=next(i for i in self.post("state")[1]["finance"]["invoices"] if i["id"]==inv["id"])
        self.assertEqual((inv["open"],False),(check["open"],check["pending"]))

    def test_ticket_and_decision_have_separate_ids(self):
        issued=self.post("access.issue",contract_id=1)[1]
        status,result=self.post("access.scan",token=issued["token"],scenario="offline")
        self.assertEqual((status,result["decision"]),(200,"denied"))
        events=self.events(result)
        self.assertEqual([r["code"] for r in events],["HANDLED","COMMIT","READER_OFFLINE","BEGIN"])
        self.assertNotIn(issued["token"].encode(),diag.store_path(self.path).read_bytes())

    def test_browser_restricted_enums_and_unknown_action(self):
        _,data=self.post("client.report",code="UI_SCRIPT",field=PRIVATE,message=PRIVATE,url=PRIVATE)
        self.assertNotIn("field",self.events(data)[0])
        _,data=self.post("client.report",code="UI_SCRIPT",script="main.js",line=99)
        self.assertEqual(self.events(data)[0]["script"],"main.js")
        _,data=self.post("client.report",code="UI_SCRIPT",script=PRIVATE,line=99)
        self.assertNotIn("line",self.events(data)[0])
        self.assertEqual(self.post("client.report",code=PRIVATE)[0],400)
        _,result=self.post(PRIVATE)
        self.assertEqual(self.events(result)[0]["op"],"unknown")

    def test_no_exception_or_key_values_in_trace(self):
        old=self.srv.service.request
        try:
            for exc,status in ((RuntimeError(PRIVATE),500),(ValueError(PRIVATE),400),
                               (PermissionError(PRIVATE),503),(sqlite3.OperationalError(PRIVATE),503)):
                def fail(*args):
                    raise exc
                self.srv.service.request=fail
                code,result=self.post("info")
                self.assertEqual(code,status)
                self.assertNotIn(PRIVATE,result["error"])
                self.assertNotIn("Traceback",result["error"])
        finally:
            self.srv.service.request=old
        raw=diag.store_path(self.path).read_bytes()
        for value in (PRIVATE,self.srv.secret,self.session):
            self.assertNotIn(value.encode(),raw)

    def test_parallel_requests_do_not_mix(self):
        def run(n):
            op="studio.course" if n%2 else "access.scan"
            _,res=self.post(op,starts=PRIVATE,token=PRIVATE)
            return op,res
        with ThreadPoolExecutor(max_workers=5) as pool:
            result=list(pool.map(run,range(12)))
        self.assertEqual(len({r["ref"] for _,r in result}),len(result))
        for op,r in result:
            self.assertEqual({x["op"] for x in self.events(r)},{op})

    def test_parallel_imports_keep_individual_line_numbers(self):
        # Auch eine Vertauschung innerhalb derselben Operation muss auffallen.
        gate=threading.Barrier(5,timeout=10)
        def run(n):
            raw="Name;E-Mail;Geburtstag;Vertreter\n"+"Probe;probe@example.invalid;;\n"*n+"Test;"+PRIVATE+";;\n"
            if n<5:
                gate.wait()
            site="Nord" if n%2==0 else "Sued"
            return self.send(json.dumps(dict(op="studio.import",_site=site,csv=raw)).encode())
        with ThreadPoolExecutor(max_workers=5) as pool:
            result=list(pool.map(run,range(12)))
        self.assertEqual(len({r["ref"] for _,r in result}),12)
        for line,(status,row) in enumerate(result,2):
            with self.subTest(line=line):
                self.assertEqual((status,row["code"],row["line"]),(400,"MEMBER_EMAIL",line))
                events=self.events(row)
                self.assertEqual([r["code"] for r in events],["MEMBER_EMAIL","ROLLBACK","BEGIN"])
                self.assertEqual(events[0]["line"],line)
                self.assertEqual({r["op"] for r in events},{"studio.import"})

    def test_login_hint_and_no_password_in_diagnosis(self):
        status,r=self.post("login",login=PRIVATE,password=PRIVATE)
        self.assertEqual((status,r["code"]),(400,"INVALID_LOGIN"))
        self.events(r)
        self.assertNotIn(PRIVATE.encode(),diag.store_path(self.path).read_bytes())


class Retention(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"trial.sqlite3"

    def test_limits_age_and_export_filter(self):
        orig=diag.LIMIT
        try:
            diag.LIMIT=4
            for i in range(7):
                with diag.trace(self.path,"info") as t:
                    t.record("api","finish","OK",level="INFO")
            self.assertEqual(len(diag.report(self.path)["events"]),4)
            self.assertEqual(diag.report(self.path,only_issues=True)["events"],[])
            with closing(sqlite3.connect(diag.store_path(self.path))) as db,db:
                row=db.execute("SELECT record FROM events ORDER BY seq DESC").fetchone()[0]
                record=dict(json.loads(row),stack=PRIVATE,field=PRIVATE,frames=[PRIVATE],component=PRIVATE)
                db.execute("UPDATE events SET ts=?",(int(time.time())-9*86400,))
                db.execute("INSERT INTO events(ts,ref,record) VALUES(?,?,?)",(int(time.time()),t.ref,json.dumps(record)))
            report=diag.report(self.path)
            self.assertEqual(len(report["events"]),1)
            self.assertNotIn(PRIVATE,json.dumps(report))
        finally:
            diag.LIMIT=orig

    def test_lookahead_only_counts_matching_safe_events(self):
        from app import lab,lab_store
        from types import SimpleNamespace
        with diag.trace(self.path,"info") as trace:
            trace.record("api","finish","OK",level="WARN")
        row=diag.report(self.path)["events"][0]
        self.assertEqual(row["level"],"WARN")
        def fill(path,n):
            with diag._open(path) as db:
                db.execute("DELETE FROM events")
                data=[row]*n+[dict(row,level="INFO"),dict(row,ref="SMG-000000000001")]
                db.executemany("INSERT INTO events(ts,ref,record) VALUES(?,?,?)",
                    [(int(time.time()),r["ref"],json.dumps(dict(r,stack=PRIVATE))) for r in data])
                db.execute("INSERT INTO events(ts,ref,record) VALUES(?,?,?)",(int(time.time()),row["ref"],"invalid"))
        for limit in (60,500):
            for n in (limit-1,limit,limit+1):
                fill(self.path,n)
                report=diag.report(self.path,row["ref"],only_issues=True,limit=limit)
                self.assertEqual(report["truncated"],n>limit)
                self.assertEqual(len(report["events"]),min(n,limit))
                self.assertEqual(report["skipped"],1)
                self.assertNotIn(PRIVATE,json.dumps(report))
            other=lab_store.components(self.path)[1]
            for left,right,cut in ((limit-1,1,False),(limit-1,2,True),(limit+1,0,True)):
                fill(self.path,left)
                fill(other,right)
                report=lab.Gateway.diagnostics(SimpleNamespace(path=self.path),
                            dict(ref=row["ref"],issues=True,export=limit==500))
                self.assertEqual((len(report["events"]),report["truncated"],report["skipped"]),(limit,cut,2))

    def test_diagnostics_cannot_prevent_commit(self):
        diag.store_path(self.path).parent.write_text("blocked",encoding="utf-8")
        with build(self.path) as srv:
            with diag.trace(self.path,"studio.member") as t:
                diag.event("api","start","BEGIN")
                token=srv.service.request("","login",{"login":"admin"})["session"]
                result=srv.service.request(token,"studio.member",dict(name="Test",email="test@example.invalid",_site="Nord"))
                self.assertIn("id",result)
                self.assertFalse(t.available)
                self.assertFalse(diag.report(self.path)["available"])

    def test_background_exception_is_visible_and_retry_succeeds(self):
        with build(self.path),closing(sqlite3.connect(self.path)) as db:
            db.execute("UPDATE fin_rules SET automatic=1 WHERE site='Nord'")
            db.execute("CREATE TRIGGER broken BEFORE INSERT ON audit BEGIN SELECT RAISE(ABORT, '"+PRIVATE+"'); END")
            db.commit()
            with self.assertLogs("app.scheduler",level="ERROR") as capture:
                scheduler._check(self.path,threading.Event())
            row=diag.report(self.path)["events"][0]
            self.assertIn(row["ref"],capture.output[0])
            self.assertEqual((row["component"],row["level"]),("scheduler","ERROR"))
            self.assertNotIn(PRIVATE.encode(),diag.store_path(self.path).read_bytes())
            db.execute("DROP TRIGGER broken")
            db.commit()
            scheduler._check(self.path,threading.Event())
            self.assertEqual(diag.report(self.path)["events"][0]["code"],"COMMIT")
