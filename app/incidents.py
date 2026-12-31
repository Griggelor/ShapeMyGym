"""Klärung gemeldeter Durchgänge im Manager eines geschlossenen Testspiels.

Schnittstelle der Meldestelle: report(). Nur die Leitung oder das jeweils
angeschriebene Testmitglied bedienen handle(). Keine Videos, QR-Codes oder
Identitäten aus der Meldung. Die Finanzen bleiben führend für den Beleg.
"""
import hashlib
import json
import re
from bisect import bisect_left
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone

from . import access, finance, studio, facility
from .common import SITES, TZ, audit, ensure, now, one, today


DAYS = 2
PREFIX = "incidents.v1."
INBOX = ("id", "revision", "status", "at", "reader", "asked", "due", "answer")
FIELDS = {
    "ask": {"event_id", "days"},
    "reply": {"answer", "name"},
    "bill": {"target", "confirm", "amount"},
    "close": set(),
}


def _allowed(db, ctx):
    role = ctx.get("role")
    if (ctx.get("demo") is not True or ctx.get("site") not in SITES or
            role not in ("admin", "member")):
        return False
    return bool(one(db, """SELECT 1 FROM users u WHERE u.login=? AND u.enabled=1 AND u.demo=1
           AND u.role=? AND (u.site=? OR (u.site='*' AND u.role='admin'))
           AND u.member_id IS ? AND (u.role='admin' OR u.member_id IS NOT NULL)
           AND EXISTS (SELECT 1 FROM meta WHERE key='mode' AND value='demo')
           AND EXISTS (SELECT 1 FROM meta WHERE key='sim.slot' AND value!='')""",
                    (ctx.get("user"), role, ctx["site"], ctx.get("member_id"))))


@contextmanager
def _write(db, ctx, member_ok=False):
    # Untertransaktion im Manager, insbesondere bei Abbruch nach der Gastanlage.
    ensure(_allowed(db, ctx) and (member_ok or ctx["role"] == "admin"),
           "Für diesen Testvorgang fehlen Rechte.", code="ACCESS_DENIED", status=403)
    db.execute("SAVEPOINT incident_change")
    try:
        yield
    except BaseException:
        db.execute("ROLLBACK TO incident_change")
        raise
    finally:
        db.execute("RELEASE incident_change")


def _prefix(ctx):
    return PREFIX + ctx["site"] + "."


def _get(db, key):
    r = one(db, "SELECT value FROM meta WHERE key=?", (key,))
    return json.loads(r["value"]) if r else None


def _put(db, key, value):
    db.execute("INSERT OR REPLACE INTO meta(key,value) VALUES(?,?)",
               (key, json.dumps(value, ensure_ascii=False, separators=(",", ":"))))


def _digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _reference(value):
    ensure(isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9_-]{12,64}", value),
           "Bitte eine gültige Vorgangsreferenz angeben.")
    return value


def _number(value, low=1, high=2**53-1):
    ensure(type(value) is int and low <= value <= high, "Ungültige Zahl im Testvorgang.")
    return value


def _utc(value):
    ensure(isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value),
           "Die Meldung benötigt einen UTC-Zeitstempel in Sekunden.")
    try:
        at = datetime.fromisoformat(value[:-1])
    except ValueError:
        ensure(False, "Datum oder Uhrzeit der Meldung prüfen.")
    ensure(1 < at.year < 9999, "Zeitstempel der Meldung prüfen.")
    return at


def _cases(db, ctx):
    cases = []
    for row in db.execute("SELECT value FROM meta WHERE key GLOB ?", (_prefix(ctx) + "case.*",)):
        c = json.loads(row["value"])
        # Die Anzeige darf auch ohne laufenden Hintergrunddienst altern.
        if c["status"] == "asked" and today() >= c["due"]:
            c["status"] = "expired"
            deadline = datetime.fromisoformat(c["due"]).replace(tzinfo=TZ).astimezone(timezone.utc)
            c["history"].append(dict(action="expired", at=deadline.strftime("%Y-%m-%dT%H:%M:%SZ")))
        cases.append(c)
    return sorted(cases, key=lambda x: x["id"], reverse=True)


