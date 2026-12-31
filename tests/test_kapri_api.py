"""Empfangsvertrag mit künstlichen Geräten, lokalem HTTP und Wegwerfbestand."""
from contextlib import closing, redirect_stderr
from http.client import HTTPConnection
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from app import access, db, kapri_api as kapri
from app.common import AppError


QR = "SMG-" + "A" * 26
EUI = "02FE0000000012AA"
KEY = "Probe-Ä-012345"
DEVICE = kapri.Terminal("Nord", EUI, KEY, aux="Zweitleser")


def payload(kind=kapri.UART, **values):
    args = {"sEUI64": EUI, "sToken": KEY}
    if kind == kapri.UART:
        args.update(sData=QR, sPosition="main")
    args.update(values)
    return json.dumps({"msgType": kind, "msgArg": args}, ensure_ascii=False).encode("utf-8")


class KapriContract(unittest.TestCase):
    def setUp(self):
        self.cloud = kapri.Cloud([DEVICE])

    def test_fixture_sites_and_readers(self):
        for site, other in (("Nord", "Sued"), ("Sued", "Nord")):
            for reader in access.READERS:
                raw = kapri.fixture_payload(site, QR, reader)
                self.assertRegex(json.loads(raw)["msgArg"]["sEUI64"], "^[0-9A-F]{16}$")
                self.assertEqual(kapri.read_fixture(site, raw), (reader, QR))
                with self.assertRaises(AppError):
                    kapri.read_fixture(other, raw)
                with self.assertRaises(AppError):
                    kapri.read_fixture(site, raw.replace("nur-test", "ungueltig"))

    def test_ambiguous_or_unusable_terminal(self):
        for site, eui, key in (("Fremd", EUI, KEY), ("Nord", "TEST-Nord-1", KEY),
                               ("Sued", EUI, ""), ("Nord", EUI, "x" * 501)):
            with self.assertRaises(AppError):
                kapri.Terminal(site, eui, key)
        with self.assertRaises(AppError):
            kapri.Cloud([DEVICE, kapri.Terminal("Sued", EUI.lower(), "anders")])
        with self.assertRaises(AppError):
            kapri.Terminal("Nord", EUI, KEY, aux="Eingang")
        with self.assertRaises(AppError):
            kapri.Cloud([])

    def test_uart_positions_data_and_redaction(self):
        for position, name in (("main", "Eingang"), ("aux", "Zweitleser")):
            for ending in ("", "\r", "\n", "\r\n"):
                event = self.cloud.decode(payload(sEUI64=EUI.lower(), sPosition=position, sData=QR + ending))
                self.assertEqual((event.site, event.reader, event.qr), ("Nord", name, QR))
                self.assertTrue(event.received_utc.endswith("Z"))
                self.assertNotIn(QR, repr(event))
                self.assertNotIn(KEY, repr(DEVICE))
                self.assertNotIn(KEY, repr(event))
        with self.assertRaises(AppError):
            kapri.Cloud([kapri.Terminal("Nord", EUI, KEY)]).decode(payload(sPosition="aux"))

    def test_invalid_identity_and_forged_event(self):
        for params in ({"sToken": "falsch"}, {"sToken": [KEY]}, {"sEUI64": None},
                       {"sEUI64": "02FE0000000012AB"}, {"sPosition": "main_expansion"},
                       {"sData": QR[:10]}, {"sData": QR * 2}, {"sData": QR + "\n\n"},
                       {"sData": True}, {"sData": "Ä" * 451}, {"sData": "SMG-" + "0" * 26},
                       {"site": "Sued"}, {"sMsgId": 1}, {"role": "admin"}):
            with self.assertRaises(AppError) as err:
                self.cloud.decode(payload(**params))
            self.assertNotIn(QR, str(err.exception))
            self.assertNotIn(KEY, str(err.exception))
            self.assertEqual(err.exception.field, "raw")

    def test_duplicate_invalid_utf8_and_bad_shape(self):
        doubled = payload().replace(b'"sData":', b'"sData":"extra","sData":')
        for raw in (doubled, b"\xff", b"[]", b'{"msgType":{}}', b"x"*8193, b"{}",
                    payload("ans_cloud_batch"), payload("on_ttl_track")):
            with self.assertRaises(AppError):
                self.cloud.decode(raw)

    def test_keep_alive_is_no_scan(self):
        event = self.cloud.decode(payload(kapri.KEEP_ALIVE))
        self.assertEqual((event.kind, event.qr, event.reader), (kapri.KEEP_ALIVE, None, None))
        with self.assertRaises(AppError):
            self.cloud.decode(payload(kapri.KEEP_ALIVE, sData=QR))

    def test_digital_inputs_are_telemetry_only(self):
        for pos, n in (("main", 5), ("main_expansion", 2), ("aux", 2)):
            values = [True] + [False] * (n - 1)
            event = self.cloud.decode(payload(kapri.INPUT, sPosition=pos, bDinValueList=values))
            self.assertEqual((event.inputs, event.qr, event.reader), (tuple(values), None, None))
            for invalid in ([True] * (n+1), [1] * n, 0, "0" * n):
                with self.assertRaises(AppError):
                    self.cloud.decode(payload(kapri.INPUT, sPosition=pos, bDinValueList=invalid))
        with self.assertRaises(AppError):
            self.cloud.decode(payload(kapri.INPUT, sPosition="main", bDinValue_list=[False]*5))


