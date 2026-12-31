"""Fachbrücke für das lokale Trainingsstudio.

Der Simulator liefert Bedienereignisse. Über Zulassung, Verbrauch, Belege und
Buchungen entscheiden die Dienste der mitgelieferten Studioverwaltung.
Sitzung, Freigabe des Simulator-Modus, Schreibtransaktion und Wiederholschutz
liegen beim Server. Keine Rohcodes, Gerätekonten oder Zahlungsdaten im Ergebnis.
"""
import re
import secrets
import time

from . import access, finance, studio
from .common import access_time, SITES, addmonths, audit, berlin, bound, clean, eligible, ensure, one, rows, today


VISITS = ("visit", "replay", "expired", "foreign", "scan")
PAYMENTS = ("pay", "confirm", "fail", "refund", "clear_payment")
ACTIONS = (*VISITS, *PAYMENTS, "new", "book", "unbook", "link", "checkin", "resolve")


def _guard(db, ctx):
    # Die Testleitung darf auch den absichtlichen Standortwechsel bei foreign auslösen.
    ensure(ctx.get("role") == "admin" and ctx.get("demo") and ctx.get("site") in SITES
           and one(db, """SELECT 1 FROM users WHERE login=? AND enabled=1 AND demo=1
                       AND role='admin' AND site='*' AND EXISTS (
                         SELECT 1 FROM meta WHERE key='mode' AND value='demo')""",
                   (ctx.get("user"),)), "Nur für die Testleitung im Simulator.")


def people(db, ctx):
    """Eine Auswahlzeile pro Vertrag. Saldo und Zahlungsstatus gelten für den Erstbeleg."""
    _guard(db, ctx)
    stamp, day = time.time(), today()
    out = rows(db, """
        SELECT c.id,c.member_id,m.name,c.kind,c.tariff_name tariff,c.visits,c.open_from,c.open_to,
               c.start,c.end,c.status,c.pause_from,c.pause_to,i.id invoice_id,
               COALESCE(i.amount - i.paid - i.credit,0) balance,
               COALESCE(i.review,'') review,COALESCE(i.dispute,0) dispute,
               EXISTS(SELECT 1 FROM access_links l
                      WHERE l.site=c.site AND l.member_id=c.member_id AND l.network=c.kind) linked,
               EXISTS(SELECT 1 FROM access_proofs p WHERE p.site=c.site AND p.contract_id=c.id
                      AND p.member_id=c.member_id AND p.network=c.kind
                      AND p.used=0 AND p.issued<=? AND p.expires>?) proof,
               e.id pending,e.door pending_door,
               (SELECT status FROM fin_attempts WHERE invoice_id=i.id
                AND status IN ('pending','unknown')) busy,
               EXISTS(SELECT 1 FROM fin_attempts WHERE invoice_id=i.id AND status='paid') refundable
        FROM contracts c JOIN members m ON m.id=c.member_id AND m.site=c.site
        LEFT JOIN fin_invoices i ON i.site=c.site AND i.contract_id=c.id AND i.initial=1
        LEFT JOIN access_events e ON e.id=(SELECT MAX(a.id) FROM access_events a
            WHERE a.site=c.site AND a.member_id=c.member_id AND a.contract_id=c.id AND a.pending=1)
        WHERE c.site=? ORDER BY c.id
        """, (stamp, stamp, ctx["site"]))
    for p in out:
        p["active"] = eligible(p, day)
        p["paid"] = finance.is_paid(db, p["id"])
        for field in ("linked", "proof", "refundable", "dispute"):
            p[field] = bool(p[field])
    return out


def courses(db, ctx):
    """Künftige Kurse mit der tatsächlichen Reihenfolge inklusive Nachrückern."""
    _guard(db, ctx)
    courses_ = rows(db, """SELECT id,title,starts,capacity FROM courses
                      WHERE site=? AND starts>? ORDER BY starts,id""",
                    (ctx["site"], berlin().strftime("%Y-%m-%dT%H:%M")))
    for course in courses_:
        course["bookings"] = [r[0] for r in db.execute(
            "SELECT member_id FROM bookings WHERE site=? AND course_id=? ORDER BY id",
            (ctx["site"], course["id"]))]
    return courses_


def _contract(db, ctx, cid):
    c = bound(db, ctx, "contracts", finance.number(cid))
    c["name"] = bound(db, ctx, "members", c["member_id"])["name"]
    return c


