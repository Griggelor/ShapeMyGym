"""Kursaufträge nach Verlust der Steuerung zwischen Commit und Belegablage."""
from datetime import timedelta
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import server_backup
from app.alarm316 import private_file, private_folder
from app.common import AppError, SITES, berlin, strict_json
from restore import lock_database
from scripts import pgabstand333 as gap, pgausfall332 as failure, pgbeleg334 as proof, pgwechsel330 as switch


class Pending(RuntimeError):
    """Vollständig belegte Absicht ohne bekannten Abschluss."""


def _registration(trial):
    return proof._encode(dict(binding=trial.binding(),key=trial.secret.hex()))


def _load(folder):
    try:
        raw = private_file(folder/"lauf.json")
        doc = strict_json(raw)
        b = doc["binding"]
        trial = proof.Trial(b["system"],switch.pg.Lab(b["run"],b["generation"]),
                            b["starts"],bytes.fromhex(doc["key"]))
        switch._check(_registration(trial)==raw,"Ungültige Laufzuordnung.")
        return trial
    except (OSError,ValueError,TypeError,KeyError,RecursionError,RuntimeError):
        raise RuntimeError("Die private Laufzuordnung fehlt oder ist unvollständig.") from None


def _orders(trial,stage):
    switch._check(type(stage) is int and stage in (1,2),"Unbekannte Auftragsfolge.")
    return tuple((switch._accounts(trial.lab,site)[stage-1],switch._booking(stage-1)) for site in SITES)


def _intent(trial,stage,floor):
    orders = [dict(site=a.site,actor=a.actor,member=a.mid,body=b) for a,b in _orders(trial,stage)]
    data = dict(binding=trial.binding(),stage=stage,floor=floor,orders=orders)
    return proof._encode(dict(data=data,tag=proof._tag(trial,proof._encode(data)).decode("ascii")))


def _read_intent(folder,trial,stage,previous):
    try:
        raw = private_file(folder/f"absicht-{stage}.json",4096)
        floor = strict_json(raw)["data"]["floor"]
        pos = proof._position(floor)
        switch._check(raw==_intent(trial,stage,floor) and
                      (previous is None or pos>=proof._position(previous.mark)),
                      "Absicht passt nicht zum vorherigen Stand.")
        return pos
    except (OSError,ValueError,TypeError,KeyError,RecursionError,RuntimeError):
        raise RuntimeError("Auftragsabsicht fehlt oder weicht ab.") from None


def _expected(trial,stage,previous):
    older = previous.confirmed if previous else ()
    return older+tuple((a.site,b["id"],a.mid,a.actor,b["request_id"],b["intent"],
                        b["revision"]+1,trial.lab.generation) for a,b in _orders(trial,stage))


def _previous(folder,trial,stage):
    if stage==2:
        try:
            return _closed(folder,trial,1)
        except Pending:
            raise RuntimeError("Der erste Abschluss fehlt.") from None


def _closed(folder,trial,stage=2):
    previous = _previous(folder,trial,stage)
    floor = _read_intent(folder,trial,stage,previous)
    try:
        (folder/f"stand-{stage}.json").lstat()
    except FileNotFoundError:
        raise Pending("Auftragsabschluss ungeklärt. Übernahme gesperrt.") from None
    current = proof._pair(folder,trial)[1] if previous else proof._read(folder,trial,1)
    switch._check(proof._position(current.mark)>floor and
                  current.confirmed==_expected(trial,stage,previous),"Abschluss widerspricht der Absicht.")
    return current


def _mark(db):
    return db.execute("SELECT pg_current_wal_flush_lsn()::text").fetchone()[0]


def _finish(folder,trial,stage):
    """Nur die ursprüngliche Quelle darf den offenen Auftrag aufklären. Kein erneutes Buchen."""
    try:
        return _closed(folder,trial,stage)
    except Pending:
        pass
    previous = _previous(folder,trial,stage)
    floor = _read_intent(folder,trial,stage,previous)
    with switch.pg._transaction() as db:
        state = switch._locked(db,trial.lab)
        mark = _mark(db)
        older = tuple(r for r in state.classes.receipts if r[6]<stage)
        switch._check(proof._position(mark)>floor and
                      older==(previous.state.classes.receipts if previous else ()),
                      "Der Ausgangsstand wurde verändert oder die WAL-Position fehlt.")
        proof._save(folder,trial,stage,mark,_expected(trial,stage,previous),state)
    return _closed(folder,trial,stage)


def _submit(folder,trial,stage):
    previous = _previous(folder,trial,stage)
    path = folder/f"absicht-{stage}.json"
    switch._check(not os.path.lexists(path) and not os.path.lexists(folder/f"stand-{stage}.json"),
                  "Vorhandenen Auftrag zuerst klären.")
    # Der Hook liegt direkt hinter dem erfolgreichen Commit der beiden Standorte.
    stop = (lambda:os._exit(76)) if stage==2 else None
    with switch.pg._transaction(stop) as db:
        baseline = switch._locked(db,trial.lab)
        if previous:
            switch._check(baseline==previous.state,"Geänderter Ausgangsstand.")
        else:
            switch._check_history(baseline,0)
        server_backup._publish(path,_intent(trial,stage,_mark(db)))
        _read_intent(folder,trial,stage,previous)
        for account,body in _orders(trial,stage):
            answer = account._submit(db,body)
            switch._check(answer==dict(id=1,intent=body["intent"],revision=stage,version=1),
                          "Die Buchungsantwort weicht von der Absicht ab.")
    switch._check(stage==1,"Abbruch nach Commit ausgeblieben.")
    _finish(folder,trial,stage)


