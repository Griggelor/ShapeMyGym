"""Antworten der lokalen Webfenster mit Wegwerfdaten und echten HTTP-Anfragen prüfen."""
from contextlib import closing, contextmanager
from http.client import HTTPConnection
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from app import db, mobile, server
from app.common import AppError, sim_time
from tests.ersatz import substitute


@contextmanager
def running(listener):
    worker = Thread(target=listener.serve_forever, args=(.02,), daemon=True)
    worker.start()
    try:
        yield listener
    finally:
        listener.shutdown()
        worker.join()


class Responses(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def request(self, listener, path, *, status=200, api=False, enabled=()):
        with closing(HTTPConnection("127.0.0.1", listener.server_port, timeout=10)) as client:
            if api:
                client.request("POST", path, json.dumps(dict(op="info")),
                               {"Origin": "http://"+listener.addr, "X-Start": listener.secret,
                                "Content-Type": "application/json"})
            else:
                client.request("GET", path)
            reply = client.getresponse()
            body = reply.read()
        self.assertEqual(reply.status, status)
        headers = reply.headers
        self.assertEqual(headers.get_all("Cache-Control"), ["no-store"])
        self.assertEqual(headers["Pragma"], "no-cache")
        self.assertEqual(headers["Expires"], "Thu, 01 Jan 1970 00:00:00 GMT")
        self.assertEqual(headers["Referrer-Policy"], "no-referrer")
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(headers["X-Frame-Options"], "DENY")
        self.assertEqual(headers["Cross-Origin-Resource-Policy"], "same-origin")
        self.assertEqual(int(headers["Content-Length"]), len(body))
        csp = {x.strip() for x in headers["Content-Security-Policy"].split(";")}
        self.assertTrue({"default-src 'none'", "frame-ancestors 'none'", "base-uri 'none'"} <= csp)
        if headers.get_content_type() == "text/html":
            self.assertTrue({"script-src 'self'", "connect-src 'self'", "font-src 'self'",
                             "img-src 'self' data:", "form-action 'self'"} <= csp)
        else:
            self.assertIn("form-action 'none'", csp)
        rules = dict(x.strip().split("=", 1) for x in headers["Permissions-Policy"].split(","))
        for feature in ("camera", "fullscreen", "clipboard-read", "clipboard-write", "microphone",
                        "display-capture", "geolocation", "payment", "usb"):
            self.assertEqual(rules[feature], "(self)" if feature in enabled else "()", (path, feature))
        return body, headers

    def test_manager_portal_assets_and_api_versions(self):
        with server.build(self.root/"studio.sqlite3") as manager, running(manager):
            for path in ("/", "/static/index.html"):
                page, _ = self.request(manager, path, enabled=("camera", "clipboard-write"))
                self.assertIn(b"/static/reception.js", page)
            for path in ("/mitglied", "/static/member.html"):
                page, _ = self.request(manager, path, enabled=("camera",))
                self.assertIn(b"/static/member.js", page)
            self.request(manager, "/static/reception.js")
            self.request(manager, "/spiel", status=404)
            for path, version in (("/api", "0"), ("/api/v1", "1")):
                body, headers = self.request(manager, path, api=True)
                self.assertFalse(json.loads(body)["simulator"])
                self.assertEqual(headers["X-ShapeMyGym-API"], version)
                self.assertTrue(headers["X-Support-ID"])

    def test_mobile_camera_without_clipboard(self):
        with server.build(self.root/"studio.sqlite3") as manager:
            # Lokale Vorschau ohne Zugriff auf ein eventuell eingerichtetes Zertifikatsprofil.
            session = manager.service.request("", "login", dict(login="mitglied"))["session"]
            with substitute(mobile, "_tls", lambda: None):
                manager.pairing.control(session, "devices.open", dict(_site="Nord"))
            page, _ = self.request(manager.pairing.http, "/", enabled=("camera",))
            self.assertIn(b'data-mobile="1"', page)
        from mitglieder319 import Window, Page, pages
        with Window(("127.0.0.1", 0), Page) as window:
            window.addr = "127.0.0.1:"+str(window.server_port)
            window.pages = pages()
            with running(window):
                self.request(window, "/")
                self.request(window, "/studio", enabled=("camera",))

    def test_simulator_fullscreen_and_twin(self):
        with server.build(self.root/"spiel-1.sqlite3", simulator=True, isolated_test=True) as lab, running(lab):
            for path in ("/spiel", "/static/sim/index.html"):
                page, _ = self.request(lab, path, enabled=("fullscreen",))
                self.assertIn(b"/static/sim/game.js", page)
            self.request(lab, "/static/sim/twin.html")
            self.request(lab, "/static/sim/world.js")

    def test_backup_name_collision_preserves_copy(self):
        path = self.root/"studio.sqlite3"
        db.setup(path)
        with sim_time("2026-03-15T10:00"), substitute(server.secrets, "token_hex", lambda n: "a"*(2*n)):
            saved = self.root/"Sicherungen"/server.backup(path)
            before = saved.read_bytes()
            with self.assertRaises(AppError):
                server.backup(path)
            self.assertEqual(saved.read_bytes(), before)
