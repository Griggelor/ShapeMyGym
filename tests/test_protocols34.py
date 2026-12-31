"""Vertragsgrenzen der lokalen Partner und Wiederanlauf mit temporären Datenbanken."""
from contextlib import closing
from pathlib import Path
import json
import tempfile
import unittest
from app import aggregator_api as api, aggregator_lab as agg, mandate_api as debit
from app import providers, partner_profile, providers_wire as wire
from app.partner_manager import PartnerService
from app.common import sim_time, AppError
from app.db import connect
from tests.test_partner_https import FakeHTTPS, FakeReply, replace, MOLLIE

SITE="Nord"
ROOT=Path(__file__).resolve().parents[1]
CONFIG=partner_profile.settings(ROOT/"Anbindungen/Lokal.json")


class Callback(unittest.TestCase):
    def test_only_required_identity_returned(self):
        calls=[]
        def send(*args):
            calls.append(args)
            return 200,dict(aggregatorId="stable",firstName="Probe",lastName="Test",
                            email="example@example.invalid") if len(calls)==1 else {},False
        client=api.Client(send,"temporary-key")
        stable=client.member("short")
        self.assertEqual(stable,"stable")
        self.assertTrue(client.checkin(stable,777))
        for i,(path,payload) in enumerate(((api.MEMBER,{"aggregatorId":"short"}),
                (api.VISIT,{"aggregatorId":"stable","customerId":777}))):
            self.assertEqual(calls[i],("POST",path,{"Content-Type":"application/json; charset=utf-8",
                                                  "X-API-Key":"temporary-key"},payload))

    def test_contract_403_404_and_unknown_response(self):
        for status in (403,404):
            self.assertFalse(api.Client(lambda *a:(status,{},False),"x").checkin("id",1))
        self.assertIsNone(api.Client(lambda *a:(404,{},False),"x").member("id"))
        for code,data in [(200,{"granted":False}),(500,{}),(204,{}),(True,{})]:
            with self.assertRaises(api.ProtocolError):
                api.Client(lambda *a:(code,data,False),"x").checkin("id",1)
        for payload in ({},{"aggregatorId":"A"},{"firstName":"","lastName":"Test","aggregatorId":"A"}):
            with self.assertRaises(api.ProtocolError):
                api.Client(lambda *a:(200,payload,False),"x").member("id")

    def test_invalid_identity_never_sent(self):
        c=api.Client(lambda *a:self.fail("unerwartete Übertragung"),"x")
        for value in (True,0,-1,"9",2**63):
            with self.assertRaises(ValueError):c.checkin("S",value)
        for value in ("",None,0," x","x\n"):
            with self.assertRaises(ValueError):c.member(value)

    def test_response_at_deadline_no_retry(self):
        times=iter([10,10.75])
        calls=[]
        def sender(*args):
            calls.append(args)
            return 200,None,False
        with self.assertRaises(TimeoutError):
            api.Client(sender,"x",clock=lambda:next(times)).checkin("S",1)
        self.assertEqual(len(calls),1)

    def test_loopback_scope_and_one_use(self):
        with closing(providers.Backend()) as b:
            def post(site,method="POST",account=None):
                key=wire.credential(b._key,site,"aggregator")
                return b._http(method,api.MEMBER,{"x-api-key":key,"Content-Type":api.MEDIA},
                               dict(aggregatorId=account or agg.alias(SITE,5)))[0]
            job=dict(site=SITE,v=1,provider="epassi",id="7"*64,op="link",data={"member":5})
            b._control("/v1/aggregator",job)
            self.assertEqual(b._http("POST",api.MEMBER,{},{"aggregatorId":"X"})[0],401)
            self.assertEqual(post(SITE,"GET"),405)
            self.assertEqual(post("Sued"),404)
            self.assertEqual(post(SITE),200)
            self.assertEqual(post(SITE),404)
            self.assertTrue(b.exchange(job)["duplicate"])
            with self.assertRaises(ValueError):b.exchange(dict(job,data={"member":6}))

    def test_game_rejection_stale_and_replay(self):
        with closing(providers.Backend()) as b:
            c=dict(kind="epassi",site=SITE,id=5,member_id=5)
            with providers.use(b,SITE):
                providers.verify(c,"link")
                missing=providers.admission(c,None,True,"denied","missing")
                self.assertEqual(missing["status"],"App-Check-in fehlt")
                proof=dict(id=4,issued=19)
                providers.verify(c,"checkin",proof["issued"])
                def visit(label,scenario="normal"):
                    return providers.admission(c,proof,True,scenario,label)["status"]
                self.assertEqual(visit("bad","denied"),"Partnerstatus abgelehnt")
                self.assertEqual(visit("first"),"ok")
                self.assertEqual(visit("first"),"ok")
                self.assertEqual(visit("second"),"stale")

    def test_old_simulator_only_on_explicit_missing_control(self):
        class Legacy:
            _key="x"
            def _http(self,*args):return self.status,{},False
            def _control(self,path,req):
                if path!="/v1/exchange":raise AssertionError
                return "legacy"
        req={"site":SITE,"data":{"member":5},"op":"link"}
        t=Legacy()
        for code in (400,401,403,429,500,200):
            t.status=code
            with self.assertRaises(ValueError):agg.exchange(t,req)
        t.status=404
        self.assertEqual(agg.exchange(t,req),"legacy")


