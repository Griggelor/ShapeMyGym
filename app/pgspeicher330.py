"""Optionales PostgreSQL-Labor. Weder Studioanschluss noch frei wählbare Verbindungen."""
from contextlib import contextmanager
from dataclasses import dataclass
import os
from pathlib import Path
import re
import secrets

from .common import AppError, SITES, ensure


# Erste Migration ausschließlich im eigenen, frischen Labor. Jede Probe erhält
# eine neue Kennung und eigene Zustandszeilen. Kein Zurücksetzen anderer Proben.
_SCHEMA = """
CREATE SCHEMA smg330;
CREATE TABLE smg330.schema_version (
    version integer PRIMARY KEY CHECK (version = 2)
);
INSERT INTO smg330.schema_version VALUES (2);
CREATE TABLE smg330.control (
    run_id text PRIMARY KEY,
    generation bigint NOT NULL CHECK (generation > 0),
    writer_id text NOT NULL CHECK (writer_id = '' OR writer_id ~ '^[0-9a-f]{32}$')
);
CREATE TABLE smg330.site_state (
    run_id text REFERENCES smg330.control,
    site text CHECK (site IN ('Nord','Sued')),
    revision bigint NOT NULL DEFAULT 0 CHECK (revision >= 0),
    total bigint NOT NULL DEFAULT 0 CHECK (total >= 0),
    PRIMARY KEY (run_id,site)
);
CREATE TABLE smg330.receipts (
    run_id text,
    site text,
    request_id text CHECK (request_id ~ '^[A-Za-z0-9_-]{8,64}$'),
    units integer NOT NULL CHECK (units BETWEEN 1 AND 1000),
    revision bigint NOT NULL CHECK (revision > 0),
    total bigint NOT NULL CHECK (total >= units),
    generation bigint NOT NULL CHECK (generation > 0),
    PRIMARY KEY (run_id,site,request_id),
    UNIQUE (run_id,site,revision),
    FOREIGN KEY (run_id,site) REFERENCES smg330.site_state
);
CREATE FUNCTION smg330.submit(
    p_run text, p_generation bigint, p_site text, p_request text, p_revision bigint, p_units integer, p_writer text
) RETURNS TABLE (saved_revision bigint, saved_total bigint, saved_generation bigint, repeated boolean)
LANGUAGE plpgsql AS $submit$
DECLARE
    previous smg330.receipts%ROWTYPE;
    current_revision bigint;
BEGIN
    -- FOR SHARE lässt andere Standorte parallel arbeiten. Ein Generationswechsel
    -- benötigt die exklusive Sperre derselben Zeile, bis der Auftrag beendet ist.
    PERFORM 1 FROM smg330.control
        WHERE run_id=p_run AND generation=p_generation AND writer_id=p_writer FOR SHARE;
    IF NOT FOUND THEN
        RAISE EXCEPTION USING ERRCODE='SM001', MESSAGE='generation';
    END IF;
    SELECT revision INTO current_revision FROM smg330.site_state
        WHERE run_id=p_run AND site=p_site FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION USING ERRCODE='SM002', MESSAGE='site';
    END IF;
    SELECT * INTO previous FROM smg330.receipts
        WHERE run_id=p_run AND site=p_site AND request_id=p_request;
    IF FOUND THEN
        IF previous.units <> p_units OR previous.revision - 1 <> p_revision THEN
            RAISE EXCEPTION USING ERRCODE='SM003', MESSAGE='request';
        END IF;
        RETURN QUERY SELECT previous.revision, previous.total, previous.generation, true;
        RETURN;
    END IF;
    IF current_revision <> p_revision THEN
        RAISE EXCEPTION USING ERRCODE='SM003', MESSAGE='revision';
    END IF;
    UPDATE smg330.site_state SET revision=revision+1, total=total+p_units
        WHERE run_id=p_run AND site=p_site
        RETURNING revision,total INTO saved_revision,saved_total;
    INSERT INTO smg330.receipts(run_id,site,request_id,units,revision,total,generation)
        VALUES(p_run,p_site,p_request,p_units,saved_revision,saved_total,p_generation);
    saved_generation := p_generation;
    repeated := false;
    RETURN NEXT;
END;
$submit$;
"""


def _labor():
    """Nur der privat angelegte Wegwerfcluster, ohne DSN oder TCP-Ausweichweg."""
    raw = os.environ.get("SMG_PG_LAB","")
    message = "Privates PostgreSQL-Labor mit lokalem Socket erforderlich."
    ensure(os.name=="posix" and re.fullmatch(r"/[A-Za-z0-9_./-]+",raw)
           and not any(k in os.environ for k in ("PGHOSTADDR","PGSERVICE","PGSERVICEFILE")),message)
    path = Path(raw)
    ensure(path.resolve()==path and path.is_dir() and path.stat().st_uid==os.getuid()
           and not path.stat().st_mode & 0o077 and (path/"data"/"PG_VERSION").is_file()
           and not (path/"data").is_symlink() and (path/".s.PGSQL.5432").is_socket()
           and not (path/".s.PGSQL.5432").is_symlink(),message)
    return path


