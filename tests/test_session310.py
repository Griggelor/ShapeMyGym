"""Fach- und HTTP-Tests für App-Quittung, Geräteverlust und Vertragsabgleich."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing,contextmanager
from pathlib import Path
import json
import os
import unittest

from app import diagnostics, mobile
from app.db import connect
from app.common import AppError
from scripts.mitgliedsprobe38 import SITE, account
from scripts.mobileprobe39 import Phone, pair
from tests import test_mobile39


@contextmanager
def temporary_config(args):
    names=("SHAPEMYGYM_APP_CERT","SHAPEMYGYM_APP_KEY")
    old={key:os.environ[key] for key in names if key in os.environ}
    try:
        for key in names:os.environ.pop(key,None)
        os.environ.update(args)
        yield
    finally:
        for key in names:os.environ.pop(key,None)
        os.environ.update(old)


class Session(unittest.TestCase):
    def setUp(self):
        test_mobile39.Mobile.setUp(self)
        self.p=Phone(self.grant)
        self.other=account(self.admin,"mitglied")

    def block(self,portal=None,**overrides):
        args=dict(id="all",confirmed=True,request_id="app310-sperre",_site=SITE)
        args.update(overrides)
        return (portal or self.other).call("devices.block",**args)

    def test_account_views_and_specific_block(self):
        q=Phone(pair(self.other,"Ersatzgerät"))
        self.assertEqual(len(self.other.call("devices.list",_site=SITE)["items"]),1)
        items=self.other.call("devices.account",_site=SITE)["items"]
        self.assertEqual(sorted(x["current"] for x in items),[False,True])
        self.assertTrue(all(set(x)=={"id","label","pending","ttl","current"} for x in items))
        ref=self.grant["items"][0]["id"]
        self.b.call("devices.block",_site=SITE,id=ref)
        self.p.call("home")
        self.other.call("devices.block",_site=SITE,id=ref)
        self.p.call("home",status=401)
        q.call("home")

    def test_loss_invalidates_all_codes_across_logins(self):
        pending=pair(self.other,"Offen")
        guest=Phone(pair(self.b,"Anderes Konto"))
        result=self.block()
        self.assertEqual(result["items"],[])
        self.p.call("home",status=401)
        self.assertEqual(test_mobile39.Mobile.link(self,pending),400)
        guest.call("home")
        self.assertTrue(self.other.call("member.home",_site=SITE,version=1))

    def test_ticket_recall_is_scoped_and_repeat_safe(self):
        issued=self.a.call("access.issue",contract_id=1,_site=SITE)
        for ref,cid in (("x",5),("y",1)):
            with closing(connect(self.server.service.path)) as db:
                db.execute("INSERT INTO access_tickets(digest,site,contract_id,issued,expires,used) VALUES(?,?,?,?,?,?)",
                           (ref,SITE,cid,issued["expires"]-60,issued["expires"],int(ref=="y")))
                db.commit()
        self.assertEqual(self.block()["tickets"],1)
        q=Phone(pair(self.other,"Danach"))
        q.call("ticket",contract_id=1)
        self.assertTrue(self.block()["duplicate"])
        q.call("home")
        with closing(connect(self.server.service.path)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM access_tickets").fetchone()[0],3)
        self.assertEqual(self.admin.call("access.scan",token=issued["token"],_site=SITE)["decision"],"denied")

    def test_scope_and_explicit_confirmation(self):
        for d in (dict(confirmed=1),dict(confirmed=False),dict(request_id="x"),dict(site="Sued"),
                  dict(id=1),dict(role="admin"),dict(request_id=None)):
            self.block(expect=(400,),**d)
        self.block(_site="Sued",expect=(403,))
        self.block(self.admin,expect=(403,))
        self.admin.call("devices.account",_site=SITE,expect=(403,))
        self.p.call("home")

    def test_limit_counts_open_grants_across_portal_sessions(self):
        for i in range(3):Phone(pair(self.a,"A"+str(i)))
        pair(self.other,"Letzter Code")
        self.a.call("devices.pair",_site=SITE,label="Zuviel",expect=(400,))
        Phone(pair(self.other,"Ersetzen"))
        self.assertEqual(len(self.a.call("devices.account",_site=SITE)["items"]),5)

    def test_receipt_not_shared(self):
        request_id="msg-310-ack"
        body=dict(topic="device",subject="Test",body="Meldung",request_id=request_id)
        self.assertEqual(self.p.call("receipt",request_id=request_id)["status"],"unconfirmed")
        self.p.call("message",**body)
        self.assertEqual(self.p.call("receipt",request_id=request_id),dict(version=1,status="confirmed"))
        self.assertEqual(self.other.call("member.receipt",version=1,request_id=request_id,_site=SITE)["status"],"confirmed")
        self.assertEqual(self.b.call("member.receipt",version=1,request_id=request_id,_site=SITE)["status"],"unconfirmed")
        self.admin.call("member.receipt",version=1,request_id=request_id,_site=SITE,expect=(403,))
        self.p.call("message",**dict(body,body="Änderung"),status=400)
        self.assertTrue(self.p.call("message",**body)["duplicate"])
        self.assertEqual(len(self.p.call("inbox")["items"]),1)

    def test_receipt_parallel_retry_and_workout(self):
        data=dict(step="start",revision=0,request_id="training-310-start")
        with ThreadPoolExecutor(2) as pool:
            result=list(pool.map(lambda p:p.call("logWorkout",**data),[self.p,Phone(pair(self.other,"Zwei"))]))
        self.assertEqual(sum(bool(x.get("duplicate")) for x in result),1)
        self.assertEqual(self.p.call("receipt",request_id=data["request_id"])["status"],"confirmed")
        self.assertEqual(self.p.call("workout")["revision"],1)
        self.assertEqual(len(self.p.call("progress",days=7)["daily"]),7)
        self.p.call("logWorkout",status=400,step="start",revision=0,request_id="neuer-start")
        self.assertEqual(self.p.call("receipt",request_id="neuer-start")["status"],"unconfirmed")

    def test_mobile_boundary(self):
        for op in ("lockTickets","binding","devices.account","devices.block","ops.serviceLink","manager","access.scan"):
            self.p.call(op,status=404)
        for bad in (dict(version=True),dict(request_id=1234),dict(version=2),dict(user="mitglied"),dict(id=1),dict(request_id="a"*101)):
            self.p.call("receipt",status=400,**dict({"request_id":"test-310"},**bad))
        self.p.call("receipt",status=400)

    def test_diagnostics_contain_no_identifiers_or_content(self):
        rid="private-ack-310-XY"
        self.p.call("message",topic="other",subject="Thema",body="Meldung-private-Z987",request_id=rid)
        self.p.call("receipt",request_id=rid)
        self.block()
        log=diagnostics.store_path(self.server.service.path).read_bytes()
        for value in (rid,"Meldung-private-Z987",self.p.key,self.grant["items"][0]["id"]):
            self.assertNotIn(value.encode(),log)

    def test_openapi_routes_and_definitions(self):
        schema=json.loads((Path(__file__).resolve().parents[1]/"docs/Mitglieder-App.openapi.json").read_bytes())
        self.assertEqual(set(schema["paths"]),set(mobile.ROUTES))
        seen=set()
        def visit(item):
            if type(item) is list:
                for value in item:visit(value)
            if type(item) is not dict:return
            for key,value in item.items():
                if key=="$ref":
                    self.assertTrue(value.startswith("#/components/"))
                    cursor=schema
                    for part in value.split("/")[1:]:cursor=cursor[part]
                else:visit(value)
        visit(schema)
        for path,actions in schema["paths"].items():
            self.assertEqual(set(actions),{"post"})
            self.assertNotIn(actions["post"]["operationId"],seen)
            seen.add(actions["post"]["operationId"])
            if path in ("/v1/link","/v1/signin"):
                self.assertEqual(actions["post"].get("security"),[])
            else:
                self.assertEqual(actions["post"].get("security",schema["security"]),[{"DeviceKey":[]}])

    def test_invalid_tls_configuration_fails_closed(self):
        for args in ({"SHAPEMYGYM_APP_CERT":""},{"SHAPEMYGYM_APP_KEY":"test"},
                     {"SHAPEMYGYM_APP_CERT":__file__,"SHAPEMYGYM_APP_KEY":__file__}):
            with temporary_config(args):
                with self.assertRaises(AppError) as error:mobile._tls()
                self.assertNotIn(__file__,str(error.exception))
                self.assertIn("HTTPS",str(error.exception))
