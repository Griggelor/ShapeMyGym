"""Empfangsprofil für Kapri Online CLOUD v1.05. Keine Schaltbefehle."""
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from http.server import HTTPServer
from .loopback_http import LoopbackHandler
import json
import re
import secrets
import threading
import time

from .common import AppError, SITES, ensure, now, strict_json

UART = "on_uart_receive"
INPUT = "on_inout_digital_input_get_echo"
KEEP_ALIVE = "on_cloud_keep_alive"
TTL = "on_ttl_track"
MIFARE = "on_mifare_track"
KEYBOARD = "on_keyboard_echo"
FINGER = "on_fim_finger"
BATCH = "ans_cloud_batch"
POSITIONS = ("main", "main_expansion", "aux")
EVENTS = (UART, INPUT, KEEP_ALIVE, TTL, MIFARE, KEYBOARD, FINGER)
MAX_BYTES = 8192
# Lokales Empfangsprofil. Eine tatsächlich eingesetzte Firmware muss den leeren
# Batch im Geräteversuch bestätigen. Ein HTTP-Erfolg ist keine Türfreigabe.
ACK = b'{"msgType":"ins_cloud_batch","msgArg":{"bReply":false,"listBatch":[]}}'


def _check(valid, code, message, status=400):
    ensure(valid, message, code="KAPRI_" + code, field="raw", status=status)


def _token_ok(value):
    return (type(value) is str and 0 < len(value) <= 500 and value.isprintable()
            and bool(value.strip()))


@dataclass(frozen=True)
class Terminal:
    """Ein Gerät, fest an genau ein Studio und dessen Lesereingänge gebunden."""
    site: str
    eui64: str
    token: str = field(repr=False)
    main: str | None = "Eingang"
    aux: str | None = None

    def __post_init__(self):
        _check(self.site in SITES and type(self.eui64) is str
               and re.fullmatch(r"[a-fA-F0-9]{16}", self.eui64)
               and _token_ok(self.token) and self.main != self.aux
               and all(r in ("Eingang", "Zweitleser", None) for r in (self.main, self.aux)),
               "CONFIG", "Standort, EUI64, Lesereingänge und Gerätekennung prüfen.")


@dataclass(frozen=True)
class Event:
    """Die Gerätezeit stammt nur aus der RTC-Abfrage, nie aus der QR-Lesung."""
    kind: str
    site: str
    received_utc: str
    eui64: str = field(repr=False)
    position: str | None = None
    reader: str | None = None
    qr: str | None = field(default=None, repr=False)
    inputs: tuple = ()
    track_type: str | None = None
    msg_id: int | None = None
    device_utc: str | None = None
    return_codes: tuple = ()

    @property
    def clock_delta(self):
        """UTC-Gerätezeit minus Empfang, einschließlich Transport und Rundung auf Sekunden."""
        if self.device_utc is None:
            return None
        received = datetime.fromisoformat(self.received_utc.removesuffix("Z"))
        return int((datetime.fromisoformat(self.device_utc) - received).total_seconds())


def _inputs(pos, values):
    _check(pos in POSITIONS and type(values) is list
           and len(values) == (5 if pos == "main" else 2)
           and all(type(v) is bool for v in values),
           "INPUT", "Anzahl und Wahrheitswerte der digitalen Eingänge prüfen.")
    return tuple(values)


def _track_type(kind, value, track):
    # Nur die Formatangabe weiterreichen. Kartendaten gelangen nicht ins Ereignis.
    valid = (type(track) is str and bool(track.strip()) and track.isprintable())
    if kind == TTL:
        valid = valid and value in ("aba_tk2", "wiegand_26", "wiegand_34", "wiegand_free")
    elif value == "atqa_uid":
        valid = valid and re.fullmatch(r"[a-fA-F0-9]{4}(?:0[0-6]|[fF]{2})[a-fA-F0-9]{2}"
                                       r"(?:[a-fA-F0-9]{8}|[a-fA-F0-9]{14}|[a-fA-F0-9]{20})", track)
    elif value in ("one_block", "three_blocks"):
        valid = valid and len(track) == (32 if value == "one_block" else 96) and re.fullmatch(
            r"[a-fA-F0-9]+", track)
    else:
        valid = valid and value == "desfire_file"
    _check(valid, "TRACK", "Kartenformat oder Länge der gelesenen Daten prüfen.")
    return value


