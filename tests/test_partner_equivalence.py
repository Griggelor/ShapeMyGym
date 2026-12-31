"""Vergleicht echte Loopback-Aufrufe mit dem vor dem HTTPS-Versand abgefangenen Testprofil."""
from contextlib import closing
import json
from types import SimpleNamespace
import unittest
from app import partner_profile as profile, providers, providers_wire as wire, mollie_api, wellpass_api
from tests.test_partner_https import replace, ENV, FakeReply, sandbox


class SameRequests(unittest.TestCase):
    def test_registration_admission_payment_and_lookup(self):
        site="Nord"
        calls=[]
        captured=[]
        def record(method,path,headers,body):
            # Alle Vertragsfelder bleiben gleich. Ausgenommen sind standortgebundene
            # Zugangswerte und beim Checkout die zwei Betreiberadressen.
            cleaned={} if body is None else dict(body)
            for name in ("webhookUrl","redirectUrl"):
                if name in cleaned:
                    self.assertTrue(cleaned[name].startswith("https://"))
                    cleaned[name]="<Betreiberadresse>"
            auth=next(h for h in headers if h in ("Authorization","x-api-key"))
            self.assertNotIn("X-Test-Key",headers)
            return method,path,auth,headers.get("Idempotency-Key"),None if body is None else cleaned

        class Stub:
            def __init__(self,*args,**kwargs):pass
            def request(self,method,path,body,headers):
                captured.append(record(method,path,headers,json.loads(body) if body else None))
            def getresponse(self):
                code,data=calls[len(captured)-1][1]
                if "_links" in data:
                    data=dict(data,_links={"checkout":{"href":"https://www.mollie.com/checkout/123"}})
                return FakeReply(code,json.dumps(data).encode())
            def close(self):pass

        order=mollie_api.Order("card","a"*64,5,990)
        registration=wire.registration(site,6)
        with closing(providers.Backend()) as local:
            send=local._http
            def watch(method,path,headers,body=None,binary=False):
                reply=send(method,path,headers,body,binary)
                calls.append((record(method,path,headers,body),reply[:2]))
                return reply
            local._http=watch
            wp=local.wellpass_client(site)
            account=wp.register(registration)
            with self.assertRaises(wellpass_api.Error) as err:wp.admission(account)
            self.assertEqual(err.exception.denial,"missing")
            card=local.mollie_client(site)
            pay=card.create(order,"pay-"+order.reference,webhook_url=wire.WEBHOOK,redirect_url=wire.REDIRECT)
            self.assertEqual(card.get(order,pay.id).status,"pending")
        with replace(profile,"os",SimpleNamespace(environ=ENV)),replace(profile.http.client,"HTTPSConnection",Stub):
            with closing(profile.Connections(sandbox(),None)) as bound:
                wp=bound.visits[site]
                self.assertEqual(wp.register(registration),account)
                with self.assertRaises(wellpass_api.Error) as err:wp.admission(account)
                self.assertEqual(err.exception.denial,"missing")
                card=bound.pay[site]
                result=card.create(order,"pay-"+order.reference,**bound.urls[site])
                self.assertEqual(result.id,pay.id)
                self.assertEqual(card.get(order,result.id).status,"pending")
        self.assertEqual(len(calls),4)
        self.assertEqual([x[0] for x in calls],captured)
