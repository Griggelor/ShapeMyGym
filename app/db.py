"""SQLite storage, deterministic examples and versioned initialization."""
import os,sqlite3,hashlib,hmac,secrets
from datetime import timedelta
from pathlib import Path
from contextlib import closing,contextmanager
from functools import lru_cache
from app.betriebsschutz331 import private_directory, reserve_database
from app.common import now,today,berlin,SITES,one,ensure,addmonths
ROOT=Path(__file__).resolve().parents[1]
def default_path():
    return Path(os.getenv("SHAPEMYGYM_DB") or ROOT/"daten"/"studio.sqlite3").resolve()

def connect(path=None):
    db=sqlite3.connect(path or default_path(),isolation_level=None,timeout=12)
    db.row_factory=sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA busy_timeout=10000")
    return db

def pw_hash(pw):
    ensure(isinstance(pw,str) and 10<=len(pw)<=200,"Bitte ein Kennwort mit 10 bis 200 Zeichen wählen.",code="PASSWORD_FORMAT",field="password")
    salt=secrets.token_bytes(16)
    return salt.hex()+':'+hashlib.pbkdf2_hmac('sha256',pw.encode(),salt,600000).hex()

def checkpw(pw,h):
    if not h or not isinstance(pw,str) or len(pw)>200:return False
    salt,a=h.split(':')
    return hmac.compare_digest(a,hashlib.pbkdf2_hmac('sha256',pw.encode(),bytes.fromhex(salt),600000).hex())

SQL="""
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS members(id INTEGER PRIMARY KEY, site TEXT NOT NULL, name TEXT NOT NULL, email TEXT NOT NULL COLLATE NOCASE, birth TEXT DEFAULT '', guardian TEXT DEFAULT '', created TEXT NOT NULL, UNIQUE(site,email,name,birth));
CREATE TABLE IF NOT EXISTS users(login TEXT PRIMARY KEY, role TEXT NOT NULL, site TEXT NOT NULL, member_id INTEGER REFERENCES members(id), enabled INTEGER DEFAULT 1, version INTEGER DEFAULT 1,password_hash TEXT NOT NULL DEFAULT '', demo INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS tariffs(id INTEGER PRIMARY KEY,site TEXT NOT NULL,name TEXT NOT NULL,kind TEXT NOT NULL, price INTEGER NOT NULL,fee INTEGER NOT NULL,months INTEGER NOT NULL,visits INTEGER NOT NULL,open_from TEXT NOT NULL,open_to TEXT NOT NULL,enabled INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS contracts(id INTEGER PRIMARY KEY,site TEXT NOT NULL,member_id INTEGER REFERENCES members(id),tariff_id INTEGER REFERENCES tariffs(id),tariff_name TEXT,kind TEXT,price INTEGER,fee INTEGER,start TEXT NOT NULL,end TEXT NOT NULL DEFAULT '',pause_from TEXT NOT NULL DEFAULT '',pause_to TEXT NOT NULL DEFAULT '',status TEXT NOT NULL DEFAULT 'active',visits INTEGER,open_from TEXT, open_to TEXT,created TEXT, original_price INTEGER, discount INTEGER DEFAULT 0, terms TEXT DEFAULT 'Testbedingungen 1.0', request_id TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,created TEXT,site TEXT,actor TEXT,action TEXT,detail TEXT);
CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY,site TEXT,title TEXT,member_id INTEGER REFERENCES members(id),due TEXT,status TEXT DEFAULT 'Offen',created TEXT,owner TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS participants(contract_id INTEGER PRIMARY KEY REFERENCES contracts(id),holder TEXT NOT NULL,payer TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY,site TEXT,member_id INTEGER REFERENCES members(id),body TEXT,created TEXT,actor TEXT,kind TEXT);
CREATE TABLE IF NOT EXISTS docs(id INTEGER PRIMARY KEY,site TEXT,member_id INTEGER REFERENCES members(id),contract_id INTEGER REFERENCES contracts(id),kind TEXT,created TEXT,body TEXT);
CREATE TABLE IF NOT EXISTS courses(id INTEGER PRIMARY KEY,site TEXT,title TEXT,coach TEXT,starts TEXT,capacity INTEGER,kind TEXT);
CREATE TABLE IF NOT EXISTS bookings(id INTEGER PRIMARY KEY,site TEXT,member_id INTEGER REFERENCES members(id),course_id INTEGER REFERENCES courses(id),created TEXT,UNIQUE(course_id,member_id));
CREATE TABLE IF NOT EXISTS leads(id INTEGER PRIMARY KEY,site TEXT,name TEXT,email TEXT,day TEXT,consent INTEGER,status TEXT);
CREATE TABLE IF NOT EXISTS plans(id INTEGER PRIMARY KEY,site TEXT,member_id INTEGER REFERENCES members(id),body TEXT,created TEXT);
CREATE TABLE IF NOT EXISTS coupons(id INTEGER PRIMARY KEY,site TEXT,code TEXT,cents INTEGER,expires TEXT,used INTEGER DEFAULT 0,UNIQUE(site,code));
CREATE TABLE IF NOT EXISTS imports(id INTEGER PRIMARY KEY,site TEXT,checksum TEXT,created TEXT,amount INTEGER,UNIQUE(site,checksum));
CREATE INDEX IF NOT EXISTS ix_contracts ON contracts(site,member_id);
CREATE INDEX IF NOT EXISTS ix_audit ON audit(site,id);
"""
DEFAULTS=[("12 Monate","monthly",3490,2990,12,-1),("Flex","flex",4490,0,1,-1),("Young · 16–17","u18",3490,2990,12,-1),("10er-Karte","ten",8990,0,6,10),("Epassi","epassi",0,0,0,-1),("Wellpass","wellpass",0,0,0,-1),("Tageskarte","day",990,0,1,1),("Wochenkarte","week",1495,0,0,-1)]
NAMES=["Mara Neumann","Jan Petersen","Emil König","Lina Kühn","Robin Berger","Nora Hansen","Anna Urban","Leo Mertens","Kim Zimmer","Finn Ehlers","Toni Klein","Lena Brandt"]

