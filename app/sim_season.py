"""Verlauf einer Studiowelt. Ausschließlich Standort-JSON, keine Buchungen oder RPCs.

Ein Besuch zählt bei der Abreise. Die Zeitgruppe und der Stammkundenstatus nutzen
den Tag des Eintritts. Die Tagesbilanz erfasst die Wirkung zum Zeitpunkt des
Abschlusses. Geldwerte sind frei gewählte Spielsätze in Cent.
"""
from datetime import date
from hashlib import sha256

# Wartung und Betreuung, keine Preise aus der Verwaltung.
COST = {"repair": 1500, "clean": 250, "encourage": 100, "redirect": 50, "rest": 50}
BANDS = ((6, "00–06 Uhr"), (12, "06–12 Uhr"), (17, "12–17 Uhr"), (24, "17–24 Uhr"))
TITLES = ("Auftakt", "Im Takt", "Feste Routine", "Stammteam", "Sporttreff", "Stadtfavorit")
MILESTONES = (("completed", 10, "Trainingspläne abschließen"),
              ("minutes", 3000, "Aktive Minuten sammeln"),
              ("regulars", 5, "Gäste an je drei Tagen begrüßen"),
              ("activeDays", 28, "Tage mit Training erreichen"),
              ("won", 12, "Wochenziele erfüllen"))
# Wochenziel = Faktor × Sollbesuche eines Tages, ab Wochenbeginn eingefroren.
WEEKS = (("complete", 3, "Pläne abschließen"),
         ("smooth", 3, "Pläne mit höchstens 3 min Wartezeit abschließen"),
         ("happy", 2, "Trainings mit mindestens 80 Motivation beenden"),
         ("minutes", 100, "Aktive Minuten sammeln"))
MAX_PROFILES = 1800   # 7 Tarifgruppen × 200 im Rückkehrpool plus Reserve
RECENT = 8
HISTORY = 14
EMPTY_PROFILE = dict(visits=0, days=0, motivation=0, lastDay=0, chance=50)


def _sums():
    return dict(total=0, completed=0, minutes=0, duration=0, wait=0, motivation=0,
                social=0, returning=0, valueCent=0, costCent=0)


def _week(game, day):
    number = (day - 1) // 7 + 1
    goal, factor, title = WEEKS[(number - 1) % len(WEEKS)]
    return dict(number=number, key=goal, title=f"Woche {number} · {title}", current=0,
                target=max(1, game.get("visits", 20)) * factor)


def _new(game):
    day = game["day"]
    return dict(first=day, today=game["at"][:10], totals=_sums(), regulars=0, activeDays=0, won=0,
                history=[dict(_sums(), day=day)], week=_week(game, day), recent=[],
                bands=[_sums() for _ in BANDS], members={}, archive={}, unlocked=[])