class Profile(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"manager.sqlite3"
        self.clock=sim_time("2026-12-27T13:15")
        self.clock.__enter__()
        self.addCleanup(self.clock.__exit__,None,None,None)
        self.open()

    def open(self):
        self.manager=PartnerService(self.path,CONFIG)
        self.addCleanup(self.manager.backend.close)
        self.admin=self.login("admin")

    def login(self,name):
        return self.manager.request("","login",dict(login=name))["session"]

    def call(self,op,site=SITE,session=None,**data):
        return self.manager.request(session or self.admin,op,dict(_site=site,**data))

    def test_aggregator_after_reboot_two_sites(self):
        self.assertEqual(self.call("state")["partnerProfile"]["aggregator"],"magicline")
        for site,cid in [(SITE,5),("Sued",15)]:
            self.call("access.link",site,contract_id=cid,code="TEST-EP")
            self.call("access.checkin",site,contract_id=cid)
            self.manager.backend.close()
            self.open()
            token=self.call("access.issue",site,contract_id=cid)["token"]
            self.assertEqual(self.call("access.scan",site,token=token)["decision"],"granted")
            self.assertEqual(self.call("access.scan",site,token=token)["called"],0)

    def test_missing_proof_cannot_spend_private_card(self):
        self.call("access.link",contract_id=5,code="TEST-EP")
        token=self.call("access.issue",contract_id=5)["token"]
        scan=self.call("access.scan",token=token)
        self.assertEqual((scan["decision"],scan["door"],scan["reason"]),("denied","none","App-Check-in fehlt"))
        self.assertEqual(next(c for c in self.call("state")["contracts"] if c["id"]==4)["visits"],10)

    def test_different_mapping_rejected_before_visiting(self):
        self.call("access.link",contract_id=5,code="TEST-EP")
        with closing(connect(self.path)) as db,db:
            db.execute("UPDATE access_links SET reference='mismatch' WHERE network='epassi'")
        for action,args in [("link",{"code":"TEST-EP"}),("issue",{}),("checkin",{})]:
            with self.assertRaises(AppError):
                self.call("access."+action,contract_id=5,**args)

    def test_explicit_mandate_checks_have_no_business_side_effects(self):
        before=self.call("state")["finance"]
        for scenario in debit.SAMPLES:
            self.assertEqual(self.call("finance.mandateCheck",scenario=scenario),
                             {"status":scenario,"usable":scenario=="valid"})
        for payload in ({"scenario":"active"},{"scenario":"valid","customer":"foreign"},{}):
            with self.assertRaises(AppError): self.call("finance.mandateCheck",**payload)
        for user in ("technik","mitglied","service"):
            with self.assertRaises(AppError):
                self.call("finance.mandateCheck",session=self.login(user),scenario="valid")
        self.assertEqual(self.call("state")["finance"],before)

    def test_unconfirmed_wellpass_entry_survives_reboot(self):
        self.call("access.link",contract_id=6,code="123456789")
        self.call("access.checkin",contract_id=6)
        token=self.call("access.issue",contract_id=6)["token"]
        provider=self.manager.backend.visits[SITE]
        send=provider.admission
        def abort(account):
            self.assertTrue(send(account))
            raise RuntimeError("Verlust nach Partnerantwort vor lokalem Commit")
        from types import SimpleNamespace
        self.manager.backend.visits[SITE]=SimpleNamespace(admission=abort)
        with self.assertRaises(RuntimeError):self.call("access.scan",token=token)
        self.manager.backend.close()
        self.open()
        events=self.call("state")["access"]["pending"]
        self.assertEqual(len(events),1)
        self.assertEqual(self.call("access.scan",token=token)["called"],0)
        new=self.call("access.issue",contract_id=6)["token"]
        self.assertEqual(self.call("access.scan",token=new)["reason"],"Doppelscan oder ungeklärter Vorgang")
        self.call("access.resolve",id=events[0]["id"],resolution="used")
        self.assertEqual(self.call("state")["access"]["pending"],[])

    def test_normal_wellpass_entry_one_row(self):
        self.call("access.link",contract_id=6,code="123456789")
        self.call("access.checkin",contract_id=6)
        token=self.call("access.issue",contract_id=6)["token"]
        before=len(self.call("state")["access"]["events"])
        self.assertEqual(self.call("access.scan",token=token)["decision"],"granted")
        view=self.call("state")["access"]
        self.assertEqual(len(view["events"]),before+1)
        self.assertFalse(view["pending"])

    def test_simulation_only_settings(self):
        path=self.path.parent/"profiles.json"
        for mode in ("sandbox","live"):
            path.write_text(json.dumps(dict(CONFIG,mode=mode)))
            with self.assertRaises(AppError):partner_profile.settings(path)


class Mandates(unittest.TestCase):
    def test_mandate_request_parity(self):
        customer,mid=debit.sample(SITE,"valid")
        calls=[]
        with closing(providers.Backend()) as b:
            send=b._http
            def observe(method,path,headers,body=None):
                code,obj,repeat=send(method,path,headers,body)
                calls.append((method,path,body,set(headers),obj))
                return code,obj,repeat
            b._http=observe
            local=debit.check(debit.local_sender(b,SITE),customer,mid)
            self.assertFalse(debit.check(debit.local_sender(b,"Sued"),customer,mid)["usable"])
        expected=calls[0][:4]
        conn=FakeHTTPS(FakeReply(200,json.dumps(calls[0][4]).encode()),"test",443,1,None)
        with replace(partner_profile.http.client,"HTTPSConnection",lambda *a,**k:conn):
            result=debit.check(partner_profile.HTTPS("mollie",MOLLIE),customer,mid)
        method,path,body,headers=conn.calls[0]
        self.assertEqual((method,path,body,set(headers)-{"User-Agent","Accept"}),expected)
        self.assertEqual((local,result),({"status":"valid","usable":True},)*2)
        self.assertEqual(path,"/v2/customers/cst_ProbeNord/mandates/mdt_Testvalid")

    def test_refuse_non_test_ids_conflicting_records_and_live(self):
        customer,mid=debit.sample(SITE,"valid")
        base=dict(id=mid,customerId=customer,mode="test",resource="mandate",method="directdebit",status="valid")
        for bad in [dict(id="other"),dict(customerId="other"),dict(mode="live"),dict(status=True),
                    dict(method="invalid"),dict(resource="payment")]:
            with self.assertRaises(ValueError):
                debit.check(lambda *args:(200,{**base,**bad},False),customer,mid)
        for status in (401,429,500):
            with self.assertRaises(ValueError):debit.check(lambda *a:(status,base,False),customer,mid)
        for suffix in ("../","/","?from=x","?testmode=false","#frag","%20","\n"):
            with self.assertRaises(ValueError):debit.path(customer,mid+suffix)

    def test_get_remains_read_only_across_restart_and_second_order(self):
        with tempfile.TemporaryDirectory() as folder:
            store=Path(folder)/"test.sqlite3"
            with closing(providers.Backend(store)) as b:
                send=debit.local_sender(b,SITE)
                for key in ("a","b"):
                    b._control("/v1/mandate",{"site":SITE,"txn":key*64})
                for _ in range(2):
                    self.assertTrue(debit.check(send,"cst_"+"a"*12,"mdt_"+"a"*12)["usable"])
                self.assertFalse(debit.check(send,"cst_"+"a"*12,"mdt_"+"b"*12)["usable"])
            with closing(providers.Backend(store)) as b:
                self.assertTrue(debit.check(debit.local_sender(b,SITE),"cst_"+"a"*12,"mdt_"+"a"*12)["usable"])

    def test_mandate_minimum_fields_and_scope(self):
        with closing(providers.Backend()) as b:
            send=debit.local_sender(b,SITE)
            c,m=debit.sample(SITE,"valid")
            _,valid,_=send("GET",debit.path(c,m),{},None)
            for key in valid:
                if key=="scopes":continue
                with self.assertRaises(ValueError,msg=key):
                    debit.check(lambda *args:(200,{k:v for k,v in valid.items() if k!=key},False),c,m)
            for bad in ("customer-not-present",True,["customer-present"]*2,["unknown"]):
                with self.assertRaises(ValueError):
                    debit.check(lambda *a:(200,dict(valid,scopes=bad),False),c,m)

    def test_recurring_payment_uses_preflight_and_fails_closed(self):
        with closing(providers.Backend()) as b:
            ref="8"*64
            order=dict(v=1,op="start",site=SITE,id="5"*64,provider="sepa",
                data=dict(txn=ref,invoice=9,currency="EUR",amount=1990,fee=0,prior="new",target="pending"))
            send=b._http
            paths=[]
            def reject(method,path,*args,**kw):
                paths.append(path)
                code,data,dup=send(method,path,*args,**kw)
                if "/mandates/" in path:data["status"]="invalid"
                return code,data,dup
            b._http=reject
            with self.assertRaises(ValueError):b.exchange(order)
            self.assertTrue(any("/mandates/" in route for route in paths))
            self.assertNotIn("/v2/payments",paths)
            b._http=send
            self.assertEqual(b.exchange(order)["result"]["status"],"pending")


class OpenAPI(unittest.TestCase):
    def test_reference_routes_and_operations(self):
        import re
        from app.link_protocol import SIM_VERSION
        spec=json.loads((ROOT/"docs/Partner-Labor.openapi.json").read_text(encoding="utf-8"))
        self.assertEqual(spec["info"]["version"],SIM_VERSION)
        self.assertIn("127.0.0.1",spec["servers"][0]["url"])
        paths=spec["paths"]
        def walk(data):
            if type(data) is dict:
                if "$ref" in data:
                    obj=spec
                    for segment in data["$ref"].split("/")[1:]:obj=obj[segment]
                    self.assertTrue(obj)
                for value in data.values():walk(value)
            if type(data) is list:
                for value in data:walk(value)
        walk(spec)
        ids=set()
        for path,entry in paths.items():
            for method,op in entry.items():
                if method in ("servers","parameters"):continue
                self.assertNotIn(op["operationId"],ids)
                ids.add(op["operationId"])
                params={v["name"] for v in op.get("parameters",[]) if v["in"]=="path"}
                self.assertEqual(params,set(re.findall(r"{(.*?)}",path)))
        for route in [api.VISIT,api.MEMBER,"/v2/customers/{customerId}/mandates/{mandateId}",
                      "/v2/payments/{paymentId}/chargebacks","/api/v2/accounts/corporate-fitness"]:
            self.assertIn(route,paths)


class Logging(unittest.TestCase):
    def test_api_classification_with_no_ids_or_user_data(self):
        from app import diagnostics as diag
        with tempfile.TemporaryDirectory() as folder, closing(providers.Backend()) as b:
            path=Path(folder)/"manager.sqlite3"
            customer,mid=debit.sample(SITE,"valid")
            with diag.trace(path,"finance.mandateCheck") as trace:
                self.assertTrue(debit.check(debit.local_sender(b,SITE),customer,mid)["usable"])
                self.assertFalse(debit.check(debit.local_sender(b,SITE),customer,"mdt_UNKNOWN")["usable"])
            report=diag.report(path,trace.ref)
            entries=report["events"]
            self.assertEqual({e["status"] for e in entries},{200,404})
            for e in entries:
                self.assertEqual((e["component"],e["step"]),("mollie","mandat"))
                self.assertIn("ms",e)
            for value in (customer,mid,b._key,"mdt_","/v2/","Bearer","consumerName"):
                self.assertNotIn(value,json.dumps(report))

    def test_non_partner_controls_do_not_enter_support_log(self):
        from app.diagnostics import _partner_operation as operation
        self.assertIsNone(operation("POST","/v1/prepare"))
        for method,path,expected in [
                ("GET","/api/v2/accounts/corporate-fitness?endDateFrom=2099-12-27",("wellpass","leistungsende")),
                ("GET","/v2/payments/tr_probe/chargebacks/chb_x",("mollie","rueckbuchung")),
                ("POST","/member-validation",("aggregator","mitglied")),
                ("POST","/api/v2/accounts/test/med/rfids",("wellpass","karte"))]:
            self.assertEqual(operation(method,path),expected)