def _new(db, ctx, data):
    """Legt ein synthetisches Mitglied mit der neuesten aktiven Tarifversion an."""
    kind = data.get("kind", "monthly")
    ensure(isinstance(kind, str) and kind in studio.KINDS, "Tarifart prüfen.")
    tariff = one(db, """SELECT id FROM tariffs WHERE site=? AND kind=? AND enabled=1
                    ORDER BY id DESC LIMIT 1""", (ctx["site"], kind))
    ensure(tariff, "Kein freigegebener Tarif für diese Auswahl.")
    ref = secrets.token_hex(12)
    name = clean(data.get("name") or f"Testgast {ref[:5].upper()}", 80)
    ensure(name.isprintable(), "Namen ohne Steuerzeichen wählen.")
    young = kind == "u18"
    member = studio.handle(db, ctx, "member", {
        "name": name, "email": f"spiel-{ref}@example.invalid",
        "birth": addmonths(berlin().date(), -12 * (17 if young else 25)).isoformat(),
        "guardian": "Testvertretung" if young else "",
    })
    opened = studio.handle(db, ctx, "contract", {
        "member_id": member["id"], "tariff_id": tariff["id"],
        "request_id": "sim-" + ref, "confirm": "yes", "guardian": "yes" if young else "",
    })
    return _contract(db, ctx, opened["id"]), opened["invoice_id"]


def _partner(db, ctx, c, action):
    ensure(c["kind"] in access.PARTNERS, "Firmenfitness-Vertrag wählen.")
    ensure(not one(db, """SELECT 1 FROM access_events WHERE site=? AND member_id=?
                         AND pending=1""", (ctx["site"], c["member_id"])),
           "Zuerst den ausstehenden Zutritt klären.")
    data = {"contract_id": c["id"]}
    if action == "link":
        data["code"] = "TEST-EP" if c["kind"] == "epassi" else "123456789"
    result = access.handle(db, ctx, action, data)
    reason = "Testkonto verknüpft" if action == "link" else "App-Check-in bestätigt"
    return dict(result, reason=reason)


def _auto_checkin(db, ctx, c):
    if not access._linked(db, c):
        _partner(db, ctx, c, "link")
    stamp = time.time()
    if not one(db, """SELECT 1 FROM access_proofs WHERE site=? AND contract_id=?
               AND member_id=? AND network=? AND issued<=? AND expires>? AND used=0""",
               (ctx["site"], c["id"], c["member_id"], c["kind"], stamp, stamp)):
        _partner(db, ctx, c, "checkin")


def _read(db, ctx, config, data, token):
    reader, protocol = config.get("reader", "Eingang"), config.get("protocol", "kapri")
    ensure(reader in access.READERS and protocol in ("qr", "kapri"), "Leser oder Protokoll prüfen.")
    scan = dict(scenario=data.get("scenario", config.get("scenario", "normal")),
                clock=data.get("clock", config.get("clock", "12:00")))
    if "scenario" not in data and scan["scenario"] == "normal":
        # Bei gescannten Portal-QRs stammt die Netzzuordnung allein vom Server.
        match = one(db, """SELECT c.kind FROM access_tickets t JOIN contracts c
                      ON c.id=t.contract_id AND c.site=t.site WHERE t.site=? AND t.digest=?""",
                    (ctx["site"], access._fingerprint(token)))
        if match and match["kind"] in access.PARTNERS:
            scan["scenario"] = config.get(match["kind"], "normal")
    if protocol == "kapri":
        scan["raw"] = access.kapri_payload(ctx["site"], token, reader)
        event = access.handle(db, ctx, "kapri", scan)
    else:
        scan.update(reader=reader, token=token)
        event = access.handle(db, ctx, "scan", scan)
    return dict(event, clock=scan["clock"], scenario=scan["scenario"])


