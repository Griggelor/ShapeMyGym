"""Unabhängige Kontrollstelle für den Testverbund. Nur technische Zustandsmeldungen."""
from contextlib import closing, contextmanager
import hashlib
import hmac
import http.client
from pathlib import Path
import json
import os
import re
import secrets
import sqlite3
import ssl
import tempfile
import threading
import time
from types import SimpleNamespace

from . import netz318
from .alarm316 import private_folder, private_file, address, channel, _utc
from .alarm316_receiver import Handler, Local, HEADER
from .betriebsschutz331 import private_directory, replace_status, remove_status
from .common import AppError, ensure, strict_json
from .aufsicht317 import status as supervision
from .team316 import HOST, SecureServer, context, fingerprint, Transport
from restore import lock_database

ROOT = Path(__file__).resolve().parents[1]
SIGNAL = "pruefdienst317.json"
PORT = 18737
PERIOD = 2
LAG = 15
DOWN = 3
UP = 2
ESCALATE = 20
REMOTE = ("ready","server","unready","channel")
FAULTS = ("server","unready","channel","offline","tls","invalid","storage")


def publish(path, info):
    ensure(not path.is_symlink())
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as out:
        try:
            out.write(json.dumps(info,separators=(",",":")).encode("ascii"))
            out.flush()
            os.fsync(out.fileno())
            out.close()
            replace_status(out.name,path)
        finally:
            Path(out.name).unlink(missing_ok=True)


def status(root):
    """Metadaten für den Manager. Bei abgestürztem Prüfdienst läuft der Status aus."""
    try:
        record = strict_json(private_file(Path(root)/SIGNAL))
        ts = int(time.time())
        last,seen = record["last"],record["seen"]
        ensure(type(seen) is int and 0 <= ts-seen < LAG)
        ensure(last is None or type(last) is int and 0 < last <= ts)
        return dict(enabled=True,connected=bool(last and ts-last < LAG),last=_utc(last))
    except (OSError,ValueError,TypeError,KeyError,OverflowError):
        return dict(enabled=False,connected=False,last=None)


def board(root):
    """Authentifizierter Lesezugriff auf ein lokales Fenster ohne Nutzeranmeldung."""
    info = address(Path(root),receiver=True)
    with channel(info) as conn:
        conn.request("POST","/board",b"{}",{"Content-Type":"application/json",
                     "Origin":"http://127.0.0.1:"+str(info["port"]), HEADER:info["start"]})
        result = conn.getresponse()
        ensure(result.status == 200)
        data = strict_json(result.read(131073))
        ensure(type(data) is dict)
        return data


def condition(root):
    # Der authentifizierte Alarmprozess prüft selbst /health/ready und den Versandkanal.
    # Keinen Teil der Fallliste an den abgesetzten Rechner weiterleiten.
    try:
        data = board(root/"alarm")
        checked = data["checked"]
        if type(checked) is not int or not 0 <= int(time.time())-checked < 8:
            return "channel"
        state = {"ready":"ready","offline":"server","unready":"unready"}.get(data["status"],"channel")
        if state=="ready":
            from .betrieb317 import maintenance_fault
            from .anlauf320 import report
            startup = report(root)
            if startup is not None:
                return "ready" if startup["ready"] else "unready"
            if maintenance_fault(root):return "unready"
            overview = supervision(root)
            if overview["enabled"] and not overview["ok"]:
                return "unready"
        return state
    except Exception:
        return "channel"


class Request(Transport):
    def do_POST(self):
        self.reply(403,{})

    def do_GET(self):
        expected = HOST+":"+str(self.server.server_port)
        device = hashlib.sha256(self.connection.getpeercert(binary_form=True)).hexdigest()
        if (self.path != "/v1/status" or self.headers.get_all("Host") != [expected]
            or any(self.headers.get_all(h) for h in ("Transfer-Encoding","Content-Length","Origin"))
            or not hmac.compare_digest(self.server.device,device)):
            return self.reply(403,{})
        self.reply(200,dict(status=condition(self.server.root)))
        self.server.last = int(time.time())
        self.server.changed.set()


