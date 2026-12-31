"""Vertragsparteien im lokalen Teststudio. Originalunterlagen und Belege bleiben erhalten."""
from bisect import bisect_left
from datetime import datetime

from . import providers
from .common import (AppError, audit, bound, ensure, now, one, rows, strict_json,
                     today)

REASONS = ("Schreibfehler", "Namensänderung", "Zuordnung korrigiert")
_ACTION = "Vertragsparteien korrigiert"
_NAMES = {"holder": "Vertragspartner", "payer": "Zahlende Person"}
_FIELDS = {"site", "contract_id", "version", "at", "actor", "reason",
           "before", "after", "invoiceThrough", "mandateThrough"}
_BROKEN = "Der Verlauf der Vertragsparteien ist unvollständig. Bitte den Datenbestand prüfen."


def authorize(db, ctx):
    profile = one(db, "SELECT value FROM meta WHERE key='profile.v1'")
    ensure(ctx["role"] == "admin" and
           (not profile or profile["value"] == "server-local" and ctx.get("server315") is True)
           and not one(db, "SELECT 1 FROM meta WHERE key='sim.slot'") and not providers.active(),
           "Nur die Studioleitung im lokalen Studio oder in der lokalen Zentrale darf die Zuordnung prüfen.",
           code="ACCESS_DENIED", status=403)


def _key(site, cid):
    return f"parteien.{site}.{cid}."


def _check(ok):
    ensure(ok, _BROKEN, code="DB_CONFLICT", status=409)


def _journal(db, site):
    log = {}
    for actor, detail in db.execute("SELECT actor,detail FROM audit WHERE site=? AND action=? ORDER BY id",
                                    (site, _ACTION)):
        if isinstance(detail, str):
            log.setdefault(detail.partition(" · ")[0], []).append((actor, detail))
    return log


def _history(db, site, cid, current, journal=None):
    # Die Schlüssel sind nicht mit Nullen aufgefüllt. 10 folgt auf 9, nicht auf 1.
    prefix = "vertrag.v1." + _key(site, cid)
    records = dict(db.execute("SELECT key,value FROM meta WHERE key>=? AND key<?",
                              (prefix, prefix[:-1] + "/")))
    result = []
    notice = f"V-{cid} · Version "
    if journal is None:
        journal = _journal(db, site)
    entries = journal.get(f"V-{cid}", ())
    _check(len(records) == len(entries))
    for version, (actor, detail) in enumerate(entries, 1):
        try:
            item = strict_json(records[prefix + str(version)])
            _check(type(item) is dict and item.keys() == _FIELDS and item["site"] == site
                   and type(item["contract_id"]) is int and item["contract_id"] == cid
                   and type(item["version"]) is int and item["version"] == version
                   and detail == notice + str(version) and item["actor"] == actor and actor
                   and item["reason"] in REASONS)
            datetime.strptime(item["at"], "%Y-%m-%dT%H:%M:%SZ")
            for side in ("before", "after"):
                pair = item[side]
                _check(type(pair) is dict and pair.keys() == _NAMES.keys()
                       and all(type(v) is str and 0 < len(v) <= 100 and v.strip() for v in pair.values()))
            _check(item["before"] != item["after"] and
                   (not result or result[-1]["after"] == item["before"]))
            for field in ("invoiceThrough", "mandateThrough"):
                _check(type(item[field]) is int and item[field] >= (result[-1][field] if result else 0))
        except (KeyError, ValueError, TypeError):
            raise AppError(_BROKEN, code="DB_CONFLICT", status=409) from None
        result.append(item)
    _check(not result or result[-1]["after"] == current)
    return result


def _assign(records, field, history, current):
    """Erstellungsreihenfolge statt Datum. Mehrere Änderungen pro Sekunde sind möglich."""
    cuts = [h[field] for h in history]
    ids = {x["id"] for x in records}
    _check(all(not cut or cut in ids for cut in cuts))
    for item in records:
        version = bisect_left(cuts, item["id"])
        pair = history[version]["before"] if version < len(history) else current
        item.update(version=version, **pair)


