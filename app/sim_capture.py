"""Übernimmt nur die nachweisbar zur Serie gehörenden Entscheidungen in eine Schichtprobe."""
from . import sim_life, sim_replay
from .common import AppError, ensure


def remember(run, step, cases, offset):
    """Der Zeitpunkt allein reicht bei mehreren Vorfällen derselben Art nicht aus."""
    links = run.get("links310")
    if links is not None and cases and cases[-1]["kind"] == step["kind"]:
        links.append(dict(at=offset, event=step["kind"], case=cases[-1]["id"]))


def _build(site, row, links):
    ensure(row["status"]=="finished", "Nur eine vollständig beendete Schicht lässt sich übernehmen.")
    ensure(links is not None, "Die Zuordnung der Vorfälle fehlt. Bitte eine neue Serie spielen.")
    ensure(not row["omitted"], "Das Protokoll enthält mehr Eingriffe als aufgezeichnet werden konnten.")
    ensure(row["elapsed"]==row["duration"] and all(step["status"] in ("arrived","opened","received")
           for step in row["steps"]), "Mindestens ein Schritt fehlt, war blockiert oder konnte nicht zugestellt werden.")
    code=row["code"]
    draft=sim_replay.draft(code,row["seed"],site,row["profile"]["unstaffed"],"wait")
    planned=sim_replay.scenes(code)
    message="Die erfassten Vorfälle passen nicht eindeutig zum Schichtplan."
    ensure([(s["offset"],s["kind"]) for s in row["steps"] if s["type"]=="scene"]==planned
           and len(links)==len(planned),message)
    by_id={}
    for index,(at,kind) in enumerate(planned):
        link=links[index]
        cid=link["case"]
        ensure(type(cid) is int and cid>0 and cid not in by_id and link["at"]==at and link["event"]==kind,message)
        by_id[cid]=index

    picked=[]
    outside=0
    for action in row["decisions"]:
        if action["cmd"]!="resolve" or action["id"] not in by_id:
            outside+=1
            continue
        index=by_id[action["id"]]
        slot=draft["choices"][index]
        ensure(slot["action"]=="wait", "Ein geplanter Vorfall hat mehrere protokollierte Lösungen.")
        scene=sim_life.scene(slot["event"],draft["start"]["remote"])
        kinds={scene.care[0]:"care",scene.quick[0]:"quick"}
        ensure(action["choice"] in kinds, "Eine protokollierte Entscheidung ist im Schichtstudio nicht verfügbar.")
        slot.update(action=kinds[action["choice"]],minute=action["offset"])
        picked.append((action["offset"],index))
    # Die isolierte Probe entscheidet Gleichstände immer in der Reihenfolge des Plans.
    ensure(picked==sorted(picked), "Eingriffe derselben Minute liegen in anderer Reihenfolge vor als im Plan.")
    sim_replay.validate(draft,site)
    return dict(draft=draft,selected=len(picked),skipped=len(planned)-len(picked),outside=outside)


def transfer(site, row, links):
    """Ein ungeeignetes Protokoll sperrt die Übernahme, niemals den normalen Schichtabschluss."""
    try:
        return _build(site,row,links)
    except AppError as exc:
        return dict(reason=str(exc))
    except (KeyError,IndexError,TypeError,ValueError):
        return dict(reason="Die Aufzeichnung ist unvollständig. Bitte eine neue Serie spielen.")
