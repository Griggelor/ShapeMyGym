"""Optionale Kursverwaltung im privaten PostgreSQL-Prüfcluster. Keine Verbindung zu einem Studio."""
from dataclasses import dataclass
from datetime import datetime
import re

from . import member, operations, pgspeicher330 as pg
from .common import SITES, berlin, ensure, now


_SCHEMA = """
CREATE SCHEMA smg331;
CREATE TABLE smg331.schema_version (version integer PRIMARY KEY CHECK (version=1));
INSERT INTO smg331.schema_version VALUES (1);
CREATE TABLE smg331.courses (
    run_id text, site text, course_id bigint CHECK (course_id>0),
    starts text NOT NULL, capacity integer NOT NULL CHECK (capacity>0),
    revision bigint NOT NULL DEFAULT 0 CHECK (revision>=0),
    PRIMARY KEY (run_id,site,course_id),
    FOREIGN KEY (run_id,site) REFERENCES smg330.site_state
);
CREATE TABLE smg331.accounts (
    run_id text, site text, actor text, member_id bigint CHECK (member_id>0),
    enabled boolean NOT NULL DEFAULT true,
    PRIMARY KEY (run_id,site,actor,member_id),
    UNIQUE (run_id,site,actor),
    FOREIGN KEY (run_id,site) REFERENCES smg330.site_state
);
CREATE TABLE smg331.receipts (
    run_id text, site text, actor text, member_id bigint,
    request_id text CHECK (request_id ~ '^[A-Za-z0-9._:-]{8,100}$'),
    course_id bigint NOT NULL, revision bigint NOT NULL CHECK (revision>0),
    intent text NOT NULL CHECK (intent IN ('book','wait','cancel')),
    generation bigint NOT NULL CHECK (generation>0), recorded_utc text NOT NULL,
    PRIMARY KEY (run_id,site,actor,member_id,request_id),
    UNIQUE (run_id,site,course_id,revision),
    UNIQUE (run_id,site,course_id,revision,member_id),
    FOREIGN KEY (run_id,site,actor,member_id) REFERENCES smg331.accounts,
    FOREIGN KEY (run_id,site,course_id) REFERENCES smg331.courses
);
CREATE TABLE smg331.places (
    run_id text, site text, course_id bigint, member_id bigint, joined_at bigint NOT NULL,
    PRIMARY KEY (run_id,site,course_id,member_id),
    UNIQUE (run_id,site,course_id,joined_at),
    FOREIGN KEY (run_id,site,course_id,joined_at,member_id)
        REFERENCES smg331.receipts(run_id,site,course_id,revision,member_id)
);
"""


def _allowed(condition):
    ensure(condition, "Für dieses Mitglied oder diesen Standort fehlt die Freigabe.",
           status=403, code="ACCESS_DENIED")


def _generation(conn, lab):
    row = conn.execute("""SELECT generation FROM smg330.control
        WHERE run_id=%s AND generation=%s AND writer_id=%s FOR SHARE""",
        (lab.key, lab.generation, lab.writer_id)).fetchone()
    ensure(row, "Schreibgeneration abgelöst.", status=503, code="STALE_WRITER")


def _timestamp(value,pattern):
    if type(value) is not str:
        return False
    try:
        return datetime.strptime(value,pattern).strftime(pattern)==value
    except ValueError:
        return False


def _course(site,cid,starts,capacity):
    operations._identifier(cid)
    ensure(site in SITES and type(capacity) is int and 1 <= capacity <= 10000 and
           _timestamp(starts,"%Y-%m-%dT%H:%M"), "Kursdaten prüfen.")