def sepa_limit(db, site, cid, mandate_id, cache):
    """Ein nachträglich wieder offener Altbeleg darf kein neues Mandat verwenden."""
    # Bei mehreren aktiven Mandaten den Nachweis nur einmal je Lauf lesen.
    if site not in cache:
        cache[site] = _journal(db, site)
    current = one(db, "SELECT holder,payer FROM participants WHERE contract_id=?", (cid,))
    if not current:
        return None
    try:
        history = _history(db, site, cid, current, cache[site])
    except AppError:
        return None
    if not history:
        return 0
    last = history[-1]
    if not one(db, "SELECT id FROM fin_invoices WHERE contract_id=? AND id=?",
               (cid, last["invoiceThrough"])):
        return None
    return last["invoiceThrough"] if mandate_id > last["mandateThrough"] else None


def view(db, ctx, c):
    from .vertrag319 import revision
    site, cid = ctx["site"], c["id"]
    member = bound(db, ctx, "members", c["member_id"])
    current = one(db, "SELECT holder,payer FROM participants WHERE contract_id=?", (cid,))
    ensure(current and all(current.values()), "Die Vertragsparteien fehlen. Bitte die Unterlagen prüfen.")
    history = _history(db, site, cid, current)
    docs = rows(db, "SELECT * FROM docs WHERE contract_id=? ORDER BY id", (cid,))
    invoices = rows(db, "SELECT * FROM fin_invoices WHERE contract_id=? ORDER BY id", (cid,))
    _check(all(r["site"] == site and r["member_id"] == member["id"] for r in docs + invoices))
    mandates = rows(db, "SELECT * FROM fin_mandates WHERE contract_id=? ORDER BY id", (cid,))
    attempts = rows(db, """SELECT a.id,a.invoice_id,a.status,a.amount,a.updated FROM fin_attempts a
                      JOIN fin_invoices i ON i.id=a.invoice_id WHERE i.contract_id=? ORDER BY a.id""", (cid,))
    ledger = rows(db, """SELECT l.* FROM fin_ledger l JOIN fin_invoices i ON i.id=l.invoice_id
                        WHERE i.contract_id=? ORDER BY l.id""", (cid,))
    mail = rows(db, """SELECT m.id,m.invoice_id,m.status FROM fin_mail m
                   JOIN fin_invoices i ON i.id=m.invoice_id WHERE i.contract_id=? ORDER BY m.id""", (cid,))
    holds = rows(db, """SELECT i.id,m.value FROM fin_invoices i
                    JOIN meta m ON m.key='finanz319.hold.'||i.id WHERE i.contract_id=? ORDER BY i.id""", (cid,))
    stamp = revision([c, member, current, history, docs, invoices, mandates, attempts, ledger, mail, holds])
    blocked, warnings = [], []
    if c["status"] not in ("active", "cancelled") or c["visits"] == 0 or c["end"] and c["end"] < today():
        blocked.append("Dieser Vertrag ist beendet. Nur die bisherige Zuordnung ist verfügbar.")
    if c["kind"] in ("epassi", "wellpass"):
        blocked.append("Die Zuordnung von Partnerzugängen lässt sich hier nicht ändern.")
    if not any(d["kind"] == "Abschluss" and (d["body"] or "").strip() for d in docs):
        warnings.append("Kein Abschlussdokument hinterlegt. Bitte die ursprüngliche Zuordnung separat prüfen.")
    if c["kind"] == "u18":
        warnings.append("Bei U18 bitte die Zustimmung der gesetzlichen Vertretung gesondert prüfen. Die Vertretung in der Mitgliederakte bleibt unverändert.")
    if (c["price"] + c["fee"]) and not any(i["initial"] for i in invoices):
        blocked.append("Der Erstbeleg fehlt. Bitte das Nebenbuch prüfen.")
    if any(not m["revoked"] for m in mandates):
        blocked.append("Ein SEPA-Mandat ist aktiv. Bitte zuerst unter Finanzen prüfen und gegebenenfalls widerrufen.")
    pending = _unsettled(invoices, attempts, ledger)
    pending.update(m["invoice_id"] for m in mail if m["status"] in ("angekündigt", "entwurf"))
    pending.update(h["id"] for h in holds)
    bills = []
    for i in invoices:
        locked = bool(i["review"] or i["dispute"] or i["id"] in pending)
        bills.append(dict(id=i["id"], period=i["period"], amount=i["amount"], blocked=locked))
    if any(b["blocked"] for b in bills):
        blocked.append("Bitte markierte Belege, Zahlungen und offene Prüfungen zuerst unter Finanzen klären.")
    _assign(bills, "invoiceThrough", history, current)
    _assign(mandates, "mandateThrough", history, current)
    return dict(id=cid, site=site, member=member["name"], tariff=c["tariff_name"], **current,
                revision=stamp, version=len(history), reasons=REASONS, history=history, invoices=bills,
                mandates=mandates, documents=len(docs), blocked=blocked, warnings=warnings)


