"""Festgehaltene Monatsanalysen der Leitung. Ablage nur über die laufende Transaktion."""
import re

from . import operations as op
from .common import AppError, SITES, audit, ensure, strict_json

FORMAT = "studio.report/1"
ERROR = "Der Verlauf des Monatsberichts ist unvollständig oder beschädigt. Bitte Sicherung prüfen."


def _warnings(x):
    """Prüfhilfen sind Bestandteil des gespeicherten Standes."""
    issues = []
    meter = x["meter"]
    if not meter["open"]:
        issues.append("Keine Öffnungsminuten im Monatsplan. Die Belegung ist unbekannt.")
    elif meter["missing"]:
        if not meter["measured"]:
            issues.append("Keine Messung während der Öffnungszeit. Die Belegung ist unbekannt.")
        else:
            issues.append(f"{meter['missing']} offene Minuten ohne Messung. Die Belegung gilt für die erfasste Zeit.")
    without_cost = x["maintenance"]["count"] - x["finance"]["priced"]
    if without_cost:
        issues.append(f"Abschlüsse ohne Kostenangabe · {without_cost}")
    if x["finance"]["unclassified"]:
        issues.append(f"Ungeklärte Journalbuchungen · {x['finance']['unclassified']}")
    return issues


def _chain(db, site, month, selected):
    """Prüft die Monatsfolge und hält nur die ausgewählte und die letzte Version im Speicher."""
    prefix = op._key(site,"report."+month,"")
    rows = db.execute("SELECT key,value FROM meta WHERE key>=? AND key<? ORDER BY key",
                      (prefix, prefix[:-1]+"/"))
    seq, previous, chosen, latest = 0, None, None, None
    try:
        for key, raw in rows:
            seq += 1
            doc = strict_json(raw)
            ensure(type(doc) is dict)
            digest = doc.pop("checksum", None)
            ensure(key == prefix+f"{seq:012d}" and doc.get("format")==FORMAT
                   and doc.get("month")==month and doc.get("site")==site
                   and doc.get("revision")==seq and doc.get("previous")==previous
                   and op._digest(doc)==digest)
            previous = doc["checksum"] = digest
            latest = doc
            if seq == selected:
                chosen = doc
        head = op._get(db,site,"reportHead",month)
        ensure(head == (dict(revision=seq,checksum=previous) if seq else None))
    except (ValueError,TypeError,OverflowError,RecursionError):
        raise AppError(ERROR) from None
    ensure(selected is None or chosen, "Diese Berichtsversion ist für den Monat nicht verfügbar.")
    return latest, chosen or latest


def _receipt(db,ctx,d):
    ensure(db.in_transaction, "Zum Speichern ist eine Transaktion erforderlich.")
    ensure(set(d)=={"month","revision","note","acknowledged","preview","request_id"},
           "Vorschau, Vermerk und Bestätigung prüfen.")
    rid = d["request_id"]
    ensure(type(rid) is str and re.fullmatch(r"[a-zA-Z0-9._:-]{8,100}",rid),
           "Vorgangskennung prüfen.")
    ensure(type(d["preview"]) is str and re.fullmatch(r"[a-f0-9]{64}",d["preview"]),
           "Vorschau bitte erneut öffnen.")
    ensure(type(d["revision"]) is int and 0<=d["revision"]<10**12-1 and
           type(d["acknowledged"]) is bool, "Version und Bestätigung prüfen.")
    note = op._text(d["note"],240)
    key = op._digest(rid)
    signature = op._digest(["publishReport",{k:v for k,v in d.items() if k!="request_id"},ctx["user"]])
    seen = op._get(db,ctx["site"],"receipt",key)
    ensure(not seen or seen["signature"]==signature,
           "Diese Vorgangskennung wurde bereits mit anderen Angaben verwendet.")
    return note, key, signature, seen


def handle(db,ctx,action,d,clock,first,compute):
    """Aktuelle Werte aus derselben Transaktion wie die Freigabe ermitteln."""
    site, month = ctx["site"], d["month"]
    ensure(ctx["role"]=="admin" and site in SITES,
           "Nur die Leitung darf Monatsberichte einsehen und ablegen.", code="ACCESS_DENIED", status=403)
    ensure(first<clock.date().replace(day=1),
           "Der Monatsbericht ist erst nach dem Monatswechsel verfügbar. Bis dahin die Monatsanalyse nutzen.")
    selected = None
    if action=="ops.report":
        op._fields(d,"month","revision")
        if "revision" in d:
            selected = op._identifier(d["revision"])
    else:
        ensure(action=="ops.publishReport")
        note, key, signature, seen = _receipt(db,ctx,d)
        if seen:
            selected = seen["answer"]["revision"]
    latest, saved = _chain(db,site,month,selected)
    if action=="ops.publishReport" and seen:
        ensure(saved["checksum"]==seen["answer"]["checksum"],ERROR)
        return dict(seen["answer"],duplicate=True)

    revision = latest["revision"] if latest else 0
    previous = latest["checksum"] if latest else None
    current = compute()
    warnings = _warnings(current)
    preview = op._digest([FORMAT,site,month,ctx["user"],previous,current,warnings])
    changed = not latest or current != latest["data"]
    if action=="ops.report":
        differences = [k for k in current if k not in ("month","until","partial")
                       and saved and saved["data"].get(k)!=current[k]]
        return dict(site=site, month=month, revision=revision, saved=saved, current=current,
                    comparedAt=clock.isoformat(timespec="seconds"), warnings=warnings,
                    preview=preview if saved==latest else None, differences=differences, canSave=changed and saved==latest)

    ensure(d["revision"]==revision,"Es gibt eine neuere Berichtsversion. Bitte den Stand aktualisieren.")
    ensure(d["preview"]==preview,
           "Die Monatswerte haben sich geändert. Bitte den Stand aktualisieren und nochmals vergleichen.")
    ensure(changed,"Dieser Monatsstand wurde bereits abgelegt.")
    ensure(not warnings or d["acknowledged"], "Bitte die Hinweise zu den Monatswerten prüfen und bestätigen.")
    seq = revision+1
    doc = dict(format=FORMAT,site=site,month=month,revision=seq,previous=previous,
               at=clock.isoformat(timespec="seconds"),actor=ctx["user"],note=note,
               warnings=warnings,acknowledged=d["acknowledged"],data=current)
    digest = doc["checksum"] = op._digest(doc)
    db.execute("INSERT INTO meta(key,value) VALUES(?,?)",
               (op._key(site,"report."+month,f"{seq:012d}"),op._dump(doc)))
    op._save(db,site,"reportHead",month,dict(revision=seq,checksum=digest))
    answer = dict(site=site,month=month,revision=seq,checksum=digest,duplicate=False)
    op._save(db,site,"receipt",key,dict(signature=signature,answer=answer))
    audit(db,ctx,action,f"Monatsbericht {month} · Version {seq} · {digest[:12]}")
    return answer
