"""Interaktive Abnahme. Jeder Lauf hat ein eigenes Studio und eine eigene Datenbank.

Nur fest hinterlegte Abläufe. Der Aufrufer kann weder einen Datenbankpfad noch
Befehle, Anmeldedaten oder konkrete Geschäftsdaten beisteuern.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
import tempfile
import time

from app.access import kapri_payload
from app.common import SITES, berlin, today


_CASES = {}


def _case(key, title, group, expected, zone="desk"):
    def register(func):
        if key in _CASES:
            raise RuntimeError("Doppelte Fallnummer " + key)
        _CASES[key] = (dict(id=key, title=title, group=group, expected=expected, zone=zone), func)
        return func
    return register


def catalog():
    """Die zurückgegebenen Beschreibungen sind unabhängig vom internen Katalog."""
    return [dict(info) for info, _ in _CASES.values()]


class _Mismatch(Exception):
    pass


def _show(value):
    if type(value) is bool:
        return "ja" if value else "nein"
    if isinstance(value, (list, tuple)):
        return " · ".join(_show(item) for item in value) or "keine"
    if value is None:
        return "–"
    return {
        "granted": "zugelassen", "denied": "abgelehnt", "unclear": "ungeklärt",
        "none": "kein Impuls", "opened": "geöffnet", "paypal": "PayPal",
        "pending": "zur Prüfung", "open": "offen", "done": "erledigt"
    }.get(str(value), str(value))


class _Probe:
    def __init__(self, path, site, simulator):
        self.site = site
        self.other = next(s for s in SITES if s != site)
        self.offset = 10 * SITES.index(site)
        self.agent = "service" if site == "Nord" else "team2"
        self.path = path
        self.simulator = simulator
        self.steps = []
        self.last = "Einrichtung"
        self.seq = 0

    factory=None
    connected=False
    def close(self):
        if self.connected and getattr(self,"server",None):
            self.server.backend.close()
            self.server=None

    def start(self):
        # Auch für die Probe nach Neustart neue Sitzungen verwenden.
        from app.server import Service
        if self.connected:
            from app.lab import Gateway
            self.close()
            self.server = (self.factory or Gateway)(self.path)
        else:
            self.server = Service(self.path, simulator=True) if self.simulator else Service(self.path)
        self.keys = {}
        self.login("admin")

    def login(self, user, **data):
        self.keys[user] = self.server.request("", "login", dict(login=user, **data))["session"]

    def call(self, operation, *, user="admin", target=None, **data):
        self.last = operation
        if user not in self.keys:
            self.login(user)
        return self.server.request(self.keys[user], operation, dict(_site=target or self.site, **data))

    def check(self, label, actual, expected):
        # Nur die von den Szenarien ausgewählten Kennzahlen und Statuswerte
        # erscheinen im Bericht. Nie vollständige Requests oder Antworten.
        ok = type(actual) is type(expected) and actual == expected
        self.steps.append(dict(label=label, actual=_show(actual), expected=_show(expected), passed=ok))
        if not ok:
            raise _Mismatch

    def reject(self, label, reason, operation, **data):
        try:
            self.call(operation, **data)
        except ValueError as exc:
            match = reason == getattr(exc, "code", None) or reason in str(exc)
            status = "gesperrt" if match else "abweichender Ablehnungsgrund"
        else:
            status = "zugelassen"
        self.check(label, status, "gesperrt")

    def demo(self, number):
        return self.offset + number

    def state(self):
        return self.call("state")

    def participation(self, course, mid, intent, *, user="admin"):
        revision=course["revision"]
        data=dict(id=course["id"],member_id=mid,intent=intent,revision=revision,
                  request_id=f"probe-kurs-{course['id']}-{mid}-{revision}")
        if intent=="cancel":
            data["booking_id"]=next(b["booking_id"] for b in course["bookings"] if b["member_id"]==mid)
        return self.call("studio.unbook" if intent=="cancel" else "studio.book",user=user,**data)

    def contract(self, cid):
        return next(x for x in self.state()["contracts"] if x["id"] == cid)

    def invoice(self, cid):
        return next(x for x in self.state()["finance"]["invoices"]
                    if x["contract_id"] == cid and x["initial"])

    def issue(self, cid):
        return self.call("access.issue", contract_id=cid)["token"]

    def scan(self, cid, clock="12:00", **data):
        return self.call("access.scan", token=self.issue(cid), clock=clock, **data)

    def partner(self, index):
        cid = self.demo(index)
        self.call("access.link", contract_id=cid, code="TEST-EP" if index == 5 else "123456789")
        self.call("access.checkin", contract_id=cid)
        return cid

    def sim(self, action, cid=None, *, key=None, **params):
        self.seq += 1
        if cid is not None:
            params["contract_id"] = cid
        return self.call("sim.action", action=action, params=params,
                         request_id=key or f"test-szenario-{self.seq:06d}")

    def player(self, cid):
        return next(x for x in self.call("sim.state")["people"] if x["id"] == cid)

    def proposal(self, tool):
        rev = self.state()["ai"]["rev"]
        source = self.call("ai.read", tool=tool, rev=rev)
        result = self.call("ai.propose", tool=tool, rev=rev, ref=source["ref"], stamp=source["stamp"])
        self.check("Vorschlag vor Freigabe", result["status"], "pending")
        return source["facts"], result["id"]


def run(case_id, site, *, connected=False, factory=None):
    """Einen Fall im isolierten Testbetrieb ausführen und einen JSON-Bericht liefern."""
    if type(case_id) is not str or case_id not in _CASES or site not in SITES:
        raise ValueError("Prüffall oder Standort unbekannt.")
    info, execute = _CASES[case_id]
    start = time.monotonic()
    p = None
    passed = False
    try:
        with tempfile.TemporaryDirectory(prefix="smg-probe-") as tmp:
            p = _Probe(Path(tmp) / "simulator.sqlite3", site, info["group"] in ("Kopplung", "Türtechnik"))
            p.connected=connected
            p.factory=factory
            try:
                p.start()
                execute(p)
            finally:
                p.close()
            if not p.steps:
                raise RuntimeError("Leerer Prüffall")
            result = p.steps[-1]
            text = f"{result['label']} · {result['actual']}"
        passed = True
    except _Mismatch:
        result = p.steps[-1]
        text = f"{result['label']} · erwartet {result['expected']}, erhalten {result['actual']}"
    except Exception as exc:
        # Keine Kennwörter, Rohcodes oder lokalen Pfade in Fehlerberichte übernehmen.
        action = p.last if p else "Einrichtung"
        text = f"{action} · {type(exc).__name__} bei der Ausführung"
        if p:
            p.steps.append(dict(label=action, actual=type(exc).__name__, expected="ohne Ausnahme", passed=False))
    steps = p.steps if p else []
    return {**info, "site": site, "passed": passed, "actual": text, "steps": steps,
            "checks": len(steps), "duration_ms": round((time.monotonic() - start) * 1000)}


@_case("new-visit", "Vom Tresen aufs Laufband", "Kopplung",
       "Ein Vertrag, 64,80 € Erstbeleg, Eintritt erst nach Zahlung und ein Scan in der Verwaltung.", "cardio")
def _new_visit(p):
    before = len(p.state()["access"]["events"])
    cid = p.sim("new", name="Mika Test", kind="monthly")["event"]["contract_id"]
    item = p.invoice(cid)
    p.check("Erstbeleg in Cent", item["amount"], 6480)
    p.check("Zutritt vor Zahlung", p.sim("visit", cid)["event"]["allowed"], False)
    p.call("finance.pay", invoice_id=item["id"], method="card")
    p.check("Offen im Spiel in Cent", p.player(cid)["balance"], 0)
    visit = p.sim("visit", cid, clock="12:00")["event"]
    p.check("Bestätigter Besuch", visit["allowed"], True)
    events = p.state()["access"]["events"]
    p.check("Vorgangsnummer der Verwaltung", events[0]["id"], visit["event_id"])
    p.check("Testzeit im Spielprotokoll", visit["clock"], "12:00")
    p.sim("move", member_id=visit["member_id"], zone="cardio")
    p.check("Gast im Cardio-Bereich", p.call("sim.state")["inside"][0]["zone"] == "cardio", True)
    p.check("Neue Scans in der Verwaltung", len(events) - before, 1)


@_case("card-retry", "Doppelklick am Leser", "Kopplung",
       "Eine Spielaktion mit gleicher Referenz verbraucht auch nach Neustart nur eine Einheit.", "reader")
def _card_retry(p):
    cid = p.demo(4)
    request = dict(key="doppelklick-2026", clock="12:00")
    first = p.sim("visit", cid, **request)["event"]
    p.check("Zutritt im ersten Versuch", first["allowed"], True)
    p.start()
    second = p.sim("visit", cid, **request)["event"]
    p.check("Identischer Vorgang nach Neustart", second["event_id"], first["event_id"])
    p.check("Rest in der Verwaltung", p.contract(cid)["visits"], 9)
    p.check("Rest im Spiel", p.player(cid)["visits"], 9)


@_case("portal-scan", "Portalcode am Zweitleser", "Kopplung",
       "Der Kapri-Testleser akzeptiert den Verwaltungs-QR genau einmal.", "reader")
def _portal_scan(p):
    p.call("sim.config", config=dict(clock="12:00", reader="Zweitleser", protocol="kapri"))
    cid = p.demo(4)
    token = p.issue(cid)
    first = p.sim("scan", qr=token)["event"]
    p.check("Erster Scan", first["allowed"], True)
    entry = p.state()["access"]["events"][0]
    p.check("Leser im Verwaltungsprotokoll", entry["reader"], "Zweitleser")
    p.check("Vertrag im Verwaltungsprotokoll", entry["contract_id"], cid)
    p.check("Wiederholter Scan zugelassen", p.sim("scan", qr=token)["event"]["allowed"], False)
    p.check("Verbleibende Einheiten", p.contract(cid)["visits"], 9)


@_case("checkout", "Abbruch beim Bezahlen", "Kopplung",
       "Unklarer Zahlungsausgang blockiert weitere Zahlungen. Bestätigung im Büro hebt die Sperre auf.")
def _checkout(p):
    cid = p.demo(7)
    p.call("sim.config", config=dict(payment="unknown", method="paypal"))
    p.sim("pay", cid)
    item = p.invoice(cid)
    p.check("Zahlung im Büro", item["status"], "In Klärung")
    p.reject("Zweite Zahlung", "PAYMENT_BUSY", "finance.pay", invoice_id=item["id"], method="card")
    attempt = next(a for a in p.state()["finance"]["attempts"] if a["invoice_id"] == item["id"])
    p.check("Zahlart aus dem Spiel", attempt["method"], "paypal")
    p.call("finance.finish", attempt_id=attempt["id"], result="paid")
    p.check("Tageskarte bezahlt", p.player(cid)["paid"], True)
    p.check("Zutritt nach Bestätigung", p.sim("visit", cid, clock="12:00")["event"]["allowed"], True)


@_case("studio-contact", "Türkontakt fehlt", "Kopplung",
       "Freigabe ohne Bewegungsnachweis bleibt offen. Klärung im Büro gibt die Karteneinheit zurück.", "door")
def _studio_contact(p):
    cid = p.demo(4)
    p.call("sim.config", config=dict(scenario="no_contact", clock="12:00"))
    event = p.sim("visit", cid)["event"]
    p.check("Türbewegung bestätigt", event["allowed"], False)
    p.check("Offener Vorgang", p.state()["access"]["pending"][0]["id"], event["event_id"])
    p.check("Reservierte Karte", p.contract(cid)["visits"], 9)
    p.call("access.resolve", id=event["event_id"], resolution="failed", user=p.agent)
    p.check("Offene Fälle nach Klärung", len(p.state()["access"]["pending"]), 0)
    p.check("Karteneinheiten im Spiel", p.player(cid)["visits"], 10)


@_case("booking", "Kurs an zwei Schaltern", "Kopplung",
       "Eine Buchung aus dem Spiel erscheint im Kursplan. Die Abmeldung im Büro gibt den Platz frei.", "course")
def _booking(p):
    cid = p.demo(4)
    course = p.state()["courses"][0]["id"]
    p.sim("book", cid, course_id=course)
    p.check("Gebuchte Plätze in der Verwaltung", p.state()["courses"][0]["booked"], 1)
    p.participation(p.state()["courses"][0],cid,"cancel",user=p.agent)
    p.check("Gebuchte Plätze im Spiel", len(p.call("sim.state")["courses"][0]["bookings"]), 0)


@_case("inside", "Volles Studio und letzter Spind", "Kopplung",
       "Kapazität gilt auch am Verwaltungsleser. Der Ausgang gibt Platz und Spind frei.", "lockers")
def _inside(p):
    p.call("sim.config", config={"capacity": 1, "lockerCount": 1})
    visitor, second = p.demo(1), p.demo(4)
    p.sim("visit", visitor)
    p.sim("locker", member_id=visitor)
    p.sim("move", member_id=visitor, zone="weights")
    p.check("Spind im Kraftraum reserviert", p.call("sim.state")["inside"][0]["locker"], 1)
    token = p.issue(second)
    p.reject("Eintritt bei voller Belegung", "Kapazität", "access.scan", clock="12:00", token=token)
    p.check("Kartenrest nach Sperre", p.contract(second)["visits"], 10)
    p.sim("exit", member_id=visitor)
    event = p.call("access.scan", clock="12:00", token=token)
    p.check("Einlass über die Verwaltung", event["decision"], "granted")
    p.check("Spiel übernimmt den Gast", p.call("sim.state")["inside"][0]["member_id"], second)
    p.check("Vergebener Spind nach Wechsel", p.sim("locker", member_id=second)["state"]["inside"][0]["locker"], 1)


@_case("providers", "Getrennte Partnerprofile", "Kopplung",
       "Epassi meldet einen Fehler. Wellpass funktioniert weiter, ohne eine private Forderung auszulösen.", "reader")
def _providers(p):
    p.call("sim.config", config=dict(epassi="malformed", wellpass="normal", autoCheckin=True))
    before = len(p.state()["finance"]["invoices"])
    p.partner(5)
    first = p.sim("scan", qr=p.issue(p.demo(5)))["event"]
    p.check("Epassi-Profil im Spielprotokoll", first["scenario"] == "malformed", True)
    second = p.sim("visit", p.demo(6))["event"]
    p.check("Epassi", first["decision"], "unclear")
    p.check("Wellpass", second["decision"], "granted")
    p.check("Offener Vorgang gehört zu Epassi", p.state()["access"]["pending"][0]["id"], first["event_id"])
    p.check("Neue private Forderungen", len(p.state()["finance"]["invoices"]) - before, 0)
    p.check("Personen im Studio", len(p.call("sim.state")["inside"]), 1)


@_case("channel", "Testkanal wechseln", "Kopplung",
       "Der benannte Kanal funktioniert nur am aktivierten Standort. Alte Konfigurationsstände werden zurückgewiesen.", "reader")
def _channel(p):
    params = dict(action="visit", params={"contract_id": p.demo(4)}, request_id="adapter-00001")
    p.reject("Kanal vor Aktivierung", "Testkanal", "sim.action", _adapter="probe-1", **params)
    old = p.call("sim.state")["revision"]
    p.call("sim.config", revision=old, config={"bridge": True, "channel": "probe-1"})
    p.reject("Gleicher Kanal am anderen Standort", "Testkanal", "sim.state", _adapter="probe-1", target=p.other)
    p.reject("Veraltete Konfiguration", "zwischenzeitlich", "sim.config", revision=old, config={"channel": "probe-2"})
    event = p.call("sim.action", _adapter="probe-1", **params)["event"]
    p.check("Quelle des Einlasses", event["source"], "Adapter")
    p.call("sim.config", config={"channel": "probe-2"})
    p.reject("Alter Kanal", "Testkanal", "sim.state", _adapter="probe-1")
    p.check("Gäste über neuen Kanal sichtbar", len(p.call("sim.state", _adapter="probe-2")["inside"]), 1)


@_case("alarm-sync", "Offenalarm in beiden Fenstern", "Kopplung",
       "Ein Offenalarm im Verwaltungsfenster erreicht das Spiel. Erst nach Türschluss kann der Service ihn quittieren.", "door")
def _alarm_sync(p):
    cid = p.demo(4)
    event = p.scan(cid, clock="17:45", scenario="open_alarm", user=p.agent)
    sim = p.call("sim.state")
    mirrored = next(e for e in sim["events"] if e.get("event_id") == event["id"])
    p.check("Tarifzeit im Spielprotokoll", mirrored["clock"], "17:45")
    p.check("Tür im Spiel offen", sim["door"]["held"], True)
    p.reject("Klärung im Spiel bei offener Tür", "schließen", "sim.action", request_id="sperre_alarm_1",
             action="resolve", params={"contract_id": cid, "resolution": "used"})
    p.reject("Klärung im Büro bei offener Tür", "schließen", "access.resolve",
             id=event["id"], resolution="used", user=p.agent)
    p.sim("close")
    p.call("access.resolve", id=event["id"], resolution="used", user=p.agent)
    p.check("Kartenrest nach Besuch", p.player(cid)["visits"], 9)
    p.check("Offene Fälle nach Quittierung", len(p.state()["access"]["pending"]), 0)


@_case("u18", "Jugendtarif an der Zeitgrenze", "Zutritt",
       "05:59 und 22:00 gesperrt, 06:00 zugelassen. Die Prüfung verwendet die Tarifzeit.", "entry")
def _u18(p):
    for clock, decision in (("05:59", "denied"), ("22:00", "denied"), ("06:00", "granted")):
        result = p.scan(p.demo(3), clock=clock, user=p.agent)
        p.check(f"Tarifzeit {clock}", result["decision"], decision)
    p.check("Öffnungen mit Jugendtarif", sum(e["door"] == "opened" for e in p.state()["access"]["events"]
                                           if e["contract_id"] == p.demo(3)), 1)


@_case("offhours", "Öffnungszeiten im Vergleich", "Zutritt",
       "Um 23:00 Uhr öffnet ein bezahltes Jahresabo in Nord. In Sued bleibt die Tür zu.", "entry")
def _offhours(p):
    result = p.scan(p.demo(1), clock="23:00")
    p.check("Partnerabfragen", result["called"], 0)
    p.check(f"Tür in {p.site} um 23:00", result["door"], "opened" if p.site == "Nord" else "none")


@_case("paused", "Ruhezeit nach QR-Ausgabe", "Zutritt",
       "Bestätigt der Service eine Pause, sperrt sie auch einen zuvor ausgestellten QR-Code.", "lockers")
def _paused(p):
    cid = p.demo(1)
    token = p.issue(cid)
    p.call("studio.change", user=p.agent, id=cid, action="pause", **{"from": today(), "to": today()})
    result = p.call("access.scan", clock="12:00", token=token)
    p.check("Entscheidung zum alten QR", result["decision"], "denied")
    p.check("Grund", result["reason"], "Vertrag nicht aktiv oder pausiert")
    p.reject("Erneute QR-Ausgabe", "Ruhezeit", "access.issue", contract_id=cid)


@_case("cross-site", "Richtiger Code am falschen Standort", "Zutritt",
       "Der fremde Leser lehnt ab. Der eigene Leser kann den Code weiterhin einmal einlösen.", "reader")
def _cross_site(p):
    cid = p.demo(4)
    token = p.issue(cid)
    foreign = p.call("access.scan", target=p.other, clock="12:00", token=token)
    p.check(f"Entscheidung in {p.other}", foreign["decision"], "denied")
    p.check("Rest vor eigenem Scan", p.contract(cid)["visits"], 10)
    visit = p.call("access.scan", token=token, clock="12:00", reader="Zweitleser")
    p.check(f"Entscheidung in {p.site}", visit["decision"], "granted")
    p.check("Verbrauchte Einheiten", 10 - p.contract(cid)["visits"], 1)


@_case("parallel", "Zwei Leser zur selben Zeit", "Zutritt",
       "Zwei parallele Einlösungen desselben Tagespasses erzeugen nur eine Öffnung.", "door")
def _parallel(p):
    cid = p.demo(7)
    p.call("finance.pay", invoice_id=p.invoice(cid)["id"], method="card")
    first, second = p.issue(cid), p.issue(cid)
    hub=getattr(getattr(p.server,"backend",None),"hub",None)
    modern=getattr(hub,"kapri_eui64",True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        a = pool.submit(p.call, "access.scan", token=first, clock="12:00")
        b = pool.submit(p.call, "access.kapri", raw=kapri_payload(p.site, second, "Zweitleser",legacy=not modern), clock="12:00")
        events = [a.result(), b.result()]
    p.check("Türöffnungen", sum(e["door"] == "opened" for e in events), 1)
    p.check("Ablehnungen", sum(e["decision"] == "denied" for e in events), 1)
    p.check("Restguthaben der Tageskarte", p.contract(cid)["visits"], 0)


@_case("offline", "Leser verliert die Verbindung", "Zutritt",
       "Nichts wird nachgeholt. Nach Neustart ist nur ein neu ausgestellter Code gültig.", "reader")
def _offline(p):
    cid = p.demo(4)
    token = p.issue(cid)
    failed = p.call("access.scan", token=token, scenario="offline", clock="12:00")
    p.check("Tür beim Ausfall", failed["door"], "none")
    p.start()
    retry = p.call("access.scan", token=token, clock="12:00")
    p.check("Nachgeholter Scan", retry["reason"], "Code bereits verwendet")
    p.check("Verbleibende Einheiten", p.contract(cid)["visits"], 10)
    p.check("Frischer Code", p.scan(cid)["decision"], "granted")


@_case("open-alarm", "Tür bleibt offen", "Zutritt",
       "Die Freigabe bleibt als Alarm sichtbar. Eine Rückbuchung ist gesperrt, Türschluss zählt als Besuch.", "door")
def _open_alarm(p):
    cid = p.demo(4)
    event = p.scan(cid, scenario="open_alarm")
    p.check("Alarm im Büro", len(p.state()["access"]["pending"]), 1)
    # Im Verbund muss zuerst auch das reale Kontaktmodell den Türschluss melden.
    if p.connected:p.sim("close")
    p.reject("Rückbuchung trotz Öffnung", "Türschluss", "access.resolve", id=event["id"], resolution="failed")
    p.call("access.resolve", id=event["id"], resolution="used")
    p.check("Offene Alarme", len(p.state()["access"]["pending"]), 0)
    p.check("Verbleibende Einheiten", p.contract(cid)["visits"], 9)


@_case("epassi", "Erster Epassi-Besuch", "Firmenfitness",
       "Ein Link allein reicht nicht aus. Ein App-Check-in ermöglicht genau eine Freigabe.", "reader")
def _epassi(p):
    cid = p.demo(5)
    p.reject("Check-in ohne Verknüpfung", "verknüpfen", "access.checkin", contract_id=cid)
    p.call("access.link", contract_id=cid, code="TEST-EP")
    p.check("Nur mit Verknüpfung", p.scan(cid)["reason"], "App-Check-in fehlt")
    p.call("access.checkin", contract_id=cid)
    visit = p.scan(cid)
    p.check("Erstbesuch", visit["first_visit"], True)
    p.check("Weitere Abfrage bei Doppelscan", p.scan(cid)["called"], 0)
    p.check("Bestätigte Türbewegungen", p.state()["access"]["visits"][0]["moved"], 1)


@_case("mixed", "Wellpass neben privater Karte", "Firmenfitness",
       "Eine Partnerablehnung verbraucht kein privates Guthaben. Ein separater Kartenscan bleibt möglich.", "weights")
def _mixed(p):
    cid = p.partner(6)
    private = p.call("studio.contract", member_id=cid, tariff_id=p.demo(4), confirm="yes", request_id="privat")
    p.call("finance.pay", invoice_id=private["invoice_id"], method="card")
    p.check("Partnerentscheidung", p.scan(cid, scenario="denied")["decision"], "denied")
    p.check("Kartenguthaben nach Ablehnung", p.contract(private["id"])["visits"], 10)
    visit = p.scan(private["id"])
    p.check("Separate private Öffnung", visit["door"], "opened")
    p.check("Kartenguthaben nach privatem Besuch", p.contract(private["id"])["visits"], 9)


@_case("timeout", "Verspätete Wellpass-Antwort", "Firmenfitness",
       "Eine ungeklärte Antwort sperrt weitere Versuche auch nach Neustart. Klärung und neuer App-Nachweis sind nötig.", "entry")
def _timeout(p):
    cid = p.partner(6)
    result = p.scan(cid, scenario="late")
    p.check("Status nach Zeitüberschreitung", result["decision"], "unclear")
    p.check("Tür bei verspäteter Antwort", result["door"], "none")
    p.start()
    p.check("Weitere Partnerabfragen während der Sperre", p.scan(cid)["called"], 0)
    p.call("access.resolve", id=result["id"], resolution="failed")
    p.check("Erneuter Versuch ohne App", p.scan(cid)["reason"], "App-Check-in fehlt")
    p.call("access.checkin", contract_id=cid)
    p.check("Freigabe mit neuem Nachweis", p.scan(cid)["door"], "opened")


@_case("proof", "Falscher Besuchsnachweis", "Firmenfitness",
       "Falsches Konto oder Studio wird abgelehnt. Ein falsches Netz bleibt zur Prüfung offen.", "reader")
def _proof(p):
    cid = p.partner(5)
    for scenario, reason in (("wrong_account", "Falsches Konto"), ("wrong_site", "Falsches Studio")):
        result = p.scan(cid, scenario=scenario)
        p.check(reason, result["decision"], "denied")
    p.check("Anderes Netzwerk", p.scan(cid, scenario="wrong_net")["decision"], "unclear")
    p.check("Bestätigte Partnerbesuche", len(p.state()["access"]["visits"]), 0)


@_case("report", "Differenz bei der Auszahlung", "Firmenfitness",
       "Auch bei passenden Besuchszahlen fällt ein fehlender Cent auf. Kein doppelter Import oder privater Beleg.")
def _report(p):
    text = ("standort;partner;monat;besuche;ausgeschlossen;gutgeschrieben;satz_cent;gutschrift_cent;auszahlung_cent\n"
            f"{p.site};wellpass;2026-09;52;2;50;500;25000;24999\n")
    before = p.call("finance.export")["balance"]
    p.check("Neue Monatsberichte", p.call("access.import", csv=text)["new"], 1)
    p.check("Beim zweiten Import hinzugefügt", p.call("access.import", csv=text)["new"], 0)
    rep = next(r for r in p.state()["access"]["reports"] if r["partner"] == "wellpass")
    p.check("Abweichende Einheiten", rep["difference"], 0)
    p.check("Fehlende Auszahlung in Cent", rep["credit"] - rep["payout"], 1)
    p.check("Bericht zur Prüfung", rep["status"], "open")
    p.call("access.settle", id=rep["id"], reason="Nachzahlung gebucht")
    p.check("Änderung im privaten Journal in Cent", p.call("finance.export")["balance"] - before, 0)


@_case("split", "Zwei Zahlarten für eine Karte", "Beiträge",
       "400 Cent per PayPal und 590 Cent per Karte gleichen den Beleg aus. Der erneute Zahlungsaufruf zählt einmal.")
def _split(p):
    cid = p.demo(7)
    iid = p.invoice(cid)["id"]
    before = p.call("finance.export")
    args = dict(invoice_id=iid, method="paypal", amount=400, fee=8, request_id="erste-rate")
    a = p.call("finance.pay", **args)
    p.check("Doppelklick mit gleicher Referenz", p.call("finance.pay", **args)["attempt_id"], a["attempt_id"])
    p.check("Offen nach Teilzahlung in Cent", p.invoice(cid)["open"], 590)
    p.reject("QR bei Teilzahlung", "Erstzahlung", "access.issue", contract_id=cid)
    p.call("finance.pay", invoice_id=iid, method="card", fee=5)
    after = p.call("finance.export")
    p.check("Gebühren in Cent", after["fees"] - before["fees"], 13)
    p.check("Gesamtzahlung in Cent", before["balance"] - after["balance"], 990)
    p.check("Tageskarte ausgeglichen", p.contract(cid)["paid"], True)


@_case("return", "Rücklastschrift vor dem Scan", "Beiträge",
       "Eine doppelte Rückgabe belastet nur einmal. Der zuvor erzeugte QR-Code verliert seine Freigabe.", "reader")
def _return(p):
    cid = p.demo(2)
    iid = p.invoice(cid)["id"]
    p.call("finance.rules", lead=0, first_day=1, second_day=7, final_day=14)
    p.call("finance.mandate", contract_id=cid)
    p.call("finance.sepa_notice", invoice_id=iid)
    paid = p.call("finance.pay", invoice_id=iid, method="sepa")
    code = p.issue(cid)
    for _ in range(2):
        p.call("finance.return", attempt_id=paid["attempt_id"])
    p.check("Offen nach zwei Rückmeldungen in Cent", p.invoice(cid)["open"], 4490)
    p.check("Grund beim alten Code", p.call("access.scan", token=code, clock="12:00")["reason"], "Erstzahlung fehlt")
    p.check("Erneute automatische Einzüge", p.call("finance.run")["debits"], 0)


@_case("cancel", "Widerruf während des Checkouts", "Beiträge",
       "Eine verspätete Zahlung führt zur Erstattungsprüfung. Ein doppelter Erstattungsaufruf gleicht nur einmal aus.")
def _cancel(p):
    cid = p.demo(7)
    iid = p.invoice(cid)["id"]
    balance = p.call("finance.export")["balance"]
    aid = p.call("finance.start", invoice_id=iid, method="card")["attempt_id"]
    p.call("studio.change", id=cid, action="revoke", confirm="yes")
    p.call("finance.finish", attempt_id=aid, result="paid")
    p.check("Erstattung offen in Cent", p.invoice(cid)["refund"], 990)
    p.reject("Eintritt nach Widerruf", "aktiver Vertrag", "access.issue", contract_id=cid)
    for _ in range(2):
        p.call("finance.refund", attempt_id=aid)
    p.check("Gutschrift im Journal in Cent", balance - p.call("finance.export")["balance"], 990)
    p.check("Offene Erstattung in Cent", p.invoice(cid)["refund"], 0)


@_case("reminder", "Widerspruch gegen eine Mahnung", "Beiträge",
       "Der Widerspruch blockiert den Entwurf. Nach dem Ausgleich ist keine alte Mahnung freigabefähig.")
def _reminder(p):
    cid = p.demo(2)
    iid = p.invoice(cid)["id"]
    p.call("finance.pay", invoice_id=iid, method="paypal", amount=2000)
    p.call("finance.run")
    old = next(m for m in p.state()["finance"]["messages"] if m["status"] == "entwurf" and m["invoice_id"] == iid)
    p.check("Restbetrag im Entwurf in Cent", old["amount"], 2490)
    p.call("finance.dispute", invoice_id=iid)
    p.reject("Versand bei Widerspruch", "Entwurf", "finance.dispatch", message_id=old["id"])
    p.check("Neue Entwürfe während Widerspruch", p.call("finance.run")["drafts"], 0)
    p.call("finance.dispute", invoice_id=iid)
    p.call("finance.pay", invoice_id=iid, method="card")
    p.reject("Versand nach Ausgleich", "Entwurf", "finance.dispatch", message_id=old["id"])
    p.check("Offene Entwürfe", p.state()["finance"]["summary"]["drafts"], 0)


@_case("rate", "Gutschein und Tarifwechsel", "Empfang",
       "Ein Gutschein senkt den Wochenpreis auf 9,95 €. Nach Archivierung bleibt die gekaufte Woche gültig.")
def _rate(p):
    mid, tid = p.demo(4), p.demo(8)
    p.call("studio.coupon", code="SPORT", cents=500, expires=today())
    data = dict(member_id=mid, tariff_id=tid, confirm="yes", coupon="SPORT")
    purchase = p.call("studio.contract", request_id="woche", **data)
    p.reject("Erneutes Einlösen", "Gutschein", "studio.contract", request_id="woche2", **data)
    p.call("studio.toggle_tariff", id=tid)
    p.reject("Neukauf nach Archivierung", "Tarif ist nicht verfügbar", "studio.contract", request_id="woche3", **data)
    cid = purchase["id"]
    p.check("Erstbeleg in Cent", p.invoice(cid)["amount"], 995)
    p.call("finance.pay", invoice_id=purchase["invoice_id"], method="paypal")
    p.check("Einlass mit altem Tarif", p.scan(cid)["decision"], "granted")


@_case("trial", "Vom Probetraining zur Mitgliedschaft", "Empfang",
       "Die Übernahme erfolgt einmal. Ein Jahresvertrag legt 64,80 € für den Start und 34,90 € je Folgerate fest.", "weights")
def _trial(p):
    p.call("studio.lead", day=today(), name="Kira Test", email="kira@example.invalid", consent="yes", user=p.agent)
    lead = p.state()["leads"][0]["id"]
    p.call("studio.convert", id=lead, user=p.agent)
    p.reject("Erneute Übernahme", "übernommen", "studio.convert", id=lead)
    members = [x for x in p.state()["members"] if x["email"] == "kira@example.invalid"]
    p.check("Neue Mitgliedsakten", len(members), 1)
    change = p.call("studio.contract", member_id=members[0]["id"], tariff_id=p.demo(1),
                    user=p.agent, confirm="yes", request_id="training")
    cid = change["id"]
    p.check("Erstbeleg in Cent", p.invoice(cid)["amount"], 6480)
    plan = [r["amount"] for r in p.state()["finance"]["plan"] if r["contract_id"] == cid]
    p.check("Drei Folgeraten in Cent", plan[:3], [3490, 3490, 3490])


@_case("waitlist", "Warteliste mit drei Personen", "Empfang",
       "Eine Abmeldung rückt die nächste Person vor. Eine erneute Anmeldung landet am Ende der Warteliste.", "course")
def _waitlist(p):
    title = "Bauch und Rücken"
    p.call("studio.course", starts=str(berlin().date() + timedelta(days=1)) + "T12:00",
           title=title, coach="Lea", kind="Kurs", capacity=1, user=p.agent)

    def course():
        return next(c for c in p.state()["courses"] if c["title"] == title)

    a, b, c = [p.demo(i) for i in (1, 4, 5)]
    for mid in (a, b, c):
        p.participation(course(),mid,"book" if mid==a else "wait")
    p.check("Personen auf der Warteliste", course()["booked"] - course()["capacity"], 2)
    p.participation(course(),a,"cancel")
    p.check("Nachgerückte Mitgliedsnummer", course()["bookings"][0]["member_id"], b)
    p.participation(course(),a,"wait")
    p.check("Reihenfolge der Mitgliedsnummern", [x["member_id"] for x in course()["bookings"]], [b, c, a])


@_case("import", "Familie mit gemeinsamer E-Mail", "Empfang",
       "Zwei Personen mit gleicher E-Mail bleiben getrennt. Nur das echte Duplikat entfällt.")
def _import(p):
    data = ("Name;E-Mail;Geburtstag;Vertreter\n"
            "Joris;familie@example.invalid;1991-04-04;\n"
            "Ayla;familie@example.invalid;1993-03-03;\n"
            "JORIS;FAMILIE@example.invalid;1991-04-04;\n")
    preview = p.call("studio.import", csv=data)
    p.check("Dubletten in der Vorschau", preview["duplicates"], 1)
    p.reject("Geänderte Datei nach Vorschau", "Vorschau", "studio.import",
             csv=data.replace("Ayla", "Tara"), commit=preview["checksum"])
    p.call("studio.import", csv=data, commit=preview["checksum"])
    p.reject("Doppelter Import", "eingelesen", "studio.import", csv=data)
    p.check("Mitglieder mit Familienadresse", sum(m["email"] == "familie@example.invalid" for m in p.state()["members"]), 2)


@_case("emergency", "Nottaste bei Netzausfall", "Türtechnik",
       "Im Magnetmodell bleibt die Entriegelung nach Netzwiederkehr gespeichert, bis vor Ort zurückgestellt wird.", "emergency")
def _emergency(p):
    p.call("sim.config", config=dict(doorType="827HA"))
    p.check("Verriegelt im Ausgangszustand", p.call("sim.state")["door"]["locked"], True)
    p.check("Verriegelt nach Nottaste", p.sim("emergency")["state"]["door"]["locked"], False)
    p.sim("power_off")
    p.sim("release")
    p.reject("Rückstellung ohne Netz", "Alarmursache", "sim.action", action="reset", request_id="test-reset-001")
    p.start()
    door = p.sim("power_on")["state"]["door"]
    p.check("Gespeicherte Auslösung", door["latched"], True)
    p.check("Verriegelt nach Netzwiederkehr", door["locked"], False)
    p.check("Verriegelt nach Rückstellung", p.sim("reset")["state"]["door"]["locked"], True)


@_case("fire", "Brandmeldung und Ausgang", "Türtechnik",
       "Bei Brandmeldung bleibt der Ausgang nutzbar. Neue Eintritte werden bis zur Rückstellung ausgesetzt.", "exit")
def _fire(p):
    cid = p.demo(1)
    p.sim("visit", cid)
    p.check("Magnet gespeist bei Brandmeldung", p.sim("fire")["state"]["door"]["powered"], False)
    p.reject("Leser bei Alarm", "Alarm", "sim.action", action="visit", request_id="test-brand-001",
             params={"contract_id": p.demo(4)})
    p.check("Personen nach Ausgang", len(p.sim("exit", member_id=cid)["state"]["inside"]), 0)
    p.sim("clear_fire")
    p.check("Alarm vor Rückstellung", p.call("sim.state")["door"]["alarm"], True)
    p.check("Alarm nach Rückstellung", p.sim("reset")["state"]["door"]["alarm"], False)


@_case("notification", "Offenalarm ohne WLAN", "Türtechnik",
       "Nach Überschreiten der Meldezeit ist der lokale Alarm sichtbar. WLAN-Rückkehr erzeugt eine Testmeldung.", "door")
def _notification(p):
    p.call("sim.config", config={"alarmSeconds": 90, "remote": True})
    p.sim("wifi_off")
    p.sim("hold")
    overdue = p.sim("advance", seconds=90)["state"]["door"]
    p.check("Alarm vor Ort", overdue["alarm"], True)
    p.check("Meldung bei WLAN-Ausfall", overdue["notified"], False)
    p.sim("wifi_on")
    p.sim("advance", seconds=90)
    p.check("Alarm nach Türschluss", p.sim("close")["state"]["door"]["alarm"], False)
    p.check("Testmeldungen für einen Offenalarm",
            sum(e["action"] == "notify" for e in p.call("sim.state")["events"]), 1)


@_case("sensor", "Defekter Meldekontakt", "Türtechnik",
       "Nach Ausfall von B2 meldet die Überwachung einen Fehler. Das Magnetmodell bleibt unabhängig verriegelt.", "door")
def _sensor(p):
    p.call("sim.config", config={"doorType": "828", "alarmSeconds": 60})
    p.sim("sensor_off")
    door = p.sim("advance", seconds=60)["state"]["door"]
    p.check("Verriegelt bei unterbrochenem B2", door["locked"], True)
    p.check("Meldezeit überschritten", door["overdue"], True)
    p.check("Testmeldung ausgelöst", door["notified"], True)
    p.check("Alarm nach Reparatur", p.sim("sensor_on")["state"]["door"]["alarm"], False)


@_case("variants", "Bestand und Magnet im Vergleich", "Türtechnik",
       "Die Bestandsvariante verwendet den mechanischen Ausgang. Im Magnetmodell sperrt ein Relaisfehler den Leser.", "exit")
def _variants(p):
    p.call("sim.config", config={"doorType": "Bestand"})
    p.check("Ausgang im Bestand", p.sim("exit")["event"]["pulse"], "mechanisch")
    p.reject("Nottaste ohne Magnet", "Magnetvariante", "sim.action", request_id="check-magnet-01", action="emergency")
    p.call("sim.config", config={"doorType": "828"})
    p.sim("relay_off")
    p.reject("Leser bei Relaisfehler", "Verriegelungsmodell", "sim.action", request_id="check-magnet-02",
             action="visit", params={"contract_id": p.demo(4)})
    p.sim("relay_on")
    p.check("Testimpuls nach Störungsbehebung", p.sim("visit", p.demo(4))["event"]["pulse"], "Y1 + Y2")


@_case("service", "Standortgrenzen im Service", "Rechte & KI",
       "Der Service sieht keine Finanzübersicht. Fremde Konten, Berichte und Journalexport bleiben gesperrt.")
def _service(p):
    user = p.agent
    p.reject("Fremde Akten", "Standort", "state", user=user, target=p.other)
    p.reject("Journalexport", "Rechte", "finance.export", user=user)
    p.reject("Fremde Vertragsnummer", "Vertrag nicht verfügbar", "access.issue", user=user,
             contract_id=11 if p.offset == 0 else 1)
    p.reject("Partnerabrechnung", "Importberechtigung", "access.import", user=user, csv="")
    p.check("Sichtbare Finanzfelder", len(p.call("state", user=user)["finance"]), 0)


@_case("member", "Trainingsplan im Mitgliederportal", "Rechte & KI",
       "Das Mitglied sieht nur den eigenen Plan. Interne Notizen und ein fremder QR bleiben geschützt.", "cardio")
def _member(p):
    mid = p.demo(4)
    password = "Lokales Testprofil 41"
    p.call("studio.user", role="member", member_id=mid, login="sportgast", password=password)
    p.login("sportgast", password=password)
    p.call("studio.note", user=p.agent, member_id=mid, body="Nur Service")
    p.call("studio.plan", user=p.agent, member_id=mid, body="Laufband")
    p.call("studio.plan", user=p.agent, member_id=p.demo(1), body="Andere Person")
    view = p.call("state", user="sportgast")
    p.check("Sichtbare Trainingspläne", [x["body"] for x in view["plans"]], ["Laufband"])
    p.check("Sichtbare interne Notizen", len(view["notes"]), 0)
    p.reject("Fremder QR", "Vertrag nicht verfügbar", "access.issue", user="sportgast", contract_id=p.demo(1))
    p.check("Sichtbare Mitgliedsakten", len(view["members"]), 1)


@_case("ai-read", "Ablehnung im Assistenten erklären", "Rechte & KI",
       "Die Leseabfrage zitiert denselben Zutrittsvorgang. Sie löst keine weitere Partnerabfrage aus.", "reader")
def _ai_read(p):
    cid = p.partner(6)
    result = p.scan(cid, scenario="denied")
    events = p.state()["access"]["events"]
    rev = p.state()["ai"]["rev"]
    info = p.call("ai.read", user=p.agent, rev=rev, tool="zutritt_erklaeren", member_id=cid)
    p.check("Referenz des Scans", info["facts"]["ereignis"], result["id"])
    p.check("Grund in der Auswertung", info["facts"]["grund"], "Partnerstatus abgelehnt")
    p.check("Neue Scans durch Auswertung", len(p.state()["access"]["events"]) - len(events), 0)


@_case("ai-stale", "Zahlung vor KI-Freigabe", "Rechte & KI",
       "Nach einer Teilzahlung ist der alte Vorschlag gesperrt. Die aktualisierte Abfrage zeigt 24,90 €.")
def _ai_stale(p):
    before = len(p.state()["tasks"])
    facts, case = p.proposal("offene_beitraege")
    p.check("Ursprüngliche Forderung in Cent", facts["offen_cent"], 4490)
    p.call("finance.pay", invoice_id=facts["rechnung"], amount=2000, method="paypal")
    p.reject("Überholte Aufgabe", "Vorgang verändert", "ai.review", id=case, status="accepted")
    p.check("Neue Aufgaben aus der alten Abfrage", len(p.state()["tasks"]) - before, 0)
    view = p.call("ai.read", tool="offene_beitraege", rev=p.state()["ai"]["rev"])
    p.check("Aktueller Restbetrag in Cent", view["facts"]["offen_cent"], 2490)


@_case("ai-task", "Von der Gutschrift zur Aufgabe", "Rechte & KI",
       "97 erwartete und 96 bestätigte Einheiten erzeugen nach Freigabe eine Aufgabe. Der Service schließt sie ab.")
def _ai_task(p):
    before = p.state()["tasks"]
    facts, case = p.proposal("partner_abgleich")
    p.check("Erwartet und gutgeschrieben", (facts["erwartet"], facts["gutgeschrieben"]), (97, 96))
    p.check("Aufgaben vor Freigabe", len(p.state()["tasks"]) - len(before), 0)
    p.call("ai.review", id=case, status="accepted")
    p.reject("Doppelte Freigabe", "entschieden", "ai.review", id=case, status="accepted")
    tasks = [t for t in p.state()["tasks"] if t["id"] not in {x["id"] for x in before}]
    p.check("Neue Aufgaben", len(tasks), 1)
    p.call("studio.task_toggle", id=tasks[0]["id"], user=p.agent)
    p.check("Status nach Abschluss", p.state()["ai"]["cases"][0]["status"], "done")


def _main():
    import argparse
    import json

    parser = argparse.ArgumentParser(description="Lokale Abnahmeszenarien in kurzlebigen Studios")
    parser.add_argument("--site", choices=(*SITES, "beide"), default="beide")
    parser.add_argument("--case", choices=tuple(_CASES), help="Einzelner Prüffall")
    parser.add_argument("--json", action="store_true", help="Maschinenlesbarer Bericht auf Standardausgabe")
    parser.add_argument("--kurz", action="store_true", help="Schnelle interne Fachtests ohne Prozesskopplung")
    args = parser.parse_args()
    reports = []
    sites = SITES if args.site == "beide" else (args.site,)
    for site in sites:
        for key in ([args.case] if args.case else _CASES):
            report = run(key, site, connected=not args.kurz)
            reports.append(report)
            if not args.json:
                status = "OK" if report["passed"] else "FEHLER"
                print(f"{site} · {key} · {status} · {report['actual']}")
    n = len(reports)
    success = sum(r["passed"] for r in reports)
    checks = sum(r["checks"] for r in reports)
    if args.json:
        print(json.dumps(dict(total=n, passed=success, checks=checks, results=reports),
                         ensure_ascii=False, indent=2))
    else:
        print(f"{success} von {n} Szenarien bestanden · {checks} Prüfschritte ausgeführt")
    return int(n != success)


if __name__ == "__main__":
    raise SystemExit(_main())