def seed(db,demo):
    db.execute("INSERT INTO meta VALUES('mode',?)",("demo" if demo else "leer",))
    db.execute("INSERT INTO meta VALUES('version','1')")
    day=berlin().date()
    for i,site in enumerate(SITES):
        for j,(name,kind,price,fee,months,visits) in enumerate(DEFAULTS):
            limited=i or kind in ('u18','epassi','wellpass')
            db.execute("INSERT INTO tariffs VALUES(?,?,?,?,?,?,?,?,?,?,1)",(10*i+j+1,site,name,kind,price,fee,months,visits,'06:00' if limited else '00:00','22:00' if limited else '24:00'))
        if not demo:continue
        for j in range(6):
            rid=10*i+j+1
            birth=addmonths(day,-12*(17 if j==2 else 25+j)).isoformat()
            db.execute("INSERT INTO members VALUES(?,?,?,?,?,?,?)",(rid,site,NAMES[i*6+j],f'test{rid}@example.invalid',birth,'Luca König' if j==2 else '',now()))
        for j in range(7):
            rid=10*i+j+1
            end=addmonths(day,6 if j==3 else 1)-timedelta(days=1) if j in (3,6) else ''
            start=day-timedelta(days=8 if j==1 else 0)
            db.execute("""INSERT INTO contracts(id,site,member_id,tariff_id,tariff_name,kind,price,fee,start,end,visits,open_from,open_to,created,original_price)
                SELECT id,site,?,id,name,kind,price,fee,?,?,visits,open_from,open_to,?,price FROM tariffs WHERE id=?""",
                (rid if j!=6 else 10*i+1,start.isoformat(),str(end),now(),rid))
            participant='Luca König' if j==2 else NAMES[i*6+(j if j!=6 else 0)]
            db.execute("INSERT INTO participants VALUES(?,?,?)",(rid,participant,participant))
        db.execute("INSERT INTO tasks(site,title,member_id,due,created) VALUES(?,?,?,?,?)",(site,"Probetraining bestätigen",10*i+4,today(),now()))
        db.execute("INSERT INTO courses(site,title,coach,starts,capacity,kind) VALUES(?,?,?,?,?,?)",(site,"Kraft & Mobilität","Lea",str(day+timedelta(days=2))+"T18:00",8,"Kurs"))
    if demo:
        for login,role,mid in [('admin','admin',None),('service','service',None),('finanzen','finance',None),('technik','tech',None),('mitglied','member',1),('gast','member',5),('wellpass','member',6),('team2','service',None)]:
            db.execute("INSERT INTO users(login,role,site,member_id,demo) VALUES(?,?,?,?,1)",(login,role,'*' if role=='admin' else ('Sued' if login=='team2' else 'Nord'),mid))

