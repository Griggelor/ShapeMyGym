"""Eigenständiger lokaler Testempfänger mit eigener Ablage und aktiver Überwachung."""
from contextlib import closing, contextmanager
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import http.client
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import tempfile
import threading
import time

from restore import lock_database
from .alarm316 import BATCH, LAG, LIVE, PERIOD, address, private_folder
from .betriebsschutz331 import private_directory, replace_status, remove_status
from .common import AppError, SITES, ensure, strict_json
from .remote315 import KINDS

ROOT = Path(__file__).resolve().parents[1]
HEADER = "X-Alarm-Start"
STATES = ("waiting", "handover", "accepted", "closed")
HEAD = """<!doctype html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Alarmempfang · ShapeMyGym</title><link rel="stylesheet" href="/alarm316.css">
<script defer src="/alarm316.js"></script></head><body>
<header><img src="/marke.svg" alt="ShapeMyGym"><span>Lokaler Test</span></header>
<main><div class="bar"><h1>Alarmempfang</h1>
<div><button id="sound" aria-pressed="false">Ton einschalten</button>
<button id="refresh">Aktualisieren</button></div></div>
<div role="alert" id="problem" hidden></div>
<section id="status" aria-live="polite">Verbindung wird geprüft …</section>
<p class="hint">Nur auf diesem Rechner. Die Empfangsquittung übernimmt keinen Fall.
Für Übernahme und Abschluss den Ferndienst öffnen.</p>
<div id="items"></div>
<footer>ShapeMyGym · Eigener Testempfänger · Berliner Zeit</footer></main></body></html>"""


def valid(d, ts):
    ensure(type(d) is dict and d.keys() == {"id","revision","site","kind","state","level","at"})
    ensure(type(d["id"]) is str and re.fullmatch(r"FD-[0-9A-F]{12}", d["id"]) and
           d["site"] in SITES and d["kind"] in KINDS and d["state"] in STATES and
           type(d["level"]) is int and 0 <= d["level"] <= 2 and
           type(d["revision"]) is int and 1 <= d["revision"] <= 2**53-1 and
           type(d["at"]) is int and 0 <= d["at"] <= ts + 30)


def _identity(root):
    path = root / "profil.id"
    ensure(path.is_file() and not path.is_symlink() and path.stat().st_size == 16)
    value = path.read_text("ascii")
    ensure(re.fullmatch("[a-f0-9]{16}", value))
    return value


