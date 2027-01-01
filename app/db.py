"""SQLite storage, deterministic examples and versioned initialization."""
import os,sqlite3,hashlib,hmac,secrets,re
from datetime import timedelta
from pathlib import Path
from contextlib import closing,contextmanager
from functools import lru_cache
from time import monotonic, sleep
from app.betriebsschutz331 import private_directory, reserve_database
from app.common import now,today,berlin,SITES,ensure,addmonths,AppError
ROOT=Path(__file__).resolve().parents[1]
RESTORE_PENDING = "restore.postfach.1"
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

def _modules():
    from . import finance, access, ai
    return finance, access, ai


@contextmanager
def reference_database():
    """Ein gemeinsames Referenzschema für Startprüfung und Offline-Rückspiel."""
    with closing(sqlite3.connect(":memory:")) as model:
        model.executescript(SQL)
        for mod in _modules():
            mod.init(model)
        yield model


def schema(conn):
    """Tabellen, explizite Indizes und weitere Anwendungsobjekte samt Definition."""
    sql = """SELECT type,name,sql FROM sqlite_master WHERE name NOT GLOB 'sqlite_*'
             ORDER BY type, name"""
    # Einrückung ist unwesentlich. Leerzeichen in Standardwerten und anderen
    # SQL-Literalen bleiben Teil der Definition.
    def normalized(text):
        return " ".join(re.findall(r"'(?:''|[^'])*'|[^\s']+", text or ""))
    return [(kind, name, normalized(text)) for kind, name, text in conn.execute(sql)]


@lru_cache(maxsize=1)
def reference_schema():
    with reference_database() as model:
        return schema(model)


@lru_cache(maxsize=1)
def _legacy_schemas():
    """Version 1 mit vollständigem Kern und jeweils vollständig eingebundenen Modulen."""
    from . import access
    with closing(sqlite3.connect(":memory:")) as model:
        model.executescript(SQL)
        known = frozenset(schema(model))
        variants = {known}
        for mod in _modules():
            mod.init(model)
            current = frozenset(schema(model))
            additions = [current - known]
            if mod is access:
                # Vor Einführung der Standortverknüpfungen fehlte nur access_links.
                additions.append(frozenset(r for r in additions[0] if r[1] != "access_links"))
            variants.update(base | extra for base in tuple(variants) for extra in additions)
            known = current
    return variants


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
    ensure(not conn.execute("PRAGMA foreign_key_check").fetchone(),
           "Fehlende Datenverweise im Bestand.", code="START_VERSION")
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    for table,parent,child_id,parent_id in _site_links():
        # Ältere Bestände können vor der Initialisierung noch einzelne Modultabellen vermissen.
        if table not in tables or parent not in tables:
            continue
        bad = conn.execute(f"""SELECT 1 FROM {table} AS a JOIN {parent} AS b
            ON a.{child_id}=b.{parent_id}
            WHERE a.site IS NOT NULL AND a.site IS NOT b.site LIMIT 1""").fetchone()
        ensure(not bad,"Ein Datenverweis gehört zu einem anderen Standort.",code="START_VERSION")
    if "fin_invoices" in tables:
        # Der Vertrag bestimmt das Mitglied. Eine abweichende zahlende Person
        # aus participants ist dafür unerheblich.
        bad = conn.execute("""SELECT 1 FROM fin_invoices AS i JOIN contracts AS c
            ON c.id=i.contract_id WHERE i.member_id IS NOT c.member_id LIMIT 1""").fetchone()
        ensure(not bad,"Beleg und Vertrag gehören zu verschiedenen Mitgliedern.",code="START_VERSION")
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
    for prefix in (store.PROFILE,store.BRAND):
        with closing(db.cursor()) as cursor:
            for key,raw in cursor.execute("SELECT key,value FROM meta WHERE key GLOB ?",(prefix+"*",)):
                site=key[len(prefix):]
                ensure(site in SITES, message, code="START_VERSION")
                if prefix == store.BRAND:
                    branding.stored(site,raw)
    for prefix in store.SITE_PREFIXES:
        allowed = SITES + ("all",) if prefix == store.OPS else SITES
        exclude = " AND key NOT GLOB ?"*len(allowed)
        bad = db.execute("SELECT 1 FROM meta WHERE key GLOB ?" + exclude + " LIMIT 1",
                         (prefix+"*", *(prefix+site+".*" for site in allowed))).fetchone()
        ensure(not bad, message, code="START_VERSION")


