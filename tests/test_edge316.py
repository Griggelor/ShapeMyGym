"""Echte lokale HTTP-Wege, Testverträge und Testzahlungen in Wegwerfprofilen."""
from contextlib import contextmanager, ExitStack
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
import secrets
import tempfile
import threading
import time
import unittest

from app import edge316 as edge, remote315, studio
from app.common import AppError, SITES, sim_time, strict_json, today
from app.daemon315 import serve
from app.edge316_client import Reader, serve_reader
from app.server import Handler


@contextmanager
def running(server):
    worker = threading.Thread(target=server.serve_forever,args=(.025,),daemon=True)
    worker.start()
    try:
        yield server
    finally:
        server.shutdown()
        worker.join()


def buy(service, session, site, ident):
    with service.engine.transaction() as db:
        member = studio.create_member(db,site,dict(name="Lesertest "+site, birth="1991-04-04",
                                                  email="probe"+str(ident)+"@example.invalid"))
        ctx = dict(user="admin",role="admin",member_id=None,site=site)
        order = studio.open_contract(db,ctx,dict(member_id=member,tariff_id=4+10*SITES.index(site),
                                                   confirm="yes",request_id="edge_order_"+str(ident)))
    paid = service.request(session,"finance.pay",dict(_site=site,invoice_id=order["invoice_id"],
                           method="card",amount=8990,request_id="edge_pay_"+str(ident)))
    result = service.request(session,"finance.probe",dict(_site=site,attempt_id=paid["attempt_id"],result="paid"))
    if result["status"]!="paid":
        raise RuntimeError("Lokale Testzahlung fehlt")
    return order["id"]


class EdgeTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.server = stack.enter_context(running(stack.enter_context(serve(self.root,edge=True))))
        self.service = self.server.service
        self.hub = self.service.edge
        self.reader = Reader(self.root,SITES[0])
        self.reader.pulse()
        self.assertTrue(self.reader.status()["online"])
        self.admin = self.service.request("","setup",dict(password=secrets.token_urlsafe(24)))["session"]

    def ticket(self, ident=1, site=SITES[0]):
        cid = buy(self.service,self.admin,site,ident)
        return self.service.request(self.admin,"access.issue",dict(_site=site,contract_id=cid))["token"]

    def calls(self, site=SITES[0]):
        with self.service.engine.transaction() as db:
            return remote315._live(db,site)

    def test_isolation_consumption_and_duplicate(self):
        code = self.ticket()
        other = Reader(self.root,SITES[1])
        other.pulse()
        self.assertEqual(other.scan(code)["result"],"denied")
        self.assertEqual(self.reader.scan(code)["result"],"opened")
        self.assertEqual(self.reader.scan(code)["result"],"denied")
        self.assertEqual(self.reader.status()["openings"],1)
        self.assertFalse(self.reader.status()["active"])
        with self.service.engine.transaction() as db:
            self.assertEqual(db.execute("SELECT visits FROM contracts").fetchone()[0],9)
            self.assertEqual(self.hub.status(db,SITES[0])["pending"],0)
            self.assertNotIn(code.encode(),db.serialize() if hasattr(db,"serialize") else b"")
            self.assertNotIn(self.hub.keys[SITES[0]].hex(),str(list(db.iterdump())))

    def test_time_window_and_expiry(self):
        team2 = SITES[1]
        other = Reader(self.root,team2)
        other.pulse()
        code = self.ticket(2,team2)
        packet = self.message(team2,"scan",dict(token=code))
        with sim_time(today()+"T22:00"):
            reply = self.hub.exchange(packet,edge.signed(self.hub.keys[team2],b"request",packet))
        self.assertEqual(reply["message"]["result"]["decision"],"denied")
        with self.service.engine.transaction() as db:
            self.assertEqual(db.execute("SELECT reason FROM access_events").fetchone()[0],"Außerhalb des Tarifzeitfensters")
        code = self.ticket(3)
        with self.service.engine.transaction() as db:
            db.execute("UPDATE access_tickets SET expires=?", (time.time()-1,))
        self.assertEqual(self.reader.scan(code)["result"],"denied")
        self.assertEqual(self.reader.status()["openings"],0)

    def test_unconfirmed_contact_blocks_until_human_resolution(self):
        report = self.reader.scan(self.ticket(),"stuck")
        self.assertEqual(report["result"],"stuck")
        self.assertEqual(self.reader.status()["openings"],0)
        code = self.ticket(2)
        self.assertEqual(self.reader.scan(code)["result"],"blocked")
        self.service.engine._remote()
        cases = self.calls()
        self.assertEqual([x["kind"] for x in cases],["contact"])
        self.assertEqual(self.calls(SITES[1]),[])
        ack = self.service.request(self.admin,"remote.ack",dict(_site=SITES[0],id=cases[0]["id"],
            revision=cases[0]["revision"],request_id="edge-ack-31601"))["case"]
        end = dict(_site=SITES[0],id=ack["id"],revision=ack["revision"],
                   request_id="edge-close-31601",outcome="checked")
        with self.assertRaises(AppError):
            self.service.request(self.admin,"remote.close",end.copy())
        self.service.request(self.admin,"access.resolve",dict(_site=SITES[0],id=report["event"],resolution="failed"))
        self.service.engine._remote()
        done = self.service.request(self.admin,"remote.close",end.copy())
        self.assertEqual(done["case"]["state"],"closed")
        with self.service.engine.transaction() as db:
            self.assertEqual(db.execute("SELECT visits FROM contracts WHERE id=1").fetchone()[0],10)
            self.assertFalse(self.hub.status(db,SITES[0])["alarm"])
        self.assertEqual(self.reader.scan(code)["result"],"opened")

    def test_lost_reply_and_delayed_ack_never_open(self):
        code = self.ticket()
        report = self.reader.scan(code,"lost")
        self.assertEqual(report["result"],"unclear")
        with self.service.engine.transaction() as db:
            db.execute("UPDATE access_events SET instant=instant-20")
        self.service.engine._remote()
        self.service.engine._remote()
        self.assertEqual([x["kind"] for x in self.calls()],["contact"])
        self.reader.pulse()
        self.assertEqual(self.reader.status()["openings"],0)
        self.assertEqual(self.reader.scan(code)["result"],"blocked")
        self.assertEqual(self.reader.status()["openings"],0)

    def test_stale_deadline_and_concurrent_drop(self):
        code = self.ticket()
        exchange = self.reader._exchange
        def delayed(op,data):
            rid, reply = exchange(op,data)
            if op=="scan":
                reply["until"] = int(time.time()*1000)-1
            return rid, reply
        self.reader._exchange = delayed
        self.assertEqual(self.reader.scan(code,submitted=time.time()-4)["result"],"offline")
        with self.reader.gate:
            self.assertEqual(self.reader.scan(code)["result"],"busy")
        self.assertEqual(self.reader.scan(code)["result"],"unclear")
        self.assertEqual(self.reader.status()["openings"],0)

    def test_heartbeat_one_incident_until_recovered(self):
        site = SITES[0]
        with self.hub.lock:
            self.hub.seen[site] = (time.monotonic()-edge.STALE-1,edge.now())
        self.service.engine._remote()
        self.service.engine._remote()
        self.assertEqual([x["kind"] for x in self.calls()],["reader"])
        self.assertEqual(self.calls(SITES[1]),[])
        self.reader.pulse()
        state = self.service.request(self.admin,"server.status",dict(_site=site))["edge"]
        self.assertTrue(state["online"])
        self.assertFalse(state["alarm"])
        self.assertEqual(len(self.calls()),1)

    def message(self,site,op,data):
        return dict(site=site,op=op,data=data,id=secrets.token_hex(16),at=int(time.time()*1000))

    def test_bound_and_single_use_requests(self):
        site, other = SITES
        msg = self.message(site,"pulse",{})
        mac = edge.signed(self.hub.keys[site],b"request",msg)
        with self.assertRaises(AppError):
            self.hub.exchange(dict(msg,site=other),mac)
        self.hub.exchange(msg,mac)
        with self.assertRaises(AppError):
            self.hub.exchange(msg,mac)
        for packet in (dict(msg,at=msg["at"]-5000), self.message(site,"access.issue",{}),
                       self.message(site,"scan",{"clock":"12:30","token":"SMG-"+"A"*26})):
            with self.assertRaises(AppError):
                self.hub.exchange(packet,edge.signed(self.hub.keys[site],b"request",packet))

    def test_browser_isolation_and_offline(self):
        with serve_reader(self.root,SITES[0]) as reader, running(reader):
            def call(key, origin):
                conn = HTTPConnection("127.0.0.1",reader.server_port,timeout=3)
                try:
                    conn.request("POST","/state",b"{}",{"Content-Type":"application/json","Origin":origin,"X-Start":key})
                    out = conn.getresponse()
                    return out.status,strict_json(out.read())
                finally:
                    conn.close()
            origin = "http://"+reader.addr
            self.assertEqual(call("wrong",origin)[0],403)
            self.assertEqual(call(reader.secret,"http://example.invalid")[0],403)
            code, state = call(reader.secret,origin)
            self.assertEqual(code,200)
            self.assertEqual(state["site"],SITES[0])
            self.assertNotIn("key",state)
        self.reader.config.unlink()
        self.reader.pulse()
        self.assertEqual(self.reader.scan(self.ticket())["result"],"offline")
        self.assertEqual(self.reader.status()["openings"],0)

    def test_reused_local_port_receives_no_qr(self):
        requests = []
        class WrongService(Handler):
            protocol_version = "HTTP/1.1"

            def do_POST(self):
                requests.append(self.rfile.read(int(self.headers["Content-Length"])))
                self.output(200,dict(mac="0"*64))

        code = self.ticket()
        with ThreadingHTTPServer(("127.0.0.1",0),WrongService) as other, running(other):
            config = edge.private_info(self.reader.config,SITES[0])
            with edge.publish(self.reader.config,dict(config,port=other.server_port)):
                self.assertEqual(self.reader.scan(code)["result"],"unclear")
        self.assertEqual(len(requests),1)
        self.assertNotIn(code.encode(),requests[0])
        self.assertNotIn(config["key"].encode(),requests[0])
        self.assertEqual(self.reader.status()["openings"],0)


