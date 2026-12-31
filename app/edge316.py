"""Interner Lesertest. Ausschließlich Standortprüfungen im lokalen Serverprofil."""
from contextlib import contextmanager
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import stat
import tempfile
import threading
import time

from . import access, remote315, storage3223 as store
from .betriebsschutz331 import replace_status, remove_status
from .common import SITES, ensure, now, one, strict_json

PATH = "/edge/v1"
TIMEOUT = 2
PULSE = 3
STALE = 12
CONTACT = 6
MAX_BYTES = 2048
DOORS = {"opened":"Türkontakt im Test bestätigt", "stuck":"Tür blieb geschlossen",
         "no_contact":"Türkontakt fehlt", "open_alarm":"Testtür zu lange offen"}
QR = re.compile(r"SMG-[A-Z2-7]{26}")
ID = re.compile("[0-9a-f]{32}")


def require(ok):
    ensure(ok, "Standortdienst oder Verbindung prüfen.", status=403)


def private_root(root):
    root = Path(root).absolute()
    require(root.is_dir() and not root.is_symlink())
    if os.name == "posix":
        info = root.stat()
        require(info.st_uid == os.geteuid() and not info.st_mode & 0o077)
    return root.resolve()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def signed(key, kind, message):
    return hmac.new(key, b"ShapeMyGym/edge/1/" + kind + b"\0" + canonical(message), "sha256").hexdigest()


@contextmanager
def publish(path, info):
    require(not path.is_symlink() and (not path.exists() or path.is_file()))
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        try:
            f.write(canonical(info))
            f.flush()
            os.fsync(f.fileno())
            f.close()
            replace_status(f.name, path)
        finally:
            Path(f.name).unlink(missing_ok=True)
    try:
        yield
    finally:
        remove_status(path)


def private_info(path, site):
    require(site in SITES and not path.is_symlink() and path.is_file())
    with path.open("rb") as f:
        info = os.fstat(f.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_size <= MAX_BYTES and info.st_nlink == 1)
        if os.name == "posix":
            require(info.st_uid == os.geteuid() and not info.st_mode & 0o077)
        record = strict_json(f.read(MAX_BYTES+1))
    require(type(record) is dict and record.keys() == {"site","port","key"}
            and record["site"] == site and type(record["key"]) is str
            and re.fullmatch("[a-f0-9]{64}",record["key"]) and type(record["port"]) is int
            and 0 < record["port"] < 65536)
    return record


def body(handler):
    headers = handler.headers
    size = headers.get_all("Content-Length", [])
    require(headers.get_all("Host") == [handler.server.addr] and not headers.get_all("Transfer-Encoding")
            and headers.get_all("Content-Type") == ["application/json"] and len(size) == 1
            and re.fullmatch("[1-9][0-9]{0,3}",size[0]) and int(size[0]) <= MAX_BYTES)
    raw = handler.rfile.read(int(size[0]))
    require(len(raw) == int(size[0]))
    obj = strict_json(raw)
    require(type(obj) is dict)
    return obj


def _prefix(site):
    return store.prefix(store.EDGE, site)


def _pending(db, site):
    return db.execute("""SELECT e.id,e.instant,e.door FROM access_events e JOIN meta m
        ON m.key=?||e.id WHERE e.site=? AND e.pending=1""", (_prefix(site)+"wait.",site)).fetchall()


