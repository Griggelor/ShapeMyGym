"""Labor für die Vergabe einer einzigen Übergabe an getrennte Journal-Kopien."""
from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app import kontrolljournal330 as journal, pgspeicher330 as pg
from app.common import AppError, SITES, ensure, sim_time
from scripts import journalprobe330 as probe

# Nur die isolierte Übung verwendet diese Tabelle. Der Besitzer einer Reservierung
# wird bei einem Ausfall nicht durch Zeitablauf oder eine andere Kopie ersetzt.
_SCHEMA = """CREATE TABLE IF NOT EXISTS smg337_selection(
    lab TEXT PRIMARY KEY, format INTEGER NOT NULL CHECK(format=1),
    origin TEXT NOT NULL, candidate TEXT, holder TEXT, seq BIGINT NOT NULL,
    chain TEXT NOT NULL, closed INTEGER NOT NULL CHECK(closed IN (0,1)),
    CHECK(holder IS NULL OR candidate IS NOT NULL))"""


def _require(ok):
    ensure(ok, "Übernahme gesperrt. Auswahl und letzten bestätigten Stand prüfen.",
           status=503, code="TRANSFER_BLOCKED")


def _reference(ticket):
    _require(type(ticket) is dict and set(ticket)=={"lab","generation","position","chain"}
             and type(ticket["lab"]) is str and re.fullmatch("[a-f0-9]{32}",ticket["lab"])
             and type(ticket["chain"]) is str and re.fullmatch("[a-f0-9]{64}",ticket["chain"])
             and type(ticket["generation"]) is int and 0 < ticket["generation"] < 2**63-1
             and type(ticket["position"]) is int and 0 <= ticket["position"] < 10**16)
    return journal._digest(ticket)


class Decision:
    """Eine Stelle je Übung. Der private Prüfcluster hat keinen SQLite-Ersatzpfad."""

    def __init__(self, path=None, *, postgres=False):
        _require(type(postgres) is bool and (path is None) == postgres)
        self.path = None if postgres else Path(path)

    @contextmanager
    def _transaction(self):
        if self.path is None:
            with pg._transaction() as db:
                yield lambda sql, values=(): db.execute(sql.replace("?", "%s"), values)
            return
        try:
            with closing(journal.existing(self.path)) as db:
                db.execute("BEGIN IMMEDIATE")
                yield db.execute
                db.commit()
        except sqlite3.Error:
            raise AppError("Kontrollstelle nicht verfügbar.", status=503, code="DB_BUSY") from None

    def initialize(self, role, ticket):
        pg._admin(role)
        origin = _reference(ticket)
        if self.path is not None:
            self.path.touch(mode=0o600, exist_ok=False)
        with self._transaction() as execute:
            execute(_SCHEMA)
            execute("""INSERT INTO smg337_selection(lab,format,origin,seq,chain,closed)
                       VALUES(?,1,?,?,?,0)""",
                    (ticket["lab"],origin,ticket["position"],ticket["chain"]))

    @contextmanager
    def lock(self, ticket):
        origin = _reference(ticket)
        with self._transaction() as execute:
            sql = """SELECT candidate,holder,seq,chain FROM smg337_selection
                     WHERE lab=? AND format=1 AND origin=? AND closed=0"""
            row = execute(sql+(" FOR UPDATE" if self.path is None else ""),
                          (ticket["lab"],origin)).fetchone()
            _require(row is not None)
            yield execute,tuple(row)

    def reserve(self, ticket, identity):
        with self.lock(ticket) as (execute, row):
            _require(type(identity) is str and re.fullmatch("[a-f0-9]{32}", identity))
            if row[0] is not None:
                _require(row[0]==identity)
                return
            _require(row==(None,None,ticket["position"],ticket["chain"]))
            _require(execute("""UPDATE smg337_selection SET candidate=?
                              WHERE lab=? AND candidate IS NULL AND closed=0""",
                             (identity,ticket["lab"])).rowcount==1)

    def close(self, role, ticket):
        pg._admin(role)
        with self.lock(ticket) as (execute, row):
            _require(execute("UPDATE smg337_selection SET closed=1 WHERE lab=?",
                             (ticket["lab"],)).rowcount==1)


