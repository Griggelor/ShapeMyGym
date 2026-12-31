"""Eigenständiger Manager mit eigener Oberfläche und Verbindung zum lokalen Labor."""
from contextlib import closing
from pathlib import Path
import socket
import secrets
import threading
from . import link_protocol as wire, providers, diagnostics as diag
from .manager_node import Node
from .link_trial import TestContext
from .common import AppError,ensure,sim_time
from .errors import describe, SessionExpired
from .server import mount
from restore import lock_database


class Manager:
    simulator=False

    def __init__(self,file):
        self.file=Path(file).absolute()
        self.config=wire.read_link(self.file)
        self.slot=self.config["slot"]
        self.path=self.file.with_name("spiel-"+self.slot+".verwaltung.sqlite3")
        ensure(not self.path.is_symlink(),"Die Testverwaltung benötigt einen eigenen lokalen Spielstand.")
        self.backend=self
        self.ready=threading.Event()
        self.stopped=threading.Event()
        self.worker=self.sock=self.failure=None
        self.peer=self.ticket=""
        self.generation=0
        self.can_check=False
        self.checks={}
        self.check_lock=threading.Lock()

    def start(self,port,secret):
        self.worker=threading.Thread(target=self._serve,args=(port,secret),daemon=True,name="Manager-Fachdienst")
        self.worker.start()
        if not self.ready.wait(timeout=45):raise wire.offline()
        if self.failure:raise self.failure
        if self.stopped.is_set():raise wire.offline()

    def close(self):
        self.stopped.set()
        if self.sock:
            try:self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:pass
        if self.worker:self.worker.join(timeout=8)

    def link_status(self):
        return dict(mode="manager",online=self.ready.is_set() and not self.stopped.is_set(),
                    slot=self.slot,protocol=wire.V,generation=self.generation,
                    managerVersion=wire.MANAGER_VERSION,simulatorVersion=self.config["simulatorVersion"],
                    peer=self.peer if not self.stopped.is_set() else "")

    def request(self,session,op,data,*,member_deadline=None):
        if member_deadline is None:
            return self._request(session,op,data)
        ensure(self.can_check,"Simulator für App-Buchungen aktualisieren.",code="PROVIDER_MISMATCH")
        ensure(op.startswith("member.") or op=="access.issue")
        tag=secrets.token_hex(16)
        with self.check_lock:
            self.checks[tag]=(session,op,data.get("_site"),member_deadline)
        try:
            return self._request(session,op,data,memberCheck=tag)
        finally:
            with self.check_lock:
                self.checks.pop(tag,None)

    def _request(self,session,op,data,**extra):
        ensure(not op.startswith(("sim.","link.")) and "_adapter" not in data,
               "Spielbefehle nur über den Simulator ausführen.",code="ACCESS_DENIED",status=403)
        if self.stopped.is_set():raise wire.offline()
        t=diag.current()
        try:
            with closing(wire.connect(self.config["port"],timeout=120)) as sock, sock.makefile("rb") as reader:
                wire.send(sock,dict(v=wire.V,type="command",ticket=self.ticket))
                wire.send(sock,dict(op=op,data=data,session=session,support=t.ref if t else None,**extra),wire.MAX_REQUEST)
                answer=wire.read(reader,wire.MAX_REPLY)
                if answer.get("v")!=wire.V:raise ValueError()
        except (ValueError,OSError):
            raise wire.offline() from None
        return wire.result(answer)

    def _serve(self,port,secret):
        try:
            with closing(providers.LinkedBackend()) as provider, closing(wire.connect(self.config["port"])) as sock:
                self.sock=sock
                sock.settimeout(35)
                with sock.makefile("rb") as reader:
                    self._join(sock,reader,provider,port,secret)
        except Exception as exc:
            with diag.trace(self.path,"link.attach" if not self.ready.is_set() else "link.detach") as t:
                if not self.stopped.is_set():
                    t.record("api","connect","PROVIDER_UNAVAILABLE",level="WARN",exc=exc)
            self.failure=exc if isinstance(exc,AppError) else wire.offline()
        finally:
            self.stopped.set()
            self.ready.set()

    def _join(self,sock,reader,provider,port,secret):
        hello=wire.profile(type="attach",slot=self.slot,key=self.config["key"],
                 managerVersion=wire.MANAGER_VERSION,callback=provider.callback_port,
                 webPort=port,webKey=secret,location=wire.location_tag(self.file))
        hello["features"].extend(("kapri.eui64.v1","operations.v1","facility.v1","brand.v1"))
        wire.send(sock,hello)
        welcome=wire.read(reader,4096)
        if welcome.get("type")=="reject":wire.result(welcome)
        wire.verify(welcome)
        ensure(welcome.get("type")=="welcome" and welcome.get("slot")==self.slot
               and wire.valid_port(welcome.get("webPort")) and wire.matches(wire.WEBKEY,welcome.get("webKey"))
               and wire.matches(wire.TOKEN,welcome.get("ticket"))
               and welcome["simulatorVersion"]==self.config["simulatorVersion"]
               and type(welcome["generation"]) is int and welcome["generation"]>0,
               wire.MISMATCH,code="PROVIDER_MISMATCH")
        provider.attach(welcome["partnerPort"],welcome["partnerKey"])
        self.can_check=welcome.get("memberCommit")==1
        self.generation=welcome["generation"]
        self.ticket=welcome["ticket"]
        self.peer=f'http://{wire.ADDRESS}:{welcome["webPort"]}/spiel#'+welcome["webKey"]
        # Nur der Manager öffnet diese SQLite-Datei. Der Ort wird lokal aus dem
        # akzeptierten Spielstand abgeleitet, kein Pfad steht in der Nachricht.
        with lock_database(self.path):
            with sim_time(**welcome["clock"]):
                node=Node(self.path,provider)
            with closing(node.db),closing(TestContext()) as trial:
                wire.send(sock,dict(type="ready",v=wire.V))
                seq=0
                while not self.stopped.is_set():
                    message=wire.read(reader)
                    ensure(message.get("v")==wire.V)
                    if message.get("type")=="online":
                        ensure(not self.ready.is_set() and message.get("generation")==self.generation)
                        sock.settimeout(None)
                        self.ready.set()
                        continue
                    seq+=1
                    ensure(message.get("type")=="rpc" and message.get("seq")==seq)
                    ensure(self.ready.is_set() or message.get("verb")=="receipt")
                    answer=self._execute(node,message,trial)
                    wire.send(sock,dict(answer,v=wire.V,type="answer",seq=seq),
                              wire.BACKUP_BYTES if message["verb"]=="snapshot" else wire.MAX_REPLY)

    def _commit_check(self,node,request):
        tag=request.get("memberCheck")
        if tag is None:
            return None
        def verify():
            with self.check_lock:
                record=self.checks.get(tag)
                if not record or record[:3]!=(request["session"],request["op"],request["site"]):
                    raise SessionExpired()
                node.service.context(node.db,record[0],record[2])
                if not record[3]():
                    raise SessionExpired()
        return verify

    def _execute(self,node,message,trial):
        events=[]
        def emit(kind,data):
            events.append([kind,data])
        with diag.trace(self.path,message["op"]) as t:
            if wire.matches(wire.SUPPORT,message.get("support")):t.ref=message["support"]
            try:
                if message["verb"].startswith("trial."):
                    ensure(node.ctx and node.ctx["role"]=="admin" and node.ctx["demo"])
                    value=trial.command(message["verb"],message["data"],emit)
                else:
                    if message["verb"]=="begin":
                        node.before_commit=self._commit_check(node,message["data"])
                    value=node.process(message["verb"],message["data"],emit)
                return dict(result=value,events=events)
            except Exception as exc:
                issue=describe(exc,t.op)
                if issue.status>=500:
                    t.record("database","execute",issue.code,level="ERROR",exc=exc,status=issue.status)
                return dict(error=wire.error(issue))


def build_manager(file,port=0):
    manager=Manager(file)
    server=mount(manager,port,split=True)
    try:
        manager.start(server.server_port,server.secret)
    except BaseException:
        server.server_close()
        raise
    return server