def _visit(db, ctx, c, action, data, config):
    scenario = data.get("scenario", config.get("scenario", "normal"))
    clock = data.get("clock", config.get("clock", "12:00"))
    ensure(scenario in access.SCENARIOS, "Unbekannter Testfall.")
    ensure(isinstance(clock, str) and re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", clock),
           "Uhrzeit der Tarifprobe prüfen.")
    at = ctx
    if action == "scan":
        # Der Vertrag wird aus dem tatsächlich gelesenen Code ermittelt.
        token = data.get("qr")
        ensure(isinstance(token, str) and len(token) <= 128, "QR-Inhalt prüfen.")
        token = token.strip()
        ensure(re.fullmatch(r"SMG-[A-Z2-7]{26}", token), "Vollständigen Testcode einlesen.")
    else:
        try:
            token = access.handle(db, ctx, "issue", {"contract_id": c["id"]})["token"]
        except ValueError as exc:
            # Hier wurde kein Leser angesprochen. Deshalb entsteht auch kein Scan.
            audit(db, ctx, "sim.issue.denied", f"Vertrag {c['id']} · {exc}")
            return c, dict(reason=str(exc), decision="denied", stage="issue",
                           scenario=scenario, clock=clock)
        if action == "expired":
            # Nur die gerade erzeugte Testkarte altern. Systemzeit, fremde und
            # bereits im Mitgliedsportal ausgegebene Codes bleiben unverändert.
            changed = db.execute("""UPDATE access_tickets SET issued=issued-?,expires=expires-?
                                    WHERE site=? AND contract_id=? AND digest=? AND used=0""",
                                 (access.WINDOW+1, access.WINDOW+1, ctx["site"],
                                  c["id"], access._fingerprint(token)))
            ensure(changed.rowcount == 1, "Zeitprobe konnte nicht vorbereitet werden.")
        elif action == "foreign":
            at = dict(ctx, site=next(site for site in SITES if site != ctx["site"]))
        elif c["kind"] in access.PARTNERS and config.get("autoCheckin", True) is True:
            if not one(db, """SELECT 1 FROM access_events WHERE site=? AND member_id=?
                       AND (pending=1 OR (decision='granted' AND instant>?))""",
                       (ctx["site"], c["member_id"], access_time(time.time())-access.SINGLE)):
                _auto_checkin(db, ctx, c)
    result = _read(db, at, config, data, token)
    result.update(event_id=result.pop("id"), event_site=at["site"], stage="scan")
    if action == "scan":
        record = one(db, "SELECT contract_id FROM access_events WHERE site=? AND id=?",
                     (at["site"], result["event_id"]))
        if record["contract_id"] is not None:
            c = _contract(db, at, record["contract_id"])
    if action == "replay":
        result["replay"] = _read(db, at, config, data, token)
    result["allowed"] = result["decision"] == "granted" and result["door"] in ("opened", "open_alarm")
    return c, result


def _resolve(db, ctx, c, data):
    pending = one(db, """SELECT id FROM access_events WHERE site=? AND contract_id=?
                       AND member_id=? AND pending=1 ORDER BY id DESC LIMIT 1""",
                  (ctx["site"], c["id"], c["member_id"]))
    ensure(pending, "Kein offener Zutrittsfall für diesen Vertrag.")
    if "event_id" in data:
        ensure(pending["id"] == finance.number(data["event_id"]), "Vorgang hat sich geändert.")
    resolution = data.get("resolution")
    access.handle(db, ctx, "resolve", {"id": pending["id"], "resolution": resolution})
    return dict(event_id=pending["id"], resolution=resolution,
                reason="Besuch bestätigt" if resolution == "used" else "Kein Besuch bestätigt")


