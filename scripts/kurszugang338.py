"""Gemeinsame Kursfreigaben für getrennte Anmeldedienste im privaten PostgreSQL-Labor."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import dataclass
from datetime import timedelta
import hashlib
import json
from pathlib import Path
import secrets
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app import db, mobile, pgkurse331 as courses, pgspeicher330 as pg
from app.common import AppError, SITES, berlin, ensure
from scripts.pgkursprobe331 import Portal as DemoPortal, actors, body, check, expect

WINDOW, LIMIT = 60, 5

_SCHEMA = """
CREATE SCHEMA smg338;
CREATE TABLE smg338.schema_version (version integer PRIMARY KEY CHECK (version=1));
INSERT INTO smg338.schema_version VALUES(1);
CREATE TABLE smg338.admissions (
    run_id text, site text, actor text, member_id bigint,
    generation bigint NOT NULL CHECK(generation>0),
    handle bytea NOT NULL CHECK(octet_length(handle)=32),
    portal_ref bytea NOT NULL CHECK(octet_length(portal_ref)=32),
    started bigint NOT NULL, ends bigint NOT NULL CHECK(ends>started), used bigint NOT NULL CHECK(used>=started),
    revoked boolean NOT NULL DEFAULT false,
    PRIMARY KEY(run_id,handle),
    FOREIGN KEY(run_id,site,actor,member_id) REFERENCES smg331.accounts
);
CREATE INDEX recent338 ON smg338.admissions(run_id,site,actor,started);
CREATE FUNCTION smg338.revoke_account() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    UPDATE smg338.admissions SET revoked=true
      WHERE run_id=NEW.run_id AND site=NEW.site AND actor=NEW.actor AND NOT revoked;
    RETURN NEW;
END;
$$;
CREATE TRIGGER blocked338 AFTER UPDATE OF enabled ON smg331.accounts
    FOR EACH ROW WHEN (NOT NEW.enabled) EXECUTE FUNCTION smg338.revoke_account();
"""


def install(lab, role):
    pg._admin(role)
    with pg._transaction() as conn:
        courses._generation(conn,lab)
        conn.execute("SELECT pg_advisory_xact_lock(338,1)")
        if conn.execute("SELECT to_regnamespace('smg338') IS NULL").fetchone()[0]:
            conn.execute(_SCHEMA)
        ensure(conn.execute("SELECT version FROM smg338.schema_version").fetchall()==[(1,)],
               "Unbekannte Version der Kursfreigaben.")


@dataclass(frozen=True, repr=False)
class Admission:
    _value: bytes

    @property
    def handle(self):
        return hashlib.sha256(self._value).digest()


def _now(conn):
    # Die Zeit wird erst nach dem Warten auf die Kontosperre ermittelt.
    return conn.execute("SELECT floor(extract(epoch FROM clock_timestamp()))::bigint").fetchone()[0]


def _active(started,used,now):
    return (all(type(v) is int for v in (started,used,now))
            and 0 <= started <= used <= now
            and now < started+mobile.DEVICE_TTL and now < used+mobile.IDLE_TTL)


def _session(ok):
    ensure(ok,"Kursfreigabe abgelaufen oder entzogen. Bitte neu anmelden.",code="SESSION",status=401)


def _source(local_session):
    _session(type(local_session) is str and local_session)
    return hashlib.sha256(local_session.encode("utf-8")).digest()


class Portal(DemoPortal):
    """Diese Portale dienen ausschließlich der lokalen Anmeldung und Abmeldung."""

    def request(self,session,op,data):
        if op=="login":
            return super().request(session,op,data)
        ensure(op=="logout" and not data, "Kurszugriffe benötigen eine Kursfreigabe.",
               status=403,code="ACCESS_DENIED")
        with self.guard:
            _session(session in self.sessions)
            with pg._transaction() as conn:
                courses._generation(conn,self.lab)
                conn.execute("""UPDATE smg338.admissions SET revoked=true
                    WHERE run_id=%s AND generation=%s AND portal_ref=%s AND NOT revoked""",
                    (self.lab.key,self.lab.generation,_source(session)))
            self.sessions.pop(session,None)
        return {}


class CourseAccess:
    """Nur die lokale Demo-Anmeldung darf die Identität für neue Freigaben liefern."""

    def __init__(self, portal):
        self.portal = portal
        self.lab = portal.lab

    def issue(self, local_session, site):
        with self.portal.guard:
            return self._issue(local_session,site)

    def _issue(self, local_session, site):
        with closing(db.connect(self.portal.path)) as local:
            context = self.portal.context(local,local_session,site)
        account = courses.Account.from_context(self.lab,context)
        with pg._transaction() as conn:
            account._authorize(conn)
            now = _now(conn)
            remaining = int(self.portal.sessions[local_session][2]-time.monotonic())
            _session(remaining>0)
            until = now+min(remaining,mobile.DEVICE_TTL)
            key = self.lab.key,account.site,account.actor
            # Auch entzogene Freigaben zählen im gleitenden Zeitfenster.
            count = conn.execute("""SELECT count(*) FROM smg338.admissions
                WHERE run_id=%s AND site=%s AND actor=%s AND started>%s""",
                (*key,now-WINDOW)).fetchone()[0]
            ensure(count<LIMIT,"Freigabegrenze erreicht. Bitte kurz warten.",code="LOGIN_LIMIT",status=429)
            conn.execute("""DELETE FROM smg338.admissions
                WHERE run_id=%s AND site=%s AND actor=%s AND started<=%s""",
                (*key,now-max(mobile.DEVICE_TTL,WINDOW)))
            grant = Admission(secrets.token_bytes(32))
            conn.execute("""INSERT INTO smg338.admissions
                (run_id,site,actor,member_id,generation,handle,portal_ref,started,ends,used)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (*key,account.mid,self.lab.generation,grant.handle,_source(local_session),now,until,now))
        return grant

    def _account(self, conn, grant, site):
        _session(type(grant) is Admission and site in SITES)
        courses._generation(conn,self.lab)
        # Beim ersten Lesen keine Zeilensperre. Sowohl die Sperrung des Kontos
        # als auch die Buchung nehmen zuerst die Kontosperre, danach die Freigabe.
        key = self.lab.key,grant.handle,site,self.lab.generation
        query = """SELECT actor,member_id,started,used,ends FROM smg338.admissions
                   WHERE run_id=%s AND handle=%s AND site=%s AND generation=%s AND NOT revoked"""
        first = conn.execute(query,key).fetchone()
        _session(first)
        account = courses.Account(self.lab,site,*first[:2])
        account._authorize(conn)
        current = conn.execute(query+" FOR UPDATE",key).fetchone()
        now = _now(conn)
        _session(current and current[:2]==first[:2] and now<current[4] and _active(*current[2:4],now))
        return account,current

    def status(self, grant, site):
        with pg._transaction() as conn:
            self._account(conn,grant,site)
        return True

    def revoke(self, grant, site):
        with pg._transaction() as conn:
            self._account(conn,grant,site)
            _session(conn.execute("""UPDATE smg338.admissions SET revoked=true
                WHERE run_id=%s AND handle=%s""",(self.lab.key,grant.handle)).rowcount==1)

    def book(self, grant, site, order):
        with pg._transaction() as conn:
            account,row = self._account(conn,grant,site)
            result = account._submit(conn,order)
            now = _now(conn)
            _session(now<row[4] and _active(*row[2:4],now))
            _session(conn.execute("""UPDATE smg338.admissions SET used=%s
                WHERE run_id=%s AND handle=%s AND NOT revoked""",(now,self.lab.key,grant.handle)).rowcount==1)
        return result


