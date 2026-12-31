"""Kontrollierter Wechsel und Neuaufbau eines lesenden Knotens im selben Labor."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import pgspeicher330 as pg
from app.common import AppError, SITES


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


def _read_only(target,lab):
    # FOR UPDATE aus Lab.snapshot ist im physischen Bereitschaftsbetrieb unzulässig.
    with _at(target),pg._transaction() as db:
        row = db.execute("SELECT generation FROM smg330.control WHERE run_id=%s",(lab.key,)).fetchone()
        _check(row==(lab.generation,),"Schreibgeneration der Kopie weicht ab.")
        rows = db.execute("""SELECT site,request_id,units,revision,total,generation FROM smg330.receipts
                           WHERE run_id=%s ORDER BY generation,site,revision""",(lab.key,)).fetchall()
        totals = db.execute("""SELECT site,revision,total FROM smg330.site_state
                              WHERE run_id=%s ORDER BY site""",(lab.key,)).fetchall()
        state = pg.Snapshot(row[0],tuple(pg.Receipt(*r) for r in rows),tuple(totals))
        pg._verify(state)
        return state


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


def _prove_new_generation(lab,orders,expected):
    _check(lab.snapshot("admin")==expected,"Bestand direkt nach der Übernahme abweichend.")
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
    final = active.snapshot("admin")
    _check(final.totals==(("Nord",3,7),("Sued",3,9)),"Summen nach dem Wechsel abweichend.")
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

    # Die nächsten beiden Aufträge sind nach dem physischen Backup bestätigt.
    write()
    expected = lab.snapshot("admin")
    start = time.monotonic()
    with pg._transaction() as primary:
        # Gleiche Sperre wie beim Generationswechsel. Weitere Aufträge dieser
        # Probe dürfen bis zur vollständigen Bestätigung nicht hinzukommen.
        held = primary.execute("""SELECT generation FROM smg330.control
                     WHERE run_id=%s FOR UPDATE""",(lab.key,)).fetchone()
        _check(held==(lab.generation,),"Unbekannte Schreibgeneration.")
        mark = primary.execute("SELECT pg_current_wal_flush_lsn()::text").fetchone()[0]
        _await(lambda:_received(target,mark),"Bestätigtes WAL nicht vollständig empfangen.")
        lag = _distance(target,mark)
        _check(lag>0 and _read_only(target,lab)==baseline,"Rückstand nicht nachgewiesen.")
        with _at(target),pg._transaction() as db:
            db.execute("SELECT pg_wal_replay_resume()")
        _await(lambda:_distance(target,mark)<=0,"WAL nicht vollständig nachgeführt.")
        _check(_read_only(target,lab)==expected,"Quittungen nach der WAL-Aufholung abweichend.")
    return expected,mark,lag,start


def _reject_write(conn,lab,order):
    # Dieselbe Datenbankfunktion wie beim Schreiber. Nur PostgreSQLs eigener
    # Schreibschutz zählt. Die innere Transaktion entwertet den Versuch in jedem Fall.
    try:
        with conn.transaction():
            pg._submit(conn,lab.key,lab.generation,order)
            raise RuntimeError("Die Rückkehrkopie hat einen Schreibauftrag angenommen.")
    except Exception as error:
        if getattr(error,"sqlstate",None)!="25006":
            raise


def _rebuild(old,primary,identity,lab,baseline):
    _stopped(old)
    _check(_identity(primary,False)==identity,"Die neue Quelle ist keine bestätigte Primärinstanz.")
    control = old/"data"/"global"/"pg_control"
    original = control.read_bytes()
    replica = old/"returning"
    replica.mkdir(mode=0o700,exist_ok=False)
    orders = [pg.Order(site,"rueckkehr-01",3,2+i) for i,site in enumerate(SITES)]

    def write():
        # Die beiden gültigen Aufträge müssen auf der Kopie scheitern und auf
        # dem Primärserver danach jeweils erstmalig angenommen werden.
        with _at(replica),pg._transaction() as db:
            _check(db.execute("SHOW transaction_read_only").fetchone()==("on",),
                   "Rückkehrkopie meldet keinen Schreibschutz.")
            for order in orders:
                _reject_write(db,lab,order)
        for order in orders:
            receipt,repeated = lab.writer("service",order.site).submit(order)
            _check(not repeated and receipt.generation==lab.generation and receipt.revision==4,
                   "Neuer Auftrag am Primärserver nicht eindeutig.")

    try:
        with _at(primary):
            final,mark,lag,_ = _follow(primary,replica,identity,lab,baseline,write)
            _check(lab.snapshot("admin")==final and final.totals==(("Nord",4,9),("Sued",4,12)),
                   "Stand der neuen Primärinstanz abweichend.")
        _check(_identity(primary,False)==_identity(replica,True)==identity
               and _replay(replica)==(True,"not paused",True) and _distance(replica,mark)<=0
               and _read_only(replica,lab)==final,"Rollen oder Belege nach der Rückkehr abweichend.")
        _stopped(old)
        _check(control.read_bytes()==original,"Kontrolldatei der alten Instanz wurde verändert.")
        return dict(nur_lesen=True,abgelehnte_auftraege=len(orders),rueckstand_bytes=lag,
                    quittungen=len(final.receipts),aufgeholt=True)
    finally:
        if (replica/"data"/"postmaster.pid").is_file():
            _tool("pg_ctl","-D",replica/"data","-m","fast","-t","45","-w","stop")


def _exercise(source,target,identity):
    lab = pg.Lab.create("admin")
    orders = []
    _write(lab,0,orders)
    expected,mark,lag,start = _follow(source,target,identity,lab,lab.snapshot("admin"),
                                       lambda:_write(lab,1,orders))
    caught = time.monotonic()

    # Ab hier erzeugt der einzige Auftraggeber keine weiteren Quellaufträge.
    _stop(source)
    _promote(source,target,lab,identity,mark,expected)
    with _at(target):
        active,final = _prove_new_generation(lab,orders,expected)
    switched = time.monotonic()
    returned = _rebuild(source,target,identity,active,final)
    returned["dauer_ms"] = round((time.monotonic()-switched)*1000,1)
    return dict(passed=True,synthetic=True,standorte=len(SITES),generation=final.generation,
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
