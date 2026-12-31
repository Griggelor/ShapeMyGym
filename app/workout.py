"""Persönliches Trainingsbuch v1 im Manager. Nur Mitgliedsaktionen und Geschäftszeit."""
import json
import re
import unicodedata
from datetime import datetime, timedelta

from . import operations as store
from .common import audit, berlin, bound, ensure

PAGE = 6
MAX_ENTRIES = 60
MAX_EXERCISES = 120


def _integer(value, low, high, field):
    ensure(type(value) is int and low <= value <= high,
           f"Bitte eine ganze Zahl zwischen {low} und {high} angeben.", field=field)
    return value


def _entry(d, number):
    kind = d.get("kind")
    ensure(kind in ("strength", "cardio"), "Bitte Kraft oder Ausdauer wählen.")
    name = store._text(d.get("name"), 48)
    name = " ".join(unicodedata.normalize("NFC", name).split())
    ensure(any(c.isalnum() for c in name) and not any(unicodedata.category(c) == "Cf" for c in name),
           "Bitte den Namen der Übung prüfen.", field="name")
    item = dict(number=number, name=name, kind=kind)
    if kind == "strength":
        store._fields(d, "kind", "name", "reps", "grams")
        item.update(reps=_integer(d.get("reps"), 1, 999, "reps"),
                    grams=_integer(d.get("grams", 0), 0, 999999, "grams"))
    else:
        store._fields(d, "kind", "name", "seconds", "meters")
        item.update(seconds=_integer(d.get("seconds"), 1, 86400, "seconds"),
                    meters=_integer(d.get("meters", 0), 0, 999999, "meters"))
    return item


def _summarize(db, site, member, workout):
    """Pro Übung die letzte abgeschlossene Einheit finden, auch über Seitengrenzen."""
    groups = {}
    for item in workout["entries"]:
        key = store._digest([member, item["kind"], item["name"].casefold()])
        values = groups.setdefault(key, dict(name=item["name"], kind=item["kind"], sets=0))
        values["sets"] += 1
        if item["kind"] == "strength":
            values["reps"] = values.get("reps", 0) + item["reps"]
            values["maxGrams"] = max(values.get("maxGrams", 0), item["grams"])
        else:
            values["seconds"] = values.get("seconds", 0) + item["seconds"]
            values["meters"] = values.get("meters", 0) + item["meters"]
    result = []
    for key, values in groups.items():
        previous = store._get(db, site, "workoutLast", key)
        store._save(db, site, "workoutLast", key,
                    dict(values, id=workout["id"], finished=workout["finished"]))
        result.append(dict(values, previous=previous))
    return result


def _progress(db, site, member, revision, d, now):
    """Berliner Kalendertage. Jede Einheit zählt am Tag ihres Abschlusses."""
    store._fields(d, "days", "exercise")
    days, choice = d.get("days"), d.get("exercise")
    ensure(type(days) is int and days in (7, 28, 84), "Wähle 7, 28 oder 84 Tage.")
    if "exercise" in d:
        ensure(type(choice) is str and re.fullmatch("[a-f0-9]{64}", choice), "Übung erneut wählen.")
    today = now.date()
    start = today - timedelta(days=days - 1)
    earlier = start - timedelta(days=days)
    current = [dict(date=(start + timedelta(days=i)).isoformat(), count=0, elapsed=0)
               for i in range(days)]
    previous = dict(count=0, elapsed=0)
    options, totals = {}, {}
    for session in store._all(db, site, "workoutHistory." + str(member)):
        stamp = datetime.fromisoformat(session["finished"])
        if stamp.date() < earlier or stamp.timestamp() > now.timestamp():
            continue
        if stamp.date() < start:
            previous["count"] += 1
            previous["elapsed"] += session["elapsed"]
            continue
        index = (stamp.date() - start).days
        day = current[index]
        day["count"] += 1
        day["elapsed"] += session["elapsed"]
        for item in session["summary"]:
            key = store._digest([site, member, item["kind"], item["name"].casefold()])
            opt = options.setdefault(key, dict(key=key, kind=item["kind"], name=item["name"],
                                               sessions=0, latest=day["date"]))
            opt["sessions"] += 1
            opt["latest"] = max(opt["latest"], day["date"])
            values = totals.setdefault(key, {})
            point = values.setdefault(index, dict(date=day["date"], count=0, sets=0))
            point["count"] += 1
            point["sets"] += item["sets"]
            if item["kind"] == "strength":
                point["reps"] = point.get("reps", 0) + item["reps"]
                point["maxGrams"] = max(point.get("maxGrams", 0), item["maxGrams"])
            else:
                point["seconds"] = point.get("seconds", 0) + item["seconds"]
                point["meters"] = point.get("meters", 0) + item["meters"]
    ranked = sorted(options.values(), key=lambda o: (o["sessions"], o["latest"]), reverse=True)
    listed = ranked[:MAX_EXERCISES]
    if choice:
        ensure(choice in {o["key"] for o in listed}, "Übung erneut wählen.")
    elif listed:
        choice = listed[0]["key"]
    series = totals.get(choice, {})
    return dict(version=1, revision=revision, at=now.isoformat(timespec="seconds"),
                days=days, daily=current, previous=previous, exercises=listed,
                truncated=len(ranked)>MAX_EXERCISES, selected=choice,
                points=[series[i] for i in sorted(series)])


