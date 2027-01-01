"""Individuelle Besuche, Geräte und Warteschlangen ausschließlich in der Spielwelt.

Die Spieluhr fährt jede nächste Frist an. Beobachten und Neuladen verbrauchen
keinen Zufall. Eine Belegung ist aus dem aktiven Trainingsabschnitt ableitbar.
Es gibt keine zweite Teilnehmerliste und keine zweite Entscheidung über Zutritt.
"""
from hashlib import sha256
from random import Random
from . import simulator, sim_life, sim_season, sim_build
from .common import ensure


STATIONS = sim_build.BASE
ALL_MATS = ("mat1", "mat2", "mat3", "mat4")
CARDIO, STRENGTH, MATS = tuple(STATIONS)[:3], tuple(STATIONS)[3:6], tuple(STATIONS)[6:]
TRAIN = ("train", "course")
PHASES = dict(entry="Am Empfang", change="Umziehen", walk="Auf dem Weg", train="Im Training",
              course="Im Gruppenkurs", wait="Wartet", rest="Verschnaufpause",
              chat="Im Gespräch", leave="Auf dem Heimweg", idle="Manuell gesteuert")
# Bereich, auf den sich eine Beschwerde in der Schicht unmittelbar auswirkt.
AREAS = {kind:scene.zone for kind, scene in sim_life.SCENES.items()}
NEGATIVE = {"machine", "heat", "clean", "locker", "queue", "privacy", "coach",
            "noise", "overflow", "crowd", "shift"}


def _clock(game):
    return int(game["at"][11:13])*60 + int(game["at"][14:16])


def _change(guest, amount, message):
    was = guest["motivation"]
    guest["motivation"] = max(0, min(100, was + amount))
    diff = guest["motivation"] - was
    guest["reason"] = message + (f" ({diff:+d})" if diff else "")


def _guest(game, world, person, life):
    """Fester Charakter je Standort und Mitglied, variabler Termin je Aufenthalt."""
    mid = person["member_id"]
    key = f"{world['site']}/{mid}"
    look = int.from_bytes(sha256(key.encode()).digest()[:4], "big") & 0x7fffffff
    character = Random(key)
    history = sim_season.profile(game, mid)
    visits = history.get("visits", 0)
    rng = Random(f"{key}/{game['seed']}/{person.get('trip', 0)}/{visits}")
    pace = character.choice(("ruhig", "normal", "schnell"))
    patience = character.randint(6, 16)
    run = character.choice(CARDIO[:2])
    strength = character.sample(STRENGTH, 3)
    mat = character.choice(MATS)
    goal, plan = character.choice((
        ("Ausdauer", [run, "bike", strength[0]]),
        ("Kraftaufbau", [*strength, run]),
        ("Beweglichkeit", [mat, "bike", "bells"]),
        ("Ganzkörper", [run, *strength[:2], "bike"]),
        ("Gruppentraining", [mat, run, strength[0]]),
        ("Fit im Alltag", ["bike", *strength[:2]]),
        ("Stabilität", [strength[0], mat, strength[1]]),
    ))
    if visits and rng.randrange(3) == 0:
        plan[-1] = rng.choice([s for s in CARDIO + STRENGTH if s not in plan])
    # Zusätzliche Stationen haben eigene Warteschlangen und Gerätezeiten.
    # Ein freier Parallelplatz kann bereits bei der Planung ausgewählt werden.
    if game.get("build", {}).get("ownership"):
        options = sim_build.active(game)
        places = Random(f"station/{key}/{game['seed']}/{person.get('trip',0)}/{visits}")
        for i, sid in enumerate(plan):
            if sid in CARDIO[:2] and "run3" in options and places.randrange(3)==0:
                plan[i] = "run3"
            elif sid == "bells" and "bells2" in options and places.randrange(2)==0:
                plan[i] = "bells2"
            elif sid in MATS and "mat4" in options and places.randrange(4)==0:
                plan[i] = "mat4"
    lengths = [15 if s in ALL_MATS else rng.randint(8, 15) + (4 if sim_build.ALL[s][1] == "cardio" else 0) for s in plan]
    # Mittags sind kurze Besuche häufiger, Feierabendgäste nehmen sich mehr Zeit.
    hour = _clock(game)//60
    if 11 <= hour < 14 and len(plan) > 2 and rng.randrange(3) != 0:
        plan.pop()
        lengths.pop()
    elif 17 <= hour < 21:
        lengths[-1] += 3
    pause = {"ruhig": 5, "normal": 3, "schnell": 2}[pace]
    change = rng.randint(3, 5)
    stay = 7 + change + sum(lengths) + 2*len(plan) + pause*(len(plan)-1)
    motivation = character.randint(61, 80) + rng.randrange(-4, 5)
    if visits and life.get("social"):
        motivation += (history.get("motivation", 65) - 65)//4
    now = game["elapsed"]
    return dict(member_id=mid, contract_id=person["contract_id"], name=person["name"],
                kind=person.get("kind") or "manual", look=look, goal=goal, plan=plan, index=0,
                phase="entry", zone=person["zone"], station=None, start=game["at"], begin=now,
                since=now, due=now+2, visits=visits, partner=None, trip=person.get("trip"),
                duration=stay, limit=now+stay+patience+8, motivation=motivation,
                lengths=lengths, patience=patience, pace=pace, pause=pause, change=change,
                wait=0, minutes=0, social=0, sessions=0, helped=False, seen=[], auto=True,
                reason="Wieder im Studio" if visits else "Erster Trainingsbesuch")


