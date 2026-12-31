"""Ausfall einer eigenen PostgreSQL-Testinstanz mit zwei offenen Kursabsagen."""
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts import pgwechsel330 as switch
from app.common import AppError, SITES


def _record(root):
    """PID, Verzeichnis und Startzeit unmittelbar nach eigenem Start festhalten."""
    pid = root/"data"/"postmaster.pid"
    switch._check(pid.is_file() and not pid.is_symlink() and pid.resolve()==pid,
                  "Startnachweis des eigenen Servers fehlt.")
    stamp = b"\n".join(pid.read_bytes().splitlines()[:3])+b"\n"
    with (root/"pgwechsel330.start").open("xb") as marker:
        marker.write(stamp)
    switch._owned(root)
    return stamp


def _caught_up(target,lab,identity,mark,expected):
    switch._check(switch._identity(target,True)==identity and switch._distance(target,mark)<=0
                  and switch._read_only(target,lab)==expected,
                  "Herkunft, WAL-Position oder bestätigte Aufträge der Kopie stimmen nicht.")


def _interrupt(source,target,lab,identity,mark,expected,stamp):
    _caught_up(target,lab,identity,mark,expected)
    switch._check(switch.pg._labor()==source and switch._identity(source,False)==identity,
                  "Die aktive Laborquelle hat sich geändert.")
    switch._owned(source)
    switch._check((source/"pgwechsel330.start").read_bytes()==stamp,
                  "Ursprünglicher Startnachweis stimmt nicht mehr.")
    start = time.monotonic()
    switch._tool("pg_ctl","-D",source/"data","-m","immediate","-t","45","-w","stop")
    return start


def _crashed(source):
    data = source/"data"
    switch._check(data.resolve()==data and not (data/"postmaster.pid").exists()
                  and not (source/".s.PGSQL.5432").exists(),
                  "Stillstand der alten Laborquelle nicht bestätigt.")
    switch._tool("pg_ctl","-D",data,"status",expected=3)
    report = switch._tool("pg_controldata",data)
    states = [line.partition(b":")[2].strip() for line in report.splitlines()
              if line.startswith(b"Database cluster state:")]
    switch._check(states==[b"in production"],"Unsauberer Stopp der Laborquelle nicht bestätigt.")


def _promote(source,target,lab,identity,mark,expected):
    _crashed(source)
    _caught_up(target,lab,identity,mark,expected)
    switch._owned(target)
    _crashed(source)
    switch._tool("pg_ctl","-D",target/"data","-t","45","-w","promote")
    switch._check(switch._identity(target,False)==identity,"Übernahme nicht bestätigt.")


def _open_cancellations(db,lab,expected):
    for site in SITES:
        first,_ = switch._accounts(lab,site)
        answer = first._submit(db,switch._booking(2))
        switch._check(answer==dict(id=1,intent="cancel",revision=3,version=1),
                      "Offene Absage fehlt.")
    pending = switch._read(db,lab)
    remaining = tuple(p for p in expected.classes.places if p[3]==2)
    switch._check(pending.classes.places==remaining and len(remaining)==len(SITES)
                  and len(pending.classes.receipts)==len(expected.classes.receipts)+len(SITES),
                  "Die offenen Änderungen sind in der Quelltransaktion nicht sichtbar.")


def _break_session(source,target,lab,identity,mark,expected,stamp):
    # Keine erfolgreiche Rückkehr aus dem Transaktionsblock, auch bei einer
    # unerwartet weiterhin erreichbaren Quelle dürfen die Absagen nie festschreiben.
    import psycopg
    class LostConnection(Exception):
        pass

    try:
        with switch.pg._transaction() as db:
            _open_cancellations(db,lab,expected)
            start = _interrupt(source,target,lab,identity,mark,expected,stamp)
            try:
                db.execute("SELECT 1")
            except psycopg.OperationalError as error:
                switch._check(db.closed or error.sqlstate in ("57P01","57P02"),
                              "Verbindungsabbruch nicht bestätigt.")
                raise LostConnection from None
            raise RuntimeError("Die alte Schreibverbindung ist weiterhin aktiv.")
    except LostConnection:
        return start