class Cloud:
    def __init__(self, terminals):
        self._devices = {}
        for terminal in terminals:
            _check(isinstance(terminal, Terminal)
                   and terminal.eui64.upper() not in self._devices,
                   "CONFIG", "Jede EUI64 darf nur einmal zugeordnet sein.")
            self._devices[terminal.eui64.upper()] = terminal
        _check(self._devices, "CONFIG", "Zuerst ein Gerät zuordnen.")

    def decode(self, raw, *, _session=None):
        """Prüft die JSON-Nutzlast vor einer Übergabe an die Fachlogik."""
        received = now()
        _check(type(raw) in (str, bytes) and 0 < len(raw) <= MAX_BYTES,
               "SIZE", "Die Gerätenachricht ist leer oder zu groß.", 413)
        if isinstance(raw, str):
            _check(len(raw.encode("utf-8", "surrogatepass")) <= MAX_BYTES,
                   "SIZE", "Die Gerätenachricht ist zu groß.", 413)
        try:
            msg = strict_json(raw)
        except AppError as error:
            raise AppError(str(error), code=error.code, field="raw", line=error.line) from None
        _check(type(msg) is dict and set(msg) == {"msgType", "msgArg"}
               and type(msg["msgArg"]) is dict,
               "FIELDS", "Die Felder msgType und msgArg der Gerätenachricht prüfen.")
        kind, arg = msg["msgType"], msg["msgArg"]
        eui, token = arg.get("sEUI64"), arg.get("sToken")
        device = (self._devices.get(eui.upper())
                  if type(eui) is str and re.fullmatch(r"[a-fA-F0-9]{16}", eui) else None)
        _check(device and _token_ok(token) and secrets.compare_digest(
            device.token.encode("utf-8"), token.encode("utf-8")),
            "AUTH", "Die Gerätezuordnung oder die Anmeldung ist ungültig.", 403)
        if kind == BATCH and _session is not None:
            return _session.answer(arg, device, received)
        _check(kind in EVENTS, "TYPE", "Ereignistyp am Lesegerät prüfen.")
        fields = {"sEUI64", "sToken"}
        if kind == UART:
            fields.update(("sPosition", "sData"))
        elif kind == INPUT:
            fields.update(("sPosition", "bDinValueList"))
        elif kind in (TTL, MIFARE):
            fields.update(("sPosition", "sTrackType", "sTrack"))
        elif kind == KEYBOARD:
            fields.add("sKey")
        elif kind == FINGER:
            fields.add("sPosition")
        _check(set(arg) == fields, "FIELDS", "Die für dieses Geräteereignis erforderlichen Felder prüfen.")
        pos = arg.get("sPosition")
        common = dict(kind=kind, site=device.site, received_utc=received,
                      eui64=device.eui64.upper(), position=pos)
        if kind == KEEP_ALIVE:
            return Event(**common)
        if kind == INPUT:
            return Event(**common, inputs=_inputs(pos, arg["bDinValueList"]))
        if kind == KEYBOARD:
            _check(type(arg["sKey"]) is str and len(arg["sKey"]) == 1,
                   "KEY", "Die Meldung muss genau eine Taste enthalten.")
            return Event(**common)
        if kind == FINGER:
            _check(pos in ("main", "aux"), "READER", "Sensorposition prüfen.")
            return Event(**common)
        reader = device.main if pos == "main" else device.aux if pos == "aux" else None
        _check(reader, "READER", "Diese Leserposition ist dem Gerät nicht zugeordnet.")
        if kind in (TTL, MIFARE):
            return Event(**common, reader=reader,
                         track_type=_track_type(kind, arg["sTrackType"], arg["sTrack"]))
        qr = arg["sData"]
        _check(type(qr) is str and len(qr.encode("utf-8")) <= 900
               and re.fullmatch(r"SMG-[A-Z2-7]{26}(?:\r\n?|\n)?", qr),
               "QR", "Im Feld sData fehlt ein gültiger QR-Inhalt. Den vollständigen Code neu scannen.")
        return Event(**common, reader=reader, qr=qr.rstrip("\r\n"))