def _save(db, ctx, c, action):
    c["history"].append({"action": action, "at": now()})
    c["revision"] += 1
    _put(db, _prefix(ctx) + "case." + str(c["id"]), c)
    audit(db, ctx, "incidents." + action,
          f"Fall {c['id']} · Stand {c['revision']}" + (f" · Beleg {c['invoice_id']}" if c["invoice_id"] else ""))
    return dict(id=c["id"], revision=c["revision"], status=c["status"],
                duplicate=False, invoice_id=c["invoice_id"])


def _rates(db, ctx):
    site = ctx["site"]
    revision = studio.day_revision(db, site)
    rows = [dict(r) for r in db.execute("""SELECT id,price,fee,open_from,open_to,enabled
                     FROM tariffs WHERE site=? AND kind='day'""",(site,))]
    # Ein Altbestand mit mehreren Tarifen hat keinen belegten Wechselzeitpunkt.
    if not revision["number"] and len(rows) != 1:
        return revision, []
    return revision, [r for r in rows if r.pop("enabled")]


def _tariff(rates, at):
    revision, rows = rates
    if at <= revision["changed"]:
        return None
    clock = _utc(at).replace(tzinfo=timezone.utc).astimezone(TZ).strftime("%H:%M")
    applicable = [t for t in rows if t["open_from"] <= clock < t["open_to"]]
    if len(applicable) != 1:
        return None
    return dict(applicable[0],revision=revision["number"])


def _amount(tariff):
    return tariff["price"] + tariff["fee"] if tariff else 0


def report(db, ctx, p):
    """Interner Eingang eines rein technischen Hinweises. Keine öffentliche Aktion."""
    with _write(db, ctx):
        ensure(type(p) is dict and set(p) <= {"reference", "source", "at", "reader", "window",
                                             "direction", "confidence", "count", "kind"},
               "Meldung enthält unbekannte Angaben.")
        key = _prefix(ctx) + "report." + _reference(p.get("reference"))
        existing = _get(db, key)
        if existing:
            ensure(existing["digest"] == _digest(p), "Meldereferenz ist bereits vergeben.")
            return dict(existing["result"], duplicate=True)
        _utc(p.get("at"))
        ensure(p.get("reader") in access.READERS and p.get("source") in ("video", "sensor", "witness", "manual")
               and p.get("direction", "entry") in ("entry", "unknown")
               and p.get("kind", "intruder") in ("intruder", "tailgate", "side_entry", "refused"),
               "Quelle, Leser, Richtung und Art der Meldung prüfen.")
        confidence = p.get("confidence")
        if confidence is not None:
            _number(confidence, 0, 100)
        # Standortübergreifend eindeutige Fallnummer verhindert Verwechslung nach Standortwechsel.
        cid = (_get(db, PREFIX + "sequence") or 0) + 1
        tariff = _tariff(_rates(db, ctx), p["at"])
        c = dict(id=cid, revision=0, status="open", source=p["source"], at=p["at"],
                 reader=p["reader"], window=_number(p.get("window"), 1, 300),
                 direction=p.get("direction", "entry"), kind=p.get("kind", "intruder"),
                 confidence=confidence, count=_number(p.get("count", 1), 1, 100),
                 event_id=None, event_at="", host_id=None, host_name="", asked="", due="", answer="",
                 guest_name="", tariff=tariff, amount=_amount(tariff), invoice_id=None, target="", history=[])
        _put(db, PREFIX + "sequence", cid)
        result = _save(db, ctx, c, "report")
        _put(db, key, dict(digest=_digest(p), result=result))
        return result


def _events(db, ctx, cases):
    """Pro Ansicht einen begrenzten, sortierten Leserdatenbestand laden."""
    events = {reader: [] for reader in access.READERS}
    times = [_utc(c["at"]) for c in cases
             if c["direction"] == "entry" and c["status"] not in ("closed", "billed")]
    if not times:
        return events
    # created folgt der Spieluhr. instant gehört zur kurzen Echtzeit-Doppelscansperre.
    # Der synthetische Startdatensatz ist kein tatsächlich ausgeführter Testdurchgang.
    delta = timedelta(seconds=300)
    matches = db.execute("""SELECT e.reader, e.created, e.id, e.member_id, m.name
              FROM access_events e JOIN members m ON m.site=e.site AND m.id=e.member_id
              WHERE e.site=? AND e.created BETWEEN ? AND ?
                AND e.decision='granted' AND e.door='opened' AND e.pending=0
                AND e.resolution!='failed' AND e.reason!='Testvertrag aktiv'
              ORDER BY e.created,e.id""",
              (ctx["site"], (min(times)-delta).isoformat()+"Z", (max(times)+delta).isoformat()+"Z"))
    for reader, at, event_id, member_id, name in matches:
        if reader in events:
            events[reader].append((at, event_id, member_id, name))
    return events