def inspect_contents(conn, *, expected=None, preparing_restore=False, mode=None):
    """Prüft einen SQLite-Lesestand. Nur ein regulärer Start darf anlegen oder ergänzen."""
    from . import settings322
    conn.execute("PRAGMA trusted_schema=OFF")
    ensure(conn.execute("PRAGMA application_id").fetchone()[0] == 0,
           "Fremder Datenbestand. Für Laborbestände den Simulator starten.", code="START_MODE")
    ensure(conn.execute("PRAGMA user_version").fetchone()[0] == 0,
           "Unbekannte SQLite-Datenbankversion.", code="START_VERSION")
    if expected is not None and not conn.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone():
        return "new"
    actual = schema(conn)
    legacy = actual != reference_schema()
    if legacy:
        ensure(expected is not None and frozenset(actual) in _legacy_schemas(),
               "Fremde Datei oder abweichende Datenbankstruktur.", code="START_VERSION")

    if not preparing_restore:
        ensure(not conn.execute("SELECT 1 FROM meta WHERE key=?", (RESTORE_PENDING,)).fetchone(),
               "Postfachabgleich nach Rückspiel ausstehend. Wiederherstellen starten und "
               "Freigabe für beide Studios prüfen.", code="START_MODE")
    meta = dict(conn.execute("""SELECT key,value FROM meta
        WHERE key IN ('mode','version','profile.v1','profile.instance','sim.slot')"""))
    ensure(meta.get("version") == "1" and meta.get("mode") in ("demo","leer"),
           "Fehlende Kennung oder unbekannte Datenbankversion. Passende Programmversion und "
           "geprüfte Kopie verwenden.", code="START_VERSION")
    profile, slot = meta.get("profile.v1"), meta.get("sim.slot")
    if profile is not None:
        ensure(slot is None and profile in ("local","sandbox","server-local")
               and (profile=="local") == (meta["mode"]=="demo")
               and isinstance(meta.get("profile.instance"),str)
               and re.fullmatch("[0-9a-f]{16}",meta["profile.instance"]),
               "Ungültige Kennung des Partnerprofils.", code="START_MODE")
    else:
        ensure("profile.instance" not in meta and (slot is None or
               (meta["mode"]=="demo" and isinstance(slot,str) and slot)),
               "Ungültige Profil- oder Spielstandkennung.", code="START_MODE")
    if expected is not None:
        mode, requested, game = expected
        ensure(profile==requested, "Datenbank und Partnerprofil passen nicht zusammen.", code="START_MODE")
        ensure(slot==game, "Spielstand und Startmodus passen nicht zusammen.", code="START_MODE")
    ensure(mode is None or mode==meta["mode"],
           "Datenbank und Startmodus passen nicht zusammen. Bitte Demo oder leeren "
           "Arbeitsbereich passend zum Datenbestand starten.", code="START_MODE")
    if meta["mode"] == "leer":
        ensure(not conn.execute("SELECT 1 FROM users WHERE demo!=0 LIMIT 1").fetchone(),
               "Demokonto im Arbeitsbereich erkannt.", code="START_MODE")
    check_site_keys(conn, preparing_restore=preparing_restore)
    check_site_links(conn)
    try:
        settings322.verify_history(conn)
    except (ValueError,TypeError,RecursionError) as exc:
        raise AppError(
            "Standortprofil oder Verlauf gehört zu einem anderen Format oder ist beschädigt. "
            "Eine Sicherung mit der passenden Version prüfen und nur eine übertragene Kopie öffnen.",
            code="START_VERSION") from exc
    return "legacy" if legacy else "current"


def _inspect_readonly(path, expected, *, immutable):
    uri = path.resolve().as_uri() + "?mode=ro" + ("&immutable=1" if immutable else "")
    with closing(sqlite3.connect(uri,uri=True,timeout=12)) as conn:
        conn.execute("PRAGMA query_only=ON")
        conn.execute("BEGIN")
        inspect_contents(conn, expected=expected)


