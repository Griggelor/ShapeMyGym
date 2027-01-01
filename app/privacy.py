"""Selbstbedienung v1 für das gebundene Mitglied. Anträge bleiben im Studio-Posteingang."""
import hashlib
import re
from datetime import date, timedelta

from . import member, operations as store
from .common import audit, berlin, bound, ensure

MAX_BYTES = 1536 * 1024
SECTIONS = ("profile", "contracts", "bookings", "training")
CONTRACTS = " FROM contracts WHERE site=? AND member_id=?"
BOOKINGS = """ FROM bookings b JOIN courses c ON c.site=b.site AND c.id=b.course_id
               WHERE b.site=? AND b.member_id=?"""
TOO_BIG = "Über 1,5 MiB. Weniger Bereiche oder einen einzelnen Trainingsmonat wählen."


AREAS = {"profile":"Mitgliedsprofil", "contracts":"Verträge", "bookings":"Kursbuchungen",
         "training":"Trainingsbuch", "messages":"Postfach", "photos":"Hinweisfotos",
         "finance":"Zahlungen und Belege"}
RESULTS = {
    "empty": ("done", "In diesem Bereich liegen keine zu löschenden Daten vor."),
    "manual": ("done", "Die Studioleitung hat die manuelle Bearbeitung bestätigt."),
    "clarify": ("deferred", "Die Zuordnung wird noch geprüft."),
    "retention": ("deferred", "Die Aufbewahrung wird zum angegebenen Termin erneut geprüft."),
    "contract": ("denied", "Die Angaben werden für einen laufenden Vertrag benötigt."),
    "records": ("denied", "Das Studio benötigt die Angaben weiterhin als Nachweis."),
}


def _review(db, site, mail, *, internal=False):
    """Prüfstand aus separaten Einträgen ableiten. Der Gesprächsstatus entscheidet nichts."""
    owner, mid = mail["member_id"], mail["id"]
    ensure(mail.get("requestType") == "deletion" and mail.get("appMember") == owner and owner,
           "Bitte den zugeordneten Löschantrag auswählen.")
    areas = {k:dict(area=k, label=v, result="pending") for k,v in AREAS.items()}
    revision = 0
    for event in store._all(db, site, "deletionDecision." + str(mid)):
        revision += 1
        ensure(event["site"] == site and event["id"] == mid and event["member"] == owner
               and event["task"] == mail["task_id"] and event["revision"] == revision
               and event["area"] in AREAS and event["reason"] in RESULTS,
               "Die Entscheidungshistorie muss im Studio geprüft werden.")
        item = areas[event["area"]]
        result, explanation = RESULTS[event["reason"]]
        item.update(result=result, explanation=explanation, at=event["at"])
        if result == "deferred":
            item["due"] = event["due"]
        else:
            item.pop("due", None)
        if internal:
            item["actor"] = event["actor"]
    return dict(id=mid, revision=revision, areas=list(areas.values()))


def management_review(db, ctx, mail):
    ensure(ctx["role"] == "admin", "Nur die Studioleitung darf entscheiden.", code="ACCESS_DENIED", status=403)
    owner = store._identifier(mail["member_id"])
    source = member._own_mail(db, dict(ctx, member_id=owner), dict(id=mail["id"]))
    review = _review(db, ctx["site"], source, internal=True)
    day = berlin().date()
    review.update(earliest=str(day+timedelta(days=1)), latest=str(day+timedelta(days=365)),
                  choices=[dict(reason=k, result=v[0], explanation=v[1]) for k,v in RESULTS.items()])
    return review