def _candidates(c, events, used):
    if c["direction"] != "entry" or c["status"] in ("closed", "billed"):
        return []
    at = _utc(c["at"])
    delta = timedelta(seconds=c["window"])
    matches = events[c["reader"]]
    start = bisect_left(matches, ((at-delta).isoformat()+"Z",))
    stop = bisect_left(matches, ((at+delta+timedelta(seconds=1)).isoformat()+"Z",))
    candidates = []
    for timestamp, event_id, member_id, name in matches[start:stop]:
        if event_id in used and event_id != c["event_id"]:
            continue
        if c["event_id"] == event_id and c["event_at"] != timestamp:
            continue
        candidates.append(dict(event_id=event_id, member_id=member_id, name=name, at=timestamp,
                               seconds=int((_utc(timestamp)-at).total_seconds())))
    return sorted(candidates, key=lambda m: (abs(m["seconds"]), m["event_id"]))


def _reserved(cases):
    # Ein Bestreiten bleibt auch bei einer zweiten Meldung derselben Öffnung wirksam.
    return {c["event_id"] for c in cases
            if c["event_id"] and (c["status"] != "closed" or c["answer"] == "denied")}


def view(db, ctx):
    if not _allowed(db, ctx):
        return {}
    cases = _cases(db, ctx)
    if ctx["role"] == "member":
        return {"cases": [{k: c[k] for k in INBOX} for c in cases
                          if c["host_id"] == ctx["member_id"] and c["status"] in ("asked", "expired")]}
    used = _reserved(cases)
    events = _events(db, ctx, cases)
    rates = _rates(db, ctx)
    for c in cases:
        tariff = c.pop("tariff")
        if not c["invoice_id"] and tariff != _tariff(rates,c["at"]):
            c["amount"] = 0
            tariff = None
        c["rate"] = ({k:tariff[k] for k in ("price","fee","open_from","open_to")}
                     if tariff and "open_from" in tariff else None)
        c["candidates"] = _candidates(c, events, used)
        c["hint"] = ""
        if c["direction"] != "entry":
            c["hint"] = "Die Durchgangsrichtung ist unklar. Eine Abrechnung ist gesperrt."
        elif c["status"] == "open" and not c["candidates"]:
            c["hint"] = "Kein freier, bestätigter Zutritt an diesem Leser im Zeitfenster."
        c.update(dispute=False, open_amount=None, stage=0, paid=False, credited=False)
        if c["invoice_id"]:
            i = one(db, "SELECT * FROM fin_invoices WHERE site=? AND id=?", (ctx["site"], c["invoice_id"]))
            ensure(i, "Zugeordneten Beleg prüfen.")
            c.update(dispute=bool(i["dispute"]), open_amount=max(0, i["amount"]-i["paid"]-i["credit"]),
                     stage=i["stage"], paid=i["paid"] >= i["amount"] and not i["credit"],
                     credited=bool(i["credit"]))
    return {"cases": cases, "days": facility.get(db, ctx["site"])["profile"]["days"], "amount": _amount(_tariff(rates, now()))}


def _confirm_event(db, ctx, cases, c, event_id):
    candidates = _candidates(c, _events(db, ctx, [c]), _reserved(cases))
    selected = next((m for m in candidates if m["event_id"] == event_id), None)
    ensure(selected and (c["host_id"] is None or c["host_id"] == selected["member_id"]),
           "Kein passender freier Zutritt. Die Zuordnung bitte erneut prüfen.")
    return selected