def _exercise(source,target,stamp):
    identity = switch._identity(source,False)
    lab = switch.pg.Lab.create("admin")
    orders = []
    switch._write(lab,0,orders)
    switch._initial_courses(lab)

    def write():
        _record(target)
        switch._waitlist(lab,orders)

    expected,mark,lag,_ = switch._follow(source,target,identity,lab,switch._snapshot(lab),write)
    switch._check_history(expected,2)
    start = _break_session(source,target,lab,identity,mark,expected,stamp)
    _promote(source,target,lab,identity,mark,expected)
    with switch._at(target):
        # Erst den unveränderten Stand bestätigen, dann alte Schreiber abweisen
        # und dieselben beiden Absagen erstmals in Generation 2 bestätigen.
        active,final = switch._prove_new_generation(lab,orders,expected)
    switched = time.monotonic()
    returned = switch._rebuild(source,target,identity,active,final,offline=_crashed)
    return dict(passed=True,synthetic=True,standorte=len(SITES),generation=active.generation,
                kursquittungen_vor_abbruch=len(expected.classes.receipts),
                offene_absagen=len(SITES),kursquittungen_nach_uebernahme=len(final.classes.receipts),
                altschreiber_gesperrt=True,rueckstand_vor_aufholung_bytes=lag,
                abbruch_bis_nachpruefung_ms=round((switched-start)*1000,1),rueckkehr=returned)


def _start(source):
    data = source/"data"
    switch._tool("initdb","-D",data,"-U","smg_labor","--auth-local=trust","--auth-host=reject",
                 "--encoding=UTF8","--no-locale")
    switch._tool("pg_ctl","-D",data,"-l",source/"server.log","-o",
                 f"-k {source} -h '' -p 5432 -c wal_level=replica -c max_wal_senders=4 -c wal_keep_size=64MB",
                 "-t","45","-w","start")
    stamp = _record(source)
    switch._tool("createdb","-h",source,"-p","5432","-U","smg_labor","-w","smg_labor")
    return stamp


def _cleanup(node,source=None):
    if (node/"data"/"postmaster.pid").is_file():
        # _follow kann nach dem Start, noch vor seinem ersten Aufruf von
        # write(), abbrechen. Nur eine belegte Kopie unserer Quelle stoppen.
        if source is not None and not (node/"pgwechsel330.start").exists():
            switch._owned(source)
            switch._check(switch.pg._labor()==source and
                          switch._identity(node,True)==switch._identity(source,False),
                          "Die Herkunft der noch nicht registrierten Kopie ist unklar.")
            _record(node)
        switch._stop(node)
    switch._check(not (node/".s.PGSQL.5432").exists(),"Laborsocket ist noch aktiv.")


def run():
    return _fresh(_exercise)


def _fresh(exercise):
    """Je Fall ein eigener temporärer Cluster. Keine Übernahme laufender Dienste."""
    switch._check(os.name=="posix" and "SMG_PG_LAB" not in os.environ
                  and not any(k in os.environ for k in ("PGHOSTADDR","PGSERVICE","PGSERVICEFILE","PGOPTIONS")),
                  "Ein neues eigenes Labor ohne bestehende Serverzuordnung ist erforderlich.")
    root = Path(tempfile.mkdtemp(prefix="smg332-",dir="/tmp"))
    switch._check(root.resolve()==root and root.stat().st_uid==os.getuid()
                  and not root.stat().st_mode & 0o077,"Privates Laborverzeichnis erforderlich.")
    source,target = root/"source",root/"standby"
    source.mkdir(mode=0o700)
    target.mkdir(mode=0o700)
    os.environ["SMG_PG_LAB"] = str(source)
    try:
        return exercise(source,target,_start(source))
    finally:
        try:
            try:
                _cleanup(target,source)
            finally:
                _cleanup(source)
            # Bei unklarer Prozesszuordnung nichts löschen.
            replica = source/"returning"
            switch._check(not (replica/"data"/"postmaster.pid").exists()
                          and not (replica/".s.PGSQL.5432").exists(),"Lesekopie noch aktiv.")
            shutil.rmtree(root)
        finally:
            os.environ.pop("SMG_PG_LAB",None)


if __name__=="__main__":
    if len(sys.argv)!=1:
        sys.exit("Nur ohne Argumente im isolierten PostgreSQL-Prüfjob starten.")
    try:
        print(json.dumps(run(),sort_keys=True))
    except (RuntimeError,AppError) as error:
        sys.exit(str(error))
    except OSError:
        sys.exit("Das private Ausfalllabor ist nicht verfügbar.")
