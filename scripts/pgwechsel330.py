"""Zähler und Kursbuchungen beim kontrollierten Wechsel und Neuaufbau der Lesekopie."""
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import timedelta
import json
import os
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import pgspeicher330 as pg
from app import pgkurse331 as courses
from app.common import AppError, SITES, berlin


def _check(ok,text):
    if not ok:
        raise RuntimeError(text)


@contextmanager
def _at(root):
    # Die Probe arbeitet sequentiell in genau diesem Prozess. Jede Verbindung
    # prüft Socket, Benutzer, Datenbank und Serververzeichnis im Speicheradapter.
    previous = os.environ["SMG_PG_LAB"]
    os.environ["SMG_PG_LAB"] = str(root)
    try:
        yield
    finally:
        os.environ["SMG_PG_LAB"] = previous


def _tool(program,*args,expected=0):
    env = {k:v for k,v in os.environ.items() if not k.startswith("PG")}
    env["LC_ALL"] = "C"
    try:
        result = subprocess.run([program,*args],stdin=subprocess.DEVNULL,capture_output=True,
                                env=env,timeout=90)
    except (OSError,subprocess.TimeoutExpired):
        raise RuntimeError(program+" im Prüflabor nicht verfügbar oder Zeitlimit erreicht.") from None
    _check(result.returncode==expected,program+" meldet einen unerwarteten Status.")
    return result.stdout


def _owned(root):
    data = root/"data"
    marker = root/"pgwechsel330.start"
    pid = data/"postmaster.pid"
    _check(all(p.is_file() and not p.is_symlink() for p in (pid,marker))
           and root.resolve()==root and data.resolve()==data,
           "Startnachweis des eigenen Laborprozesses fehlt.")
    entries = pid.read_bytes().splitlines()[:3]
    _check(len(entries)==3 and entries==marker.read_bytes().splitlines()
           and entries[0].isdigit() and int(entries[0])>1 and entries[1]==os.fsencode(data)
           and entries[2].isdigit(),"Die Prozesszuordnung hat sich geändert.")


def _stopped(root):
    data = root/"data"
    _check(not (data/"postmaster.pid").exists() and not (root/".s.PGSQL.5432").exists(),
           "Der frühere Server ist noch erreichbar.")
    _tool("pg_ctl","-D",data,"status",expected=3)
    report = _tool("pg_controldata",data)
    state = [line.partition(b":")[2].strip() for line in report.splitlines()
             if line.startswith(b"Database cluster state:")]
    _check(state==[b"shut down"],"Sauberes Herunterfahren nicht bestätigt.")


def _stop(root):
    _owned(root)
    _tool("pg_ctl","-D",root/"data","-m","fast","-t","45","-w","stop")


def _identity(root,standby):
    with _at(root),pg._transaction() as db:
        recovery,identity,sockets,version = db.execute("""SELECT pg_is_in_recovery(),
            system_identifier::text, current_setting('unix_socket_directories'),
            current_setting('server_version_num')::integer FROM pg_control_system()""").fetchone()
        _check(recovery==standby and sockets==str(root) and version>=140000,
               "Serverrolle, Socket oder Version des Prüflabors stimmt nicht.")
        return identity


def _copy_and_start(source,target):
    # Der Zielordner wurde vom Aufrufer exklusiv angelegt. Die Quelle ist der
    # einzige zulässige Sender. Der Bereitschaftsserver besitzt einen eigenen Socket.
    _tool("pg_basebackup","-h",source,"-p","5432","-U","smg_labor","-w","-D",target/"data",
          "--checkpoint=fast","--wal-method=stream","--write-recovery-conf")
    _check((target/"data"/"standby.signal").is_file(),"Bereitschaftskennzeichen fehlt.")
    _tool("pg_ctl","-D",target/"data","-l",target/"server.log","-o",
          f"-k {target} -h '' -p 5432 -c hot_standby=on","-t","45","-w","start")


