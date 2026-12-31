"""Studio-Assistenz, Freigaben und gemeinsame Werkzeuge für UI und MCP.

Alle Ergebnisse stammen von den Fachmodulen. Das optionale Modell routet eine
Frage auf genau ein Lesewerkzeug. Es bekommt weder einen Datenbankzugang
noch die Antwort des Werkzeugs. Preise, Fristen und Belege bleiben deterministisch.
"""
from __future__ import annotations

import hashlib
import http.client
import json
import re
import secrets
import time

from app.common import AppError, audit, berlin, ensure, now, one, rows, strict_json, today
from app.diagnostics import event

ROLES = ("admin", "service", "finance")
NAMES = {
    "studio_status": "Standortbericht",
    "zutritt_erklaeren": "Einlass prüfen",
    "partner_abgleich": "Partnergutschriften",
    "offene_beitraege": "Offene Beiträge",
}
SOURCE = {
    "studio_status": "Verträge und Leserprotokoll",
    "zutritt_erklaeren": "Gespeicherte Einlassentscheidung",
    "partner_abgleich": "Partnerberichte · offene Abweichungen",
    "offene_beitraege": "Beitragskonto · offene Posten",
}
TASK = {
    "zutritt_erklaeren": "Ablehnung im Service prüfen",
    "partner_abgleich": "Gutschrift mit Partnerbericht abgleichen",
    "offene_beitraege": "Offenen Beitrag prüfen",
}
SUGGEST = "aufgabe_vorschlagen"
BASE = {
    "admin": tuple(NAMES),
    "service": ("studio_status", "zutritt_erklaeren"),
    "finance": ("studio_status", "partner_abgleich", "offene_beitraege"),
}
CONFIG = {
    "enabled": True, "model": "", "port": 1234, "timeout": 12,
    "daily": 100, "monthly": 2000, "max_cost": 500, "unit_cost": 0,
    "hour": 18, "daily_report": True,
    "modes": {role: {n: ("suggest" if n in TASK and role == "admin" else "read")
                     for n in names} for role, names in BASE.items()},
}


def _json(obj):
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False, sort_keys=True)


def _digest(data):
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def init(db):
    for sql in [
        """CREATE TABLE IF NOT EXISTS ai_config (
            site TEXT PRIMARY KEY, rev INTEGER NOT NULL, settings TEXT NOT NULL)""",
        """CREATE TABLE IF NOT EXISTS ai_keys (
            id INTEGER PRIMARY KEY, site TEXT, login TEXT, role TEXT, user_rev INTEGER,
            rev INTEGER, digest TEXT UNIQUE, created TEXT, expires INTEGER, active INTEGER)""",
        """CREATE TABLE IF NOT EXISTS ai_log (
            id INTEGER PRIMARY KEY, site TEXT, login TEXT, role TEXT, action TEXT, source TEXT,
            result TEXT, created TEXT, day TEXT, model TEXT, units INTEGER, cents INTEGER)""",
        "CREATE INDEX IF NOT EXISTS ai_quota ON ai_log(site,day)",
        """CREATE TABLE IF NOT EXISTS ai_cases (
            id INTEGER PRIMARY KEY, site TEXT, login TEXT, role TEXT, rev INTEGER, user_rev INTEGER,
            tool TEXT, ref INTEGER, stamp TEXT, summary TEXT, created TEXT, expires INTEGER,
            status TEXT, reviewer TEXT, reviewed TEXT, task_id INTEGER, source_key INTEGER)""",
        "CREATE INDEX IF NOT EXISTS ai_cases_site ON ai_cases(site,tool,ref,status)",
        """CREATE TABLE IF NOT EXISTS ai_reports (
            site TEXT, day TEXT, created TEXT, body TEXT, PRIMARY KEY(site,day))""",
    ]:
        db.execute(sql)


def seed(db, site):
    db.execute("INSERT OR IGNORE INTO ai_config VALUES (?,1,?)", (site, _json(CONFIG)))


def _config(db, site):
    rec = one(db, "SELECT rev,settings FROM ai_config WHERE site=?", (site,))
    if rec:
        return rec["rev"], json.loads(rec["settings"])
    return 1, json.loads(_json(CONFIG))


def _identity(db, ctx):
    obj = one(db, """SELECT role, version FROM users
                     WHERE login=? AND enabled=1 AND role=? AND (site=? OR (role='admin' AND site='*'))""",
              (ctx["user"], ctx["role"], ctx["site"]))
    ensure(ctx["role"] in ROLES and obj, "Keine gültige Berechtigung.")
    return obj["version"]