@contextmanager
def _transaction(after_commit=None):
    root = _labor()
    try:
        import psycopg
    except ImportError:
        raise AppError("Im PostgreSQL-Prüfjob fehlt psycopg 3.") from None
    try:
        with psycopg.connect(host=str(root),port=5432,dbname="smg_labor",user="smg_labor",
                             connect_timeout=5,application_name="smg330",autocommit=True) as conn:
            with conn.transaction():
                conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
                conn.execute("SET LOCAL lock_timeout='8s'")
                conn.execute("SET LOCAL statement_timeout='15s'")
                conn.execute("SET LOCAL synchronous_commit=on")
                row = conn.execute("""SELECT current_database(), current_user, inet_server_addr(),
                                      current_setting('listen_addresses'),current_setting('data_directory')""").fetchone()
                ensure(row==("smg_labor","smg_labor",None,"",str(root/"data")),
                       "Der Server gehört nicht zum privaten Prüflabor.")
                yield conn
            if after_commit is not None:
                after_commit()
    except psycopg.Error as error:
        # Keine Treibermeldung mit Verbindungsdaten oder SQL in der Antwort.
        if error.sqlstate in ("SM003","23505","40001"):
            raise AppError("Auftrag oder Standortrevision widerspricht dem gespeicherten Stand.",
                           status=409,code="DB_CONFLICT") from None
        if error.sqlstate=="SM002":
            raise AppError("Standort nicht freigegeben.",status=403,code="ACCESS_DENIED") from None
        if error.sqlstate=="SM001":
            raise AppError("Schreibgeneration abgelöst.",status=503,code="STALE_WRITER") from None
        if error.sqlstate=="55P03":
            raise AppError("Eine andere Prüftransaktion ist noch aktiv.",status=503,code="LAB_LOCKED") from None
        if error.sqlstate and re.fullmatch(r"[A-Z0-9]{5}",error.sqlstate):
            raise AppError("Fehler im Prüflabor mit SQLSTATE "+error.sqlstate,
                           status=503,code="LAB_DATABASE") from None
        raise AppError("PostgreSQL-Prüflabor nicht verfügbar. Auftragsstand prüfen.",
                       status=503,code="DB_BUSY") from None


@dataclass(frozen=True)
class Order:
    site: str
    request_id: str
    revision: int
    units: int

    def __post_init__(self):
        ensure(type(self.site) is str and self.site in SITES and type(self.request_id) is str
               and re.fullmatch(r"[A-Za-z0-9_-]{8,64}",self.request_id)
               and type(self.revision) is int and 0 <= self.revision < 2**53
               and type(self.units) is int and 1 <= self.units <= 1000,
               "Standort, Vorgangskennung, Revision und Anzahl der Testeinheiten prüfen.")


@dataclass(frozen=True)
class Receipt:
    site: str
    request_id: str
    units: int
    revision: int
    total: int
    generation: int


@dataclass(frozen=True)
class Snapshot:
    generation: int
    receipts: tuple
    totals: tuple


def _admin(role):
    ensure(role=="admin","Nur die Laborleitung darf diesen Vorgang ausführen.",
           status=403,code="ACCESS_DENIED")


def _assignment(key,generation):
    ensure(type(key) is str and re.fullmatch(r"[0-9a-f]{32}",key)
           and type(generation) is int and 1 <= generation < 2**63,"Laborzuordnung prüfen.")


def _writer_id(value):
    ensure(type(value) is str and (not value or re.fullmatch(r"[0-9a-f]{32}", value)),
           "Dienstkennung prüfen.")


def _new(conn, writer_id=""):
    _writer_id(writer_id)
    if conn.execute("SELECT to_regnamespace('smg330') IS NULL").fetchone()[0]:
        conn.execute(_SCHEMA)
    ensure(conn.execute("SELECT version FROM smg330.schema_version").fetchall()==[(2,)],
           "Unbekannte Laborversion.")
    key = secrets.token_hex(16)
    conn.execute("INSERT INTO smg330.control VALUES (%s,1,%s)",(key,writer_id))
    for site in SITES:
        conn.execute("INSERT INTO smg330.site_state(run_id,site) VALUES (%s,%s)",(key,site))
    return key


def _submit(conn,key,generation,order,writer_id=""):
    saved = conn.execute("SELECT * FROM smg330.submit(%s,%s::bigint,%s,%s,%s::bigint,%s::integer,%s)",
                         (key,generation,order.site,order.request_id,order.revision,order.units,writer_id)).fetchone()
    rev,total,original,repeat = saved
    return Receipt(order.site,order.request_id,order.units,rev,total,original),repeat