def decide(db, ctx, mail, fields):
    store._fields(fields, "id", "task_id", "area", "reason", "due", "revision", "confirmed")
    view = management_review(db, ctx, mail)
    area, reason = fields.get("area"), fields.get("reason")
    ensure(fields.get("confirmed") is True and type(area) is str and area in AREAS
           and type(reason) is str and reason in RESULTS, "Bereich und Entscheidung prüfen und bestätigen.")
    ensure(type(fields.get("revision")) is int and fields["revision"] == view["revision"],
           "Der Antrag wurde inzwischen bearbeitet. Bitte den Eingang aktualisieren.", status=409)
    current = next(item for item in view["areas"] if item["area"] == area)
    result, explanation = RESULTS[reason]
    ensure(current["result"] in ("pending","deferred"), "Für diesen Bereich liegt bereits eine Entscheidung vor.")
    due = fields.get("due")
    if result == "deferred":
        try:
            when = date.fromisoformat(due)
        except (TypeError, ValueError):
            when = None
        ensure(when and str(when) == due and view["earliest"] <= due <= view["latest"],
               "Wiedervorlage ab morgen innerhalb eines Jahres wählen.")
        ensure(current.get("due") != due or current.get("explanation") != explanation,
               "Diese Wiedervorlage ist bereits erfasst.")
    else:
        ensure("due" not in fields, "Nur zurückgestellte Entscheidungen haben eine Wiedervorlage.")
    revision = view["revision"] + 1
    event = dict(site=ctx["site"], id=mail["id"], member=mail["member_id"], task=mail["task_id"],
                 area=area, reason=reason, due=due, actor=ctx["user"], revision=revision,
                 at=berlin().isoformat(timespec="seconds"))
    key = store._key(ctx["site"], "deletionDecision." + str(mail["id"]), f"{revision:020d}")
    db.execute("INSERT INTO meta(key,value) VALUES(?,?)", (key, store._dump(event)))
    return dict(id=mail["id"], area=area, revision=revision, result=result)


def _member_reviews(db, ctx, d):
    site, owner = ctx["site"], ctx["member_id"]
    prefix = store._key(site, "appInbox." + str(owner), "")
    end = prefix[:-1] + "/"
    if "before" in d:
        before = store._identifier(d["before"])
        last = member._own_mail(db, ctx, dict(id=before))
        ensure(last.get("requestType") == "deletion", "Bitte einen eigenen Löschantrag auswählen.")
        end = prefix + f"{before:020d}"
    result = []
    for (raw,) in db.execute("SELECT value FROM meta WHERE key>=? AND key<? ORDER BY key DESC", (prefix,end)):
        mail = member._own_mail(db, ctx, dict(id=int(raw)))
        if mail.get("requestType") != "deletion":
            continue
        if len(result) == 5:
            return dict(items=result, next=result[-1]["id"])
        result.append(_review(db, site, mail))
    return dict(items=result, next=None)


def _status(db, ctx):
    mid = store._get(db, ctx["site"], "appDeletion", ctx["member_id"])
    if mid is None:
        return None
    mail = member._own_mail(db, ctx, dict(id=mid))
    ensure(mail.get("requestType") == "deletion" and mail["state"] in ("new", "assigned", "closed"),
           "Bitte den Stand im Studio prüfen.")
    return dict(id=mid, received=mail["received"], state=mail["state"],
                unread=bool(mail.get("published") and not mail["published"].get("opened")))


def _counts(db, site, owner):
    # Dieselben Standort- und Eigentümergrenzen wie bei der Ausgabe verwenden.
    def count(query):
        return db.execute("SELECT COUNT(*)" + query, (site, owner)).fetchone()[0]
    prefix = store._key(site, "workoutHistory." + str(owner), "")
    training = db.execute("SELECT COUNT(*) FROM meta WHERE key>=? AND key<?",
                          (prefix, prefix[:-1] + "/")).fetchone()[0]
    return dict(profile=1, contracts=count(CONTRACTS), bookings=count(BOOKINGS), training=training)