def _await(predicate,reason):
    deadline = time.monotonic()+25
    while not predicate():
        _check(time.monotonic()<deadline,reason)
        time.sleep(.1)


def _replay(target):
    with _at(target),pg._transaction() as db:
        return db.execute("""SELECT pg_is_in_recovery(),pg_get_wal_replay_pause_state(),
            EXISTS(SELECT 1 FROM pg_stat_wal_receiver WHERE status='streaming')""").fetchone()


def _distance(target,mark):
    with _at(target),pg._transaction() as db:
        standby,distance = db.execute("""SELECT pg_is_in_recovery(),
            pg_wal_lsn_diff(%s::pg_lsn,pg_last_wal_replay_lsn())::bigint""",(mark,)).fetchone()
        _check(standby and distance is not None,"Wiedergabeposition des Bereitschaftsservers fehlt.")
        return distance


def _received(target,mark):
    with _at(target),pg._transaction() as db:
        return db.execute("""SELECT pg_last_wal_receive_lsn() >= %s::pg_lsn
                             AND pg_get_wal_replay_pause_state()='paused'""",(mark,)).fetchone()[0]


@dataclass(frozen=True)
class Comparison:
    counter: pg.Snapshot
    classes: courses.Stand


def _read(db,lab):
    rows = db.execute("""SELECT site,request_id,units,revision,total,generation FROM smg330.receipts
                       WHERE run_id=%s ORDER BY generation,site,revision""",(lab.key,)).fetchall()
    totals = db.execute("""SELECT site,revision,total FROM smg330.site_state
                          WHERE run_id=%s ORDER BY site""",(lab.key,)).fetchall()
    state = pg.Snapshot(lab.generation,tuple(pg.Receipt(*r) for r in rows),tuple(totals))
    pg._verify(state)
    return Comparison(state,courses.read(db,lab))


def _locked(db,lab):
    # Beide Fachbereiche teilen die Generationszeile. Dieselbe Verbindung
    # liest alle Tabellen und hält die Sperre auch beim Ermitteln der WAL-Position.
    row = db.execute("SELECT generation FROM smg330.control WHERE run_id=%s FOR UPDATE",
                     (lab.key,)).fetchone()
    _check(row==(lab.generation,),"Unbekannte Schreibgeneration.")
    return _read(db,lab)


def _snapshot(lab):
    with pg._transaction() as db:
        return _locked(db,lab)


def _read_only(target,lab):
    # Die Bereitschaftsinstanz erlaubt weder FOR UPDATE noch FOR SHARE.
    with _at(target),pg._transaction() as db:
        row = db.execute("SELECT generation FROM smg330.control WHERE run_id=%s",(lab.key,)).fetchone()
        _check(row==(lab.generation,),"Schreibgeneration der Kopie weicht ab.")
        return _read(db,lab)


def _promote(source,target,lab,identity,mark,expected):
    _stopped(source)
    _check(_identity(target,True)==identity and _distance(target,mark)<=0
           and _read_only(target,lab)==expected,"Letzte Übernahmeprüfung fehlgeschlagen.")
    _stopped(source)
    _tool("pg_ctl","-D",target/"data","-t","45","-w","promote")
    _check(_identity(target,False)==identity,"Der neue Server hat die falsche Herkunft.")


def _write(lab,revision,orders):
    for i,site in enumerate(SITES):
        order = pg.Order(site,"wechsel-0"+str(revision),revision,2+2*revision+i)
        receipt,repeated = lab.writer("service",site).submit(order)
        _check(not repeated and receipt.revision==revision+1,"Quittung für Testauftrag fehlt.")
        orders.append((order,receipt))


def _accounts(lab,site):
    # Gleiche Kennungen, umgekehrte Reihenfolge. Eine vertauschte Belegung fällt auf.
    return tuple(courses.Account(lab,site,"probe"+str(mid),mid)
                 for mid in ((1,2) if site=="Nord" else (2,1)))


def _booking(revision):
    return dict(id=1,version=1,intent=("book","wait","cancel","cancel")[revision],
                revision=revision,request_id="kurswechsel-"+str(revision))