@dataclass(frozen=True)
class Writer:
    """Ein Labor-Arbeitsplatz erhält die Generation nur beim Start zugeteilt."""
    key: str
    generation: int
    site: str
    role: str
    writer_id: str = ""

    def __post_init__(self):
        _assignment(self.key,self.generation)
        _writer_id(self.writer_id)
        ensure(self.role in ("admin","service") and self.site in SITES,
               "Keine Schreibfreigabe.",status=403,code="ACCESS_DENIED")

    def submit(self, order):
        ensure(type(order) is Order and order.site==self.site,
               "Standort nicht freigegeben.",status=403,code="ACCESS_DENIED")
        with _transaction(self._after_commit) as conn:
            result = _submit(conn,self.key,self.generation,order,self.writer_id)
            self._before_commit()
        return result

    def _before_commit(self):
        """Nur die Abbruchprobe hält die Transaktion hier an."""

    def _after_commit(self):
        """Nur die Abbruchprobe beendet hier den Prozess bei noch offener Verbindung."""


@dataclass(frozen=True)
class Lab:
    key: str
    generation: int
    writer_id: str = ""

    def __post_init__(self):
        _assignment(self.key,self.generation)
        _writer_id(self.writer_id)

    @classmethod
    def create(cls,role,*,writer_id=""):
        _admin(role)
        with _transaction() as conn:
            key = _new(conn,writer_id)
        return cls(key,1,writer_id)

    def writer(self,role,site):
        return Writer(self.key,self.generation,site,role,self.writer_id)

    def switch(self,role):
        _admin(role)
        with _transaction() as conn:
            # Die alte Umschaltung darf eine zielgebundene Freigabe nicht umgehen.
            ensure(not self.writer_id, "Zielgebundene Übergabe erforderlich.",status=403,code="ACCESS_DENIED")
            self._lock(conn, nowait=True)
            next_generation = conn.execute("""UPDATE smg330.control SET generation=generation+1
                WHERE run_id=%s RETURNING generation""",(self.key,)).fetchone()[0]
        return Lab(self.key,next_generation)

    def snapshot(self,role):
        _admin(role)
        with _transaction() as conn:
            self._lock(conn)
            return self._snapshot(conn)

    def _lock(self, conn, *, nowait=False):
        sql = """SELECT generation FROM smg330.control
            WHERE run_id=%s AND generation=%s AND writer_id=%s FOR UPDATE"""
        row = conn.execute(sql + (" NOWAIT" if nowait else ""),
                           (self.key,self.generation,self.writer_id)).fetchone()
        ensure(row,"Schreibgeneration abgelöst.",status=503,code="STALE_WRITER")

    def _snapshot(self, conn):
        entries = conn.execute("""SELECT site,request_id,units,revision,total,generation
            FROM smg330.receipts WHERE run_id=%s ORDER BY generation,site,revision""",(self.key,)).fetchall()
        totals = conn.execute("""SELECT site,revision,total FROM smg330.site_state
            WHERE run_id=%s ORDER BY site""",(self.key,)).fetchall()
        snapshot = Snapshot(self.generation,tuple(Receipt(*entry) for entry in entries),tuple(totals))
        _verify(snapshot)
        return snapshot

    @classmethod
    def restore(cls,role,snapshot):
        """Rückspiel in eine andere Kennung. Der Ursprung bleibt unverändert."""
        _admin(role)
        _verify(snapshot)
        with _transaction() as conn:
            key = _new(conn)
            for entry in snapshot.receipts:
                conn.execute("UPDATE smg330.control SET generation=%s WHERE run_id=%s",(entry.generation,key))
                order = Order(entry.site,entry.request_id,entry.revision-1,entry.units)
                ensure(_submit(conn,key,entry.generation,order)==(entry,False),"Quittung weicht ab.")
            conn.execute("UPDATE smg330.control SET generation=%s WHERE run_id=%s",(snapshot.generation,key))
        return cls(key,snapshot.generation)


def _verify(snapshot):
    ensure(type(snapshot) is Snapshot and type(snapshot.generation) is int
           and 1 <= snapshot.generation < 2**63 and type(snapshot.receipts) is tuple,
           "Ungültiger Laborstand.")
    totals = {site:(0,0) for site in SITES}
    seen = set()
    generation = 1
    for item in snapshot.receipts:
        ensure(type(item) is Receipt and type(item.generation) is int and generation <= item.generation <= snapshot.generation
               and type(item.revision) is int and type(item.total) is int,"Quittungsfolge prüfen.")
        Order(item.site,item.request_id,item.revision-1,item.units)
        revision,total = totals[item.site]
        ident = (item.site,item.request_id)
        ensure(ident not in seen and item.revision==revision+1 and item.total==total+item.units,
               "Quittung doppelt, lückenhaft oder mit falscher Summe.")
        generation = item.generation
        seen.add(ident)
        totals[item.site] = (item.revision,item.total)
    ensure(snapshot.totals==tuple((site,*totals[site]) for site in SITES)
           and all(type(n) is int for row in snapshot.totals for n in row[1:]),"Standortsummen prüfen.")