def _charge(db, ctx, c):
    """Verbrauchte Tageskarte als Belegträger ohne neues Guthaben oder Mandat."""
    site, cid, tariff = ctx["site"], c["id"], c["tariff"]
    ensure(tariff and tariff == _tariff(_rates(db, ctx), c["at"]) and c["amount"] == _amount(tariff) > 0,
           "Tageskartentarif fehlt oder hat sich geändert. Keine Abrechnung.")
    if c["target"] == "guest":
        name = c["guest_name"]
        email = f"testgast-{cid}@example.invalid"
        ensure(not one(db, "SELECT 1 FROM members WHERE site=? AND email=?", (site, email)),
               "Testgast ist bereits vorhanden. Zuordnung prüfen.")
        member_id = studio.create_member(db, site, dict(name=name, email=email))
    else:
        member_id, name = c["host_id"], c["host_name"]
    contract_id = db.execute("""INSERT INTO contracts(site,member_id,tariff_id,tariff_name,kind,price,fee,
                 start,end,status,visits,open_from,open_to,created,original_price,terms)
           VALUES(?,?,?,?,'day',?,?,?,?,'consumed',0,'00:00','00:00',?,?,?)""",
           (site, member_id, tariff["id"], f"Tageskarte · Nachberechnung #{cid}", tariff["price"],
            tariff["fee"], today(), today(), now(), tariff["price"],
            "Nachträglich abgerechneter Besuch im Teststudio. Kein Zutrittsrecht.")).lastrowid
    db.execute("INSERT INTO participants(contract_id,holder,payer) VALUES(?,?,?)",
               (contract_id, name, name))
    contract = one(db, "SELECT * FROM contracts WHERE site=? AND id=?", (site, contract_id))
    return finance.issue_initial(db, ctx, contract)


def _change(db, ctx, cases, c, op, d):
    status = c["status"]
    ensure(status not in ("billed", "closed"), "Dieser Vorgang ist abgeschlossen.")
    if op == "ask":
        ensure(status == "open", "Eine Anfrage ist nur bei einem offenen Hinweis möglich.")
        m = _confirm_event(db, ctx, cases, c, _number(d.get("event_id")))
        days = _number(d.get("days", facility.get(db, ctx["site"])["profile"]["days"]), 1, 30)
        due = date.fromisoformat(today()) + timedelta(days=days)
        c.update(status="asked", host_id=m["member_id"], host_name=m["name"], event_id=m["event_id"],
                 event_at=m["at"], asked=now(), due=due.isoformat())
    elif op == "reply":
        answer = d.get("answer")
        ensure(status in ("asked", "expired") and answer in ("named", "refused", "denied"),
               "Eine offene Anfrage und eine gültige Antwort wählen.")
        if answer == "named":
            name = d.get("name")
            ensure(isinstance(name, str) and 2 <= len(name) <= 80 and name[0].isalpha() and name[-1].isalpha()
                   and all(x.isalpha() or x in " -'’" for x in name),
                   "Bitte einen fiktiven Namen mit 2 bis 80 Buchstaben eingeben.", field="name")
            c["guest_name"] = name
        else:
            ensure("name" not in d, "Bitte keinen Namen angeben.")
        c.update(status=answer, answer=answer)
        op = answer
    elif op == "bill":
        expected = {"named": "guest", "refused": "host", "expired": "host"}.get(status)
        ensure(expected and d.get("target") == expected and d.get("confirm") == "yes"
               and _number(d.get("amount")) == c["amount"],
               "Empfänger, Betrag und ausdrückliche Freigabe prüfen.")
        _confirm_event(db, ctx, cases, c, c["event_id"])
        c["target"] = expected
        c["invoice_id"] = _charge(db, ctx, c)
        c["status"] = "billed"
    else:
        c["status"] = "closed"
    return _save(db, ctx, c, op)


def handle(db, ctx, op, d):
    """Öffentliche, versionsgebundene Aktion innerhalb der Manager-Transaktion."""
    with _write(db, ctx, member_ok=op == "reply"):
        ensure(isinstance(op, str) and op in FIELDS and type(d) is dict and
               set(d) <= FIELDS[op] | {"id", "request_id", "revision"}, "Unbekannte Fallaktion oder Felder.")
        key = _prefix(ctx) + "request." + _reference(d.get("request_id"))
        digest = _digest([ctx["user"], ctx["role"], ctx.get("member_id"), op, d])
        existing = _get(db, key)
        if existing:
            ensure(existing["digest"] == digest, "Vorgangsreferenz ist bereits belegt.")
            return dict(existing["result"], duplicate=True)
        cid = _number(d.get("id"))
        cases = _cases(db, ctx)
        c = next((x for x in cases if x["id"] == cid), None)
        ensure(c and (ctx["role"] == "admin" or c["host_id"] == ctx["member_id"]),
               "Fall nicht verfügbar.")
        ensure(_number(d.get("revision")) == c["revision"], "Fall wurde geändert. Bitte neu laden.")
        result = _change(db, ctx, cases, c, op, d)
        _put(db, key, dict(digest=digest, result=result))
        return result
