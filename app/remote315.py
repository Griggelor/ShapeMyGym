"""Interner Test-Ferndienst. Alle Schreibvorgänge laufen im Auftrag des Managers.

Der Aufrufer hält eine kurze BEGIN IMMEDIATE-Transaktion. Es gibt hier weder
Netzwerkzugriffe noch Tür- oder Abrechnungsbefehle. Der optionale lokale
Empfänger erhält die Meldung über die transaktionale Warteschlange.
"""
import hashlib
import json
import re
import secrets

from . import storage3223 as store
from .alarm316 import enqueue
from .common import SITES, audit, berlin, ensure, one, rows, strict_json

ROLES = ("admin", "service", "tech")
KINDS = ("help", "contact", "reader", "passage", "equipment")
OUTCOMES = ("resolved", "checked", "disproved")
FIELDS = {
    "remote.report": {"kind"},
    "remote.ack": {"id", "revision"},
    "remote.handover": {"id", "revision", "to"},
    "remote.close": {"id", "revision", "outcome"},
    "remote.roster": {"revision", "primary", "backup", "seconds"},
}
MAX_OPEN = 64
RECENT = 8
LABEL = {"report":"Meldung", "ack":"Quittung", "close":"Abschluss", "handover":"Übergabe",
         "backup":"Ersatzkontakt", "lead":"Leitung", "lost":"Zuständigkeit entfallen"}


def _rights(ok):
    ensure(ok, "Für diesen Ferndienst fehlt die Berechtigung.", status=403, code="ACCESS_DENIED")


def _server(db):
    _rights(one(db, "SELECT 1 FROM meta WHERE key='profile.v1' AND value='server-local'"))


def _team(db, site):
    # Die Berechtigung für beide Standorte ist auf Leitungskonten beschränkt.
    return {r["login"]:r["role"] for r in rows(db, """
        SELECT login,role FROM users WHERE enabled=1 AND demo=0
        AND role IN ('admin','service','tech') AND (site=? OR (role='admin' AND site='*'))
        ORDER BY CASE role WHEN 'service' THEN 0 WHEN 'admin' THEN 1 ELSE 2 END, login""", (site,))}


def _check(db, ctx):
    _server(db)
    site = ctx.get("site")
    _rights(site in SITES and ctx.get("role") in ROLES and not ctx.get("demo"))
    team = _team(db, site)
    _rights(team.get(ctx.get("user")) == ctx["role"])
    return site, team


def _get(db, site, key, default=None):
    item = one(db, "SELECT value FROM meta WHERE key=?", (store.prefix(store.REMOTE,site)+key,))
    return strict_json(item["value"]) if item else default


def _put(db, site, key, value):
    db.execute("INSERT OR REPLACE INTO meta(key,value) VALUES(?,?)",
               (store.prefix(store.REMOTE,site)+key, json.dumps(value, separators=(",",":"))))


def _roster(db, site, team):
    stored = _get(db, site, "roster")
    if stored:
        return stored
    contacts = list(team)
    return dict(revision=0, primary=contacts[0] if contacts else "",
                backup=contacts[1] if len(contacts)>1 else "", seconds=60)


def _live(db, site):
    return [strict_json(r[0]) for r in db.execute(
        "SELECT value FROM meta WHERE key GLOB ?", (store.prefix(store.REMOTE,site)+"live.*",))]


def deferred(db, site):
    prefix = store.prefix(store.EDGE,site)+"deferred."
    row = one(db, """SELECT count(*) AS total, count(*) FILTER (WHERE key GLOB ?) AS review
                     FROM meta WHERE key GLOB ?""", (prefix+"review.*",prefix+"*"))
    return dict(active=row["total"]-row["review"], review=row["review"])


def _counts(cases):
    pending = [c for c in cases if c["state"]!="accepted"]
    return dict(open=len(cases), waiting=len(pending), escalated=sum(c["level"]>0 for c in pending))


def summary(db, ctx):
    site, _ = _check(db, ctx)
    return _counts(_live(db, site))


def _event(db, case, ts, kind, actor=None, *, enroll=False):
    case["revision"] += 1
    case["events"].append(dict(at=ts, event=kind, actor=actor, target=case["target"]))
    case["events"] = case["events"][-20:]
    enqueue(db, case, ts, enroll=enroll)
    audit(db, dict(site=case["site"], user=actor or "System"), "Ferndienst · "+LABEL[kind],
          f"{case['id']} · Stand {case['revision']}")