def _return_code(code):
    _check(type(code) is int and code in (0, 1, 2, 3, 4, 5, 6, 255),
           "BATCH", "Unbekannter Rückgabecode der Geräteprobe.")
    return code


class _ReadOnly:
    """Ein fester Prüfauftrag je Gerät. Kein frei wählbarer Anweisungsinhalt."""
    def __init__(self, position):
        _check(position in POSITIONS, "CONFIG", "Anschluss für die Kontaktprobe auswählen.")
        self.position = position
        self.pending = {}
        self.sequence = secrets.randbelow(1_000_000_000)

    def response(self, event):
        if event.kind != KEEP_ALIVE:
            return b"null"
        # Der HTTPServer verarbeitet Aufträge nacheinander. Ein neues Lebenszeichen
        # ersetzt den alten Auftrag auch bei Verlust des vorigen Antwortpakets.
        self.sequence += 1
        self.pending[event.eui64] = (self.sequence, time.monotonic() + 5)
        commands = [
            {"msgType": "ins_cpu_test_node_link", "msgArg": {}},
            {"msgType": "ins_rtc_dt_utc_get", "msgArg": {}},
            {"msgType": "ins_inout_digital_input_get", "msgArg": {"sPosition": self.position}},
        ]
        return json.dumps({"msgType": "ins_cloud_batch", "msgArg": {
            "bReply": True, "sMsgId": self.sequence, "listBatch": commands}}).encode("ascii")

    def answer(self, arg, device, received):
        ident = arg.get("sMsgId")
        _check(set(arg) == {"sEUI64", "sToken", "sMsgId", "ucRet", "listBatch"}
               and type(ident) is int and type(arg["listBatch"]) is list,
               "BATCH", "Die Antwort auf den Prüfauftrag ist unvollständig.")
        eui = device.eui64.upper()
        pending = self.pending.get(eui)
        _check(pending and pending[0] == ident and time.monotonic() < pending[1],
               "CORRELATION", "Die Rückmeldung passt zu keiner offenen Geräteprobe.", 409)
        codes = [_return_code(arg["ucRet"])]
        results = arg["listBatch"]
        expected = () if codes[0] else (
            ("ans_cpu_test_node_link", None),
            ("ans_rtc_dt_utc_get", "device_dt_utc"),
            ("ans_inout_digital_input_get", "bDinValueList"))
        _check(len(results) == len(expected), "BATCH", "Anzahl der Geräteantworten prüfen.")
        inputs, stamp = (), None
        for result, (kind, key) in zip(results, expected):
            _check(type(result) is dict and set(result) == {"msgType", "msgArg"}
                   and result["msgType"] == kind and type(result["msgArg"]) is dict,
                   "BATCH", "Reihenfolge und Typ der Geräteantworten prüfen.")
            data = result["msgArg"]
            code = _return_code(data.get("ucRet"))
            codes.append(code)
            _check(set(data) == ({"ucRet"} if code or key is None else {"ucRet", key}),
                   "BATCH", "Datenfelder der Geräteantwort prüfen.")
            if code:
                continue
            if key == "device_dt_utc":
                stamp = data[key]
                _check(type(stamp) is str and re.fullmatch(
                    r"[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}", stamp),
                    "TIME", "UTC-Gerätezeit im Format JJJJ-MM-TT HH:MM:SS erwartet.")
                try:
                    datetime.fromisoformat(stamp)
                except ValueError:
                    raise AppError("Die Uhrzeit des Geräts ist ungültig.",
                                   code="KAPRI_TIME", field="raw") from None
            elif key == "bDinValueList":
                inputs = _inputs(self.position, data[key])
        del self.pending[eui]
        return Event(BATCH, device.site, received, eui, position=self.position,
                     msg_id=ident, device_utc=stamp, inputs=inputs, return_codes=tuple(codes))


