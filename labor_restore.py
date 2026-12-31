"""Offline-Wiederherstellung und einmalige Übernahme aus dem getrennten Altbestand."""
from contextlib import closing
from pathlib import Path
import hashlib
import json
import os
import secrets
import sqlite3
import tempfile
import zipfile

from app import lab_store as store,providers_state,simulator
from app.common import ensure,SITES,now,AppError
from app.db import ROOT,connect
from restore import lock_database,inspect_database,_check_slot,_check_alone,_schema,_read_only


def validate_and_pause(world):
    w,m,p=store.components(world)
    with tempfile.TemporaryDirectory() as test:
        ref=Path(test)/w.name
        store.init(ref)
        with closing(connect(ref)) as template,closing(connect(w)) as db,db:
            db.execute("PRAGMA trusted_schema=OFF")
            ensure(_schema(db)==_schema(template) and not db.execute("SELECT * FROM pending").fetchone()
                   and db.execute("PRAGMA application_id").fetchone()[0]==store.SIGNATURE
                   and db.execute("PRAGMA user_version").fetchone()[0]==1
                   and db.execute("PRAGMA integrity_check").fetchone()[0]=="ok","Spielwelt unvollständig.")
            db.execute("BEGIN IMMEDIATE")
            store.ready(db)
            for site in SITES:
                data=simulator.world(db,dict(site=site))
                data["config"]["bridge"]=False
                data["revision"]+=1
                simulator.save(db,data)
                key="sim.game2."+site
                game=simulator.read(db,key)
                if game:
                    game["running"]=False
                    simulator.write(db,key,game)
    with closing(sqlite3.connect(m)) as db,db:
        inspect_database(db,"demo")
        _check_slot(db,m)
        db.execute("UPDATE ai_keys SET active=0")
        db.execute("UPDATE ai_cases SET status='expired' WHERE status='pending'")
        db.execute("UPDATE access_tickets SET used=1")
        db.execute("UPDATE access_proofs SET used=1")
        db.execute("UPDATE fin_rules SET automatic=0")
        for site in SITES:
            db.execute("""INSERT INTO audit(created,site,actor,action,detail)
                       VALUES(?,?,'offline','Labor wiederhergestellt','Spiel pausiert, Schnittstellen deaktiviert')""",
                       (now(),site))
    ensure(p.exists(),"Partnerjournal fehlt.")
    with closing(providers_state.open_journal(p)) as peer:
        providers_state.revoke_checkins(peer)


def unpack(src,w):
    names={q.name for q in store.components(w)}
    with zipfile.ZipFile(src) as z:
        ensure(len(z.infolist())==4 and set(z.namelist())==names|{"manifest.json"} and
               all(0<info.file_size<=store.LIMIT for info in z.infolist()) and
               z.getinfo("manifest.json").file_size<2048,"Unbekannter Archivaufbau.")
        meta=json.loads(z.read("manifest.json"))
        ensure(meta["version"]==3 and meta["slot"]==w.stem and set(meta["files"])==names,
               "Andere Version oder falscher Spielstand.")
        for path in store.components(w):
            data=z.read(path.name)
            ensure(hashlib.sha256(data).hexdigest()==meta["files"][path.name],"Prüfsumme weicht ab.")
            path.write_bytes(data)


def migrate(src,w):
    """Übernimmt nur einen unveränderten, geschlossenen 2.0-Spielstand mit passender Kennung."""
    store.init(w)
    _,m,p=store.components(w)
    ensure(src.is_file() and not src.is_symlink() and src.name==w.name,"Altbestand fehlt.")
    with lock_database(src):
        _check_alone(src)
        with closing(_read_only(src)) as old,closing(sqlite3.connect(m)) as new:
            inspect_database(old,"demo")
            _check_slot(old,w)
            old.backup(new)
    with closing(connect(w)) as target,closing(connect(m)) as origin,target,origin:
        origin.execute("BEGIN IMMEDIATE")
        target.execute("BEGIN IMMEDIATE")
        origin.execute("UPDATE meta SET value=? WHERE key='sim.slot'",(m.name,))
        for key,value in origin.execute("SELECT key,value FROM meta WHERE key LIKE 'sim.%' AND key!='sim.slot'").fetchall():
            json.loads(value)
            target.execute("INSERT INTO meta VALUES(?,?)",(key,value))
            origin.execute("DELETE FROM meta WHERE key=?",(key,))
    providers_state.migrate_legacy(p,m)


def install(slot,source,root=ROOT,legacy=False):
    target=store.slot_path(slot,root).absolute()
    src=Path(source).absolute()
    folder=target.parent
    base=folder.parent
    ensure(not folder.is_symlink() and not base.is_symlink() and not src.is_symlink(),
           "Verknüpfungen sind nicht zulässig.")
    base.mkdir(parents=True,exist_ok=True)
    with lock_database(folder), tempfile.TemporaryDirectory(dir=base) as temp:
        stage=Path(temp)/"neu"
        stage.mkdir()
        w=stage/target.name
        if legacy:
            ensure(not folder.exists(),"Diese Nummer wird bereits genutzt. Keine Übernahme.")
            migrate(src,w)
        else:
            ensure(src.is_file() and src.suffix==".zip","Sicherung fehlt.")
            unpack(src,w)
        validate_and_pause(w)
        prior=None
        if folder.exists():
            prior=base/("vorher-"+target.stem+"-"+secrets.token_hex(5))
            os.replace(folder,prior)
        try:
            os.replace(stage,folder)
        except BaseException:
            if prior:os.replace(prior,folder)
            raise
        return prior


def main():
    print("ShapeMyGym · Nur eigene lokale Testsicherungen verwenden. Alle Studiofenster vorher schließen.")
    slot=input("Spielstand 1 bis 9 > ").strip()
    w=store.slot_path(slot)
    legacy=input("Für Übernahme aus Version 2 die Ziffer 2 eingeben, für ZIP einfach Eingabe > ").strip()=="2"
    if legacy:
        print("Eine Kopie der geschlossenen Datei spiel-N.sqlite3 aus Version 2 in daten ablegen.")
        src=ROOT/"daten"/w.name
    else:
        files=sorted((w.parent.parent/"Sicherungen").glob(w.stem+"-*.zip"),reverse=True)
        ensure(files,"Keine Sicherung gefunden. Das eigene ZIP unter daten/Labor3/Sicherungen ablegen.")
        for n,f in enumerate(files):print(n+1,f.name)
        i=int(input("Nummer der Sicherung > "))
        ensure(1<=i<=len(files))
        src=files[i-1]
    if input("Wiederherstellung von "+src.name+" mit JA bestätigen > ").strip()!="JA":
        return
    old=install(slot,src,legacy=legacy)
    print("Erfolgreich. Spiel pausiert, Codes entwertet. Bitte offene Zahlungsfälle prüfen.")
    if old:print("Vorheriger Stand bleibt erhalten unter",old.name)


if __name__=="__main__":
    try:main()
    except AppError as e:raise SystemExit(str(e))
    except Exception:raise SystemExit("Fehler beim Einlesen oder Zurückspielen. Dateien, Rechte und freien Platz prüfen.")
