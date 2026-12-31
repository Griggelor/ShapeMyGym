"""Echter Manager im Sandboxprofil gegen einen echten lokalen Partnerprozess, ohne externe Verbindung."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import http.client
import json
import unittest

from app import partner_profile as profile, providers, providers_wire as wire, wellpass_api as api
from app.common import sim_time
from app.partner_manager import PartnerService
from tests.test_partner_https import replace


SITE = "Nord"
TEST_TAN = "019874562"


def example(studio="abcdef1234567890", email="probe@beispiel.invalid"):
    return dict(firstName="Mara", lastName="Testperson", gender="FEMALE", email=email,
                membership=dict(membershipType="CORPORATE_FITNESS", startOfContract="2026-12-27",
                                membershipId=f"SMG-{studio}-{SITE}-6", verificationTAN=TEST_TAN))


class Dynamic(unittest.TestCase):
    def test_sandbox_manager_uses_unmodified_requests_against_partner_process(self):
        with TemporaryDirectory() as folder, sim_time("2026-12-27T13:00"), \
                closing(providers.Backend(Path(folder)/"partner.sqlite3")) as backend:
            key = wire.credential(backend._key,SITE,"wellpass")
            env = SimpleNamespace(environ={"SHAPEMYGYM_NORD_WELLPASS_TEST_KEY":key})
            config = dict(version=1, mode="sandbox",sites={SITE:["wellpass"],"Sued":[]})
            calls = []
            class Redirect(http.client.HTTPConnection):
                def __init__(inner, host, port, timeout, context):
                    self.assertEqual((host,port),("mms.api.ed.ts.egym.coffee",443))
                    super().__init__("127.0.0.1", backend.port, timeout=timeout)
                def request(inner, method, path, body, headers):
                    self.assertTrue(path.startswith(api.ACCOUNTS))
                    self.assertEqual(headers["x-api-key"],key)
                    self.assertNotIn("X-Test-Key",headers)
                    calls.append((method,path))
                    super().request(method,path,body,headers)
            with replace(profile,"os",env), replace(http.client,"HTTPSConnection",Redirect):
                manager=PartnerService(Path(folder)/"manager.sqlite3",config)
                with closing(manager.backend):
                    self.assertIsNone(manager.backend.local)
                    token=manager.request("","setup",dict(password="Test-wort-1234"))["session"]
                    def go(op,**fields):
                        return manager.request(token,op,dict(_site=SITE,**fields))
                    mid=go("studio.member",name="Fiktiver Nutzer",email="n@example.invalid")["id"]
                    cid=go("studio.contract",member_id=mid,tariff_id=6,confirm="yes",request_id="t")["id"]
                    self.assertTrue(go("access.link",contract_id=cid,firstName="Mara",lastName="Testperson",
                                       gender="FEMALE",email="probe@beispiel.invalid",code=TEST_TAN)["linked"])
                    self.assertEqual(go("access.wpRfid",contract_id=cid,rfid="0x0F99",tagFormat="LEGIC")["rfidCount"],1)
                    self.assertEqual(go("access.wpLookup",contract_id=cid)["rfidCount"],1)
                    def scan():
                        ticket=go("access.issue",contract_id=cid)["token"]
                        return go("access.scan",token=ticket)
                    first=scan()
                    self.assertEqual((first["decision"],first["called"],first["reason"]),("denied",1,"App-Check-in fehlt"))
                    self.assertIn(("GET",api.ACCOUNTS+f"/membership/SMG-{manager.studio}-{SITE}-{mid}"),calls)
                    account=calls[-1][1].split("/")[-2]
                    def control(scenario):
                        backend._control("/v1/wpBenefit",dict(site=SITE,accountId=account,scenario=scenario))
                    control("ending")
                    period=go("access.wpExpiring",endDateFrom="2000-01-01",endDateTo="2099-12-31")
                    self.assertEqual(period["contracts"][0]["contract_id"],cid)
                    control("appProof")
                    granted=scan()
                    self.assertEqual((granted["decision"],granted["first_visit"]),("granted",True))
                    self.assertEqual(sum(path.endswith("/admissions") for _,path in calls),2)
                    self.assertEqual(sum(path==api.ACCOUNTS for _,path in calls),1)
                    self.assertNotIn(TEST_TAN,json.dumps(go("state")))
                    self.assertNotIn(TEST_TAN.encode(),backend.snapshot())
                    self.assertNotIn(TEST_TAN.encode(),manager.path.read_bytes())

    def test_independent_namespaces_and_recovery(self):
        with TemporaryDirectory() as folder:
            path=Path(folder)/"partner.sqlite3"
            legacy=wire.registration(SITE,6)
            a,b=example(),example("1122334455667788","other@example.invalid")
            with closing(providers.Backend(path)) as backend:
                client=backend.wellpass_client(SITE)
                one=client.register(a)
                fixed=client.register(legacy)
                two=client.register(b)
                self.assertEqual(len({one,two,fixed}),3)
                for data in (a,legacy,b):
                    with self.assertRaises(api.Error) as err:client.register(data)
                    self.assertEqual(err.exception.code,"membershipExists")
                with self.assertRaises(api.Error) as err:client.register(example("1234567890abcdef"))
                self.assertEqual(err.exception.code,"userEmailConflict")
                backend._control("/v1/wpBenefit",dict(site=SITE,accountId=one,scenario="appProof"))
                for denied in (fixed,two):
                    with self.assertRaises(api.Error) as err:client.admission(denied)
                    self.assertEqual(err.exception.denial,"missing")
                self.assertTrue(client.admission(one))
                with self.assertRaises(api.Error):client.admission(one)
                backend._control("/v1/wpBenefit",dict(site=SITE,accountId=one,scenario="appProof"))
            with closing(providers.Backend(path)) as backend:
                client=backend.wellpass_client(SITE)
                self.assertEqual([client.lookup(data) for data in (a,b,legacy)], [one,two,fixed])
                with self.assertRaises(api.Error):client.admission(one)
                backend._control("/v1/wpBenefit",dict(site=SITE,accountId=one,scenario="appProof"))
                self.assertFalse(client.admission(one))
                other=backend.wellpass_client("Sued")
                for f,arg in ((other.lookup,a),(other.register,a),(other.admission,one),(other.rfids,two)):
                    with self.assertRaises(api.Error):f(arg)

    def test_synthetic_profile_only_and_tan_absent(self):
        with closing(providers.Backend()) as backend:
            headers={"x-api-key":wire.credential(backend._key,SITE,"wellpass")}
            for patch in (dict(email="x@example.com"),dict(email="x@example.invalid.example"),
                          dict(email=TEST_TAN+"@example.invalid"),
                          dict(lastName="Name"),dict(extra="x")):
                code,_,_=backend._http("POST",api.ACCOUNTS,headers,dict(example(),**patch))
                self.assertEqual(code,400)
            for key, value in (("verificationTAN",987654321),("verificationTAN","000"),
                               ("membershipId","SMG-Nord-6"),("membershipId","SMG-abcdef1234567890-Sued-6")):
                data=example()
                data["membership"][key]=value
                self.assertEqual(backend._http("POST",api.ACCOUNTS,headers,data)[0],400)
            status,row,_=backend._http("POST",api.ACCOUNTS,headers,example())
            self.assertEqual(status,201)
            self.assertNotIn("verificationTAN",row["membership"])
            self.assertNotIn(TEST_TAN,json.dumps(row))