class EdgeHub:
    """Ein Managerlauf besitzt neue, voneinander unabhängige Standortschlüssel."""
    def __init__(self, root, service, port, *, enabled=False):
        self.enabled = enabled
        self.service = service
        self.root = root
        self.port = port
        self.keys = {}
        self.lock = threading.Lock()
        self.seen = {}
        self.recent = {}
        self.born = time.monotonic()
        self.generation = secrets.token_hex(8)

    def __enter__(self):
        from contextlib import ExitStack
        self.stack = ExitStack()
        if self.enabled:
            folder = private_root(self.root)
            require(self.service.db_profile == "server-local" and self.service.backend.local)
            try:
                for site in SITES:
                    self.keys[site] = secrets.token_bytes(32)
                    info = dict(site=site, port=self.port, key=self.keys[site].hex())
                    self.stack.enter_context(publish(folder / ("edge-"+site+".json"), info))
            except BaseException:
                self.stack.close()
                raise
        return self

    def __exit__(self, *exc):
        self.keys.clear()
        self.stack.close()

    def post(self, handler):
        if not self.enabled:
            return handler.output(404, {})
        handler.close_connection = True
        try:
            require(not handler.headers.get_all("Origin"))
            packet = body(handler)
            require(packet.keys() == {"message","mac"} and type(packet["message"]) is dict)
            msg = packet["message"]
            if msg.keys()=={"site","probe"}:
                # Vor dem QR-Inhalt nur eine signierte Zufallskennung austauschen.
                # Das Folgetelegramm muss dieselbe Verbindung und Kennung verwenden.
                require(msg["site"] in SITES and type(msg["probe"]) is str and ID.fullmatch(msg["probe"]))
                key = self.keys[msg["site"]]
                require(hmac.compare_digest(signed(key,b"probe",msg),packet["mac"]))
                handler.connection.settimeout(TIMEOUT)
                handler.protocol_version = "HTTP/1.1"
                handler.close_connection = False
                handler.edge_scan = (msg["site"],msg["probe"])
                return handler.output(200,dict(mac=signed(key,b"ready",msg)))
            if msg.get("op") == "scan":
                require(getattr(handler,"edge_scan",None)==(msg.get("site"),msg.get("id")))
            reply = self.exchange(msg,packet["mac"])
        except Exception:
            return handler.output(403, {})
        return handler.output(200, reply)

    def _seen(self, site):
        with self.lock:
            stamp, utc = self.seen.get(site,(self.born,None))
        return max(0, int(time.monotonic()-stamp)), utc

    def status(self, db, site):
        require(site in SITES)
        age, seen = self._seen(site)
        prefix = _prefix(site)
        waiting = remote315.deferred(db, site)
        alarm = bool(waiting["active"] or one(db, "SELECT 1 FROM meta WHERE key GLOB ?", (prefix+"alarm.*",)))
        return dict(enabled=self.enabled, online=bool(self.enabled and seen and age < STALE),
                    seen=seen, age=age if seen else None, pending=len(_pending(db,site)), alarm=alarm,
                    deferred=waiting)

    def _alarm(self, db, site, kind, active):
        """Beginn und Ende auch ohne freien Fallplatz im selben Schreibvorgang sichern."""
        prefix = _prefix(site)
        key = prefix+"alarm."+kind
        queue = prefix+"deferred."+kind
        marker = one(db, "SELECT value FROM meta WHERE key=?", (key,))
        queued = one(db, "SELECT value FROM meta WHERE key=?", (queue,))
        ts = int(time.time())
        if active and not (marker or queued):
            db.execute("INSERT INTO meta VALUES(?,?)", (queue,json.dumps(dict(kind=kind,start=ts))))
        elif not active and queued:
            span = strict_json(queued["value"])
            span["end"] = ts
            target = prefix+"deferred.review."+str(time.time_ns())+"."+secrets.token_hex(6)
            db.execute("UPDATE meta SET key=?,value=? WHERE key=?", (target,json.dumps(span),queue))
        elif not active and marker:
            live = "live."+marker["value"]
            case = remote315._get(db, site, live)
            if case:
                case.setdefault("interruption",dict(start=case["created"]))["end"] = ts
                remote315._put(db,site,live,case)
            db.execute("DELETE FROM meta WHERE key=?", (key,))
        if active and not marker:
            self._dispatch(db,site,queue)

    def _dispatch(self, db, site, key):
        item = one(db,"SELECT value FROM meta WHERE key=?", (key,))
        if not item or len(remote315._live(db,site)) >= remote315.MAX_OPEN:
            return False
        span = strict_json(item["value"])
        kind = span.pop("kind")
        review = "end" in span
        enabled = getattr(getattr(self.service.engine, "alarm", None), "enabled", False)
        ctx = dict(site=site, user="Standortdienst", alarm=enabled and not review)
        case = remote315._report(db,ctx,remote315._team(db,site),{"kind":kind},int(time.time()))
        case["interruption"] = span
        case["retrospective"] = review
        remote315._put(db,site,"live."+case["id"],case)
        if not review:
            db.execute("INSERT INTO meta VALUES(?,?)", (_prefix(site)+"alarm."+kind,case["id"]))
        db.execute("DELETE FROM meta WHERE key=?", (key,))
        return True

    def tick(self, db):
        if not self.enabled:
            return
        for site in SITES:
            prefix = _prefix(site)
            armed = one(db,"SELECT 1 FROM meta WHERE key=?", (prefix+"armed",))
            # Ein Neustart ohne erstes Signal ist noch keine Entwarnung.
            if armed and self._seen(site)[0] >= STALE:
                self._alarm(db,site,"reader",True)
            db.execute("""DELETE FROM meta WHERE key GLOB ? AND NOT EXISTS
                (SELECT 1 FROM access_events WHERE site=? AND pending=1 AND ?||id=meta.key)""",
                (prefix+"wait.*",site,prefix+"wait."))
            pending = _pending(db,site)
            if not pending or any(time.time()-p["instant"]>=CONTACT for p in pending):
                self._alarm(db,site,"contact",bool(pending))
            # Aktuelle Störungen zuerst. Nachsichten in begrenzten Gruppen übernehmen.
            for item in db.execute("SELECT key FROM meta WHERE key GLOB ? ORDER BY key LIMIT 4",
                                   (prefix+"deferred.review.*",)).fetchall():
                if not self._dispatch(db,site,item["key"]):
                    break

    def exchange(self, message, mac):
        require(self.enabled and type(message) is dict and type(mac) is str
                and message.keys() == {"site","id","at","op","data"})
        site, rid, at, op, data = (message[k] for k in ("site","id","at","op","data"))
        require(site in SITES and type(rid) is str and ID.fullmatch(rid)
                and type(at) is int and type(data) is dict and op in ("pulse","scan","contact"))
        key = self.keys[site]
        require(hmac.compare_digest(signed(key,b"request",message),mac))
        with self.lock:
            stamp = time.monotonic()
            self.recent = {k:v for k,v in self.recent.items() if stamp-v < TIMEOUT*2}
            require(0 <= time.time()-at/1000 < TIMEOUT and (site,rid) not in self.recent
                    and len(self.recent) < 512)
            self.recent[site,rid] = stamp
        self.service.require_files()
        with self.service.engine.transaction() as db:
            require(0 <= time.time()-at/1000 < TIMEOUT and time.monotonic()-stamp < TIMEOUT)
            if op == "pulse":
                require(not data)
                db.execute("INSERT OR IGNORE INTO meta VALUES(?, '1')", (_prefix(site)+"armed",))
                self._alarm(db,site,"reader",False)
                result = dict(online=True, pending=len(_pending(db,site)))
            elif op == "scan":
                require(self.status(db,site)["online"] and data.keys()=={"token"}
                        and type(data["token"]) is str and QR.fullmatch(data["token"]))
                result = self._scan(db,site,rid,at,data["token"])
            else:
                result = self._contact(db,site,data)
        if op == "pulse":
            with self.lock:
                self.seen[site] = (time.monotonic(), now())
        reply = dict(site=site, id=rid, op=op, result=result)
        return dict(message=reply, mac=signed(key,b"reply",reply))

    def _scan(self, db, site, rid, at, token):
        if _pending(db,site):
            return dict(decision="blocked")
        self._alarm(db,site,"contact",False)
        ticket = one(db,"SELECT expires FROM access_tickets WHERE site=? AND digest=?",
                     (site,access._fingerprint(token)))
        ctx = dict(site=site,role="service",user="Standortdienst",member_id=None,demo=False,server315=True)
        event = self.service.dispatch(db,ctx,"access.scan",dict(token=token,reader="Eingang"))
        result = dict(decision=event["decision"], event=event["id"])
        if event["decision"] == "granted":
            # Die lokale Fachprüfung modelliert eine sofortige Öffnung. Vor dem
            # Commit bleibt diese Genehmigung bis zur Rückmeldung ungeklärt.
            db.execute("""UPDATE access_events SET pending=1,door='no_contact',reason='Türkontakt ausstehend'
                WHERE site=? AND id=?""", (site,event["id"]))
            claim = self.generation+"."+hashlib.sha256(rid.encode("ascii")).hexdigest()
            db.execute("INSERT INTO meta VALUES(?,?)", (_prefix(site)+"wait."+str(event["id"]),claim))
            result["until"] = min(at+TIMEOUT*1000,int(ticket["expires"]*1000))
        return result

    def _contact(self, db, site, data):
        require(data.keys() == {"event","door","scan"} and type(data["event"]) is int
                and type(data["scan"]) is str and ID.fullmatch(data["scan"]) and data["door"] in DOORS)
        key = _prefix(site)+"wait."+str(data["event"])
        claim = self.generation+"."+hashlib.sha256(data["scan"].encode("ascii")).hexdigest()
        require(one(db,"SELECT 1 FROM meta WHERE key=? AND value=?", (key,claim)))
        door = data["door"]
        change = db.execute("""UPDATE access_events SET door=?, reason=?,pending=?
            WHERE id=? AND site=? AND decision='granted' AND pending=1 AND door='no_contact'
            AND instant>?""",(door,DOORS[door],int(door!="opened"),data["event"],site,time.time()-CONTACT))
        require(change.rowcount==1)
        if door == "opened":
            db.execute("DELETE FROM meta WHERE key=?", (key,))
        else:
            db.execute("UPDATE meta SET value='reported' WHERE key=?", (key,))
            self._alarm(db,site,"contact",True)
        return {"confirmed":True}