def _new(game):
    return dict(guests={}, stations={name:dict(used=0, busyMinutes=0) for name in sim_build.active(game)},
                sequence=0)


def deadlines(game):
    """Absolute Fristen. Nie die momentane Minute zurückliefern."""
    state = game.get("training")
    if not state:
        return []
    dates = {g["due"] for g in state["guests"].values() if g["auto"]}
    dates.update(st["until"] for st in state["stations"].values() if "until" in st)
    return sorted(t for t in dates if t > game["elapsed"])


def _block(name, st, life, now, physical=False, sensor=False):
    for case in life.get("cases", ()):
        if ((name == "run1" and case["kind"] == "machine") or
                (not sensor and name in ALL_MATS and case["kind"] == "coach")):
            return "broken", max(0, case["due"]-now), case["id"]
    if st.get("until", 0) > now:
        return st["fault"], st["until"]-now, None
    hold = life.get("safetyHolds", {}).get(name)
    if not physical and hold:
        return hold, 0, None
    return None, 0, None


def _lineup(guests):
    return sorted((g for g in guests if g["phase"] == "wait"), key=lambda g:g["ticket"])


def _match(g, p):
    return g and p and g["trip"] == p.get("trip") and g["contract_id"] == p["contract_id"]


def _old_event(row, person):
    return (person.get("trip") is not None and row[1] in ("move", "locker", "exit")
            and row[2].get("member_id") == person["member_id"]
            and row[2].get("trip") == person["trip"])


def take_over(game, person):
    """Altbesuche laufen bis zur ersten ausdrücklich geänderten Besuchssteuerung weiter."""
    if person.get("trip") is not None:
        game["agenda"] = [row for row in game.get("agenda", ()) if not _old_event(row, person)]


def _public(g, now):
    fields = ("member_id", "contract_id", "name", "kind", "look", "goal", "phase", "zone", "station",
              "duration", "index", "motivation", "visits", "reason", "pace", "auto", "partner",
              "sessions", "social", "helped", "patience", "start")
    result = {k:g[k] for k in fields}
    delta = max(0, now - g["since"])
    result.update(route=[dict(step) for step in g.get("route", ())], phaseMinutes=delta,
                  plan=g["plan"].copy(), elapsed=now-g.get("arrived",g["begin"]), remaining=max(0, g["due"]-now),
                  mood=PHASES[g["phase"]], finishing=bool(g.get("finish")), minutes=g["minutes"]+(delta if g["phase"] in TRAIN else 0),
                  wait=g["wait"]+(delta if g["phase"] == "wait" else 0))
    if g["phase"] == "wait" and g["station"] in ALL_MATS:
        result["mood"] = "Wartet auf Kursbeginn"
    if g["phase"] == "change" and g.get("finish"):
        result["mood"] = "Zurück in der Umkleide"
    return result


