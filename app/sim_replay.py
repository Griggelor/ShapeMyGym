"""Reproduzierbare Schichtproben. Nur lokale Testwelten, statische Pläne und Menüentscheidungen."""
import hashlib
import json
from pathlib import Path
import re
import tempfile

from . import lab_store, sim_life, sim_shifts
from .common import SITES, AppError, ensure

FORMAT = "studio.replay.1"
DAY = "2026-12-01"
PROFILE = "studio327"
LIMIT = 8192
METRICS = ("visits", "granted", "denied", "errors", "solved", "on_time", "missed", "ratings",
           "replies", "reputation", "completed", "minutes", "wait", "mails", "measured",
           "peopleMinutes", "blocked", "reports", "open")
ERROR = "Ungültige Schichtprobe. Bitte eine unveränderte Datei aus dem Schichtstudio wählen."


def _digest(obj):
    data = json.dumps(obj, allow_nan=False, sort_keys=True, separators=(",", ":")).encode("ascii")
    return hashlib.sha256(data).hexdigest()


def scenes(code):
    return [(t, key) for t, kind, key in sim_shifts.PLANS[code][3] if kind == "scene"]


def draft(code="rush", seed=42, site="Nord", remote=False, strategy="care"):
    ensure(type(code) is str and code in sim_shifts.PLANS and strategy in ("care", "quick", "wait"), ERROR)
    return dict(format=FORMAT, start=dict(site=site, day=DAY, profile=PROFILE, code=code, seed=seed,
                                         remote=remote),
                choices=[dict(minute=t, event=kind, action=strategy) for t, kind in scenes(code)])


def validate(spec, site=None, *, signed=False):
    """Prüft auch Reihenfolge, Fristen, bool statt int und alle Felder der Vergleichswerte."""
    ensure(type(spec) is dict and set(spec) in ({"format","start","choices"},
           {"format","start","choices","expected"}) and spec["format"] == FORMAT, ERROR)
    start, choices = spec["start"], spec["choices"]
    ensure(type(start) is dict and set(start) == {"site","day","profile","code","seed","remote"}
           and start["day"] == DAY and start["profile"] in ("studio39", PROFILE)
           and type(start["code"]) is str and start["code"] in sim_shifts.PLANS
           and type(start["site"]) is str and start["site"] in SITES
           and type(start["seed"]) is int and 1 <= start["seed"] <= 999999
           and type(start["remote"]) is bool, ERROR)
    ensure(site is None or start["site"] == site, "Die Probe gehört zum anderen Standort. Zuerst oben umschalten.")
    code = start["code"]
    events = scenes(code)
    ensure(type(choices) is list and len(choices) == len(events) <= 4, ERROR)
    for (at, kind), choice in zip(events, choices):
        ensure(type(choice) is dict and set(choice) == {"minute","event","action"}
               and choice["event"] == kind and choice["action"] in ("care","quick","wait")
               and type(choice["minute"]) is int and at <= choice["minute"] <
               min(at + sim_life.SCENES[kind].minutes, sim_shifts.PLANS[code][1])
               and (choice["action"] != "wait" or choice["minute"] == at), ERROR)
    if signed or "expected" in spec:
        expected = spec.get("expected")
        ensure(type(expected) is dict and set(expected) == {*METRICS, "base", "timeline"}
               and all(type(expected[k]) is int and abs(expected[k]) <= 1000000 for k in METRICS)
               and all(type(expected[k]) is str and re.fullmatch(r"[a-f0-9]{64}",expected[k])
                       for k in ("base","timeline")), ERROR)
    return spec


def parse(text, site=None):
    """Import nur aus einer begrenzten Textdatei. Keine Verzeichnisse, Datenbanken oder fremden Felder."""
    def unique(pairs):
        obj = dict(pairs)
        ensure(len(obj) == len(pairs), ERROR)
        return obj
    try:
        ensure(type(text) is str and len(text) <= LIMIT and len(text.encode("utf-8")) <= LIMIT, ERROR)
        # Vergleichsdateien enthalten nur ASCII und erreichen eine Schachtelungstiefe von drei.
        ensure(text.isascii() and text.count("{") <= 8 and text.count("[") == 1, ERROR)
        return validate(json.loads(text, object_pairs_hook=unique), site, signed=True)
    except AppError:
        raise
    except (ValueError, RecursionError):
        raise AppError(ERROR) from None


def _frame(snapshot, t, title, scene):
    life, training = snapshot["life"], snapshot["training"]
    # Einzig die synthetischen Darstellungsdaten gehen an die Karte. Keine Namen oder Verträge.
    guests = [{k:g[k] for k in ("member_id","kind","look","phase","motivation","zone","station",
                                 "route","partner","goal","phaseMinutes","remaining","index")}
              for g in training["guests"]]
    cases = [{k:c[k] for k in ("id","zone","detected","title","late","kind","remaining")}
             for c in life["cases"]]
    return dict(minute=t, title=title, event=scene, time=snapshot["game"]["at"][11:16],
                physical=life["physical"], mood=life["mood"], reports=len(life["reports"]),
                granted=snapshot["game"]["counts"]["granted"], solved=life["solved"],
                extras=life["extras"], cases=cases, training=dict(guests=guests, stations=training["stations"]))