def prepare(lab, role, courses, accounts):
    """Erstbefüllung unter einer neuen Laborkennung. Keine Migration regulärer Bestände."""
    pg._admin(role)
    with pg._transaction() as conn:
        # Nur die Erstanlage serialisieren, auch bei gleichzeitig startenden Laboren.
        conn.execute("SELECT pg_advisory_xact_lock(331,1)")
        lab._lock(conn)
        if conn.execute("SELECT to_regnamespace('smg331') IS NULL").fetchone()[0]:
            conn.execute(_SCHEMA)
        ensure(conn.execute("SELECT version FROM smg331.schema_version").fetchall() == [(1,)],
               "Unbekannte Version der Kursverwaltung.")
        ensure(courses and accounts and not conn.execute(
            "SELECT 1 FROM smg331.courses WHERE run_id=%s LIMIT 1", (lab.key,)).fetchone(),
            "Ein neuer Kursbestand wird benötigt.")
        for site, cid, starts, capacity in courses:
            _course(site,cid,starts,capacity)
            conn.execute("""INSERT INTO smg331.courses(run_id,site,course_id,starts,capacity)
                VALUES (%s,%s,%s,%s,%s)""", (lab.key,site,cid,starts,capacity))
        for site, actor, mid in accounts:
            Account(lab, site, actor, mid)
            conn.execute("""INSERT INTO smg331.accounts(run_id,site,actor,member_id)
                VALUES (%s,%s,%s,%s)""", (lab.key,site,actor,mid))


def set_enabled(lab, role, site, actor, enabled):
    pg._admin(role)
    ensure(site in SITES and type(enabled) is bool and type(actor) is str)
    with pg._transaction() as conn:
        _generation(conn, lab)
        _allowed(conn.execute("""UPDATE smg331.accounts SET enabled=%s
            WHERE run_id=%s AND site=%s AND actor=%s""", (enabled,lab.key,site,actor)).rowcount == 1)


def _minute():
    return berlin().strftime("%Y-%m-%dT%H:%M")


def _view(cid, starts, capacity, revision, members, mid):
    position = members.index(mid) + 1 if mid in members else 0
    return dict(id=cid, starts=starts, capacity=capacity, revision=revision, booked=len(members),
                position=position, waiting=max(0,position-capacity))


def _command(body):
    ensure(type(body) is dict and set(body)=={"id","intent","revision","version","request_id"},
           "Felder des Buchungsauftrags prüfen.")
    ensure(type(body["version"]) is int and body["version"] == 1, "Version der Mitgliederschnittstelle prüfen.")
    operations._identifier(body["id"])
    ensure(body["intent"] in ("book","wait","cancel") and type(body["revision"]) is int
           and 0 <= body["revision"] < 2**63-1, "Buchungsart und Revision prüfen.")
    ensure(type(body["request_id"]) is str and re.fullmatch(r"[a-zA-Z0-9._:-]{8,100}", body["request_id"]),
           "Vorgangskennung prüfen.")
    return body["id"], body["intent"], body["revision"], body["request_id"]


