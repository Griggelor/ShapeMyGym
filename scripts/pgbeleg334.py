"""Externe Kursbelege bei Ausfall der Quelle und Rückstand der lokalen Lesekopie."""
from dataclasses import dataclass
from datetime import timedelta
import hmac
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
from scripts import pgabstand333 as gap, pgausfall332 as failure, pgwechsel330 as switch


@dataclass(frozen=True)
class Trial:
    identity: str
    lab: switch.pg.Lab
    starts: str
    secret: bytes

    def __post_init__(self):
        switch._check(type(self.identity) is str and re.fullmatch(r"[1-9][0-9]{0,19}",self.identity)
                      and type(self.lab) is switch.pg.Lab and self.lab.generation==1
                      and type(self.secret) is bytes and len(self.secret)==32,
                      "Unbekannter Prüflauf.")
        switch.courses._course("Nord",1,self.starts,1)

    def binding(self):
        return dict(version=1,system=self.identity,run=self.lab.key,
                    generation=self.lab.generation,starts=self.starts)


@dataclass(frozen=True)
class Reference:
    mark: str
    confirmed: tuple
    state: switch.Comparison


def _encode(data):
    return json.dumps(data,sort_keys=True,separators=(",",":"),allow_nan=False).encode("ascii")


def _position(mark):
    switch._check(type(mark) is str and re.fullmatch(r"[A-F0-9]{1,8}/[A-F0-9]{1,8}",mark),
                  "Ungültige WAL-Position.")
    high,low = (int(part,16) for part in mark.split("/"))
    switch._check((high or low) and mark==f"{high:X}/{low:X}","Ungültige WAL-Position.")
    return (high<<32)+low


def _reference(trial,stage,mark,records):
    """Der feste Prüffall kennt je Standort genau einen Kurs und zwei Konten."""
    _position(mark)
    switch._check(type(stage) is int and stage in (1,2) and len(records)==len(SITES)*stage
                  and all(type(r) in (tuple,list) and len(r)==9 for r in records),
                  "Unvollständige Kursbelege.")
    # Empfang in Auftragsfolge, Vergleich in der Sortierung der Datenbank.
    rows = tuple(tuple(r) for r in records)
    switch._check(tuple((r[0],r[6]) for r in rows)==tuple(
        (site,n) for n in range(1,stage+1) for site in SITES),"Falsche Reihenfolge der Kursbelege.")
    ordered = tuple(sorted(rows,key=lambda r:(r[0],r[6])))
    classes = switch.courses.Stand(
        tuple((s,1,trial.starts,1,stage) for s in SITES),
        tuple((s,f"probe{i}",i,True) for s in SITES for i in (1,2)),
        tuple((r[0],r[1],r[2],r[6]) for r in ordered),ordered)
    switch.courses.verify(classes,trial.lab.generation)
    counter = switch.pg.Snapshot(trial.lab.generation,(),tuple((s,0,0) for s in SITES))
    state = switch.Comparison(counter,classes)
    switch._check_history(state,stage)
    return Reference(mark,tuple(r[:-1] for r in rows),state)


def _tag(trial,body):
    return hmac.digest(trial.secret,body,"sha256").hex().encode("ascii")


def _read(folder,trial,stage):
    """Keine Ergänzung fehlender Felder durch den aktuellen Datenbankbestand."""
    try:
        raw = private_file(folder/f"stand-{stage}.json",8192)
        doc = strict_json(raw)
        payload = doc["data"]
        body = _encode(payload)
        switch._check(raw==_encode(doc) and set(doc)=={"data","tag"}
                      and set(payload)=={"binding","stage","wal","orders"}
                      and type(doc["tag"]) is str
                      and hmac.compare_digest(_tag(trial,body),doc["tag"].encode("ascii"))
                      and _encode(payload["binding"])==_encode(trial.binding())
                      and type(payload["stage"]) is int and payload["stage"]==stage,
                      "Belegreferenz gehört nicht zum erwarteten Stand.")
        return _reference(trial,stage,payload["wal"],payload["orders"])
    except (OSError,ValueError,TypeError,KeyError,RecursionError,RuntimeError):
        raise RuntimeError("Private Belegreferenz fehlt oder ist unvollständig.") from None


def _pair(folder,trial):
    first,final = (_read(folder,trial,stage) for stage in (1,2))
    switch._check(_position(first.mark)<_position(final.mark)
                  and first.state.classes.receipts==tuple(r for r in final.state.classes.receipts if r[6]==1),
                  "Zweiter Belegstand setzt den ersten nicht fort.")
    return first,final