class DeferredEdgeTests(unittest.TestCase):
    def setUp(self):
        from app import db
        from types import SimpleNamespace
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)/"manager.sqlite3"
        db.setup(self.path, demo=False, profile="server-local")
        self.site = SITES[0]
        self.service = SimpleNamespace(engine=SimpleNamespace(alarm=SimpleNamespace(enabled=True)))
        self.reopen()
        self.db.execute("INSERT INTO users(login,role,site,demo) VALUES('admin','admin','*',0)")
        self.db.execute("INSERT INTO meta VALUES(?, '1')", (edge._prefix(self.site)+"armed",))

    def reopen(self):
        from app import db
        if hasattr(self,"db"):
            self.db.commit()
            self.db.close()
        self.db = db.connect(self.path)
        self.db.execute("BEGIN IMMEDIATE")
        self.addCleanup(self.db.close)
        self.hub = edge.EdgeHub(self.path.parent,self.service,0,enabled=True)

    def occupy(self, n):
        team = remote315._team(self.db,self.site)
        for _ in range(n):
            case = remote315._report(self.db,dict(site=self.site,user="admin"),team,dict(kind="help"),int(time.time()))
            remote315._put(self.db,self.site,"live."+case["id"],case)

    def free(self):
        cid = next(c["id"] for c in remote315._live(self.db,self.site) if c["kind"]=="help")
        self.db.execute("DELETE FROM meta WHERE key=?", (edge.store.prefix(edge.store.REMOTE,self.site)+"live."+cid,))

    def disconnect(self):
        self.hub.seen[self.site] = (time.monotonic()-15,edge.now())
        self.hub.tick(self.db)
        self.hub.tick(self.db)
        self.assertTrue(self.hub.status(self.db,self.site)["alarm"])
        self.assertEqual(len(remote315._live(self.db,self.site)),64)
        self.assertEqual(remote315._live(self.db,SITES[1]),[])
        self.assertEqual(remote315.deferred(self.db,SITES[1]),dict(active=0,review=0))

    def pulse(self):
        self.hub.seen[self.site] = (time.monotonic(),edge.now())
        self.hub._alarm(self.db,self.site,"reader",False)
        self.hub.tick(self.db)
        self.assertFalse(self.hub.status(self.db,self.site)["alarm"])

    def readers(self):
        self.hub.tick(self.db)
        cases = remote315._live(self.db,self.site)
        self.assertLessEqual(len(cases),64)
        return [c for c in cases if c["kind"]=="reader"]

    def test_63_places_and_restart(self):
        self.occupy(63)
        self.disconnect()
        before, = self.readers()
        self.reopen()
        self.hub.tick(self.db)
        self.assertTrue(self.hub.status(self.db,self.site)["alarm"])
        self.disconnect()
        self.pulse()
        after, = self.readers()
        self.assertEqual(before["id"],after["id"])
        self.assertIn("end",after["interruption"])

    def test_64_free_before_recovery(self):
        self.occupy(64)
        self.disconnect()
        self.assertEqual(remote315.deferred(self.db,self.site),dict(active=1,review=0))
        self.reopen()
        self.free()
        self.disconnect()
        case, = self.readers()
        self.assertFalse(case["retrospective"])
        self.assertNotIn("end",case["interruption"])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM meta WHERE key GLOB 'alarm.1.active.*'").fetchone()[0],1)
        self.pulse()
        self.assertIn("end",self.readers()[0]["interruption"])

    def test_64_two_completed_outages_review_without_delivery(self):
        self.occupy(64)
        for _ in range(2):
            self.disconnect()
            self.pulse()
        self.reopen()
        self.assertEqual(self.hub.status(self.db,self.site)["deferred"],dict(active=0,review=2))
        self.assertFalse(self.readers())
        for n in (1,2):
            self.free()
            self.assertEqual(len(self.readers()),n)
        remote315.tick(self.db,now_ts=int(time.time())+600)
        for case in self.readers():
            self.assertTrue(case["retrospective"])
            self.assertLessEqual(case["interruption"]["start"],case["interruption"]["end"])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM meta WHERE key GLOB 'alarm.1.*'").fetchone()[0],0)
        self.assertEqual(remote315.deferred(self.db,self.site),dict(active=0,review=0))


if __name__=="__main__":
    unittest.main()