def _rights(cfg, role):
    if not cfg["enabled"]:
        return {}
    modes = cfg["modes"].get(role, {})
    return {n: modes[n] for n in BASE.get(role, ()) if modes.get(n) in ("read", "suggest")}


def _number(val, lower=1, upper=999999999, label="Nummer", field=None):
    ensure(type(val) in (str, int) and re.fullmatch(r"[0-9]{1,10}", str(val))
           and lower <= int(val) <= upper, f"{label} bitte als ganze Zahl von {lower} bis {upper} eingeben.", code="FORMAT", field=field)
    return int(val)


def _settings(d):
    m = d.get("modes")
    ensure(isinstance(m, dict), "Rechte fehlen.")
    ensure(isinstance(d.get("model", ""), str),
           "Die Modell-ID muss ein Text sein. Für den Offlinebetrieb das Feld leer lassen.",
           code="FORMAT", field="model")
    cfg = {"enabled": d.get("enabled") is True, "daily_report": d.get("daily_report") is True,
           "modes": {}, "model": d.get("model", "").strip()}
    ensure(re.fullmatch(r"[a-zA-Z0-9._:/@+\-]{0,100}", cfg["model"]),
           "Modell-ID mit höchstens 100 Zeichen eingeben. Erlaubt sind A–Z, a–z, 0–9 und . _ : / @ + -.",
           code="FORMAT", field="model")
    labels = {"daily": "Tageslimit", "monthly": "Monatslimit", "timeout": "Zeitlimit in Sekunden",
              "port": "Port des lokalen Modells", "hour": "Stunde des Tagesberichts",
              "unit_cost": "Kosten pro Anfrage in Cent", "max_cost": "Monatsbudget in Cent"}
    for key, lo, hi in [
        ("daily", 1, 100000), ("monthly", 1, 3000000), ("timeout", 1, 45),
        ("port", 1024, 65535), ("hour", 0, 23), ("unit_cost", 0, 100000), ("max_cost", 0, 10000000),
    ]:
        cfg[key] = _number(d.get(key), lo, hi, labels[key], key)
    for role, names in BASE.items():
        ensure(isinstance(m.get(role), dict), "Rollenprofil fehlt.")
        cfg["modes"][role] = {}
        for n in names:
            mode = m[role].get(n)
            ensure(mode in ("off", "read") or (mode == "suggest" and n in TASK), "Unzulässiges Werkzeugrecht.")
            cfg["modes"][role][n] = mode
    return cfg