def _parallel(call):
    start = threading.Barrier(2,timeout=15)
    def action(index):
        start.wait()
        return call(index)
    with ThreadPoolExecutor(max_workers=2) as pool:
        return list(pool.map(action,range(2)))


def _quota(left,right,site):
    # Zwei Stellen konkurrieren um die letzte freie Freigabe im Zeitfenster.
    def admit(node):
        return node.issue(node.portal.tokens[site,2],site)
    for i in range(LIMIT-1):
        node = left if i%2 else right
        node.revoke(admit(node),site)
    def issue(i):
        try:
            admit((left,right)[i])
            return 1
        except AppError as error:
            check(error.code=="LOGIN_LIMIT" and error.status==429)
            return 0
    check(sum(_parallel(issue))==1)


def run():
    lab = pg.Lab.create("admin")
    start = (berlin()+timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")
    courses.prepare(lab,"admin",[(site,1,start,1) for site in SITES],list(actors()))
    install(lab,"admin")
    with tempfile.TemporaryDirectory() as folder:
        left,right = [CourseAccess(Portal(Path(folder)/f"portal-{i}.sqlite3",lab)) for i in range(2)]
        carry = {}
        for site in SITES:
            grant = left.issue(left.portal.tokens[site,1],site)
            check(right.status(grant,site))
            results = _parallel(lambda i:(left,right)[i].book(grant,site,body()))
            check(sum(bool(row.get("duplicate")) for row in results)==1)
            right.revoke(grant,site)
            expect("SESSION",lambda:left.status(grant,site))
            second = right.issue(right.portal.tokens[site,1],site)
            check(left.book(second,site,body())["duplicate"])
            actor = next(name for s,name,mid in actors() if s==site and mid%10==1)
            courses.set_enabled(lab,"admin",site,actor,False)
            expect("ACCESS_DENIED",lambda:right.issue(right.portal.tokens[site,1],site))
            courses.set_enabled(lab,"admin",site,actor,True)
            expect("SESSION",lambda:left.status(second,site))
            parent = left.portal.tokens[site,3]
            linked = left.issue(parent,site)
            other = right.issue(right.portal.tokens[site,3],site)
            left.portal.request(parent,"logout",{})
            expect("SESSION",lambda:right.status(linked,site))
            check(right.status(other,site))
            _quota(left,right,site)
            carry[site] = left.issue(left.portal.tokens[site,1],site)
        before = courses.snapshot(lab,"admin")
        check(len(before.receipts)==len(before.places)==len(SITES))
        current = lab.switch("admin")
        next_node = CourseAccess(Portal(Path(folder)/"neu.sqlite3",current))
        for site in SITES:
            expect("STALE_WRITER",lambda:left.status(carry[site],site))
            expect("SESSION",lambda:next_node.status(carry[site],site))
            fresh = next_node.issue(next_node.portal.tokens[site,1],site)
            check(next_node.book(fresh,site,body())["duplicate"])
        check(courses.snapshot(current,"admin")==before)
    return dict(bestanden=True,standorte=len(SITES),generation=current.generation,
                kursquittungen=len(before.receipts),widerrufe=len(SITES),kontosperren=len(SITES),abmeldungen=len(SITES),
                begrenzte_parallele_freigaben=2,alte_freigaben_abgelehnt=2)


if __name__=="__main__":
    if len(sys.argv)!=1:
        sys.exit("Nur im privaten PostgreSQL-Prüfjob ohne Argumente starten.")
    print(json.dumps(run(),sort_keys=True))
