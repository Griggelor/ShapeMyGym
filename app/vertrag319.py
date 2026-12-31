"""Vertragsänderungen und Stammdaten. Vorschau ohne Schreibzugriff, Freigabe in der Studio-Transaktion."""
import hashlib
import hmac
import json
import re
import secrets
from datetime import timedelta

from . import finance, parteien321
from .common import (addmonths, audit, berlin, bound, eligible, ensure, iso,
                     now, one, rows, today)

# Nur die offene Vorschau ist an den Prozess gebunden. Erfolgreiche Aufträge sind
# auch nach einem Neustart im selben Datenbestand eindeutig wiedererkennbar.
_PREVIEW_KEY = secrets.token_bytes(32)
_FIELDS = {"edit": ("name", "email", "birth", "guardian"), "pause": ("from", "to"),
           "cancel": ("end",), "resume": (), "continue": (),
           "parties": ("version", "holder", "payer", "reason")}
_REVIEW_TASK = "Volljährigkeit und Anschlusstarif prüfen"
_CHANGED = "Der Stand hat sich geändert. Bitte die Ansicht aktualisieren und die Vorschau erneut prüfen."


def _encode(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def revision(data):
    return hashlib.sha256(_encode(data)).hexdigest()


def _actor(ctx):
    return ctx["site"], ctx["user"], ctx["role"]


def _get(db, key):
    r = one(db, "SELECT value FROM meta WHERE key=?", ("vertrag.v1." + key,))
    return json.loads(r["value"]) if r else None


def _write(db, key, record):
    db.execute("INSERT INTO meta(key,value) VALUES(?,?)",
               ("vertrag.v1." + key, _encode(record).decode("ascii")))


def purchase_signature(ctx, fields, previous):
    return revision([_actor(ctx), previous and previous["id"], fields])


def purchase_matches(db, cid, signature):
    return _get(db, "abschluss." + str(cid)) == signature


def record_purchase(db, cid, signature):
    _write(db, "abschluss." + str(cid), signature)


def _pause_key(c):
    return f"pausen.{c['site']}.{c['id']}."


def previous_pauses(db, c):
    """Der Vertrag führt die jüngste Pause, ältere bleiben für Beitragsläufe erhalten."""
    prefix = "vertrag.v1." + _pause_key(c)
    return [json.loads(r[0]) for r in db.execute(
        "SELECT value FROM meta WHERE key>=? AND key<? ORDER BY key", (prefix, prefix[:-1] + "/"))]


def preserve_previous_pause(db, c):
    if c["pause_from"] and c["pause_to"] < today():
        _write(db, _pause_key(c) + c["pause_from"], [c["pause_from"], c["pause_to"]])


def identity(name, email, birth):
    # Familien können eine Kontaktadresse teilen. So prüft auch der CSV-Import.
    return (" ".join(name.split()).casefold(), email.strip().casefold(), birth)


def check_identity(db, site, name, email, birth, exclude=0):
    key = identity(name, email, birth)
    candidates = db.execute("SELECT name,email,birth FROM members WHERE site=? AND birth=? AND id<>?",
                            (site, birth, exclude))
    ensure(all(identity(*r) != key for r in candidates),
           "Ein Mitglied mit diesen Angaben ist bereits vorhanden. Bitte die Mitgliederliste prüfen.",
           code="MEMBER_EXISTS", field="email", status=409)


def _birthday_task(db, m, birth):
    """Nur offene Aufgaben mit genau dem bisherigen Fälligkeitsdatum verschieben."""
    def due(value):
        return str(addmonths(iso(value), 216) - timedelta(days=30))

    target = due(birth)
    existing = rows(db, """SELECT id,due FROM tasks WHERE site=? AND member_id=?
                       AND status='Offen' AND title=? ORDER BY id""",
                    (m["site"], m["id"], _REVIEW_TASK))
    planned = [t["id"] for t in existing if t["due"] == target]
    previous = [t["id"] for t in existing if m["birth"] and t["due"] == due(m["birth"])]
    # Bei mehreren oder abweichenden offenen Terminen braucht es eine manuelle Zuordnung.
    ensure(not existing or len(existing) == 1 and (previous or planned),
           "Bitte zuerst die offenen Aufgaben zur Volljährigkeit prüfen. Die Termine sind nicht eindeutig.")
    return {"due": target, "move": previous, "create": not existing}


def _edit_plan(db, m, d):
    from . import studio
    ensure(all(k in d for k in _FIELDS["edit"]), "Bitte die vollständige Akte übermitteln.")
    vals = dict(zip(_FIELDS["edit"], studio.memberdata(d)))
    changes = {k: [m[k], v] for k, v in vals.items() if m[k] != v}
    ensure(changes, "Alle Angaben stimmen bereits mit der Akte überein.")
    check_identity(db, m["site"], vals["name"], vals["email"], vals["birth"], m["id"])
    contracts = rows(db, """SELECT id,kind,start,end FROM contracts WHERE site=? AND member_id=?
                     AND status IN ('active','cancelled') AND (end='' OR end>=?) ORDER BY id""",
                     (m["site"], m["id"], today()))
    birthday = None
    if "birth" in changes or "guardian" in changes:
        for c in contracts:
            start = iso(c["start"])
            birth = iso(vals["birth"]) if vals["birth"] else None
            if c["kind"] == "u18":
                ensure(birth and addmonths(birth, 192) <= start < addmonths(birth, 216),
                       "Das Mitglied muss bei Beginn des U18-Vertrags 16 oder 17 Jahre alt sein. "
                       "Bitte zuerst den Vertrag prüfen.", field="birth")
                ensure(vals["guardian"], "Der U18-Vertrag benötigt eine gesetzliche Vertretung.",
                       field="guardian")
                if "birth" in changes:
                    birthday = _birthday_task(db, m, vals["birth"])
            elif "birth" in changes:
                ensure(birth and addmonths(birth, 216) <= start,
                       "Das Geburtsdatum muss zum Vertragsbeginn passen. Bitte zuerst die laufenden "
                       "und geplanten Verträge prüfen.", field="birth")
    preview = {"changes": changes, "contracts": [c["id"] for c in contracts], "birthday": birthday}
    return preview, vals, contracts


def _save_edit(db, ctx, m, preview, vals):
    db.execute("UPDATE members SET name=?,email=?,birth=?,guardian=? WHERE site=? AND id=?",
               (*vals.values(), m["site"], m["id"]))
    task = preview["birthday"]
    if task:
        if task["create"]:
            db.execute("INSERT INTO tasks(site,title,member_id,due,created) VALUES(?,?,?,?,?)",
                       (m["site"], _REVIEW_TASK, m["id"], task["due"], now()))
        for task_id in task["move"]:
            db.execute("UPDATE tasks SET due=? WHERE id=? AND site=?", (task["due"], task_id, m["site"]))
    audit(db, ctx, "Stammdaten korrigiert", "M-%d · %s" % (m["id"], ", ".join(preview["changes"])))


def _correction(db, c, action):
    day = berlin().date()
    ensure(c["kind"] in finance.SUB and c["status"] in ("active", "cancelled")
           and (not c["end"] or c["end"] >= str(day)),
           "Nur laufende oder geplante Abos lassen sich korrigieren.")
    new = dict(c)
    if action == "resume":
        ensure(c["pause_from"] and c["pause_to"] >= str(day),
               "Es gibt keine laufende oder bevorstehende Pause.")
        if c["pause_from"] >= str(day):
            new.update(pause_from="", pause_to="")
            title = "Pause aufgehoben"
        else:
            new.update(pause_to=str(day - timedelta(days=1)))
            title = "Pause verkürzt"
        text = (f"Pause vom {c['pause_from']} bis {c['pause_to']} ab {day} aufgehoben. "
                "Bisherige Pausentage bleiben erhalten.")
    else:
        ensure(c["status"] == "cancelled" and c["end"], "Für dieses Abo liegt keine Kündigung vor.")
        ensure(not one(db, """SELECT id FROM contracts WHERE site=? AND member_id=? AND id<>?
                   AND kind IN ('monthly','flex','u18') AND status IN ('active','cancelled')
                   AND (end='' OR end>=?)""", (c["site"], c["member_id"], c["id"], c["start"])),
               "Ein anderes Abo überschneidet sich mit der Fortsetzung. Bitte den Anschlussvertrag prüfen.")
        new.update(status="active", end="")
        title = "Kündigung zurückgenommen"
        text = (f"Das bisherige Ende am {c['end']} entfällt. Das Abo läuft mit den bisherigen "
                "Tarifbedingungen weiter. Bestehende Pausen bleiben erhalten.")
    return new, title, text + " Bereits erstellte Belege bleiben zur gesonderten Prüfung erhalten."


def _contract_plan(db, ctx, c, d):
    from . import studio
    if d["action"] in ("resume", "continue"):
        plan = _correction(db, c, d["action"])
    else:
        plan = studio.change_plan(db, ctx, c, d)
    new, title, text = plan
    day = berlin().date()
    until = addmonths(day, 12) - timedelta(days=1)
    invoices = rows(db, """SELECT id,period,version,review,credit FROM fin_invoices
                    WHERE site=? AND contract_id=? ORDER BY id""", (c["site"], c["id"]))
    issued = {i["period"] for i in invoices}
    # Wie im Nebenbuch zählt der jeweilige Beitragsstichtag. Der schon erstellte
    # Erstbeitrag bleibt auch bei einer Pause zum Beginn ein eigener Beleg.
    def periods(contract):
        result = {p for p in finance._periods(contract, until, db) if p >= str(day) and c["price"]}
        return result - issued if ctx["role"] == "admin" else result

    before, after = periods(c), periods(new)
    preview = dict(title=title, text=text, end=new["end"], pauseFrom=new["pause_from"],
                   pauseTo=new["pause_to"], today=str(day), until=str(until),
                   valid=eligible(new, str(day)) and new["visits"] != 0,
                   paid=finance.is_paid(db, c["id"]), added=sorted(after - before),
                   removed=sorted(before - after), price=c["price"])
    if ctx["role"] == "admin":
        preview["review"] = [i["id"] for i in invoices if not i["credit"] and
                             (i["review"] or not eligible(new, i["period"]))]
    participants = one(db, "SELECT holder,payer FROM participants WHERE contract_id=?", (c["id"],))
    return preview, plan, [invoices, participants]


def handle(db, ctx, op, d):
    from . import studio
    ensure(ctx["role"] in studio.STAFF, "Nur für Studioleitung und Service.", code="ACCESS_DENIED", status=403)
    if op == "vertrag.parties" or d.get("action") == "parties":
        parteien321.authorize(db, ctx)
        if op == "vertrag.parties":
            ensure(d.keys() == {"id"}, "Bitte einen Vertrag auswählen.")
            return parteien321.view(db, ctx, bound(db, ctx, "contracts", d["id"]))
    ensure(op in ("vertrag.preview", "vertrag.apply"), "Unbekannte Aktion.", code="OP_UNKNOWN")
    action = d.get("action")
    ensure(type(action) is str and action in _FIELDS, "Bitte eine Änderung auswählen.", field="action")
    commit = op == "vertrag.apply"
    allowed = {"id", "action", "revision", "request_id", *_FIELDS[action]}
    ensure(d.keys() <= (allowed | {"proof", "confirm"} if commit else allowed),
           "Unbekanntes Feld. Bitte die Eingaben prüfen.")
    rid = d.get("request_id")
    ensure(type(rid) is str and re.fullmatch(r"[a-zA-Z0-9_-]{12,96}", rid),
           "Vorgangsnummer fehlt oder ist ungültig. Bitte neu öffnen.")
    record = bound(db, ctx, "members" if action == "edit" else "contracts", d.get("id"))
    key = "auftrag." + revision([ctx["site"], rid])
    signature = revision([_actor(ctx), d])
    receipt = _get(db, key)
    if receipt:
        ensure(commit and signature == receipt["signature"],
               "Diese Vorgangsnummer wurde bereits verwendet. Bitte den gespeicherten Stand prüfen.",
               code="DB_CONFLICT", status=409)
        return dict(id=record["id"], repeat=True, **receipt.get("result", {}))
    if action == "parties":
        preview, planned, dependencies = parteien321.plan(db, ctx, record, d)
    else:
        if action == "edit":
            stamp = revision(record)
        else:
            member = bound(db, ctx, "members", record["member_id"])
            stamp = revision([record, revision(member)])
        ensure(d.get("revision") == stamp, _CHANGED, code="DB_CONFLICT", status=409)
        if action == "edit":
            preview, planned, dependencies = _edit_plan(db, record, d)
        else:
            preview, planned, dependencies = _contract_plan(db, ctx, record, d)
    fields = {k: d[k] for k in allowed if k in d}
    proof = hmac.digest(_PREVIEW_KEY, _encode([_actor(ctx), today(), fields, preview, dependencies]), "sha256").hex()
    if not commit:
        return dict(preview, proof=proof)
    ensure(d.get("confirm") == "yes", "Bitte die angezeigte Änderung bestätigen.", field="confirm")
    supplied = d.get("proof")
    ensure(type(supplied) is str and re.fullmatch("[a-f0-9]{64}", supplied)
           and hmac.compare_digest(supplied, proof), _CHANGED, code="DB_CONFLICT", status=409)
    receipt = {"signature": signature}
    if action == "parties":
        parteien321.save(db, ctx, planned)
        receipt["result"] = {"version": planned["version"]}
    elif action == "edit":
        _save_edit(db, ctx, record, preview, planned)
    else:
        studio.commit_change(db, ctx, *planned, extends=action in ("continue", "resume"))
    _write(db, key, receipt)
    return dict(id=record["id"], repeat=False, **receipt.get("result", {}))
