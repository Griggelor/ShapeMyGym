"""Vertrags-, Grenz- und Integrationstests ohne externes Konto oder HTTPS-Verbindung."""
import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from app import mollie_api as api, partner_profile, providers_wire as wire
from app.common import AppError
from app.db import connect
from tests import test_partner_manager as harness
from tests.test_partner_https import replace, FakeReply, MOLLIE
from tests.test_mollie_api import payment, refund, PAY, REFUND, MONEY, META

BASE = api.PAYMENTS + "/" + PAY
CHB = "chb_T1"
ORDER = api.Order("card", META["reference"], 1, 990)


def chargeback(**changed):
    row = dict(resource="chargeback", id=CHB, amount=MONEY, paymentId=PAY,
               createdAt="2026-03-26T10:00:30+01:00", reversedAt=None, _links={})
    row.update(changed)
    return row


def listing(kind, *rows, link=None):
    return dict(count=len(rows), _embedded={kind:list(rows)},
                _links={"next":{"href":link} if link else None})


class Protocol(unittest.TestCase):
    def setUp(self):
        self.sent=[]
        self.responses={}
        def request(method,path,headers,body):
            self.assertEqual((method,headers,body),("GET",{},None))
            self.sent.append(path)
            return 200,self.responses[path],False
        self.client=api.Client(request)

    def test_refund_all_nonfinal_states_have_no_financial_effect(self):
        self.responses[BASE]=payment(_links={"refunds":{"href":"ignored"}})
        for state in ("queued","pending","processing","canceled","failed"):
            self.responses[BASE+"/refunds"]=listing("refunds",refund(status=state))
            result, corrections=self.client.reconcile(ORDER,PAY)
            self.assertEqual((result.status,corrections),("paid",{}))
        self.assertEqual(self.sent,[BASE,BASE+"/refunds"]*5)

    def test_reversed_chargeback_is_specific_to_original_id(self):
        c=chargeback(reversedAt="2026-04-04T10:00:00Z")
        path=BASE+"/chargebacks"
        self.responses={BASE:payment(),path:listing("chargebacks",c),path+"/"+CHB:c}
        self.assertEqual(self.client.get_chargeback(ORDER,PAY,CHB).status,"reversed")
        self.assertEqual(self.client.reconcile(ORDER,PAY,{CHB:990})[1],{CHB:-990})
        self.assertRaises(api.ApiError,self.client.reconcile,ORDER,PAY,{"chb_fremd":990})
        self.assertRaises(api.ApiError,self.client.reconcile,ORDER,PAY,{CHB:500})

    def test_chargeback_and_refund_malformed_values_are_rejected(self):
        path=BASE+"/chargebacks/"+CHB
        for changes in (dict(mode="live"), dict(resource="payment"), dict(id="chb_foreign"),
                        dict(amount=api._eur(991)),dict(amount=dict(MONEY,currency="USD")),
                        dict(amount=dict(MONEY,value="9.900")),dict(amount=dict(MONEY,value="-9.90")),
                        dict(amount=api._eur(0)), dict(amount=dict(MONEY,value=9.9)),
                        dict(createdAt="2026-02-31T12:15:00Z"),dict(reversedAt="2025-01-01T10:00:00Z"),
                        dict(reversedAt=True),dict(reversedAt=""),dict(paymentId="tr_fremd")):
            self.responses={path:chargeback(**changes)}
            self.assertRaises(api.ApiError,self.client.get_chargeback,ORDER,PAY,CHB)
        for changes in (dict(mode="live"),dict(status="paid"),dict(id="chb_test"),
                        dict(amount=api._eur(0)),dict(paymentId="tr_fremd")):
            self.responses={BASE+"/refunds/"+REFUND:refund(**changes)}
            self.assertRaises(api.ApiError,self.client.refund_detail,ORDER,PAY,REFUND)

    def test_partial_refund_and_multiple_pages_match_details(self):
        first,second=refund(amount=api._eur(201)),refund(id="re_2",amount=api._eur(102))
        path=BASE+"/refunds"
        next_path=path+"?from=re_2&limit=1"
        self.responses={BASE:payment(amountRefunded=api._eur(303)),
                        path:listing("refunds",first,link="https://api.mollie.com"+next_path),
                        next_path:listing("refunds",second),path+"/"+REFUND:first,path+"/re_2":second}
        self.assertEqual(self.client.reconcile(ORDER,PAY)[1],{REFUND:201,"re_2":102})
        self.assertEqual(self.sent,[BASE,path,next_path,path+"/"+REFUND,path+"/re_2"])
        self.assertEqual(self.client.refund_detail(ORDER,PAY,REFUND).cents,201)

    def test_wrong_origin_mismatch_and_duplicate_pages_do_not_follow_links(self):
        path=BASE+"/refunds"
        target="https://api.mollie.com"+path+"?from="
        for url in (target.replace("api.mollie.com","extern.invalid")+"re_2",
                    target.replace(PAY,"tr_external")+"re_2",target+REFUND,target+"chb_1",
                    target+"re_2&from=re_3",target+"re_2&limit=251",target+"re_2&testmode=true",
                    target+"re_2%2f",target+"re_2#live"):
            self.sent.clear()
            self.responses={path:listing("refunds",refund(),link=url)}
            self.assertRaises(api.ApiError,self.client.list_refunds,ORDER,PAY)
            self.assertEqual(self.sent,[path])

    def test_missing_lines_and_disagreement_must_not_look_like_settlement(self):
        path=BASE+"/refunds"
        for page in [listing("refunds"),listing("refunds",refund(),refund()),
                     dict(listing("refunds",refund()),count=True),
                     listing("refunds",refund(amount=api._eur(900))),
                     listing("refunds",refund(status="pending")),listing("refunds",refund())]:
            self.responses={BASE:payment(amountRefunded=MONEY),path:page,
                            path+"/"+REFUND:refund(status="failed")}
            self.assertRaises(api.ApiError,self.client.reconcile,ORDER,PAY)
        self.responses={BASE:payment(),path:listing("refunds")}
        self.assertRaises(api.ApiError,self.client.reconcile,ORDER,PAY,{REFUND:990})

    def test_overlapping_active_corrections_never_exceed_order(self):
        self.responses={BASE:payment(amountRefunded=MONEY,amountChargedBack=MONEY),
            BASE+"/refunds":listing("refunds",refund()),BASE+"/refunds/"+REFUND:refund(),
            BASE+"/chargebacks":listing("chargebacks",chargeback()),BASE+"/chargebacks/"+CHB:chargeback()}
        self.assertRaises(api.ApiError,self.client.reconcile,ORDER,PAY)

    def test_egress_guard_rejects_noncanonical_paths_and_mutations(self):
        sender=partner_profile.HTTPS("mollie",MOLLIE)
        def block(*args,**kwargs):raise AssertionError("Keine Verbindung erlaubt")
        with replace(partner_profile.http.client,"HTTPSConnection",block):
            for suffix in ("/refunds/chb_abc","/chargebacks/re_xyz","/refunds?from=chb_a","/refunds?from=re_a&limit=500",
                           "/chargebacks?from=chb_a&testmode=true","/refunds/re_a/extra","/refunds/../x"):
                self.assertRaises(AppError,sender,"GET",BASE+suffix,{},None)
            self.assertRaises(AppError,sender,"POST",BASE+"/refunds",{"Idempotency-Key":"pay-"+"a"*64},{})
        for suffix in ("/refunds","/chargebacks","/refunds/re_abc","/chargebacks/chb_abc",
                       "/refunds?from=re_a&limit=250","/chargebacks?from=chb_a"):
            self.assertTrue(api.read_path(BASE+suffix))


