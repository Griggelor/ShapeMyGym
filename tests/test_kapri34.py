"""Herstellerformate, abweichende Nachrichten, echte Loopback-Aufrufe und CLI."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from copy import deepcopy
from dataclasses import asdict
import json
from pathlib import Path
import subprocess
import sys
import unittest
from types import SimpleNamespace

from app import kapri_api as wire
from app import kapri_probe as probe
from app.common import AppError

MAIN = wire.Terminal("Nord", "020000000000AAAA", "test-main-only", aux="Zweitleser")
OTHER = wire.Terminal("Sued", "020000000000BBBB", "test-other-only", aux="Zweitleser")
ROOT = Path(__file__).resolve().parents[1]


def fixture(kind, **arg):
    return json.dumps({"msgType": kind, "msgArg": {
        "sEUI64": MAIN.eui64, "sToken": MAIN.token, **arg}})


class CloudEvents(unittest.TestCase):
    def setUp(self):
        self.cloud = wire.Cloud([MAIN])

    def test_allowed_events(self):
        self.assertEqual(set(wire.EVENTS), {"on_cloud_keep_alive", "on_inout_digital_input_get_echo",
            "on_mifare_track", "on_ttl_track", "on_fim_finger", "on_keyboard_echo", "on_uart_receive"})
        for kind in ("on_cpu_boot", "ans_cloud_batch"):
            with self.assertRaises(AppError):
                self.cloud.decode(fixture(kind))

    def test_idle_heartbeat_and_event_filter(self):
        device = probe.TestReader(MAIN)
        self.assertIsNone(device.tick(299))
        self.assertEqual(device.payload(wire.KEYBOARD, sKey="7")["msgType"], wire.KEYBOARD)
        self.assertIsNone(device.tick(299))
        self.assertEqual(device.tick(1)["msgType"], wire.KEEP_ALIVE)
        self.assertIsNone(device.tick(0))
        device = probe.TestReader(MAIN, allowed_events=[wire.KEEP_ALIVE], keep_alive_timeout=3)
        self.assertIsNone(device.tick(2))
        self.assertIsNone(device.payload(wire.KEYBOARD, sKey="1"))
        self.assertEqual(device.tick(1)["msgType"], wire.KEEP_ALIVE)
        self.assertIsNone(probe.TestReader(MAIN, allowed_events=[]).tick(86400))
        for invalid in [True, -1, 0, 86401, 2.5]:
            with self.assertRaises(AppError):
                probe.TestReader(MAIN, keep_alive_timeout=invalid)
        with self.assertRaises(AppError):
            probe.TestReader(MAIN, allowed_events=["on_cpu_boot"])

    def test_clock_delta_uses_utc_and_never_timestamps_a_scan(self):
        for stamp, skew in [("2026-03-29 01:00:00",1),("2026-03-29 00:58:59",-60)]:
            item = wire.Event(wire.BATCH, "Nord", "2026-03-29T00:59:59Z", MAIN.eui64,
                              device_utc=stamp)
            self.assertEqual(item.clock_delta, skew)
        scan = self.cloud.decode(fixture(wire.UART, sData="SMG-"+"A"*26, sPosition="main"))
        self.assertIsNone(scan.clock_delta)

    def test_mifare_lengths_and_redaction(self):
        for kind, card in [
            ("atqa_uid", "00040208" + "A5" * 4),
            ("atqa_uid", "00040508" + "A5" * 7),
            ("atqa_uid", "0004ff08" + "A5" * 10),
            ("one_block", "CAFE" * 8), ("three_blocks", "CAFE" * 24),
            ("desfire_file", "sample-track-only"),
        ]:
            item = self.cloud.decode(fixture("on_mifare_track", sPosition="aux", sTrackType=kind, sTrack=card))
            self.assertEqual((item.track_type, item.reader, item.qr), (kind, "Zweitleser", None))
            self.assertNotIn(card, str(asdict(item)))
            self.assertNotIn(MAIN.token, str(asdict(item)))

    def test_ttl_formats_not_a_qr(self):
        for fmt in ("aba_tk2", "wiegand_26", "wiegand_34", "wiegand_free"):
            track = "SMG-" + "A"*26
            item = self.cloud.decode(fixture("on_ttl_track", sPosition="main", sTrackType=fmt, sTrack=track))
            self.assertEqual((item.track_type, item.reader, item.qr), (fmt, "Eingang", None))
            self.assertNotIn(track, str(asdict(item)))

    def test_invalid_tracks(self):
        for kind, fmt, value in [
            (wire.MIFARE, "atqa_uid", "00040A08"+"00"*4),
            (wire.MIFARE, "atqa_uid", "001122"),
            (wire.MIFARE, "three_blocks", "f"*32),
            (wire.MIFARE, "one_block", "X"*32),
            (wire.MIFARE, "desfire_file", ""),
            (wire.MIFARE, "wiegand_34", "01234"),
            (wire.TTL, "other", "01234"),
            (wire.TTL, "aba_tk2", ["0123"]),
            (wire.TTL, "aba_tk2", "012\n3"),
        ]:
            with self.assertRaises(AppError):
                self.cloud.decode(fixture(kind, sPosition="main", sTrackType=fmt, sTrack=value))
        with self.assertRaises(AppError):
            wire.Cloud([wire.Terminal(MAIN.site, MAIN.eui64, MAIN.token)]).decode(
                fixture(wire.TTL, sPosition="aux", sTrackType="aba_tk2", sTrack="01234"))

    def test_presence_and_keyboard_without_contents(self):
        for pos in ("main", "aux"):
            event = self.cloud.decode(fixture("on_fim_finger", sPosition=pos))
            self.assertIsNone(event.qr)
        item = self.cloud.decode(fixture("on_keyboard_echo", sKey="*"))
        self.assertNotIn("*", repr(item))
        for raw in (fixture(wire.KEYBOARD, sKey="12"), fixture(wire.KEYBOARD, sKey=1),
                    fixture(wire.FINGER, sPosition="main", template="invalid"),
                    fixture(wire.FINGER, sPosition="main_expansion")):
            with self.assertRaises(AppError):
                self.cloud.decode(raw)

    def test_only_uart_reaches_original_manager_fixture(self):
        raw = json.loads(wire.fixture_payload("Nord", "SMG-" + "A"*26))
        raw["msgType"] = "on_ttl_track"
        raw["msgArg"].update(sTrackType="wiegand_free", sTrack=raw["msgArg"].pop("sData"))
        with self.assertRaises(AppError):
            wire.read_fixture("Nord", json.dumps(raw))


class CloudBatches(unittest.TestCase):
    def setUp(self):
        self.cloud = wire.Cloud([MAIN, OTHER])
        self.reader = probe.TestReader(MAIN)
        self.received = []
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)

    def start(self, position="main", receiver=None):
        self.port = self.stack.enter_context(wire.loopback(
            self.cloud, receiver or self.received.append, probe_position=position))

    def request(self, reader=None):
        reader = reader or self.reader
        status, content = probe._post(self.port, reader.payload(wire.KEEP_ALIVE))
        self.assertEqual(status, 200)
        return content

    def send(self, payload, expected=200):
        self.assertEqual(probe._post(self.port, payload), (expected, b"null" if expected==200 else b""))

    def test_formats_and_io(self):
        for position, width in [("main", 5), ("main_expansion", 2), ("aux", 2)]:
            self.start(position)
            msg = json.loads(self.request())
            self.assertEqual(msg["msgType"], "ins_cloud_batch")
            arg = msg["msgArg"]
            self.assertIs(type(arg["sMsgId"]), int)
            self.assertIs(arg["bReply"], True)
            self.assertEqual(arg["listBatch"], [
                {"msgType":"ins_cpu_test_node_link", "msgArg":{}},
                {"msgType":"ins_rtc_dt_utc_get", "msgArg":{}},
                {"msgType":"ins_inout_digital_input_get", "msgArg":{"sPosition":position}}])
            # Von Hand aufgebaute Antwort. Kein gemeinsamer Encoder mit dem Testleser.
            answer = {"msgType":"ans_cloud_batch", "msgArg":{
                "sMsgId":arg["sMsgId"], "sEUI64":MAIN.eui64, "sToken":MAIN.token,
                "ucRet":0, "listBatch":[
                    {"msgType":"ans_cpu_test_node_link","msgArg":{"ucRet":0}},
                    {"msgType":"ans_rtc_dt_utc_get","msgArg":{"ucRet":0,"device_dt_utc":"2028-02-29 12:34:56"}},
                    {"msgType":"ans_inout_digital_input_get","msgArg":{"ucRet":0,"bDinValueList":[True]*width}},
                ]}}
            self.send(answer)
            item = self.received[-1]
            self.assertEqual((item.position, item.inputs, item.device_utc, item.return_codes),
                             (position, (True,)*width, "2028-02-29 12:34:56", (0,0,0,0)))
            self.assertIsNone(item.qr)

    def test_each_reply_is_bound_to_matching_device(self):
        self.start()
        other = probe.TestReader(OTHER)
        a = self.reader.answer(self.request())
        b = other.answer(self.request(other))
        wrong = deepcopy(a)
        wrong["msgArg"].update(sEUI64=OTHER.eui64, sToken=OTHER.token)
        self.send(wrong, 409)
        wrong["msgArg"]["sToken"] = MAIN.token
        self.send(wrong, 403)
        self.send(b)
        self.send(a)
        self.assertEqual([e.site for e in self.received[-2:]], ["Sued", "Nord"])

    def test_dropped_superseded_and_late(self):
        self.start()
        lost = self.reader.answer(self.request())
        new = self.reader.answer(self.request())
        self.send(lost, 409)
        self.send(new)
        self.send(new, 409)
        past = self.reader.answer(self.request())
        # Der Empfänger verwendet für die Frist eine vom Systemdatum unabhängige Uhr.
        original = wire.time
        try:
            wire.time = SimpleNamespace(monotonic=lambda: float("inf"))
            self.send(past, 409)
        finally:
            wire.time = original
        self.assertEqual(len([e for e in self.received if e.kind == wire.BATCH]), 1)

    def test_parallel_replies_cannot_repeat(self):
        self.start()
        packet = self.reader.answer(self.request())
        with ThreadPoolExecutor(max_workers=2) as pool:
            result = list(pool.map(lambda p: probe._post(self.port, p)[0], [packet, packet]))
        self.assertEqual(sorted(result), [200, 409])
        self.assertEqual(len(self.received), 2)

    def test_malformed_or_ambiguous_never_reach_receiver(self):
        self.start()
        packet = self.reader.answer(self.request())
        for change in (
                {"ucRet":False}, {"ucRet":123}, {"sMsgId":True}, {"sMsgId":"x"}, {"extra":1},
                {"listBatch":[]}, {"listBatch":{}},
                {"listBatch":list(reversed(packet["msgArg"]["listBatch"]))}):
            broken = deepcopy(packet)
            broken["msgArg"].update(change)
            self.send(broken, 400)
        for index, content in (
                (0, {"ucRet":0.0}), (0, {"ucRet":0, "sData":42}),
                (1, {"ucRet":0, "device_dt_utc":"2026-02-29 12:34:56"}),
                (1, {"ucRet":0, "device_dt_utc":"2026-01-01T00:00:00Z"}),
                (1, {"ucRet":5, "device_dt_utc":"2026-01-01 00:00:00"}),
                (2, {"ucRet":0, "bDinValueList":[False, False]}),
                (2, {"ucRet":0, "bDinValueList":[0]*5})):
            broken = deepcopy(packet)
            broken["msgArg"]["listBatch"][index]["msgArg"] = content
            self.send(broken, 400)
        self.assertEqual([e.kind for e in self.received], [wire.KEEP_ALIVE])
        self.send(packet)

    def test_device_failure_visible_without_false_measurements(self):
        self.start()
        packet = self.reader.answer(self.request())
        packet["msgArg"]["listBatch"][1]["msgArg"] = {"ucRet":5}
        self.send(packet)
        self.assertEqual(self.received[-1].return_codes, (0,0,5,0))
        self.assertIsNone(self.received[-1].device_utc)
        packet = self.reader.answer(self.request())
        packet["msgArg"].update(ucRet=255, listBatch=[])
        self.send(packet)
        self.assertEqual(self.received[-1].return_codes, (255,))
        self.assertEqual(self.received[-1].inputs, ())

    def test_no_active_command_passthrough(self):
        self.start(receiver=lambda _: {"instruction":"unexpected"})
        reply = self.request()
        self.assertNotIn(b"unexpected", reply)
        self.send(self.reader.payload(wire.KEYBOARD, sKey="x"))
        for bad in [None, [], {"msgType":"other"}, {"msgType":"ins_cloud_batch","msgArg":{}},
                    {"msgType":"ins_cloud_batch","msgArg":{"sMsgId":1,"bReply":True,"listBatch":[{}]*3}}]:
            with self.assertRaises(AppError):
                self.reader.answer(json.dumps(bad).encode("ascii"))

    def test_inactive_session_and_no_answer_after_receiver_error(self):
        with self.assertRaises(AppError):
            self.start("unmapped")
        self.start()
        packet = self.reader.answer(self.request())
        with wire.loopback(self.cloud, self.received.append) as port:
            self.assertEqual(probe._post(port, packet), (400,b""))
        with wire.loopback(self.cloud, self.received.append, probe_position="main") as port:
            self.assertEqual(probe._post(port, packet), (409,b""))
        def fail(event):
            raise RuntimeError("private")
        with wire.loopback(self.cloud, fail, probe_position="main") as port:
            self.assertEqual(probe._post(port, self.reader.payload(wire.KEEP_ALIVE)), (503,b""))


class KapriProbe(unittest.TestCase):
    def test_existing_provider_binding_is_preserved_and_unused(self):
        from app import providers
        class NoBackend:
            def exchange(self, message):
                raise AssertionError("Aufruf des Spielpartners während der isolierten Probe")
        with providers.use(NoBackend(), "Nord"):
            self.assertTrue(probe.run_probe("Nord")["passed"])
            self.assertTrue(providers.active())

    def test_cli_json_uses_disposable_data(self):
        result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "kapri_probe.py"), "--json"],
                                cwd=ROOT, timeout=30, check=True, capture_output=True)
        self.assertEqual(result.stderr, b"")
        for sensitive in (b"sToken", b"sEUI64", b"sData", b"SMG-", b"test-main-only", b".sqlite3"):
            self.assertNotIn(sensitive, result.stdout)
        parsed = json.loads(result.stdout)
        self.assertTrue(parsed["passed"])
        self.assertEqual([x["site"] for x in parsed["sites"]], ["Nord", "Sued"])
        for entry in parsed["sites"]:
            self.assertTrue(entry["passed"])
            self.assertEqual(len(entry["checks"]), 15)
            self.assertEqual(entry["messages"], 14)

    def test_site_and_unexpected_ack(self):
        with self.assertRaises(AppError):
            probe.run_probe("fremd")
        send = probe._post

        def noisy(port, packet):
            status, body = send(port, packet)
            if packet["msgType"] == wire.UART:
                return status, b'{"unexpected":"data"}'
            return status, body

        try:
            probe._post = noisy
            item = probe.run_probe("Nord")
        finally:
            probe._post = send
        self.assertFalse(item["passed"])
        self.assertEqual(sum(not x["passed"] for x in item["checks"]), 4)


class ManagerAccess(unittest.TestCase):
    def setUp(self):
        from tempfile import TemporaryDirectory
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def verify(self, manager, path):
        from contextlib import closing
        from app.db import connect

        def run(user, site="Nord", **options):
            session = manager.request("", "login", {"login":user})["session"]
            return manager.request(session, "access.kapriProbe", {"_site":site, **options})

        def snapshot():
            with closing(connect(path)) as con:
                return [list(map(tuple,con.execute("SELECT * FROM "+table+" ORDER BY 1")))
                        for table in ("contracts","access_tickets","access_events")]

        before = snapshot()
        self.assertTrue(run("technik")["passed"])
        self.assertEqual(run("admin","Sued")["site"], "Sued")
        for user, site, options in [
            ("mitglied","Nord",{}), ("service","Nord",{}), ("finanzen","Nord",{}),
            ("technik","Sued",{}), ("admin","Nord",{"port":1234}),
            ("admin","Sued",{"raw":"never-used"})]:
            with self.assertRaises(AppError):
                run(user,site,**options)
        self.assertEqual(before, snapshot())

    def test_isolated_studio(self):
        from app.server import Service
        path = self.root / "verwaltung.sqlite3"
        self.verify(Service(path), path)

    def test_local_partner_profile(self):
        from app.partner_manager import PartnerService
        path = self.root / "verwaltung.sqlite3"
        manager = PartnerService(path, {"version":1,"mode":"local"})
        self.addCleanup(manager.backend.close)
        self.verify(manager, path)

    def test_gateway(self):
        from app import lab_store
        from app.lab import Gateway
        path = lab_store.slot_path(2, self.root)
        manager = Gateway(path)
        self.addCleanup(manager.backend.close)
        self.verify(manager, lab_store.components(path)[1])
