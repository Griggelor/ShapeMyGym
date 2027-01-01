"""Geführte Schichten. Alle Folgen entstehen aus den normalen Spiel- und Manageraktionen."""
from datetime import datetime
import hashlib
import json
from random import Random

from . import sim_events, sim_life, sim_engine
from .common import TZ, ensure, today

# Dauer und Zeitpunkte sind verstrichene Minuten. Eine Gruppe tritt über fünf Minuten ein.
PLANS = {
    "rush": ("Der erste Ansturm", 120,
             "Die Laufgruppe kommt an. Halte das Training am Laufen, auch wenn ein Gerät ausfällt.",
             ((1,"group",6),(8,"scene","machine"),(11,"mail","device"),
              (18,"group",4),(30,"scene","queue"),(52,"scene","heat"))),
    "gate": ("Der zweite Gast", 75,
             "Ein Gast kommt ohne Scan ins Studio. Kläre die Meldung und prüfe später den Nebeneingang.",
             ((1,"group",3),(6,"scene","tailgate"),(15,"scene","denied"),
              (27,"group",2),(35,"scene","side_entry"),(46,"scene","wrong_site"))),
    "club": ("Kurschaos", 150,
             "Eine neue Gruppe sucht Anschluss. Reagiere auf eine überbuchte Stunde und die erste Beschwerde.",
             ((1,"mail","trial"),(6,"group",7),(16,"scene","overflow"),(20,"scene","community"),
              (32,"group",5),(49,"scene","clean"),(54,"mail","complaint"),(71,"scene","buddy"))),
}


def _blank():
    return dict(revision=0, attempts=0, active=None, history=[])


def _template(code):
    return [dict(offset=t, type=k, kind=v,
                 name=(str(v)+" Gäste" if k=="group" else sim_events.LETTERS[v][0]
                       if k=="mail" else sim_life.SCENES[v].title))
            for t,k,v in PLANS[code][3]]


def _measure(lab):
    state = lab.state
    totals = state.get("season",{}).get("totals",{})
    return {**{k:state["counts"][k] for k in ("visits","granted","denied","errors")},
            **{k:lab.life[k] for k in ("solved","on_time","missed","ratings","replies","reputation")},
            **{k:totals.get(k,0) for k in ("completed","minutes","wait")}}


def _minute(run, state):
    return state["elapsed"]-run["start"]


def _stamp(lab):
    return lab.local().isoformat(timespec="minutes")


def _seeded_plan(lab,code,seed):
    rng = Random(f"shift-1/{lab.site}/{code}/{seed}")
    mix = lab.state["mix"]
    rows = _template(code)
    for row in rows:
        row.update(status="planned")
        if row["type"]=="group":
            members=[]
            for n in range(row["kind"]):
                kind=rng.choices(list(sim_engine.MIX),[mix[k] for k in sim_engine.MIX])[0]
                members.append(dict(offset=row["offset"]+4*n//(row["kind"]-1),kind=kind,
                                    seed=rng.randrange(1<<32),status="planned"))
            row.update(members=members)
    return rows


def _brief(lab,run,status):
    # Keine Namen, Kontakte, fachlichen Kennungen oder Benutzereingaben in der Schichtauswertung.
    result={k:run[k] for k in ("number","code","startAt","dueAt","seed","profile","fingerprint",
                               "decisions","omitted","steps","duration","mode")}
    result.update(status=status, asOf=_stamp(lab), elapsed=_minute(run,lab.state),
                  metrics={k:v-run["baseline"][k] for k,v in _measure(lab).items()})
    return result


def view(lab):
    data=lab.state.get("shifts38") or _blank()
    run=data["active"]
    plans=[]
    for code,(title,minutes,story,actions) in PLANS.items():
        mail=any(row[1]=="mail" for row in actions)
        available=not mail or sim_events.connected(lab)
        plans.append(dict(code=code,title=title,duration=minutes,story=story,steps=_template(code),
                          needsMail=mail,supported=available,
                          fits=lab.state["elapsed"]+minutes<=366*1440))
    return dict(plans=plans,revision=data["revision"],attempts=data["attempts"],
                active=_brief(lab,run,"active") if run else None, history=data["history"])


def deadlines(state):
    run=state.get("shifts38",{}).get("active")
    if not run:
        return []
    start=run["start"]
    times=[start+run["duration"]]
    for step in run["steps"]:
        if step["status"]=="planned":
            times.append(start+step["offset"])
        times.extend(start+m["offset"] for m in step.get("members",()) if m["status"]=="planned")
    return [at for at in times if at>state["elapsed"]]


def _close(lab,status):
    data=lab.state["shifts38"]
    run=data["active"]
    from . import sim_capture
    row=_brief(lab,run,status)
    row["transfer"]=sim_capture.transfer(lab.site,row,run.get("links310"))
    data["history"].insert(0,row)
    del data["history"][8:]
    data.update(revision=data["revision"]+1,active=None)
    lab.emit("series.end",dict(id=run["number"],kind=run["code"],status=status,
                               minutes=_minute(run,lab.state)))