class Profile(unittest.TestCase):
    setUp=harness.Direct.setUp
    launch=harness.Direct.launch
    login=harness.Direct.login
    call=harness.Direct.call
    pay=harness.Direct.pay
    bill=harness.Direct.bill

    def start(self,method="card",settle=True):
        self.aid=self.pay(method=method)["attempt_id"]
        with closing(connect(self.path)) as db:
            self.pid=self.manager._identity(db,self.aid)
        self.order=api.Order(method,wire.signature([self.manager.studio,"Nord","cash-a"]),self.bill(),990)
        if settle:
            self.assertEqual(self.probe("paid"),"paid")

    def probe(self,outcome):
        return self.call("finance.probe",attempt_id=self.aid,result=outcome)["status"]

    def ledger(self):
        with closing(connect(self.path)) as db:
            return [r[0] for r in db.execute("SELECT amount FROM fin_ledger WHERE attempt_id=? ORDER BY id",(self.aid,))]

    def attempt(self):
        return next(a for a in self.call()["finance"]["attempts"] if a["id"]==self.aid)

    def invoice(self):
        return next(i for i in self.call()["finance"]["invoices"] if i["id"]==self.bill())

    def test_full_refund_ledger_stops_collection_and_duplicate_replays(self):
        self.start()
        self.assertTrue(self.attempt()["canReconcile"])
        self.assertEqual(self.probe("refunded"),"refunded")
        self.assertEqual(self.invoice()["open"],990)
        self.assertTrue(self.invoice()["review"])
        self.assertEqual(self.attempt()["correctionCent"],990)
        self.assertRaises(AppError,self.pay,request_id="retry")
        self.manager.backend.close()
        self.launch()
        self.assertEqual(self.call("finance.refresh",attempt_id=self.aid)["status"],"refunded")
        with ThreadPoolExecutor(max_workers=3) as pool:
            codes=list(pool.map(lambda _:self.manager.receive("Nord",self.pid),range(4)))
        self.assertEqual(codes,[200]*4)
        self.assertEqual(self.ledger(),[-990,990])
        self.assertRaises(AppError,self.call,"access.issue",contract_id=7)

    def test_paypal_chargeback_scope_and_no_double_booking(self):
        self.start("paypal")
        self.assertRaises(AppError,self.call,"finance.probe",attempt_id=self.aid,result="returned",site="Sued")
        self.assertRaises(AppError,self.call,"finance.probe",attempt_id=self.aid,result="returned",user=self.login("service"))
        self.assertEqual(self.manager.receive("Sued",self.pid),404)
        self.assertEqual(self.probe("returned"),"returned")
        self.assertEqual(self.manager.receive("Nord",self.pid),200)
        self.assertEqual(self.invoice()["open"],990)
        self.assertEqual(self.ledger(),[-990,990])
        self.assertRaises(AppError,self.probe,"refunded")
        self.assertEqual(self.call("finance.refresh",attempt_id=self.aid)["status"],"returned")

    def test_unrelated_site_and_unknown_id_cannot_get_details(self):
        self.start()
        self.probe("returned")
        other=self.manager.backend.pay["Sued"]
        own=self.manager.backend.pay["Nord"]
        self.assertRaises(api.ApiError,other.list_chargebacks,self.order,self.pid)
        self.assertRaises(api.ApiError,own.get_chargeback,self.order,self.pid,"chb_wrong")
        self.assertEqual(own.list_refunds(self.order,self.pid),())

    def test_manager_restart_with_partial_and_reversal(self):
        self.start()
        client=self.manager.backend.pay["Nord"]
        summary=self.call()["finance"]["summary"]["provider"]
        self.fake_api(client,amount=456)
        self.assertEqual(self.manager.receive("Nord",self.pid),200)
        self.assertEqual(self.invoice()["paid"],534)
        self.assertEqual(self.attempt()["correctionCent"],456)
        self.assertEqual(self.call()["finance"]["summary"]["provider"],summary-456)
        self.manager.backend.close()
        self.launch()
        self.fake_api(self.manager.backend.pay["Nord"],amount=456,reversed_at="2026-06-01T12:00:00Z")
        self.assertEqual(self.manager.receive("Nord",self.pid),200)
        self.assertEqual(self.call("finance.refresh",attempt_id=self.aid)["status"],"paid")
        self.assertEqual(self.ledger(),[-990,456,-456])
        self.assertEqual(self.invoice()["paid"],990)
        self.assertFalse(self.invoice()["review"])
        self.assertEqual(self.call()["finance"]["summary"]["provider"],summary)

    def fake_api(self,client,amount=990,reversed_at=None,broken=False):
        base=api.PAYMENTS+"/"+self.pid
        c=chargeback(paymentId=self.pid,amount=api._eur(amount),reversedAt=reversed_at)
        pay=payment(id=self.pid,metadata=self.order.metadata(),amountChargedBack=api._eur(0 if reversed_at else amount),
                    _links={"chargebacks":{}})
        records={base:pay,base+"/chargebacks":listing("chargebacks",c),
                 base+"/chargebacks/"+CHB:dict(c,paymentId="tr_not_the_same") if broken else c}
        client.request=lambda method,path,headers,body:(200,records[path],False)

    def test_missed_initial_payment_correction_and_transactional_rollback(self):
        self.start(settle=False)
        client=self.manager.backend.pay["Nord"]
        self.fake_api(client,broken=True)
        self.assertEqual(self.manager.receive("Nord",self.pid),503)
        self.assertEqual(self.ledger(),[])
        self.assertEqual(self.attempt()["status"],"pending")
        self.fake_api(client)
        self.assertEqual(self.manager.receive("Nord",self.pid),200)
        self.assertEqual(self.ledger(),[-990,990])
        self.assertEqual(self.attempt()["status"],"returned")
        self.assertEqual(self.invoice()["open"],990)

    def test_equivalent_refund_paths(self):
        self.compare_exchange("refunded","refunds")

    def test_equivalent_chargeback_paths(self):
        self.compare_exchange("returned","chargebacks")

    def compare_exchange(self,outcome,kind):
        self.start()
        self.probe(outcome)
        local=self.manager.backend.local
        raw=local._http
        calls=[]
        captured=[]
        def record(method,path,headers,body=None,binary=False):
            self.assertTrue(headers["Authorization"].startswith("Bearer test_"))
            self.assertNotIn("X-Test-Key",headers)
            res=raw(method,path,headers,body,binary)
            calls.append(((method,path,body),res))
            return res
        local._http=record
        expected=local.mollie_client("Nord").reconcile(self.order,self.pid)
        class HTTPS:
            def __init__(self,*args,**kwargs):pass
            def request(self,method,path,body,headers):
                if headers["Authorization"]!="Bearer "+MOLLIE:raise AssertionError()
                captured.append((method,path,body))
            def getresponse(self):
                code,obj,_=calls[len(captured)-1][1]
                return FakeReply(code,json.dumps(obj).encode(),**{"Content-Type":"application/hal+json"})
            def close(self):pass
        with replace(partner_profile.http.client,"HTTPSConnection",HTTPS):
            bound=api.Client(partner_profile.HTTPS("mollie",MOLLIE))
            self.assertEqual(bound.reconcile(self.order,self.pid),expected)
        self.assertEqual(len(captured),3)
        self.assertEqual([x[0] for x in calls],captured)
        self.assertTrue(captured[1][1].endswith("/"+kind))
        self.assertTrue(captured[2][1].startswith(captured[1][1]+"/"))

    def test_local_partial_chargeback_and_release_after_restart(self):
        self.start("paypal")
        self.assertTrue(self.attempt()["canCorrect"])
        initial=self.call()["finance"]["summary"]["paypal"]
        records=self.call("finance.export")["balance"]
        for amount in (True,0,991,1.5,"1.50",None):
            self.assertRaises(AppError,self.call,"finance.probe",attempt_id=self.aid,result="returned",amount=amount)
        self.assertEqual(self.call("finance.probe",attempt_id=self.aid,result="returned",amount="301")["status"],"paid")
        self.assertEqual(self.invoice()["open"],301)
        self.assertEqual(self.call()["finance"]["summary"]["paypal"],initial-301)
        self.assertEqual(self.call("finance.export")["balance"],records+301)
        self.assertTrue(self.attempt()["canReverse"])
        self.assertFalse(self.attempt()["canCorrect"])
        self.assertRaises(AppError,self.probe,"returned")
        self.manager.backend.close()
        self.launch()
        self.assertEqual(self.manager.receive("Nord",self.pid),200)
        self.assertEqual(self.probe("reversed"),"paid")
        self.assertFalse(self.attempt()["canReverse"])
        self.assertFalse(self.attempt()["canCorrect"])
        self.assertEqual(self.call("finance.export")["balance"],records)
        self.assertEqual(self.call()["finance"]["summary"]["paypal"],initial)
        self.assertEqual(self.ledger(),[-990,301,-301])
        self.assertRaises(AppError,self.probe,"reversed")
        self.assertTrue(self.call("access.issue",contract_id=7)["token"])

    def test_partial_refund_stays_in_review_on_duplicate(self):
        self.start()
        self.call("finance.probe",attempt_id=self.aid,result="refunded",amount=125)
        self.assertEqual(self.invoice()["open"],125)
        self.assertEqual(self.invoice()["paid"],865)
        self.assertTrue(self.invoice()["review"])
        self.assertFalse(self.attempt()["canReverse"])
        self.assertFalse(self.attempt()["canCorrect"])
        self.assertRaises(AppError,self.probe,"reversed")
        self.assertEqual(self.manager.receive("Nord",self.pid),200)
        self.assertEqual(self.ledger(),[-990,125])

    def test_new_refund_waits_for_second_attempt_reconciliation_remains_available(self):
        self.aid=self.pay(amount=351)["attempt_id"]
        self.probe("paid")
        other=self.pay(amount=639,request_id="rest")["attempt_id"]
        with self.assertRaises(AppError) as error:
            self.probe("refunded")
        self.assertEqual(error.exception.code,"PAYMENT_BUSY")
        self.assertEqual(self.call("finance.refresh",attempt_id=self.aid)["status"],"paid")
        self.assertEqual(self.ledger(),[-351])
        self.call("finance.probe",attempt_id=other,result="failed")
        self.assertEqual(self.probe("refunded"),"refunded")
        self.assertEqual(self.call("finance.refresh",attempt_id=self.aid)["status"],"refunded")
        self.assertEqual(self.ledger(),[-351,351])

    def test_full_reversal_after_replacement_payment_creates_credit_for_review(self):
        self.start()
        self.probe("returned")
        self.call("finance.release",invoice_id=self.bill())
        second=self.pay(request_id="replacement")["attempt_id"]
        self.call("finance.probe",attempt_id=second,result="paid")
        self.assertEqual(self.probe("reversed"),"paid")
        self.assertEqual(self.invoice()["refund"],990)
        self.assertTrue(self.invoice()["review"])
        self.assertEqual(self.ledger(),[-990,990,-990])

    def test_reversal_arrived_before_first_notification_is_net_zero(self):
        self.start(settle=False)
        self.fake_api(self.manager.backend.pay["Nord"],amount=290,reversed_at="2026-03-26T14:00:30Z")
        self.assertEqual(self.manager.receive("Nord",self.pid),200)
        self.assertEqual(self.invoice()["paid"],990)
        self.assertEqual(self.ledger(),[-990,290,-290])
        self.fake_api(self.manager.backend.pay["Nord"],amount=290)
        self.assertEqual(self.manager.receive("Nord",self.pid),503)
        self.assertEqual(self.invoice()["paid"],990)
        self.assertEqual(self.ledger(),[-990,290,-290])

    def test_second_payment_after_reversal_cannot_hide_credit(self):
        self.start()
        self.probe("returned")
        self.call("finance.release",invoice_id=self.bill())
        second=self.pay(request_id="replacement")["attempt_id"]
        self.assertEqual(self.probe("reversed"),"paid")
        self.call("finance.probe",attempt_id=second,result="paid")
        self.assertEqual(self.invoice()["refund"],990)
        self.assertTrue(self.invoice()["review"])

    def test_two_partial_payments_cannot_clear_each_others_review(self):
        self.aid=self.pay(amount=600)["attempt_id"]
        self.probe("paid")
        other=self.pay(amount=390,request_id="rest")["attempt_id"]
        self.call("finance.probe",attempt_id=other,result="paid")
        self.call("finance.probe",attempt_id=other,result="refunded",amount=130)
        self.probe("returned")
        self.assertEqual(self.invoice()["paid"],260)
        self.probe("reversed")
        self.assertTrue(self.invoice()["review"])
        self.assertEqual(self.invoice()["open"],130)

    def test_provider_reusing_id_cannot_bind_two_orders(self):
        self.aid=self.pay(amount=600)["attempt_id"]
        self.probe("paid")
        with closing(connect(self.path)) as db:
            pid=self.manager._identity(db,self.aid)
        local=self.manager.backend.pay["Nord"]
        def duplicate(method,path,headers,body):
            return 201,payment(id=pid,amount=body["amount"],metadata=body["metadata"]),False
        local.request=duplicate
        result=self.pay(amount=390,request_id="rest")
        self.assertEqual(result["status"],"unknown")
        with closing(connect(self.path)) as db:
            self.assertIsNone(self.manager._identity(db,result["attempt_id"]))
        self.assertEqual(self.invoice()["paid"],600)
