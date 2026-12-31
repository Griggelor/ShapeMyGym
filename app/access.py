"""Lokale Zutrittsprüfung mit optionalem Testnetz. Kein Schaltbefehl oder externer Dienst."""
from __future__ import annotations

import base64
import csv
import hashlib
import io
import json
import re
import secrets
import time
from datetime import datetime, timezone

from . import finance, providers
from .diagnostics import event
from .common import AppError, access_time, strict_json, audit, berlin, eligible, ensure, now, one, rows, today
from .vendor.qrencoder import QRCode, QRErrorCorrectLevel

FRONT = ("admin", "service")
MONITOR = FRONT + ("tech",)
BILLING = ("admin", "finance")
PARTNERS = ("epassi", "wellpass")
# Ein bestätigter Besuch ist von Freigabe und Sensorsignal unabhängig.
# Der Offenalarm zählt bereits vor der Bestätigung des Türschlusses einmal.
VISIT_SQL = """((decision='granted' AND door IN ('opened','open_alarm'))
             OR (decision IN ('granted','unclear') AND COALESCE(pending,0)=0 AND resolution='used'))"""
ADMISSION = "admission350"
AMENDMENT = "visitAmendment350"
READERS = ("Eingang", "Zweitleser")
WINDOW = 60
SINGLE = 10
TIMEOUT = 2
VALIDITY = 600
COLUMNS = ("standort", "partner", "monat", "besuche", "ausgeschlossen", "gutgeschrieben",
           "satz_cent", "gutschrift_cent", "auszahlung_cent")
SCENARIOS = ("normal", "offline", "lost", "late", "malformed", "interrupted", "denied",
             "wrong_site", "wrong_account", "wrong_net", "no_contact", "stuck", "open_alarm")
SCHEMA = (
    """CREATE TABLE IF NOT EXISTS access_tickets(
        digest TEXT PRIMARY KEY, site TEXT NOT NULL, contract_id INTEGER NOT NULL REFERENCES contracts(id),
        issued REAL NOT NULL, expires REAL NOT NULL, used INTEGER NOT NULL DEFAULT 0)""",
    "CREATE INDEX IF NOT EXISTS ticket_expiry ON access_tickets(expires)",
    """CREATE TABLE IF NOT EXISTS access_links(
        site TEXT, member_id INTEGER REFERENCES members(id), network TEXT, reference TEXT, created TEXT,
        PRIMARY KEY(site,member_id,network), UNIQUE(site,network,reference))""",
    """CREATE TABLE IF NOT EXISTS access_proofs(
        id INTEGER PRIMARY KEY, site TEXT, contract_id INTEGER REFERENCES contracts(id), network TEXT,
        member_id INTEGER REFERENCES members(id), issued REAL, expires REAL, used INTEGER DEFAULT 0)""",
    """CREATE TABLE IF NOT EXISTS access_events(
        id INTEGER PRIMARY KEY, site TEXT, member_id INTEGER, contract_id INTEGER, kind TEXT, reader TEXT,
        created TEXT, day TEXT, instant REAL, decision TEXT, reason TEXT, door TEXT, called INTEGER,
        spent INTEGER, proof_id INTEGER, pending INTEGER, resolution TEXT DEFAULT '', first_visit INTEGER)""",
    "CREATE INDEX IF NOT EXISTS entry_checks ON access_events(site,member_id,instant)",
    "CREATE INDEX IF NOT EXISTS entry_day ON access_events(site,day,id)",
    """CREATE TABLE IF NOT EXISTS access_reports(
        id INTEGER PRIMARY KEY, site TEXT, partner TEXT, period TEXT, visits INTEGER, excluded INTEGER,
        expected INTEGER, credited INTEGER, difference INTEGER, unit INTEGER, credit INTEGER, payout INTEGER,
        status TEXT, created TEXT, resolution TEXT DEFAULT '', UNIQUE(site,partner,period))""",
)


def init(db):
    for sql in SCHEMA:
        db.execute(sql)


def seed(db, site):
    """Erfundene Ereignisse und eine Abweichung zur Übung. Kein echter Check-in."""
    off = 0 if site == "Nord" else 10
    for member, decision, reason in ((1, "granted", "Testvertrag aktiv"),
                                      (6, "denied", "App-Check-in fehlt")):
        c = one(db, "SELECT * FROM contracts WHERE site=? AND id=?", (site, member + off))
        if c:
            _event(db, site, c, "Eingang", decision, reason,
                   door="opened" if decision == "granted" else "none", ts=time.time()-120)
    _store_report(db, (site, "epassi", "2026-10", 100, 3, 96, 500, 48000, 48000))


