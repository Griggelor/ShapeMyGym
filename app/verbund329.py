"""Lokaler Prüfverbund für zwei Dienstprozesse. Keine Anbindung an einen Studio-Bestand.

Die lokale Koordinationsdatenbank sperrt den Wechsel gegen laufende Aufträge.
Ein Wechsel verwendet immer eine neue Datei und eine neue Generation. Sämtliche
Fachdaten einschließlich der Quittungen bleiben in der normalen Studio-Datenbank.
"""
from contextlib import closing, contextmanager
from dataclasses import dataclass
import hashlib
import re
from pathlib import Path
import secrets
import sqlite3
import time

from . import access, db, finance, operations
from .common import SITES, ensure, one, today
from .server import Service

FORMAT = "shapemygym.testverbund/1"
OFFLINE = "Kein eindeutiger Schreibstand. Übernahme und Dienstgeneration prüfen."


def require(ok):
    ensure(ok, OFFLINE, code="DB_BUSY", status=503)


def existing(path):
    # Keine leere Ersatzdatei erzeugen, falls das falsche Verzeichnis montiert ist.
    require(path.is_file() and not path.is_symlink())
    conn = sqlite3.connect(path.resolve().as_uri() + "?mode=rw", isolation_level=None,
                           timeout=12, uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA synchronous=FULL")
    return conn


@dataclass(frozen=True)
class Stand:
    generation: int
    name: str
    installation: str


@dataclass(frozen=True)
class Copy:
    current: Stand
    target: str
    digest: str
    target_digest: str


def _read(ctrl):
    row = one(ctrl, "SELECT * FROM head WHERE id=1")
    require(row and row["format"] == FORMAT)
    return Stand(row["generation"], row["name"], row["installation"]), row


def _verify(conn, installation, name):
    require(conn.execute("PRAGMA application_id").fetchone()[0] == 0)
    values = dict(conn.execute("SELECT key,value FROM meta WHERE key IN "
                               "('mode','version','verbund329','verbund329.stand','profile.v1','sim.slot')"))
    require(values == {"mode":"demo", "version":"1", "verbund329":installation, "verbund329.stand":name})



def _digest(conn, installation, name):
    _verify(conn, installation, name)
    db.check_site_keys(conn)
    result = conn.execute("PRAGMA integrity_check").fetchall()
    require(len(result) == 1 and result[0][0] == "ok")
    require(not conn.execute("PRAGMA foreign_key_check").fetchone())
    # Logischer Vergleich ist unabhängig vom Kopierzeitpunkt im SQLite-Dateikopf.
    result = hashlib.sha256()
    for line in conn.iterdump():
        data = line.encode("utf-8")
        result.update(len(data).to_bytes(8, "big"))
        result.update(data)
    return result.hexdigest()


class Coordinator:
    """Einzelner lokaler Ausfallbereich. Keine SQLite-Freigabe im Netzwerk."""

    def __init__(self, root):
        self.root = Path(root).resolve()
        self.path = self.root / "koordination.sqlite3"

    def file(self, name):
        require(isinstance(name, str) and len(name) == 32 and
                all(x in "0123456789abcdef" for x in name))
        return self.root / (name + ".sqlite3")

    def initialize(self):
        # Ausschließlich in einem frischen, privaten Laborverzeichnis.
        self.root.mkdir(mode=0o700, exist_ok=False)
        stand = Stand(1, secrets.token_hex(16), secrets.token_hex(16))
        data = self.file(stand.name)
        db.setup(data, demo=True)
        with closing(existing(data)) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("INSERT INTO meta VALUES('verbund329',?)", (stand.installation,))
            conn.execute("INSERT INTO meta VALUES('verbund329.stand',?)", (stand.name,))
            conn.execute("UPDATE courses SET capacity=1")
            conn.execute("UPDATE fin_rules SET automatic=1,last_run=''")
            for n, site in enumerate(SITES):
                for member in (n*10+1, n*10+2):
                    conn.execute("INSERT INTO users(login,role,site,member_id,demo) VALUES(?,'member',?,?,1)",
                                 (f"labor{member}", site, member))
        # Eigener, flüchtiger Katalog nur für dieses Labor. Keine Änderung des Studioschemas.
        with closing(sqlite3.connect(self.path)) as ctrl, ctrl:
            ctrl.execute("CREATE TABLE head(id INTEGER PRIMARY KEY CHECK(id=1),format TEXT NOT NULL,"
                         "generation INTEGER NOT NULL,name TEXT NOT NULL,installation TEXT NOT NULL,"
                         "target TEXT,digest TEXT,target_digest TEXT)")
            ctrl.execute("CREATE TABLE sessions(handle BLOB PRIMARY KEY,account TEXT NOT NULL,"
                         "version INTEGER NOT NULL,expires REAL NOT NULL)")
            ctrl.execute("INSERT INTO head VALUES(1,?,?,?,?,NULL,NULL,NULL)",
                         (FORMAT, stand.generation, stand.name, stand.installation))
        return stand

    @contextmanager
    def transaction(self, expected=None, *, frozen=False):
        with closing(existing(self.path)) as ctrl, ctrl:
            ctrl.execute("BEGIN IMMEDIATE")
            stand, row = _read(ctrl)
            require(expected is None or expected == stand)
            require((row["target"] is not None) == frozen)
            yield ctrl, stand, row

    def current(self):
        with self.transaction() as (_, stand, _):
            return stand

    def prepare(self, expected):
        """Stoppt die Zulassung erst nach vollständiger Prüfung des Abbilds."""
        name = secrets.token_hex(16)
        with self.transaction(expected) as (ctrl, active, _):
            db._check_sites(self.file(active.name))
            target = self.file(name)
            target.touch(mode=0o600, exist_ok=False)
            try:
                with closing(existing(self.file(active.name))) as source, closing(existing(target)) as dst:
                    before = _digest(source, active.installation, active.name)
                    source.backup(dst)
                    require(_digest(dst, active.installation, active.name) == before)
                    # Nur die schon vollständig abgeglichene Kopie bekommt eine eigene Kennung.
                    dst.execute("UPDATE meta SET value=? WHERE key='verbund329.stand'", (name,))
                    after = _digest(dst, active.installation, name)
            except Exception:
                target.unlink(missing_ok=True)
                raise
            ctrl.execute("UPDATE head SET target=?,digest=?,target_digest=? WHERE id=1", (name, before, after))
            return Copy(active, name, before, after)

    def pending(self):
        """Nach Abbruch des Kontrollprozesses die offene Entscheidung wiederfinden."""
        with self.transaction(frozen=True) as (_, active, row):
            return Copy(active, row["target"], row["digest"], row["target_digest"])

    def finish(self, plan, *, restore_source=False):
        """Bestätigt die geprüfte Kopie oder setzt den geprüften Ausgangsstand fort."""
        require(type(plan) is Copy and type(restore_source) is bool)
        with self.transaction(plan.current, frozen=True) as (ctrl, active, row):
            require(plan == Copy(active, row["target"], row["digest"], row["target_digest"]))
            name = active.name if restore_source else plan.target
            with closing(existing(self.file(name))) as data:
                expected = plan.digest if restore_source else plan.target_digest
                require(_digest(data, active.installation, name) == expected)
            db._check_sites(self.file(name))
            ctrl.execute("DELETE FROM sessions")
            ctrl.execute("UPDATE head SET name=?,generation=generation+1,target=NULL,digest=NULL,target_digest=NULL WHERE id=1",
                         (name,))
            return _read(ctrl)[0]


def _handle(token):
    return hashlib.sha256(token.encode("utf-8")).digest()


class Node(Service):
    """Eingeschränkter Manager im isolierten Labor. Keine Zahlungen oder echten Geräte."""

    allowed = frozenset({"login", "logout", "info", "member.home", "member.booking",
                         "studio.profileRead", "finanz.page", "finance.daily", "labor.eintritt"})

    def __init__(self, coordinator):
        self.coordinator = coordinator
        with coordinator.transaction() as (_, stand, _):
            self.stand = stand
            path = coordinator.file(stand.name)
            with closing(existing(path)) as data:
                _verify(data, stand.installation, stand.name)
            super().__init__(path, demo=True)

    def request(self, session, op, data):
        ensure(op in self.allowed, "Im Prüfverbund steht dieser Vorgang nicht zur Verfügung.",
               code="OP_UNKNOWN", status=403)
        # Beide Prozesse sperren in derselben Reihenfolge. Derselbe Kontrollpunkt
        # deckt Freigabe, vollständige Fachtransaktion und Entzug ab.
        with self.guard, self.coordinator.transaction(self.stand) as (ctrl, _, _):
            ctrl.execute("DELETE FROM sessions WHERE expires<=?", (time.monotonic(),))
            if op == "logout":
                ctrl.execute("DELETE FROM sessions WHERE handle=?", (_handle(session),))
                return {}
            try:
                if session and op != "login":
                    row = ctrl.execute("SELECT account,version,expires FROM sessions WHERE handle=?",
                                       (_handle(session),)).fetchone()
                    if row:
                        self.sessions[session] = tuple(row)
                with closing(existing(self.path)) as conn, conn:
                    conn.execute("BEGIN IMMEDIATE")
                    _verify(conn, self.stand.installation, self.stand.name)
                    # Der normale Manager prüft Rolle, Kontoversion, Standort und Quittungen.
                    reply = self.execute(conn, session, op, data.copy())
                    if op == "login":
                        token = reply["session"]
                        ctrl.execute("INSERT INTO sessions VALUES(?,?,?,?)",
                                     (_handle(token), *self.sessions[token]))
                    return reply
            finally:
                self.sessions.clear()

    def dispatch(self, conn, ctx, op, data):
        if op == "labor.eintritt":
            ensure(ctx["role"] == "admin", "Nur für die Studioleitung.", code="ACCESS_DENIED", status=403)
            return _entry(conn, ctx, data)
        if op == "finance.daily":
            ensure(ctx["role"] == "admin" and not data, "Nur für die Studioleitung.",
                   code="ACCESS_DENIED", status=403)
            outcome = finance.daily(conn, ctx)
            return {"day": today(), "executed": bool(outcome)}
        return super().dispatch(conn, ctx, op, data)


def _entry(conn, ctx, data):
    # Der Leser ist rein virtuell. Der Dienst nimmt weder Ausweisdaten noch Geräteadressen an.
    site = ctx["site"]
    event, contract = data.get("event"), data.get("contract")
    ensure(set(data) == {"event","contract"} and type(event) is str and
           re.fullmatch(r"[a-z0-9-]{8,50}", event) and type(contract) is int and
           0 < contract < 10**9, "Testereignis und Vertrag prüfen.")
    record = one(conn, "SELECT kind FROM contracts WHERE site=? AND id=?", (site, contract))
    ensure(record and record["kind"] == "monthly", "Lokalen monatlichen Testvertrag wählen.")
    previous = operations._get(conn, site, "laborEintritt", event)
    if previous:
        ensure(previous["contract"] == contract, "Ereignis gehört zu einem anderen Vertrag.",
               code="DB_CONFLICT", status=409)
        return dict(previous["receipt"], duplicate=True)
    ticket = access.handle(conn, ctx, "issue", {"contract_id":contract})
    result = access.handle(conn, ctx, "scan", {"token":ticket["token"], "clock":"12:30"})
    require(result["called"] == 0)
    receipt = dict(id=result["id"], decision=result["decision"])
    operations._save(conn, site, "laborEintritt", event, dict(contract=contract, receipt=receipt))
    return dict(receipt, duplicate=False)
