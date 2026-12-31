"""Ereignisquellen und lokale Gegenstellen der Spielwelt. Kein lesender Aufruf schreibt."""
from datetime import datetime
import hashlib
import json
from random import Random

from . import sim_build, sim_engine, sim_life, sim_training
from .common import SITES, TZ, ensure, today

FAULTS = ("denied", "lost", "late", "offline", "card_error", "no_contact")
LETTERS = {
    "cancel": ("Kündigung zum nächsten Termin",
               "Bitte kündigen Sie meinen Vertrag zum nächstmöglichen Termin und bestätigen Sie das Ende."),
    "pause": ("Kann mein Vertrag pausieren?",
              "Ich bin nächsten Monat länger verreist. Welche Möglichkeiten für eine Trainingspause habe ich?"),
    "payment": ("Rückfrage zur Abbuchung",
                "Ich kann den letzten Beitrag nicht zuordnen. Bitte prüfen Sie meine Rechnung."),
    "device": ("Laufband 1 ruckelt",
               "Am Gerät run1 hat das Band beim Training kurz geruckelt. Bitte prüfen Sie das vor dem nächsten Einsatz."),
    "complaint": ("Beschwerde über die Umkleide",
                  "Die Umkleide war am Abend sehr schmutzig. Bitte sehen Sie sich das an."),
    "trial": ("Interesse an einem Probetraining",
              "Kann ich zu zweit am Samstag für ein Probetraining vorbeikommen?"),
}
PLAY = ("visits", "seed", "incidentRate", "returnRate", "pilot", "discrepancy", "webhook")
LIFE = ("rate", "automatic", "social", "followRate")
SWITCHES = ("wear", "telemetry", "reviews", "counter")
CATALOG = tuple(sim_life.SCENES)


def connected(game):
    return bool(getattr(game.backend, "operations", False))


def settings(game):
    s, life = game.state, game.life
    cfg = s.get("events36", {})
    return dict(**{k:s[k] for k in PLAY}, **{k:life[k] for k in LIFE},
                mode=cfg.get("mode", "game"), scenes=cfg.get("scenes",list(CATALOG)),
                faults=cfg.get("faults",list(FAULTS)), letters=cfg.get("letters",list(LETTERS)),
                wear=cfg.get("wear",True), counter=cfg.get("counter",False), telemetry=cfg.get("telemetry",False),
                reviews=cfg.get("reviews",True), perDay=cfg.get("perDay",0))


def revision(game):
    # Deckt parallel geänderte Felder aus Spiel- und Schichtregeln ebenfalls ab.
    raw = json.dumps([game.site, game.state.get("profileRev",0), settings(game)],
                     sort_keys=True, separators=(",",":")).encode()
    return hashlib.sha256(raw).hexdigest()[:20]


def _pick(v, allowed):
    ensure(type(v) is list and len(v)<=len(allowed) and all(type(k) is str and k in allowed for k in v)
           and len(set(v))==len(v), "Ereignisliste enthält unbekannte oder doppelte Einträge.")
    return [k for k in allowed if k in v]


def view(game):
    s = game.state
    return dict(settings=settings(game), revision=revision(game), supported=connected(game),
                queue=s.get("eventQueue",[]), receipts=s.get("receipts36",[]), elapsed=s["elapsed"],
                arrivals=sum(ev[1]=="arrival" for ev in s["agenda"]),
                scenes=[dict(kind=k,title=sc.title,group=sc.group,onsite=k in sim_life.ON_SITE,
                             social=k in sim_life.SOCIAL) for k,sc in sim_life.SCENES.items()],
                letters=[dict(kind=k,title=x[0]) for k,x in LETTERS.items()])