def view(game, world, life):
    """Der Browser erhält ausschließlich lesende Projektionen der Simulation."""
    state = game.get("training") or _new(game)
    now = game["elapsed"]
    guests, present = [], []
    for p in world["inside"]:
        g = state["guests"].get(str(p["member_id"]))
        if not _match(g, p):
            g = _guest(game, world, p, life)
            if not p.get("workout"):
                g.update(phase="idle", auto=False, due=now, reason="Manueller Besuch")
        if not g["auto"]:
            g = dict(g, zone=p["zone"])
        present.append(g)
        item = _public(g, now)
        item["legacy"] = not g["auto"] and any(_old_event(row, p) for row in game.get("agenda", ()))
        guests.append(item)
    occupied = {g["station"]:g for g in present if g["phase"] in TRAIN}
    queue = _lineup(present)
    stations = []
    order = sim_build.layout(game)
    for sid, (label, zone) in sim_build.active(game).items():
        station = state["stations"][sid]
        fault, blocked, incident = _block(sid, station, life, now)
        g = occupied.get(sid)
        stations.append(dict(id=sid, name=label, zone=zone, slot=order[zone].index(sid),
                             physical=_block(sid, station, life, now, physical=True, sensor=True)[0] or "ok",
                             hold=life.get("safetyHolds", {}).get(sid), status=fault or ("busy" if g else "free"),
                             member_id=g["member_id"] if g else None, used=station["used"],
                             busyMinutes=station["busyMinutes"]+(now-g["since"] if g else 0),
                             waitMinutes=station.get("waitMinutes", 0) +
                                sum(now-x["since"] for x in queue if x["station"] == sid),
                             blocked=blocked, incident=incident,
                             queue=[x["member_id"] for x in queue if x["station"] == sid]))
    return dict(guests=guests, stations=stations, elapsed=now, at=game["at"])


