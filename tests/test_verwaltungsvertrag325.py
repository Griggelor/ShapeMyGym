"""Altes und aktuelles Fenster gegen denselben lokalen Dienst und Wegwerfbestand."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
import http.client
import json
from pathlib import Path
import secrets
import tempfile
import threading
import unittest

from app import intake, lab_store, link_protocol, settings322
from app.common import SITES
from app.daemon315 import serve
from app.link_manager import build_manager
from app.link_server import build_server
from app.server import Handler, build
from scripts.architekturprobe import fixture, member_ids
from scripts.mobileprobe39 import Phone, request
from scripts.teamprofil316 import create, executable, native_supported
from team316 import bridge

OLD, NEW = "/api", "/api/v1"
VERSIONS = {OLD: "0", NEW: "1"}
ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def running(server):
    worker = threading.Thread(target=server.serve_forever, args=(.02,), daemon=True)
    worker.start()
    try:
        yield server
    finally:
        server.shutdown()
        worker.join()


class Contract(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def post(self, server, path, op, token="", *, want=200, raw=None, **data):
        headers = {"Origin": "http://" + server.addr, "X-Start": server.secret,
                   "Content-Type": "application/json", "X-Session": token}
        body = raw if raw is not None else json.dumps(dict(data, op=op)).encode()
        with closing(http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=15)) as conn:
            conn.request("POST", path, body, headers)
            reply = conn.getresponse()
            result = json.loads(reply.read())
        self.assertEqual(reply.status, want, (path, op, result.get("code")))
        self.assertEqual(reply.getheader("X-ShapeMyGym-API"), VERSIONS.get(path))
        if path in VERSIONS:
            self.assertEqual(reply.getheader("X-ShapeMyGym-API-Supported"), "0, 1")
        if want != 200:
            self.assertTrue(result["error"])
        return result

    def test_profile_order_and_restart(self):
        path = self.root / "studio.sqlite3"
        requests = {}
        with build(path) as server, running(server):
            self.assertEqual(self.post(server, OLD, "info"), self.post(server, NEW, "info"))
            for site, (first, second) in zip(SITES, ((OLD, NEW), (NEW, OLD)), strict=True):
                with self.subTest(site=site, first=first):
                    actor = self.post(server, first, "login", login="admin")["session"]
                    other = self.post(server, second, "login", login="admin")["session"]
                    profile = dict(settings322.defaults(site), label="Probe " + site)
                    order = requests[site] = dict(_site=site, request_id="auftrag-325-" + site,
                                                  revision=0, confirmed=True, profile=profile)
                    unsupported = self.post(server, "/api/v2", "studio.profileSet", actor, want=400, **order)
                    self.assertEqual(unsupported["code"], "API_VERSION")
                    self.assertIn("Version", unsupported["error"])
                    self.assertEqual(self.post(server, second, "studio.profileRead", actor, _site=site)["revision"], 0)
                    saved = self.post(server, first, "studio.profileSet", actor, **order)
                    self.assertEqual(saved, dict(profile=profile, revision=1, confirmedRevision=1, repeat=False))
                    replay = self.post(server, second, "studio.profileSet", other, **order)
                    self.assertEqual(replay, dict(saved, repeat=True))
                    changed = dict(order, profile=dict(profile, label="Abweichender Entwurf"))
                    self.post(server, second, "studio.profileSet", other, want=400, **changed)
                    stale = dict(changed, request_id="anderer-325-" + site)
                    self.assertEqual(self.post(server, second, "studio.profileSet", other,
                                               want=409, **stale)["code"], "DB_CONFLICT")
                    self.post(server, second, "logout", actor)
                    self.assertEqual(self.post(server, first, "state", actor, _site=site, want=401)["code"], "SESSION")
        with build(path) as server, running(server):
            self.post(server, NEW, "state", other, _site=site, want=401)
            token = self.post(server, NEW, "login", login="admin")["session"]
            for site, order in requests.items():
                for route in (OLD, NEW):
                    result = self.post(server, route, "studio.profileSet", token, **order)
                    self.assertEqual(result, dict(profile=order["profile"], revision=1, confirmedRevision=1, repeat=True))

    def test_receipt_revision_after_two_changes_and_restart(self):
        from app import branding, db
        path = self.root / "studio.sqlite3"
        orders = {}
        with build(path) as server, running(server):
            token = self.post(server, OLD, "login", login="admin")["session"]
            for site in SITES:
                for kind, profile, field in (("profile",settings322.defaults(site),"days"),
                                             ("brand",branding._defaults(site),"name")):
                    for n in (1,2):
                        value = 2+n if kind=="profile" else "Studio "+str(n)
                        order = dict(_site=site,request_id="auftrag-revision-"+kind+str(n),
                                     revision=n-1,confirmed=True,profile=dict(profile,**{field:value}))
                        saved = self.post(server, OLD, "studio."+kind+"Set", token, **order)
                        self.assertEqual(saved["confirmedRevision"],n)
                        if n==1:
                            orders[site,kind]=order
        for legacy in (False,True):
            with closing(db.connect(path)) as conn:
                audits = conn.execute("SELECT COUNT(*) FROM audit WHERE action IN ('Standortprofil','Studioauftritt')").fetchone()[0]
                self.assertEqual(audits,8)
                if legacy:
                    conn.execute("UPDATE meta SET value=substr(value,1,64) WHERE key GLOB '*.receipt.1.*.auftrag-revision-*'")
            with build(path) as server, running(server):
                token = self.post(server, NEW, "login", login="admin")["session"]
                for (site,kind), order in orders.items():
                    result = self.post(server, NEW, "studio."+kind+"Set", token, **order)
                    self.assertTrue(result["repeat"])
                    self.assertEqual(result["confirmedRevision"], None if legacy else 1)
                    self.assertEqual(result.get("brand", result)["revision"],2)
                    if kind=="profile":
                        self.assertEqual(result["profile"]["days"],4)
                    else:
                        self.assertEqual(result["brand"]["name"],"Studio 2")

    def test_permissions_and_error_contract(self):
        with build(self.root / "demo.sqlite3") as server, running(server):
            token = self.post(server, NEW, "login", login="mitglied")["session"]
            for route in (OLD, NEW):
                for op, site in (("studio.profileRead", "Nord"), ("state", "Sued")):
                    error = self.post(server, route, op, token, _site=site, want=403)
                    self.assertEqual(error["code"], "ACCESS_DENIED")
                    self.assertTrue(error["ref"])
                malformed = self.post(server, route, "info", want=400, raw=b'{"op":"info","op":"login"}')
                self.assertEqual(malformed["code"], "JSON_DUPLICATE")
                missing = self.post(server, route, "unbekannt", token, _site="Nord", want=400)
                self.assertEqual(missing["code"], "OP_UNKNOWN")
            for route in ("/api/v0", "/api/v01", "/api/v1/", "/api/v1?probe=1"):
                self.assertEqual(self.post(server, route, "info", want=400)["code"], "API_VERSION")

    def test_one_booking_across_both_windows_and_mobile(self):
        path = self.root / "kurse.sqlite3"
        fixture(path)
        with build(path) as server, running(server):
            for index, site in enumerate(SITES):
                member = member_ids(index)[0]
                user = self.post(server, OLD, "login", login=f"probe{member}")["session"]
                grant = self.post(server, NEW, "devices.pair", user, _site=site, label="Vertragsprobe")
                phone = Phone(grant)
                for route in (OLD, NEW):
                    self.assertEqual(request(phone.url, route, '{"op":"info"}', phone.key)[0], 404)
                course, = phone.call("home")["courses"]
                booking = dict(version=1, id=course["id"], intent="book", revision=course["revision"],
                               request_id="gleicher-kursauftrag-325")
                gate = threading.Barrier(3, timeout=15)

                def book(route):
                    gate.wait()
                    if route == "app":
                        return phone.call("booking", **booking)
                    return self.post(server, route, "member.booking", user, _site=site, **booking)

                with ThreadPoolExecutor(max_workers=3) as pool:
                    receipts = list(pool.map(book, (OLD, NEW, "app")))
                self.assertEqual(sum(r.get("duplicate", False) for r in receipts), 2)
                self.assertEqual({r["revision"] for r in receipts}, {course["revision"] + 1})
                self.assertEqual(phone.course(course["id"])["booked"], 1)
                self.post(server, NEW, "logout", user)
                phone.call("home", status=401)

    def test_split_manager_simulator_and_intake(self):
        path = lab_store.slot_path(1, self.root)
        with build_server(path) as lab, build_manager(path.with_name(link_protocol.NAME)) as manager, \
                running(lab), running(manager):
            for origin, mode in ((lab, "server"), (manager, "manager")):
                status = self.post(origin, OLD, "link.status")
                self.assertEqual(status, self.post(origin, NEW, "link.status"))
                self.assertEqual(status["mode"], mode)
                self.assertTrue(status["online"])
            gamer = self.post(lab, OLD, "login", login="admin")["session"]
            user = self.post(manager, NEW, "login", login="admin")["session"]
            for site in SITES:
                for route in (NEW, OLD):
                    self.assertIn("inside", self.post(lab, route, "sim.state", gamer, _site=site))
                    self.post(manager, route, "state", user, _site=site)
                    self.post(manager, route, "sim.state", user, _site=site, want=403)
                    self.post(lab, route, "state", gamer, _site=site, want=403)
                    self.post(lab, route, "sim.state", user, _site=site, want=401)
                    self.post(manager, route, "state", gamer, _site=site, want=401)
            with closing(intake.Manager(manager.url, "1", "Nord")) as client:
                client.connect()
                self.assertEqual(client._path, NEW)
                op, data = intake.parse((ROOT / "Beispiele/Eingang/Nord/02-stoerung.json").read_bytes(),
                                        ".json", "Nord")
                receipt, repeated = client.send(op, data)
                self.assertFalse(repeated)
                again = self.post(manager, OLD, op, user, **data)
                self.assertEqual((again["id"], again["duplicate"]), (receipt, True))

    def test_intake_with_previous_manager(self):
        paths = []

        class Previous(Handler):
            def do_POST(self):
                paths.append(self.path)
                if self.path != OLD:
                    return self.output(403, dict(error="Nur bisheriger Pfad."))
                super().do_POST()

            def send_header(self, name, value):
                if not name.startswith("X-ShapeMyGym-API"):
                    super().send_header(name, value)

        path = lab_store.slot_path(2, self.root)
        with build_server(path), build_manager(path.with_name(link_protocol.NAME)) as manager:
            manager.RequestHandlerClass = Previous
            with running(manager), closing(intake.Manager(manager.url, "2", "Sued")) as client:
                client.connect()
                self.assertEqual(client._path, OLD)
            self.assertEqual(set(paths), {OLD})

    @unittest.skipUnless(native_supported() or executable(), "Temporäre Testzertifikate erfordern OpenSSL")
    def test_separate_team_bridge(self):
        folder = self.root / "Profile"
        device = create(folder, number=1)[0]["device"]
        password = secrets.token_urlsafe(27)
        with serve(self.root / "Dienst", team=folder / "Server") as manager, running(manager), \
                bridge(folder / "Team-01", manager.service.team.port) as team, running(team):
            admin = self.post(manager, OLD, "setup", password=password)["session"]
            self.post(manager, NEW, "team.grant", admin, device=device, user="admin", _site="Nord",
                      hours=8, request_id="freigabe-325-nord")
            token = self.post(team, NEW, "login", _site="Nord", login="admin", password=password)["session"]
            for route in (OLD, NEW):
                self.post(team, route, "state", token, _site="Nord", want=403)
                self.post(team, route, "remote.board", token, _site="Sued", want=403)
                self.post(team, route, "remote.board", admin, _site="Nord", want=401)
                self.post(manager, route, "remote.board", token, _site="Nord", want=401)
            data = dict(_site="Nord", request_id="vorfall-325-nord", kind="reader")
            error = self.post(team, "/api/v2", "remote.report", token, want=400, **data)
            self.assertEqual(error["code"], "API_VERSION")
            case = self.post(team, NEW, "remote.report", token, **data)
            self.assertFalse(case["repeat"])
            replay = self.post(team, OLD, "remote.report", token, **data)
            self.assertTrue(replay["repeat"])
            self.assertEqual(case["case"]["id"], replay["case"]["id"])
            self.assertEqual(self.post(manager, NEW, "remote.board", admin, _site="Nord")["summary"]["open"], 1)
            self.post(team, OLD, "logout", token, _site="Nord")
            self.post(team, NEW, "remote.board", token, _site="Nord", want=401)

    def test_frontend_paths(self):
        for name in ("shell.js", "aufgaben321.js", "sim/game.js", "sim/twin.js"):
            source = (ROOT / "web" / name).read_text(encoding="utf-8")
            self.assertIn("fetch('/api/v1'", source, name)
        for script in (ROOT / "web").rglob("*.js"):
            self.assertNotRegex(script.read_text(encoding="utf-8"), r"""['"]/api['"]""", script.name)