_FIXTURES = tuple(
    Terminal(site, f"020000000000{index:02d}{number:02d}", f"nur-test-{site}-{number}", reader)
    for index, site in enumerate(("Nord", "Sued"), 1)
    for number, reader in enumerate(("Eingang", "Zweitleser"), 1)
)
_FIXTURE_CLOUD = Cloud(_FIXTURES)


def fixture_payload(site, token, reader="Eingang"):
    """Testgerät mit synthetischer 16-stelliger EUI64, keine echten Gerätekennungen."""
    device = next((t for t in _FIXTURES if t.site == site and t.main == reader), None)
    _check(device, "READER", "Teststandort und Lesegerät prüfen.")
    return json.dumps({"msgType": UART, "msgArg": {
        "sEUI64": device.eui64, "sToken": device.token, "sPosition": "main", "sData": token}})


def read_fixture(site, raw):
    event = _FIXTURE_CLOUD.decode(raw)
    _check(event.site == site, "READER", "Das Testgerät gehört zu einem anderen Standort.")
    _check(event.kind == UART, "TYPE", "Eine QR-Lesung wird erwartet.")
    return event.reader, event.qr


class _Handler(LoopbackHandler):
    """Lokaler HTTP-Prüfstand mit einem Auftrag je Verbindung und ohne Daten im Log."""
    def log_message(self, *args):
        pass

    def send_error(self, code, message=None, explain=None):
        # Auch vor do_POST keine unbekannten Textteile an die Gegenstelle spiegeln.
        self._reply(code)

    def _reply(self, status, body=b""):
        self.close_connection = True
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        if body:
            self.wfile.write(body)

    def do_POST(self):
        if self.path != self.server.path:
            return self._reply(404)
        if (self.headers.get_all("Host") != [f"127.0.0.1:{self.server.server_port}"]
                or self.headers.get_all("Origin")):
            return self._reply(403)
        if any(self.headers.get_all(h) for h in ("Transfer-Encoding", "Content-Encoding", "Expect")):
            return self._reply(400)
        types = self.headers.get_all("Content-Type", [])
        if (len(types) != 1
                or not re.fullmatch(r'application/json(?:\s*;\s*charset=(?:utf-8|"utf-8"))?', types[0], re.I)):
            return self._reply(415)
        lengths = self.headers.get_all("Content-Length", [])
        if len(lengths) != 1 or not re.fullmatch(r"[1-9][0-9]{0,8}", lengths[0]):
            return self._reply(400)
        length = int(lengths[0])
        if length > MAX_BYTES:
            return self._reply(413)
        raw = self.rfile.read(length)
        if len(raw) != length:
            return self._reply(400)
        try:
            event = self.server.cloud.decode(raw, _session=self.server.diagnostic)
        except AppError as error:
            return self._reply(error.status)
        try:
            # Nie eine Antwort des Empfängers als Geräteanweisung zurückgeben.
            self.server.receive(event)
        except Exception:
            return self._reply(503)
        session = self.server.diagnostic
        self._reply(200, session.response(event) if session else ACK)


class _LocalServer(HTTPServer):
    def get_request(self):
        sock, addr = super().get_request()
        sock.settimeout(2)
        return sock, addr

    def handle_error(self, request, client_address):
        # Auch Verbindungsfehler dürfen keine Geräteinhalte protokollieren.
        pass


@contextmanager
def loopback(cloud, receive, path="/kapri", *, probe_position=None):
    """Bewusst nur für lokale HTTP-Proben. Empfänger läuft in eigenem Thread."""
    _check(isinstance(cloud, Cloud) and callable(receive) and type(path) is str
           and re.fullmatch(r"/[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*", path),
           "CONFIG", "Empfänger und lokaler Pfad für die Geräteprobe fehlen.")
    with _LocalServer(("127.0.0.1", 0), _Handler) as server:
        server.path, server.cloud, server.receive = path, cloud, receive
        server.diagnostic = _ReadOnly(probe_position) if probe_position is not None else None
        worker = threading.Thread(target=server.serve_forever, args=(.05,), daemon=True)
        worker.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            worker.join(timeout=3)