@contextmanager
def reference_database():
    """Ein gemeinsames Referenzschema für Startprüfung und Offline-Rückspiel."""
    from . import finance, access, ai
    with closing(sqlite3.connect(":memory:")) as model:
        model.executescript(SQL)
        for mod in (finance, access, ai):
            mod.init(model)
        yield model


@lru_cache(maxsize=1)
def _site_links():
    # Alle SQL-Bezeichner stammen aus dem eigenen Referenzschema.
    with reference_database() as model:
        tables = (r[0] for r in model.execute("SELECT name FROM sqlite_master WHERE type='table'"))
        scoped = {name for name in tables if
                  any(c[1]=="site" for c in model.execute("PRAGMA table_info("+name+")"))}
        return tuple((table,parent,child_id,parent_id) for table in sorted(scoped)
                     for _,_,parent,child_id,parent_id,*_ in model.execute("PRAGMA foreign_key_list("+table+")")
                     if parent in scoped)


def check_site_links(conn):
    """Standorte auch bei technisch gültigen Verweisen prüfen, vor der ersten Änderung."""
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    for table,parent,child_id,parent_id in _site_links():
        # Ältere Bestände können vor der Initialisierung noch einzelne Modultabellen vermissen.
        if table not in tables or parent not in tables:
            continue
        bad = conn.execute(f"""SELECT 1 FROM {table} AS a JOIN {parent} AS b
            ON a.{child_id}=b.{parent_id}
            WHERE a.site IS NOT NULL AND a.site IS NOT b.site LIMIT 1""").fetchone()
        ensure(not bad,"Ein Datenverweis gehört zu einem anderen Standort.",code="START_VERSION")
    if {"fin_ledger","fin_attempts"} <= tables:
        # Beide Tabellen erben ihren Standort aus dem Beleg. Journalzeilen ohne
        # Zahlungsversuch (z.B. Erstbeitrag) haben weiterhin keine attempt_id.
        bad = conn.execute("""SELECT 1 FROM fin_ledger AS l JOIN fin_attempts AS a
            ON a.id=l.attempt_id WHERE l.invoice_id IS NOT a.invoice_id LIMIT 1""").fetchone()
        ensure(not bad,"Journal und Zahlungsversuch gehören zu verschiedenen Belegen.",code="START_VERSION")


def check_site_keys(db, *, preparing_restore=False):
    """Prüft die zulässigen Standortkennungen in einer bereits geöffneten Datenbank."""
    from . import storage3223 as store
    message = ("Unbekannte Standortkennungen. Den bisherigen Bestand mit der passenden Version "
               "sichern und nur eine geprüfte, übertragene Kopie öffnen.")
    tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    # Ausschließlich fest vorgegebene Tabellen. Der Schlüssel * gilt für die Leitung.
    scoped = ("tariffs","members","contracts","users","courses","tasks","docs","fin_invoices",
              "fin_rules","access_links","access_reports","access_events","access_proofs","access_tickets",
              "ai_keys","ai_log","ai_cases","ai_config","ai_reports","notes","plans","bookings",
              "imports","leads","coupons","audit")
    unassigned = {"access_proofs":"used IS NOT 1", "ai_keys":"active IS NOT 0",
                  "ai_cases":"status IS NOT 'expired'"}
    if preparing_restore:
        # Nur die drei Felder berücksichtigen, die restore.restore_backup vor
        # dem Austausch zwingend entwertet. Fremde Kennungen bleiben gesperrt.
        unassigned = {"access_proofs":"0", "ai_keys":"0",
                      "ai_cases":"status IS NOT 'expired' AND status IS NOT 'pending'"}
    for table in scoped:
        if table not in tables:
            continue
        allowed = SITES + ("*",) if table == "users" else SITES
        slots = ",".join("?" for _ in allowed)
        # Beim Rückspiel bleiben entwertete ältere Zugänge und abgelaufene
        # Vorschläge oder bereits entwertete Besuchsnachweise teils ohne Zuordnung erhalten.
        null_site = "(site IS NULL AND "+unassigned.get(table,"1")+")"
        bad = db.execute(f"SELECT 1 FROM {table} WHERE {null_site} OR site NOT IN ({slots}) LIMIT 1",
                         allowed).fetchone()
        ensure(not bad, message, code="START_VERSION")
    from . import branding
    for prefix in (store.PROFILE,"brand.1."):
        with closing(db.cursor()) as cursor:
            for key,raw in cursor.execute("SELECT key,value FROM meta WHERE key GLOB ?",(prefix+"*",)):
                site=key[len(prefix):]
                ensure(site in SITES, message, code="START_VERSION")
                if prefix == "brand.1.":
                    branding.stored(site,raw)
    for prefix in (store.PROFILE_ACK,store.PROFILE_LOG,"brand.receipt.1.",store.CASES,store.OPS,store.REMOTE,store.EDGE):
        allowed = SITES + ("all",) if prefix == store.OPS else SITES
        exclude = " AND key NOT GLOB ?"*len(allowed)
        bad = db.execute("SELECT 1 FROM meta WHERE key GLOB ?" + exclude + " LIMIT 1",
                         (prefix+"*", *(prefix+site+".*" for site in allowed))).fetchone()
        ensure(not bad, message, code="START_VERSION")


