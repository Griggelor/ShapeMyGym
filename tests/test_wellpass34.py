"""EGYM über Loopback, vor HTTPS-Versand abgefangen und im direkten Partnerprofil."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
import json
import tempfile
import unittest

from app import partner_profile as profile, providers, providers_wire as wire, wellpass_api as api
from app.common import AppError, TZ, sim_time
from app.db import connect
from app.partner_manager import PartnerService
from tests.test_partner_https import replace, FakeReply, LOCAL, WELLPASS
from tests.test_wellpass_api import reply, ACCOUNT_ID

TAG = {"rfid":"0x00aB12", "tagFormat":"MIFARE"}
SECOND = {"rfid":"0x4321", "tagFormat":"LEGIC"}


class Protocol(unittest.TestCase):
    def test_wire_equivalence(self):
        requests, captured = [], []
        def exercise(client, account):
            self.assertEqual(client.lookup(wire.registration("Nord", 6)), account)
            self.assertEqual(client.rfids(account), [])
            client.add_rfid(account, TAG)
            client.replace_rfids(account, [SECOND])
            self.assertEqual(client.expiring("2026-03-01", "2026-03-10"), [])
        with closing(providers.Backend()) as backend:
            account = backend.wellpass_client("Nord").register(wire.registration("Nord", 6))
            def capture(method, path, headers, body):
                self.assertEqual(list(headers), ["x-api-key"])
                result = backend._http(method, path, headers, body)
                requests.append(((method, path, body), result))
                return result
            exercise(api.Client(capture,wire.credential(backend._key,"Nord","wellpass")),account)
        class Stub:
            def __init__(self,*args,**kwargs):pass
            def request(self, method, path, body, headers):
                captured.append((method, path, json.loads(body) if body else None, headers["x-api-key"]))
            def getresponse(self):
                code, payload, _ = requests[len(captured)-1][1]
                return FakeReply(code, json.dumps(payload).encode() if payload is not None else b"")
            def close(self):pass
        with replace(profile.http.client, "HTTPSConnection", Stub):
            exercise(api.Client(profile.HTTPS("wellpass", WELLPASS), WELLPASS), account)
        root = "/api/v2/accounts/"
        cards = root + account + "/rfids"
        self.assertEqual([x[0] for x in requests], [
            ("GET", root+"membership/WP-6", None),
            ("GET", cards, None),
            ("POST", cards, TAG),
            ("PUT", cards, {"rfids":[SECOND]}),
            ("GET", root+"corporate-fitness?endDateFrom=2026-03-01&endDateTo=2026-03-10", None)])
        self.assertEqual(captured, [(*request, WELLPASS) for request, _ in requests])

    def test_atomic_card_replacement_and_conflict(self):
        with closing(providers.Backend()) as backend:
            client = backend.wellpass_client("Nord")
            a,b = [client.register(wire.registration("Nord", n)) for n in (6, 8)]
            client.add_rfid(a, TAG)
            client.replace_rfids(b, [SECOND])
            with self.assertRaises(api.Error):
                client.replace_rfids(a, [dict(SECOND, rfid="0x4321"), TAG])
            self.assertEqual(client.rfids(a), [TAG])
            client.replace_rfids(b, [])
            client.replace_rfids(a, [SECOND])
            client.replace_rfids(a, [SECOND])
            self.assertEqual(client.rfids(a), [SECOND])
            self.assertEqual(client.rfids(b), [])
            with self.assertRaises(api.Error):
                backend.wellpass_client("Sued").rfids(a)
            other = backend.wellpass_client("Sued")
            other.add_rfid(other.register(wire.registration("Sued", 6)), SECOND)
            self.assertEqual(client.rfids(a), [SECOND])

    def test_reject_ambiguous_request_before_send(self):
        def blocked(*args):
            self.fail("Kein Partneraufruf bei lokaler Ablehnung.")
        client = api.Client(blocked, WELLPASS)
        for tag in [None, {}, {"rfid":"0x"}, {"rfid":"0x1"}, {"rfid":"0x00Z9"},
                    dict(TAG,tagFormat="x"),dict(TAG,token="x")]:
            with self.subTest(tag=tag),self.assertRaises(api.Error):
                client.add_rfid(ACCOUNT_ID,tag)
        with self.assertRaises(api.Error):
            client.replace_rfids(ACCOUNT_ID, [TAG,dict(TAG,rfid=TAG["rfid"].lower())])
        for start,end in [("2026-10-01","2026-09-10"), ("2026-02-29", "2026-03-01"),("20261101","2026-11-02")]:
            with self.assertRaises(api.Error):
                client.expiring(start,end)

    def test_unlisted_path_and_header(self):
        transport = profile.HTTPS("wellpass", WELLPASS)
        def blocked(*args, **kwargs):
            self.fail("Keine Verbindung außerhalb des Profils.")
        with replace(profile.http.client,"HTTPSConnection",blocked):
            for method,path,body in [
                ("GET","membership/%2F",None), ("GET","a/rfids?allSources=true",None),
                ("GET","a/rfids",{}), ("DELETE","b/rfids",None),
                ("GET","corporate-fitness?endDateFrom=2026-01-01&endDateTo=2026-01-01&unlisted=1",None),
                ("POST","a/rfids",dict(TAG, secret="x")), ("PUT","a/rfids",TAG),
                ("POST","../rfids",TAG),("GET","%2E%2E/rfids",None)]:
                with self.subTest(path=path),self.assertRaises(AppError):
                    transport(method, "/api/v2/accounts/"+path, {"x-api-key":WELLPASS},body)

    def test_empty_put_only_200_204_without_payload(self):
        for status, value in ((204,None),(200,None),(201,None),(200,{}),(204,[])):
            client=api.Client(lambda *args:(status,value,False),WELLPASS)
            with self.subTest(status=status,value=value):
                if value is None and status in (200,204):
                    client.replace_rfids("test",[])
                else:
                    with self.assertRaises(api.Error):client.replace_rfids("test",[])

    def test_times_and_membership(self):
        row=reply()
        fitness=row["membership"]["corporateFitness"]
        fitness["endTimestamp"]="2026-03-29T22:15:00Z"
        send=lambda *args: (200, row, False)
        client=api.Client(send,WELLPASS)
        self.assertEqual(client.benefit(ACCOUNT_ID,"FIT-123"),{"end":"2026-03-30","start":"2025-01-03"})
        for a,b in (("x","FIT-123"),(ACCOUNT_ID,"FIT-124")):
            with self.assertRaises(api.Error):client.benefit(a,b)
        for end in ("2024-01-01T22:15:00Z","2026-03-29T22:15:00","2026-03-29",None,0):
            fitness["endTimestamp"]=end
            with self.assertRaises(api.Error):client.benefit(ACCOUNT_ID,"FIT-123")

    def test_list_all_or_nothing(self):
        valid=reply()
        valid["membership"]["corporateFitness"]["endTimestamp"]="2026-01-10T00:00:00Z"
        for data in ([valid,valid], [valid,dict(valid,accountId="other")], [valid,reply()], [None],{},
                     [dict(valid, errorCode="error")]):
            client=api.Client(lambda *args:(200,data,False),WELLPASS)
            with self.assertRaises(api.Error):
                client.expiring("2026-01-01","2026-01-31")
        client=api.Client(lambda *args:(200,[valid],False),WELLPASS)
        self.assertEqual(len(client.expiring("2026-01-10","2026-01-10")),1)
        with self.assertRaises(api.Error):client.expiring("2026-01-11","2026-01-31")

    def test_no_retry_or_identity_leak(self):
        calls=[]
        def send(*args):
            calls.append(args[:2])
            raise TimeoutError("Testdetail")
        client=api.Client(send,WELLPASS)
        with self.assertRaises(OSError) as exc:client.add_rfid(ACCOUNT_ID,TAG)
        self.assertNotIn("Testdetail",str(exc.exception))
        self.assertNotIn(TAG["rfid"],str(exc.exception))
        self.assertEqual(len(calls),1)
        for data in (None, {}, SECOND, dict(TAG,tagFormat=None)):
            with self.assertRaises(api.Error):api.Client(lambda *a:(200,data,False),WELLPASS).add_rfid(ACCOUNT_ID,TAG)


class Manager(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path=Path(temp.name)/"studio.sqlite3"
        clock=sim_time("2026-12-27T14:00")
        clock.__enter__()
        self.addCleanup(clock.__exit__,None,None,None)
        self.start()

    def start(self):
        self.manager=PartnerService(self.path,LOCAL)
        self.addCleanup(self.manager.backend.close)
        self.token=self.login("admin")
        self.client=self.manager.backend.visits["Nord"]

    def login(self,name):
        return self.manager.request("","login",dict(login=name))["session"]

    def call(self,op="wpLookup",site="Nord",cid=6,user=None,**data):
        if op!="wpExpiring":
            data["contract_id"]=cid
        return self.manager.request(user or self.token,"access."+op,dict(_site=site,**data))

    def link(self):
        self.assertTrue(self.call("link",code="123456789")["linked"])

    def test_period_filter_and_preservation(self):
        self.link()
        self.assertEqual(self.call(),dict(linked=True,rfidCount=0,start="",end=""))
        data=self.call("wpBenefit",scenario="ending")
        end=data["end"]
        self.assertEqual(end,(datetime.now(TZ).date()+timedelta(days=14)).isoformat())
        period=dict(endDateFrom=end,endDateTo=end)
        expected=dict(contracts=[dict(contract_id=6,end=end)],unmatched=0)
        self.assertEqual(self.call("wpExpiring",**period),expected)
        self.assertEqual(self.call("wpExpiring",site="Sued",**period),dict(contracts=[],unmatched=0))
        self.assertEqual(self.call("wpRfid",**TAG)["rfidCount"],1)
        self.manager.backend.close()
        self.start()
        self.assertEqual(self.call("wpExpiring",**period),expected)
        self.assertEqual(self.call(),dict(linked=True,rfidCount=1,start="",end=end))
        self.assertEqual(self.call("wpBenefit",scenario="active")["end"],"")
        self.assertEqual(self.call("wpExpiring",**period)["contracts"],[])

    def test_denial_reasons_and_no_first_visit_before_active(self):
        self.link()
        self.call("checkin")
        for mode,reason in (("expired","abgelaufen"),("network","nimmt nicht"),("future","später"),("plus1","Plus1")):
            self.call("wpBenefit",scenario=mode)
            ticket=self.call("issue")["token"]
            result=self.manager.request(self.token,"access.scan",dict(_site="Nord",token=ticket))
            self.assertEqual(result["decision"],"denied")
            self.assertIn(reason,result["reason"])
            self.assertEqual(result["door"],"none")
        self.call("wpBenefit",scenario="active")
        ticket=self.call("issue")["token"]
        self.assertTrue(self.manager.request(self.token,"access.scan",dict(_site="Nord",token=ticket))["first_visit"])

    def test_foreign_roles_and_fields(self):
        self.link()
        for role in ("mitglied","technik","finanzen"):
            with self.assertRaises(AppError):self.call(user=self.login(role))
        for kwargs in (dict(site="Sued"), dict(cid=5), dict(extra=1), dict(op="wpRfid",**TAG,accountId="x"),
                       dict(op="wpBenefit",scenario="unbekannt"), dict(op="wpRecover",code="123456789")):
            with self.assertRaises(AppError):self.call(**kwargs)
        self.assertEqual(self.call(user=self.login("service"))["rfidCount"],0)

    def test_concurrent_card_addition_only_one_write(self):
        self.link()
        old=self.client._send
        posts=[]
        def spy(method,*args):
            if method=="POST":posts.append(args[0])
            return old(method,*args)
        self.client._send=spy
        with ThreadPoolExecutor(max_workers=3) as pool:
            responses=list(pool.map(lambda _: self.call("wpRfid",**TAG),range(4)))
        self.assertTrue(all(x["rfidCount"]==1 for x in responses))
        with self.assertRaises(AppError):self.call("wpRfid",**SECOND)
        self.assertEqual(len(posts),1)
        self.assertNotIn(TAG["rfid"].encode(),self.path.read_bytes())

    def test_second_card_request_during_pending_commit(self):
        """Zweiten Aufruf genau zwischen Vorab-Commit und Partneraufruf starten."""
        from threading import Event
        from app import server
        self.link()
        written, resume, second = Event(), Event(), Event()
        original = server.connect

        class Gate:
            def __init__(self,*args,**kwargs):
                self.db=original(*args,**kwargs)

            def __getattr__(self,name):
                return getattr(self.db,name)

            def commit(self):
                self.db.commit()
                if not written.is_set():
                    written.set()
                    if not resume.wait(8):
                        raise TimeoutError("Zweiter Kartenauftrag fehlt.")

        def duplicate():
            second.set()
            return self.call("wpRfid",**TAG)

        send = self.client._send
        posts = []

        def observe(method,*args,**kwargs):
            if method == "POST":
                posts.append(method)
            return send(method,*args,**kwargs)

        with replace(server,"connect",Gate), replace(self.client,"_send",observe), ThreadPoolExecutor(2) as pool:
            a=pool.submit(self.call,"wpRfid",**TAG)
            try:
                self.assertTrue(written.wait(5))
                b=pool.submit(duplicate)
                self.assertTrue(second.wait(5))
                # Der zweite Aufruf darf die vorläufige Markierung nicht als
                # abgebrochenen Auftrag oder als abgeschlossene Anlage behandeln.
                from concurrent.futures import wait
                self.assertFalse(wait([b],timeout=0.15).done)
            finally:
                resume.set()
            self.assertEqual([a.result()["rfidCount"],b.result()["rfidCount"]],[1,1])
            self.assertEqual(posts,["POST"])

    def test_unknown_create_blocks_and_lookup_after_restart_restores(self):
        old=self.client._send
        calls=[]
        def lost(*args):
            calls.append(args[0])
            old(*args)
            raise TimeoutError("unbekannt")
        self.client._send=lost
        with self.assertRaises(AppError):self.link()
        with self.assertRaises(AppError):self.link()
        self.assertEqual(calls,["POST"])
        self.manager.backend.close()
        self.start()
        old=self.client._send
        def spy(*args):
            calls.append(args[0])
            return old(*args)
        self.client._send=spy
        self.assertTrue(self.call("wpRecover")["linked"])
        self.link()
        self.assertEqual(calls,["POST","GET"])
        with closing(connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM access_links WHERE network='wellpass'").fetchone()[0],1)
        self.assertNotIn(b"123456789",self.path.read_bytes())

    def test_wrong_lookup_and_lost_card(self):
        self.link()
        old=self.client._send
        def changed(*args):
            status, body, replay=old(*args)
            if args[0]=="GET" and "/membership/" in args[1]:
                body["accountId"]="other"
            return status, body, replay
        self.client._send=changed
        with self.assertRaises(AppError):self.call("wpRfid",**TAG)
        def lost(*args):
            result=old(*args)
            if args[0]=="POST":raise TimeoutError()
            return result
        self.client._send=lost
        with self.assertRaises(AppError):self.call("wpRfid",**TAG)
        self.assertEqual(self.call()["rfidCount"],1)
        self.assertEqual(self.call("wpRfid",**TAG)["rfidCount"],1)

    def test_partner_refusal_can_be_corrected_after_no_account_created(self):
        old=self.client._send
        self.client._send=lambda *a:(400,{"errorCode":"invalidArguments"},False)
        with self.assertRaises(AppError):self.link()
        self.client._send=old
        self.link()
        self.assertTrue(self.call()["linked"])

    def test_unmatched_account_is_counted_with_no_external_identity(self):
        self.link()
        local=self.manager.backend.local
        external=self.client.register(wire.registration("Nord", 700))
        local._control("/v1/wpBenefit",dict(site="Nord",accountId=external,scenario="ending"))
        result=self.call("wpExpiring",endDateFrom="2000-01-01",endDateTo="2099-12-31")
        self.assertEqual(result,dict(contracts=[],unmatched=1))


class ExternalProfile(unittest.TestCase):
    def test_incomplete_registration_recovered_without_tan_and_independent_of_lab_controls(self):
        from types import SimpleNamespace
        from tests.test_partner_https import ENV
        sent=[]
        body={}
        tags=[]
        def intercept(transport, method, path, headers, data):
            sent.append((method,path))
            self.assertNotIn("X-Test-Key",headers)
            if path==api.ACCOUNTS:
                body.update(data,accountId=ACCOUNT_ID)
                body["membership"]=dict(data["membership"])
                body["membership"].pop("verificationTAN")
                raise TimeoutError("unklar")
            if path.endswith("/rfids"):
                if method=="POST":
                    tags.append(data)
                    return 200,data,False
                return 200,tags,False
            self.assertEqual((method,data),("GET",None))
            self.assertEqual(path,api.ACCOUNTS+"/membership/"+body["membership"]["membershipId"])
            return 200,body,False
        def block(*args,**kwargs): self.fail("Kein ausgehender Zugriff")
        config=dict(version=1, mode="sandbox",sites=dict(Nord=["wellpass"],Sued=[]))
        with tempfile.TemporaryDirectory() as folder, sim_time("2026-12-27T14:00"), \
                replace(profile,"os",SimpleNamespace(environ=ENV)), \
                replace(profile.http.client,"HTTPSConnection",block), \
                replace(profile.HTTPS,"__call__",intercept):
            manager=PartnerService(Path(folder)/"test.sqlite3",config)
            self.addCleanup(manager.backend.close)
            self.assertIsNone(manager.backend.local)
            token=manager.request("","setup",dict(password="Test-wort-1234"))["session"]
            def go(op,**fields):
                return manager.request(token,op,dict(_site="Nord",**fields))
            mid=go("studio.member",name="Fiktiver Nutzer",email="n@example.invalid")["id"]
            cid=go("studio.contract",member_id=mid,tariff_id=6,confirm="yes",request_id="wp")["id"]
            fields=dict(contract_id=cid,firstName="Probe",lastName="Test",gender="MALE",email="t@example.invalid")
            with self.assertRaises(AppError):go("access.link",code="098761234",**fields)
            manager.backend.close()
            manager=PartnerService(Path(folder)/"test.sqlite3",config)
            self.addCleanup(manager.backend.close)
            token=manager.request("","login",dict(login="admin",password="Test-wort-1234"))["session"]
            with self.assertRaises(AppError):go("access.wpRecover",**dict(fields,firstName="Falsch"))
            with self.assertRaises(AppError):go("access.wpRecover",code="098761234",**fields)
            self.assertTrue(go("access.wpRecover",**fields)["linked"])
            with self.assertRaises(AppError):go("access.wpBenefit",contract_id=cid,scenario="active")
            self.assertEqual(go("access.wpRfid",contract_id=cid,**TAG)["rfidCount"],1)
            self.assertEqual([x[0] for x in sent],["POST","GET","GET","GET","GET","POST","GET"])
            self.assertEqual(tags,[TAG])