def _submit_course(account,revision,*,repeat=False):
    order = _booking(revision)
    expected = dict(id=1,version=1,intent=order["intent"],revision=revision+1)
    if repeat:
        expected["duplicate"] = True
    _check(account.submit(order)==expected,"Die Kursquittung weicht ab.")


def _positions(first,second,revision):
    positions = {1:(1,0),2:(1,2),3:(0,1),4:(0,0)}[revision]
    for account,position in zip((first,second),positions):
        row, = account.courses()
        _check((row["id"],row["capacity"],row["revision"],row["booked"],row["position"],row["waiting"])
               ==(1,1,revision,max(positions),position,max(0,position-1)),
               "Fester Platz oder Wartelistenposition weicht ab.")


def _check_history(state,revision):
    # Fester Sollverlauf unabhängig von der Erzeugung der Aufträge. Der erste
    # Teilnehmer sagt nach der Übernahme ab, der Nachrücker erst bei der Rückkehr.
    members = {"Nord":(1,2,1,2), "Sued":(2,1,2,1)}
    intents = ("book","wait","cancel","cancel")
    expected = []
    for site in SITES:
        for i in range(revision):
            mid = members[site][i]
            expected.append((site,1,mid,f"probe{mid}",f"kurswechsel-{i}",intents[i],
                             i+1,1 if i<2 else 2))
    # Den variablen UTC-Zeitpunkt prüft courses.read(). Der vollständige
    # Kopienvergleich schließt ihn ebenfalls ein.
    actual = [row[:-1] for row in state.classes.receipts]
    _check(actual==expected,"Kursquittungen stimmen nicht mit den bestätigten Aufträgen überein.")