def _check_sites(path, *, expected=None):
    """Geschlossene Dateien ohne neue Begleitdateien prüfen. Offenes WAL mit SQLite lesen."""
    if not path.is_file() or not path.stat().st_size:
        return
    wal, shm, journal = (Path(str(path)+suffix) for suffix in ("-wal","-shm","-journal"))
    try:
        if wal.exists() and not shm.exists():
            # SQLite legt den fehlenden WAL-Index auch im Lesemodus an. Bei einer
            # unvollständig geschlossenen Kopie ausschließlich im Prüfverzeichnis.
            import shutil, tempfile
            with tempfile.TemporaryDirectory() as folder:
                copy = Path(folder)/"stand.sqlite3"
                try:
                    shutil.copyfile(path,copy)
                    shutil.copyfile(wal,str(copy)+"-wal")
                except FileNotFoundError:
                    # Der letzte parallele Start kann das WAL gerade beendet haben.
                    if not wal.exists() and path.is_file():
                        return _inspect_readonly(path, expected, immutable=not journal.exists())
                    raise
                _inspect_readonly(copy, expected, immutable=False)
        else:
            _inspect_readonly(path, expected, immutable=not wal.exists() and not journal.exists())
    except sqlite3.DatabaseError as exc:
        if getattr(exc,"sqlite_errorcode",0) & 255 in (sqlite3.SQLITE_NOTADB,sqlite3.SQLITE_CORRUPT):
            raise AppError("Unbekannte oder beschädigte SQLite-Datei.",code="START_VERSION") from exc
        raise


def _enable_wal(conn):
    """Konkurrierende Erststarts können sich beim exklusiven Moduswechsel begegnen."""
    deadline = monotonic()+10
    while True:
        try:
            mode = conn.execute("PRAGMA journal_mode=WAL").fetchone()[0]
            ensure(mode in ("wal","memory"),"SQLite-Journalmodus prüfen.",code="START_MODE")
            return
        except sqlite3.OperationalError as exc:
            if getattr(exc,"sqlite_errorcode",0) & 255 != sqlite3.SQLITE_BUSY or monotonic() >= deadline:
                raise
            sleep(.02)


def setup(path=None,demo=True,simulator=False,*,profile=None):
    path = Path(path or default_path())
    ensure(not simulator or demo,"Spielwelt nur mit Testdaten.",code="START_MODE")
    ensure(profile is None or (not simulator and profile in ("local","sandbox","server-local")
           and (profile=="local")==demo), "Partnerprofil und Startmodus prüfen.",code="START_MODE")
    expected = ("demo" if demo else "leer", profile, path.name if simulator else None)
    _check_sites(path, expected=expected)
    private_directory(path.parent, windows_mode=0o777)
    if str(path) != ":memory:" and not path.exists():
        reserve_database(path)
    with closing(connect(path)) as db:
        # Zwischen Vorprüfung und Schreibreservierung kann ein zweiter Start
        # die Datei angelegt oder geändert haben. Der gesperrte Stand entscheidet.
        db.execute("BEGIN IMMEDIATE")
        try:
            state = inspect_contents(db, expected=expected)
            if state == "new":
                for stmt in SQL.split(';'):
                    if stmt.strip(): db.execute(stmt)
                seed(db,demo)
                if simulator:
                    db.execute("INSERT INTO meta(key,value) VALUES('sim.slot',?)",(path.name,))
                if profile is not None:
                    db.execute("INSERT INTO meta VALUES('profile.v1',?)",(profile,))
                    db.execute("INSERT INTO meta VALUES('profile.instance',?)",(secrets.token_hex(8),))
            if state != "current":
                for mod in _modules():
                    mod.init(db)
                if state=="new" and demo:
                    for site in SITES:
                        for mod in _modules():
                            mod.seed(db,site)
                ensure(schema(db)==reference_schema(),"Unvollständige Einrichtung.",code="START_VERSION")
            db.commit()
        except BaseException:
            db.rollback()
            raise
        # SQLite kann den Journalmodus nur außerhalb der Transaktion ändern.
        _enable_wal(db)