def _items(db, site, owner, section, month):
    if section == "training":
        for unit in store._all(db, site, "workoutHistory." + str(owner)):
            if month and not unit["finished"].startswith(month + "-"):
                continue
            entries = []
            for entry in unit["entries"]:
                values = ("reps", "grams") if entry["kind"] == "strength" else ("seconds", "meters")
                entries.append({k:entry[k] for k in ("kind", "name", *values)})
            yield dict(started=unit["started"], finished=unit["finished"],
                       elapsed=unit["elapsed"], entries=entries)
    else:
        query = ("SELECT tariff_name AS title,start,end,visits" + CONTRACTS + " ORDER BY id"
                 if section == "contracts" else
                 "SELECT c.title,c.starts" + BOOKINGS + " ORDER BY c.starts,c.id,b.id")
        for row in db.execute(query, (site, owner)):
            yield dict(row)


def _part(db, ctx, d, envelope, data):
    """Der Stand bindet die gewählte Projektion. Keine zweite Kopie der Mitgliedsdaten ablegen."""
    part = d["part"]
    ensure(type(part) is int and 1 <= part < 10**9 and
           (("snapshot" not in d) if part == 1 else
            type(d.get("snapshot")) is str and re.fullmatch("[0-9a-f]{64}", d["snapshot"])),
           "Teilnummer und Auskunftsstand prüfen. Bitte mit Teil 1 beginnen.")
    site, owner = ctx["site"], ctx["member_id"]
    month = d.get("month")
    counts = dict.fromkeys(data, 0)
    if "profile" in data:
        counts["profile"] = 1

    def records():
        for key in data:
            if key != "profile":
                for item in _items(db, site, owner, key, month):
                    yield key, item

    # Beide Durchläufe lesen dieselbe Transaktion. Nur ein Teil liegt im Arbeitsspeicher.
    state = hashlib.sha256(store._dump([1, site, owner, month, list(data), data.get("profile")]).encode())
    for key, item in records():
        counts[key] += 1
        state.update(store._dump([key, item]).encode())
    snapshot = state.hexdigest()
    ensure(part == 1 or snapshot == d["snapshot"],
           "Die Auswahl hat sich geändert. Bitte alle Teile ab Teil 1 neu abrufen.", status=409)

    result = dict(envelope, data=data, counts=counts, snapshot=snapshot, part=1, more=False)
    size = len(store._dump(result).encode())
    ensure(size <= MAX_BYTES, TOO_BIG)
    for key, item in records():
        length = len(store._dump(item).encode())
        if size + length + int(bool(data[key])) > MAX_BYTES:
            if result["part"] == part:
                ensure(any(data.values()), TOO_BIG)
                result["more"] = True
                return result
            result["part"] += 1
            for name in data:
                data[name] = None if name == "profile" else []
            size = len(store._dump(result).encode())
            ensure(size + length <= MAX_BYTES, TOO_BIG)
        size += length + int(bool(data[key]))
        data[key].append(item)
    ensure(result["part"] == part, "Diese Teilnummer liegt außerhalb der Auswahl.")
    return result


def _export(db, ctx, profile, d, envelope):
    store._fields(d, "sections", "confirmed", "month", "part", "snapshot")
    ensure("snapshot" not in d or "part" in d, "Teilnummer fehlt.")
    sections = d.get("sections")
    ensure(d.get("confirmed") is True and type(sections) is list and 0 < len(sections) <= len(SECTIONS)
           and all(type(k) is str and k in SECTIONS for k in sections) and len(set(sections)) == len(sections),
           "Bitte Bereiche auswählen und den Export bestätigen.")
    month = d.get("month")
    if "month" in d:
        ensure("training" in sections and type(month) is str and
               re.fullmatch(r"(?!0000)[0-9]{4}-(0[1-9]|1[0-2])", month),
               "Trainingsmonat im Format JJJJ-MM prüfen.")
        envelope["month"] = month
    data = {k:[] for k in sections}
    if "profile" in data:
        data["profile"] = {k:profile[k] for k in ("name", "email", "birth")}
    if "part" in d:
        result = _part(db, ctx, d, envelope, data)
        audit(db, ctx, "member.exportData", "Datenauswahl erstellt")
        return result
    result = dict(envelope, data=data)
    # Kompaktes UTF-8 wie JSON.stringify. Das Budget beim Lesen prüfen, nie still kürzen.
    size = len(store._dump(result).encode("utf-8"))
    ensure(size <= MAX_BYTES, TOO_BIG)
    for k in sections:
        if k == "profile":
            continue
        for item in _items(db, ctx["site"], ctx["member_id"], k, month):
            size += len(store._dump(item).encode("utf-8")) + int(bool(data[k]))
            ensure(size <= MAX_BYTES, TOO_BIG)
            data[k].append(item)
    audit(db, ctx, "member.exportData", "Datenauswahl erstellt")
    return result