def _save(folder,trial,stage,mark,confirmed,state):
    private_folder(folder)
    rows = tuple(sorted(state.classes.receipts,key=lambda r:(r[6],r[0])))
    evidence = _reference(trial,stage,mark,rows)
    switch._check(evidence.state==state and evidence.confirmed==confirmed,
                  "Empfangene Antworten und Datenbank stimmen nicht überein.")
    payload = dict(binding=trial.binding(),stage=stage,wal=mark,orders=rows)
    raw = _encode(dict(data=payload,tag=_tag(trial,_encode(payload)).decode("ascii")))
    # Exklusive Veröffentlichung mit synchronisiertem Datei- und Ordnerinhalt.
    server_backup._publish(folder/f"stand-{stage}.json",raw)


def _book(folder,trial,stage):
    confirmed = ()
    if stage==2:
        first = _read(folder,trial,1)
        switch._check(switch._snapshot(trial.lab)==first.state,"Abweichender Ausgangsstand.")
        confirmed = first.confirmed
    confirmed += gap._confirm(trial.lab,stage-1)
    with switch.pg._transaction() as db:
        state = switch._locked(db,trial.lab)
        mark = db.execute("SELECT pg_current_wal_flush_lsn()::text").fetchone()[0]
    _save(folder,trial,stage,mark,confirmed,state)
    # Kein regulärer Interpreterabschluss, kein Rücktransport der Quittungen.
    os._exit(73+stage)


def _refuse(source,target,trial,first,final):
    failure._crashed(source)
    switch._owned(target)
    switch._check(switch._identity(target,True)==trial.identity
                  and switch._replay(target)==(True,"not paused",False),
                  "Die alte Kopie hat die falsche Herkunft oder Rolle.")
    actual = switch._read_only(target,trial.lab)
    distance = switch._distance(target,final.mark)
    try:
        gap._check_data(distance,actual,final.state,final.confirmed)
    except gap.Incomplete as refusal:
        switch._check(distance>0 and actual==first.state and refusal.missing==final.confirmed[2:],
                      "Rückstand und fehlende Kursquittungen widersprechen sich.")
    else:
        raise RuntimeError("Die veraltete Kopie wurde nicht abgewiesen.")
    gap._read_only(target,trial.lab)
    failure._crashed(source)
    switch._check(switch._read_only(target,trial.lab)==first.state,"Kopie wurde verändert.")
    return distance


def _recovered(target,trial,final):
    lab = trial.lab
    switch._check(switch._snapshot(lab)==final.state,"Quelle hat bestätigte Daten verloren.")
    switch._await(lambda:switch._replay(target)==(True,"not paused",True)
                  and switch._distance(target,final.mark)<=0,"WAL nicht aufgeholt.")
    gap._check_data(switch._distance(target,final.mark),switch._read_only(target,lab),
                    final.state,final.confirmed)
    for site in SITES:
        first,second = switch._accounts(lab,site)
        switch._submit_course(first,0,repeat=True)
        switch._submit_course(second,1,repeat=True)
        switch._positions(first,second,2)
    switch._check(switch._snapshot(lab)==final.state,"Wiederholungen haben den Bestand verändert.")
    failure._caught_up(target,lab,trial.identity,final.mark,final.state)


def _worker():
    request = strict_json(sys.stdin.buffer.read(2048))
    phase = request["phase"]
    scope = request["binding"]
    trial = Trial(scope["system"],switch.pg.Lab(scope["run"],scope["generation"]),
                  scope["starts"],bytes.fromhex(request["key"]))
    folder = Path.cwd()
    if phase=="lesen":
        _pair(folder,trial)
        return
    source = Path(os.environ["SMG_PG_LAB"])
    target = source.parent/"standby"
    switch._check(re.fullmatch(r"/tmp/smg332-[A-Za-z0-9_-]+/source",str(source))
                  and re.fullmatch(r"/tmp/smg334-[A-Za-z0-9_-]+",str(folder)),
                  "Unbekannte Laborzuordnung.")
    private_folder(folder)
    if phase=="ablehnen":
        print(_refuse(source,target,trial,*_pair(folder,trial)))
        return
    switch._owned(source)
    switch._check(switch._identity(source,False)==trial.identity,"Unbekannte Laborquelle.")
    if phase in ("buchen","warten"):
        _book(folder,trial,1 if phase=="buchen" else 2)
    elif phase=="basis":
        first = _read(folder,trial,1)
        failure._caught_up(target,trial.lab,trial.identity,first.mark,first.state)
    elif phase=="abgleich":
        _recovered(target,trial,_pair(folder,trial)[1])
    else:
        raise RuntimeError("Unbekannte Prüfphase.")


def _child(folder,trial,phase):
    payload = _encode(dict(phase=phase,binding=trial.binding(),key=trial.secret.hex()))
    try:
        proc = subprocess.run([sys.executable,"-B","-X","utf8",str(Path(__file__).resolve()),"--intern"],
                              input=payload,cwd=folder,capture_output=True,timeout=60)
    except subprocess.TimeoutExpired:
        raise RuntimeError("Zeitlimit der Belegprüfung erreicht.") from None
    switch._check(proc.returncode=={"buchen":74,"warten":75}.get(phase,0),
                  "Belegprüfung fehlgeschlagen im Abschnitt "+phase+".")
    if phase=="ablehnen":
        switch._check(re.fullmatch(rb"[1-9][0-9]{0,19}\s*",proc.stdout),"Ungültige Rückstandsmessung.")
        return int(proc.stdout)
    switch._check(not proc.stdout,"Unerwartete Ausgabe des Prüfprozesses.")


