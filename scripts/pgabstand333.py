"""Fehlende Quittungen bei gestoppter PostgreSQL-Kopie im eigenen lokalen Labor."""
from datetime import timedelta
import json
import os
from pathlib import Path
import re
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts import pgausfall332 as failure, pgwechsel330 as switch
from app.common import AppError, SITES, berlin


def _confirm(lab,revision):
    """Der Auftraggeber hält die Antworten vor jedem Datenbankvergleich separat fest."""
    confirmed = []
    for site in SITES:
        account = switch._accounts(lab,site)[revision]
        order = switch._booking(revision)
        answer = account.submit(order)
        switch._check(answer==dict(id=1,intent=("book","wait")[revision],revision=revision+1,version=1),
                      "Erstmalige Bestätigung der Kursanmeldung fehlt.")
        confirmed.append((site,answer["id"],account.mid,account.actor,order["request_id"],
                          answer["intent"],answer["revision"],lab.generation))
    return tuple(confirmed)


def _missing(state,confirmed):
    # Die Antwort enthält keinen UTC-Zeitpunkt. Der Vergleich der vollständigen
    # Datenbankstände in _check_data schließt ihn zusätzlich ein.
    actual = tuple(r[:-1] for r in state.classes.receipts)
    identities = {(r[0],r[2],r[3],r[4]) for r in confirmed}
    seen = set(actual)
    switch._check(len(identities)==len(confirmed) and len(seen)==len(actual)
                  and seen.issubset(confirmed),"Unbekannte oder widersprüchliche Kursquittung.")
    return tuple(r for r in confirmed if r not in seen)


class Incomplete(RuntimeError):
    def __init__(self,distance,missing):
        super().__init__("Übernahme verweigert. WAL-Position oder bestätigter Stand weicht ab.")
        self.distance,self.missing = distance,missing


def _check_data(distance,observed,expected,confirmed):
    switch._check(type(distance) is int and not _missing(expected,confirmed),
                  "WAL-Position oder Referenzstand fehlt.")
    missing = _missing(observed,confirmed)
    if distance>0 or missing or observed!=expected:
        raise Incomplete(distance,missing)


def _read_only(target,lab):
    with switch._at(target),switch.pg._transaction() as db:
        switch._check(db.execute("SHOW transaction_read_only").fetchone()==("on",),
                      "Die veraltete Kopie meldet keinen Schreibschutz.")
        for site in SITES:
            waiting = switch._accounts(lab,site)[1]
            # Auf diesem Stand wäre der Wartelistenauftrag fachlich gültig.
            switch._read_only_attempt(db,lambda:waiting._submit(db,switch._booking(1)))


def _refuse(source,target,lab,identity,mark,baseline,expected,confirmed):
    switch._stopped(source)
    switch._owned(target)
    switch._check(switch._identity(target,True)==identity
                  and switch._replay(target)==(True,"not paused",False),
                  "Die Kopie hat die falsche Rolle oder empfängt noch Änderungen.")
    distance = switch._distance(target,mark)
    observed = switch._read_only(target,lab)
    try:
        _check_data(distance,observed,expected,confirmed)
    except Incomplete as refusal:
        missing = refusal.missing
        switch._check(refusal.distance>0 and observed==baseline and missing==confirmed[2:]
                      and tuple((r[0],r[5],r[6]) for r in missing)==tuple((s,"wait",2) for s in SITES),
                      "Die Lücke entspricht nicht den beiden bestätigten Wartelistenplätzen.")
    else:
        raise RuntimeError("Die veraltete Kopie hätte eine Übernahmefreigabe erhalten.")
    _read_only(target,lab)
    switch._stopped(source)
    switch._check(switch._read_only(target,lab)==baseline,"Der veraltete Stand wurde verändert.")
    return distance,len(missing)


def _offline(node,standby,identity,stamp):
    data = node/"data"
    marker = node/"pgwechsel330.start"
    signal = data/"standby.signal"
    switch._check(data.resolve()==data and marker.is_file() and not marker.is_symlink()
                  and marker.read_bytes()==stamp and len(stamp.splitlines())==3
                  and stamp.splitlines()[1]==os.fsencode(data) and not signal.is_symlink()
                  and (signal.is_file() if standby else not signal.exists())
                  and not (data/"postmaster.pid").exists() and not (node/".s.PGSQL.5432").exists(),
                  "Stillstand und Zuordnung der eigenen Instanz prüfen.")
    switch._tool("pg_ctl","-D",data,"status",expected=3)
    report = switch._tool("pg_controldata",data)
    def values(label):
        return [r.partition(b":")[2].strip() for r in report.splitlines() if r.startswith(label+b":")]
    expected = b"shut down in recovery" if standby else b"shut down"
    switch._check(values(b"Database system identifier")==[identity.encode("ascii")]
                  and values(b"Database cluster state")==[expected],
                  "Datenbankkennung oder Zustand vor Wiederanlauf abweichend.")