def run(spec, world, manager):
    """Gleiche Prüffolge für die lokale Wegwerfwelt und den extern gestarteten HTTP-Vergleich."""
    validate(spec)
    start = spec["start"]
    site, code, remote = start["site"], start["code"], start["remote"]
    duration, plan = sim_shifts.PLANS[code][1], sim_shifts.PLANS[code][3]
    other = next(x for x in SITES if x != site)
    seq = 0

    def send(cmd, **params):
        nonlocal seq
        seq += 1
        return world("sim.play" if cmd == "advance" else "sim.life", _site=site, cmd=cmd,
                     request_id="schichtprobe39-"+str(seq), **params)

    ctrl = world("sim.state", _site=site)
    config = ctrl["events36"]
    ensure(config["supported"] and not ctrl["inside"] and not ctrl["series"]["attempts"]
           and ctrl["game"]["at"].startswith(DAY+"T09:00"), "Frischer Laborstand erforderlich.")
    settings = dict(config["settings"], mode="test", seed=42, visits=0, automatic=False, pilot=False,
                    incidentRate=0, rate=0, followRate=0, returnRate=0, scenes=[], faults=[], wear=False,
                    reviews=True, social=True, letters=[], perDay=0, telemetry=True, counter=True)
    send("event_settings", revision=config["revision"], settings=settings, cancelArrivals=True)
    send("settings", settings=dict(unstaffed=remote, detection="video", signal="normal"))
    legacy = dict(replayProfile="studio39") if start["profile"] == "studio39" else {}
    snap = send("series", action="start", revision=0, seed=start["seed"], code=code, **legacy)
    series = snap["series"]["active"]
    base = _digest([start, settings, series["fingerprint"], series["steps"]])
    frames = [_frame(snap, 0, "Schichtbeginn", "")]
    events = {step["offset"]:step for step in series["steps"]}
    choices = spec["choices"]
    moments = sorted({*events, duration, *(x["minute"] for x in choices),
                      *(t+4 for t,kind,_ in plan if kind == "group"), *range(30,duration,30)})
    options = []
    for t, key in scenes(code):
        scene = sim_life.scene(key, remote)
        options.append(dict(event=key, minute=t, title=scene.title, detail=scene.detail, zone=scene.zone,
                            care=scene.care[1], quick=scene.quick[1], last=min(t+scene.minutes,duration)-1))
    elapsed = 0
    for t in moments:
        snap = send("advance", minutes=t-elapsed)
        elapsed = t
        step = events.get(t)
        key = step["kind"] if step and step["type"]=="scene" else ""
        name = step["name"] if step else "Schichtende" if t == duration else "Training"
        if step and step["type"] == "mail":
            name = "Post · "+name
        frame = _frame(snap, t, name, key)
        frame["actions"] = []
        frames.append(frame)
        for choice in choices:
            if choice["minute"] != t or choice["action"] == "wait":
                continue
            def find_case():
                items = [c for c in snap["life"]["cases"] if c["kind"] == choice["event"]]
                ensure(len(items) == 1, "Geplanter Vorfall fehlt in der Schichtprobe.")
                return items[0]
            case = find_case()
            if not case["detected"]:
                snap = send("inspect")
                frame["actions"].append("Meldung prüfen" if remote else "Rundgang")
                case = find_case()
            action = case["choices"][0 if choice["action"] == "care" else 1]
            snap = send("resolve", id=case["id"], choice=action["id"])
            frame["actions"].append(action["label"])
    row = snap["series"]["history"][0]
    ensure(row["status"] == "finished" and row["elapsed"] == duration and not row["omitted"]
           and not row["metrics"]["errors"], "Schicht konnte nicht vollständig verarbeitet werden.")
    result = manager("ops.analysis", _site=site)["current"]
    ensure(not world("sim.state", _site=other)["series"]["attempts"]
           and not manager("ops.view", _site=other)["mailTotal"], "Standortkontrolle fehlgeschlagen.")
    actual = dict(row["metrics"], base=base, timeline=_digest([row["decisions"],row["steps"],frames]),
                  measured=result["meter"]["measured"], peopleMinutes=result["meter"]["peopleMinutes"],
                  blocked=result["downtime"]["minutes"], mails=result["mail"]["incoming"],
                  reports=len(snap["life"]["reports"]), open=snap["life"]["open"])
    tested = validate(dict(spec, expected=actual), site, signed=True)
    old = spec.get("expected")
    differences = [k for k in actual if old[k]!=actual[k]] if old else []
    return dict(file=tested, expected=old, compared=bool(old), differences=differences, frames=frames,
                options=options, decisions=row["decisions"])


def isolated(site, data):
    """Kein Dateizugriff auf den Bestand des aufrufenden Simulators."""
    from .lab import Gateway
    ensure(set(data) in ({"draft"}, {"document"}), ERROR)
    if "draft" in data:
        spec = validate(data["draft"], site)
        ensure("expected" not in spec, ERROR)
    else:
        spec = parse(data["document"], site)
    with tempfile.TemporaryDirectory(prefix="Schichtstudio-") as folder:
        path = lab_store.slot_path(1, Path(folder))
        lab_store.init(path, DAY)
        lab = Gateway(path, rehearsal=True)
        try:
            token = lab.request("", "login", dict(login="admin"))["session"]
            def request(op, **params):
                return lab.request(token, op, params)
            return run(spec, request, request)
        finally:
            lab.backend.close()