class Target:
    """Die Zielkennung vergibt die Steuerung separat, sie ist kein Teil der Sicherung."""

    def __init__(self, decision, identity, path, log, ticket):
        self.decision,self.identity = decision,identity
        self.path,self.log = Path(path),Path(log)
        _reference(ticket)
        self.ticket = ticket.copy()
        self._service = None

    def _head(self):
        with journal._pair(self.path,self.log) as (data, log):
            head = journal._header(log)
            lab,owner,position = journal._identity(data)
            _require(lab==self.ticket["lab"]==head["lab"] and journal._owns(data,head,owner)
                     and head["sealed"] in (0,1))
            if not head["sealed"]:
                _require(head["owner"]==owner and position==head["position"]
                         and head["generation"]==self.ticket["generation"]+1)
            else:
                _require(journal._ticket(head)==self.ticket)
            return head

    def prepare(self):
        # Trockenlauf vor der Reservierung. _pair verwirft alle Änderungen.
        worker = journal.Manager(self.path,self.log,_sealed=True)
        with journal._pair(self.path,self.log) as (data,log):
            head = journal._header(log)
            _require(head["sealed"]==1 and journal._ticket(head)==self.ticket)
            _require([r[0] for r in data.execute("PRAGMA integrity_check")]==["ok"]
                     and not data.execute("PRAGMA foreign_key_check").fetchone())
            _require(data.execute("SELECT COUNT(DISTINCT site) FROM audit WHERE actor='offline' "
                                  "AND action='Wiederherstellung'").fetchone()[0]==len(SITES))
            start, entries = worker._sync(data,log,head)
            return len(entries)-start

    def activate(self, role):
        pg._admin(role)
        initial = self._head()
        if initial["sealed"]:
            self.prepare()
            # Ein bereits entsiegeltes Ziel darf keinen freien Platz beanspruchen.
            self.decision.reserve(self.ticket,self.identity)
        with self.decision.lock(self.ticket) as (execute,row):
            _require(row[0] is not None and row[0]==self.identity)
            head = self._head()
            if head["sealed"]:
                _require(row[1] is None)
                journal.Manager.takeover(self.path,self.log,self.ticket)
                head = self._head()
            _require(head["sealed"]==0 and row[2:]==(head["position"],head["chain"]))
            if row[1] is None:
                _require(execute("UPDATE smg337_selection SET holder=? WHERE lab=? AND holder IS NULL",
                                 (head["owner"],self.ticket["lab"])).rowcount==1)
            else:
                _require(row[1]==head["owner"])
            service = journal.Manager(self.path,self.log)
            with journal._pair(self.path,self.log) as (data,log):
                applied, entries = service._sync(data,log,journal._header(log))
                _require(applied==len(entries))
        self._service = service

    def request(self, session, op, data):
        _require(self._service is not None)
        with self.decision.lock(self.ticket) as (execute,row):
            head = self._head()
            _require(not head["sealed"] and row==(self.identity,head["owner"],head["position"],head["chain"]))
            answer = self._service.request(session,op,data)
            after = self._head()
            _require(not after["sealed"] and after["owner"]==row[1])
            if (after["position"],after["chain"]) != row[2:]:
                _require(after["position"]==row[2]+1 and op in journal.FIELDS)
                _require(execute("UPDATE smg337_selection SET seq=?,chain=? WHERE lab=?",
                                 (after["position"],after["chain"],head["lab"])).rowcount==1)
        # Erst nach der zentralen Bestätigung ist eine lokale Antwort auslieferbar.
        return answer


def _exercise_site(target, site):
    again = probe.submit(target,site,"beitrag")
    _require(again["duplicate"] and again["seq"]==4+3*SITES.index(site))
    _,op,body = probe.order(site,"grenze")
    body.update(revision=2,request_id="weiter-profil-"+site)
    body["profile"]["photoLimits"]["member"] = 4
    session = target.request("", "login", {"login":"admin"})["session"]
    try:
        first = target.request(session,op,body)
        repeat = target.request(session,op,body)
    finally:
        target.request(session,"logout",{})
    _require(not first["duplicate"] and repeat==dict(first,duplicate=True)
             and first["seq"]==9+SITES.index(site))


