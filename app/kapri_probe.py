"""Isolierter CLOUD-Probelauf. Weder Benutzerbestand noch echte Geräte beteiligt."""
from contextlib import closing
from datetime import datetime, timezone
from http.client import HTTPConnection
import json
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory

from . import access, db, providers
from . import kapri_api as wire
from .common import SITES, ensure, sim_time, strict_json


def _post(port, payload):
    """Der Empfänger ist ausschließlich ein lokal gestarteter Testserver."""
    raw = json.dumps(payload, allow_nan=False).encode("ascii")
    with closing(HTTPConnection("127.0.0.1", port, timeout=3)) as conn:
        conn.request("POST", "/kapri", raw, {"Content-Type": "application/json"})
        reply = conn.getresponse()
        return reply.status, reply.read(wire.MAX_BYTES + 1)


class TestReader:
    """Virtuelles Gerät für eine feste, ausschließlich lesende Diagnosefolge."""
    def __init__(self, device, *, allowed_events=wire.EVENTS, keep_alive_timeout=300):
        ensure(type(keep_alive_timeout) is int and 1 <= keep_alive_timeout <= 86400,
               "Für das Lebenszeichen 1 bis 86400 Sekunden wählen.")
        ensure(type(allowed_events) in (tuple, list) and all(k in wire.EVENTS for k in allowed_events),
               "Nur unterstützte Kapri-Ereignisse auswählen.")
        self.device = device
        self.allowed = frozenset(allowed_events)
        self.interval = keep_alive_timeout
        self.idle = 0
        self.inputs = {"main": [False]*5, "main_expansion": [False]*2, "aux": [False]*2}

    def payload(self, kind, **arg):
        if kind != wire.BATCH:
            if kind not in self.allowed:
                return None
            self.idle = 0
        return {"msgType": kind, "msgArg": {
            **arg, "sEUI64": self.device.eui64, "sToken": self.device.token}}

    def tick(self, seconds):
        """Virtuelle Ruhezeit bis zur nächsten Sendung. Keine Paketflut nach einer Pause."""
        ensure(type(seconds) is int and seconds >= 0, "Nur ganze, positive Zeitintervalle verwenden.")
        if wire.KEEP_ALIVE in self.allowed:
            self.idle += seconds
            if self.idle >= self.interval:
                return self.payload(wire.KEEP_ALIVE)
        return None

    def answer(self, body):
        ensure(type(body) is bytes and 0 < len(body) <= wire.MAX_BYTES)
        msg = strict_json(body)
        ensure(type(msg) is dict and set(msg) == {"msgType", "msgArg"}
               and msg["msgType"] == "ins_cloud_batch")
        arg = msg["msgArg"]
        ensure(type(arg) is dict and set(arg) == {"sMsgId", "bReply", "listBatch"}
               and type(arg["sMsgId"]) is int and arg["bReply"] is True)
        instructions = arg["listBatch"]
        ensure(type(instructions) is list and len(instructions) == 3)
        # Exakter Vergleich. Selbst zusätzliche Parameter oder eine andere
        # Reihenfolge sind für den lokalen Testleser keine gültige Probe.
        position = next((p for p in wire.POSITIONS if instructions == [
            {"msgType": "ins_cpu_test_node_link", "msgArg": {}},
            {"msgType": "ins_rtc_dt_utc_get", "msgArg": {}},
            {"msgType": "ins_inout_digital_input_get", "msgArg": {"sPosition": p}}]), None)
        ensure(position is not None, "Die Geräteprobe enthält eine unbekannte Anweisung.")
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        return self.payload("ans_cloud_batch", ucRet=0, sMsgId=arg["sMsgId"], listBatch=[
            {"msgType": "ans_cpu_test_node_link", "msgArg": {"ucRet": 0}},
            {"msgType": "ans_rtc_dt_utc_get", "msgArg": {"ucRet": 0, "device_dt_utc": stamp}},
            {"msgType": "ans_inout_digital_input_get",
             "msgArg": {"ucRet": 0, "bDinValueList": list(self.inputs[position])}}])


def _terminal(site):
    return wire.Terminal(site, f"0200000000000{SITES.index(site)+1}AB",
                         secrets.token_urlsafe(24), aux="Zweitleser")