def _refuse(folder,trial,source,target):
    first = _closed(folder,trial,1)
    try:
        _closed(folder,trial)
    except Pending:
        pass
    else:
        raise RuntimeError("Offener Abschluss nach Steuerungsabbruch erwartet.")
    failure._crashed(source)
    switch._owned(target)
    switch._check(switch._identity(target,True)==trial.identity
                  and switch._replay(target)==(True,"not paused",False)
                  and switch._distance(target,first.mark)<=0
                  and switch._read_only(target,trial.lab)==first.state,
                  "Lesekopie entspricht nicht genau dem ersten Abschluss.")
    gap._read_only(target,trial.lab)
    failure._crashed(source)
    switch._check(switch._read_only(target,trial.lab)==first.state,"Die Lesekopie wurde verändert.")


def _worker(phase):
    folder = Path.cwd()
    source = Path(os.environ["SMG_PG_LAB"])
    target = source.parent/"standby"
    switch._check(re.fullmatch(r"/tmp/smg332-[A-Za-z0-9_-]+/source",str(source))
                  and re.fullmatch(r"/tmp/smg342-[A-Za-z0-9_-]+",str(folder)),
                  "Unbekannte Laborzuordnung.")
    private_folder(folder)
    with lock_database(folder/"steuerung"):
        if phase=="ablehnen":
            return _refuse(folder,_load(folder),source,target)
        switch._owned(source)
        identity = switch._identity(source,False)
        if phase=="start":
            switch._check(all(p.name=="steuerung.run" for p in folder.iterdir()),"Lauf bereits begonnen.")
            trial = proof.Trial(identity,switch.pg.Lab.create("admin"),
                                (berlin()+timedelta(days=2)).strftime("%Y-%m-%dT%H:%M"),secrets.token_bytes(32))
            server_backup._publish(folder/"lauf.json",_registration(trial))
            switch.courses.prepare(trial.lab,"admin",[(s,1,trial.starts,1) for s in SITES],
                                   [(s,a.actor,a.mid) for s in SITES for a in switch._accounts(trial.lab,s)])
        trial = _load(folder)
        switch._check(identity==trial.identity,"Unbekannte Laborquelle.")
        if phase in ("start","abbruch"):
            _submit(folder,trial,1 if phase=="start" else 2)
        elif phase=="basis":
            first = _closed(folder,trial,1)
            failure._caught_up(target,trial.lab,identity,first.mark,first.state)
        elif phase=="klaeren":
            _finish(folder,trial,2)
        elif phase=="abgleich":
            proof._recovered(target,trial,_closed(folder,trial))
        else:
            raise RuntimeError("Unbekannte Prüfphase.")


def _child(folder,phase):
    # Keine Zuordnung, Schlüssel oder Quittungen aus dem Arbeitsspeicher der Steuerung übernehmen.
    try:
        proc = subprocess.run([sys.executable,"-B","-X","utf8",str(Path(__file__).resolve()),"--intern",phase],
                              cwd=folder,stdin=subprocess.DEVNULL,capture_output=True,timeout=60)
    except subprocess.TimeoutExpired:
        raise RuntimeError("Zeitlimit der Auftragsprüfung erreicht.") from None
    switch._check(proc.returncode==(76 if phase=="abbruch" else 0) and not proc.stdout,
                  "Auftragsprüfung fehlgeschlagen im Abschnitt "+phase+".")


def _exercise(source,target,stamp):
    identity = switch._identity(source,False)
    with tempfile.TemporaryDirectory(prefix="smg342-",dir="/tmp") as name:
        folder = Path(name)
        _child(folder,"start")
        switch._copy_and_start(source,target)
        copy_stamp = failure._record(target)
        switch._await(lambda:switch._replay(target)==(True,"not paused",True),"WAL-Empfang nicht bereit.")
        with switch.pg._transaction() as db:
            base = db.execute("SELECT pg_create_restore_point('smg342_basis')::text").fetchone()[0]
        switch._await(lambda:switch._distance(target,base)<=0,"Basiskopie unvollständig.")
        _child(folder,"basis")
        gap._halt(target,True,identity,copy_stamp)
        _child(folder,"abbruch")
        proof._interrupt(source,target,identity,stamp,copy_stamp)
        gap._restart(target,True,identity,copy_stamp)
        _child(folder,"ablehnen")
        proof._restart(source,target,identity,stamp)
        _child(folder,"klaeren")
        _child(folder,"abgleich")
    return dict(passed=True,synthetic=True,standorte=len(SITES),generation=1,absichten=2,
                steuerabbruch_nach_commit=True,uebernahme_verweigert=True,
                aufgeklaerte_auftraege=len(SITES),quittungen=2*len(SITES),aufgeholt=True)


def run():
    return failure._fresh(_exercise)


if __name__=="__main__":
    try:
        if len(sys.argv)==3 and sys.argv[1]=="--intern":
            _worker(sys.argv[2])
        elif len(sys.argv)==1:
            print(json.dumps(run(),sort_keys=True))
        else:
            sys.exit("Ohne Argumente im isolierten PostgreSQL-Prüfjob starten.")
    except (RuntimeError,AppError) as error:
        sys.exit(str(error))
    except (OSError,KeyError,TypeError,ValueError,server_backup.BackupError):
        sys.exit("Die private Auftragsprüfung ist nicht verfügbar.")
