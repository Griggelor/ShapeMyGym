"""Begrenzte Prozessaufsicht für einen privaten Verbund. Keine Steuerung per Statusdatei."""
from contextlib import closing, redirect_stdout
import http.client
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time

from .alarm316 import address, private_file, private_folder
from .betriebsschutz331 import remove_status
from .common import SITES, ensure, strict_json

ROOT = Path(__file__).resolve().parents[1]
FILE = "aufsicht317.json"
NAMES = ("Manager", "Alarm", *SITES)
STATES = ("running", "waiting", "checking", "blocked")
REASONS = ("ok", "exit", "unresponsive", "start", "limit", "config", "offline")
LIMIT, WINDOW = 3, 300
STALE, GRACE = 12, 45


def status(root):
    """Erlaubt nur bekannte Felder und Werte im Dashboard. Keine Prozess- oder Startdaten."""
    path = Path(root) / FILE
    if not path.exists() and not path.is_symlink():
        from .anlauf320 import expected
        return dict(enabled=expected(Path(root)), fresh=False, ok=False, restarts=0, services=[])
    try:
        entry = strict_json(private_file(path, 4096))
        ensure(type(entry) is dict and set(entry) == {"at","services"})
        records = entry["services"]
        ensure(type(records) is list and len(records)==len(NAMES))
        for name, row in zip(NAMES,records):
            ensure(type(row) is dict and set(row)=={"name","state","reason","restarts","retry"})
            ensure(row["name"]==name and row["state"] in STATES and row["reason"] in REASONS)
            ensure(type(row["restarts"]) is int and 0<=row["restarts"]<2**31
                   and type(row["retry"]) is int and 0<=row["retry"]<=4)
        ensure(type(entry["at"]) is int)
        fresh = 0 <= time.time()-entry["at"] < STALE
        return dict(enabled=True, fresh=fresh, ok=fresh and all(r["state"]=="running" for r in records),
                    restarts=sum(r["restarts"] for r in records),services=records)
    except (OSError,ValueError,TypeError,OverflowError,RecursionError):
        return dict(enabled=True, fresh=False, ok=False, restarts=0, services=[])


def _orphan(stop):
    # Der Schreiber gehört allein dem Verbundprozess, auch beim unvorhergesehenen Abbruch.
    try:
        os.read(0,1)
    except OSError:
        pass
    stop.set()
    # Der Manager registriert in seiner main-Funktion eigene Signalbehandlung.
    signal.raise_signal(signal.SIGTERM)
    time.sleep(15)
    os._exit(3)


def _manager_pulse(root, fd):
    # Nur die Erreichbarkeit prüfen. Fehlende Leser oder Alarme dürfen keinen Neustart auslösen.
    while True:
        try:
            live = address(root)
            if live.get("pid")==os.getpid():
                with closing(http.client.HTTPConnection("127.0.0.1",live["port"],timeout=2)) as c:
                    c.request("GET","/health/live")
                    reply = c.getresponse()
                    if reply.status==200 and strict_json(reply.read(128))=={"status":"live"}:
                        os.write(fd,b"+")
        except (ValueError,OSError,KeyError,http.client.HTTPException):
            pass
        time.sleep(1)


def worker(name,root):
    """Interner Kindprozess mit eigener Steuerleitung und einseitigem Lebenszeichen."""
    from .alarm316_receiver import receiver
    from .edge316_client import serve_reader
    from server315 import main,open_page
    ensure(name in NAMES)
    if os.name!="nt":os.umask(0o077)
    stop=threading.Event()
    for sig in (signal.SIGTERM,signal.SIGINT)+((signal.SIGBREAK,) if os.name=="nt" else ()):
        signal.signal(sig,lambda *unused:stop.set())
    fd=sys.stdout.fileno()
    threading.Thread(target=_orphan,args=(stop,),daemon=True).start()
    with redirect_stdout(sys.stderr):
        if name=="Manager":
            threading.Thread(target=_manager_pulse,args=(root,fd),daemon=True).start()
            return main()
        with (receiver(root) if name=="Alarm" else serve_reader(root,name)) as server:
            if "--open" in sys.argv[1:]:
                threading.Thread(target=open_page,args=(server.url,),daemon=True).start()
            server.timeout=.25
            next_beat=0
            while not stop.is_set():
                server.handle_request()
                t=time.monotonic()
                if t<next_beat:continue
                next_beat=t+1
                if name=="Alarm":
                    with server.inbox.guard:
                        if t-server.inbox.pulse>=12:continue
                        online=server.inbox.status=="ready"
                else:
                    online=server.reader.status()["online"]
                os.write(fd,b"+" if online else b"-")
    return 0