def _advance(db, case, team, ts):
    """Eskalation anhand der ursprünglichen Frist, auch nach langer Unterbrechung."""
    before = case["revision"]
    if case["owner"] and case["owner"] not in team:
        case["owner"] = ""
        if case["state"] == "accepted":
            case.update(state="waiting", target="", due=ts, level=0)
        else:
            case["state"] = "waiting"
        _event(db, case, ts, "lost")
    if case["state"] in ("waiting", "handover") and case["level"]<2:
        expired = ts >= case["due"]
        if expired or case["target"] not in team:
            # Fällt ein Konto aus, beginnt die Folgefrist sofort.
            due = min(case["due"], ts) + case["seconds"]
            alternate = case["backup"]
            fallback = (case["level"] == 0 and alternate in team and
                        alternate not in (case["owner"], case["target"]))
            if fallback:
                case.update(target=alternate, due=due, level=1)
                _event(db, case, ts, "backup")
            if not fallback or ts >= case["due"]:
                # Stufe 2 richtet sich an alle aktuell berechtigten Leitungskonten.
                case.update(target="", due=None, level=2)
                _event(db, case, ts, "lead")
    if case["revision"] != before:
        _put(db, case["site"], "live."+case["id"], case)
        return True
    return False


def tick(db, *, now_ts=None):
    """Beide Dienstpläne im bereits gestarteten Schreibvorgang prüfen."""
    _server(db)
    ensure(db.in_transaction, "Ferndienst benötigt eine laufende Transaktion.")
    ts = int(berlin().timestamp() if now_ts is None else now_ts)
    active, changed = [], 0
    for site in SITES:
        cases = _live(db, site)
        if cases:
            team = _team(db, site)
            changed += sum(_advance(db, case, team, ts) for case in cases)
            active.extend(cases)
    return dict(_counts(active), changed=changed)


def _board(db, site, team, ts):
    cases = _live(db, site)
    for case in cases:
        _advance(db, case, team, ts)
    counts = _counts(cases)
    cases.sort(key=lambda c:(c["state"]=="accepted", -c["level"], c["created"], c["id"]))
    cases.extend(_get(db, site, "closed."+cid) for cid in _get(db, site, "recent", []))
    return dict(site=site, now=ts, roster=_roster(db,site,team), contacts=team,
                cases=cases, summary=counts, deferred=deferred(db,site))


def _save_roster(db, ctx, team, data):
    site = ctx["site"]
    primary, backup, seconds = data["primary"], data["backup"], data["seconds"]
    ensure(type(primary) is str and type(backup) is str and primary in team and
           backup in team and primary != backup,
           "Zwei unterschiedliche aktive Teamkonten dieses Standorts wählen.")
    ensure(type(seconds) is int and 10 <= seconds <= 3600,
           "Annahmefrist zwischen 10 und 3.600 Sekunden wählen.")
    ensure(_roster(db, site, team)["revision"] == data["revision"],
           "Dienstplan wurde geändert. Bitte neu laden.", status=409, code="DB_CONFLICT")
    plan = dict(primary=primary, backup=backup, seconds=seconds, revision=data["revision"]+1)
    _put(db, site, "roster", plan)
    audit(db, ctx, "Ferndienst · Dienstplan", f"Stand {plan['revision']} · {seconds} s")
    return plan


def _report(db, ctx, team, data, ts):
    site = ctx["site"]
    ensure(data["kind"] in KINDS, "Art der Testmeldung wählen.")
    ensure(len(_live(db, site)) < MAX_OPEN, "64 offene Testfälle. Zuerst Meldungen bearbeiten.")
    roster = _roster(db, site, team)
    cid = "FD-"+secrets.token_hex(6).upper()
    ensure(not _get(db, site, "live."+cid) and not _get(db, site, "closed."+cid),
           "Neue Kennung anfordern.", status=409, code="DB_CONFLICT")
    case = dict(id=cid, site=site, kind=data["kind"], state="waiting", owner="", revision=0,
                created=ts, due=ts+roster["seconds"], seconds=roster["seconds"], level=0,
                target=roster["primary"], backup=roster["backup"], events=[])
    _event(db, case, ts, "report", ctx["user"], enroll=ctx.get("alarm") is True)
    _advance(db, case, team, ts)
    return case