@contextmanager
def sender(root, profile, port=PORT, *, bind=HOST, peers=()):
    """Eigener TLS-Dienst mit genau einem zugelassenen Zertifikat."""
    bind,peers = netz318.validate(bind,peers)
    root,profile = Path(root).absolute(),Path(profile).absolute()
    private_folder(root)
    tls = context(profile,True)
    catalog = profile/"geraete.json"
    ensure(catalog.is_file() and not catalog.is_symlink() and catalog.stat().st_size<=1024,
           "Eigener Gerätekatalog für die Kontrollstelle erforderlich.")
    users = strict_json(catalog.read_bytes())
    ensure(type(users) is list and len(users)==1 and type(users[0]) is dict and
           type(users[0].get("device")) is str and re.fullmatch("[a-f0-9]{64}",users[0]["device"]),
           "Ein eigenes Prüfpaar mit genau einer Gegenstelle verwenden.")
    teamca = root/"Teamprofile"/"Server"/"ca.crt"
    ensure(not teamca.exists() or fingerprint(teamca)!=fingerprint(profile/"ca.crt"),
           "Getrenntes Prüfpaar erforderlich.")
    marker = root/SIGNAL
    with lock_database(marker), SecureServer((bind,port),Request,peers=peers) as srv:
        srv.team,srv.root = SimpleNamespace(tls=tls),root
        srv.device = users[0]["device"]
        srv.changed,srv.last = threading.Event(),None
        stop = threading.Event()
        def mark():
            publish(marker,dict(seen=int(time.time()),last=srv.last))
        def pulse():
            while not stop.is_set():
                srv.changed.wait(5)
                srv.changed.clear()
                if stop.is_set() or not worker.is_alive():break
                try:mark()
                except OSError:pass
                stop.wait(.25)
        mark()
        heartbeat = threading.Thread(target=pulse,daemon=True)
        worker = threading.Thread(target=srv.serve_forever,args=(.15,),daemon=True)
        worker.start()
        heartbeat.start()
        try:
            yield srv
        finally:
            stop.set()
            srv.changed.set()
            heartbeat.join()
            srv.shutdown()
            worker.join()
            remove_status(marker)


def probe(tls, port, host=HOST):
    try:
        with netz318.connection(tls,port,host,timeout=3) as conn:
            conn.request("GET","/v1/status",headers={"Host":HOST+":"+str(port)})
            reply = conn.getresponse()
            if reply.status==403:return "tls"
            if reply.status!=200 or reply.headers.get_content_type()!="application/json":return "invalid"
            data = strict_json(reply.read(129))
            ensure(type(data) is dict and set(data)=={"status"} and data["status"] in REMOTE)
            return data["status"]
    except ssl.SSLError:return "tls"
    except (http.client.HTTPException,OSError):return "offline"
    except (ValueError,TypeError):return "invalid"


class Inbox:
    """Lokale, eigenständige Störungshistorie. Eine aktive Meldung pro Prüfziel."""
    def __init__(self,root):
        self.root = root
        self.path = root/"kontrolle.sqlite3"
        self.guard = threading.RLock()
        self.status = "checking"
        self.checked = self.good = None
        self.down = self.up = 0
        self.updated = time.monotonic()
        # Eine beim Neustart bereits offene Störung hat keine belastbare Startuhr.
        self.escalate_at = None
        private_folder(root)
        marker = root/"eingerichtet"
        ensure(not marker.is_symlink() and (self.path.exists() or not marker.exists()),
               "Speicher der Kontrollstelle fehlt.")
        if not self.path.exists():
            self.path.touch(mode=0o600,exist_ok=False)
        with self.db() as db:
            if not marker.exists():
                db.execute("""CREATE TABLE IF NOT EXISTS incident(
                  id TEXT PRIMARY KEY, kind TEXT, at INTEGER, level INTEGER,
                  revision INTEGER, ack INTEGER, ended INTEGER)""")
                db.execute("CREATE UNIQUE INDEX IF NOT EXISTS one_alarm ON incident((1)) WHERE ended IS NULL")
                db.execute("PRAGMA user_version=1")
            ensure(db.execute("PRAGMA user_version").fetchone()[0]==1 and
                   db.execute("PRAGMA quick_check").fetchone()[0]=="ok","Kontrollspeicher prüfen.")
            db.execute("SELECT id,kind,at,level,revision,ack,ended FROM incident LIMIT 1")
        if not marker.exists():marker.touch(mode=0o600,exist_ok=False)

    @contextmanager
    def db(self):
        private_folder(self.root)
        path = self.path
        ensure(not path.is_symlink() and path.is_file() and path.stat().st_nlink==1 and
               (os.name=="nt" or path.stat().st_uid==os.geteuid() and not path.stat().st_mode & 0o077))
        with closing(sqlite3.connect(path.as_uri()+"?mode=rw",uri=True,timeout=1)) as db,db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA trusted_schema=OFF")
            yield db

    @staticmethod
    def active(db):
        return db.execute("SELECT * FROM incident WHERE ended IS NULL").fetchone()

    def sample(self,kind,ts,*,monotonic=None):
        ensure(kind=="ready" or kind in FAULTS)
        with self.guard:
            instant=time.monotonic() if monotonic is None else monotonic
            deadline=self.escalate_at
            ok = kind=="ready"
            down,up = (0,min(UP,self.up+1)) if ok else (min(DOWN,self.down+1),0)
            with self.db() as db:
                row = self.active(db)
                if row and up==UP:
                    deadline=None
                    db.execute("UPDATE incident SET ended=? WHERE id=?",(ts,row["id"]))
                    db.execute("DELETE FROM incident WHERE rowid NOT IN (SELECT rowid FROM incident ORDER BY rowid DESC LIMIT 100)")
                elif row and not ok and row["ack"] is None and not row["level"] and (
                        deadline is None or instant>=deadline):
                    db.execute("UPDATE incident SET level=1,revision=revision+1 WHERE id=?",(row["id"],))
                elif not row and down==DOWN:
                    deadline=instant+ESCALATE
                    db.execute("INSERT INTO incident VALUES (?,?,?,0,1,NULL,NULL)",
                               ("PR-"+secrets.token_hex(6).upper(),kind,ts))
            self.escalate_at=deadline
            self.down,self.up = down,up
            self.status,self.checked,self.updated = kind,ts,time.monotonic()
            if ok:self.good = ts

    def ack(self,data):
        ensure(type(data) is dict and set(data)=={"id","revision"} and
               type(data["id"]) is str and re.fullmatch("PR-[A-F0-9]{12}",data["id"]) and
               type(data["revision"]) is int and data["revision"] in (1,2))
        with self.guard,self.db() as db:
            update = db.execute("""UPDATE incident SET ack=COALESCE(ack,?)
               WHERE id=? AND revision=? AND ended IS NULL""",
               (int(time.time()),data["id"],data["revision"]))
            ensure(update.rowcount==1,"Meldung aktualisieren.",status=409)

    def board(self):
        with self.guard,self.db() as db:
            row = self.active(db)
            history = db.execute("SELECT * FROM incident WHERE ended IS NOT NULL ORDER BY rowid DESC LIMIT 8")
            state = "storage" if time.monotonic()-self.updated>=LAG else self.status
            return dict(status=state,checked=self.checked,good=self.good,down=self.down,up=self.up,
                         current=dict(row) if row else None,history=[dict(e) for e in history])

    def watch(self,stop,tls,port,host=HOST,notify=None,gui=None):
        while not stop.is_set():
            try:
                self.sample(probe(tls,port,host),int(time.time()))
                if notify:notify.tick(True,gui.is_alive())
            except Exception:
                with self.guard:
                    self.status = "storage"
                    self.down = self.up = 0
            stop.wait(PERIOD)