class Inbox:
    """Einzelne Stände bleiben nachvollziehbar. Eine Empfangsquittung gilt für genau einen."""
    def __init__(self, root):
        self.root = root
        self.path = root / "alarm" / "empfang.sqlite3"
        self.last = self.checked = None
        self.faults = 0
        self.status = "checking"
        self.pulse = time.monotonic()
        self.guard = threading.Lock()
        folder = self.path.parent
        private_folder(folder)
        marker = folder / "eingerichtet"
        ensure(not marker.is_symlink() and not self.path.is_symlink() and
               (self.path.exists() or not marker.exists()), "Empfangsbestand fehlt.")
        if not self.path.exists():
            self.path.touch(mode=0o600, exist_ok=False)
        with self.db() as db:
            if not marker.exists():
                db.execute("CREATE TABLE IF NOT EXISTS binding(profile TEXT PRIMARY KEY)")
                db.execute("""CREATE TABLE IF NOT EXISTS notice(
                    id TEXT, revision INTEGER, site TEXT, kind TEXT, state TEXT, level INTEGER,
                    at INTEGER, received INTEGER, ack INTEGER, current INTEGER,
                    PRIMARY KEY(site,id,revision))""")
                db.execute("CREATE INDEX IF NOT EXISTS active ON notice(current,state,received)")
                db.execute("PRAGMA user_version=1")
            ensure(db.execute("PRAGMA user_version").fetchone()[0] == 1 and
                   db.execute("PRAGMA quick_check").fetchone()[0] == "ok", "Empfangsbestand prüfen.")
            db.execute("SELECT id FROM notice LIMIT 1")
        if not marker.exists():
            marker.touch(mode=0o600, exist_ok=False)

    @contextmanager
    def db(self):
        private_folder(self.path.parent)
        ensure(not self.path.is_symlink() and self.path.is_file() and self.path.stat().st_nlink == 1)
        with closing(sqlite3.connect(self.path.as_uri()+"?mode=rw", uri=True, timeout=1,
                                     isolation_level=None)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("BEGIN IMMEDIATE")
            yield db

    @staticmethod
    def _record(db, notice, ts):
        key = (notice["site"], notice["id"])
        old = db.execute("SELECT * FROM notice WHERE site=? AND id=? AND current=1", key).fetchone()
        if old:
            if old["revision"] == notice["revision"]:
                ensure(all(old[k] == v for k,v in notice.items()), status=409)
                return
            if old["revision"] > notice["revision"]:
                return
            ensure(old["state"] != "closed", status=409)
            db.execute("UPDATE notice SET current=0 WHERE site=? AND id=? AND current=1", key)
        db.execute("""INSERT INTO notice VALUES(:id,:revision,:site,:kind,:state,:level,
                     :at,:received,NULL,1)""", dict(notice, received=ts))

    def receive(self, data):
        ts = int(time.time())
        with self.guard:
            ensure(time.monotonic() - self.pulse < LAG, status=503)
        ensure(type(data) is dict and data.keys() == {"nonce","id","at","notices"} and
               type(data["nonce"]) is str and re.fullmatch(r"[a-f0-9]{32}",data["nonce"]) and
               type(data["at"]) is int and abs(data["at"]-ts) <= 15 and
               type(data["notices"]) is list and len(data["notices"]) <= BATCH)
        instance = _identity(self.root)
        ensure(data["id"] == instance, status=403)
        with self.db() as db:
            known = db.execute("SELECT profile FROM binding").fetchone()
            if known is None:
                db.execute("INSERT INTO binding VALUES(?)", (instance,))
            else:
                ensure(known[0] == instance, status=403)
            for item in data["notices"]:
                valid(item, ts)
                self._record(db, item, ts)
        with self.guard:
            self.last = time.monotonic()

    def ack(self, d):
        ensure(type(d) is dict and d.keys() == {"id","site","revision"} and
               d["site"] in (*SITES, "Server") and type(d["id"]) is str and
               re.fullmatch("(?:FD|SYS)-[A-F0-9]{12}", d["id"]) and
               type(d["revision"]) is int and 0 < d["revision"] < 2**53)
        with self.db() as db:
            changed = db.execute("""UPDATE notice SET ack=COALESCE(ack,:ts)
                WHERE id=:id AND site=:site AND revision=:revision AND current=1
                AND state IN ('waiting','handover')""", dict(d, ts=int(time.time())))
            ensure(changed.rowcount == 1, status=409)

    def sample(self, issue, ts):
        """Fehler dreimal prüfen, Ausfall bis zur Entstörung als eigenen Vorgang führen."""
        self.faults = self.faults + 1 if issue else 0
        with self.db() as db:
            old = db.execute("""SELECT * FROM notice WHERE current=1 AND site='Server'
                                AND state='waiting'""").fetchone()
            if issue and not old and self.faults >= 3:
                item = dict(id="SYS-"+secrets.token_hex(6).upper(), site="Server", revision=1,
                            level=0, state="waiting", kind=issue, at=ts)
                self._record(db,item,ts)
            if old and (not issue or
                        (old["ack"] is None and old["level"] == 0 and ts-old["at"]>=20)):
                item = {k:old[k] for k in ("id","site","kind")}
                item.update(revision=old["revision"]+1, at=ts,
                            state="waiting" if issue else "closed", level=2 if issue else 0)
                self._record(db,item,ts)
        with self.guard:
            self.status, self.checked, self.pulse = issue or "ready", ts, time.monotonic()

    def board(self):
        with self.db() as db:
            current = db.execute("""SELECT * FROM notice WHERE current=1 AND state<>'closed'
                ORDER BY (site='Server') DESC, (state='accepted'), (ack IS NOT NULL),
                level DESC, received DESC""").fetchall()
            past = db.execute("""SELECT * FROM notice WHERE current=1 AND state='closed'
                ORDER BY received DESC, rowid DESC LIMIT 10""").fetchall()
        with self.guard:
            status = self.status if time.monotonic()-self.pulse < LAG else "storage"
            return dict(status=status, checked=self.checked, cases=[dict(r) for r in current+past])

    def probe(self):
        try:
            port = address(self.root)["port"]
            with closing(http.client.HTTPConnection("127.0.0.1",port,timeout=1)) as conn:
                conn.request("GET", "/health/ready")
                reply = conn.getresponse()
                if reply.status != 200 or strict_json(reply.read(128)) != {"status":"ready"}:
                    return "unready"
        except Exception:
            return "offline"
        with self.guard:
            if self.last is None or time.monotonic()-self.last >= LAG:
                return "channel"
        return None

    def watch(self, stop):
        while not stop.is_set():
            try:
                self.sample(self.probe(), int(time.time()))
            except Exception:
                with self.guard:
                    self.status = "storage"
            stop.wait(PERIOD)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(3)

    def respond(self, code, body=b"{}", mime="application/json"):
        self.send_response(code)
        if self.path != "/probe" or code != 200:
            self.close_connection = True
            self.send_header("Connection","close")
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","no-store")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("X-Frame-Options","DENY")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; frame-ancestors 'none'; form-action 'none'; base-uri 'none'; object-src 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get_all("Host") != [self.server.addr]:
            return self.respond(403)
        item = self.server.assets.get(self.path)
        if item is None:
            return self.respond(404)
        self.respond(200,*item)

    def _check(self, field, expected):
        values = self.headers.get_all(field) or []
        ensure(len(values)==1 and hmac.compare_digest(values[0].encode("latin1"), expected.encode()),
               status=403)

    def do_POST(self):
        try:
            self._check("Host", self.server.addr)
            self._check("Content-Type", "application/json")
            ensure(not self.headers.get_all("Transfer-Encoding"))
            sizes = self.headers.get_all("Content-Length") or []
            ensure(len(sizes)==1 and re.fullmatch("[1-9][0-9]{0,3}", sizes[0]))
            body = self.rfile.read(int(sizes[0]))
            ensure(len(body)==int(sizes[0]))
            origin = self.headers.get_all("Origin")
            if self.path == "/probe":
                ensure(not origin and re.fullmatch(rb"[0-9a-f]{32}",body),status=403)
                response = hmac.digest(self.server.pipe,b"probe:"+body,"sha256").hex().encode()
                return self.respond(200,response,"text/plain")
            if self.path == "/delivery":
                ensure(not origin and not self.headers.get_all(HEADER), status=403)
                key = self.server.pipe
                self._check("X-Delivery", hmac.digest(key,b"push:"+body,"sha256").hex())
                self.server.inbox.receive(strict_json(body))
                result = hmac.digest(key,b"stored:"+body,"sha256").hex().encode()
                return self.respond(200,result,"text/plain")
            self._check("Origin", "http://"+self.server.addr)
            self._check(HEADER, self.server.secret)
            data = strict_json(body)
            if self.path == "/ack":
                self.server.inbox.ack(data)
            else:
                ensure(self.path == "/board" and data == {})
            self.respond(200,json.dumps(self.server.inbox.board()).encode())
        except AppError as exc:
            self.respond(exc.status)
        except Exception:
            self.respond(503)


class Local(ThreadingHTTPServer):
    allow_reuse_address = False

    def handle_error(self, request, client_address):
        pass

    def process_request(self, request, client_address):
        if not self.slots.acquire(False):
            return self.shutdown_request(request)
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request,client_address)
        finally:
            self.slots.release()


