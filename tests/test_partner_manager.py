"""Verwaltung mit direkter Partneranbindung, ausschließlich lokale Gegenstellen und Testdoubles."""
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import tempfile
import unittest
from tests.test_partner_https import replace, ENV, LOCAL
from app import partner_profile as profile, access
from app.partner_manager import PartnerService
from app.common import sim_time, AppError
from app.db import connect
from app.server import Service
from types import SimpleNamespace


class Direct(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.clock=sim_time("2026-12-27T12:15")
        self.clock.__enter__()
        self.addCleanup(self.clock.__exit__,None,None,None)
        self.path=self.root/"Partner ü"/"manager.sqlite3"
        self.launch()

    def launch(self):
        self.manager=PartnerService(self.path,LOCAL)
        self.addCleanup(self.manager.backend.close)
        self.admin=self.login("admin")

    def login(self,login):
        return self.manager.request("","login",dict(login=login))["session"]

    def call(self,op="state",site="Nord",user=None,**data):
        return self.manager.request(user or self.admin,op,dict(_site=site,**data))

    def ticket(self):
        return self.call("access.issue",contract_id=6)["token"]

    def pay(self,**change):
        return self.call("finance.pay",**dict(dict(invoice_id=self.bill(),method="card",amount=990,request_id="cash-a"),**change))

    def bill(self):
        return next(x["id"] for x in self.call()["finance"]["invoices"] if x["contract_id"]==7)

    def test_direct_local_order_and_reconnect(self):
        self.assertEqual(self.call()["partnerProfile"],dict(mode="local",mollie=True,wellpass=True))
        result=self.pay()
        self.assertEqual(result["status"],"pending")
        a=result["attempt_id"]
        self.assertEqual(self.call("finance.refresh",attempt_id=a)["status"],"pending")
        self.assertEqual(self.pay(),result)
        self.manager.backend.close()
        self.launch()
        with self.assertRaises(AppError):self.pay(request_id="other")
        self.assertEqual(self.call("finance.probe",attempt_id=a,result="paid")["status"],"paid")
        self.assertEqual(self.call("finance.refresh",attempt_id=a)["status"],"paid")
        self.assertEqual(self.pay()["status"],"paid")
        with closing(connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM fin_ledger WHERE attempt_id=?",(a,)).fetchone()[0],1)
        self.assertTrue(self.call("access.issue",contract_id=7)["token"])

    def test_user_cannot_choose_status_or_site(self):
        a=self.pay()["attempt_id"]
        for op,kwargs in [
            ("finish",dict(result="paid")),("probe",dict(result="paid",site="Sued")),
            ("refund",{}),("return",{}),("probe",dict(result="paid",user=self.login("service"))),
            ("probe",dict(result="paid",user=self.login("mitglied"))),("refresh",dict(site="Sued")),
            ("probe",dict(result="returned")),("refresh",dict(payment_id="tr_other"))
        ]:
            with self.assertRaises(AppError):self.call("finance."+op,attempt_id=a,**kwargs)
        self.assertEqual(self.call("finance.probe",attempt_id=a,result="failed")["status"],"failed")

    def test_no_unintended_operations(self):
        for op,kwargs in [("access.link",dict(contract_id=5,code="TEST-EP")),("access.issue",dict(contract_id=5)),
                          ("access.scan",dict(token=self.ticket(),clock="12:00")),
                          ("access.scan",dict(token=self.ticket(),scenario="lost")),
                          ("finance.pay",dict(invoice_id=self.bill(),method="card",fee=9,request_id="1")),
                          ("finance.mandate",dict(contract_id=1)),("finance.pay",dict(invoice_id=self.bill(),method="sepa"))]:
            with self.assertRaises(AppError):self.call(op,**kwargs)
        with self.assertRaises(AppError):Service(self.path)

    def test_local_wellpass_expiry_replay_site_and_reader(self):
        self.call("access.link",contract_id=6,code="123456789")
        self.call("access.checkin",contract_id=6)
        with closing(connect(self.path)) as db:
            db.execute("UPDATE access_proofs SET expires=issued WHERE contract_id=6")
        self.assertEqual(self.call("access.scan",token=self.ticket())["decision"],"denied")
        self.call("access.checkin",contract_id=6)
        raw=access.kapri_payload("Nord",self.ticket())
        self.assertEqual(self.call("access.kapri",raw=raw)["first_visit"],True)
        self.assertEqual(self.call("access.kapri",raw=raw)["called"],0)
        self.assertFalse(any(c["linked"] for c in self.call(site="Sued")["access"]["networks"]))

    def test_no_profile_switch_on_same_store(self):
        self.manager.backend.close()
        with self.assertRaises(AppError):Service(self.path)
        self.path.with_name("partner.sqlite3").unlink()
        with self.assertRaises(AppError):self.launch()

    def test_simultaneous_submission(self):
        bill=self.bill()
        def payment(_):
            return self.call("finance.pay",invoice_id=bill,method="paypal",request_id="repeat")
        with ThreadPoolExecutor(max_workers=4) as pool:
            attempts=list(pool.map(payment,range(6)))
        self.assertEqual(len(set(r["attempt_id"] for r in attempts)),1)
        self.assertTrue(all(r["status"]=="pending" for r in attempts))


class Sandbox(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"test.sqlite3"
        self.sent=[]
        self.remote="open"
        self.on_create="open"
        self.overrides={}
        self.injected_failure=False
        self.config={"version":1,"mode":"sandbox","sites":{"Nord":["wellpass","mollie"],"Sued":[]}}
        def fake(transport,method,path,headers,body):
            self.sent.append((method,path))
            self.assertNotIn("X-Test-Key",headers)
            self.assertFalse(path.startswith("/v1/"))
            if path=="/api/v2/accounts":
                self.assertEqual(body["membership"]["verificationTAN"],"081504711")
                return 201,dict(body,accountId="wellpass.8+1"),False
            if path=="/api/v2/accounts/wellpass.8%2B1/admissions":
                return 200,dict(firstAdmission=False),False
            if path=="/v2/payments":
                self.request=body
                if self.injected_failure:raise TimeoutError("private")
                status=self.on_create
            else:
                self.assertEqual(path,"/v2/payments/tr_Ab3")
                status=self.remote
            payload=dict(resource="payment",id="tr_Ab3",mode="test",method=self.request["method"],
                         status=status,metadata=self.request["metadata"],amount=self.request["amount"])
            if status=="open":payload["_links"]=dict(checkout={"href":"https://www.mollie.com/checkout/123"})
            payload.update(self.overrides)
            return (201 if method=="POST" else 200),payload,False
        def block(*args,**kwargs):raise AssertionError("Keine externe Verbindung im Test")
        for cm in [replace(profile,"os",SimpleNamespace(environ=dict(ENV))),
                   replace(profile.http.client,"HTTPSConnection",block),
                   replace(profile.HTTPS,"__call__",fake),sim_time("2026-12-27T12:15")]:
            cm.__enter__()
            self.addCleanup(cm.__exit__,None,None,None)
        self.open_manager()
        mid=self.call("studio.member",name="Fiktiver Nutzer",email="n@example.invalid")["id"]
        self.bill=self.call("studio.contract",member_id=mid,tariff_id=7,confirm="yes",request_id="tag")["invoice_id"]
        self.wp=self.call("studio.contract",member_id=mid,tariff_id=6,confirm="yes",request_id="wp")["id"]

    def open_manager(self):
        self.manager=PartnerService(self.path,self.config)
        self.addCleanup(self.manager.backend.close)
        info=self.manager.request("","info",{})
        self.assertFalse(info["demo"])
        self.admin=self.manager.request("","setup" if info["fresh"] else "login",
                                        dict(login="admin",password="Test-wort-1234"))["session"]

    def call(self,op="state",site="Nord",**d):
        return self.manager.request(self.admin,op,dict(_site=site,**d))

    def pay(self,ref="one"):
        return self.call("finance.pay",method="card",request_id=ref,invoice_id=self.bill,amount=990)

    def test_remote_id_checkout_and_settlement(self):
        r=self.pay()
        self.assertEqual(r["status"],"pending")
        aid=r["attempt_id"]
        self.assertTrue(self.call()["finance"]["attempts"][0]["checkout"].startswith("https://www.mollie.com/"))
        for op in ("finance.finish","finance.probe"):
            with self.assertRaises(AppError):self.call(op,attempt_id=aid,result="paid")
        self.remote="authorized"
        self.call("finance.refresh",attempt_id=aid)
        self.assertNotIn("checkout",self.call()["finance"]["attempts"][0])
        self.open_manager()
        self.remote="paid"
        self.assertEqual(self.call("finance.refresh",attempt_id=aid)["status"],"paid")
        self.assertEqual(self.call()["finance"]["summary"]["open"],0)
        self.assertEqual(self.pay()["status"],"paid")
        self.assertEqual([x[0] for x in self.sent],["POST","GET","GET"])

    def test_never_book_from_create_or_wrong_mode(self):
        self.on_create="paid"
        self.remote="open"
        r=self.pay()
        self.assertEqual(r["status"],"pending")
        self.assertEqual(len(self.sent),2)
        self.remote="paid"
        for x in (dict(mode="live"),dict(id="tr_Andere"),dict(amount={"value":"99.00","currency":"EUR"})):
            self.overrides=x
            with self.assertRaises(AppError):self.call("finance.refresh",attempt_id=r["attempt_id"])
            self.assertEqual(self.call()["finance"]["summary"]["open"],990)

    def test_unknown_order_no_retry_rebind(self):
        self.injected_failure=True
        r=self.pay()
        self.assertEqual(r["status"],"unknown")
        self.assertTrue(self.call()["finance"]["attempts"][0]["noId"])
        self.open_manager()
        self.assertEqual(self.pay(),r)
        with self.assertRaises(AppError):self.pay("new")
        self.assertEqual(len(self.sent),1)
        self.remote="paid"
        self.overrides={"metadata":{"invoice":self.bill,"reference":"foreign"}}
        with self.assertRaises(AppError):self.call("finance.refresh",attempt_id=r["attempt_id"],payment_id="tr_Ab3")
        self.overrides={}
        self.assertEqual(self.call("finance.refresh",attempt_id=r["attempt_id"],payment_id="tr_Ab3")["status"],"paid")

    def test_external_account_scan_no_private_messages(self):
        self.call("access.link",contract_id=self.wp,firstName="Test",lastName="Probe",
                  email="ext@example.invalid",gender="FEMALE",code="081504711")
        with self.assertRaises(AppError):self.call("access.checkin",contract_id=self.wp)
        t=self.call("access.issue",contract_id=self.wp)["token"]
        scan=self.call("access.scan",token=t)
        self.assertEqual(scan["decision"],"granted")
        self.assertFalse(scan["first_visit"])
        self.assertEqual(self.call("access.scan",token=t)["decision"],"denied")
        self.assertEqual(self.sent,[("POST","/api/v2/accounts"),("POST","/api/v2/accounts/wellpass.8%2B1/admissions")])
        self.assertNotIn("081504711",json.dumps(self.call()))
        self.assertFalse(any(b"081504711" in file.read_bytes() for file in self.path.parent.rglob("*") if file.is_file()))

    def test_denial_of_wrong_profile_and_site(self):
        self.assertFalse(self.call(site="Sued")["partnerProfile"]["wellpass"])
        with self.assertRaises(AppError):self.call("finance.pay",site="Sued",invoice_id=self.bill,
                                                 method="card",request_id="f")
        with self.assertRaises(AppError):Service(self.path,False)
        self.assertFalse(self.sent)

    def test_sandbox_receiver_id_only_and_verified_read(self):
        from app.partner_webhook import Receiver
        from http.client import HTTPConnection
        receiver=Receiver(self.manager.receive)
        self.addCleanup(receiver.close)
        def post(body=b"id=tr_Ab3",path="/payments/webhook/Nord",**headers):
            with closing(HTTPConnection("127.0.0.1",receiver.server_port,timeout=4)) as conn:
                conn.request("POST",path,body,{"Content-Type":"application/x-www-form-urlencoded",**headers})
                res=conn.getresponse()
                self.assertEqual(res.read(),b"")
                return res.status
        self.assertEqual(post(),404)
        self.pay()
        self.assertEqual(post(b"id=tr_Ab3&status=paid"),400)
        self.assertEqual(post(b"id=tr_X"),404)
        self.assertEqual(post(path="/payments/webhook/Sued"),404)
        self.assertEqual(post(Origin="https://studio.example.org"),400)
        self.assertEqual(post(path="/api"),400)
        self.assertEqual(len(self.sent),1)
        self.assertEqual(post(),200)
        self.assertEqual(self.call()["finance"]["summary"]["open"],990)
        self.remote="paid"
        self.overrides=dict(mode="live")
        self.assertEqual(post(),503)
        self.assertEqual(self.call()["finance"]["summary"]["open"],990)
        self.overrides={}
        self.assertEqual(post(),200)
        self.assertEqual(post(),200)
        self.assertEqual(self.call()["finance"]["summary"]["open"],0)
        # Auch eine Wiederholung nach der Zahlung kann eine Korrektur melden.
        self.assertEqual(len(self.sent),5)
        self.assertEqual(self.sent[-1],("GET","/v2/payments/tr_Ab3"))
        with closing(connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM fin_ledger WHERE code='Zahlung'").fetchone()[0],1)
