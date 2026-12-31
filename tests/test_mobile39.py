"""HTTP-Abnahme der zwei Ursprünge, Sitzungsgrenzen und Kalenderdatei."""
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import unittest

from app import diagnostics
from app.common import sim_time
from app.member_calendar import _fold, _text
from app.server import build
from scripts.generationstest import API
from scripts.mitgliedsprobe38 import SITE, account
from scripts.mobileprobe39 import Phone, pair, request


class Mobile(unittest.TestCase):
    def setUp(self):
        directory=TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        # Beim Anlegen und beim Abrufen gilt derselbe Vertragstag.
        at="2026-12-27T09:00"
        with sim_time(at):
            self.server=s=build(Path(directory.name)/"Probe.sqlite3")
        self.addCleanup(s.server_close)
        self.time=4.
        s.pairing.clock=lambda:self.time
        original=s.service.request
        def fixed(session,op,data,**checks):
            with sim_time(at):
                return original(session,op,data,**checks)
        s.service.request=fixed
        worker=threading.Thread(target=s.serve_forever,args=(.05,),daemon=True)
        worker.start()
        self.addCleanup(worker.join)
        self.addCleanup(s.shutdown)
        self.admin=API(s.server_port,s.secret,"Test")
        self.admin.login()
        self.a=account(self.admin,"mitglied")
        self.b=account(self.admin,"gast")
        self.grant=pair(self.a,"A-396251")
        self.url=self.grant["url"]

    def link(self,grant):
        return request(self.url,"/v1/link",json.dumps(dict(code=grant["code"])))[0]

    def test_isolated_static_and_protocol(self):
        status,body,h=request(self.url,"/")
        self.assertIn(b'data-mobile="1"',body)
        self.assertEqual((status,h["Cache-Control"]),(200,"no-store"))
        self.assertNotIn("Access-Control-Allow-Origin",h)
        self.assertNotIn(self.server.secret.encode(),body)
        for file in ("index.html","main.js","devices.js","sim/index.html","../index.html"):
            self.assertEqual(request(self.url,"/static/"+file)[0],404)
        for op in ("/api","/labor/terminal","/v1/backup","/v1/ops.view","/v1/scan","/v1/finance.pay","/v1/link.status"):
            self.assertEqual(request(self.url,op,"{}")[0],404)
        self.assertEqual(request(self.url,"/v1/home","{}")[0],401)

    def test_origin_header_format_and_size(self):
        for headers,code in (({"Origin":self.admin.origin},403),({"Host":"unknown"},403),
                             ({"X-Session":"other"},403),({"X-Start":"other"},403),
                             ({"Content-Type":"text/plain"},415)):
            self.assertEqual(request(self.url,"/v1/link","{}",headers=headers)[0],code)
        for body,status in [('{"code":"x","code":"y"}',400),('x'*32769,413),('[]',400)]:
            self.assertEqual(request(self.url,"/v1/link",body)[0],status)

    def test_one_code_once_in_parallel(self):
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(self.link,[self.grant]*2)),[200,400])
        self.assertEqual(self.link(self.grant),400)

    def test_expired_code_and_device(self):
        self.time+=180
        self.assertEqual(self.link(self.grant),400)
        p=Phone(pair(self.a,"Mobil"))
        for _ in range(5):
            self.time+=700
            p.call("home")
        self.time+=99
        p.call("home")
        self.time+=1
        p.call("home",status=401)

    def test_app_idle_limit_and_reconnect(self):
        p=Phone(self.grant)
        self.time+=899
        p.call("home")
        self.time+=899
        items=self.a.call("devices.account",_site=SITE)["items"]
        self.assertEqual([row["ttl"] for row in items],[1])
        self.time+=1
        p.call("home",status=401)
        self.assertEqual(self.a.call("devices.account",_site=SITE)["items"],[])
        Phone(pair(self.a,"Neu")).call("home")

    def test_replacement_and_throttling(self):
        grant=pair(self.a,"Handy")
        self.assertEqual(self.link(self.grant),400)
        for _ in range(4):self.assertEqual(self.link(dict(code="X")),400)
        self.assertEqual(self.link(grant),429)
        self.time+=60
        self.assertEqual(self.link(grant),200)

    def test_forget_pending_and_all(self):
        p=Phone(self.grant)
        q=Phone(pair(self.a,"B"))
        unused=pair(self.a,"C")
        result=self.a.call("devices.revoke",_site=SITE,id="all")
        self.assertEqual(result["items"],[])
        for device in (p,q):device.call("home",status=401)
        self.assertEqual(self.link(unused),400)

    def test_separate_parent_and_device_logouts(self):
        p=Phone(self.grant)
        q=Phone(pair(self.a,"B"))
        other=Phone(pair(self.b,"C"))
        p.call("logout")
        p.call("home",status=401)
        q.call("home")
        self.a.call("logout")
        q.call("home",status=401)
        other.call("home")

    def test_revoke_target_is_scoped_to_issuer(self):
        p=Phone(self.grant)
        ref=self.grant["items"][0]["id"]
        self.b.call("devices.revoke",_site=SITE,id=ref)
        p.call("home")
        for _ in range(2):self.a.call("devices.revoke",_site=SITE,id=ref)
        p.call("home",status=401)
        self.assertEqual(self.b.call("devices.list",_site=SITE)["items"],[])

    def test_manager_rights_and_location_are_checked(self):
        self.admin.call("devices.pair",label="X",_site=SITE,expect=(403,))
        self.a.call("devices.list",_site="Sued",expect=(403,))
        self.a.call("devices.pair",_site=SITE,label="<>",expect=(400,))
        self.a.call("devices.pair",_site=SITE,label="Gerät",member_id=2,expect=(400,))
        p=Phone(self.grant)
        for key in ("member_id","_site","user","_adapter","role","session","site"):
            p.call("home",status=400,**{key:"andere"})
        p.call("home",version=2,status=400)
        p.call("ticket",contract_id=1,clock="01:23",status=400)

    def test_sued(self):
        who=self.b.call("register",site="Sued",login="team2-member",name="Ari Mustertest",
                        email="ari39@example.invalid",password="Test fuer lokal 39000",
                        birth="1991-04-04",consent="yes")
        self.b.headers["X-Session"]=who["session"]
        q=Phone(self.b.call("devices.pair",label="Zwei",_site="Sued"))
        self.assertEqual(q.call("home")["site"],"Sued")
        q.call("ticket",contract_id=1,status=400)
        q.call("message",request_id="message-own",subject="Test",body="Prüfung",topic="other")
        self.assertFalse(Phone(self.grant).call("inbox")["items"])

    def test_parent_session_is_revalidated(self):
        p=Phone(self.grant)
        grant=pair(self.a,"Test")
        self.server.service.sessions.pop(self.a.headers["X-Session"])
        p.call("home",status=401)
        self.assertEqual(self.link(grant),401)

    def test_limit_no_code_or_parent_session_in_list_or_diagnostics(self):
        p=Phone(self.grant)
        for _ in range(4):Phone(pair(self.a,"Probe"))
        self.a.call("devices.pair",label="Nr 6",_site=SITE,expect=(400,))
        raw=json.dumps(self.a.call("devices.list",_site=SITE)).encode()
        log=diagnostics.store_path(self.server.service.path).read_bytes()
        for value in (self.grant["code"],p.key,self.a.headers["X-Session"],self.server.secret):
            self.assertNotIn(value.encode(),raw+log)
        self.assertNotIn(b"A-396251",log)

    def test_local_app_expiry_before_commit_rolls_back_course_and_receipt(self):
        from tests.ersatz import substitute
        p=Phone(self.grant)
        self.admin.call("studio.course",_site=SITE,starts="2027-07-12T12:15",kind="Kurs",
                        capacity=1,title="Zeitgrenze",coach="Test")
        course=next(x for x in p.call("home")["courses"] if x["title"]=="Zeitgrenze")
        original=self.server.service.dispatch
        def at_deadline(db,ctx,op,d):
            value=original(db,ctx,op,d)
            if op=="member.booking":
                self.time+=900
            return value
        params=dict(id=course["id"],revision=course["revision"],request_id="lokal-343-test",intent="book")
        with substitute(self.server.service,"dispatch",at_deadline):
            p.call("booking",status=401,**params)
        self.assertEqual(self.a.call("devices.account",_site=SITE)["items"],[])
        new=Phone(pair(self.a,"Neu"))
        self.assertEqual(new.call("receipt",request_id=params["request_id"])["status"],"unconfirmed")
        self.assertEqual(new.course(course["id"])["revision"],course["revision"])
        new.call("booking",**params)
        self.assertEqual(new.course(course["id"])["position"],1)

    def test_calendar_booking_only_and_summer_offset(self):
        p=Phone(self.grant)
        title="Yoga, Mittag; Süd"
        self.admin.call("studio.course",_site=SITE,starts="2027-07-12T12:15",kind="Kurs",
                        capacity=1,title=title,coach="Test")
        course=next(x for x in p.call("home")["courses"] if x["title"]==title)
        cid=course["id"]
        p.call("calendar",status=400,id=cid,revision=course["revision"])
        booked=p.call("booking",id=cid,revision=course["revision"],request_id="kalender-39",intent="book")
        p.call("calendar",status=400,id=cid,revision=course["revision"])
        entry=dict(id=cid,revision=booked["revision"])
        text=p.call("calendar",**entry)["content"]
        self.assertIn("DTSTART:20270712T101500Z\r\n",text)
        self.assertIn("SUMMARY:Yoga\\, Mittag\\; Süd\r\n",text)
        self.assertTrue(text.endswith("END:VCALENDAR\r\n"))
        other=Phone(pair(self.b,"Test B"))
        other.call("calendar",status=400,**entry)
        p.call("booking",intent="cancel",request_id="absage-39",**entry)
        p.call("calendar",status=400,**entry)

    def test_calendar_encoding(self):
        raw=_text("Yoga\r\nBEGIN:VEVENT,;\\🦊"+"Ö"*200)
        data=_fold("SUMMARY:"+raw)
        self.assertTrue(all(len(line.encode())<=75 for line in data.split("\r\n")))
        self.assertEqual(data.replace("\r\n ",""),"SUMMARY:"+raw)
        self.assertNotIn("\n",raw)
        self.assertIn("\\nBEGIN",raw)