@contextmanager
def receiver(root):
    root = Path(root).absolute()
    private_directory(root)
    private_folder(root)
    folder = root/"alarm"
    private_directory(folder)
    private_folder(folder)
    live = folder/LIVE
    ensure(not live.is_symlink())
    with lock_database(folder), Local(("127.0.0.1",0), Handler) as server:
        server.inbox = Inbox(root)
        server.slots = threading.BoundedSemaphore(12)
        server.assets = {
            "/": (HEAD.encode(),"text/html; charset=utf-8"),
            "/alarm316.css": ((ROOT/"web/alarm316.css").read_bytes(),"text/css"),
            "/alarm316.js": ((ROOT/"web/alarm316.js").read_bytes(),"application/javascript"),
            "/marke.svg": ((ROOT/"Marke/ShapeMyGym-auf-Hell.svg").read_bytes(),"image/svg+xml"),
        }
        server.addr = "127.0.0.1:"+str(server.server_port)
        server.pipe, server.secret = secrets.token_bytes(32), secrets.token_urlsafe(27)
        server.url = "http://"+server.addr+"/#"+server.secret
        meta = dict(port=server.server_port, start=server.secret, pipe=server.pipe.hex(), pid=os.getpid())
        with tempfile.NamedTemporaryFile(dir=folder,delete=False) as f:
            try:
                f.write(json.dumps(meta).encode())
                f.flush()
                os.fsync(f.fileno())
                f.close()
                replace_status(f.name,live)
            finally:
                Path(f.name).unlink(missing_ok=True)
        stop = threading.Event()
        worker = threading.Thread(target=server.inbox.watch,args=(stop,),daemon=True)
        worker.start()
        try:
            yield server
        finally:
            stop.set()
            worker.join()
            remove_status(live)