def _check_sites(path):
    """Alte Standortschlüssel vor Schemaänderungen und Umschaltung auf WAL erkennen."""
    if not path.is_file() or not path.stat().st_size:
        return
    uri = path.resolve().as_uri() + "?mode=ro"
    if not any(Path(str(path)+suffix).exists() for suffix in ("-wal","-journal")):
        # Für geschlossene Bestände auch keine WAL-Begleitdateien erzeugen.
        uri += "&immutable=1"
    with closing(sqlite3.connect(uri,uri=True,timeout=12)) as db:
        db.execute("BEGIN")
        if db.execute("PRAGMA application_id").fetchone()[0] or not db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='meta'").fetchone():
            return
        check_site_keys(db)
        check_site_links(db)

        # Sämtliche gespeicherten Profile vor der ersten Änderung prüfen.
        # So lässt sich auch die Quellkopie mit einem anderen Format weiter benutzen.
        from . import settings322
        from .common import AppError
        try:
            settings322.verify_history(db)
        except (ValueError, TypeError, RecursionError) as exc:
            raise AppError(
                "Standortprofil oder Verlauf gehört zu einem anderen Format oder ist beschädigt. "
                "Eine Sicherung mit der passenden Version prüfen und nur eine übertragene Kopie öffnen.",
                code="START_VERSION") from exc


def setup(path=None,demo=True,simulator=False,*,profile=None):
    from app import finance,access,ai
    path=Path(path or default_path())
    _check_sites(path)
    private_directory(path.parent, windows_mode=0o777)
    if str(path) != ":memory:" and not path.exists():
        reserve_database(path)
    with closing(connect(path)) as db:
        ensure(db.execute("PRAGMA application_id").fetchone()[0]==0,
               "Fremder Datenbestand. Für Laborbestände den Simulator starten.",code="START_MODE")
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("BEGIN IMMEDIATE")
        try:
            for stmt in SQL.split(';'):
                if stmt.strip(): db.execute(stmt)
            initial=not one(db,"SELECT * FROM meta WHERE key='mode'")
            if initial:
                seed(db,demo)
                if simulator:
                    db.execute("INSERT INTO meta(key,value) VALUES('sim.slot',?)",(path.name,))
            else:
                ensure(one(db,"SELECT value FROM meta WHERE key='version'")=={'value':'1'},"Unbekannte Datenbankversion. Bitte mit der passenden Programmversion und einer geprüften Kopie starten.",code="START_VERSION")
                ensure(one(db,"SELECT value FROM meta WHERE key='mode'")['value']==('demo' if demo else 'leer'),"Datenbank und Startmodus passen nicht zusammen. Bitte Demo oder leeren Arbeitsbereich passend zum Datenbestand starten.",code="START_MODE")
            if initial and profile is not None:
                ensure(not simulator and profile in ("local","sandbox","server-local") and (profile=="local")==demo)
                db.execute("INSERT INTO meta VALUES('profile.v1',?)",(profile,))
                db.execute("INSERT INTO meta VALUES('profile.instance',?)",(secrets.token_hex(8),))
            actual=one(db,"SELECT value FROM meta WHERE key='profile.v1'")
            ensure((actual["value"] if actual else None)==profile,
                   "Datenbank und Partnerprofil passen nicht zusammen.",code="START_MODE")
            slot=one(db,"SELECT value FROM meta WHERE key='sim.slot'")
            ensure((not simulator and not slot) or (simulator and slot and slot["value"]==path.name),
                   "Spielstand und Startmodus passen nicht zusammen.")
            for mod in (finance,access,ai):
                mod.init(db)
            if initial and demo:
                for site in SITES:
                    for mod in (finance,access,ai):
                        mod.seed(db,site)
            if db.in_transaction:db.commit()
        except BaseException:
            db.rollback()
            raise