def _halt(node,standby,identity,stamp):
    switch._check(switch._identity(node,standby)==identity
                  and (node/"pgwechsel330.start").read_bytes()==stamp,
                  "Ursprüngliche Instanz vor dem Stopp nicht bestätigt.")
    switch._stop(node)
    _offline(node,standby,identity,stamp)


def _restart(node,standby,identity,stamp):
    # Kein pg_ctl restart. Nur das bereits als gestoppt bestätigte Original
    # aus dem frisch angelegten Verzeichnis dieser Probe starten.
    source = Path(os.environ["SMG_PG_LAB"])
    switch._check(re.fullmatch(r"/tmp/smg332-[A-Za-z0-9_-]+/source",str(source))
                  and node==(source.parent/"standby" if standby else source)
                  and node.stat().st_uid==os.getuid() and not node.stat().st_mode & 0o077,
                  "Unbekanntes Laborverzeichnis.")
    _offline(node,standby,identity,stamp)
    (node/"pgwechsel330.start").unlink()
    options = "hot_standby=on" if standby else "wal_level=replica -c max_wal_senders=4 -c wal_keep_size=64MB"
    switch._tool("pg_ctl","-D",node/"data","-l",node/"server.log","-o",
                 f"-k {node} -h '' -p 5432 -c {options}","-t","45","-w","start")
    new = failure._record(node)
    switch._check(new!=stamp and switch._identity(node,standby)==identity,
                  "Neuer Start und ursprüngliche Rolle nicht bestätigt.")


def _exercise(source,target,stamp):
    identity = switch._identity(source,False)
    lab = switch.pg.Lab.create("admin")
    start = (berlin()+timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")
    switch.courses.prepare(lab,"admin",[(site,1,start,1) for site in SITES],
                           [(s,a.actor,a.mid) for s in SITES for a in switch._accounts(lab,s)])
    confirmed = _confirm(lab,0)
    baseline = switch._snapshot(lab)
    switch._check_history(baseline,1)
    switch._copy_and_start(source,target)
    target_stamp = failure._record(target)
    switch._check(switch._identity(target,True)==identity,"Unbekannte Kopie.")
    switch._await(lambda:switch._replay(target)==(True,"not paused",True),"WAL-Empfang nicht bereit.")
    with switch.pg._transaction() as db:
        base_mark = db.execute("SELECT pg_create_restore_point('smg333_basis')::text").fetchone()[0]
    switch._await(lambda:switch._distance(target,base_mark)<=0,"Basiskopie unvollständig.")
    _check_data(switch._distance(target,base_mark),switch._read_only(target,lab),baseline,confirmed)
    _halt(target,True,identity,target_stamp)

    confirmed += _confirm(lab,1)
    with switch.pg._transaction() as db:
        expected = switch._locked(db,lab)
        mark = db.execute("SELECT pg_current_wal_flush_lsn()::text").fetchone()[0]
    switch._check_history(expected,2)
    switch._check(not _missing(expected,confirmed),"Bestätigter Auftrag fehlt auf der Quelle.")
    _halt(source,False,identity,stamp)
    _restart(target,True,identity,target_stamp)
    gap,count = _refuse(source,target,lab,identity,mark,baseline,expected,confirmed)

    restart = time.monotonic()
    _restart(source,False,identity,stamp)
    switch._check(switch._snapshot(lab)==expected,"Die wieder gestartete Quelle weicht ab.")
    switch._await(lambda:switch._replay(target)==(True,"not paused",True)
                  and switch._distance(target,mark)<=0,"Die Kopie hat nicht aufgeholt.")
    _check_data(switch._distance(target,mark),switch._read_only(target,lab),expected,confirmed)
    for site in SITES:
        first,second = switch._accounts(lab,site)
        switch._submit_course(second,1,repeat=True)
        switch._positions(first,second,2)
    switch._check(switch._snapshot(lab)==expected,"Wiederholung hat den Bestand verändert.")
    failure._caught_up(target,lab,identity,mark,expected)
    return dict(passed=True,synthetic=True,standorte=len(SITES),generation=lab.generation,
                rueckstand_bytes=gap,fehlende_quittungen=count,uebernahme_verweigert=True,
                abgelehnte_schreibversuche=len(SITES),kursquittungen=len(confirmed),
                aufgeholt=True,wiederanlauf_bis_nachpruefung_ms=round((time.monotonic()-restart)*1000,1))


def run():
    return failure._fresh(_exercise)


if __name__=="__main__":
    if len(sys.argv)!=1:
        sys.exit("Nur ohne Argumente im isolierten PostgreSQL-Prüfjob starten.")
    try:
        print(json.dumps(run(),sort_keys=True))
    except (RuntimeError,AppError) as error:
        sys.exit(str(error))
    except OSError:
        sys.exit("Das private Labor ist nicht verfügbar.")
