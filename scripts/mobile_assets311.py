"""Generiert und prüft das lokale Mitgliederpaket aus einer frischen Übungsdatenbank."""
import argparse
from datetime import datetime, timedelta
import json
from pathlib import Path
import re
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.common import sim_time
from app.server import build

TARGETS=("mobile/Vorschau","mobile/android/app/src/main/assets/club","mobile/ios/Club")
CLOCK="2026-12-27T18:20"
CSP=("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
     "connect-src 'none'; frame-src 'none'; object-src 'none'; form-action 'none'; base-uri 'none'")


def sample():
    with tempfile.TemporaryDirectory() as loc,sim_time(CLOCK),build(Path(loc)/"demo.sqlite3") as srv:
        req=srv.service.request
        token=req("","login",dict(login="mitglied"))["session"]
        def api(operation,**d):
            return req(token,"member."+operation,dict(d,version=1,_site="Nord"))
        course=api("home")["courses"][0]
        api("booking",id=course["id"],revision=course["revision"],intent="book",request_id="demo-booking")
        api("message",topic="device",subject="Ergometer",body="Die rechte Pedale wackelt. Könnt ihr sie prüfen?",
            request_id="demo-message")
        revision=0
        def log(step,**d):
            nonlocal revision
            r=api("logWorkout",step=step,revision=revision,request_id=f"demo-training-{revision}",**d)
            revision=r["revision"]
            return r["id"]
        for i,offset in enumerate((58,45,33,26,22,18,14,12,10,6,3,1)):
            stamp=datetime.fromisoformat(CLOCK)-timedelta(days=offset,minutes=45)
            with sim_time(str(stamp)):
                sid=log("start")
                for j in range(3):
                    log("add",id=sid,name="Seilzug",kind="strength",reps=9+i%4-j,grams=18000+i//2*2000)
                log("add",id=sid,name="Ergometer",kind="cardio",seconds=600+i*15,meters=3000+120*i)
            with sim_time(str(stamp+timedelta(minutes=21+i))):
                log("finish",id=sid,confirmed=True)
        workouts={"first":api("workout",withTemplate=True)}
        page=workouts["first"]
        while page["next"]:
            cursor=page["next"]
            page=workouts[str(cursor)]=api("workout",withTemplate=True,before=cursor)
        trends={}
        for days in (7,28,84):
            first=api("progress",days=days)
            series=trends[str(days)]={"first":first}
            for exercise in first["exercises"]:
                key=exercise["key"]
                series[key]=api("progress",days=days,exercise=key)
        return dict(home=api("home"),workouts=workouts,trends=trends)


def assets():
    src=ROOT/"web"
    html=(src/"member.html").read_text(encoding="utf-8")
    html=html.replace('<meta charset="utf-8">','<meta charset="utf-8">\n<meta http-equiv="Content-Security-Policy" content="'+CSP+'">')
    html=html.replace("<body>",'<body data-mobile="1" data-native="1">').replace(
        '<script defer src="/static/shell.js">','<script defer src="/static/demo311.js"></script>\n'
        '<script defer src="/static/native311.js"></script>\n<script defer src="/static/shell.js">')
    html=html.replace('"/static/','"./static/')
    files={"index.html":html.encode()}
    for name in re.findall(r'"\./static/([a-zA-Z0-9.]+)"',html):
        if name=="demo311.js":
            raw=("window.clubSample="+json.dumps(sample(),ensure_ascii=False,sort_keys=True,
                                                 separators=(",",":"))+";\n").encode()
        else:
            raw=(src/name).read_bytes()
        files["static/"+name]=raw
    return files


def sync(check, *, quiet=False):
    files=assets()
    for folder in TARGETS:
        out=ROOT/folder
        unexpected={p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()}-files.keys()
        if unexpected:raise ValueError(f"{folder} enthält Zusatzdateien. Bitte prüfen.")
        for name,expected in files.items():
            dest=out/name
            if check:
                if not dest.is_file() or dest.read_bytes()!=expected:
                    raise ValueError(f"Abweichung in {folder}/{name}")
            else:
                dest.parent.mkdir(parents=True,exist_ok=True)
                dest.write_bytes(expected)
    if not quiet:
        print(len(TARGETS),"App-Verzeichnisse mit je",len(files),"Dateien", "geprüft" if check else "aktualisiert")
    return files


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true",help="Nur vergleichen")
    sync(parser.parse_args().check)