class _Floor:
    def __init__(self, game, world, life, emit):
        self.game, self.world, self.life, self.emit = game, world, life, emit
        self.now = game["elapsed"]
        run = game.get("shifts38", {}).get("active") or {}
        self.legacy_pause = run.get("replayProfile") == "studio39"
        if "training" not in game:
            game["training"] = _new(game)
        self.state = game["training"]
        self.guests = self.state["guests"]
        self.stations = self.state["stations"]
        self.active = sim_build.active(game)
        self.mats = ALL_MATS if "mat4" in self.active else MATS
        self.people = {str(p["member_id"]):p for p in world["inside"]}

    def occupied(self):
        return {g["station"] for g in self.guests.values() if g["phase"] in TRAIN}

    def unavailable(self, sid):
        return _block(sid, self.stations[sid], self.life, self.now)[0]

    def device(self, g, action, zone=None):
        event = simulator.device_action(self.world, action, dict(member_id=g["member_id"], zone=zone))
        event.update(clock=self.game["at"][11:16], source="Automatik")
        simulator.progress(self.world, event)
        simulator.record(self.world, event)
        self.emit(action, dict(member_id=g["member_id"], contract_id=g["contract_id"], zone=g["zone"]))

    def move(self, g, zone):
        if g["zone"] != zone:
            g["zone"] = zone
            self.device(g, "move", zone)

    def set_phase(self, g, phase, length, sid=None):
        g.pop("sharedPause", None)
        g.update(phase=phase, since=self.now, due=self.now+length, station=sid, partner=None)
        if phase not in ("idle", "leave") and not g.get("finish"):
            g["due"] = min(g["due"], g["limit"])

    def record_phase(self, g):
        elapsed = self.now - g["since"]
        if elapsed and g["phase"] != "idle":
            route = g.setdefault("route", [])
            route.append(dict(phase=g["phase"], station=g["station"], minutes=elapsed,
                              motivation=g["motivation"]))
            del route[:-16]
        return elapsed

    def release(self, g):
        """Zeit genau einmal verbuchen, auch bei manueller Unterbrechung."""
        elapsed = self.record_phase(g)
        if g["phase"] in TRAIN:
            # Bei einer Pause oder einer Unterbrechung zählt die bereits geleistete
            # Gerätezeit. Ein Kurs folgt dagegen immer seinem gemeinsamen Zeitfenster.
            if g["phase"] == "train" and self.now < g["due"]:
                g["lengths"][g["index"]] = g["due"] - self.now
            g["minutes"] += elapsed
            self.stations[g["station"]]["busyMinutes"] += elapsed
        elif g["phase"] == "wait":
            g["wait"] += elapsed
            station = self.stations[g["station"]]
            station["waitMinutes"] = station.get("waitMinutes", 0) + elapsed
        elif g["phase"] == "chat":
            other = self.guests.get(str(g["partner"]))
            if self.legacy_pause and self.life.get("social"):
                # Alte Schichtproben führten die zweite Person bis zum Ende als Ruhepause.
                if other and other["partner"] == g["member_id"]:
                    other.update(phase="rest", partner=None)
                return
            # Das erste Ende schließt beide Abschnitte. Der Rest der Pause
            # behält die bestehende Frist und erhält keinen zweiten Sozialbonus.
            if other and other["phase"] == "chat" and other["partner"] == g["member_id"]:
                self.record_phase(other)
                other.update(phase="rest", since=self.now, partner=None, sharedPause=True)
            g.update(phase="rest", since=self.now, partner=None, sharedPause=True)

    def finish(self, g, reason):
        del self.guests[str(g["member_id"])]
        fields = ("member_id", "contract_id", "name", "kind", "wait", "motivation", "social",
                  "sessions", "minutes", "start")
        self.emit("training.end", dict({k:g[k] for k in fields}, reason=reason, status=reason,
                                       duration=self.now-g["begin"]))

    def checkout(self, g, reason):
        g["finish"] = reason
        self.move(g, "lockers")
        self.set_phase(g, "change", 3)

    def fault(self, sid, kind, minutes):
        self.stations[sid].update(fault=kind, until=self.now+minutes)
        self.emit("training.fault", dict(station=sid, status=kind, minutes=minutes))

    def complete(self, g):
        name = g["station"]
        station = self.stations[name]
        station["used"] += 1
        g["sessions"] += 1
        g["index"] += 1
        _change(g, 4, "Trainingsziel erreicht" if g["index"] == len(g["plan"]) else "Einheit geschafft")
        if (self.life.get("automatic") and self.life.get("rate", 0)
                and self.game.get("events36", {}).get("wear", True)):
            # Verschleiß und Reinigung sind terminiert, keine Würfel je Browserabfrage.
            if name not in self.mats and station["used"] % 31 == 0:
                self.fault(name, "broken", 60)
            elif station["used"] % 9 == 0:
                self.fault(name, "dirty", 15)
        if g["index"] == len(g["plan"]):
            self.checkout(g, "complete")
        else:
            self.set_phase(g, "rest", g["pause"])

    def locker(self, g):
        p = self.people[str(g["member_id"])]
        if not p.get("locker"):
            if sum(bool(x.get("locker")) for x in self.people.values()) < self.world["config"]["lockerCount"]:
                self.device(g, "locker")
                g["zone"] = "lockers"
            else:
                self.move(g, "lockers")
                _change(g, -8, "Kein freier Spind")
        else:
            self.move(g, "lockers")
        self.set_phase(g, "change", g["change"])

    def walk(self, g, alternate=False):
        if g["motivation"] < 25:
            self.checkout(g, "frustrated")
            return
        sid = g["plan"][g["index"]]
        zone = self.active[sid][1]
        taken = self.occupied()
        crowd = {k:0 for k in self.active}
        for other in self.guests.values():
            if other is not g and other["station"]:
                crowd[other["station"]] += 1
        # Bei einer Erweiterung zunächst einen freien, gleichartigen Ersatz wählen.
        if self.active is not STATIONS and (alternate or crowd[sid] or self.unavailable(sid)):
            for twins in (("run1", "run2", "run3"), ("bells", "bells2")):
                if twins[-1] in self.active and sid in twins:
                    free = next((k for k in twins if k != sid and not crowd[k] and not self.unavailable(k)), None)
                    if free:
                        g["plan"][g["index"]] = sid = free
                        alternate = False
                    break
        # Eine bevorzugte Station darf besetzt sein. Wenn schon jemand wartet,
        # greifen Gäste mit geringer Geduld schneller zur Alternative.
        if alternate or self.unavailable(sid) or crowd[sid] >= 1 + (g["patience"] > 9):
            choices = [k for k in self.active if k != sid and not self.unavailable(k)]
            if not choices:
                self.checkout(g, "waiting")
                return
            sid = min(choices, key=lambda k: (crowd[k]+(k in taken), self.active[k][1]!=zone,
                                             k in g["plan"], k))
            g["plan"][g["index"]] = sid
        self.move(g, self.active[sid][1])
        self.set_phase(g, "walk", 2, sid)

    def queue(self, g):
        self.state["sequence"] += 1
        g["ticket"] = self.state["sequence"]
        self.set_phase(g, "wait", g["patience"], g["station"])

    def dispatch(self):
        """FIFO je Gerät. Gruppenkurse beginnen alle 20 Minuten gemeinsam."""
        occupied = self.occupied()
        slot = _clock(self.game) % 20
        for g in _lineup(self.guests.values()):
            sid = g["station"]
            # Ein Wecktermin zum Kursbeginn ist kein Ende der persönlichen Geduld.
            g["due"] = min(g["limit"], g["since"]+g["patience"])
            # Im selben Gruppenkurs sind freie Matten austauschbar. Die
            # Reihenfolge bleibt auch beim Wechsel der Matte erhalten.
            if sid in self.mats and slot <= 2 and (sid in occupied or self.unavailable(sid)):
                sid = next((k for k in self.mats if k not in occupied and not self.unavailable(k)), sid)
                g["plan"][g["index"]] = g["station"] = sid
            if self.unavailable(sid):
                _change(g, -6, "Station außer Betrieb")
                self.release(g)
                self.walk(g, True)
                continue
            if sid in self.mats and slot > 2:
                g["due"] = min(g["due"], self.now + 20-slot)
            elif sid not in occupied:
                waited = self.now - g["since"]
                self.release(g)
                if waited >= 4:
                    _change(g, -min(9, waited//2), "Warten auf einen freien Platz")
                if sid in self.mats:
                    self.set_phase(g, "course", 15-slot, sid)
                else:
                    self.set_phase(g, "train", g["lengths"][g["index"]], sid)
                occupied.add(sid)
                continue
            if g["due"] <= self.now:
                self.release(g)
                _change(g, -9, "Wartezeit überschritten")
                if g["wait"] >= 20:
                    self.checkout(g, "waiting")
                else:
                    self.walk(g, True)


    def tick(self, g):
        """Maximal ein fälliger Abschnitt. Wartende werden gemeinsam zugewiesen."""
        phase, sid = g["phase"], g["station"]
        if not g["auto"]:
            return
        if not g.get("finish") and self.now >= g["limit"]:
            self.release(g)
            _change(g, -6, "Zeitbudget aufgebraucht")
            self.checkout(g, "timeout")
            return
        if phase in TRAIN and self.unavailable(sid):
            self.release(g)
            _change(g, -12, "Training durch Störung unterbrochen")
            self.walk(g, True)
            return
        if phase == "wait" or g["due"] > self.now:
            return
        self.release(g)
        if phase == "entry":
            self.locker(g)
        elif phase == "change" and g.get("finish"):
            if self.people[str(g["member_id"])].get("locker"):
                self.device(g, "locker")
            self.move(g, "desk")
            self.set_phase(g, "leave", 2)
        elif phase in ("change", "rest", "chat"):
            self.walk(g)
        elif phase == "walk":
            self.queue(g)
        elif phase in TRAIN:
            self.complete(g)
        elif phase == "leave":
            self.device(g, "exit")
            del self.people[str(g["member_id"])]
            self.finish(g, g["finish"])

    def influence(self, g):
        """Wirkung je offener Meldung und Person höchstens einmal."""
        if not g["auto"] or g.get("finish"):
            return
        for c in self.life.get("cases", ()):
            if c["kind"] not in NEGATIVE or AREAS[c["kind"]] != g["zone"] or c["id"] in g["seen"]:
                continue
            g["seen"].append(c["id"])
            _change(g, -5, dict(heat="Stickige Luft", clean="Umkleide verschmutzt",
                                noise="Musik zu laut", overflow="Kurs überfüllt",
                                queue="Streit um die Bank", crowd="Andrang am Empfang",
                                machine="Defektes Laufband").get(c["kind"], "Unruhe im Studio"))
        if "crowded" not in g:
            area = g["zone"]
            limit = dict(course=3, weights=4, cardio=4, lockers=6, desk=6)[area]
            if any(sim_build.EXTRA[s][1] == area for s in self.game.get("build", {}).get("ownership", {})):
                limit += 1
            if sum(p["zone"] == area for p in self.world["inside"]) > limit:
                g["crowded"] = True
                _change(g, -5, "Bereich überfüllt")

    def social(self):
        if not self.life.get("social"):
            for g in self.guests.values():
                if g["phase"] == "chat":
                    self.release(g)
            return
        group = [g for g in self.guests.values() if g["phase"] == "course"]
        if len(group) > 1:
            for g in group:
                # Ein zusätzlicher Motivationsimpuls je Person und Kurs.
                if g.get("classDue") != g["due"]:
                    g.update(classDue=g["due"], social=g["social"]+1)
                    _change(g, 4, "Gemeinsam im Kurs")
                    self.emit("training.group", dict(member_id=g["member_id"], count=len(group)))
        waiting = {}
        for g in self.guests.values():
            if g["phase"] != "rest" or g.get("sharedPause") or g["social"] >= 2 or g["due"]-self.now < 2:
                continue
            other = waiting.pop(g["zone"], None)
            if not other:
                waiting[g["zone"]] = g
                continue
            # Eine gemeinsame Pause endet für beide, sobald der erste weitergeht.
            due = min(other["due"], g["due"])
            for a, b in ((g, other), (other, g)):
                if not self.legacy_pause:
                    self.release(a)
                    a["since"] = self.now
                a.update(phase="chat", partner=b["member_id"], due=due, social=a["social"]+1)
                _change(a, 5, "Gemeinsame Trainingspause")
            self.emit("training.chat", dict(member_id=g["member_id"], id=other["member_id"], zone=g["zone"]))

    def sync(self):
        for st in self.stations.values():
            if st.get("until", self.now+1) <= self.now:
                del st["fault"], st["until"]
        for key, g in list(self.guests.items()):
            p = self.people.get(key)
            if not _match(g, p):
                if g.get("manual"):
                    # Manuelle Zutrittsproben haben keinen Trainingserfolg.
                    del self.guests[key]
                else:
                    self.release(g)
                    self.finish(g, "manual")
            elif not p.get("workout") and g["auto"]:
                self.release(g)
                self.set_phase(g, "idle", 0)
                g.update(auto=False, zone=p["zone"], reason="Manuelles Training")
        for key, p in self.people.items():
            if key not in self.guests:
                g = self.guests[key] = _guest(self.game, self.world, p, self.life)
                if not p.get("workout"):
                    self.set_phase(g, "idle", 0)
                    g.update(auto=False, manual=True, reason="Manueller Besuch")
            elif not self.guests[key]["auto"]:
                self.guests[key]["zone"] = p["zone"]
        for g in list(self.guests.values()):
            self.influence(g)
            self.tick(g)
        self.dispatch()
        for g in self.guests.values():
            self.influence(g)
        self.social()

    def station_action(self, op, target):
        ensure(type(target) is str and target in self.active, "Gerät auswählen.")
        st = self.stations[target]
        state, _, case = _block(target, st, self.life, self.now, physical=True)
        ensure(state or not self.life.get("safetyHolds", {}).get(target),
               "Die Station braucht zuerst eine Freigabe in der Verwaltung.")
        ensure(not case, "Bitte zuerst die Meldung in der Schicht klären.")
        if op in ("break", "soil"):
            ensure(not state, "Die Station ist bereits gesperrt.")
            self.fault(target, "broken" if op=="break" else "dirty", 60 if op=="break" else 15)
        else:
            ensure(state == ("broken" if op == "repair" else "dirty"), "Zustand der Station aktualisieren.")
            del st["fault"], st["until"]

    def guest_action(self, op, target):
        key = str(target)
        ensure(type(target) is int and key in self.people, "Eingecheckte Person auswählen.")
        p = self.people[key]
        g = self.guests.get(key)
        if op == "auto":
            ensure(not p.get("workout"), "Der Trainingsplan läuft schon.")
            # Bei Übernahme alter Spielstände keine zweite automatische Abreise einplanen.
            take_over(self.game, p)
            p["workout"] = True
            if g and g.get("manual"):
                # Erst jetzt startet der Trainingsplan mit eigenem Zeitbudget.
                self.guests[key] = dict(_guest(self.game, self.world, p, self.life), arrived=g["begin"])
            elif g:
                g.update(auto=True, zone=p["zone"], reason="Training fortgesetzt")
                if self.now >= g["limit"] or g.get("finish"):
                    self.checkout(g, g.get("finish") or "timeout")
                else:
                    self.walk(g)
            return
        ensure(g and g["auto"] and not g.get("finish"), "Aktiven Trainingsbesuch auswählen.")
        if op == "encourage":
            ensure(not g["helped"], "Für diesen Besuch wurde schon Hilfe angeboten.")
            g["helped"] = True
            _change(g, 11, "Persönliche Unterstützung")
            return
        if op == "rest":
            ensure(g["phase"] in ("train", "course", "wait", "walk"), "Keine Pause notwendig.")
            self.release(g)
            self.set_phase(g, "rest", g["pause"])
            g["reason"] = "Zusätzliche Pause"
        else:
            ensure(g["phase"] not in ("entry", "change"), "Bitte erst das Umziehen abwarten.")
            ensure(any(k != g["plan"][g["index"]] and not self.unavailable(k) for k in self.active),
                   "Keine Alternative verfügbar. Bitte zuerst eine Station freigeben.")
            self.release(g)
            self.walk(g, True)
            g["reason"] = "Alternative vorgeschlagen"


def sync(game, world, life, emit):
    """Mit registrierten Anwesenden abgleichen. Eine Ablehnung erzeugt keinen Gast."""
    if "training" not in game and not world["inside"]:
        return
    _Floor(game, world, life, emit).sync()


def action(game, world, life, emit, op, target):
    """Geprüfte Testleitung und Wiederholungsschutz liegen beim aufrufenden Gateway."""
    ensure(type(op) is str and op in ("break", "soil", "clean", "repair", "encourage", "redirect", "rest", "auto"),
           "Trainingsaktion auswählen.")
    floor = _Floor(game, world, life, emit)
    if op in ("break", "soil", "repair", "clean"):
        floor.station_action(op, target)
    else:
        floor.guest_action(op, target)
    who = dict(member_id=target) if type(target) is int else dict(station=target)
    emit("training.action", dict(op=op, target=target, **who))
    floor.sync()


def decision(game, world, life, emit, kind, care):
    """Ein Gespräch beeinflusst nur die gerade im betreffenden Raum Trainierenden."""
    area = AREAS.get(kind)
    if not area:
        return
    floor = _Floor(game, world, life, emit)
    affected = 0
    for g in floor.guests.values():
        if not g["auto"] or g.get("finish") or g["zone"] != area:
            continue
        affected += 1
        if care:
            _change(g, 9, "Team hat sich Zeit genommen")
            if g["phase"] == "wait":
                # Die vereinbarte Alternative unterstützt Wartende direkt.
                floor.release(g)
                floor.walk(g, True)
        else:
            _change(g, 2, "Schnelle Rückmeldung")
    emit("training.decision", dict(kind=kind, zone=area, count=affected, action="care" if care else "quick"))
