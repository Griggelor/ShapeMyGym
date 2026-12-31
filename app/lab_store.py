"""Spielwelt, Wiederanlauf und gemeinsame Sicherung der drei getrennten Bestände."""
from contextlib import closing
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import secrets
import sqlite3
import tempfile
import zipfile
from .common import ensure,SITES,one
from .db import ROOT,connect
from . import simulator

SIGNATURE=1162231891
LIMIT=128*1024*1024

def slot_path(slot,root=ROOT):
    ensure(str(slot) in list("123456789"))
    name="spiel-"+str(slot)
    return root/"daten"/"Labor3"/name/(name+".sqlite3")

def components(path):
    return (path,path.with_suffix(".verwaltung.sqlite3"),path.with_suffix(".partner.sqlite3"))

def init(path,start_day=None):
    path.parent.mkdir(parents=True,exist_ok=True)
    types=[p.exists() for p in components(path)]
    ensure(start_day is None or not types[0],"Ein Startdatum gilt nur für einen neuen Spielstand. Für die Fortsetzung --lab-date weglassen.")
    # Vor der ersten Verbindung kann das Labor neu gestartet werden. Die
    # bestehende Startmarke trägt dann das optionale Testdatum als JJJJMMTT.
    marker=1 if start_day is None else int(start_day.replace("-",""))
    ensure(types[0] or not any(types),"Spielstand unvollständig. Bitte die gemeinsame Sicherung einspielen.")
    ensure(not any(p.is_symlink() for p in components(path)),"Spielstand enthält Verknüpfungen.")
    with closing(connect(path)) as db:
        if types[0]:
            ensure(db.execute("PRAGMA application_id").fetchone()[0]==SIGNATURE and
                   db.execute("PRAGMA user_version").fetchone()[0]==1,
                   "Bitte einen eigenen Spielstand für Version 3 anlegen.")
            ensure(all(types) or (one(db,"SELECT * FROM startup") and not one(db,"SELECT * FROM meta")
                     and not one(db,"SELECT * FROM audit")),"Modul fehlt. Bitte die gemeinsame Sicherung einspielen.")
            row=one(db,"SELECT fresh FROM startup")
            if not row or row["fresh"]==1:return None
            try:
                stamp=str(row["fresh"])
                parsed=datetime.strptime(stamp,"%Y%m%d").date()
                ensure(len(stamp)==8 and 2000<=parsed.year<=2099)
                return parsed.isoformat()
            except ValueError:
                ensure(False,"Das Testdatum im Spielstand ist ungültig.")
        db.executescript(f"""
            BEGIN IMMEDIATE;
            PRAGMA application_id={SIGNATURE};
            PRAGMA user_version=1;
            CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);
            CREATE TABLE audit(id INTEGER PRIMARY KEY,created TEXT,site TEXT,actor TEXT,action TEXT,detail TEXT);
            CREATE TABLE startup(fresh INTEGER);
            INSERT INTO startup VALUES({marker});
            CREATE TABLE pending(tx TEXT PRIMARY KEY,previous INTEGER NOT NULL);
            CREATE TABLE undo(key TEXT PRIMARY KEY,prior TEXT);
            COMMIT;
        """)
        return start_day

def ready(db):
    db.execute("DELETE FROM startup")

def begin(db):
    # Temporäre Trigger erfassen auch den ersten Wert vor INSERT OR REPLACE.
    for event,col in (("INSERT","NEW"),("UPDATE","OLD"),("DELETE","OLD")):
        db.execute(f"""CREATE TEMP TRIGGER IF NOT EXISTS keep_{event} BEFORE {event} ON main.meta
            WHEN EXISTS(SELECT 1 FROM pending) AND NOT EXISTS(SELECT 1 FROM undo WHERE key={col}.key)
            BEGIN INSERT INTO undo VALUES({col}.key,(SELECT value FROM meta WHERE key={col}.key)); END""")
    db.execute("BEGIN IMMEDIATE")
    ensure(not one(db,"SELECT 1 FROM pending"),"Offener Speichervorgang. Spielstand neu starten.")
    tx=secrets.token_hex(16)
    db.execute("INSERT INTO pending SELECT ?,COALESCE(MAX(id),0) FROM audit",(tx,))
    return tx

def dirty(db):
    return bool(one(db,"SELECT 1 FROM undo LIMIT 1") or
                one(db,"SELECT 1 FROM audit WHERE id>(SELECT previous FROM pending) LIMIT 1"))

def recover(db,receipt):
    pending=one(db,"SELECT * FROM pending")
    if not pending:return
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("DELETE FROM pending")
        if pending["tx"]!=receipt:
            db.execute("DELETE FROM meta WHERE key IN (SELECT key FROM undo WHERE prior IS NULL)")
            db.execute("INSERT OR REPLACE INTO meta SELECT key,prior FROM undo WHERE prior IS NOT NULL")
            db.execute("DELETE FROM audit WHERE id>?",(pending["previous"],))
        db.execute("DELETE FROM undo")

def image(db):
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/"snapshot.sqlite3"
        with closing(sqlite3.connect(path)) as out:
            db.backup(out)
            ensure(out.execute("PRAGMA integrity_check").fetchone()[0]=="ok","Sicherung fehlerhaft.")
        ensure(path.stat().st_size<=LIMIT,"Sicherung größer als 128 MiB je Modul.")
        return path.read_bytes()

def backup(path,remote):
    import base64
    with closing(connect(path)) as db:
        data=[image(db)]+[base64.b64decode(blob,validate=True) for blob in remote]
    files={p.name:b for p,b in zip(components(path),data,strict=True)}
    manifest=dict(version=3,slot=path.stem,files={n:hashlib.sha256(b).hexdigest() for n,b in files.items()})
    folder=path.parent.parent/"Sicherungen"
    folder.mkdir(exist_ok=True)
    target=folder/(path.stem+"-"+datetime.now().strftime("%Y%m%d-%H%M%S")+"-"+secrets.token_hex(3)+".zip")
    temp=target.with_suffix(".part")
    try:
        with zipfile.ZipFile(temp,"x",compression=zipfile.ZIP_DEFLATED) as z:
            for n,b in files.items():z.writestr(n,b)
            z.writestr("manifest.json",json.dumps(manifest))
        with zipfile.ZipFile(temp) as z:ensure(z.testzip() is None)
        os.replace(temp,target)
    finally:
        temp.unlink(missing_ok=True)
    return target.name