def _log(db, ctx, action, result, source="Portal", units=0, cents=0, model=""):
    db.execute("""INSERT INTO ai_log(site,login,role,action,source,result,created,day,model,units,cents)
                  VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
               (ctx["site"], ctx["user"], ctx["role"], action, source, result, now(), today(), model, units, cents))


def _usage(db, site):
    d = today()
    return one(db, """SELECT coalesce(sum(CASE WHEN day=? THEN units END),0) AS daily,
                      coalesce(sum(units),0) AS monthly, coalesce(sum(cents),0) AS cost
                      FROM ai_log WHERE site=? AND day LIKE ?""", (d, site, d[:7] + "%"))


def _budget(db, site, cfg, units=1, cost=0):
    used = _usage(db, site)
    ensure(used["daily"] + units <= cfg["daily"] and used["monthly"] + units <= cfg["monthly"],
           "Aufruflimit erreicht. Die reguläre Studioverwaltung bleibt verfügbar.")
    ensure(used["cost"] + cost <= cfg["max_cost"], "Kalkulatorisches Monatsbudget erreicht.")


def _status(db, ctx):
    from app import access
    site = ctx["site"]
    d = today()
    summary = access.view(db, ctx).get("summary", {})
    stats = one(db, """SELECT count(*) AS gesamt,coalesce(sum(CASE WHEN start=? THEN 1 ELSE 0 END),0) AS neu
                       FROM contracts WHERE site=? AND status!='revoked' AND visits!=0 AND start<=? AND (end='' OR end>=?)
                       AND NOT (pause_from!='' AND pause_from<=? AND pause_to>=?)""", (d, site, d, d, d, d))
    return {"tag": d, "aktiv": stats["gesamt"], "beginn_heute": stats["neu"],
            "scans": int(summary.get("scans", 0)), "abgelehnt": int(summary.get("denied", 0))}


def _money(cents):
    return f"{cents // 100},{cents % 100:02d} €"


def _report(facts):
    return (f"{facts['aktiv']} aktive Verträge, davon {facts['beginn_heute']} mit heutigem Beginn. "
            f"{facts['scans']} Scans, davon {facts['abgelehnt']} abgelehnt.")


def _facts(db, ctx, tool, ref=None, member=None):
    """Übernimmt nur explizite Spalten. Keine Personen-, Zahlungs- oder QR-Rohdaten."""
    from app import access, finance
    if tool == "studio_status":
        data = _status(db, ctx)
        return data, _report(data)
    if tool == "zutritt_erklaeren":
        records = [r for r in access.view(db, ctx).get("events", [])
                   if r["decision"] != "granted" and (member is None or r.get("member_id") == member)]
    elif tool == "partner_abgleich":
        records = [r for r in access.view(db, ctx).get("reports", []) if r["status"] == "open"]
    elif tool == "offene_beitraege":
        records = [r for r in finance.view(db, ctx).get("invoices", [])
                   if r["open"] > 0 and (member is None or r["member_id"] == member)]
        records.sort(key=lambda r: (r["due"], r["id"]))
    else:
        raise AppError("Keine zulässige Auswertung.")
    records = [r for r in records if r.get("site", ctx["site"]) == ctx["site"]]
    record = next((r for r in records if ref is None or r["id"] == ref), None)
    if not record:
        return {}, "Kein passender offener Vorgang in der aktuellen Ansicht."
    r = record
    if tool == "zutritt_erklaeren":
        facts = {"ereignis": r["id"], "zeit": r["created"], "ausgang": r["decision"], "grund": r["reason"]}
        text = f"Scan #{r['id']} · {r['reason']}. Es wurde keine neue Zutrittsabfrage ausgelöst."
    elif tool == "partner_abgleich":
        facts = {"bericht": r["id"], "erwartet": r["expected"], "gutgeschrieben": r["credited"],
                 "abweichung": r["difference"], "berichte_offen": len(records)}
        text = (f"Bericht #{r['id']} enthält {r['expected']} erwartete und {r['credited']} gutgeschriebene "
                f"Einheiten. Differenz {r['difference']}. Offene Berichte insgesamt {len(records)}.")
    else:
        facts = {"rechnung": r["id"], "forderung_cent": r["amount"], "offen_cent": r["open"],
                 "strittig": bool(r["dispute"]), "pruefung": bool(r["pending"] or r["review"]), "stand": r["version"], "faellig": r["due"]}
        text = (f"Posten #{r['id']} vom Beitragskonto. Von {_money(r['amount'])} sind {_money(r['open'])} offen. "
                + ("Widerspruch hinterlegt. Kein Mahnlauf." if r["dispute"] else f"Fälligkeit {r['due']}."))
    return facts, text


def _read(db, ctx, tool, ref=None, member=None):
    facts, answer = _facts(db, ctx, tool, ref, member)
    rid = next((facts[k] for k in ("ereignis", "bericht", "rechnung") if k in facts), None)
    stamp = _digest(_json([ctx["site"], tool, facts]))
    return dict(tool=tool, site=ctx["site"], source=SOURCE[tool], time=now(), answer=answer,
                facts=facts, ref=rid, stamp=stamp)


def _snapshot(db, ctx, tool, ref, stamp):
    value = _read(db, ctx, tool, ref)
    ensure(value["ref"] == ref and value["stamp"] == stamp, "Vorgang verändert. Bitte erneut prüfen.")
    return value


def _proposal(db, ctx, data, rev, version, rights, source_key=None):
    tool = data.get("tool")
    ensure(tool in TASK and rights.get(tool) == "suggest", "Kein Vorschlagsrecht für diesen Fall.")
    ref = _number(data.get("ref"))
    value = _snapshot(db, ctx, tool, ref, data.get("stamp"))
    stamp = value["stamp"]
    existing = one(db, """SELECT id,status FROM ai_cases WHERE site=? AND tool=? AND ref=? AND stamp=?
                           AND (status IN ('accepted','done') OR
                                (login=? AND rev=? AND status IN ('pending','rejected') AND expires>? AND source_key IS ?))
                           ORDER BY id DESC LIMIT 1""", (ctx["site"], tool, ref, stamp, ctx["user"], rev, int(time.time()), source_key))
    if existing:
        return existing
    summary = value["answer"]
    if (tool == "offene_beitraege" and not value["facts"]["strittig"]
            and not value["facts"]["pruefung"] and value["facts"]["faellig"] <= today()):
        summary += (" Textentwurf für die Prüfung · Bitte prüfen Sie den offenen Beitrag über "
                    f"{_money(value['facts']['offen_cent'])}. Bei Rückfragen hilft unser Studioteam.")
    ident = db.execute("""INSERT INTO ai_cases(site,login,role,rev,user_rev,tool,ref,stamp,summary,created,expires,status,source_key)
                         VALUES(?,?,?,?,?,?,?,?,?,?,?,'pending',?)""",
                       (ctx["site"], ctx["user"], ctx["role"], rev, version, tool, ref, stamp,
                        summary, now(), int(time.time()) + 900, source_key)).lastrowid
    audit(db, ctx, "KI-Vorschlag", f"#{ident} / {tool}")
    return {"id": ident, "status": "pending"}


def _review(db, ctx, d, rev, cfg):
    f = one(db, "SELECT * FROM ai_cases WHERE id=? AND site=?", (_number(d.get("id")), ctx["site"]))
    ensure(f and ctx["role"] == "admin", "Entscheidung nur durch die Studioleitung.")
    status = d.get("status")
    ensure((f["status"] == "pending" and status in ("accepted", "rejected"))
           or (f["status"] == "accepted" and status == "done"), "Bereits entschieden.")
    if status == "accepted":
        ensure(_rights(cfg, ctx["role"]).get(f["tool"]) == "suggest", "Freigabe deaktiviert.")
        ensure(f["expires"] > time.time() and f["rev"] == rev, "Vorschlag abgelaufen.")
        initiator = {**ctx, "user": f["login"], "role": f["role"]}
        ensure(_identity(db, initiator) == f["user_rev"]
               and _rights(cfg, f["role"]).get(f["tool"]) == "suggest", "Zugriff widerrufen.")
        if f["source_key"] is not None:
            ensure(one(db, """SELECT 1 FROM ai_keys WHERE id=? AND site=? AND login=?
                               AND active=1 AND expires>?""",
                       (f["source_key"], ctx["site"], f["login"], int(time.time()))),
                   "Ursprünglicher MCP-Zugang widerrufen oder abgelaufen.")
        _snapshot(db, initiator, f["tool"], f["ref"], f["stamp"])
        db.execute("""UPDATE ai_cases SET status='expired' WHERE site=? AND tool=? AND ref=?
                   AND id!=? AND status='pending'""", (ctx["site"], f["tool"], f["ref"], f["id"]))
        task = db.execute("INSERT INTO tasks(site,title,due,created) VALUES(?,?,?,?)",
                          (ctx["site"], f"KI-Prüfung #{f['id']} · siehe Freigaben", today(), now()))
        db.execute("UPDATE ai_cases SET task_id=? WHERE id=?", (task.lastrowid, f["id"]))
    elif status == "done":
        db.execute("UPDATE tasks SET status='Erledigt' WHERE id=? AND site=?", (f["task_id"], ctx["site"]))
    db.execute("UPDATE ai_cases SET status=?,reviewer=?,reviewed=? WHERE id=?",
               (status, ctx["user"], now(), f["id"]))
    audit(db, ctx, "KI-Entscheidung", f"#{f['id']} / {status}")
    _log(db, ctx, f"{f['tool']} #{f['id']}", status)
    return {"status": status}


def tick(db, ctx):
    """Interner Bericht beim ersten administrativen Abruf nach dem gewünschten Zeitpunkt."""
    if ctx["role"] != "admin":
        return
    site, day = ctx["site"], today()
    db.execute("""UPDATE ai_cases SET status='done' WHERE site=? AND status='accepted'
               AND task_id IN (SELECT id FROM tasks WHERE site=? AND status='Erledigt')""", (site, site))
    db.execute("UPDATE ai_cases SET status='expired' WHERE site=? AND status='pending' AND expires<=?",
               (site, int(time.time())))
    _, cfg = _config(db, site)
    if not cfg["daily_report"] or not cfg["enabled"] or "studio_status" not in _rights(cfg, "admin"):
        return
    if berlin().hour < cfg["hour"] or one(db, "SELECT 1 FROM ai_reports WHERE site=? AND day=?", (site, day)):
        return
    body = _report(_status(db, ctx))
    pending = one(db, """SELECT count(*) n FROM ai_cases WHERE site=? AND
                      ((status='pending' AND expires>?) OR status='accepted')""", (site, int(time.time())))["n"]
    db.execute("INSERT OR IGNORE INTO ai_reports VALUES(?,?,?,?)",
               (site, day, now(), body + f" Noch zu prüfende oder offene interne Aufgaben {pending}."))
    _log(db, ctx, "Tagesbericht", "Entwurf", "Regel")


def view(db, ctx):
    if ctx["role"] not in ROLES:
        return {}
    _identity(db, ctx)
    rev, cfg = _config(db, ctx["site"])
    rights = _rights(cfg, ctx["role"])
    admin = ctx["role"] == "admin"
    result = {"rev": rev, "enabled": cfg["enabled"], "tools": rights, "labels": NAMES, "tasks": TASK,
              "model": cfg["model"], "cases": [], "reports": [], "keys": [], "log": []}
    if admin:
        result.update(settings=cfg, usage=_usage(db, ctx["site"]), base=BASE)
        result["users"] = rows(db, """SELECT login,role FROM users WHERE enabled=1 AND role IN ('service','finance','admin')
                           AND (site=? OR (role='admin' AND site='*')) ORDER BY login""", (ctx["site"],))
        result["keys"] = rows(db, """SELECT id,login,role,created,expires FROM ai_keys WHERE site=?
                                  AND active=1 AND expires>? ORDER BY id DESC""", (ctx["site"], int(time.time())))
        result["log"] = rows(db, "SELECT * FROM ai_log WHERE site=? ORDER BY id DESC LIMIT 40", (ctx["site"],))
        if "studio_status" in rights:
            result["reports"] = rows(db, "SELECT * FROM ai_reports WHERE site=? ORDER BY day DESC LIMIT 14", (ctx["site"],))
    if rights:
        cases = rows(db, """SELECT * FROM ai_cases WHERE site=? AND (?=1 OR login=?)
                         ORDER BY CASE status WHEN 'accepted' THEN 0 WHEN 'pending' THEN 1 ELSE 2 END,id DESC
                         LIMIT 100""", (ctx["site"], int(admin), ctx["user"]))
        for f in cases:
            if f["tool"] not in rights:
                continue
            if f["status"] == "pending" and (f["expires"] <= time.time() or f["rev"] != rev):
                f["status"] = "expired"
            f.pop("stamp")
            result["cases"].append(f)
    return result


# Nur feste Fehlercodes verlassen den Adapter. Modelltext, Frage, Modell-ID und
# HTTP-Diagnosetexte sind weder für den Support noch als Antwort freigegeben.
_MODEL_FAILURES = {
    "MODEL_REFUSED": ("connect", "Der lokale Modelldienst nimmt keine Verbindung an. Dienst starten und Port prüfen."),
    "MODEL_TIMEOUT": ("request", "Das Zeitlimit ist abgelaufen. Modell laden oder Zeitlimit in der KI-Verwaltung erhöhen."),
    "MODEL_NETWORK": ("request", "Die Verbindung zum lokalen Modell wurde unterbrochen. Dienst und Port prüfen."),
    "MODEL_HTTP": ("response", "Der Modelldienst hat die Anfrage abgelehnt. Modell-ID und Chat-Endpunkt prüfen."),
    "MODEL_SIZE": ("response", "Die Modellantwort ist größer als 64 KiB. Antwortlänge am Modelldienst begrenzen."),
    "MODEL_JSON": ("decode", "Die Modellantwort ist kein gültiges UTF-8-JSON. Chat-Endpunkt und Ausgabeformat prüfen."),
    "MODEL_SCHEMA": ("validate", "Das Modell liefert kein passendes Chat-Format. Einen Dienst mit Funktionsaufrufen verwenden."),
    "MODEL_SELECTION": ("select", "Das Modell muss genau eine Auswertung auswählen. Bitte nur nach einem Thema fragen."),
    "MODEL_ARGUMENTS": ("select", "Das Modell hat unerlaubte Parameter übermittelt. Ein Werkzeug ohne Parameter verwenden."),
    "MODEL_DENIED": ("select", "Das gewählte Werkzeug ist nicht freigegeben. Eine verfügbare Auswertung auswählen."),
}


def _model_selection(raw, allowed):
    try:
        data = strict_json(raw)
    except AppError:
        return None, "MODEL_JSON"
    choices = data.get("choices") if isinstance(data, dict) else None
    if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
        return None, "MODEL_SCHEMA"
    message = choices[0].get("message")
    if not isinstance(message, dict):
        return None, "MODEL_SCHEMA"
    calls = message.get("tool_calls")
    if not isinstance(calls, list) or len(calls) != 1:
        return None, "MODEL_SELECTION"
    call = calls[0]
    if not isinstance(call, dict) or call.get("type") != "function" or not isinstance(call.get("function"), dict):
        return None, "MODEL_SCHEMA"
    func = call["function"]
    args = func.get("arguments")
    try:
        if not isinstance(args, str) or strict_json(args) != {}:
            return None, "MODEL_ARGUMENTS"
    except AppError:
        return None, "MODEL_ARGUMENTS"
    name = func.get("name")
    if not isinstance(name, str) or name not in allowed:
        return None, "MODEL_DENIED"
    return name, "MODEL_OK"


def _ask_local(cfg, message, allowed):
    """Ein autorisierter Leseaufruf. Kein Proxy, kein Redirect, nur 127.0.0.1."""
    tools = [{"type": "function", "function": {
        "name": n, "description": NAMES[n] + " aus " + SOURCE[n],
        "parameters": {"type": "object", "properties": {}, "additionalProperties": False}}}
        for n in allowed]
    body = _json({
        "model": cfg["model"], "temperature": 0, "max_tokens": 220, "stream": False,
        "messages": [
            {"role": "system", "content": "Wähle genau ein passendes Lesewerkzeug ohne Argumente. "
             "Erfinde keine Daten. Falls keines passt, antworte ohne Werkzeug."},
            {"role": "user", "content": message}
        ], "tools": tools, "tool_choice": "auto",
    }).encode()
    client = None
    try:
        client = http.client.HTTPConnection("127.0.0.1", cfg["port"], timeout=cfg["timeout"])
        client.request("POST", "/v1/chat/completions", body,
                       {"Content-Type": "application/json; charset=utf-8", "Connection": "close"})
        response = client.getresponse()
        if response.status != 200:
            return None, "MODEL_HTTP", response.status
        expected = getattr(response, "length", None)
        if expected is not None and expected > 65536:
            return None, "MODEL_SIZE", response.status
        raw = response.read(65537)
        if len(raw) > 65536:
            return None, "MODEL_SIZE", response.status
        if expected is not None and len(raw) != expected:
            return None, "MODEL_NETWORK", response.status
        tool, code = _model_selection(raw, allowed)
        return tool, code, response.status
    except ConnectionRefusedError:
        return None, "MODEL_REFUSED", None
    except TimeoutError:
        return None, "MODEL_TIMEOUT", None
    except (OSError, http.client.HTTPException):
        return None, "MODEL_NETWORK", None
    finally:
        if client is not None:
            client.close()


def _infer(db, ctx, d):
    ensure(not db.in_transaction, "Modellaufruf erfordert eine getrennte Verbindung.")
    db.execute("BEGIN IMMEDIATE")
    try:
        version = _identity(db, ctx)
        rev, cfg = _config(db, ctx["site"])
        rights = _rights(cfg, ctx["role"])
        ensure(rights and cfg["model"] and rev == d.get("rev"), "Lokales Profil nicht aktiv.")
        check = d.get("check") is True
        ensure(not check or ctx["role"] == "admin", "Nur die Leitung darf Verbindungen prüfen.")
        query = "Zeige mir " + NAMES[next(iter(rights))] if check else d.get("query")
        ensure(isinstance(query, str) and 0 < len(query.strip()) <= 400,
               "Die Frage als Text mit höchstens 400 Zeichen eingeben.", code="FORMAT")
        query = query.strip()
        ensure(not re.search(r"@|\d{4}|https?://", query, flags=re.I),
               "Bitte keine Links, E-Mail-Adressen oder Nummern ab vier Ziffern eingeben.", code="FORMAT")
        _budget(db, ctx["site"], cfg, 1, cfg["unit_cost"])
        _log(db, ctx, "Modellanfrage", "Reserviert", "Lokal", 1, cfg["unit_cost"], cfg["model"])
        db.commit()
        event("ai","commit","BUDGET_RESERVED",level="INFO")
    except Exception:
        db.rollback()
        event("database","rollback","ROLLBACK",level="INFO")
        raise

    started = time.monotonic()
    tool, code, status = _ask_local(cfg, query, rights)
    elapsed = time.monotonic() - started
    if elapsed > cfg["timeout"]:
        tool, code = None, "MODEL_TIMEOUT"
    step, message = _MODEL_FAILURES.get(code, ("select", ""))
    if code == "MODEL_HTTP":
        message = {
            401: "Der Modelldienst fordert eine Anmeldung. Einen freigegebenen lokalen Dienst ohne Anmeldung wählen.",
            403: "Der Modelldienst verweigert den Zugriff. Freigabe und lokalen Port prüfen.",
            404: "Der Modelldienst findet Modell oder Chat-Endpunkt nicht. Modell-ID und Port prüfen.",
            429: "Der Modelldienst ist ausgelastet. Bitte vor der nächsten Frage kurz warten.",
            503: "Das Modell ist noch nicht verfügbar. Ladezustand am lokalen Dienst prüfen.",
        }.get(status, message)
    event("model", step, code, level="INFO" if tool else "WARN", status=status,
          duration_ms=round(elapsed * 1000))
    db.execute("BEGIN IMMEDIATE")
    try:
        current_rev, current_cfg = _config(db, ctx["site"])
        ensure(_identity(db, ctx) == version and rev == current_rev and current_cfg["enabled"],
               "Freigabe zwischenzeitlich geändert. Keine Auswertung durchgeführt.")
        if not tool:
            _log(db, ctx, "Modellanfrage", message, "Lokal", model=cfg["model"])
            result = {"error": message + " Direktabfragen bleiben verfügbar.", "code": code}
        elif check:
            _log(db, ctx, "Verbindungstest", "Werkzeugwahl gültig", "Lokal", model=cfg["model"])
            result = {"ok": True}
        else:
            result = _read(db, ctx, tool)
            _log(db, ctx, tool, "Gelesen", "Lokal", model=cfg["model"])
        if ctx["role"] == "admin":
            result["usage"] = _usage(db, ctx["site"])
        db.commit()
        event("database","commit","COMMIT",level="INFO")
        return result
    except Exception:
        db.rollback()
        event("database","rollback","ROLLBACK",level="INFO")
        raise


def _issue(db, ctx, rev, cfg, d):
    ensure(cfg["enabled"], "Standortprofil ist ausgeschaltet.")
    user = one(db, "SELECT login,role FROM users WHERE login=? AND enabled=1", (str(d.get("login", "")),))
    ensure(user and _rights(cfg, user["role"]), "Kein freigegebenes Konto.")
    who = {**ctx, "user": user["login"], "role": user["role"]}
    version = _identity(db, who)
    token = secrets.token_urlsafe(36)
    expiry = int(time.time()) + _number(d.get("days", 7), 1, 30) * 86400
    ident = db.execute("""INSERT INTO ai_keys(site,login,role,user_rev,rev,digest,created,expires,active)
                           VALUES(?,?,?,?,?,?,?,?,1)""",
                       (ctx["site"], who["user"], who["role"], version, rev, _digest(token), now(), expiry)).lastrowid
    audit(db, ctx, "MCP-Zugang", f"#{ident} / {who['role']}")
    return {"token": token, "id": ident}


class MCPProblem(AppError):
    """Ausschließlich feste Hinweise, die an den Client weitergegeben werden dürfen."""

    def __init__(self, code, message):
        super().__init__(message, code=code)


def resolve_key(db, token):
    try:
        return _resolve_key(db, token)
    except AppError:
        raise MCPProblem("MCP_ACCESS", "Kein gültiger MCP-Zugang. Schlüssel und Freigabe am Standort prüfen.") from None


def _resolve_key(db, token):
    ensure(isinstance(token, str) and 20 <= len(token) <= 100, "MCP-Zugang ungültig.")
    k = one(db, """SELECT id,site,login,role,user_rev,rev FROM ai_keys
                    WHERE digest=? AND active=1 AND expires>?""", (_digest(token), int(time.time())))
    ensure(k, "MCP-Zugang ungültig oder abgelaufen.")
    ctx = {"site": k["site"], "user": k["login"], "role": k["role"], "member_id": None}
    rev, cfg = _config(db, ctx["site"])
    ensure(_identity(db, ctx) == k["user_rev"] and rev == k["rev"] and cfg["enabled"], "MCP-Zugang widerrufen.")
    return ctx, rev, cfg, k["id"]


def mcp_tools(db, token):
    ctx, _, cfg, _ = resolve_key(db, token)
    rights = _rights(cfg, ctx["role"])
    payload = [{"name": n, "description": NAMES[n] + ". Quelle " + SOURCE[n] + ". Nur lokale Auswertung.",
               "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
               "annotations": {"readOnlyHint": True, "openWorldHint": False, "destructiveHint": False}}
               for n in rights]
    suggestible = [n for n, mode in rights.items() if mode == "suggest"]
    if suggestible:
        payload.append({"name": SUGGEST,
                        "description": "Interne Prüfung vormerken. tool, ref und stamp genau aus der Leseantwort "
                                       "übernehmen. Keine Ausführung oder Nachricht.",
                        "inputSchema": {"type": "object", "required": ["tool", "ref", "stamp"],
                                        "additionalProperties": False, "properties": {
                                            "tool": {"type": "string", "enum": suggestible},
                                            "ref": {"type": "integer", "minimum": 1},
                                            "stamp": {"type": "string", "pattern": "^[a-f0-9]{64}$"}}},
                        "annotations": {"readOnlyHint": False, "openWorldHint": False, "destructiveHint": False}})
    return payload


def mcp_call(db, token, name, args):
    ctx, rev, cfg, ident = resolve_key(db, token)
    if not isinstance(name, str) or not isinstance(args, dict):
        raise MCPProblem("MCP_PARAMS", "Werkzeugname als Text und arguments als JSON-Objekt angeben.")
    rights = _rights(cfg, ctx["role"])
    try:
        _budget(db, ctx["site"], cfg)
    except AppError:
        raise MCPProblem("MCP_REJECTED", "Das Abruflimit ist erreicht. Budget in der KI-Verwaltung prüfen.") from None
    if name == SUGGEST:
        if (set(args) != {"tool", "ref", "stamp"} or type(args["ref"]) is not int
                or not 1 <= args["ref"] <= 999999999 or not isinstance(args["tool"], str)
                or not isinstance(args["stamp"], str) or not re.fullmatch(r"[a-f0-9]{64}", args["stamp"])):
            raise MCPProblem("MCP_PARAMS", "Für einen Vorschlag tool, ref und stamp unverändert aus der Leseantwort übernehmen.")
        if rights.get(args["tool"]) != "suggest":
            raise MCPProblem("MCP_REJECTED", "Für dieses Werkzeug sind keine Vorschläge freigegeben.")
        result = _proposal(db, ctx, args, rev, _identity(db, ctx), rights, source_key=ident)
        result["site"] = ctx["site"]
    else:
        if name not in rights:
            raise MCPProblem("MCP_REJECTED", "Dieses Werkzeug ist nicht freigegeben. Verfügbare Werkzeuge neu abrufen.")
        if args:
            raise MCPProblem("MCP_PARAMS", "Lesewerkzeuge ohne Parameter aufrufen.")
        result = _read(db, ctx, name)
    _log(db, ctx, name, result.get("status", "Gelesen"), f"MCP #{ident}", 1)
    return {**result, "testdaten": one(db, "SELECT value FROM meta WHERE key='mode'")["value"] == "demo"}


def handle(db, ctx, op, d):
    if op == "infer":
        return _infer(db, ctx, d)
    version = _identity(db, ctx)
    rev, cfg = _config(db, ctx["site"])
    admin = ctx["role"] == "admin"
    if op in ("configure", "stop", "issue", "revoke", "review"):
        ensure(admin, "Nur die Studioleitung darf diese Änderung vornehmen.")
    if op in ("configure", "stop"):
        if op == "configure":
            ensure(d.get("rev") == rev, "Profil geändert. Bitte neu laden.")
            cfg = _settings(d)
        else:
            cfg["enabled"] = False
        db.execute("""INSERT INTO ai_config(site,rev,settings) VALUES(?,?,?)
                      ON CONFLICT(site) DO UPDATE SET rev=excluded.rev,settings=excluded.settings""",
                   (ctx["site"], rev + 1, _json(cfg)))
        db.execute("UPDATE ai_keys SET active=0 WHERE site=?", (ctx["site"],))
        db.execute("UPDATE ai_cases SET status='expired' WHERE site=? AND status='pending'", (ctx["site"],))
        audit(db, ctx, "KI-Profil", "Aktualisiert" if cfg["enabled"] else "Gesperrt")
        _log(db, ctx, "Profil", "Aktiv" if cfg["enabled"] else "Gesperrt")
        return {"rev": rev + 1}
    if op == "issue":
        ensure(d.get("rev") == rev, "Profil geändert.")
        return _issue(db, ctx, rev, cfg, d)
    if op == "revoke":
        ident = _number(d.get("id"))
        n = db.execute("UPDATE ai_keys SET active=0 WHERE id=? AND site=? AND active=1",
                       (ident, ctx["site"])).rowcount
        ensure(n, "Kein aktiver Zugang.")
        db.execute("""UPDATE ai_cases SET status='expired' WHERE site=? AND source_key=? AND status='pending'""",
                   (ctx["site"], ident))
        audit(db, ctx, "MCP-Widerruf", f"#{ident}")
        return {"ok": True}
    if op == "review":
        return _review(db, ctx, d, rev, cfg)
    rights = _rights(cfg, ctx["role"])
    ensure(rights and d.get("rev") == rev, "Keine Freigabe. Bitte Ansicht aktualisieren.")
    _budget(db, ctx["site"], cfg)
    if op == "read":
        tool = d.get("tool")
        ensure(type(tool) is str and tool in rights, "Diese Auswertung ist nicht erlaubt.")
        member = None
        if d.get("member_id") is not None:
            member = _number(d["member_id"])
            ensure(ctx["role"] in ("service", "admin") and tool in ("zutritt_erklaeren", "offene_beitraege")
                   and one(db, "SELECT 1 FROM members WHERE site=? AND id=?", (ctx["site"], member)),
                   "Kein Zugriff auf diese Akte.")
        value = _read(db, ctx, tool, member=member)
        _log(db, ctx, tool, "Gelesen", units=1)
        if ctx["role"] == "admin":
            value["usage"] = _usage(db, ctx["site"])
        return value
    if op == "propose":
        ensure(type(d.get("tool")) is str, "Werkzeug prüfen.")
        value = _proposal(db, ctx, d, rev, version, rights)
        _log(db, ctx, SUGGEST, value["status"], units=1)
        return value
    raise AppError("Unbekannte KI-Funktion.", code="OP_UNKNOWN")
