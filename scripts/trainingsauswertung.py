"""Serienprobe des Trainingsmodells ohne Verwaltung, HTTP, Buchungen oder Nutzerdaten."""
from datetime import datetime
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tests.test_training35 import Studio


def trial(hour, group, intervention):
    start = datetime(2026, 12, 27, hour)
    s = Studio(at=start.isoformat(timespec="minutes"),social=True)
    s.game["seed"] = 42 + group
    s.life.update(automatic=False,rate=0)
    for i in range(10):
        s.arrive(group*10+i+1)
        s.sync()
        s.advance(2)
    before = s.data()
    occupied = [d for d in before["stations"] if d["member_id"] and not d["id"].startswith("mat")]
    if not occupied:
        raise RuntimeError("Kein belegtes Einzelgerät.")
    sid = max(occupied, key=lambda x:len(x["queue"]))["id"]
    if intervention != "normal":
        s.act("break",sid)
    s.advance(5)
    if intervention == "reparatur":
        s.act("repair",sid)
    s.advance(175)
    results = s.endings()
    if s.world["inside"] or len(results)!=10 or len({r["member_id"] for r in results})!=10:
        raise RuntimeError("Unvollständige Besuchsfolge.")
    wait = sum(r["wait"] for r in results)
    minutes = sum(r["minutes"] for r in results)
    if wait!=sum(x["waitMinutes"] for x in s.data()["stations"]):
        raise RuntimeError("Warteminuten inkonsistent.")
    if minutes!=sum(x["busyMinutes"] for x in s.data()["stations"]):
        raise RuntimeError("Gerätezeit inkonsistent.")
    return before, dict(total=len(results), completed=sum(r["reason"]=="complete" for r in results),
                        training=minutes, waiting=wait, motivation=sum(r["motivation"] for r in results))


def run(groups=30):
    variants = ("normal","defekt","reparatur")
    reports = {}
    for hour in (7,12,18,22):
        result = {name:{} for name in variants}
        for group in range(groups):
            reference = None
            for name in variants:
                before, values = trial(hour,group,name)
                if reference is not None and before!=reference:
                    raise RuntimeError("Ausgangslagen der Vergleichsgruppe sind verschieden.")
                reference = before
                for field, value in values.items():
                    result[name][field] = result[name].get(field,0)+value
        reports[str(hour)]=result
    return dict(model="studio.training/3.5", groups=groups, guestsPerGroup=10,
                manager=False, totalsByStartHour=reports)


if __name__=="__main__":
    print(json.dumps(run(),indent=2))