def _interrupt(source,target,identity,stamp,copy_stamp):
    gap._offline(target,True,identity,copy_stamp)
    switch._check(switch.pg._labor()==source and switch._identity(source,False)==identity,
                  "Die aktive Laborquelle hat sich geändert.")
    switch._owned(source)
    switch._check((source/"pgwechsel330.start").read_bytes()==stamp,"Startnachweis abweichend.")
    switch._tool("pg_ctl","-D",source/"data","-m","immediate","-t","45","-w","stop")
    failure._crashed(source)


def _restart(source,target,identity,stamp):
    private_folder(source)
    switch._owned(target)
    switch._check(switch._identity(target,True)==identity,"Die Kopie hat ihre Rolle geändert.")
    failure._crashed(source)
    data = source/"data"
    marker = source/"pgwechsel330.start"
    report = switch._tool("pg_controldata",data)
    ids = [row.partition(b":")[2].strip() for row in report.splitlines()
           if row.startswith(b"Database system identifier:")]
    switch._check(str(source)==os.environ["SMG_PG_LAB"] and source.resolve()==source
                  and target==source.parent/"standby" and ids==[identity.encode("ascii")]
                  and not marker.is_symlink() and marker.read_bytes()==stamp and data.resolve()==data
                  and len(stamp.splitlines())==3 and stamp.splitlines()[1]==os.fsencode(data)
                  and not (data/"standby.signal").exists() and not (data/"standby.signal").is_symlink(),
                  "Wiederanlauf nur mit der ursprünglichen Quelle möglich.")
    marker.unlink()
    switch._tool("pg_ctl","-D",data,"-l",source/"server.log","-o",
                 f"-k {source} -h '' -p 5432 -c wal_level=replica -c max_wal_senders=4 -c wal_keep_size=64MB",
                 "-t","45","-w","start")
    switch._check(failure._record(source)!=stamp and switch._identity(source,False)==identity,
                  "Wiederanlauf der ursprünglichen Quelle nicht bestätigt.")


def _exercise(source,target,stamp):
    trial = Trial(switch._identity(source,False),switch.pg.Lab.create("admin"),
                  (berlin()+timedelta(days=2)).strftime("%Y-%m-%dT%H:%M"),secrets.token_bytes(32))
    switch.courses.prepare(trial.lab,"admin",[(s,1,trial.starts,1) for s in SITES],
                           [(s,a.actor,a.mid) for s in SITES for a in switch._accounts(trial.lab,s)])
    with tempfile.TemporaryDirectory(prefix="smg334-",dir="/tmp") as name:
        folder = Path(name)
        _child(folder,trial,"buchen")
        switch._copy_and_start(source,target)
        copy_stamp = failure._record(target)
        switch._await(lambda:switch._replay(target)==(True,"not paused",True),"WAL-Empfang nicht bereit.")
        with switch.pg._transaction() as db:
            base = db.execute("SELECT pg_create_restore_point('smg334_basis')::text").fetchone()[0]
        switch._await(lambda:switch._distance(target,base)<=0,"Basiskopie unvollständig.")
        _child(folder,trial,"basis")
        gap._halt(target,True,trial.identity,copy_stamp)
        _child(folder,trial,"warten")
        _child(folder,trial,"lesen")
        _interrupt(source,target,trial.identity,stamp,copy_stamp)
        gap._restart(target,True,trial.identity,copy_stamp)
        distance = _child(folder,trial,"ablehnen")
        _restart(source,target,trial.identity,stamp)
        _child(folder,trial,"abgleich")
    return dict(passed=True,synthetic=True,standorte=len(SITES),generation=trial.lab.generation,
                abgebrochene_bestaetiger=2,uebernahme_verweigert=True,rueckstand_bytes=distance,
                fehlende_quittungen=len(SITES),quittungen=2*len(SITES),aufgeholt=True)


def run():
    return failure._fresh(_exercise)


if __name__=="__main__":
    try:
        if sys.argv[1:]==["--intern"]:
            _worker()
        elif len(sys.argv)==1:
            print(json.dumps(run(),sort_keys=True))
        else:
            sys.exit("Ohne Argumente im isolierten PostgreSQL-Prüfjob starten.")
    except (RuntimeError,AppError) as error:
        sys.exit(str(error))
    except (OSError,KeyError,TypeError,ValueError,server_backup.BackupError):
        sys.exit("Die private Belegprüfung ist nicht verfügbar.")
