"""Äußere Testprofile. Kein Test öffnet eine externe Verbindung oder liest echte Schlüssel."""
from contextlib import contextmanager
import http.client
import json
from pathlib import Path
import ssl
import tempfile
from types import SimpleNamespace
import unittest

from app import mollie_api, partner_profile as profile, wellpass_api
from app.common import AppError

try:
    from unittest.mock import patch
    replace = patch.object
except ModuleNotFoundError as error:
    # Die portable Standardbibliothek enthält unittest.mock ohne dessen asyncio.
    if error.name != "asyncio":
        raise

    @contextmanager
    def replace(obj, name, value):
        old = getattr(obj, name)
        setattr(obj, name, value)
        try:
            yield
        finally:
            setattr(obj, name, old)


MOLLIE = "test_" + "Z" * 30
WELLPASS = "FiktiverZugang-01"
KEY = {"Idempotency-Key": "pay-" + "7" * 64}
AUTH = {"x-api-key": WELLPASS}
PAYMENT = "/v2/payments/tr_Probe77"
ACCOUNTS = "/api/v2/accounts"
ADMISSION = ACCOUNTS + "/Test_7/admissions"
LOCAL = {"version":1, "mode":"local"}
PREFIX = "SHAPEMYGYM_NORD_"
ENV = {
    PREFIX+"MOLLIE_TEST_KEY": MOLLIE,
    PREFIX+"MOLLIE_REDIRECT_URL": "https://studio.example.org/zurueck",
    PREFIX+"MOLLIE_WEBHOOK_URL": "https://studio.example.org/eingang",
    PREFIX+"WELLPASS_TEST_KEY": WELLPASS,
    "SHAPEMYGYM_SUED_WELLPASS_TEST_KEY": "FiktiverZugang-02",
}


def sandbox():
    return dict(version=1, mode="sandbox",
                sites={"Nord":["mollie", "wellpass"], "Sued":["wellpass"]})


class FakeReply:
    def __init__(self, status=200, raw=b"{}", **headers):
        self.status = status
        self.raw = raw
        self.headers = {"Content-Type": "application/json", **headers}
        self.reads = []

    def getheader(self, name, default=None):
        return self.headers.get(name, default)

    def read(self, limit):
        self.reads.append(limit)
        return self.raw[:limit]


class FakeHTTPS:
    def __init__(self, reply, host, port, timeout, context):
        self.host, self.port, self.timeout, self.context = host, port, timeout, context
        self.reply = reply
        self.calls = []
        self.closed = False

    def request(self, method, path, body=None, headers=None):
        self.calls.append((method, path, body, headers))

    def getresponse(self):
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply

    def close(self):
        self.closed = True