def _initial_courses(lab):
    starts = (berlin()+timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")
    courses.prepare(lab,"admin",[(site,1,starts,1) for site in SITES],
                    [(site,a.actor,a.mid) for site in SITES for a in _accounts(lab,site)])
    for site in SITES:
        first,second = _accounts(lab,site)
        _submit_course(first,0)
        _positions(first,second,1)


def _waitlist(lab,orders):
    _write(lab,1,orders)
    for site in SITES:
        first,second = _accounts(lab,site)
        _submit_course(second,1)
        _positions(first,second,2)


def _advance(old,active,site):
    earlier,_ = _accounts(old,site)
    for revision in (2,0):  # Neuer Auftrag und Wiederholung mit abgelöster Generation.
        try:
            earlier.submit(_booking(revision))
        except AppError as error:
            _check(error.code=="STALE_WRITER","Falsche Ablehnung des früheren Kurszugangs.")
        else:
            raise RuntimeError("Früherer Kurszugang noch zugelassen.")
    first,second = _accounts(active,site)
    _positions(first,second,2)
    _submit_course(first,2)
    _submit_course(first,0,repeat=True)
    _submit_course(second,1,repeat=True)
    _positions(first,second,3)


def _prove_new_generation(lab,orders,expected):
    _check(_snapshot(lab)==expected,"Bestand direkt nach der Übernahme abweichend.")
    active = lab.switch("admin")
    _check(active.generation==lab.generation+1,"Generationswechsel fehlgeschlagen.")
    for site in SITES:
        old = lab.writer("service",site)
        new = active.writer("service",site)
        extra = pg.Order(site,"wechsel-neu",2,1)
        for previous in (extra,next(order for order,_ in orders if order.site==site)):
            try:
                old.submit(previous)
            except AppError as error:
                _check(error.code=="STALE_WRITER","Unerwartete Ablehnung des Altschreibers.")
            else:
                raise RuntimeError("Früherer Schreiber noch zugelassen.")
        for order,receipt in orders:
            if order.site==site:
                _check(new.submit(order)==(receipt,True),"Frühere Quittung nach dem Wechsel abweichend.")
        receipt,repeated = new.submit(extra)
        _check(not repeated and receipt.generation==active.generation,"Neue Quittung fehlt.")
        _advance(lab,active,site)
    final = _snapshot(active)
    _check_history(final,3)
    _check(final.counter.totals==(("Nord",3,7),("Sued",3,9)),"Summen nach dem Wechsel abweichend.")
    return active,final


def _follow(source,target,identity,lab,baseline,write):
    """Neue Basiskopie und nachweisbare WAL-Aufholung in beiden Richtungen."""
    _copy_and_start(source,target)
    _check(_identity(target,True)==identity,"Falscher physischer Datenbankbestand.")
    _await(lambda:_replay(target)==(True,"not paused",True),"WAL-Empfang nicht bereit.")
    _check(_read_only(target,lab)==baseline,"Basiskopie abweichend.")
    with _at(target),pg._transaction() as db:
        db.execute("SELECT pg_wal_replay_pause()")
    # Auch ein sonst vollkommen ruhiger Cluster liefert einen WAL-Eintrag,
    # an dem der Bereitschaftsserver die angeforderte Pause bestätigen kann.
    with pg._transaction() as db:
        db.execute("SELECT pg_create_restore_point('smg330_pause')")
    _await(lambda:_replay(target)==(True,"paused",True),"Wiedergabe wurde nicht angehalten.")

    # Die folgenden Zähler- und Kursaufträge werden erst nach dem Backup bestätigt.
    write()
    start = time.monotonic()
    with pg._transaction() as primary:
        expected = _locked(primary,lab)
        mark = primary.execute("SELECT pg_current_wal_flush_lsn()::text").fetchone()[0]
        _await(lambda:_received(target,mark),"Bestätigtes WAL nicht vollständig empfangen.")
        lag = _distance(target,mark)
        _check(lag>0 and _read_only(target,lab)==baseline,"Rückstand nicht nachgewiesen.")
        with _at(target),pg._transaction() as db:
            db.execute("SELECT pg_wal_replay_resume()")
        _await(lambda:_distance(target,mark)<=0,"WAL nicht vollständig nachgeführt.")
        _check(_read_only(target,lab)==expected,"Quittungen nach der WAL-Aufholung abweichend.")
    return expected,mark,lag,start


def _read_only_attempt(conn,submit):
    # Dieselbe Datenbankfunktion wie beim Schreiber. Nur PostgreSQLs eigener
    # Schreibschutz zählt. Die innere Transaktion entwertet den Versuch in jedem Fall.
    try:
        with conn.transaction():
            submit()
            raise RuntimeError("Die Rückkehrkopie hat einen Schreibauftrag angenommen.")
    except Exception as error:
        if getattr(error,"sqlstate",None)!="25006":
            raise


def _reject_write(conn,lab,order):
    _read_only_attempt(conn,lambda:pg._submit(conn,lab.key,lab.generation,order))


def _reject_cancel(conn,account):
    _read_only_attempt(conn,lambda:account._submit(conn,_booking(3)))


def _rebuild(old,primary,identity,lab,baseline,*,offline=None):
    if offline is None:
        offline = _stopped
    offline(old)
    _check(_identity(primary,False)==identity,"Die neue Quelle ist keine bestätigte Primärinstanz.")
    control = old/"data"/"global"/"pg_control"
    original = control.read_bytes()
    replica = old/"returning"
    replica.mkdir(mode=0o700,exist_ok=False)
    orders = [pg.Order(site,"rueckkehr-01",3,2+i) for i,site in enumerate(SITES)]

    def write():
        # Die gültigen Aufträge müssen auf der Kopie scheitern und auf
        # dem Primärserver danach jeweils erstmalig angenommen werden.
        with _at(replica),pg._transaction() as db:
            _check(db.execute("SHOW transaction_read_only").fetchone()==("on",),
                   "Rückkehrkopie meldet keinen Schreibschutz.")
            for order in orders:
                _reject_write(db,lab,order)
                _,second = _accounts(lab,order.site)
                _reject_cancel(db,second)
        for order in orders:
            receipt,repeated = lab.writer("service",order.site).submit(order)
            _check(not repeated and receipt.generation==lab.generation and receipt.revision==4,
                   "Neuer Auftrag am Primärserver nicht eindeutig.")
            first,second = _accounts(lab,order.site)
            _submit_course(second,3)
            _submit_course(first,0,repeat=True)
            _submit_course(second,1,repeat=True)
            _positions(first,second,4)

    try:
        with _at(primary):
            final,mark,lag,_ = _follow(primary,replica,identity,lab,baseline,write)
            _check_history(final,4)
            _check(_snapshot(lab)==final and final.counter.totals==(("Nord",4,9),("Sued",4,12))
                   and not final.classes.places,
                   "Stand der neuen Primärinstanz abweichend.")
        _check(_identity(primary,False)==_identity(replica,True)==identity
               and _replay(replica)==(True,"not paused",True) and _distance(replica,mark)<=0
               and _read_only(replica,lab)==final,"Rollen oder Belege nach der Rückkehr abweichend.")
        offline(old)
        _check(control.read_bytes()==original,"Kontrolldatei der alten Instanz wurde verändert.")
        return dict(nur_lesen=True,abgelehnte_auftraege=len(orders),rueckstand_bytes=lag,
                    quittungen=len(final.counter.receipts),aufgeholt=True,
                    abgelehnte_kursauftraege=len(orders),kursquittungen=len(final.classes.receipts),
                    kursbelegungen=len(final.classes.places))
    finally:
        if (replica/"data"/"postmaster.pid").is_file():
            _tool("pg_ctl","-D",replica/"data","-m","fast","-t","45","-w","stop")


def _exercise(source,target,identity):
    lab = pg.Lab.create("admin")
    orders = []
    _write(lab,0,orders)
    _initial_courses(lab)
    expected,mark,lag,start = _follow(source,target,identity,lab,_snapshot(lab),
                                      lambda:_waitlist(lab,orders))
    _check_history(expected,2)
    caught = time.monotonic()

    # Ab hier erzeugt der einzige Auftraggeber keine weiteren Quellaufträge.
    _stop(source)
    _promote(source,target,lab,identity,mark,expected)
    with _at(target):
        active,final = _prove_new_generation(lab,orders,expected)
    switched = time.monotonic()
    returned = _rebuild(source,target,identity,active,final)
    returned["dauer_ms"] = round((time.monotonic()-switched)*1000,1)
    return dict(passed=True,synthetic=True,standorte=len(SITES),generation=final.counter.generation,
                kursquittungen_vor_wechsel=len(expected.classes.receipts),nachruecker=len(SITES),
                auftraege_nach_basiskopie=len(SITES),fruehere_quittungen=len(orders),
                ursprung_gestoppt=True,altschreiber_gesperrt=True,rueckkehr=returned,
                rueckstand_bytes=lag,nachfuehrung_ms=round((caught-start)*1000,1),
                stopp_bis_nachpruefung_ms=round((switched-caught)*1000,1))


def run():
    source = pg._labor()
    _owned(source)
    identity = _identity(source,False)
    target = source/"standby"
    # Bei einer erneuten Ausführung niemals ein bestehendes Ziel übernehmen.
    target.mkdir(mode=0o700,exist_ok=False)
    try:
        return _exercise(source,target,identity)
    finally:
        try:
            if (target/"data"/"postmaster.pid").is_file():
                _tool("pg_ctl","-D",target/"data","-m","fast","-t","45","-w","stop")
        finally:
            if (source/"data"/"postmaster.pid").is_file():
                _stop(source)


if __name__=="__main__":
    if len(sys.argv)!=1:
        sys.exit("Ohne Argumente im isolierten PostgreSQL-Labor starten.")
    try:
        print(json.dumps(run(),sort_keys=True))
    except (AppError,RuntimeError) as error:
        sys.exit(str(error))
    except OSError:
        sys.exit("Die privaten Laborverzeichnisse sind nicht verfügbar.")