def run_probe(site):
    """Prüft eine frische Verwaltungsinstanz. Nur unkritische Prüfergebnisse ausgeben."""
    ensure(site in SITES, "Standort für die Leserprobe auswählen.", field="site")
    other_site = next(s for s in SITES if s != site)
    reader, foreign = TestReader(_terminal(site)), TestReader(_terminal(other_site))
    checks = []
    messages = 0

    def check(name, passed, detail):
        checks.append({"name": name, "passed": bool(passed), "detail": detail})

    with TemporaryDirectory(prefix="smg-kapri-") as folder:
        path = Path(folder) / "probe.sqlite3"
        # Fiktiver, konstanter Geschäftstag. Die QR-Frist läuft in Echtzeit.
        day = "2026-12-27T12:00:00"
        # Bei einem Aufruf aus der Spielwelt darf die Demo-Initialisierung
        # keinen Zahlungsvorgang im umliegenden Partnerprozess anstoßen.
        with providers.use(None, site), sim_time(day, elapsed=0):
            db.setup(path)
            with closing(db.connect(path)) as con, con:
                con.execute("BEGIN IMMEDIATE")
                ctx = dict(site=site, role="service", user="probe", member_id=None)
                contract = con.execute(
                    "SELECT id FROM contracts WHERE site=? AND kind='ten'", (site,)).fetchone()[0]
                def issue():
                    return access.handle(con, ctx, "issue", dict(contract_id=contract))["token"]

                expired = issue()
                con.execute("UPDATE access_tickets SET expires=issued WHERE contract_id=?", (contract,))
                code = issue()
                baseline = con.execute("SELECT max(id) FROM access_events").fetchone()[0]

        decisions, signals = [], []

        def receive(event):
            if event.kind != wire.UART:
                signals.append(event)
                return
            with sim_time(day, elapsed=0), closing(db.connect(path)) as con, con:
                con.execute("BEGIN IMMEDIATE")
                result = access.handle(con, dict(ctx, site=event.site), "scan",
                                       dict(token=event.qr, reader=event.reader))
            decisions.append((event.site, event.reader, result["decision"], result["reason"]))

        cloud = wire.Cloud([reader.device, foreign.device])
        with wire.loopback(cloud, receive, probe_position="main") as port:
            def send(payload):
                nonlocal messages
                messages += 1
                return _post(port, payload)

            def scan(who, token, position="main"):
                return who.payload(wire.UART, sData=token + "\r\n", sPosition=position)

            bad = scan(reader, code)
            bad["msgArg"]["sToken"] = "nicht-zugeordnet"
            status, _ = send(bad)
            check("Geräteanmeldung", status == 403 and not decisions, f"HTTP {status} · erwartet 403")

            status, body = send(reader.tick(300))
            check("Lebenszeichen", status == 200 and len(signals) == 1
                  and signals[0].kind == wire.KEEP_ALIVE, f"HTTP {status} · erwartet 200")
            answer = reader.answer(body)
            reply = send(answer)
            event = signals[-1] if signals else None
            delta = event.clock_delta if event else None
            check("Gerätezeit und Eingänge", reply == (200, b"null") and event is not None
                  and event.kind == wire.BATCH and event.msg_id == answer["msgArg"]["sMsgId"]
                  and event.device_utc == answer["msgArg"]["listBatch"][1]["msgArg"]["device_dt_utc"]
                  and delta is not None and abs(delta) <= 5
                  and event.return_codes == (0, 0, 0, 0) and event.inputs == (False,)*5,
                  f"Gerätezeit minus Empfang {delta:+d} s · fünf Eingänge" if delta is not None
                  else "Gerätezeit fehlt")
            status, _ = send(answer)
            check("Doppelte Antwort", status == 409 and len(signals) == 2, f"HTTP {status} · erwartet 409")

            for kind, args, label in [
                (wire.MIFARE, dict(sPosition="main", sTrackType="atqa_uid", sTrack="0004020800000001"),
                 "MIFARE"),
                (wire.TTL, dict(sPosition="aux", sTrackType="wiegand_26", sTrack="000000"), "TTL"),
                (wire.KEYBOARD, dict(sKey="1"), "Tastendruck"),
                (wire.FINGER, dict(sPosition="main"), "Sensorpräsenz"),
            ]:
                response = send(reader.payload(kind, **args))
                check(label, response == (200, b"null") and bool(signals) and signals[-1].kind == kind
                      and not decisions, "Nur Ereignisempfang, kein Zutritt")

            for who, qr, position, label, expected, reason in [
                (reader, expired, "main", "Abgelaufener QR-Code", "denied",
                 "Code abgelaufen oder noch nicht gültig"),
                (foreign, code, "main", "Standortgrenze", "denied", "Code für diesen Standort unbekannt"),
                (reader, code, "main", "QR am Hauptleser", "granted", "Vertrag aktiv"),
                (reader, code, "aux", "Wiederholung am Zweitleser", "denied", "Code bereits verwendet"),
            ]:
                before = len(decisions)
                response = send(scan(who, qr, position))
                target = who.device.main if position == "main" else who.device.aux
                check(label, response == (200, b"null") and len(decisions) == before + 1
                      and decisions[-1] == (who.device.site, target, expected, reason), "Soll · " + reason)

            for state, label in [(True, "Kontakt aktiv"), (False, "Kontakt in Ruhe")]:
                reader.inputs["main"][0] = state
                values = reader.inputs["main"]
                response = send(reader.payload(wire.INPUT, sPosition="main", bDinValueList=values))
                check(label, response == (200, b"null") and bool(signals) and signals[-1].kind == wire.INPUT
                      and signals[-1].inputs == tuple(values), "Eingang 0 am Hauptgerät")

        with closing(db.connect(path)) as con:
            counts = dict(con.execute("SELECT site,visits FROM contracts WHERE kind='ten'"))
            grants = con.execute(
                "SELECT site,contract_id FROM access_events WHERE id>? AND decision='granted'", (baseline,))
            check("Kartenbestand", counts == {site: 9, other_site: 10}
                  and list(map(tuple, grants)) == [(site, contract)] and len(decisions) == 4,
                  f"{site} {counts.get(site)}/10 · {other_site} {counts.get(other_site, 0)}/10")
    return {"site": site, "passed": all(item["passed"] for item in checks),
            "checks": checks, "messages": messages}