class PartnerHTTPS(unittest.TestCase):
    def setUp(self):
        self.opened = []
        self.reply = FakeReply()
        self.env = ENV.copy()
        changes = (
            replace(http.client, "HTTPSConnection", self.connect),
            replace(profile, "os", SimpleNamespace(environ=self.env)),
        )
        for change in changes:
            change.__enter__()
            self.addCleanup(change.__exit__, None, None, None)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.path = self.folder/"profil.json"

    def connect(self, *args, **kwargs):
        link = FakeHTTPS(self.reply, *args, **kwargs)
        self.opened.append(link)
        return link

    def configure(self, data):
        self.path.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())
        return profile.settings(self.path)

    def clients(self, data=None):
        connections = profile.Connections(self.configure(data or sandbox()), self.folder)
        self.addCleanup(connections.close)
        return connections

    def test_settings_versions_duplicates_and_size(self):
        self.assertEqual(self.configure(LOCAL), LOCAL)
        self.assertEqual(self.configure(sandbox()), sandbox())
        self.path.unlink()
        with self.assertRaises(AppError):
            profile.settings(self.path)
        for data in (b'{"version":1,"mode":"local","mode":"sandbox"}',
                     b'{"mode":"local","version":1}'+b' '*8192,
                     b'\xff', None, [], {}, dict(LOCAL, version=True), dict(LOCAL, version=2),
                     dict(LOCAL, mode="live"), dict(LOCAL, url="https://api.mollie.com"),
                     dict(sandbox(), hosts={}), dict(sandbox(), apiKey=MOLLIE)):
            with self.assertRaises(AppError) as err:
                self.configure(data)
            self.assertEqual(err.exception.code, "START_MODE")
            self.assertNotIn(MOLLIE, str(err.exception))
        self.assertFalse(self.opened)
        self.assertEqual(profile.HOSTS, {"wellpass":"mms.api.ed.ts.egym.coffee", "mollie":"api.mollie.com"})

    def test_settings_sites_are_closed_lists(self):
        for sites in ({"Nord":["mollie"]}, {"Nord":[], "Sued":[]},
                      {"Nord":"mollie", "Sued":[]}, {"Nord":[{}], "Sued":[]},
                      {"Nord":["wellpass"]*2, "Sued":[]},
                      {"Nord":["epassi"], "Sued":[]},
                      {"Nord":[], "Sued":[], "Unbekannt":["mollie"]}):
            with self.assertRaises(AppError):
                self.configure(dict(sandbox(), sites=sites))
        self.assertFalse(self.opened)

    def test_site_credentials_and_control_are_separate(self):
        clients = self.clients()
        self.assertEqual(clients.status("Nord"), dict(mode="sandbox", mollie=True, wellpass=True))
        self.assertEqual(clients.status("Sued"), dict(mode="sandbox", mollie=False, wellpass=True))
        self.assertNotIn("Sued", clients.pay)
        self.assertIsNone(clients.local)
        with self.assertRaises(AppError) as err:
            clients.simulate_result("Nord", None, "paid")
        self.assertEqual(err.exception.status, 403)
        self.assertFalse(self.opened)
        self.reply = FakeReply(raw=b'{"firstAdmission":false}')
        for site in ("Nord", "Sued"):
            self.assertFalse(clients.visits[site].admission("Test_7"))
        self.assertEqual([x.calls[0][3]["x-api-key"] for x in self.opened],
                         [WELLPASS, self.env["SHAPEMYGYM_SUED_WELLPASS_TEST_KEY"]])
        self.assertFalse((self.folder/"partner.sqlite3").exists())

    def test_local_has_no_external_transport_or_environment_requirement(self):
        self.env.clear()
        clients = self.clients(LOCAL)
        self.assertEqual(clients.status("Nord"), dict(mode="local", mollie=True, wellpass=True))
        self.assertEqual(set(clients.pay), {"Nord", "Sued"})
        self.assertTrue(all(isinstance(x, mollie_api.Client) for x in clients.pay.values()))
        self.assertTrue(all(isinstance(x, wellpass_api.Client) for x in clients.visits.values()))
        self.assertFalse(self.opened)

    def test_invalid_key_rejected_before_connection(self):
        for name, keys in (
                ("mollie", ("", "test_x", "live_" + "9"*30, "test_"+"Z"*101, MOLLIE+"\n")),
                ("wellpass", ("", "123", "LiVe_abcdefgh", "a"*513, WELLPASS+"\r\n"))):
            for value in keys:
                self.env[PREFIX+name.upper()+"_TEST_KEY"] = value
                with self.assertRaises(AppError) as err:
                    self.clients()
                if len(value) > 8:
                    self.assertNotIn(value, str(err.exception))
                with self.assertRaises(AppError):
                    profile.HTTPS(name, value)
            self.env.update(ENV)
        self.env["SHAPEMYGYM_SUED_WELLPASS_TEST_KEY"] = WELLPASS
        with self.assertRaises(AppError):
            self.clients()
        with self.assertRaises(AppError):
            profile.HTTPS("other", WELLPASS)
        self.assertFalse(self.opened)

    def test_callback_and_return_urls_cannot_select_test_transport(self):
        for option in ("MOLLIE_WEBHOOK_URL", "MOLLIE_REDIRECT_URL"):
            for url in ("", "http://studio.example.org/", "https://user@studio.example.org",
                        "https://studio.example.org:8080/", "https://studio.example.org/?code=x",
                        "https://studio.example.org/path#x", "https://studio.invalid/",
                        "https://host.local/", "https://host.localhost/", "https://localhost/",
                        "https://127.0.0.1/", "https://192.168.1.1/", "https://studio..example.org/",
                        "https://studio.invalid./", "https://[::1]/"):
                self.env[PREFIX+option] = url
                with self.assertRaises(AppError, msg=url):
                    self.clients()
            self.env.update(ENV)
        self.assertFalse(self.opened)

    def test_mollie_exact_payment_headers_mode_and_body(self):
        clients = self.clients()
        order = mollie_api.Order("card", "A73", 11, 990)
        response = dict(resource="payment", id="tr_Probe77", mode="test", status="paid",
                        method="creditcard", amount={"currency":"EUR", "value":"9.90"},
                        metadata=order.metadata())
        self.reply = FakeReply(201, json.dumps(response).encode(), **{"Idempotent-Replayed":"true"})
        result = clients.pay["Nord"].create(order, KEY["Idempotency-Key"], **clients.urls["Nord"])
        self.assertTrue(result.duplicate)
        self.assertEqual(result.status, "paid")
        self.reply = FakeReply(200, json.dumps(dict(response, mode="live")).encode())
        with self.assertRaises(mollie_api.ApiError) as err:
            clients.pay["Nord"].get(order, result.id)
        self.assertEqual(err.exception.code, "MOLLIE_MODE")
        self.assertEqual(len(self.opened), 2)
        for link in self.opened:
            self.assertEqual((link.host, link.port), ("api.mollie.com", 443))
            self.assertTrue(link.context.check_hostname)
            self.assertEqual(link.context.verify_mode, ssl.CERT_REQUIRED)
            self.assertTrue(link.closed)
            self.assertEqual(len(link.calls), 1)
            headers = link.calls[0][3]
            self.assertEqual(headers["Authorization"], "Bearer " + MOLLIE)
            self.assertNotIn("x-api-key", headers)
            self.assertNotIn("X-Test-Key", headers)
        method, path, body, headers = self.opened[0].calls[0]
        self.assertEqual((method, path), ("POST", "/v2/payments"))
        self.assertEqual(headers["Idempotency-Key"], KEY["Idempotency-Key"])
        self.assertEqual(json.loads(body)["webhookUrl"], ENV[PREFIX+"MOLLIE_WEBHOOK_URL"])
        self.assertEqual(json.loads(body)["redirectUrl"], ENV[PREFIX+"MOLLIE_REDIRECT_URL"])
        method, path, body, headers = self.opened[1].calls[0]
        self.assertEqual((method, path, body), ("GET", PAYMENT, None))
        self.assertNotIn("Idempotency-Key", headers)

    def test_wellpass_encoded_account_bound_to_sandbox(self):
        clients = self.clients()
        registration = dict(firstName="Aktion", lastName="Test", email="test@example.invalid", gender="FEMALE",
                            membership=dict(membershipType="CORPORATE_FITNESS", membershipId="M-7",
                                            startOfContract="2026-01-05", verificationTAN="001002003"))
        reply = dict(registration, accountId="ABC+123", membership=registration["membership"].copy())
        del reply["membership"]["verificationTAN"]
        self.reply = FakeReply(201, json.dumps(reply).encode())
        account = clients.visits["Nord"].register(registration)
        self.reply = FakeReply(raw=b'{"firstAdmission":true}')
        self.assertTrue(clients.visits["Nord"].admission(account))
        initial, link = self.opened
        self.assertEqual(initial.host, link.host)
        self.assertTrue(initial.closed)
        (verb, target, payload, head), = initial.calls
        self.assertEqual((verb, target), ("POST", ACCOUNTS))
        self.assertEqual(json.loads(payload), registration)
        self.assertEqual(head["x-api-key"], WELLPASS)
        self.assertEqual(head["Content-Type"], "application/json")
        self.assertNotIn("Authorization", head)
        self.assertEqual((link.host, link.port), ("mms.api.ed.ts.egym.coffee", 443))
        self.assertEqual(link.context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(link.context.check_hostname)
        self.assertTrue(link.closed)
        (method, path, body, headers), = link.calls
        self.assertEqual((method, path, body), ("POST", ACCOUNTS+"/ABC%2B123/admissions", None))
        self.assertEqual(headers["x-api-key"], WELLPASS)
        self.assertNotIn("Authorization", headers)
        self.assertNotIn("X-Test-Key", headers)

    def test_mollie_refuses_foreign_paths_methods_and_headers(self):
        transport = profile.HTTPS("mollie", MOLLIE)
        for method, path, headers, body in (
                ("POST", "/v1/exchange", KEY, {}), ("POST", "/v1/outcome", KEY, {}),
                ("POST", "https://api.mollie.com/v2/payments", KEY, {}),
                ("POST", "/v2/payments", KEY, None), ("GET", PAYMENT, {}, {}),
                ("PUT", "/v2/payments", KEY, {}), ("DELETE", PAYMENT, {}, None),
                ("GET", PAYMENT+"?testmode=false", {}, None),
                ("GET", PAYMENT, {"Authorization":"Bearer nope"}, None),
                ("POST", "/v2/payments", {"Idempotency-Key":"not-a-reference"}, {}),
                ("POST", "/v2/payments", dict(KEY, extra="value"), {})):
            with self.assertRaises(AppError, msg=path):
                transport(method, path, headers, body)
        self.assertFalse(self.opened)

    def test_wellpass_refuses_foreign_paths_methods_and_headers(self):
        transport = profile.HTTPS("wellpass", WELLPASS)
        for method, path, headers, body in (
                ("POST", "/v1/prepare", AUTH, {}), ("POST", "/v1/ready", AUTH, {}),
                ("POST", "https://mms.api.egym.com"+ADMISSION, AUTH, None),
                ("POST", ACCOUNTS, AUTH, None), ("DELETE", ACCOUNTS, AUTH, {}),
                ("POST", ADMISSION, AUTH, {}), ("GET", ADMISSION, AUTH, None),
                ("POST", ADMISSION, {"x-api-key":"another-key"}, None),
                ("POST", ADMISSION, dict(AUTH, extra="value"), None)):
            with self.assertRaises(AppError, msg=path):
                transport(method, path, headers, body)
        for part in ("..", ".", "%2e%2e", "%2F", "%5C", "%252F", "%GG", "%", "%00", "%FF"):
            with self.assertRaises(AppError, msg=part):
                transport("POST", ACCOUNTS+"/"+part+"/admissions", AUTH, None)
        self.assertFalse(self.opened)

    def test_untrusted_redirects_no_second_connection(self):
        transport = profile.HTTPS("mollie", MOLLIE)
        for status in (301, 302, 303, 307, 308):
            self.reply = FakeReply(status, Location="https://fremd.invalid/")
            with self.assertRaises(AppError):
                transport("GET", PAYMENT, {}, None)
            self.assertFalse(self.reply.reads)
        self.assertEqual(len(self.opened), 5)
        self.assertTrue(all(x.closed and len(x.calls) == 1 for x in self.opened))

    def test_size_and_content_limits(self):
        transport = profile.HTTPS("mollie", MOLLIE)
        limit = 512 * 1024
        for reply in (
                FakeReply(**{"Content-Length":str(limit+1)}), FakeReply(**{"Content-Length":"-1"}),
                FakeReply(**{"Content-Length":"2,2"}), FakeReply(**{"Content-Length":"3"}),
                FakeReply(raw=b" " * limit + b"{}"), FakeReply(raw=b"[]"),
                FakeReply(raw=b'{"k":true,"k":false}'), FakeReply(raw=b"\xff"),
                FakeReply(**{"Content-Type":"text/plain"})):
            self.reply = reply
            with self.assertRaises(AppError):
                transport("GET", PAYMENT, {}, None)
            self.assertTrue(self.opened[-1].closed)
            self.assertIn(reply.reads, ([], [limit+1]))
        self.reply = FakeReply(raw=b"{}"+b" "*(limit-2), **{"Content-Length":str(limit)})
        self.assertEqual(transport("GET", PAYMENT, {}, None), (200, {}, False))

    def test_problem_status_is_forwarded_to_client_as_json(self):
        self.reply = FakeReply(403, b'{"errorCode":"missingPermission"}',
                               **{"Content-Type":"application/problem+json; charset=UTF-8"})
        with self.assertRaises(wellpass_api.Error) as err:
            self.clients().visits["Nord"].admission("Test_7")
        self.assertEqual((err.exception.status, err.exception.code), (403, "missingPermission"))
        self.assertEqual(len(self.opened), 1)
        self.assertTrue(self.opened[0].closed)

    def test_transport_timeout_is_not_retried_or_exposed(self):
        self.reply = TimeoutError(WELLPASS)
        with self.assertRaises(OSError) as err:
            self.clients().visits["Nord"].admission("Test_7")
        self.assertNotIn(WELLPASS, str(err.exception))
        self.assertEqual(len(self.opened), 1)
        self.assertTrue(self.opened[0].closed)
