"""Frei wählbare Missionen je Standort. Die Wertung liest nur lokale Spielsummen."""
from datetime import datetime
from .common import TZ, ensure
from . import sim_build


MAX_TIME = 366 * 1440
HISTORY = 12
# Das erste Ziel ist Pflicht. Für jeden weiteren erreichten Wert gibt es einen Stern.
CHAPTERS = {
    "rush": (
        "Feierabendwelle", 180,
        "Heute kommen alle auf einmal. Bring sie durch ihren Trainingsplan.",
        "Starte eine Stoßzeit mit zehn Gästen. Lass etwa 90 Minuten verstreichen und prüfe die Warteschlangen.",
        (("completed", 4, "Trainingspläne abschließen"),
         ("minutes", 240, "Aktive Trainingsminuten"),
         ("completed", 8, "Noch mehr Pläne abschließen"))),
    "care": (
        "Auf Empfang", 90,
        "Übernimm die Schicht, kläre offene Fälle und antworte auf dem Bewertungsboard.",
        "Löse über Ereignisse zwei Vorfälle aus. Reagiere unter Schicht vor der Warnung. Für neue Stimmen brauchst du aktive Bewertungen.",
        (("solved", 2, "Vorfälle klären"),
         ("on_time", 2, "Davon vor der Warnung"),
         ("replies", 1, "Auf dem Board antworten"))),
    "expansion": (
        "Raum für mehr", 480,
        "Vom freien Platz zum beliebten Gerät. Jetzt muss sich der Ausbau im Training bewähren.",
        "Kaufe im Ausbau eine Zusatzstation und plane mehrere Gruppen mit etwas Abstand. Bereits angeschaffte Geräte zählen ebenfalls.",
        (("extra", 3, "Übungen an Zusatzplätzen abschließen"),
         ("completed", 12, "Trainingspläne abschließen"),
         ("extra", 8, "Zusatzplätze intensiv nutzen"))),
    "club": (
        "Treffpunkt Studio", 7 * 1440,
        "Mach aus einzelnen Besuchen eine feste Gewohnheit. Begegnungen stärken die Gemeinschaft.",
        "Aktiviere soziale Effekte. Abos und Firmenfitness fördern die Wiederkehr. Beobachte die Bilanz über mehrere Tage.",
        (("returning", 12, "Folgebesuche an weiteren Trainingstagen"),
         ("activeDays", 5, "Neue aktive Studiotage"),
         ("social", 30, "Kontaktpunkte sammeln"))),
    "legend": (
        "Monat der Meister", 28 * 1440,
        "Halte dein Studio vier Wochen in Schwung. Bleib bei Engpässen und Folgekosten am Ball.",
        "Wähle Spielbetrieb mit mindestens 20 Besuchen pro Tag. Prüfe Geräte, Entwicklung und Rückkehrer nach jeder Woche.",
        (("completed", 220, "Trainingspläne abschließen"),
         ("regulars", 10, "Neue Stammgäste gewinnen"),
         ("margin", 75000, "Spielsaldo nach laufenden Gerätekosten"))),
}
RANKS = ((0, "Neuling"), (3, "Schrittmacher"), (6, "Teamprofi"),
         (9, "Studiostar"), (12, "Champion"), (15, "Legende"))


def _initial():
    return dict(revision=0, attempts=0, best={}, practice={}, active=None, history=[])


def _values(game):
    season = game.get("season", {})
    sums = season.get("totals", {})
    life = game.get("life", {})
    stations = game.get("training", {}).get("stations", {})
    retired = game.get("build", {}).get("archive", {})
    extra = sum(d.get(code, {}).get("used", 0) for d in (stations, retired) for code in sim_build.EXTRA)
    build = sim_build.view(game)
    return dict(completed=sums.get("completed", 0), minutes=sums.get("minutes", 0),
                solved=life.get("solved", 0), on_time=life.get("on_time", 0),
                replies=life.get("replies", 0), extra=extra, returning=sums.get("returning", 0),
                social=sums.get("social", 0), activeDays=season.get("activeDays", 0),
                regulars=season.get("regulars", 0), margin=build["netCent"]-build["operatingCent"])


def _practice(game):
    return game.get("events36", {}).get("mode") == "test"