def configure(game, body):
    s = game.state
    ensure(not s["running"], "Vor dem Profilwechsel die Spieluhr anhalten.")
    ensure(set(body)=={"cmd","settings","revision","cancelArrivals"} and type(body["cancelArrivals"]) is bool,
           "Ereignisprofil und Umgang mit anstehenden Ankünften prüfen.")
    ensure(revision(game)==body["revision"], "Das Profil wurde verändert. Bitte neu laden.")
    p = body["settings"]
    ensure(type(p) is dict and p.keys()==settings(game).keys() and p["mode"] in ("game","test"),
           "Das vollständige Ereignisprofil auswählen.")
    ensure(type(p["perDay"]) is int and 0<=p["perDay"]<=3 and all(type(p[k]) is bool for k in SWITCHES),
           "Maximal drei automatische Kundenmails am Tag wählen.")
    cfg = {k:p[k] for k in (*SWITCHES,"perDay","mode")}
    cfg.update(scenes=_pick(p["scenes"],CATALOG),faults=_pick(p["faults"],FAULTS),
               letters=_pick(p["letters"],LETTERS))
    ensure(not cfg["perDay"] or cfg["letters"], "Mindestens ein Mailthema auswählen.")
    ensure(connected(game) or not (cfg["telemetry"] or cfg["perDay"] or cfg["counter"]),
           "Für Post und Geräte einen Manager mit Betriebsmodul verbinden.")
    opts = {k:p[k] for k in PLAY}
    sim_engine.validate(opts)
    sim_life.apply(game.life,s,game.world,dict(cmd="settings",settings={k:p[k] for k in LIFE}),game.emit)
    s.update(opts)
    s["events36"]=cfg
    if not cfg["telemetry"]:
        # Nur die lokale Kopplung wird gelöst. Ein echter Sperrvermerk bleibt im Manager erhalten.
        game.life.pop("safetyHolds",None)
        s.pop("observed36",None)
    if body["cancelArrivals"]:
        s["agenda"]=[ev for ev in s["agenda"] if ev[1]!="arrival"]
    s["profileRev"]=s.get("profileRev",0)+1
    game.emit("events.settings",dict(kind=cfg["mode"],count=len(cfg["scenes"]),seed=s["seed"],
                                      visits=s["visits"],automatic=game.life["automatic"]))
    if cfg["telemetry"]:
        telemetry(game,refresh=True)


def _number(s):
    s["eventSeq"]=s.get("eventSeq",0)+1
    return s["eventSeq"]


def _log(game, category, key, status, item=0, source=None):
    s = game.state
    receipt = dict(at=s["at"],type=category,kind=key,status=status,id=item)
    if source:
        receipt["source"]=source
    journal = s.setdefault("receipts36",[])
    journal.insert(0,receipt)
    del journal[40:]
    game.emit("events."+category,dict(kind=key,status=status,id=item))


def _send(game, action, data):
    return game.rpc("dispatch",op="ops."+action,data=data)


def _letter(game, key, seq):
    # Ausschließlich feste Testadressen. Der Manager ermittelt selbst mögliche Treffer.
    sender = ("gast@example.invalid" if key=="trial" else
              f"test{10*SITES.index(game.site)+1+(seq-1)%6}@example.invalid")
    ref=f"studio-{game.site}-{seq}"
    title, text = LETTERS[key]
    response=_send(game,"mail",dict(request_id=ref,message_id=f"<{ref}@example.invalid>",
                                     subject=title,sender=sender,body=text))
    _log(game,"mail",key,"received",response["id"])


def _holds(game):
    devices=_send(game,"devices",{})["devices"]
    ids=sim_build.active(game.state)
    return {d["code"]:("dirty" if d["status"]=="dirty" else "broken")
            for d in devices if d["code"] in ids and d["status"]!="ok"}


def telemetry(game, refresh=False):
    """Überträgt nur Zustandswechsel. Eine Reparatur ist keine Freigabe."""
    s=game.state
    if not s.get("events36",{}).get("telemetry") or not connected(game):
        return
    observed=s.setdefault("observed36",{})
    ids=sim_build.active(s)
    for code in list(observed):
        if code not in ids:
            del observed[code]
    changed=False
    for st in sim_training.view(s,game.world,game.life)["stations"]:
        code, physical=st["id"], st["physical"]
        if observed.get(code)==physical:
            continue
        seq=_number(s)
        receipt=_send(game,"signal",dict(request_id=f"signal-{game.site}-{seq}",
                      code=code,name=st["name"],status=physical,note="Status vom Geräteanschluss"))
        _log(game,"signal",code,physical,receipt["id"])
        observed[code]=physical
        changed=True
    if refresh or changed:
        reflect(game)


def reflect(game):
    if not connected(game):
        return
    holds=_holds(game)
    if holds!=game.life.get("safetyHolds",{}):
        game.life["safetyHolds"]=holds
        sim_training.sync(game.state,game.world,game.life,game.training_event)


def _fire(game, job, scheduled=False):
    category, key = job["type"], job["kind"]
    if category=="mail":
        if not connected(game):
            if scheduled:
                _log(game,"mail",key,"unsupported")
                return "unsupported"
            ensure(False,"Der verbundene Manager hat keinen Posteingang.")
        _letter(game,key,job["seq"])
        return "received"
    if scheduled and (len(game.life["cases"])>=sim_life.MAX_OPEN or
                      (game.life["unstaffed"] and key in sim_life.ON_SITE)):
        _log(game,"scene",key,"blocked")
        return "blocked"
    game.effects(sim_life.apply(game.life,game.state,game.world,dict(cmd="spawn",kind=key),game.emit))
    _log(game,"scene",key,"opened",game.life["cases"][-1]["id"])
    return "opened"


