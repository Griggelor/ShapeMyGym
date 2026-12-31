"""Nachführung auf einem isolierten Ersatzbestand mit einem eigenen SQLite-Journal.

Nur für neue Übungsbestände. Die Fachänderung darf erst dann lokal bestätigt
werden, wenn ihr vollständiger Auftrag und das geprüfte Ergebnis im Journal stehen.
Die verbindliche Reihenfolge gibt das Journal vor.
"""
from contextlib import closing, contextmanager
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import secrets

from . import db, providers
from .common import SITES, berlin, ensure, sim_time, strict_json
from .server import Service
from .verbund329 import existing, require

FORMAT = "shapemygym.kontrolljournal/1"
LAB = "journal330.lab"
OWNER = "journal330.owner"
POSITION = "journal330.position"
TRANSITION = "journal330.transition"
READ = {"login", "logout", "info", "member.home", "studio.profileRead", "finanz.page"}
FIELDS = {
    "member.booking": {"version", "id", "revision", "intent"},
    "studio.profileSet": {"revision", "confirmed", "profile"},
    "finance.pay": {"invoice_id", "amount", "method"},
}


def _encode(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def _digest(obj):
    return hashlib.sha256(_encode(obj).encode("utf-8")).hexdigest()


@lru_cache(maxsize=1)
def _tables():
    # Namen kommen ausschließlich aus dem gemeinsamen Referenzschema.
    with db.reference_database() as model:
        return tuple(r[0] for r in model.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"))


def _state(conn):
    # Die reguläre Wiederherstellung legt zusätzliche Prüfvermerke im Audit an.
    # Der Betriebsverlauf und die lokalen Fortschrittsfelder sind keine Fachdaten.
    result = {}
    for table in _tables():
        if table == "audit":
            continue
        if table == "meta":
            rows = conn.execute("SELECT key,value FROM meta WHERE key NOT IN (?,?,?) ORDER BY key",
                                (OWNER, POSITION, TRANSITION))
        else:
            rows = conn.execute("SELECT * FROM " + table + " ORDER BY rowid")
        result[table] = _digest([list(r) for r in rows])
    return _digest(result)


def _identity(conn):
    require(conn.execute("PRAGMA application_id").fetchone()[0] == 0)
    meta = dict(conn.execute("SELECT key,value FROM meta WHERE key IN "
                             "('mode','version','profile.v1','sim.slot',?,?,?)", (LAB, OWNER, POSITION)))
    require(set(meta) == {"mode", "version", LAB, OWNER, POSITION} and
            meta["mode"] == "demo" and meta["version"] == "1" and
            all(re.fullmatch("[a-f0-9]{32}", meta[key]) for key in (LAB, OWNER)) and
            re.fullmatch(r"0|[1-9][0-9]{0,15}", meta[POSITION]))
    require(not conn.execute("SELECT 1 FROM users WHERE demo IS NOT 1 OR COALESCE(password_hash,'') != ''").fetchone())
    require(not providers.active())
    return meta[LAB], meta[OWNER], int(meta[POSITION])


def _header(conn):
    row = conn.execute("SELECT * FROM head WHERE id=1").fetchone()
    require(row and row["format"] == FORMAT)
    return dict(row)


def _ticket(head):
    return {k:head[k] for k in ("lab", "generation", "position", "chain")}


def _owns(data, head, owner):
    if head["owner"] == owner:
        return True
    # Zwischen dem lokalen und dem externen Commit kann der Zielprozess ausfallen.
    # Nur die noch gesperrte, identische Übergabe darf am Ziel fortgesetzt werden.
    pending = data.execute("SELECT value FROM meta WHERE key=?", (TRANSITION,)).fetchone()
    return (head["sealed"] == 1 and pending is not None and
            pending[0] == _digest([head["owner"], owner, _ticket(head)]))


def _put(conn, key, value):
    require(conn.execute("UPDATE meta SET value=? WHERE key=?", (str(value), key)).rowcount == 1)


def _permitted(op, data):
    ensure(op in FIELDS and set(data) == FIELDS[op] | {"_site", "request_id"}
           and data["_site"] in SITES and type(data["request_id"]) is str
           and re.fullmatch("[A-Za-z0-9_-]{12,64}", data["request_id"]),
           "Nur freigegebene Laboraufträge mit einer eindeutigen Kennung sind zulässig.",
           code="ACCESS_DENIED", status=403)
    if op == "finance.pay":
        ensure(data["method"] == "card" and type(data["amount"]) is int and data["amount"] > 0,
               "Nur die lokale Kartensimulation mit einem positiven Centbetrag ist zulässig.")
    elif op == "member.booking":
        ensure(type(data["version"]) is int and data["version"] == 1, "Version der Mitgliedersicht prüfen.")


def _business_data(op, data):
    # Die Finanztabelle hat im Unterschied zum Kurskonto eine global
    # eindeutige Referenz. Die externe Kennung bleibt im Journal unverändert.
    command = data.copy()
    if op == "finance.pay":
        command["request_id"] = "journal-" + data["_site"] + "-" + data["request_id"]
    return command


def _entries(log, head):
    previous = head["base"]
    result = []
    for expected, row in enumerate(log.execute("SELECT * FROM events ORDER BY seq"), 1):
        event = strict_json(row["record"])
        require(row["seq"] == expected == event["seq"] and row["actor"] == event["actor"]
                and row["site"] == event["data"]["_site"] and row["rid"] == event["data"]["request_id"])
        _permitted(event["op"], event["data"])
        previous = _digest([previous, event])
        require(previous == row["chain"])
        result.append(event)
    require(len(result) == head["position"] and previous == head["chain"])
    return result


@contextmanager
def _pair(path, journal):
    # Jeder Aufrufer sperrt zuerst seinen Bestand, dann den gemeinsamen Katalog.
    # Beim Verlassen im Fehlerfall werden beide offenen Transaktionen verworfen.
    with closing(existing(path)) as data, closing(existing(journal)) as log:
        data.execute("BEGIN IMMEDIATE")
        log.execute("BEGIN IMMEDIATE")
        yield data, log


def create(path, journal):
    """Erzeugt einen frischen synthetischen Testbestand und einen separaten Kontrollspeicher."""
    path, journal = Path(path), Path(journal)
    require(path.name == "studio.sqlite3" and path.parent.resolve() != journal.parent.resolve())
    require(not path.exists() and not journal.exists())
    path.touch(mode=0o600, exist_ok=False)
    journal.touch(mode=0o600, exist_ok=False)
    db.setup(path, demo=True)
    lab, owner = secrets.token_hex(16), secrets.token_hex(16)
    with _pair(path, journal) as (data, log):
        data.executemany("INSERT INTO meta VALUES(?,?)", [(LAB, lab), (OWNER, owner), (POSITION, "0")])
        for i, site in enumerate(SITES):
            data.execute("INSERT INTO users(login,role,site,member_id,demo) VALUES(?,'member',?,?,1)",
                         ("journal"+str(i), site, i*10+1))
        _identity(data)
        base = _state(data)
        log.execute("CREATE TABLE head(id INTEGER PRIMARY KEY CHECK(id=1),format TEXT NOT NULL,"
                    "lab TEXT NOT NULL,owner TEXT NOT NULL,generation INTEGER NOT NULL,"
                    "base TEXT NOT NULL,position INTEGER NOT NULL,chain TEXT NOT NULL,sealed INTEGER NOT NULL)")
        log.execute("CREATE TABLE events(seq INTEGER PRIMARY KEY, actor TEXT NOT NULL,site TEXT NOT NULL,"
                    "rid TEXT NOT NULL,record TEXT NOT NULL,chain TEXT NOT NULL,UNIQUE(actor,site,rid))")
        log.execute("INSERT INTO head VALUES(1,?,?,?,1,?,0,?,0)", (FORMAT, lab, owner, base, base))
        data.commit()
        log.commit()
    return Manager(path, journal)


class Manager(Service):
    """Begrenzte Laborverwaltung mit nachvollziehbarer Reihenfolge je Installation."""

    def __init__(self, path, journal, *, _sealed=False):
        self.journal = Path(journal).absolute()
        with _pair(path, journal) as (data, log):
            lab, owner, _ = _identity(data)
            head = _header(log)
            require(lab == head["lab"] and _owns(data, head, owner) and head["sealed"] == int(_sealed))
            self.owner = owner
        if _sealed:
            self._init_service_context(path, False)
        else:
            super().__init__(path, demo=True)

    def _sync(self, data, log, head):
        lab, owner, applied = _identity(data)
        require(lab == head["lab"] and owner == self.owner and _owns(data, head, owner))
        entries = _entries(log, head)
        require(applied <= len(entries))
        require(_state(data) == (entries[applied-1]["state"] if applied else head["base"]))
        for event in entries[applied:]:
            # Ausschließlich die eingebauten Konten der synthetischen Übung.
            # Bei jeder Wiederholung gelten erneut die üblichen Rollen und Standortrechte.
            with sim_time(event["time"], fold=event["fold"]):
                auth = self.execute(data, "", "login", {"login":event["actor"]})["session"]
                try:
                    answer = self.execute(data, auth, event["op"], _business_data(event["op"], event["data"]))
                finally:
                    self.execute(data, auth, "logout", {})
            require(_encode(answer) == _encode(event["receipt"]) and _state(data) == event["state"])
            _put(data, POSITION, event["seq"])
        return applied, entries

    def request(self, session, op, data):
        with self.guard, _pair(self.path, self.journal) as (conn, log):
            head = _header(log)
            require(head["sealed"] == 0)
            _, entries = self._sync(conn, log, head)
            if op in READ:
                response = self.execute(conn, session, op, data.copy())
                conn.commit()
                return response
            _permitted(op, data)
            # Der Profilverlauf bewahrt JSON-Feldreihenfolgen. Original und
            # Nachführung müssen deshalb dieselbe kanonische Eingabe erhalten.
            data = strict_json(_encode(data))
            ctx = self.context(conn, session, data["_site"])
            actor = ctx["user"]
            ensure(ctx["demo"] and ((op == "member.booking" and ctx["role"] == "member") or
                   (op != "member.booking" and ctx["role"] == "admin")),
                   "Keine Berechtigung für diesen Laborauftrag.", code="ACCESS_DENIED", status=403)
            row = log.execute("SELECT seq FROM events WHERE actor=? AND site=? AND rid=?",
                              (actor, ctx["site"], data["request_id"])).fetchone()
            if row:
                old = entries[row[0]-1]
                ensure(old["op"] == op and _encode(old["data"]) == _encode(data),
                       "Vorgangskennung bereits anders verwendet.", code="DB_CONFLICT", status=409)
                conn.commit()
                return dict(seq=old["seq"], receipt=old["receipt"], duplicate=True)
            moment = berlin()
            stamp = moment.replace(tzinfo=None).isoformat()
            with sim_time(stamp, fold=moment.fold):
                answer = self.execute(conn, session, op, _business_data(op, data))
            require(conn.in_transaction and not answer.get("repeat") and not answer.get("duplicate"))
            seq = len(entries)+1
            event = dict(seq=seq, actor=actor, op=op, data=data, time=stamp,
                         fold=moment.fold, receipt=answer, state=_state(conn))
            chain = _digest([head["chain"], event])
            log.execute("INSERT INTO events VALUES(?,?,?,?,?,?)",
                        (seq, actor, ctx["site"], data["request_id"], _encode(event), chain))
            log.execute("UPDATE head SET position=?,chain=? WHERE id=1", (seq, chain))
            _put(conn, POSITION, seq)
            # Nach der ersten Bestätigung existiert der verbindliche Auftrag.
            # Ein Prozessende davor hinterlässt keine wirksame Änderung.
            log.commit()
            conn.commit()
            return dict(seq=seq, receipt=answer, duplicate=False)

    def seal(self):
        """Stoppt neue Anfragen und liefert den getrennt aufzubewahrenden Vergleichswert."""
        with self.guard, _pair(self.path, self.journal) as (conn, log):
            head = _header(log)
            self._sync(conn, log, head)
            conn.commit()
            log.execute("UPDATE head SET sealed=1 WHERE id=1")
            log.commit()
            self.sessions.clear()
            return _ticket(head)

    @classmethod
    def pending(cls, path, journal):
        """Eine bereits festgeschriebene Übergabe nach Prozessabbruch wiederfinden."""
        with _pair(path, journal) as (conn, log):
            head = _header(log)
            lab, owner, applied = _identity(conn)
            require(head["sealed"] == 1 and lab == head["lab"] and _owns(conn, head, owner))
            entries = _entries(log, head)
            require(applied == len(entries))
            require(_state(conn) == (entries[-1]["state"] if entries else head["base"]))
            return _ticket(head)

    @classmethod
    def takeover(cls, path, journal, ticket):
        """Nur einen zuvor stillgelegten Bestand nach vollständigem Abgleich umschalten."""
        path = Path(path)
        db._check_sites(path)
        worker = cls(path, journal, _sealed=True)
        with _pair(path, journal) as (conn, log):
            head = _header(log)
            require(head["sealed"] == 1 and _encode(ticket) == _encode(_ticket(head)))
            require([r[0] for r in conn.execute("PRAGMA integrity_check")] == ["ok"] and
                    not conn.execute("PRAGMA foreign_key_check").fetchone())
            require(conn.execute("SELECT COUNT(DISTINCT site) FROM audit WHERE actor='offline' "
                                 "AND action='Wiederherstellung'").fetchone()[0] == len(SITES))
            with worker.guard:
                start, events = worker._sync(conn, log, head)
            fresh = secrets.token_hex(16)
            _put(conn, OWNER, fresh)
            conn.execute("INSERT OR REPLACE INTO meta(key,value) VALUES(?,?)",
                         (TRANSITION, _digest([head["owner"], fresh, ticket])))
            conn.commit()
            log.execute("UPDATE head SET owner=?,generation=generation+1,sealed=0 WHERE id=1", (fresh,))
            log.commit()
        return dict(generation=head["generation"]+1, previous=start,
                    current=len(events), recovered=len(events)-start)