def _goals(code, values=None):
    rows = []
    for key, target, label in CHAPTERS[code][4]:
        n = values[key] if values else 0
        rows.append(dict(metric=key, target=target, label=label, value=n, done=n>=target,
                         percent=max(0,min(100, n * 100 // target))))
    return rows


def _summary(game, attempt):
    current = _values(game)
    goals = _goals(attempt["code"], {k:v-attempt["baseline"][k] for k,v in current.items()})
    stars = sum(x["done"] for x in goals) if goals[0]["done"] else 0
    return dict(code=attempt["code"], number=attempt["number"], seed=attempt["seed"],
                startAt=attempt["startAt"], dueAt=attempt["dueAt"], practice=attempt["practice"],
                minutes=game["elapsed"]-attempt["start"], left=attempt["due"]-game["elapsed"],
                stars=stars, goals=goals)


def _close(game, data, emit, reason):
    row = _summary(game, data["active"])
    if reason == "abandon":
        row["stars"] = 0
    row.update(reason=reason, endedAt=game["at"])
    records = data["practice" if row["practice"] else "best"]
    row["record"] = row["stars"] > records.get(row["code"], 0)
    if row["record"]:
        records[row["code"]] = row["stars"]
    data["history"].insert(0,row)
    del data["history"][HISTORY:]
    data["active"] = None
    data["revision"] += 1
    emit("campaign.end",dict(id=row["number"],kind=row["code"],minutes=row["minutes"],
                             stars=row["stars"],status=reason,stage="test" if row["practice"] else "game"))


def deadlines(game):
    active = game.get("campaign", {}).get("active")
    return [active["due"]] if active and active["due"] > game["elapsed"] else []


def checkpoint(game, emit):
    """Am Zeitschritt und beim Wechsel des Ereignisprofils, niemals beim Lesen."""
    data = game.get("campaign")
    if not data or not data["active"]:
        return
    active = data["active"]
    if _practice(game) and not active["practice"]:
        active["practice"] = True
        data["revision"] += 1
        emit("campaign.practice",dict(id=active["number"],kind=active["code"]))
    if game["elapsed"] >= active["due"]:
        _close(game, data, emit, "timeout")


def control(game, body, emit):
    ensure(not game["running"], "Für eine Missionsentscheidung zuerst die Spieluhr anhalten.")
    ensure(set(body)=={"cmd","action","code","revision"} and type(body["code"]) is str
           and body["code"] in CHAPTERS and body["action"] in ("start","finish","abandon"),
           "Mission und Aktion auswählen.")
    data = game.get("campaign") or _initial()
    ensure(type(body["revision"]) is int and body["revision"] == data["revision"],
           "Die Mission hat sich geändert. Bitte neu laden.")
    code = body["code"]
    if body["action"] == "start":
        ensure(not data["active"], "Die laufende Mission zuerst beenden.")
        due = game["elapsed"] + CHAPTERS[code][1]
        ensure(due <= MAX_TIME, "Für diese Mission bleibt zu wenig Zeit im Spieljahr.")
        local = datetime.fromisoformat(game["at"]).replace(tzinfo=TZ, fold=game.get("fold",0))
        end = datetime.fromtimestamp(local.timestamp()+CHAPTERS[code][1]*60, TZ)
        data["attempts"] += 1
        data["revision"] += 1
        data["active"] = dict(code=code, number=data["attempts"], seed=game["seed"],
                              start=game["elapsed"], due=due, practice=_practice(game),
                              startAt=local.isoformat(timespec="minutes"),
                              dueAt=end.isoformat(timespec="minutes"), baseline=_values(game))
        game["campaign"] = data
        emit("campaign.start",dict(id=data["attempts"],kind=code,minutes=CHAPTERS[code][1],
                                   stage="test" if _practice(game) else "game",seed=game["seed"]))
    else:
        active = data["active"]
        ensure(active and active["code"] == code, "Diese Mission läuft nicht mehr.")
        if body["action"] == "finish":
            ensure(_summary(game, active)["stars"], "Erst das Hauptziel erreichen.")
        _close(game,data,emit,body["action"])


def view(game):
    data = game.get("campaign") or _initial()
    count = sum(data["best"].values())
    rank = max(n for n, (target, title) in enumerate(RANKS) if target <= count)
    return dict(revision=data["revision"], attempts=data["attempts"], practice=_practice(game),
                stars=count, rank=RANKS[rank][1], more=RANKS[rank+1][0]-count if rank+1<len(RANKS) else 0,
                maxStars=len(CHAPTERS)*3, active=_summary(game,data["active"]) if data["active"] else None,
                history=[dict(row, goals=[g.copy() for g in row["goals"]]) for row in data["history"]],
                chapters=[dict(code=k, title=x[0], duration=x[1], story=x[2], hint=x[3], goals=_goals(k),
                               best=data["best"].get(k,0), testBest=data["practice"].get(k,0),
                               available=game["elapsed"]+x[1]<=MAX_TIME) for k,x in CHAPTERS.items()])
