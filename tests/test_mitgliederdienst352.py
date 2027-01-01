"""Mitgliederdienst ausschließlich auf Loopback mit getrennten, temporären Testdaten."""
from contextlib import closing, redirect_stdout
from http.client import HTTPSConnection
from io import BytesIO, StringIO
import json
from pathlib import Path
import ssl
from types import SimpleNamespace
import unittest

from app.common import AppError, SITES
from scripts import mitgliederdienst352 as profile, teamprofil316
from tests.ersatz import substitute


class Configuration(unittest.TestCase):
    def test_strict_separation_before_any_start(self):
        def unexpected(*args):
            self.fail("Kein Listener bei unvollständiger Einrichtung")
        valid = dict(profile.PROFILE)
        profile.validate(valid)
        cases = [{k:v for k,v in valid.items() if k != name} for name in valid]
        cases += [dict(valid, **changed) for changed in (
            dict(service="manager"), dict(service="labor"), dict(simulator=True), dict(admin=True),
            dict(assets=[]), dict(storage="existing"), dict(port=False), dict(host="::1"),
            dict(port=18737), dict(identity="optional"), dict(workers=5), dict(requestBytes=32769),
        )]
        with substitute(profile, "MemberWindow", unexpected), substitute(profile, "identity", unexpected):
            for i, settings in enumerate(cases):
                with self.subTest(case=i), self.assertRaises(AppError), profile.serve(settings):
                    self.fail("Unzulässiges Profil angenommen")

    def test_no_fallback_without_identity(self):
        def missing(*args):
            raise OSError()
        def unexpected(*args):
            self.fail("Listener trotz fehlender Identität")
        with substitute(profile, "MemberWindow", unexpected), substitute(profile, "identity", missing):
            with self.assertRaises(OSError), profile.serve(dict(profile.PROFILE)):
                self.fail("Dienst ohne Serveridentität gestartet")

    def test_preflight_rejects_mixed_ambiguous_or_large_input_without_echo(self):
        body = json.dumps(dict(profile.PROFILE)).encode()
        for data in (body[:-1] + b',"service":"members"}', body + b" " * 4096,
                     body[:-1] + b',"manager":"vertraulich"}', b"{}"):
            result = StringIO()
            source = SimpleNamespace(buffer=BytesIO(data))
            with substitute(profile.sys, "stdin", source), redirect_stdout(result):
                self.assertEqual(profile.main(["--check", "--stdin"]), 1)
            self.assertNotIn("vertraulich", result.getvalue())

    def test_contract_and_limits(self):
        root = Path(__file__).resolve().parents[1]
        api = json.loads((root / "docs/Mitglieder-App.openapi.json").read_bytes())
        allowed = {"/v1/" + k for k in ("signin", "home", "booking", "receipt", "privacy", "logout")}
        self.assertEqual(set(profile.ROUTES), allowed)
        for path in allowed:
            self.assertIn("post", api["paths"][path])
        self.assertEqual(profile.MemberWindow.workers, 4)
        self.assertEqual(profile.MemberHandler.timeout, 8)
        self.assertFalse(profile.MemberWindow.daemon_threads)


@unittest.skipUnless(teamprofil316.native_supported() or teamprofil316.executable(),
                     "Testidentität benötigt OpenSSL oder die portable Windows-Laufzeit")
class LocalProfile(unittest.TestCase):
    def request(self, device, path, body=None, *, status=200, token="", headers=None):
        values = {"Origin": f"https://127.0.0.1:{device.port}", "Content-Type": "application/json"}
        if token:
            values["X-Device"] = token
        if headers:
            values.update(headers)
        with closing(HTTPSConnection("127.0.0.1", device.port, context=device.context, timeout=10)) as conn:
            conn.connect()
            self.assertEqual(conn.sock.version(), "TLSv1.3")
            payload = body if body is None or isinstance(body, bytes) else json.dumps(body).encode()
            conn.request("GET" if body is None else "POST", path, payload, values)
            response = conn.getresponse()
            self.assertEqual(response.status, status, path)
            self.assertEqual(response.headers.get_content_type(), "application/json")
            return json.loads(response.read())

    def test_preflight_has_no_listener(self):
        def unexpected(*args):
            self.fail("Vorprüfung darf keinen Dienst starten")
        result = StringIO()
        with substitute(profile, "MemberWindow", unexpected), redirect_stdout(result):
            self.assertEqual(profile.main(["--check"]), 0)
        self.assertEqual(json.loads(result.getvalue()), dict(
            profile=profile.PROFILE["format"], routes=sorted(profile.ROUTES), listener=False))

    def test_members_only_no_management_or_lab(self):
        with profile.serve(dict(profile.PROFILE)) as device:
            self.assertTrue(device.context.check_hostname)
            self.assertEqual(device.context.verify_mode, ssl.CERT_REQUIRED)
            for path in ("/", "/mitglied", "/spiel", "/static/main.js"):
                self.request(device, path, status=404)
            for path in ("/api", "/api/v1", "/labor/test", "/twin/v1/events", "/v1/link",
                         "/v1/register", "/v1/ticket", "/v1/message"):
                self.request(device, path, {}, status=404)
            self.request(device, "/v1/home", {"version": 1}, status=401)
            self.request(device, "/v1/home", {"version": 1, "site": "Sued"}, status=400)
            self.request(device, "/v1/home", {"version": 1}, headers={"X-Start": "test"}, status=403)
            limit = profile.PROFILE["requestBytes"]
            self.request(device, "/v1/home", b'{"version":1}'.ljust(limit), status=401)
            # Über der Grenze antwortet der Server schon nach dem Header.
            # Einen parallelen Schreibversuch auf den geschlossenen Kanal vermeiden.
            self.request(device, "/v1/home", b"", headers={"Content-Length":str(limit+1)}, status=413)

    def test_both_sites_receipt_duplicate_logout_and_restart(self):
        previous = {}
        with profile.serve(dict(profile.PROFILE)) as device:
            for site in SITES:
                login = self.request(device, "/v1/signin", device.accounts[site])
                self.assertEqual(set(login), {"device", "ttl"})
                token = login["device"]
                def call(action, **data):
                    return self.request(device, "/v1/" + action, dict(version=1, **data), token=token)
                home = call("home")
                self.assertEqual(home["site"], site)
                self.assertIn("request", call("privacy"))
                course = next(c for c in home["courses"] if not c["position"] and c["booked"] < c["capacity"])
                rid = "mitgliederdienst-352-buchung"
                self.assertEqual(call("receipt", request_id=rid)["status"], "unconfirmed")
                booking = dict(id=course["id"], intent="book", revision=course["revision"], request_id=rid)
                self.assertFalse(call("booking", **booking).get("duplicate", False))
                self.assertTrue(call("booking", **booking)["duplicate"])
                self.assertEqual(call("receipt", request_id=rid)["status"], "confirmed")
                self.request(device, "/v1/logout", {}, token=token)
                self.request(device, "/v1/home", {"version":1}, token=token, status=401)
                previous[site] = self.request(device, "/v1/signin", device.accounts[site])["device"]
            issuer = device.context.shapemygym_root
        with profile.serve(dict(profile.PROFILE)) as fresh:
            self.assertNotEqual(fresh.context.shapemygym_root, issuer)
            for site in SITES:
                self.request(fresh, "/v1/home", {"version":1}, token=previous[site], status=401)
                token = self.request(fresh, "/v1/signin", fresh.accounts[site])["device"]
                receipt = self.request(fresh, "/v1/receipt", {"version":1, "request_id":rid}, token=token)
                self.assertEqual(receipt["status"], "unconfirmed")