def fire_scheduled(game,category,key):
    return _fire(game,dict(type=category,kind=key,seq=_number(game.state)),True)


def control(game, body):
    s=game.state
    if body["cmd"]=="event_settings":
        configure(game,body)
        return
    if body["cmd"]=="event_cancel":
        ensure(set(body)=={"cmd","seq"} and type(body["seq"]) is int, "Termin prüfen.")
        queue = s.get("eventQueue",[])
        item=next((x for x in queue if x["seq"]==body["seq"]),None)
        ensure(item, "Der Termin liegt nicht mehr in der Zukunft.")
        queue.remove(item)
        _log(game,"schedule",item["kind"],"cancelled",item["seq"],item["type"])
        return
    ensure(set(body)=={"cmd","type","kind","delay"} and body["type"] in ("mail","scene"),
           "Einen Vorfall oder eine Kundenmail wählen.")
    cat,key,n = body["type"],body["kind"],body["delay"]
    ensure(type(n) is int and 0<=n<=10080 and s["elapsed"]+n<=366*1440,
           "Verzögerung zwischen 0 und 10.080 Spielminuten wählen. Spieljahresgrenze beachten.")
    ensure(type(key) is str and key in (LETTERS if cat=="mail" else CATALOG), "Vorlage prüfen.")
    ensure(cat!="mail" or connected(game), "Der verbundene Manager hat keinen Posteingang.")
    ensure(cat!="scene" or not game.life["unstaffed"] or key not in sim_life.ON_SITE,
           "Vor-Ort-Szene im Ferndienst nicht verfügbar.")
    if not (s["enabled"] or s.get("primed")):
        s.update(primed=True,at=today()+"T09:00")
    job=dict(seq=_number(s),type=cat,kind=key,due=s["elapsed"]+n)
    if not n:
        with game.clock():
            _fire(game,job)
        return
    pending=s.setdefault("eventQueue",[])
    ensure(len(pending)<32,"Es sind bereits 32 Ereignisse geplant.")
    job["at"]=datetime.fromtimestamp(game.local().timestamp()+60*n,TZ).isoformat(timespec="minutes")
    pending.append(job)
    pending.sort(key=lambda x:(x["due"],x["seq"]))
    _log(game,"schedule",key,"planned",job["seq"],job["type"])


def tick(game):
    s=game.state
    pending=s.get("eventQueue",[])
    while pending and pending[0]["due"]<=s["elapsed"]:
        _fire(game,pending.pop(0),True)
    p=s.get("events36",{})
    if not p.get("perDay") or not s["elapsed"]:
        return
    # Feste Stunden in Berliner Ortszeit, auch bei Sommerzeitwechsel und Zeitsprüngen.
    if s["at"][11:16] not in ("10:00","14:00","18:00")[:p["perDay"]] or s.get("lastMailAt")==s["at"]:
        return
    s["lastMailAt"]=s["at"]
    key=Random(f"mail/{game.site}/{s['seed']}/{s['at']}").choice(p["letters"])
    _fire(game,dict(type="mail",kind=key,seq=_number(s)),True)

def measure(game,current,delta):
    # Der Zustand gilt bis zum nächsten Ereignis. Auch unberechtigte Personen zählen.
    if not delta or not game.state.get("events36",{}).get("counter") or not connected(game):
        return
    people=len(game.world["inside"])+game.extra()
    capacity=game.world["config"]["capacity"]
    prev=game.readings[-1] if game.readings else None
    if prev and prev["people"]==people and prev["capacity"]==capacity and prev["minutes"]+delta<=1440:
        prev["minutes"]+=delta
    else:
        game.readings.append(dict(start=current.isoformat(timespec="minutes"),
                                  minutes=delta,people=people,capacity=capacity))


def flush(game):
    """Komprimierte Zählintervalle derselben Transaktion an die Verwaltung übergeben."""
    while game.readings:
        group=game.readings[:256]
        from .twin import observe
        for sample in group:observe("meter",sample)
        seq=_number(game.state)
        _send(game,"occupancy",dict(request_id=f"meter-{game.site}-{seq}",samples=group))
        game.emit("events.occupancy",dict(count=len(group),minutes=sum(x["minutes"] for x in group)))
        del game.readings[:256]