def _deletion(db, ctx, profile, d):
    store._fields(d, "confirmed", "previous", "request_id")
    rid = d.pop("request_id", None)
    ensure(db.in_transaction and type(rid) is str and re.fullmatch(r"[a-zA-Z0-9._:-]{8,100}", rid),
           "Vorgangskennung prüfen.")
    ensure(d.get("confirmed") is True and type(d.get("previous")) is int and d["previous"] >= 0,
           "Bitte die Anfrage prüfen und bestätigen.")
    site, owner = ctx["site"], ctx["member_id"]
    key = store._digest([ctx["user"], owner, rid])
    signature = store._digest(["member.deletion", d])
    receipt = store._get(db, site, "appReceipt", key)
    if receipt:
        ensure(signature == receipt["signature"], "Vorgangskennung bereits anders verwendet.")
        return dict(receipt["answer"], duplicate=True)
    prior = _status(db, ctx)
    ensure(not prior or prior["state"] == "closed", "Ein Antrag ist bereits offen. Bitte aktualisieren.")
    # Ein zweites Gerät hat womöglich noch den Stand vor einem bereits abgeschlossenen Antrag.
    ensure(d["previous"] == (prior["id"] if prior else 0), "Der Stand hat sich geändert. Bitte aktualisieren.")
    answer = member._message(db, ctx, profile, dict(
        topic="other", subject="Löschantrag", body=(
            "Ich beantrage die Löschung meiner persönlichen Daten bei diesem Studio. "
            "Bitte prüft meinen Antrag und teilt mir das Ergebnis über mein App-Postfach mit.")))
    msg = member._own_mail(db, ctx, answer)
    msg["requestType"] = "deletion"
    store._save(db, site, "mail", answer["id"], msg)
    store._save(db, site, "appDeletion", owner, answer["id"])
    answer.update(version=1)
    store._save(db, site, "appReceipt", key, dict(signature=signature, answer=answer))
    audit(db, ctx, "member.deletion", "Antrag " + str(answer["id"]))
    return answer


def handle(db, ctx, op, data):
    owner = ctx.get("member_id")
    ensure(ctx["role"] == "member" and owner, "Nur mit einem Mitgliedskonto verfügbar.",
           code="ACCESS_DENIED", status=403)
    profile = bound(db, ctx, "members", owner)
    d = data.copy()
    ensure(type(d.get("version")) is int and d.pop("version") == 1, "Version der Mitgliederschnittstelle prüfen.")
    if op == "member.deletion":
        return _deletion(db, ctx, profile, d)
    envelope = dict(version=1, site=ctx["site"], at=berlin().isoformat(timespec="seconds"))
    if op == "member.privacy":
        store._fields(d, "reviews", "before")
        if d:
            ensure(d.get("reviews") is True, "Entscheidungen ausdrücklich anfordern.")
            envelope["reviews"] = _member_reviews(db, ctx, d)
        return dict(envelope, counts=_counts(db, ctx["site"], owner), request=_status(db, ctx))
    ensure(op == "member.exportData", "Unbekannter Mitgliedervorgang.", code="OP_UNKNOWN")
    return _export(db, ctx, profile, d, envelope)