def _source(db, site, member, number):
    identifier = store._identifier(number)
    source = store._get(db, site, "workoutHistory." + str(member), f"{identifier:020d}")
    ensure(source, "Bitte eine eigene, abgeschlossene Einheit auswählen.")
    return source


def _read(db, site, member, state, d, now):
    store._fields(d, "before", "withTemplate")
    ensure(type(d.get("withTemplate", False)) is bool, "Vorlagenauswahl prüfen.")
    prefix = store._key(site, "workoutHistory." + str(member), "")
    end = prefix + f"{store._identifier(d['before']):020d}" if "before" in d else prefix[:-1] + "/"
    records = db.execute("SELECT value FROM meta WHERE key>=? AND key<? ORDER BY key DESC LIMIT ?",
                         (prefix, end, PAGE + 1)).fetchall()
    history = [json.loads(row[0]) for row in records[:PAGE]]
    active = state["active"]
    if active and d.get("withTemplate") and state.get("template"):
        ref = state["template"]
        source = _source(db, site, member, ref["id"])
        pending = [x for x in source["entries"] if str(x["number"]) not in ref["used"]]
        active["template"] = dict(id=source["id"], finished=source["finished"],
                                  total=len(source["entries"]), pending=pending)
    if active and not active["paused"]:
        active["elapsed"] += max(0, int(now.timestamp()) - state["tick"])
    return dict(version=1, revision=state["revision"], active=active, history=history,
                at=now.isoformat(timespec="seconds"), total=state["total"],
                next=history[-1]["id"] if len(records) > PAGE else None)