def record(lab,command):
    """Protokolliert nur kurze Aktionscodes aus dem erlaubten Spielmenü."""
    run=lab.state.get("shifts38",{}).get("active")
    if not run or command["cmd"]=="series":
        return
    cmd=command["cmd"]
    if len(run["decisions"])>=60:
        run["omitted"]+=1
        return
    item=dict(offset=_minute(run,lab.state),cmd=cmd)
    for key in {"resolve":("choice","id"), "reply":("choice","id"), "spawn":("kind",),
                "event_fire":("type","kind","delay"), "event_cancel":("seq",),
                "training":("intervention",), "wave":("count",), "build":("action","target"),
                "campaign":("action","code")}.get(cmd,()):
        item[key]=command[key]
    run["decisions"].append(item)


def tick(lab):
    """Nach dem regulären Zeitschritt, nie rekursiv beim Eintritt eines Gasts."""
    state=lab.state
    data=state.get("shifts38")
    if not data or not data["active"]:
        return
    run=data["active"]
    offset=_minute(run,state)
    for step in run["steps"]:
        if step["offset"]>offset:
            break
        if step["status"] not in ("planned","arriving"):
            continue
        if step["type"]=="group":
            for member in step["members"]:
                if member["status"]=="planned" and member["offset"]<=offset:
                    before=state["counts"]["granted"]
                    lab.arrive(kind=member["kind"],seed=member["seed"])
                    member["status"]="granted" if state["counts"]["granted"]>before else "denied"
            step["status"]="arriving" if any(m["status"]=="planned" for m in step["members"]) else "arrived"
        else:
            step["status"]=sim_events.fire_scheduled(lab,step["type"],step["kind"])
            if step["status"]=="opened":
                from . import sim_capture
                sim_capture.remember(run,step,lab.life["cases"],offset)
                lab.sync_training()
        data["revision"]+=1
        lab.emit("series.step",dict(id=run["number"],kind=step["type"],status=step["status"],minutes=offset))
    if offset>=run["duration"]:
        _close(lab,"finished")


def _start(lab,data,body):
    state=lab.state
    seed=body.get("seed")
    code=body.get("code")
    ensure(not data["active"],"Die laufende Serie zuerst beenden.")
    ensure(type(seed) is int and 1<=seed<=999999,"Startwert zwischen 1 und 999999 eingeben.")
    ensure(type(code) is str and code in PLANS,"Schichtserie auswählen.")
    ensure(sim_events.connected(lab) or all(v[1]!="mail" for v in PLANS[code][3]),
           "Diese Serie braucht einen Manager mit Posteingang.")
    duration=PLANS[code][1]
    ensure(state["elapsed"]+duration<=366*1440,"Zu wenig Zeit im laufenden Spieljahr.")
    if not (state["enabled"] or state.get("primed")):
        state.update(at=today()+"T09:00",primed=True)
    data["attempts"]+=1
    data["revision"]+=1
    start=lab.local()
    end=datetime.fromtimestamp(start.timestamp()+60*duration,TZ)
    profile=sim_events.settings(lab)
    # Nur eine Vergleichshilfe für den lokalen Startzustand. Die Datenbanken der
    # Verwaltung und der Partner bleiben außerhalb der Spielwelt.
    prior={k:v for k,v in state.items() if k!="shifts38"}
    encoded=json.dumps([lab.site,prior,lab.world],sort_keys=True,allow_nan=False).encode()
    data["active"]=dict(number=data["attempts"],code=code,start=state["elapsed"],seed=seed,
                        duration=duration,startAt=_stamp(lab),dueAt=end.isoformat(timespec="minutes"),
                        mode=profile["mode"],profile=dict(seed=profile["seed"],visits=profile["visits"],
                            automatic=profile["automatic"],telemetry=profile["telemetry"],
                            counter=profile["counter"],unstaffed=lab.life["unstaffed"]),
                        fingerprint=hashlib.sha256(encoded).hexdigest()[:20],baseline=_measure(lab),
                        steps=_seeded_plan(lab,code,seed),decisions=[],omitted=0,links310=[])
    if "replayProfile" in body:
        data["active"]["replayProfile"]=body["replayProfile"]
    state["shifts38"]=data
    lab.emit("series.start",dict(id=data["attempts"],kind=code,seed=seed,minutes=duration))


def control(lab,body):
    state=lab.state
    data=state.get("shifts38") or _blank()
    act=body.get("action")
    fields={"cmd","action","revision","code"}
    if act=="start" and body.get("replayProfile")=="studio39":
        ensure(not data["attempts"] and not state["elapsed"] and sim_events.settings(lab)["mode"]=="test",
               "Frischer Laborstand erforderlich.")
        fields.add("replayProfile")
    ensure(not state["running"],"Zuerst die Spieluhr pausieren.")
    ensure(act in ("start","next","finish","cancel") and set(body)==(fields|{"seed"} if act=="start" else fields),
           "Aktion und Felder der Schichtserie prüfen.")
    ensure(type(body["revision"]) is int and body["revision"]==data["revision"],
           "Die Serie hat sich geändert. Bitte neu laden.")
    if act=="start":
        _start(lab,data,body)
        return
    run=data["active"]
    ensure(run and run["code"]==body["code"],"Diese Schichtserie läuft nicht mehr.")
    if act=="cancel":
        _close(lab,"cancelled")
        return
    lab.prepare_time()
    offset=_minute(run,state)
    target=run["duration"]
    if act=="next":
        target=next((x["offset"] for x in run["steps"] if x["offset"]>offset),target)
    with lab.clock():
        lab.advance(target-offset)
