"""Echter Manager im Anbietertest gegen den getrennten lokalen Zahlungsdienst.

Nur der HTTPS-Verbindungsaufbau führt im Test zu einem HTTP-Port auf 127.0.0.1.
Anfragen, API-Schlüssel, JSON und App-Antworten passieren die Grenze unverändert.
"""
from contextlib import closing
import http.client
import json
from pathlib import Path
import socket
import ssl
import tempfile
from types import SimpleNamespace
import unittest
from urllib.parse import urlsplit

from app import partner_profile as profile, providers, providers_wire as wire
from app.common import AppError, sim_time
from app.db import connect
from app.partner_manager import PartnerService
from app.partner_webhook import Receiver
from tests.test_partner_https import replace

SITE = "Nord"
REDIRECT = "https://studio.example.com/checkout"
WEBHOOK = "https://studio.example.com/payments/webhook"
PROFILE = {"version":1,"mode":"sandbox","sites":{"Nord":["mollie"],"Sued":[]}}


class MollieRoundTrip(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.partner=providers.Backend(self.folder/"partner.sqlite3")
        self.addCleanup(self.partner.close)
        self.auth=wire.credential(self.partner._key,SITE,"mollie")
        env={"SHAPEMYGYM_NORD_MOLLIE_TEST_KEY":self.auth.removeprefix("Bearer "),
             "SHAPEMYGYM_NORD_MOLLIE_REDIRECT_URL":REDIRECT,
             "SHAPEMYGYM_NORD_MOLLIE_WEBHOOK_URL":WEBHOOK}
        self.requests=[]
        self.received=[]
        self.targets=[]
        test=self
        original=socket.getaddrinfo

        def local_only(host,*args,**kwargs):
            test.targets.append(host)
            if host!="127.0.0.1":
                raise AssertionError("Der Test darf ausschließlich Loopback verwenden")
            return original(host,*args,**kwargs)

        class ReadResponse(http.client.HTTPResponse):
            def read(self,*args,**kwargs):
                raw=super().read(*args,**kwargs)
                test.received.append((self.status,raw))
                return raw

        class Route(http.client.HTTPConnection):
            response_class=ReadResponse

            def __init__(self,host,port,timeout,context):
                test.assertEqual((host,port),("api.mollie.com",443))
                test.assertTrue(context.check_hostname)
                test.assertEqual(context.verify_mode,ssl.CERT_REQUIRED)
                super().__init__("127.0.0.1",test.partner.port,timeout=timeout)

            def request(self,method,path,body,headers):
                test.requests.append((method,path,body,dict(headers)))
                super().request(method,path,body,headers)

        for scope in (replace(socket,"getaddrinfo",local_only),
                      replace(profile,"os",SimpleNamespace(environ=env)),
                      replace(http.client,"HTTPSConnection",Route),
                      sim_time("2026-12-27T12:15")):
            scope.__enter__()
            self.addCleanup(scope.__exit__,None,None,None)
        self.start()
        member=self.call("studio.member",name="Fiktives Mitglied",email="test@example.invalid")["id"]
        self.invoice=self.call("studio.contract",member_id=member,tariff_id=7,confirm="yes",request_id="tag")["invoice_id"]

    def start(self):
        self.manager=PartnerService(self.folder/"manager.sqlite3",PROFILE)
        self.addCleanup(self.manager.backend.close)
        self.assertIsNone(self.manager.backend.local)
        self.receiver=Receiver(self.manager.receive)
        self.addCleanup(self.receiver.close)
        info=self.manager.request("","info",{})
        self.assertEqual(info["partnerMode"],"sandbox")
        self.assertFalse(info["demo"])
        auth={"login":"admin","password":"Probe-Wort-1243"}
        self.session=self.manager.request("","setup" if info["fresh"] else "login",auth)["session"]

    def call(self,op="state",**data):
        return self.manager.request(self.session,op,dict(_site=SITE,**data))

    def notify(self):
        self.receiver.simulate(SITE,self.pid)

    def verify_finances(self,expected,ledger):
        state=self.call()["finance"]
        self.assertEqual(state["summary"]["paid"],expected)
        self.assertEqual(state["summary"]["open"],990-expected)
        self.assertEqual(state["summary"]["paypal" if self.method=="paypal" else "provider"],expected)
        (invoice,)=state["invoices"]
        self.assertEqual(bool(invoice["review"]),expected!=990)
        (attempt,)=state["attempts"]
        self.assertTrue(attempt["canReconcile"])
        self.assertFalse(attempt["canReverse"] or attempt["canCorrect"])
        self.assertEqual(attempt.get("correctionCent",0),990-expected)
        self.assertNotIn("checkout",attempt)
        self.assertEqual(self.call("finance.export")["balance"],990-expected)
        with closing(connect(self.manager.path)) as db:
            rows=db.execute("SELECT amount FROM fin_ledger WHERE attempt_id=? ORDER BY id",(self.aid,))
            self.assertEqual([row[0] for row in rows],ledger)

    def order(self,method):
        self.method=method
        self.ref=wire.signature([self.manager.studio,SITE,"test-01"])
        self.pid=wire.payment_id(self.ref)
        self.base="/v2/payments/"+self.pid
        payment=dict(invoice_id=self.invoice,method=method,request_id="test-01",amount=990)
        first=self.call("finance.pay",**payment)
        self.assertEqual(first["status"],"pending")
        self.aid=first["attempt_id"]
        self.assertEqual(self.call("finance.pay",**payment),first)
        self.assertEqual(len(self.requests),1)
        checkout=self.call()["finance"]["attempts"][0]["checkout"]
        self.assertIn(urlsplit(checkout).hostname,("www.mollie.com","checkout.mollie.com"))
        self.assertEqual(json.loads(self.received[0][1])["_links"]["checkout"]["href"],checkout)
        self.assertEqual(self.call("finance.refresh",attempt_id=self.aid)["status"],"pending")
        self.assertRaises(AppError,self.call,"finance.probe",attempt_id=self.aid,result="paid")

        # Die Teststeuerung erfolgt ausschließlich auf der Seite des Partnerprozesses.
        self.partner._control("/v1/outcome",dict(v=1,op="finish",provider=method,site=SITE,
            id=wire.signature([SITE,self.ref,"finish"]),delivery="lost",
            data=dict(txn=self.ref,invoice=self.invoice,amount=990,currency="EUR",
                      fee=0,prior="pending",target="paid")))
        self.assertEqual(self.call()["finance"]["summary"]["paid"],0)
        self.notify()
        self.verify_finances(990,[-990])

    def correct(self,target):
        self.assertRaises(AppError,self.call,"finance.probe",attempt_id=self.aid,result=target)
        self.assertEqual(self.partner._control("/v1/correction",dict(
            site=SITE,txn=self.ref,invoice=self.invoice,amount=990,method=self.method,
            correction=301,target=target)),{"ok":True})
        self.notify()

    def verify_requests(self,kind,cycles):
        child=("chb_" if kind=="chargebacks" else "re_")+self.ref[:22]
        listing=self.base+"/"+kind
        expected=[("POST","/v2/payments"),("GET",self.base),("GET",self.base)]
        expected+=[("GET",self.base),("GET",listing),("GET",listing+"/"+child)]*cycles
        self.assertEqual([(m,p) for m,p,_,_ in self.requests],expected)
        self.assertEqual([status for status,_ in self.received],[201]+[200]*(len(expected)-1))
        self.assertEqual(set(self.targets),{"127.0.0.1"})
        for (verb,path,body,headers),(_,raw) in zip(self.requests,self.received):
            self.assertEqual(headers["Authorization"],self.auth)
            self.assertEqual(headers["Accept"],"application/json")
            self.assertNotIn("X-Test-Key",headers)
            if verb=="POST":
                self.assertEqual(headers["Content-Type"],"application/json")
                self.assertEqual(headers["Idempotency-Key"],"pay-"+self.ref)
                self.assertEqual(json.loads(body),{
                    "amount":{"currency":"EUR","value":"9.90"},"description":f"ShapeMyGym {self.invoice}",
                    "method":"paypal" if self.method=="paypal" else "creditcard",
                    "metadata":{"reference":self.ref,"invoice":self.invoice},
                    "webhookUrl":WEBHOOK,"redirectUrl":REDIRECT})
            else:
                self.assertIsNone(body)
                self.assertNotIn("Idempotency-Key",headers)
            data=json.loads(raw)
            if path in ("/v2/payments",self.base):
                self.assertEqual((data["webhookUrl"],data["id"],data["mode"]),(WEBHOOK,self.pid,"test"))
            elif path==listing:
                self.assertEqual(data["count"],1)
                self.assertEqual(data["_embedded"][kind][0]["id"],child)
            else:
                self.assertEqual((data["id"],data["paymentId"]),(child,self.pid))
                self.assertEqual(data["amount"],{"currency":"EUR","value":"3.01"})

    def test_card_chargeback_reversal_and_restart(self):
        self.order("card")
        self.correct("returned")
        self.verify_finances(689,[-990,301])
        self.assertIsNone(json.loads(self.received[-1][1])["reversedAt"])
        self.call("finance.refresh",attempt_id=self.aid)
        self.verify_finances(689,[-990,301])
        self.receiver.close()
        self.manager.backend.close()
        self.start()
        self.correct("reversed")
        self.notify()
        self.assertTrue(json.loads(self.received[-1][1])["reversedAt"])
        self.verify_finances(990,[-990,301,-301])
        self.verify_requests("chargebacks",4)

    def test_paypal_partial_refund_and_duplicate_webhook(self):
        self.order("paypal")
        self.correct("refunded")
        self.notify()
        self.assertEqual(json.loads(self.received[-1][1])["status"],"refunded")
        self.verify_finances(689,[-990,301])
        self.verify_requests("refunds",2)