@dataclass(frozen=True)
class Account:
    """Nur aus einem vom Server geprüften Kontext ableiten. Kein Konto im Auftragsinhalt."""
    lab: pg.Lab
    site: str
    actor: str
    mid: int

    def __post_init__(self):
        _allowed(type(self.lab) is pg.Lab and self.site in SITES and type(self.actor) is str
                 and re.fullmatch(r"[a-z0-9_-]{1,48}",self.actor) and type(self.mid) is int and 0 < self.mid < 10**18)

    @classmethod
    def from_context(cls, lab, ctx):
        _allowed(ctx.get("role") == "member" and ctx.get("demo") is True)
        return cls(lab,ctx.get("site"),ctx.get("user"),ctx.get("member_id"))

    def _authorize(self, conn):
        _generation(conn, self.lab)
        # Dieselbe Kennung darf auch bei verschiedenen Kursen nur einmal wirken.
        # Die Kontosperre ordnet außerdem Auftrag und Rechteentzug.
        _allowed(conn.execute("""SELECT 1 FROM smg331.accounts WHERE run_id=%s AND site=%s
            AND actor=%s AND member_id=%s AND enabled FOR UPDATE""",
            (self.lab.key,self.site,self.actor,self.mid)).fetchone())

    def _members(self, conn, cid):
        return [r[0] for r in conn.execute("""SELECT member_id FROM smg331.places
            WHERE run_id=%s AND site=%s AND course_id=%s ORDER BY joined_at""",
            (self.lab.key,self.site,cid)).fetchall()]

    def courses(self):
        with pg._transaction() as conn:
            self._authorize(conn)
            rows = conn.execute("""SELECT course_id,starts,capacity,revision FROM smg331.courses
                WHERE run_id=%s AND site=%s AND starts>%s ORDER BY starts,course_id FOR SHARE""",
                (self.lab.key,self.site,_minute())).fetchall()
            return [_view(*row,self._members(conn,row[0]),self.mid) for row in rows]

    def submit(self, body):
        with pg._transaction(self._after_commit) as conn:
            result = self._submit(conn, body)
            self._before_commit()
        return result

    def _submit(self, conn, body):
        cid,intent,revision,rid = _command(body)
        self._authorize(conn)
        order = self.lab.key,self.site,self.actor,self.mid,rid
        old = conn.execute("""SELECT course_id,intent,revision FROM smg331.receipts
            WHERE run_id=%s AND site=%s AND actor=%s AND member_id=%s AND request_id=%s""",order).fetchone()
        result = dict(id=cid,intent=intent,revision=revision+1,version=1)
        if old is not None:
            ensure(old == (cid,intent,revision+1), "Vorgangskennung bereits anders verwendet.")
            return dict(result,duplicate=True)
        course = self.lab.key,self.site,cid
        row = conn.execute("""SELECT starts,capacity,revision FROM smg331.courses
            WHERE run_id=%s AND site=%s AND course_id=%s FOR UPDATE""",course).fetchone()
        ensure(row and row[0] > _minute(), "Dieser Termin ist nicht mehr verfügbar.")
        current = _view(cid,*row,self._members(conn,cid),self.mid)
        member.check_booking(current, revision, intent)
        # Die Quittung ist zugleich der unveränderliche Buchungsverlauf dieser Übung.
        conn.execute("""INSERT INTO smg331.receipts
            (run_id,site,actor,member_id,request_id,course_id,revision,intent,generation,recorded_utc)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (*order,cid,revision+1,intent,self.lab.generation,now()))
        if intent=="cancel":
            ensure(conn.execute("""DELETE FROM smg331.places WHERE run_id=%s AND site=%s
                AND course_id=%s AND member_id=%s""",(*course,self.mid)).rowcount == 1)
        else:
            conn.execute("""INSERT INTO smg331.places(run_id,site,course_id,member_id,joined_at)
                VALUES (%s,%s,%s,%s,%s)""", (*course,self.mid,revision+1))
        ensure(conn.execute("""UPDATE smg331.courses SET revision=revision+1
            WHERE run_id=%s AND site=%s AND course_id=%s AND revision=%s""",(*course,revision)).rowcount == 1)
        return result

    def _before_commit(self):
        """Abbruchpunkt der Prozessprobe vor der Bestätigung."""

    def _after_commit(self):
        """Abbruchpunkt der Prozessprobe vor der Antwort."""


@dataclass(frozen=True)
class Stand:
    courses: tuple
    accounts: tuple
    places: tuple
    receipts: tuple


def read(conn, lab):
    """Nur unter einer Schreibsperre oder bei ruhender Replikation vergleichen."""
    params = (lab.key,)
    result = Stand(
        tuple(conn.execute("""SELECT site,course_id,starts,capacity,revision FROM smg331.courses
            WHERE run_id=%s ORDER BY site,course_id""",params).fetchall()),
        tuple(conn.execute("""SELECT site,actor,member_id,enabled FROM smg331.accounts
            WHERE run_id=%s ORDER BY site,actor,member_id""",params).fetchall()),
        tuple(conn.execute("""SELECT site,course_id,member_id,joined_at FROM smg331.places
            WHERE run_id=%s ORDER BY site,course_id,joined_at""",params).fetchall()),
        tuple(conn.execute("""SELECT site,course_id,member_id,actor,request_id,intent,revision,generation,recorded_utc
            FROM smg331.receipts WHERE run_id=%s ORDER BY site,course_id,revision""",params).fetchall()))
    verify(result, lab.generation)
    return result


def verify(stand, generation):
    """Belegung und Revisionen ausschließlich aus den bestätigten Aufträgen rekonstruieren."""
    ensure(type(generation) is int and 1 <= generation < 2**63 and
           stand.courses and stand.accounts, "Unvollständiger Kursbestand.")
    for site,cid,starts,capacity,revision in stand.courses:
        _course(site,cid,starts,capacity)
        ensure(type(revision) is int and 0 <= revision < 2**63)
    for site,actor,mid,enabled in stand.accounts:
        ensure(site in SITES and type(actor) is str and re.fullmatch(r"[a-z0-9_-]{1,48}",actor)
               and type(mid) is int and 0 < mid < 10**18 and type(enabled) is bool)
    for site,cid,mid,joined in stand.places:
        operations._identifier(cid)
        operations._identifier(mid)
        ensure(type(joined) is int and joined>0)
    ensure(len({(s,a) for s,a,_,_ in stand.accounts})==len(stand.accounts))
    catalog = {(s,c):(starts,cap,rev) for s,c,starts,cap,rev in stand.courses}
    accounts = {(s,actor,mid) for s,actor,mid,_ in stand.accounts}
    ensure(len(catalog)==len(stand.courses) and len(accounts)==len(stand.accounts))
    seen = set()
    rows = {key:{} for key in catalog}
    versions = {key:0 for key in catalog}
    prior = {key:1 for key in catalog}
    for site,cid,mid,actor,rid,intent,rev,writer,stamp in stand.receipts:
        operations._identifier(cid)
        operations._identifier(mid)
        ensure(type(writer) is int and type(rid) is str and re.fullmatch(r"[a-zA-Z0-9._:-]{8,100}",rid)
               and _timestamp(stamp,"%Y-%m-%dT%H:%M:%SZ"),"Ungültige Quittungsdaten.")
        key = site,cid
        identity = site,actor,mid,rid
        ensure(key in catalog and (site,actor,mid) in accounts and identity not in seen and
               type(rev) is int and rev==versions[key]+1 and prior[key] <= writer <= generation,
               "Quittung fehlt oder ist falsch zugeordnet.")
        starts,cap,_ = catalog[key]
        active = rows[key]
        member.check_booking(_view(cid,starts,cap,rev-1,list(active),mid),rev-1,intent)
        if intent=="cancel":
            del active[mid]
        else:
            active[mid]=rev
        seen.add(identity)
        versions[key]=rev
        prior[key]=writer
    expected = tuple((s,c,mid,rev) for s,c in sorted(rows) for mid,rev in rows[s,c].items())
    ensure(expected==stand.places and all(versions[key]==value[2] for key,value in catalog.items()),
           "Kursstand und Quittungen stimmen nicht überein.")


def snapshot(lab, role):
    pg._admin(role)
    with pg._transaction() as conn:
        lab._lock(conn)
        return read(conn,lab)


@dataclass(frozen=True)
class Checkpoint:
    """Gemeinsamer Sollstand des Bewerbers vor einer kontrollierten Übergabe."""
    source: pg.Lab
    units: pg.Snapshot
    bookings: Stand


def _checkpoint(conn, lab):
    # Die exklusive Sperre der Kontrollzeile umfasst beide Fachbestände.
    bookings = read(conn, lab)
    ensure(all({row[0] for row in rows} == set(SITES)
               for rows in (bookings.courses, bookings.accounts)), "Beide Standorte prüfen.")
    return Checkpoint(lab, lab._snapshot(conn), bookings)


def checkpoint(lab, role):
    pg._admin(role)
    ensure(lab.writer_id, "Dienstkennung fehlt.")
    with pg._transaction() as conn:
        lab._lock(conn)
        return _checkpoint(conn, lab)


def handover(lab, role, target, expected):
    """Erst nach dem Commit darf das gewählte Ziel seine neue Zuordnung benutzen."""
    pg._admin(role)
    pg._writer_id(target)
    ensure(lab.writer_id and target and target != lab.writer_id, "Anderen Zieldienst angeben.")
    ensure(type(expected) is Checkpoint and expected.source == lab and
           type(expected.bookings) is Stand and type(expected.units) is pg.Snapshot,
           "Übergabestand fehlt oder gehört zu einer anderen Quelle.")
    pg._verify(expected.units)
    verify(expected.bookings, lab.generation)
    active = pg.Lab(lab.key, lab.generation+1, target)
    with pg._transaction() as conn:
        # Keine Freigabe bei einer noch offenen Buchung oder einer laufenden Wahl.
        lab._lock(conn, nowait=True)
        ensure(_checkpoint(conn, lab) == expected, "Zielbestand zuerst nachführen.",
               status=409, code="CHECKPOINT_MISMATCH")
        changed = conn.execute("""UPDATE smg330.control SET generation=%s, writer_id=%s
            WHERE run_id=%s AND generation=%s AND writer_id=%s""",
            (active.generation,target,lab.key,lab.generation,lab.writer_id))
        ensure(changed.rowcount == 1, "Übergabe nicht bestätigt.",status=503,code="STALE_WRITER")
    return active