def _payment(db, ctx, c, action, data, config):
    invoice = one(db, """SELECT id,amount-paid-credit AS balance FROM fin_invoices
                    WHERE site=? AND contract_id=? AND member_id=? AND initial=1""",
                  (ctx["site"], c["id"], c["member_id"]))
    ensure(invoice, "Dieser Vertrag hat keinen Erstbeleg.")
    iid = invoice["id"]
    busy = one(db, """SELECT id FROM fin_attempts
                   WHERE invoice_id=? AND status IN ('pending','unknown')""", (iid,))
    if action == "clear_payment":
        finance.handle(db, ctx, "release", {"invoice_id": iid})
        return dict(invoice_id=iid, reason="Erstbeleg zur Zahlung freigegeben")
    if action in ("confirm", "fail"):
        ensure(busy, "Kein offener Zahlungsversuch.")
        result = finance.handle(db, ctx, "finish", {
            "attempt_id": busy["id"], "result": "paid" if action == "confirm" else "failed"})
    elif action == "refund":
        ensure(not busy, "Zahlungsstatus zuerst klären.")
        paid = one(db, """SELECT id,method FROM fin_attempts
                        WHERE invoice_id=? AND status='paid' ORDER BY id DESC LIMIT 1""", (iid,))
        ensure(paid, "Keine bestätigte Zahlung zur Rückbuchung.")
        op = "return" if paid["method"] == "sepa" else "refund"
        result = finance.handle(db, ctx, op, {"attempt_id": paid["id"]})
    else:
        method, status = config.get("method", "card"), config.get("payment", "paid")
        ensure(method in ("card", "paypal") and status in ("paid", "failed", "pending", "unknown"),
               "Testzahlart und Antwort prüfen.")
        ensure(not busy, "Zahlungsstatus zuerst klären.")
        ensure(invoice["balance"] > 0, "Kein offener Betrag auf dem Erstbeleg.")
        result = finance.handle(db, ctx, "start", {
            "invoice_id": iid, "method": method, "request_id": "sim-" + secrets.token_hex(12),
            "amount": data.get("amount", invoice["balance"])})
        if status != "pending" and result["status"]=="pending":
            result = finance.handle(db, ctx, "finish", {
                "attempt_id": result["attempt_id"], "result": status})
    status = result["status"]
    result["reason"] = {"paid": "Zahlung bestätigt", "returned": "Rücklastschrift gebucht",
                        "refunded": "Erstattung gebucht · Erstbeleg prüfen", "failed": "Zahlung gescheitert",
                        "pending": "Zahlung ausstehend", "unknown": "Zahlungsstatus unklar"}[status]
    result["balance"] = one(db, "SELECT amount-paid-credit AS balance FROM fin_invoices WHERE id=?",
                            (iid,))["balance"]
    return result


def _book(db, ctx, c, action, data):
    options = courses(db, ctx)
    ensure(options, "Zuerst in der Verwaltung einen künftigen Kurs anlegen.")
    course_id = finance.number(data.get("course_id", options[0]["id"]))
    course = next((item for item in options if item["id"] == course_id), None)
    ensure(course, "Kurs an diesem Standort nicht verfügbar.")
    mid = c["member_id"]
    if action == "book":
        ensure(mid not in course["bookings"], "Schon für diesen Kurs angemeldet.")
    else:
        ensure(mid in course["bookings"], "Keine Anmeldung zu diesem Kurs.")
    # Der Simulator entscheidet innerhalb derselben Spielzugtransaktion. Die
    # Wiederholungsquittung gehört zum äußeren Spielzug mit seiner request_id.
    from . import operations
    revision = operations._get(db, ctx["site"], "courseVersion", course_id) or 0
    intent = "cancel" if action=="unbook" else "wait" if len(course["bookings"])>=course["capacity"] else "book"
    studio.apply_booking(db, ctx, course_id, mid, revision, intent)
    audit(db, ctx, action, "Lokal verarbeitet")
    if action == "unbook":
        reason, position = "Vom Kurs abgemeldet", None
    else:
        position = len(course["bookings"]) + 1
        reason = "Kursplatz gebucht" if position <= course["capacity"] else "Auf der Warteliste"
    return dict(course_id=course_id, reason=reason, position=position, intent=intent)


def perform(db, ctx, action, params, config):
    """Genau eine Bedienhandlung im Transaktionsrahmen des Simulator-Servers."""
    _guard(db, ctx)
    ensure(db.in_transaction, "Schreibtransaktion erforderlich.")
    ensure(action in ACTIONS and type(params) is dict and type(config) is dict, "Aktion prüfen.")
    c = None if action in ("scan", "new") else _contract(db, ctx, params.get("contract_id"))
    if action in VISITS:
        c, extra = _visit(db, ctx, c, action, params, config)
    elif action == "new":
        c, iid = _new(db, ctx, params)
        extra = dict(reason="Mitglied und Vertrag angelegt", invoice_id=iid)
    elif action in PAYMENTS:
        extra = _payment(db, ctx, c, action, params, config)
    elif action in ("book", "unbook"):
        extra = _book(db, ctx, c, action, params)
    elif action in ("link", "checkin"):
        extra = _partner(db, ctx, c, action)
    else:
        extra = _resolve(db, ctx, c, params)
    return {"action": action, "contract_id": c and c["id"], "member_id": c and c["member_id"],
            "name": c["name"] if c else "Unbekannt", "decision": "ok", "door": "none",
            "event_id": None, "event_site": ctx["site"], "pending": 0, "called": 0,
            "allowed": False, **extra}
