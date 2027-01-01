"""Integration Spielwelt, Management und lokaler HTTP-Testkanal.

Jeder Test arbeitet auf einem neuen, temporären Spielstand. Zeitgrenzen
des Meldewegs werden ohne Wartezeit am isolierten Gerätemodell geprüft.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import http.client
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest

from app import access, simulator
from app.db import connect
from app.server import Service, build


class Spielwelt(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "Spielstand 1.sqlite3"
        self.seq = 0
        self.restart()

    def restart(self):
        self.server = Service(self.file, simulator=True)
        self.admin = self.login("admin")

    def login(self, name):
        return self.server.request("", "login", {"login": name})["session"]

    def call(self, operation="sim.state", session=None, site="Nord", **data):
        return self.server.request(session or self.admin, operation, dict(_site=site, **data))

    def action(self, action, key=None, at="Nord", **params):
        self.seq += 1
        return self.call("sim.action", site=at, action=action, params=params,
                         request_id=key or f"test-spielzug-{self.seq:06d}")

    def config(self, **patch):
        return self.call("sim.config", config=patch)

    def test_isolated_mode_and_slot(self):
        other = self.file.with_name("Studio.sqlite3")
        with self.assertRaises(ValueError):
            Service(other, demo=False, simulator=True)
        plain = Service(other)
        token = plain.request("", "login", {"login": "admin"})["session"]
        with self.assertRaises(ValueError):
            plain.request(token, "sim.state", {"_site": "Nord"})
        self.action("new", name="Nur im Spiel", kind="monthly")
        self.action("visit", contract_id=4)
        after = plain.request(token, "state", {"_site": "Nord"})
        self.assertFalse(any(m["name"] == "Nur im Spiel" for m in after["members"]))
        self.assertEqual(next(c for c in after["contracts"] if c["id"] == 4)["visits"], 10)
        self.assertFalse(after["simulator"])
        self.assertTrue(self.call("state")["simulator"])

    def test_roles_and_foreign_contract(self):
        for login in ("service", "technik", "finanzen", "mitglied", "gast", "wellpass", "team2"):
            session = self.login(login)
            site = "Sued" if login == "team2" else "Nord"
            for op in ("sim.state", "sim.config", "sim.action", "sim.case", "sim.catalog"):
                with self.subTest(role=login, op=op), self.assertRaises(ValueError):
                    self.call(op, session, site, config={"capacity": 4}, id="new-visit",
                              action="emergency", request_id="falsche-rolle-01")
        with self.assertRaises(ValueError):
            self.action("visit", contract_id=11)
        self.assertEqual(self.call()["seq"], 0)
        self.assertEqual(self.call(site="Sued")["seq"], 0)

    def test_configuration_scope_input_and_stale_revision(self):
        self.assertEqual(self.call()["revision"], 0)
        for patch in ({"clock": "24:06"}, {"alias": "<i>"}, {"channel": "FREMDE URL"},
                      {"capacity": True}, {"lockerCount": 0}, {"alarmSeconds": 901},
                      {"autoCheckin": 1}, {"bridge": "true"}, {"method": "extern"},
                      {"epassi": "open_alarm"}, {"url": "https://example.invalid"}, {}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                self.config(**patch)
        self.call("sim.config", revision=0, config={"clock": "23:00", "capacity": 4})
        with self.assertRaisesRegex(ValueError, "geändert"):
            self.call("sim.config", revision=0, config={"clock": "14:00"})
        self.restart()
        self.assertEqual(self.call()["config"]["clock"], "23:00")
        self.assertEqual(self.call()["revision"], 1)
        self.assertEqual(self.call(site="Sued")["revision"], 0)
        self.assertTrue(self.call(site="Sued")["config"]["capacity"] > 4)
        self.assertFalse(self.action("visit", contract_id=3)["event"]["allowed"])

    def test_management_to_game_and_back(self):
        staff = self.login("service")
        code = self.call("access.issue", staff, contract_id=4)["token"]
        scan = self.call("access.kapri", staff, clock="12:01",
                         raw=access.kapri_payload("Nord", code, "Zweitleser"))
        game = self.call()
        self.assertEqual(game["inside"][0]["contract_id"], 4)
        self.assertEqual(game["events"][0]["source"], "Verwaltung")
        self.assertEqual(game["events"][0]["event_id"], scan["id"])
        self.assertEqual(game["events"][0]["clock"], "12:01")
        self.assertEqual(game["stats"]["granted"], 1)
        self.action("visit", contract_id=1)
        management = self.call("state", staff)
        self.assertEqual(management["access"]["events"][0]["contract_id"], 1)
        self.assertEqual(management["access"]["events"][0]["decision"], "granted")
        self.assertEqual(self.call(site="Sued")["inside"], [])

    def test_deferred_contact_and_reversal_across_windows(self):
        visit = self.action("visit", contract_id=4, scenario="no_contact")["event"]
        self.assertFalse(visit["allowed"])
        self.assertFalse(self.call()["inside"])
        pending = self.call("state")["access"]["pending"][0]
        self.assertEqual(pending["id"], visit["event_id"])
        self.call("access.resolve", self.login("service"), id=pending["id"], resolution="failed")
        state = self.call()
        player = next(p for p in state["people"] if p["id"] == 4)
        self.assertEqual((player["pending"], player["visits"]), (None, 10))
        self.assertEqual(state["events"][0]["source"], "Verwaltung")

    def test_manager_cannot_resolve_open_alarm_until_door_closed(self):
        event = self.action("visit", contract_id=4, scenario="open_alarm")["event"]
        self.assertTrue(event["allowed"])
        with self.assertRaisesRegex(ValueError, "schließen"):
            self.call("access.resolve", id=event["event_id"], resolution="used")
        with self.assertRaisesRegex(ValueError, "schließen"):
            self.action("resolve", contract_id=4, resolution="used")
        self.action("close")
        self.call("access.resolve", id=event["event_id"], resolution="used")
        self.assertEqual(self.call("state")["access"]["pending"], [])

    def test_duplicate_after_restart_conflict_and_other_site(self):
        key = "identischer-spielzug"
        first = self.action("replay", key, contract_id=4)
        self.assertFalse(first["duplicate"])
        self.assertTrue(first["event"]["allowed"])
        self.assertEqual(first["state"]["stats"], dict(granted=1, denied=1, unclear=0))
        self.restart()
        again = self.action("replay", key, contract_id=4)
        self.assertTrue(again["duplicate"])
        self.assertEqual((first["event"], first["state"]["seq"]), (again["event"], again["state"]["seq"]))
        with self.assertRaisesRegex(ValueError, "bereits"):
            self.action("replay", key, contract_id=1)
        second_site = self.action("replay", key, at="Sued", contract_id=14)
        self.assertFalse(second_site["duplicate"])
        for site, cid in (("Nord", 4), ("Sued", 14)):
            current = self.call(site=site)
            self.assertEqual(next(p["visits"] for p in current["people"] if p["id"] == cid), 9)
            self.assertEqual([i["contract_id"] for i in current["inside"]], [cid])

    def test_parallel_retries_one_partial_payment(self):
        def pay(_):
            return self.call("sim.action", action="pay", params={"contract_id": 2, "amount": 500},
                             request_id="test-anfrage-parallel")
        with ThreadPoolExecutor(max_workers=5) as pool:
            responses = list(pool.map(pay, range(5)))
        self.assertEqual(sum(not r["duplicate"] for r in responses), 1)
        self.assertEqual(len({r["event"]["attempt_id"] for r in responses}), 1)
        self.assertEqual(next(p["balance"] for p in self.call()["people"] if p["id"] == 2), 3990)
        with closing(connect(self.file)) as conn:
            self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_unsettled_payment_no_success_goal(self):
        self.config(payment="unknown")
        delayed = self.action("pay", contract_id=7)
        self.assertNotIn("pay", delayed["state"]["goals"])
        self.assertFalse(self.action("visit", contract_id=7)["event"]["allowed"])
        self.assertIn("pay", self.action("confirm", contract_id=7)["state"]["goals"])
        self.assertTrue(self.action("visit", contract_id=7)["event"]["allowed"])

    def test_capacity_lockers_exit_and_restored_room(self):
        self.config(capacity=2, lockerCount=1)
        self.action("visit", contract_id=1)
        self.action("visit", contract_id=4)
        with self.assertRaisesRegex(ValueError, "Kapazität"):
            self.action("visit", contract_id=3)
        with self.assertRaisesRegex(ValueError, "Kapazität"):
            self.config(capacity=1)
        result = self.action("locker", member_id=1)["state"]
        self.assertEqual(result["inside"][0]["locker"], 1)
        with self.assertRaisesRegex(ValueError, "Spinde"):
            self.action("locker", member_id=4)
        self.action("move", member_id=1, zone="weights")
        with self.assertRaises(ValueError):
            self.action("move", member_id=4, zone="fremd")
        self.restart()
        restored = self.call()["inside"][0]
        self.assertEqual((restored["locker"], restored["zone"]), (1, "weights"))
        self.action("exit", member_id=1)
        self.assertEqual(self.action("locker", member_id=4)["state"]["inside"][0]["locker"], 1)
        self.assertTrue(self.action("visit", contract_id=3)["event"]["allowed"])
        self.assertEqual(len(self.call()["inside"]), 2)

    def test_separate_failure_paths_and_reset(self):
        for op in ("power", "relay", "bond", "psu"):
            self.action(op + "_off")
            with self.assertRaises(ValueError):
                self.action("visit", contract_id=4)
            self.action(op + "_on")
        self.action("emergency")
        self.action("fire")
        self.action("release")
        self.assertFalse(self.call()["door"]["locked"])
        with self.assertRaises(ValueError):
            self.action("reset")
        self.action("clear_fire")
        self.restart()
        self.assertTrue(self.call()["door"]["latched"])
        with self.assertRaises(ValueError):
            self.config(doorType="Bestand")
        self.assertTrue(self.action("reset")["state"]["door"]["locked"])
        self.assertTrue(self.action("visit", contract_id=4)["event"]["allowed"])

    def test_magnetic_and_existing_door_profiles(self):
        bare = self.config(doorType="Bestand")
        self.assertFalse(bare["door"]["magnet"])
        with self.assertRaisesRegex(ValueError, "Magnet"):
            self.action("emergency")
        self.assertEqual(self.action("visit", contract_id=1)["event"]["pulse"], "Y1")
        self.assertEqual(self.action("exit", member_id=1)["event"]["pulse"], "mechanisch")
        self.assertTrue(self.config(doorType="828")["door"]["magnet"])
        self.assertEqual(self.action("visit", contract_id=4)["event"]["pulse"], "Y1 + Y2")

    def test_90_seconds_notification_once_per_opening(self):
        # Nur die Uhr des Gerätemodells anhalten, keine Änderung der Systemzeit.
        class Fixed:
            @staticmethod
            def time():
                return 1000000.0
        self.addCleanup(setattr, simulator, "time", simulator.time)
        simulator.time = Fixed
        self.action("hold")
        before = self.action("advance", seconds=89)["state"]
        self.assertEqual(before["door"]["elapsed"], 89)
        self.assertFalse(before["door"]["overdue"])
        after = self.action("advance", seconds=1)["state"]
        self.assertTrue(after["door"]["overdue"] and after["door"]["notified"])
        self.restart()
        self.action("advance", seconds=10)
        self.assertEqual(sum(e["action"] == "notify" for e in self.call()["events"]), 1)
        self.assertFalse(self.action("close")["state"]["door"]["overdue"])
        self.action("hold")
        self.action("advance", seconds=90)
        self.assertEqual(sum(e["action"] == "notify" for e in self.call()["events"]), 2)

    def test_remote_monitor_works_independently_of_lock(self):
        self.config(monitorBackup=False)
        self.action("power_off")
        self.assertFalse(self.call()["door"]["online"])
        self.config(monitorBackup=True)
        self.assertTrue(self.call()["door"]["online"])
        self.action("power_on")
        self.action("wifi_off")
        self.action("sensor_off")
        delayed = self.action("advance", seconds=90)["state"]["door"]
        self.assertTrue(delayed["alarm"] and delayed["locked"])
        self.assertFalse(delayed["notified"])
        restored = self.action("wifi_on")["state"]["door"]
        self.assertTrue(restored["notified"])
        self.assertFalse(self.action("sensor_on")["state"]["door"]["alarm"])

    def test_no_scan_during_alarm_in_either_interface(self):
        code = self.call("access.issue", contract_id=4)["token"]
        self.action("emergency")
        with self.assertRaises(ValueError):
            self.call("access.scan", token=code, clock="13:00")
        with self.assertRaises(ValueError):
            self.action("scan", qr=code)
        self.action("release")
        self.action("reset")
        result = self.action("scan", qr=code)
        self.assertTrue(result["event"]["allowed"])
        self.assertFalse(code in json.dumps(result))
        with closing(connect(self.file)) as conn:
            self.assertFalse(any(code in r[0] for r in conn.execute(
                "SELECT value FROM meta UNION ALL SELECT detail FROM audit")))

    def test_partner_profiles_on_imported_qr(self):
        self.config(epassi="lost", wellpass="denied")
        self.action("link", contract_id=5)
        self.action("checkin", contract_id=5)
        code = self.call("access.issue", contract_id=5)["token"]
        visit = self.action("scan", qr=code, clock="11:22")["event"]
        self.assertEqual((visit["scenario"], visit["clock"], visit["decision"]),
                         ("lost", "11:22", "unclear"))
        self.assertEqual(self.action("visit", contract_id=6)["event"]["decision"], "denied")
        self.assertTrue(self.action("visit", contract_id=1)["event"]["allowed"])


class Testkanal(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.httpd = build(Path(folder.name) / "spiel.sqlite3", simulator=True)
        worker = threading.Thread(target=self.httpd.serve_forever, kwargs=dict(poll_interval=0.02))
        worker.start()
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(worker.join, 5)
        self.addCleanup(self.httpd.shutdown)
        self.headers = {"Origin": "http://" + self.httpd.addr, "X-Start": self.httpd.secret,
                        "Content-Type": "application/json"}
        self.headers["X-Session"] = self.http("/api", {"op": "login", "login": "admin"})["session"]

    def http(self, path, data=None, expected=200, **extra):
        with closing(http.client.HTTPConnection(self.httpd.addr, timeout=5)) as client:
            client.request("GET" if data is None else "POST", path,
                           None if data is None else json.dumps(data), {**self.headers, **extra})
            reply = client.getresponse()
            body = reply.read()
            self.assertEqual(reply.status, expected)
            return json.loads(body) if data is not None else body

    def test_inactive_channel_permissions_and_origin(self):
        path = "/labor/test01"
        query = {"op": "sim.state", "_site": "Nord"}
        self.http(path, query, 400)
        self.http("/api", dict(query, _adapter="test01"), 400)
        self.http("/api", query, 403, Origin="http://example.invalid")
        self.http("/api", query, 403, **{"X-Start": "falsch"})
        self.http("/api", query, 401, **{"X-Session": ""})
        self.http("/api", dict(query, op="sim.config", config=dict(bridge=True)))
        self.http(path, dict(query, op="sim.config", config=dict(bridge=False)), 400)
        self.http(path, dict(query, op="state"), 400)
        self.http(path, dict(query, _site="Sued"), 400)
        service = self.http("/api", dict(op="login", login="service"))
        self.http(path, query, 400, **{"X-Session": service["session"]})
        self.assertEqual(self.http(path, query)["site"], "Nord")
        self.http("/api", {"op": "logout"})
        self.http(path, query, 401)

    def test_simulator_and_management_entrypoints(self):
        self.assertIn(b"/static/main.js", self.http("/"))
        game = self.http("/spiel")
        self.assertIn(b'<canvas id="world"', game)
        self.assertIn(b"/static/sim/world.js", game)
        self.assertIn(b"/static/sim/game.css", game)
        self.assertTrue(self.http("/static/sim/world.js"))
        self.assertTrue(self.http("/static/sim/game.css"))
        self.assertTrue(self.http("/static/sim/game.js"))
        self.assertTrue(self.http("/static/sim/ui.js"))
        self.assertFalse(self.httpd.secret.encode() in game)
        self.http("/static/sim/../../app/sim_actions.py", expected=404)
        self.http("/labor/test01", expected=404)

    def test_command_line_client_with_documented_requests(self):
        client = Path(__file__).resolve().parents[1] / "scripts" / "sim_client.py"

        def run(*cmd, expect=0, extra="", url=None):
            input_ = (url or self.httpd.url) + "\n" + extra + "\n"
            proc = subprocess.run([sys.executable, "-X", "utf8", "-B", str(client), *cmd],
                                  input=input_, capture_output=True, encoding="utf-8", timeout=20)
            self.assertEqual(proc.returncode, expect)
            self.assertFalse(self.httpd.secret in proc.stdout + proc.stderr)
            self.assertFalse(extra and extra in proc.stdout + proc.stderr)
            if not expect:
                return json.loads(proc.stdout)

        run("state", expect=1, url=self.httpd.url.replace("127.0.0.1", "localhost"))
        run("state", expect=1)
        req = {"_site": "Nord", "op": "sim.config", "config": {"bridge": True}}
        self.http("/api", req)
        self.assertEqual(run("state")["inside"], 0)
        cmd = ("--request-id", "probe-nord-01", "replay", "contract_id=4", "clock=14:00")
        first = run(*cmd)
        self.assertTrue(first["event"]["allowed"])
        self.assertEqual(first["event"]["replay"]["decision"], "denied")
        retry = run(*cmd)
        self.assertTrue(retry["duplicate"])
        self.assertEqual(first["event"]["event_id"], retry["event"]["event_id"])
        run("--request-id", "probe-nord-01", "visit", "contract_id=4", expect=1)
        self.assertEqual(run("move", "member_id=4", "zone=cardio")["inside"], 1)
        self.assertEqual(run("exit", "member_id=4")["inside"], 0)
        qr = self.http("/api", {"op": "access.issue", "_site": "Nord", "contract_id": 1})
        self.assertTrue(run("scan", extra=qr["token"])["event"]["allowed"])
        self.assertEqual(self.httpd.service.backend.call("session_count"), 1)
        self.http("/api", dict(req, _site="Sued", config={"bridge": True, "channel": "team2-02"}))
        own = run("--site", "Sued", "--channel", "team2-02", "state")
        self.assertEqual((own["inside"], own["site"]), (0, "Sued"))

    def test_adapter_replay_and_channel_replacement(self):
        query = {"op": "sim.state", "_site": "Nord"}
        path = "/labor/kapri-02"
        self.http("/api", dict(query, op="sim.config", config=dict(bridge=True, channel="kapri-02")))
        request = dict(query, op="sim.action", request_id="adapter-aktion-1", action="visit",
                       params=dict(contract_id=4))
        first = self.http(path, request)
        self.assertEqual(first["event"]["source"], "Adapter")
        self.assertTrue(self.http("/api", request)["duplicate"])
        manager = self.http("/api", dict(query, op="state"))
        self.assertEqual(first["event"]["event_id"], manager["access"]["events"][0]["id"])
        self.http("/api", dict(query, op="sim.config", config=dict(channel="neu-03")))
        self.http(path, request, 400)
        self.assertTrue(self.http("/labor/neu-03", request)["duplicate"])
        self.http("/api", dict(query, op="sim.config", config=dict(bridge=False)))
        self.http("/labor/neu-03", query, 400)


class Kanalende(unittest.TestCase):
    def test_idle_socket_and_pending_login_drain_before_backend_close(self):
        import socket
        import sqlite3
        from contextlib import contextmanager
        from app import diagnostics as diag
        from tests.ersatz import substitute
        with tempfile.TemporaryDirectory() as name:
            path = Path(name)/"spiel.sqlite3"
            server = build(path,simulator=True)
            idle, held, release, done = (threading.Event() for _ in range(4))
            original, serve = diag._open, server._serve_request

            @contextmanager
            def pause(target):
                with original(target) as db:
                    trace = diag.current()
                    if trace and trace.op == "login" and not held.is_set():
                        held.set()
                        if not release.wait(10):
                            raise TimeoutError
                    yield db

            def accepted(*args):
                idle.set()
                return serve(*args)

            def end():
                server.server_close()
                done.set()

            server._serve_request = accepted
            listener = threading.Thread(target=server.serve_forever,kwargs={"poll_interval":.02})
            listener.start()
            closer = threading.Thread(target=end)
            try:
                with substitute(diag,"_open",pause), closing(socket.create_connection(server.server_address,timeout=3)), \
                     closing(http.client.HTTPConnection(server.addr,timeout=10)) as client:
                    self.assertTrue(idle.wait(3))
                    client.request("POST","/api",json.dumps(dict(op="login",login="admin")),
                                   {"Origin":"http://"+server.addr,"X-Start":server.secret,
                                    "Content-Type":"application/json"})
                    self.assertTrue(held.wait(5))
                    server.shutdown()
                    listener.join(3)
                    closer.start()
                    try:
                        self.assertFalse(done.wait(.45))
                        self.assertTrue(server.service.backend.alive)
                    finally:
                        release.set()
                    reply = client.getresponse()
                    self.assertEqual(reply.status,200)
                    self.assertTrue(json.loads(reply.read())["session"])
                    self.assertTrue(done.wait(5))
            finally:
                release.set()
                if listener.is_alive():
                    server.shutdown()
                    listener.join(5)
                if closer.ident is None:
                    closer.start()
                closer.join(5)
            self.assertFalse(closer.is_alive())
            with closing(sqlite3.connect(diag.store_path(path),timeout=.1)) as db:
                db.execute("BEGIN EXCLUSIVE")
                db.rollback()