def _unsettled(invoices, attempts, ledger):
    """Ein ausgeglichener Gesamtbetrag kann zwei fehlerhafte Einzelbelege verdecken."""
    from collections import Counter
    billed, credited, paid = Counter(), Counter(), Counter()
    owners = {a["id"]: a["invoice_id"] for a in attempts}
    pending = set()
    for entry in ledger:
        iid, aid, amount = entry["invoice_id"], entry["attempt_id"], entry["amount"]
        if aid is not None:
            _check(owners.get(aid) == iid)
            paid[aid] -= amount
        elif amount > 0:
            billed[iid] += amount
        else:
            credited[iid] -= amount
    received = Counter()
    for a in attempts:
        iid, value = a["invoice_id"], paid[a["id"]]
        if (a["status"] not in ("paid", "returned", "refunded", "failed")
                or not 0 <= value <= a["amount"] or (value > 0) != (a["status"] == "paid")):
            pending.add(iid)
        received[iid] += value
    for i in invoices:
        iid = i["id"]
        if (i["amount"] != i["paid"] + i["credit"] or billed[iid] != i["amount"]
                or credited[iid] != i["credit"] or received[iid] != i["paid"]):
            pending.add(iid)
    return pending


def plan(db, ctx, c, d):
    from . import studio, vertrag319
    state = view(db, ctx, c)
    ensure(type(d.get("version")) is int and d["version"] == state["version"]
           and d.get("revision") == state["revision"], vertrag319._CHANGED, code="DB_CONFLICT", status=409)
    if state["blocked"]:
        raise AppError(state["blocked"][0])
    ensure(d.get("reason") in REASONS, "Bitte einen Grund auswählen.", field="reason")
    before = {k: state[k] for k in _NAMES}
    after = {k: studio.text_field(d, k, label) for k, label in _NAMES.items()}
    ensure(before != after, "Die Zuordnung stimmt bereits mit dem Vertrag überein.")
    change = dict(site=c["site"], contract_id=c["id"], version=state["version"] + 1,
                  before=before, after=after, reason=d["reason"],
                  invoiceThrough=state["invoices"][-1]["id"] if state["invoices"] else 0,
                  mandateThrough=state["mandates"][-1]["id"] if state["mandates"] else 0)
    preview = dict(change, invoices=len(state["invoices"]), mandates=len(state["mandates"]),
                   documents=state["documents"], warnings=state["warnings"])
    return preview, change, state["revision"]


def save(db, ctx, change):
    from .vertrag319 import _write
    cid, v = change["contract_id"], change["version"]
    db.execute("UPDATE participants SET holder=?,payer=? WHERE contract_id=?",
               (change["after"]["holder"], change["after"]["payer"], cid))
    _write(db, _key(ctx["site"], cid) + str(v), dict(change, at=now(), actor=ctx["user"]))
    audit(db, ctx, _ACTION, f"V-{cid} · Version {v}")