class Slot:
    def __init__(self,name):
        self.name=name
        self.proc=None
        self.last=None
        self.starts=[]
        self.restarts=0
        self.state,self.reason="checking","start"
        self.next_try=0
        self.started=0
        self.reader=None

    def snapshot(self,t):
        retry=max(0,math.ceil(self.next_try-t)) if self.state=="waiting" else 0
        return dict(name=self.name,state=self.state,reason=self.reason,restarts=self.restarts,retry=retry)

    def failed(self,t,reason):
        self.starts=[s for s in self.starts if s>t-WINDOW]
        if reason=="config" or len(self.starts)>=LIMIT:
            self.state,self.reason="blocked","config" if reason=="config" else "limit"
        else:
            self.state,self.reason="waiting",reason
            self.next_try=t+2**len(self.starts)

    def beat(self,proc):
        with proc.stdout as pipe:
            while True:
                data=pipe.read(1)
                if not data:break
                if self.proc is proc and data in (b"+",b"-"):
                    self.last=(time.monotonic(),data==b"+")

    def launch(self,args,quiet,restart=False):
        if restart:
            self.restarts+=1
            self.starts.append(time.monotonic())
        self.started=time.monotonic()
        self.state,self.reason="checking","start"
        self.last=None
        self.proc=subprocess.Popen(
            [sys.executable,"-X","utf8","-B",str(ROOT/"betrieb316.py"),"--worker317",self.name,*map(str,args)],
            cwd=ROOT,creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name=="nt" else 0,
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL if quiet else None,
            env=dict(os.environ,SHAPEMYGYM_WATCH_RESTART="1" if restart else "0"))
        self.reader=threading.Thread(target=self.beat,args=(self.proc,),daemon=True)
        self.reader.start()
        return self.proc

    def stop(self,hung=False):
        if self.proc is None:return
        proc=self.proc
        proc.stdin.close()
        if proc.poll() is None:
            try:proc.wait(timeout=1 if hung else 18)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)
        self.reader.join(timeout=1)
        self.proc=None

    def check(self,t):
        code=self.proc.poll()
        beat=self.last
        if code is not None:
            self.stop()
            self.failed(t,"config" if code==2 else "exit")
        elif t-(beat[0] if beat else self.started) >= (STALE if beat else GRACE):
            self.stop(hung=True)
            self.failed(time.monotonic(),"unresponsive")
        elif beat:
            self.state,self.reason=("running","ok") if beat[1] else ("checking","offline")


class Supervisor:
    def __init__(self,root,jobs,stop,quiet):
        self.root=root
        self.slots={name:Slot(name) for name in NAMES}
        self.args={}
        self.jobs=jobs
        self.stop=stop
        self.quiet=quiet
        self.closing=threading.Event()
        self.task=None

    def add(self,name,args):
        self.args[name]=args
        self.jobs[name]=self.slots[name].launch(args,self.quiet)

    def start(self):
        self.task=threading.Thread(target=self.run,daemon=True)
        self.task.start()

    def run(self):
        from server315 import private
        previous=None
        written=0
        while not self.stop.is_set() and not self.closing.is_set():
            for name,slot in self.slots.items():
                if self.stop.is_set() or self.closing.is_set():return
                t=time.monotonic()
                if slot.proc is not None:
                    slot.check(t)
                elif slot.state=="waiting" and t>=slot.next_try:
                    try:
                        self.jobs[name]=slot.launch(self.args[name],self.quiet,restart=True)
                    except OSError:
                        slot.failed(t,"start")
            t=time.monotonic()
            rows=[slot.snapshot(t) for slot in self.slots.values()]
            if rows!=previous or t-written>=3:
                try:
                    private_folder(self.root)
                    private(self.root/FILE,dict(at=int(time.time()),services=rows))
                except (OSError,ValueError):
                    if previous is not None and not self.quiet:
                        print("Aufsichtsstatus konnte nicht gespeichert werden.",flush=True)
                    previous=None
                else:
                    previous,written=rows,t
            self.closing.wait(.25)

    def close(self):
        self.closing.set()
        if self.task:self.task.join()
        for slot in self.slots.values():
            if slot.proc:slot.proc.stdin.close()
        for slot in reversed(list(self.slots.values())):
            slot.stop()
        remove_status(self.root/FILE)