def _number(total, count):
    return (total + count // 2) // count if count else 0


def _result(row):
    n = row["total"]
    return dict(total=n, minutes=row["minutes"], returning=row["returning"],
                completed=row["completed"], avgWait=_number(row["wait"], n),
                avgDuration=_number(row["duration"], n),
                motivation=_number(row["motivation"], n),
                returnRate=_number(row["returning"] * 100, n), social=row["social"],
                valueCent=row["valueCent"], costCent=row["costCent"],
                netCent=row["valueCent"] - row["costCent"])


def daily(game, emit):
    """Eröffnet genau einen Tag. Mehrfachaufruf in derselben Spielminute ist neutral."""
    if "season" not in game:
        game["season"] = _new(game)
    season = game["season"]
    history = season["history"]
    while history[-1]["day"] < game["day"]:
        old = history[-1]
        day = old["day"] + 1
        emit("season.day", dict(day=old["day"], count=old["total"], minutes=old["minutes"],
                                netCent=old["valueCent"] - old["costCent"]))
        season["today"] = game["at"][:10]
        history.append(dict(_sums(), day=day))
        del history[:-HISTORY]
        if (day - 1) % 7 == 0:
            season["week"] = _week(game, day)
    return season


def profile(game, member_id):
    """Kleine Kopie der Vorgeschichte für das nächste Training."""
    season = game.get("season", {})
    key = str(member_id)
    active = season.get("members", {}).get(key)
    if active:
        return {k: active[k] for k in EMPTY_PROFILE}
    record = season.get("archive", {}).get(key)
    if record:
        visits, days, last, motivation, chance = record
        return dict(visits=visits, days=days, lastDay=last, motivation=motivation, chance=chance)
    return dict(EMPTY_PROFILE)


def _favorites(season):
    # Die stabilen Nummern entscheiden bei Gleichstand auch nach JSON-Rückspiel.
    return sorted((p for p in season["members"].values() if p["days"]),
                  key=lambda p: (-p["days"], -p["visits"], -p["lastDay"], p["member_id"]))[:6]


def _trim(game, season):
    """Alte Kurzzeitgäste nur noch numerisch zählen. Keine weiteren Namenslisten."""
    members = season["members"]
    if len(members) <= MAX_PROFILES:
        return
    keep = {cid for group in game.get("pool", {}).values() for cid in group}
    leaders = {str(p["member_id"]) for p in _favorites(season)}
    for key in sorted(members, key=lambda k: (members[k]["lastDay"], members[k]["visits"], int(k))):
        p = members[key]
        if key in leaders or p["contract_id"] in keep:
            continue
        season["archive"][key] = [p[k] for k in ("visits", "days", "lastDay", "motivation", "chance")]
        del members[key]
        if len(members) <= MAX_PROFILES - 128:
            break


def prefer(game, ids):
    """Nur die Reihenfolge der bereits gemischten Kandidaten beeinflussen.

    Ein Index von 50 ist neutral. Gute bzw. schlechte Erfahrungen verschieben
    die Position um bis zu zehn Plätze. Die Verwaltung prüft die Berechtigung.
    """
    if not game.get("life", {}).get("social") or len(ids) < 2:
        return list(ids)
    wanted = set(ids)
    weights = {p["contract_id"]: p["chance"]
               for p in game.get("season", {}).get("members", {}).values()
               if p["contract_id"] in wanted}
    ranked = sorted(enumerate(ids), key=lambda it: it[0] * 5 + 50 - weights.get(it[1], 50))
    return [cid for _, cid in ranked]


def expense(game, op, target, emit):
    """Erst nach erfolgreichem, wiederholungssicherem Spielbefehl aufrufen."""
    cost = COST.get(op, 0)
    if not cost:
        return 0
    season = daily(game, emit)
    season["totals"]["costCent"] += cost
    season["history"][-1]["costCent"] += cost
    who = dict(member_id=target) if type(target) is int else dict(station=target)
    emit("season.cost", dict(day=game["day"], op=op, costCent=cost, **who))
    return cost


def _worth(minutes, motivation, wait, complete):
    # Keine Punkte beim bloßen Durchgehen. Höchstens 5 Euro je Besuch.
    if minutes < 5:
        return 0
    cents = max(0, 10 * min(minutes, 30) + 2 * motivation - 10 * wait)
    return cents if complete else cents // 2


def _impression(data, life):
    """Bewertung und Rückkehrneigung aus dem tatsächlichen Aufenthaltsverlauf."""
    m, wait = data["motivation"], data["wait"]
    score = m - min(25, wait * 2)
    if life.get("social"):
        # Auch eine gute Reaktion auf eine frühere Beschwerde wirkt über den Ruf.
        score += min(8, 3 * data["social"])
        score += max(-12, min(10, (life.get("mood", 75) + life.get("reputation", 70) - 145) // 4))
    if data["reason"] != "complete":
        score -= 20
    score = min(100, max(0, score))
    stars = 1 + sum(score >= bound for bound in (20, 40, 60, 82))
    if data["reason"] == "manual":
        text = "Der Besuch wurde von Hand beendet."
    elif data["reason"] == "waiting" and not wait:
        text = "Es gab keine freie Alternative. Ich musste das Training früher beenden."
        stars = min(stars, 2)
    elif data["reason"] == "waiting" or wait >= 10:
        text = f"Ich habe {wait} Minuten gewartet. Beim nächsten Mal komme ich früher."
        stars = min(stars, 3)
    elif data["reason"] == "frustrated":
        text = "Heute lief es für mich nicht rund. Ich habe das Training abgebrochen."
        stars = min(stars, 2)
    elif data["reason"] != "complete":
        text = "Diese Einheit war kürzer als geplant. Beim nächsten Mal brauche ich mehr Zeit."
        stars = min(stars, 3)
    elif stars <= 2:
        text = "Den Plan habe ich geschafft, aber auf der Fläche habe ich mich nicht wohlgefühlt."
    elif life.get("social") and data["social"]:
        text = "Schön, mit anderen zusammen zu trainieren. Ich freue mich schon aufs Wiedersehen."
    elif wait:
        unit = "Minute" if wait == 1 else "Minuten"
        text = f"Nach {wait} {unit} Wartezeit konnte ich meinen Plan noch vollständig schaffen."
    else:
        text = f"{data['minutes']} Minuten aktiv und kein Anstehen. So macht Training Spaß."
    return score, stars, text


def _milestones(season):
    for key, target, name in MILESTONES:
        num = season[key] if key in season else season["totals"][key]
        yield key, dict(title=name, current=num, target=target, done=num >= target)


def _advance_goals(season, visit, emit):
    goal = season["week"]
    credit = dict(complete=visit["completed"],
                  smooth=int(visit["completed"] and visit["wait"] <= 3),
                  happy=int(visit["minutes"] >= 5 and visit["motivation"] >= 80),
                  minutes=visit["minutes"])[goal["key"]]
    if goal["current"] < goal["target"] <= goal["current"] + credit:
        season["won"] += 1
        emit("season.goal", dict(kind="week", id=goal["number"], count=season["won"]))
    goal["current"] += credit
    for key, item in _milestones(season):
        if item["done"] and key not in season["unlocked"]:
            season["unlocked"].append(key)
            emit("season.goal", dict(kind=key, count=item["current"], stage=len(season["unlocked"]) + 1))


def finish(game, data, emit):
    """Eine Trainingseinheit im selben Spielzug wie den Ausgang abschließen.

    Liefert optional eine Textvorlage für das lokale Bewertungsboard. Der
    Aufrufer übergibt nur einmalig abgeschlossene, registrierte Besuche.
    """
    mid = data["member_id"]
    if mid <= 0:
        return None
    season = daily(game, emit)
    life = game.get("life", {})
    day = game["day"]
    start = data["start"]
    # Um genau 00:00 wird die letzte Minute vor dem Tageswechsel verarbeitet.
    span = (date.fromisoformat(season["today"]) - date.fromisoformat(start[:10])).days
    entry_day = max(1, day - max(0, span))
    key = str(mid)
    prior = profile(game, mid)
    new_day = data["minutes"] > 0 and prior["lastDay"] != entry_day
    visits = prior["visits"] + 1
    days = prior["days"] + int(new_day)
    score, stars, text = _impression(data, life)
    chance = (score + prior["chance"] + 1) // 2 if prior["visits"] else score
    person = dict(member_id=mid, contract_id=data["contract_id"], name=data["name"],
                  visits=visits, days=days, lastDay=entry_day if new_day else prior["lastDay"],
                  motivation=data["motivation"],
                  chance=chance)
    season["archive"].pop(key, None)
    season["members"].pop(key, None)
    season["members"][key] = person
    if days == 3 and new_day:
        season["regulars"] += 1
    _trim(game, season)
    completed = data["reason"] == "complete"
    minutes = data["minutes"]
    value = _worth(minutes, data["motivation"], data["wait"], completed)
    visit = dict(total=1, completed=int(completed), minutes=minutes, wait=data["wait"],
                 duration=data["duration"], motivation=data["motivation"],
                 social=data["social"], returning=int(new_day and days > 1), valueCent=value)
    slot = next(i for i, (limit, _) in enumerate(BANDS) if int(start[11:13]) < limit)
    today = season["history"][-1]
    if minutes > 0 and not today["minutes"]:
        season["activeDays"] += 1
    for group in (season["totals"], today, season["bands"][slot]):
        for field, amount in visit.items():
            group[field] += amount
    season["recent"].insert(0, dict(member_id=mid, name=data["name"], day=day, minutes=minutes,
                                    wait=data["wait"], motivation=data["motivation"],
                                    reason=data["reason"], valueCent=value, text=text))
    del season["recent"][RECENT:]
    emit("season.finish", dict(member_id=mid, contract_id=data["contract_id"], day=day,
                               status=data["reason"], valueCent=value, minutes=minutes,
                               wait=data["wait"], count=days))
    _advance_goals(season, visit, emit)
    # Keine automatische Veröffentlichung bei deaktivierter Automatik oder manuellem Abbruch.
    if not life.get("automatic") or data["reason"] == "manual":
        return None
    # Konstante Chance pro tatsächlichem Besuch, unabhängig von Tickrate und Abfragen.
    token = f"{game['seed']}/{mid}/{visits}/{start}"
    roll = int.from_bytes(sha256(token.encode()).digest()[:4], "big") % 100
    if roll < (55 if stars < 3 else 18):
        return dict(stars=stars, text=text, author=f"Gymgast {mid}")


def view(game):
    """Schreibfreier Auszug. Profile, Archiv und Auswahlregeln bleiben serverseitig."""
    season = game.get("season") or _new(game)
    n = len(season["unlocked"])
    w = season["week"]
    first = dict(title=w["title"], current=w["current"], target=w["target"],
                 done=w["current"] >= w["target"])
    return dict(**_result(season["totals"]), days=game["day"] - season["first"] + 1,
                regulars=season["regulars"], level=1 + n, title=TITLES[n],
                goals=[first] + [item for _, item in _milestones(season)],
                history=[dict(day=row["day"], **_result(row)) for row in season["history"]],
                bands=[dict(label=label, **_result(row)) for (_, label), row in zip(BANDS, season["bands"])],
                favorites=[dict(p) for p in _favorites(season)],
                recent=[dict(p) for p in season["recent"]])