def _worker():
    config = json.loads(sys.stdin.readline())
    root = Path(config["root"])
    with sim_time(probe.RESTORE):
        target = Target(Decision(config["store"],postgres=config["postgres"]),config["identity"],
                        root/"Quelle"/"studio.sqlite3",root/"Kontrollstelle"/"kontrolle.sqlite3",config["ticket"])
        _require(target.prepare()==6)
        (root/"geprueft").touch(exist_ok=False)
        deadline = time.monotonic()+60
        while not (root.parent/"start").exists():
            _require(time.monotonic()<deadline)
            time.sleep(.025)
        try:
            target.activate("admin")
        except AppError as error:
            _require(error.code=="TRANSFER_BLOCKED" and target._head()["sealed"]==1)
            return 21
        for site in SITES:
            _exercise_site(target,site)
        return 0


def _compete(folder, targets):
    jobs = []
    try:
        for i,target in enumerate(targets):
            child = subprocess.Popen([sys.executable,"-B","-X","utf8",str(Path(__file__).resolve()),"--kind"],
                                     cwd=ROOT,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,text=True)
            jobs.append(child)
            with child.stdin as stream:
                stream.write(json.dumps(dict(root=str(folder/str(i)),ticket=target.ticket,
                                              store=str(target.decision.path) if target.decision.path else None,
                                              postgres=target.decision.path is None,identity=target.identity))+"\n")
        deadline = time.monotonic()+90
        while not all((folder/str(i)/"geprueft").is_file() for i in range(len(jobs))):
            _require(time.monotonic()<deadline and all(child.poll() is None for child in jobs))
            time.sleep(.05)
        (folder/"start").touch(exist_ok=False)
        codes = [child.wait(timeout=120) for child in jobs]
        _require(sorted(codes)==[0,21])
        return codes.index(0)
    finally:
        for child in jobs:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=10)


def run(postgres=False):
    with tempfile.TemporaryDirectory(prefix="smg-wahl-") as work, sim_time(probe.RESTORE):
        folder = Path(work).resolve()
        packet = probe.produce()
        decision = Decision(postgres=True) if postgres else Decision(folder/"entscheidung.sqlite3")
        targets = []
        for i in range(2):
            dest = folder/str(i)
            dest.mkdir()
            path,log,ticket = probe.stage(dest,packet)
            targets.append(Target(decision,secrets.token_hex(16),path,log,ticket))
        _require(targets[0].ticket==targets[1].ticket and not targets[0].log.samefile(targets[1].log))
        decision.initialize("admin",ticket)
        chosen = _compete(folder,targets)
        winner,other = targets[chosen],targets[1-chosen]
        _require(winner._head()["position"]==10 and other._head()["sealed"]==1 and other.prepare()==6)
        # Die Steuerung öffnet den gewählten Platz nach dem Prozessende erneut.
        winner.activate("admin")
        for site in SITES:
            _require(probe.submit(winner,site,"beitrag")["duplicate"])
        decision.close("admin",ticket)
        try:
            winner.request("","info",{})
        except AppError as error:
            _require(error.code=="TRANSFER_BLOCKED")
        else:
            raise AssertionError("Die stillgelegte Übernahme beantwortet noch Anfragen.")
        return dict(bestanden=True,synthetisch=True,postgreSQL=postgres,ziele=2,aktiviert=1,
                    gesperrt=1,nachgefuehrt=6,neue_profile=2,quittungen=10,erneut_gestartet=True,
                    sperre_bestaetigt=True)


if __name__=="__main__":
    if sys.argv[1:]==["--kind"]:
        sys.exit(_worker())
    if sys.argv[1:] not in ([],["--postgres"]):
        sys.exit("Ohne Argumente oder mit --postgres im privaten Prüfjob aufrufen.")
    print(json.dumps(run(bool(sys.argv[1:])),sort_keys=True))