def _event(db, site, c, reader, decision, reason, *, door="none", called=0, proof=None,
           spent=0, first_visit=None, ts=None, reserved=None):
    instant = ts if ts is not None else access_time(time.time())
    created = now() if ts is None else datetime.fromtimestamp(instant, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    pending = int(decision == "unclear" or door in ("no_contact", "stuck", "open_alarm"))
    e = dict(site=site, member_id=c and c["member_id"], contract_id=c and c["id"],
             kind=c and c["kind"], reader=reader, created=created, day=today(), instant=instant,
             decision=decision, reason=reason, door=door, called=called, spent=spent,
             proof_id=proof, pending=pending, first_visit=first_visit)
    if reserved is None:
        key = db.execute(f"INSERT INTO access_events({','.join(e)}) VALUES({','.join('?' for _ in e)})",
                         tuple(e.values())).lastrowid
    else:
        key = reserved
        assignments = ",".join(k+"=?" for k in e)
        updated = db.execute(f"""UPDATE access_events SET {assignments} WHERE id=? AND site=?
                              AND contract_id=? AND pending=1 AND decision='unclear'""",
                             (*e.values(),key,site,c["id"]))
        ensure(updated.rowcount==1,"Vorgang wurde bereits geklärt. Bitte das Leserprotokoll prüfen.")
    return {"id": key, "decision": decision, "reason": reason, "door": door,
            "pending": pending, "called": called, "first_visit": first_visit}


def _contract(db, ctx, cid):
    ensure(isinstance(cid, (int,str)) and str(cid).isascii() and str(cid).isdigit(), "Vertrag wählen.")
    c = one(db, "SELECT * FROM contracts WHERE site=? AND id=?", (ctx["site"], cid))
    ensure(c and (ctx["role"] != "member" or ctx["member_id"] == c["member_id"]),
           "Vertrag nicht verfügbar.")
    return c


def _fingerprint(value):
    return hashlib.sha256(value.encode("ascii")).hexdigest()


def qr_matrix(token):
    code = QRCode(3, QRErrorCorrectLevel.M)
    code.addData(token)
    code.make()
    return ["".join("1" if bit else "0" for bit in row) for row in code.modules]


def _issue(db, ctx, c):
    ensure(eligible(c, today()), "Heute kein aktiver Vertrag. Laufzeit oder Ruhezeit prüfen.")
    ensure(c["visits"] != 0, "Kein Guthaben mehr verfügbar.")
    ensure(c["kind"] in PARTNERS or finance.is_paid(db, c["id"]),
           "Die Erstzahlung ist noch offen.")
    token = "SMG-" + base64.b32encode(secrets.token_bytes(16)).decode("ascii").rstrip("=")
    stamp = time.time()
    # Entfernte Tickets bleiben ungültig. Rohcodes gelangen nie in die Datenbank.
    db.execute("DELETE FROM access_tickets WHERE expires<?", (stamp - 86400,))
    db.execute("INSERT INTO access_tickets(digest,site,contract_id,issued,expires) VALUES (?,?,?,?,?)",
               (_fingerprint(token), ctx["site"], c["id"], stamp, stamp+WINDOW))
    return {"token": token, "expires": stamp + WINDOW, "ttl": WINDOW, "qr": qr_matrix(token)}


def _link(db, ctx, c, d):
    ensure(c["kind"] in PARTNERS, "Firmenfitness-Vertrag erforderlich.")
    code = str(d.get("code", "")).strip()
    if c["kind"] == "wellpass":
        ensure(code == "123456789", "Im Test bitte die angegebene Test-TAN verwenden.")
    else:
        ensure(code == "TEST-EP", "Im Test bitte die angegebene Bestätigung verwenden.")
    providers.verify(c, "link")
    reference=secrets.token_hex(12)
    if c["kind"]=="epassi" and providers.active():
        from .aggregator_lab import account
        reference=account(ctx["site"],c["member_id"])
    # Simuliertes Ergebnis der Kontoverknüpfung. Keine TAN oder fremde Kontodaten speichern.
    db.execute("INSERT OR IGNORE INTO access_links VALUES(?,?,?,?,?)",
               (ctx["site"], c["member_id"], c["kind"], reference, now()))
    audit(db, ctx, "access.link", f"Testverknüpfung · Vertrag {c['id']}")
    return {"linked": True}


def _linked(db, c):
    return one(db, "SELECT 1 FROM access_links WHERE site=? AND member_id=? AND network=?",
               (c["site"], c["member_id"], c["kind"]))


def _checkin(db, ctx, c):
    ensure(c["kind"] in PARTNERS and _linked(db, c), "Zuerst das Testkonto verknüpfen.")
    ensure(eligible(c, today()), "Heute nicht zugangsberechtigt.")
    stamp = time.time()
    providers.verify(c, "checkin", stamp)
    db.execute("UPDATE access_proofs SET used=1 WHERE site=? AND contract_id=?", (ctx["site"], c["id"]))
    db.execute("""INSERT INTO access_proofs(site,contract_id,network,member_id,issued,expires)
                  VALUES(?,?,?,?,?,?)""",
               (ctx["site"], c["id"], c["kind"], c["member_id"], stamp, stamp+VALIDITY))
    return {"valid_for": VALIDITY}


def in_hours(start, end, clock):
    """Halboffenes Intervall. Unterstützt Zeitfenster über Mitternacht."""
    if not start or not end:
        return False
    return start <= clock < end if start <= end else clock >= start or clock < end


def kapri_payload(site, token, reader="Eingang", *, legacy=False):
    """Baut ausschließlich ein synthetisches Kapri-Online-Ereignis für das Labor."""
    if legacy:
        return json.dumps({"msgType":"on_uart_receive","msgArg":{
            "sEUI64":f"TEST-{site}-{READERS.index(reader)+1}", "sPosition":"main",
            "sToken":"nur-test", "sData":token}})
    from .kapri_api import fixture_payload
    return fixture_payload(site, token, reader)


def read_kapri(site, raw):
    ensure(isinstance(raw, str) and 0 < len(raw) <= 1024, "Für das Testereignis 1 bis 1.024 Zeichen als JSON einfügen.",
           code="KAPRI_SIZE", field="raw")
    try:
        msg = strict_json(raw)
    except AppError as exc:
        raise AppError(str(exc),code=exc.code,field="raw",line=exc.line) from None
    ensure(isinstance(msg, dict) and isinstance(msg.get("msgArg"), dict),
           "Die Gerätenachricht muss das Objekt msgArg enthalten. Bitte die Testvorlage neu öffnen.",
           code="KAPRI_FIELDS", field="raw")
    arg = msg["msgArg"]
    if re.fullmatch(r"[a-fA-F0-9]{16}",str(arg.get("sEUI64",""))):
        from .kapri_api import read_fixture
        return read_fixture(site,raw)
    # Alte Testereignisse von 3.2 werden nur als Laborformat akzeptiert.
    ensure(msg.get("msgType") == "on_uart_receive", "Als Nachrichtentyp msgType wird on_uart_receive erwartet.",
           code="KAPRI_TYPE", field="raw")
    ensure(arg.get("sToken") == "nur-test" and arg.get("sPosition") == "main",
           "Testkennung oder Position in msgArg stimmt nicht. Bitte die Werte aus der Testvorlage übernehmen.",
           code="KAPRI_AUTH", field="raw")
    readers = {f"TEST-{site}-{i+1}": r for i, r in enumerate(READERS)}
    key = arg.get("sEUI64")
    ensure(type(key) is str and key in readers, "Unbekannter Testleser. Standort und Gerätefeld sEUI64 mit der Vorlage vergleichen.",
           code="KAPRI_READER", field="raw")
    value = arg.get("sData")
    ensure(isinstance(value, str) and re.fullmatch(r"SMG-[A-Z2-7]{26}", value.rstrip("\r\n")),
           "Im Feld sData fehlt ein gültiger QR-Inhalt. Einen neuen Testcode erzeugen und vollständig einfügen.",
           code="KAPRI_QR", field="raw")
    return readers[key], value.rstrip("\r\n")


def _partner_response(c, proof, first, scenario, digest=None):
    """Erst nach lokaler Berechtigungsprüfung das gewählte Testnetz anfragen."""
    return providers.admission(c, proof, first, scenario, digest)


def _scan(db, ctx, token, reader, scenario, clock="", *, partners=None):
    ensure(reader in READERS and scenario in SCENARIOS, "Unbekannter Testfall.")
    ensure(isinstance(token, str) and re.fullmatch(r"SMG-[A-Z2-7]{26}", token),
           "Der QR-Inhalt muss mit SMG- beginnen und danach 26 Zeichen enthalten. Bitte den vollständigen Code neu scannen.",code="QR_FORMAT",field="token")
    site = ctx["site"]
    stamp = time.time()
    digest = _fingerprint(token)
    t = one(db, "SELECT * FROM access_tickets WHERE site=? AND digest=?", (site, digest))
    c = _contract(db, ctx, t["contract_id"]) if t else None

    reserved=None
    review=None

    def stop(text, *, unclear=False, called=0, code=None):
        code = code or {
            "Code für diesen Standort unbekannt":"QR_UNKNOWN", "Code bereits verwendet":"QR_USED",
            "Code abgelaufen oder noch nicht gültig":"QR_EXPIRED", "Leser offline · kein Nachholen":"READER_OFFLINE",
            "Vertrag nicht aktiv oder pausiert":"CONTRACT_INACTIVE", "Außerhalb des Tarifzeitfensters":"OUTSIDE_HOURS",
            "Kein Guthaben":"NO_CREDIT", "Erstzahlung fehlt":"UNPAID", "Doppelscan oder ungeklärter Vorgang":"SCAN_BLOCKED",
            "Testkonto nicht verknüpft":"LINK_MISSING", "Partnerantwort unbekannt":"PARTNER_TIMEOUT",
            "Antwort verspätet · Prüfung erforderlich":"PARTNER_LATE", "App-Check-in fehlt":"CHECKIN_MISSING",
            "Partnerstatus abgelehnt":"PARTNER_DENIED", "Unklare Partnerantwort":"PARTNER_SCHEMA",
            "Besuchsnachweis passt nicht":"PARTNER_RECEIPT",
        }.get(text, "SCAN_DENIED")
        event("access","response" if called else "validate",code)
        reference = providers.admission_reference(c,*review,digest) if unclear and review else None
        result = _event(db, site, c, reader, "unclear" if unclear else "denied", text,
                        called=called, reserved=reserved, proof=review[0]["id"] if reference else None)
        if reference:
            from .operations import _save
            _save(db,site,ADMISSION,result["id"],reference)
        return result

    if not t:
        return stop("Code für diesen Standort unbekannt")
    if t["used"]:
        return stop("Code bereits verwendet")
    if not (t["issued"] <= stamp < t["expires"]):
        return stop("Code abgelaufen oder noch nicht gültig")
    ensured = db.execute("UPDATE access_tickets SET used=1 WHERE digest=? AND used=0", (digest,))
    ensure(ensured.rowcount == 1, "Code bereits verwendet.")
    if scenario == "offline":
        return stop("Leser offline · kein Nachholen")
    if not eligible(c, today()):
        return stop("Vertrag nicht aktiv oder pausiert")
    if not in_hours(c["open_from"], c["open_to"], clock or berlin().strftime("%H:%M")):
        return stop("Außerhalb des Tarifzeitfensters")
    if c["visits"] == 0:
        return stop("Kein Guthaben")
    if c["kind"] not in PARTNERS and not finance.is_paid(db, c["id"]):
        return stop("Erstzahlung fehlt")
    if one(db, """SELECT 1 FROM access_events WHERE site=? AND member_id=?
                  AND (pending=1 OR (decision='granted' AND instant>?))""",
           (site, c["member_id"], access_time(stamp)-SINGLE)):
        return stop("Doppelscan oder ungeklärter Vorgang")
    called, proof_id, first = 0, None, None
    if c["kind"] in PARTNERS:
        if not _linked(db, c):
            return stop("Testkonto nicht verknüpft")
        if partners and c["kind"]=="epassi" and partners.aggregator:
            from .aggregator_lab import account
            link=one(db,"SELECT reference FROM access_links WHERE site=? AND member_id=? AND network='epassi'",
                     (site,c["member_id"]))
            if not partners.local or not providers.active() or link["reference"]!=account(site,c["member_id"]):
                return stop("Testkonto nicht verknüpft")
            partners=None  # Dieselbe Zutrittsprüfung wie im Spiel über den gebundenen Aggregator.
        if partners:
            from . import wellpass_api
            if c["kind"]!="wellpass" or site not in partners.visits:
                return stop("Anbieter im Partnerprofil gesperrt")
            link=one(db,"SELECT reference FROM access_links WHERE site=? AND member_id=? AND network='wellpass'",
                     (site,c["member_id"]))
            if partners.local:
                proof=one(db,"""SELECT id,expires FROM access_proofs WHERE site=? AND contract_id=?
                          AND network='wellpass' AND member_id=? AND issued<=? AND expires>? AND used=0
                          ORDER BY id DESC LIMIT 1""",(site,c["id"],c["member_id"],stamp,stamp))
                if not proof:return stop("App-Check-in fehlt")
                proof_id=proof["id"]
            # Partnerprofile haben keinen übergeordneten Spielstand-Commit. Den verbrauchten
            # QR und die Sicherheitssperre vor dem potenziell wirksamen POST festschreiben.
            reserved=_event(db,site,c,reader,"unclear","Wellpass-Prüfung unterbrochen · Besuch abgleichen",
                            proof=proof_id)["id"]
            db.commit()
            db.execute("BEGIN IMMEDIATE")
            ensure(one(db,"SELECT id FROM access_events WHERE id=? AND site=? AND pending=1",(reserved,site))
                   and _contract(db,ctx,c["id"])==c and _linked(db,c),
                   "Zutritt hat sich geändert. Offenen Fall prüfen.")
            if time.time()>=t["expires"] or not eligible(c,today()) or not in_hours(
                    c["open_from"],c["open_to"],berlin().strftime("%H:%M")):
                return stop("Vertrag, Zutrittszeit oder Testcode abgelaufen")
            if partners.local and not one(db,"SELECT 1 FROM access_proofs WHERE id=? AND used=0 AND expires>?",
                                           (proof_id,time.time())):
                return stop("App-Check-in fehlt")
            called=1
            try:
                first=partners.visits[site].admission(link["reference"])
            except wellpass_api.Error as exc:
                if exc.denial:
                    if exc.denial=="missing":
                        return stop("App-Check-in fehlt",called=1)
                    reasons={"corporateFitnessMembershipExpired":"Wellpass-Mitgliedschaft abgelaufen",
                             "corporateFitnessMembershipNotStarted":"Wellpass-Mitgliedschaft beginnt später",
                             "corporateFitnessGymNotInNetwork":"Standort nimmt nicht an Wellpass teil",
                             "corporateFitnessGymNotInNetworkPlus1":"Standort nimmt nicht an Wellpass Plus1 teil"}
                    return stop(reasons.get(exc.code,"Partnerstatus abgelehnt"),called=1,code="PARTNER_DENIED")
                return stop("Unklare Partnerantwort",unclear=True,called=1,code="PARTNER_SCHEMA")
            except OSError:
                return stop("Partnerantwort unbekannt",unclear=True,called=1)
            finish=time.time()
            if finish-stamp>=TIMEOUT or finish>=t["expires"] or (partners.local and finish>=proof["expires"]):
                return stop("Antwort verspätet · Prüfung erforderlich",unclear=True,called=1)
            if partners.local:
                db.execute("UPDATE access_proofs SET used=1 WHERE site=? AND member_id=? AND network='wellpass'",
                           (site,c["member_id"]))
        else:
            proof = one(db, """SELECT * FROM access_proofs WHERE site=? AND contract_id=? AND network=?
                            AND member_id=? AND used=0 AND issued<=? AND expires>? ORDER BY id DESC LIMIT 1""",
                        (site, c["id"], c["kind"], c["member_id"], stamp, stamp))
            first = not one(db, """SELECT 1 FROM access_events WHERE site=? AND member_id=? AND kind=?
                                 AND (decision='granted' OR (decision='unclear' AND pending=0
                                      AND first_visit IN (0,1)))""", (site,c["member_id"],c["kind"]))
            called = 1
            scenario = providers.scenario(c["kind"], scenario)
            review = proof,first,scenario
            try:
                resp = _partner_response(c, proof, first, scenario, digest)
            except (TimeoutError, InterruptedError):
                return stop("Partnerantwort unbekannt", unclear=True, called=called)
            finish = max(time.time(), stamp + (2.1 if scenario == "late" else .1))
            if finish-stamp >= TIMEOUT or finish >= t["expires"]:
                return stop("Antwort verspätet · Prüfung erforderlich", unclear=True, called=called)
            if isinstance(resp, dict) and resp.get("status") in ("App-Check-in fehlt", "Partnerstatus abgelehnt"):
                return stop(resp["status"], called=called)
            if (not isinstance(resp, dict) or resp.get("status") != "ok"
                    or type(resp.get("firstAdmission")) is not bool or resp["firstAdmission"] != first
                    or resp.get("network") != c["kind"]):
                return stop("Unklare Partnerantwort", unclear=True, called=called,
                            code="PARTNER_NETWORK" if isinstance(resp,dict) and resp.get("status")=="ok" and resp.get("network")!=c["kind"] else "PARTNER_SCHEMA")
            if not proof or type(resp.get("member")) is not int or type(resp.get("receipt")) is not int or \
                    resp.get("site") != site or resp.get("member") != c["member_id"] or \
                    resp.get("receipt") != proof["id"] or finish >= proof["expires"]:
                return stop("Besuchsnachweis passt nicht", called=called,
                            code="PARTNER_SITE" if resp.get("site")!=site else "PARTNER_ACCOUNT" if resp.get("member")!=c["member_id"] else "PARTNER_RECEIPT")
            proof_id = proof["id"]
            ensure(db.execute("UPDATE access_proofs SET used=1 WHERE id=? AND used=0",
                              (proof_id,)).rowcount == 1, "Besuchsnachweis verbraucht.")
            first = resp["firstAdmission"]
    spent = int(c["visits"] > 0)
    if spent:
        changed = db.execute("UPDATE contracts SET visits=visits-1 WHERE site=? AND id=? AND visits>0",
                             (site, c["id"]))
        ensure(changed.rowcount == 1, "Guthaben verbraucht.")
    door = scenario if scenario in ("no_contact", "stuck", "open_alarm") else "opened"
    reason = {"no_contact": "Türkontakt fehlt", "stuck": "Tür blieb geschlossen",
              "open_alarm": "Offenalarm · Testschwelle überschritten"}.get(door)
    if reason:
        event("access","response",{"no_contact":"CONTACT_MISSING","stuck":"DOOR_CLOSED","open_alarm":"DOOR_ALARM"}[door])
    if not reason:
        reason = "Vertrag aktiv" if not called else ("Erstbesuch bestätigt" if first else "Folgebesuch bestätigt")
    return _event(db, site, c, reader, "granted", reason, door=door, called=called,
                  proof=proof_id, spent=spent, first_visit=first, reserved=reserved)


def _resolve(db, ctx, d):
    from .operations import _get, _save
    e = one(db, f"SELECT *,{VISIT_SQL} AS counted FROM access_events WHERE site=? AND id=? AND pending=1",
            (ctx["site"],d.get("id")))
    ensure(e, "Kein offener Vorgang gefunden.")
    resolution = d.get("resolution")
    ensure(resolution in ("used", "failed"), "Ergebnis des Abgleichs wählen.")
    ensure(e["door"] != "open_alarm" or resolution == "used", "Türschluss bestätigen.")
    reference = _get(db,e["site"],ADMISSION,e["id"])
    first = providers.read_admission(e,reference) if reference is not None else e["first_visit"]
    if e["spent"] and resolution == "failed":
        db.execute("UPDATE contracts SET visits=visits+1 WHERE id=? AND site=? AND visits>=0",
                   (e["contract_id"], ctx["site"]))
    db.execute("UPDATE access_events SET pending=0, resolution=?,first_visit=? WHERE id=?",
               (resolution,first,e["id"]))
    db.execute("UPDATE access_proofs SET used=1 WHERE contract_id=?", (e["contract_id"],))
    if resolution=="used" and not e["counted"] and e["kind"] in PARTNERS:
        report = one(db,"""SELECT id FROM access_reports
                            WHERE site=? AND partner=? AND period=?""",(e["site"],e["kind"],e["day"][:7]))
        if report:
            # Der Originalbericht einschließlich seiner Bewertung bleibt unverändert.
            _save(db,e["site"],AMENDMENT,e["id"],dict(event=e["id"],report=report["id"],
                  partner=e["kind"],period=e["day"][:7],at=now(),reviewed=""))
            audit(db,ctx,"access.amendment",f"Bericht {report['id']} · Nachtrag zu Vorgang {e['id']}")
    proof = " · Partnerregistrierung bestätigt" if reference and first is not None else ""
    audit(db, ctx, "access.resolve", f"Vorgang {e['id']} · {resolution}"+proof)
    return {"resolved": True}


def _parse(site, text):
    ensure(isinstance(text,str) and 0<len(text.encode("utf-8"))<=150000,
           "Eine UTF-8-Datei mit höchstens 150 kB auswählen oder den Berichtsinhalt einfügen.",code="REPORT_SIZE",field="csv")
    lines=csv.reader(io.StringIO(text.lstrip("\ufeff"),newline=""),delimiter=";",strict=True)
    parsed={}
    try:
        ensure(tuple(next(lines,[]))==COLUMNS, "Zeile 1 · Bitte die neun Spalten in der Reihenfolge der Vorlage übernehmen und mit Semikolon trennen.",
               code="REPORT_HEADER",line=1,field="csv")
        while True:
            n=lines.line_num+1
            row=next(lines,None)
            if row is None:
                break
            if not row:
                continue
            def check(ok,message,code,field="csv"):
                ensure(ok,f"Zeile {n} · {message}",code="REPORT_"+code,line=n,field=field)
            check(len(row)==len(COLUMNS), "Genau neun Spalten mit Semikolon trennen. Auch leere Felder berücksichtigen.", "COLUMNS")
            row_site, network, period, *amounts = (x.strip() for x in row)
            network=network.lower()
            check(row_site==site,"Standort und ausgewähltes Studio müssen übereinstimmen.","SITE","standort")
            check(network in PARTNERS,"Als Partner epassi oder wellpass eintragen.","PARTNER","partner")
            check(re.fullmatch(r"20[0-9]{2}-(0[1-9]|1[0-2])",period),"Monat im Format JJJJ-MM eintragen, zum Beispiel 2026-03.","MONTH","monat")
            for column, value in zip(COLUMNS[3:],amounts):
                check(re.fullmatch(r"[0-9]{1,9}",value),
                      f"Spalte „{column}“ benötigt eine ganze Zahl von 0 bis 999999999."+
                      (" Beträge in Cent ohne Komma oder Währung eintragen." if column.endswith("_cent") else ""),
                      "NUMBER",column)
            nums=tuple(map(int,amounts))
            check(nums[1]<=nums[0],"Die ausgeschlossenen Besuche übersteigen die gemeldeten Besuche. Bitte beide Spalten vergleichen.","EXCLUDED","ausgeschlossen")
            key=(site,network,period)
            check(key not in parsed or parsed[key]==nums,"Dieser Partner und Monat ist mehrfach mit abweichenden Werten enthalten. Bitte abgleichen.","CONFLICT")
            parsed[key]=nums
            check(len(parsed)<=240,"Maximal 240 Berichte gemeinsam einlesen. Bitte die Datei aufteilen.","LIMIT")
    except csv.Error:
        line=max(1,lines.line_num)
        raise AppError(f"CSV nahe Zeile {line} prüfen. Felder mit Anführungszeichen vollständig schließen und Semikolon als Trennzeichen verwenden.",
                       code="REPORT_SYNTAX",field="csv",line=line) from None
    ensure(parsed,"Unter der Kopfzeile fehlt ein Bericht. Bitte mindestens eine Datenzeile ergänzen.",code="REPORT_EMPTY",field="csv")
    return [k+v for k,v in parsed.items()]


def _store_report(db, entry, preview=False):
    site, network, period, visits, excluded, credited, unit, credit, payout = entry
    prev = one(db, """SELECT visits,excluded,credited,unit,credit,payout FROM access_reports
                       WHERE site=? AND partner=? AND period=?""", (site, network, period))
    if prev:
        ensure(tuple(prev.values()) == tuple(entry[3:]),
               "Der Bericht weicht vom gespeicherten Stand ab. Bitte vor dem Import die bestehende Monatsabrechnung abgleichen.",code="REPORT_CONFLICT",field="csv")
        return "duplicate"
    if preview:
        return "new"
    expected = visits - excluded
    status = "open" if expected != credited or credited*unit != credit or credit != payout else "ok"
    db.execute("""INSERT INTO access_reports(site,partner,period,visits,excluded,expected,credited,
                  difference,unit,credit,payout,status,created) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
               (site, network, period, visits, excluded, expected, credited, expected-credited, unit, credit, payout, status, now()))
    return "new"


def _report_csv(db, ctx, text, preview):
    parsed = _parse(ctx["site"], text)
    # Kollisionen vor der ersten Änderung prüfen, auch bei Aufruf in einem fremden Transaktionskontext.
    duplicates = sum(_store_report(db, row, True) == "duplicate" for row in parsed)
    if not preview:
        for row in parsed:
            _store_report(db, row)
        audit(db, ctx, "access.import", f"{len(parsed)-duplicates} Berichte importiert.")
    return {"new": len(parsed) - duplicates, "duplicates": duplicates, "preview": preview}


def view(db, ctx):
    site, role = ctx["site"], ctx["role"]
    result = {"events": [], "pending": [], "reports": [], "networks": [], "visits": [],
              "summary": {"scans": 0, "denied": 0, "difference": 0}}
    if role not in MONITOR + ("finance", "member"):
        return result
    args = (site, ctx["member_id"]) if role == "member" else (site,)
    where = "site=?" + (" AND member_id=?" if role == "member" else "")
    result["summary"].update(one(db, f"""SELECT COUNT(*) AS scans,
        COUNT(CASE WHEN decision<>'granted' THEN 1 END) AS denied
        FROM access_events WHERE {where} AND day=?""", args + (today(),)))
    if role != "finance":
        fields = "id,site,reader,created,day,decision,door,pending,resolution"
        if role != "tech":
            fields += ",member_id,contract_id,kind,reason,called,first_visit"
        result["events"] = rows(db, f"SELECT {fields} FROM access_events WHERE {where} ORDER BY id DESC LIMIT 100", args)
        if role == "tech":
            for e in result["events"]:
                e["reason"] = "Technische Übersicht"
        if role in FRONT:
            result["pending"] = rows(db, f"SELECT {fields} FROM access_events WHERE {where} AND pending=1 ORDER BY id DESC", args)
    if role in FRONT + ("member",):
        links = rows(db, f"""SELECT id,member_id,kind FROM contracts
                        WHERE {where} AND kind IN ('epassi','wellpass') ORDER BY id""", args)
        for link in links:
            ok = one(db, """SELECT MAX(expires) AS until FROM access_proofs
                WHERE site=? AND contract_id=? AND used=0 AND expires>?""", (site, link["id"], time.time()))
            result["networks"].append({"contract_id": link["id"], "linked": bool(_linked(db, {**link,"site":site})),
                                       "valid_until": ok["until"]})
    if role in BILLING + ("service",):
        from .operations import _all
        fields = "id,site,partner,period,visits,excluded,expected,credited,difference,status,created"
        if role in BILLING:
            fields += ",unit,credit,payout,resolution"
        result["reports"] = rows(db, f"""SELECT {fields} FROM access_reports WHERE site=?
                                          ORDER BY period DESC,partner""", args)
        pending = {(network,period):count for network,period,count in db.execute("""
            SELECT kind,substr(day,1,7),COUNT(*) FROM access_events
            WHERE site=? AND pending=1 AND kind IN ('epassi','wellpass')
            GROUP BY kind,substr(day,1,7)""",args)}
        reports = {}
        for r in result["reports"]:
            r["pendingVisits"] = pending.get((r["partner"],r["period"]),0)
            r["preliminary"] = bool(r["pendingVisits"])
            r["amendments"] = []
            reports[r["id"],r["partner"],r["period"]] = r
        for entry in _all(db,site,AMENDMENT):
            report = reports.get((entry["report"],entry["partner"],entry["period"]))
            if report:
                report["amendments"].append({k:entry[k] for k in ("event","at","reviewed")})
        result["summary"]["difference"] = sum(abs(r["difference"]) for r in result["reports"] if r["status"] == "open")
        result["visits"] = rows(db, f"""SELECT kind AS partner,substr(day,1,7) AS period,
            COUNT(CASE WHEN decision='granted' THEN 1 END) AS approved,
            COUNT(CASE WHEN door IN ('opened','open_alarm') THEN 1 END) AS moved,
            COUNT(CASE WHEN {VISIT_SQL} THEN 1 END) AS visits
            FROM access_events WHERE site=? AND kind IN ('epassi','wellpass')
            AND (decision='granted' OR {VISIT_SQL})
            GROUP BY partner,period ORDER BY period DESC""", args)
    return result


def handle(db, ctx, op, d, *, partners=None):
    role = ctx["role"]
    if op in ("issue", "link", "checkin"):
        ensure(role in FRONT + ("member",), "Kein Zugriff auf Testkonten.")
        c = _contract(db, ctx, d.get("contract_id"))
        if op == "link":
            return _link(db, ctx, c, d)
        if op == "checkin":
            return _checkin(db, ctx, c)
        return _issue(db, ctx, c)
    if op in ("scan", "kapri"):
        ensure(role in MONITOR + ("member",), "Keine Leseberechtigung.")
        if op == "kapri":
            ensure(role in MONITOR, "Keine Geräteprüfung möglich.")
            reader, token = read_kapri(ctx["site"], d.get("raw"))
        else:
            token, reader = d.get("token"), d.get("reader", "Eingang")
        scenario = d.get("scenario", "normal")
        ensure(role in MONITOR or scenario == "normal", "Keine Störungssimulation im Mitgliederportal.")
        ensure(role != "member" or reader == "Eingang", "Kein Zugriff auf Zweitleser.")
        clock = d.get("clock", "")
        if clock != "":
            ensure(role in FRONT and isinstance(clock, str)
                   and re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", clock),
                   "Zeitprobe nur für den Service.")
            audit(db, ctx, "access.clock", f"Virtueller Leser · Tarifzeit {clock}")
        res = _scan(db, ctx, token, reader, scenario, clock,partners=partners)
        if role == "tech":
            res["reason"] = "Technische Übersicht"
        return res
    if op == "resolve":
        ensure(role in FRONT, "Keine Freigabeberechtigung.")
        return _resolve(db, ctx, d)
    if op in ("preview", "import"):
        ensure(role in BILLING, "Keine Importberechtigung.")
        return _report_csv(db, ctx, d.get("csv"), op == "preview")
    if op == "settle":
        ensure(role in BILLING, "Keine Finanzberechtigung.")
        reason = d.get("reason")
        ensure(reason in ("Nachzahlung gebucht", "Differenz bestätigt", "Manuell abgeglichen"), "Klärungsgrund wählen.")
        if "event" in d:
            from .operations import _get, _save
            ensure(type(d["event"]) is int and type(d.get("id")) is int,"Nachtrag wählen.")
            item = _get(db,ctx["site"],AMENDMENT,d["event"])
            ensure(item and not item["reviewed"] and item["report"]==d["id"]
                   and item["event"]==d["event"] and one(db,"""SELECT id FROM access_reports
                   WHERE id=? AND site=? AND partner=? AND period=?""",
                   (d["id"],ctx["site"],item["partner"],item["period"])),"Kein offener Nachtrag.")
            _save(db,ctx["site"],AMENDMENT,d["event"],dict(item,reviewed=now()))
            audit(db,ctx,"access.settle",f"Bericht {d['id']} · Nachtrag zu Vorgang {d['event']} · {reason}")
            return {"resolved":True}
        changed = db.execute("""UPDATE access_reports SET status='resolved',resolution=?
                         WHERE id=? AND site=? AND status='open'""", (reason, d.get("id"), ctx["site"]))
        ensure(changed.rowcount == 1, "Kein offener Bericht.")
        audit(db, ctx, "access.settle", f"Bericht {d['id']} · {reason}")
        return {"resolved": True}
    raise AppError("Zutrittsfunktion nicht verfügbar. Bitte die Seite neu laden.",code="OP_UNKNOWN")