def post(port, raw, path="/test/cloud", **headers):
    with closing(HTTPConnection("127.0.0.1", port, timeout=4)) as conn:
        conn.request("POST", path, raw, {"Content-Type": "application/json", **headers})
        response = conn.getresponse()
        return response.status, response.read()


class KapriLoopback(unittest.TestCase):
    def test_post_rejections_do_not_reach_handler(self):
        events = []
        with kapri.loopback(kapri.Cloud([DEVICE]), events.append, "/test/cloud") as port:
            self.assertEqual(post(port, payload(), "/other"), (404, b""))
            self.assertEqual(post(port, payload(sToken="falsch")), (403, b""))
            self.assertEqual(post(port, payload(), Host="fremd.invalid"), (403, b""))
            self.assertEqual(post(port, payload(), Origin="https://fremd.invalid"), (403, b""))
            self.assertEqual(post(port, payload(), **{"Content-Type": "text/plain"}), (415, b""))
            self.assertEqual(post(port, payload(), **{"Transfer-Encoding": "chunked"}), (400, b""))
            self.assertEqual(post(port, b"!" * 8193), (413, b""))
            self.assertEqual(post(port, b"bad"), (400, b""))
            self.assertEqual(events, [])

    def test_reply_contains_no_commands_even_if_receiver_returns_data(self):
        with kapri.loopback(kapri.Cloud([DEVICE]), lambda event: event.qr, "/test/cloud") as port:
            status, body = post(port, payload(), **{"Content-Type": "application/json; charset=utf-8"})
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(body), {"msgType":"ins_cloud_batch",
                             "msgArg":{"bReply":False, "listBatch":[]}})

    def test_callback_failure_returns_no_private_data(self):
        def fail(event):
            raise RuntimeError(event.qr + KEY)
        capture = StringIO()
        with redirect_stderr(capture), kapri.loopback(kapri.Cloud([DEVICE]), fail, "/test/cloud") as port:
            self.assertEqual(post(port, payload()), (503, b""))
        self.assertNotIn(QR, capture.getvalue())
        self.assertNotIn(KEY, capture.getvalue())

    def test_http_to_manager_duplicate_and_site_boundary(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "probe.sqlite3"
            db.setup(path)
            ctx = dict(site="Nord", role="service", user="test", member_id=None)
            with closing(db.connect(path)) as con, con:
                con.execute("BEGIN IMMEDIATE")
                baseline = con.execute("SELECT max(id) FROM access_events").fetchone()[0] or 0
                token = access.handle(con, ctx, "issue", {"contract_id":4})["token"]
            decisions = []
            def record(event):
                if event.kind != kapri.UART:
                    return
                with closing(db.connect(path)) as con, con:
                    con.execute("BEGIN IMMEDIATE")
                    answer = access.handle(con, dict(ctx, site=event.site), "scan",
                        dict(reader=event.reader, token=event.qr, clock="12:00"))
                decisions.append(answer["decision"])
            other = kapri.Terminal("Sued", "02000000000000FB", "anderer-standort")
            with kapri.loopback(kapri.Cloud([DEVICE, other]), record, "/test/cloud") as port:
                for raw in (payload(kapri.KEEP_ALIVE),
                            payload(kapri.INPUT, sPosition="main", bDinValueList=[False]*5),
                            payload(sEUI64=other.eui64, sToken=other.token, sData=token),
                            payload(sData=token), payload(sData=token, sPosition="aux")):
                    self.assertEqual(post(port, raw), (200, kapri.ACK))
            self.assertEqual(decisions, ["denied", "granted", "denied"])
            with closing(db.connect(path)) as con:
                counts = dict(con.execute("SELECT id,visits FROM contracts WHERE id IN (4,14)"))
                self.assertEqual(counts, {4:9, 14:10})
                grants = con.execute("SELECT site,contract_id FROM access_events WHERE id>? AND decision='granted'", (baseline,))
                self.assertEqual(list(map(tuple, grants)), [("Nord", 4)])