class Display(Handler):
    def do_POST(self):
        if self.path not in ("/probe","/board","/ack"):
            return self.respond(403)
        super().do_POST()


@contextmanager
def observer(root,profile,port=PORT,host=HOST):
    """Beobachter und Browserfenster auf dem unabhängigen Prüfplatz."""
    netz318.host(host)
    root = Path(root).absolute()
    private_directory(root)
    private_folder(root)
    ensure(not any((root/name).exists() for name in ("profil.id","bestand","empfang.sqlite3","station.key")),
           "Eigenen privaten Ordner für die Kontrollstelle angeben.")
    ensure(1<=port<=65535)
    tls = context(Path(profile),False)
    live = root/"laufend.json"
    ensure(not live.is_symlink())
    with lock_database(root/"kontrolle"),Local((HOST,0),Display) as server:
        ensure(not live.exists() or (root/"eingerichtet").is_file(),
               "Eigenen privaten Ordner für die Kontrollstelle angeben.")
        server.inbox = Inbox(root)
        server.slots = threading.BoundedSemaphore(12)
        server.assets = {"/"+("monitor317."+name if name!="html" else ""):
                         ((ROOT/"web"/("monitor317."+name)).read_bytes(),mime)
                         for name,mime in [("html","text/html; charset=utf-8"),("js","text/javascript"),("css","text/css")]}
        server.assets["/marke.svg"] = ((ROOT/"Marke/ShapeMyGym-auf-Hell.svg").read_bytes(),"image/svg+xml")
        server.addr = HOST+":"+str(server.server_port)
        server.pipe,server.secret = secrets.token_bytes(32),secrets.token_urlsafe(27)
        server.url = "http://"+server.addr+"/#"+server.secret
        publish(live,dict(port=server.server_port,start=server.secret,pipe=server.pipe.hex(),pid=os.getpid()))
        stop = threading.Event()
        from .anlauf320 import Notify
        notify = Notify(os.environ.get("SHAPEMYGYM_CONTROL_NOTIFY")=="1")
        gui = threading.Thread(target=server.serve_forever,args=(.15,),daemon=True)
        worker = threading.Thread(target=server.inbox.watch,args=(stop,tls,port,host,notify,gui),daemon=True)
        gui.start()
        worker.start()
        try:
            yield server
        finally:
            notify.stopping()
            stop.set()
            server.shutdown()
            gui.join()
            worker.join(timeout=8)
            remove_status(live)
