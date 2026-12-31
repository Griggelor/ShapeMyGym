"""Abgrenzung der direkten Mitgliedersitzung. Echtes TLS separat mit scripts/pilotprobe311.py."""
import json
from contextlib import redirect_stdout
from io import StringIO
from types import SimpleNamespace
import unittest

from app import diagnostics,mobile
from app.common import AppError
from app.errors import SessionExpired
from scripts import mobile_assets311 as package
from scripts.mobileprobe39 import request
from scripts.pilotprobe311 import profile,portal
from tests import test_mobile39


class Direct(unittest.TestCase):
    def setUp(self):
        test_mobile39.Mobile.setUp(self)
        self.pair=self.server.pairing
        self.user=portal(self.admin,"Nord",True)
        self.creds=profile("Nord")
        self.service=self.server.service
        # Fiktives Listener-Objekt nur für interne Unit-Tests, keine HTTP-Verbindungen.
        self.direct=mobile.Pairing(self.server,clock=lambda:self.time)
        self.direct.http=SimpleNamespace(tls=True,origin="https://127.0.0.1:1024")

    def signin(self,**changes):
        return self.direct.call("","devices.signin",dict(self.creds,**changes))["device"]

    def control(self,name="account",**data):
        return self.direct.control(self.user.headers["X-Session"],"devices."+name,dict(_site="Nord",**data))

    def test_http_and_control_isolation(self):
        grant=self.user.call("devices.open",_site="Nord")
        self.assertNotIn("code",grant)
        self.assertEqual(grant["url"],self.url)
        self.assertEqual(request(self.url,"/v1/signin","{}")[0],403)
        self.assertRaises(AppError,self.pair.call,"","devices.signin",{})
        self.admin.call("devices.open",_site="Nord",expect=(403,))
        self.admin.call("login",login="admin",_member_login=True,expect=(400,))

    def test_direct_is_independent_and_released(self):
        before=set(self.service.sessions)
        key=self.signin()
        token,=set(self.service.sessions)-before
        self.assertNotEqual(token,key)
        self.assertNotIn(key,str(self.direct.devices))
        self.assertFalse(self.control()["items"][0]["current"])
        self.assertEqual(self.control("list")["items"],[])
        self.user.call("logout")
        self.assertEqual(self.direct.call(key,"member.home",dict(version=1))["firstName"],"Test")
        self.direct.call(key,"devices.logout",{})
        self.assertNotIn(token,self.service.sessions)
        self.assertRaises(SessionExpired,self.direct.call,key,"member.home",dict(version=1))

    def test_expiry_retires_parent(self):
        before=set(self.service.sessions)
        key=self.signin()
        self.time+=3600
        self.assertRaises(SessionExpired,self.direct.call,key,"member.privacy",dict(version=1))
        self.assertEqual(set(self.service.sessions),before)

    def test_one_account_limit_includes_codes(self):
        self.control("pair",label="Offen")
        for _ in range(4):self.signin()
        before=set(self.service.sessions)
        self.assertRaises(AppError,self.signin)
        self.assertEqual(set(self.service.sessions),before)
        self.assertEqual(len(self.control()["items"]),5)

    def test_account_revoke_and_duplicate(self):
        before=set(self.service.sessions)
        self.signin()
        self.control("pair",label="Offen")
        d=dict(id="all",confirmed=True,request_id="direkt-sperrung")
        self.assertEqual(self.control("block",**d)["items"],[])
        self.assertEqual(set(self.service.sessions),before)
        key=self.signin()
        self.assertTrue(self.control("block",**d)["duplicate"])
        self.direct.call(key,"member.home",dict(version=1))

    def test_invalid_identity_is_rejected(self):
        before=set(self.service.sessions)
        for k in ("admin","mitglied","gast","unbekannt"):
            with self.assertRaises(AppError) as err:self.signin(login=k)
            self.assertEqual(err.exception.code,"INVALID_LOGIN")
        for d in (dict(password=""),dict(label="   "),dict(label=2),dict(site="Nord"),
                  dict(login=" Test "),dict(password="b"*257),dict(role="member"),dict(version=1)):
            self.assertRaises(AppError,self.signin,**d)
        self.assertEqual(set(self.service.sessions),before)
        self.assertFalse(self.control()["items"])

    def test_login_throttle(self):
        for _ in range(10):self.assertRaises(AppError,self.signin,password="andere")
        with self.assertRaises(AppError) as err:self.signin()
        self.assertEqual(err.exception.status,429)

    def test_drop_even_if_parent_disconnected(self):
        key=self.signin()
        original=self.service.request
        def detached(session,op,d):
            if op=="logout":raise ConnectionError()
            return original(session,op,d)
        self.service.request=detached
        self.direct.call(key,"devices.logout",{})
        self.assertRaises(SessionExpired,self.direct.call,key,"member.home",dict(version=1))

    def test_signin_fields_absent_from_logs(self):
        for value in self.creds.values():
            self.assertNotIn(value.encode(),diagnostics.store_path(self.service.path).read_bytes())


class Demo(unittest.TestCase):
    def test_assets_reproducible(self):
        with redirect_stdout(StringIO()):package.sync(check=True)

    def test_sample(self):
        fixture=package.sample()
        self.assertTrue(fixture["home"]["courses"][0]["position"])
        self.assertEqual(sum(len(x["history"]) for x in fixture["workouts"].values()),12)
        for days in ("7","28","84"):
            data=fixture["trends"][days]
            self.assertEqual(len(data["first"]["daily"]),int(days))
            for exercise in data["first"]["exercises"]:
                self.assertEqual(data[exercise["key"]]["selected"],exercise["key"])
        for name in ('"device":','"password":','"session":','"email":','"qr":'):
            self.assertNotIn(name,json.dumps(fixture))

    def test_bundled_member_only(self):
        files=package.assets()
        self.assertNotIn(b"BarcodeDetector",files["static/access.js"])
        self.assertIn(b"function matrix",files["static/access.js"])
        self.assertIn(b"connect-src 'none'",files["index.html"])
        self.assertNotIn(b'https://',files["index.html"])
        definition=json.loads((package.ROOT/"docs/Mitglieder-App.openapi.json").read_bytes())
        js=files["static/native311.js"].decode()
        routes=js.split("const allowed=new Set('")[1].split("'")[0].split()
        self.assertEqual(set(routes),{path.split("/")[-1] for path in definition["paths"]})
        self.assertEqual(len(routes),18)