def _transition(db, ctx, op, d, team, ts):
    cid = d["id"]
    ensure(type(cid) is str and re.fullmatch("FD-[A-F0-9]{12}", cid), "Fallnummer prüfen.")
    case = _get(db, ctx["site"], "live."+cid)
    ensure(case, "Kein offener Fall dieses Standorts. Ansicht aktualisieren.",
           status=409, code="DB_CONFLICT")
    _advance(db, case, team, ts)
    ensure(d["revision"] == case["revision"], "Der Fall hat sich geändert. Ansicht aktualisieren.",
           status=409, code="DB_CONFLICT")
    user, manager = ctx["user"], ctx["role"]=="admin"
    if op == "remote.ack":
        ensure(case["state"] in ("waiting","handover"), "Der Fall wurde bereits übernommen.")
        _rights(manager or case["target"]==user)
        ensure(case["owner"]!=user or case["level"]==2,
               "Die nächste Schicht muss die Übernahme selbst bestätigen.")
        case.update(state="accepted", target="", owner=user, due=None)
        _event(db, case, ts, "ack", user)
    else:
        _rights(user==case["owner"] or manager)
        ensure(case["state"]=="accepted", "Zuerst die Übernahme bestätigen.")
        if op == "remote.handover":
            target = d["to"]
            ensure(type(target) is str and target in team and target != case["owner"],
                   "Anderes aktives Teamkonto dieses Standorts wählen.")
            case.update(state="handover", target=target, due=ts+case["seconds"], level=0)
            _event(db, case, ts, "handover", user)
        else:
            ensure(not one(db, "SELECT 1 FROM meta WHERE key GLOB ? AND value=?",
                           (store.prefix(store.EDGE,ctx["site"])+"alarm.*",cid)),
                   "Die Störung ist noch aktiv. Leser verbinden oder Türkontakt im Zutritt prüfen. "
                   "Danach den nächsten Prüflauf abwarten.",status=409)
            ensure(d["outcome"] in OUTCOMES, "Ergebnis der Prüfung wählen.")
            case.update(state="closed", closed=ts, outcome=d["outcome"])
            _event(db, case, ts, "close", user)
    return case


def handle(db, ctx, op, d):
    site, team = _check(db, ctx)
    ensure(db.in_transaction, "Ferndienst benötigt eine laufende Transaktion.")
    ts = int(berlin().timestamp())
    if op == "remote.board":
        ensure(d == {})
        return _board(db, site, team, ts)
    ensure(op in FIELDS and type(d) is dict and d.keys() == FIELDS[op] | {"request_id"},
           "Felder des Ferndienstauftrags prüfen.")
    if op=="remote.roster":
        _rights(ctx["role"]=="admin")
    if "revision" in d:
        ensure(type(d["revision"]) is int and d["revision"] >= 0, "Versionsnummer prüfen.")
    rid = d["request_id"]
    ensure(type(rid) is str and re.fullmatch("[a-zA-Z0-9_-]{12,72}",rid), "Vorgangskennung prüfen.")
    digest = hashlib.sha256(json.dumps([site, ctx["user"], op, d], sort_keys=True).encode()).hexdigest()
    key = "receipt."+rid
    prior = _get(db, site, key)
    if prior:
        ensure(prior["digest"]==digest, "Diese Kennung wurde für einen anderen Vorgang verwendet.",
               status=409, code="DB_CONFLICT")
        if op=="remote.roster":
            return dict(site=site, repeat=True, roster=_roster(db, site, team))
        cid = prior["id"]
        return dict(site=site, repeat=True,
                    case=_get(db, site, "live."+cid) or _get(db, site, "closed."+cid))
    if op=="remote.roster":
        plan = _save_roster(db, ctx, team, d)
        _put(db, site, key, dict(digest=digest))
        return dict(site=site, repeat=False, roster=plan)
    case = _report(db, ctx, team, d, ts) if op=="remote.report" else _transition(db,ctx,op,d,team,ts)
    cid = case["id"]
    if case["state"]=="closed":
        db.execute("DELETE FROM meta WHERE key=?", (f"remote.1.{site}.live.{cid}",))
        _put(db, site, "closed."+cid, case)
        _put(db, site, "recent", [cid]+_get(db, site, "recent", [])[:RECENT-1])
    else:
        _put(db, site, "live."+cid, case)
    _put(db, site, key, dict(digest=digest, id=cid))
    return dict(site=site, repeat=False, case=case)