def _change(db, site, member, state, d, now):
    step = d.pop("step", None)
    revision = d.pop("revision", None)
    ensure(type(revision) is int and revision == state["revision"],
           "Dein Training hat sich geändert. Bitte aktualisieren und die Auswahl erneut prüfen.")
    epoch = int(now.timestamp())
    stamp = now.isoformat(timespec="seconds")
    current = state["active"]
    if step == "start":
        store._fields(d, "template_id")
        ensure(current is None, "Du hast bereits ein offenes Training.")
        if "template_id" in d:
            source = _source(db, site, member, d["template_id"])
            state["template"] = dict(id=source["id"], used={})
        else:
            state.pop("template", None)
        current = dict(id=store._new_id(db), started=stamp, paused=False, elapsed=0, entries=[])
        state["active"] = current
    else:
        ensure(current and store._identifier(d.pop("id", None)) == current["id"],
               "Bitte das offene Training auswählen.")
        ensure(epoch >= state["tick"] or step == "discard",
               "Die Studiozeit liegt vor der letzten Änderung. Zeit prüfen oder Einheit verwerfen.")
        if not current["paused"]:
            current["elapsed"] += epoch - state["tick"]
        entries = current["entries"]
        if step in ("pause", "resume"):
            store._fields(d)
            ensure(current["paused"] == (step == "resume"), "Pausenstatus prüfen.")
            current["paused"] = step == "pause"
        elif step in ("finish", "discard"):
            store._fields(d, "confirmed")
            ensure(d.get("confirmed") is True, "Bitte deine Auswahl bestätigen.")
            if step == "finish":
                ensure(entries, "Trage vor dem Abschluss mindestens eine Übung ein.")
                current["finished"] = stamp
                current.pop("paused")
                current["summary"] = _summarize(db, site, member, current)
                store._save(db, site, "workoutHistory." + str(member), f"{current['id']:020d}", current)
                state["total"] += 1
            state["active"] = None
            state.pop("template", None)
        elif step in ("add", "edit", "remove"):
            ensure(not current["paused"], "Setze das Training vor einer Änderung fort.")
            if step == "add":
                ensure(len(entries) < MAX_ENTRIES, "Pro Training sind bis zu 60 Einträge möglich.")
                if "suggestion" in d:
                    ref = state.get("template")
                    number = store._identifier(d.pop("suggestion"))
                    ensure(ref and str(number) not in ref["used"], "Vorschlag nicht verfügbar.")
                    source = _source(db, site, member, ref["id"])
                    ensure(any(x["number"] == number and x["kind"] == d.get("kind")
                               for x in source["entries"]), "Vorschlag prüfen.")
                    ref["used"][str(number)] = revision + 1
                entries.append(_entry(d, revision + 1))
            else:
                number = store._identifier(d.pop("number", None))
                index = next((i for i, item in enumerate(entries) if item["number"] == number), None)
                ensure(index is not None, "Bitte den Eintrag erneut auswählen.")
                if step == "remove":
                    store._fields(d, "confirmed")
                    ensure(d.get("confirmed") is True, "Bitte das Entfernen bestätigen.")
                    entries.pop(index)
                    if state.get("template"):
                        ref = state["template"]
                        ref["used"] = {k:v for k,v in ref["used"].items() if v != number}
                else:
                    entries[index] = _entry(d, number)
        else:
            ensure(False, "Unbekannter Trainingsschritt.")
    state.update(tick=epoch, revision=revision + 1)
    store._save(db, site, "workoutState", member, state)
    return dict(version=1, id=current["id"], revision=state["revision"], step=step)


def handle(db, ctx, op, data):
    member = ctx.get("member_id")
    ensure(ctx["role"] == "member" and member, "Nur mit einem Mitgliedskonto verfügbar.",
           code="ACCESS_DENIED", status=403)
    bound(db, ctx, "members", member)
    site = ctx["site"]
    d = data.copy()
    ensure(type(d.get("version")) is int and d.pop("version") == 1, "Version der Mitgliederschnittstelle prüfen.")
    state = store._get(db, site, "workoutState", member) or dict(revision=0, total=0, active=None)
    if op == "member.workout":
        return _read(db, site, member, state, d, berlin())
    if op == "member.progress":
        return _progress(db, site, member, state["revision"], d, berlin())
    ensure(op == "member.logWorkout", "Unbekannter Trainingsvorgang.", code="OP_UNKNOWN")
    rid = d.pop("request_id", None)
    ensure(db.in_transaction and type(rid) is str and re.fullmatch(r"[a-zA-Z0-9._:-]{8,100}", rid),
           "Vorgangskennung prüfen.")
    key = store._digest([ctx["user"], member, rid])
    signature = store._digest([op, d])
    previous = store._get(db, site, "appReceipt", key)
    if previous:
        ensure(signature == previous["signature"], "Vorgangskennung bereits anders verwendet.")
        return dict(previous["answer"], duplicate=True)
    answer = _change(db, site, member, state, d, berlin())
    store._save(db, site, "appReceipt", key, dict(signature=signature, answer=answer))
    audit(db, ctx, op, f"Training {answer['id']} · {answer['step']} · Stand {answer['revision']}")
    return answer
