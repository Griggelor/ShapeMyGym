"""Langlebiges lokales Studio. Der Manager verbindet sich aktiv und lässt sich wechseln."""
from contextlib import closing
from datetime import date
import json
import os
from pathlib import Path
import secrets
import select
import socket
from socketserver import StreamRequestHandler, ThreadingTCPServer
import threading

from . import lab, lab_store, simulator, providers, diagnostics as diag, link_protocol as wire
from .common import AppError, SITES, ensure, one
from .db import connect
from .errors import describe
from .server import mount


class Listener(ThreadingTCPServer):
    daemon_threads=True
    request_queue_size=12

    def handle_error(self,request,client_address):
        # Nur ein fester Diagnosecode. Keine Inhalte der Übertragung ausgeben.
        with diag.trace(self.hub.gateway.path,"link.command") as t:
            t.record("sim","receive","PROVIDER_MISMATCH",level="WARN")


class Session(StreamRequestHandler):
    timeout=5
    disable_nagle_algorithm=True

    def handle(self):
        hub=self.server.hub
        try:
            hello=wire.read(self.rfile,4096)
            if hello.get("type")=="attach":
                if not wire.auth(hub.key,hello.get("key")):return
                hub.attach(self.connection,self.rfile,hello)
            elif hello.get("type")=="command":
                hub.transaction(self.connection,self.rfile,hello)
        except (ValueError,TypeError,KeyError,OSError):
            return


class Hub:
    def __init__(self,gateway):
        self.gateway=gateway
        self.slot=gateway.path.stem[-1]
        self.file=gateway.path.with_name(wire.NAME)
        self.key=secrets.token_hex(32)
        self.listener=self.worker=self.sock=self.reader=self.partner=None
        self.closed=threading.Event()
        self.brand=False
        self.command_check=None
        self.facility=False
        self.operations=False
        self.generation=0
        self.sessions={}
        self.peer=self.version=self.ticket=""
        self.online=False
        self.seq=0

    def start(self,port,secret):
        self.web_port,self.secret=port,secret
        self.listener=Listener((wire.ADDRESS,0),Session)
        self.listener.hub=self
        self.worker=threading.Thread(target=self.listener.serve_forever,args=(.1,),daemon=True)
        self.worker.start()
        config=wire.profile(port=self.listener.server_address[1],key=self.key,slot=self.slot,
                            simulatorVersion=wire.SIM_VERSION)
        temp=self.file.with_suffix("."+secrets.token_hex(6)+".part")
        try:
            ensure(not self.file.is_symlink(),"Verbindungsdatei prüfen.")
            with os.fdopen(os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"w",encoding="ascii") as f:
                json.dump(config,f)
            os.replace(temp,self.file)
        finally:
            temp.unlink(missing_ok=True)

    @property
    def connected(self):
        return self.sock is not None

    @property
    def alive(self):
        return bool(self.online and self.connected and self.partner and self.partner.alive)

    def stale(self):
        # Nur unter der Standortsperre, wenn keine Antwort aussteht.
        if not self.connected:return False
        return not self.partner.alive or bool(select.select([self.sock],[],[],0)[0])

    def drop(self):
        """Erst die Sitzung entwerten, dann den privaten Partnerdienst beenden."""
        sock,self.sock=self.sock,None
        self.reader=None
        self.online=False
        self.sessions.clear()
        self.ticket=self.peer=self.version=""
        self.operations=False
        if sock:
            try:sock.shutdown(socket.SHUT_RDWR)
            except OSError:pass
        if self.partner:
            self.partner.close()
            self.partner=None

    def pause(self):
        with closing(connect(self.gateway.path)) as db:
            if not one(db,"SELECT 1 FROM pending"):
                for site in SITES:self.gateway.pause(db,site)

    def close(self):
        if self.closed.is_set():return
        self.closed.set()
        if self.worker:
            self.listener.shutdown()
            self.listener.server_close()
            self.worker.join(timeout=3)
        with self.gateway.guard:
            self.drop()
            self.pause()
            if self.file.is_file() and not self.file.is_symlink():
                try:
                    if wire.auth(self.key,wire.read_link(self.file)["key"]):self.file.unlink()
                except (ValueError,OSError):pass

    def trial(self):
        from .link_trial import Trial
        return Trial(self)

    def call(self,verb,emit=None,**data):
        if not self.connected or not self.partner.alive:raise wire.offline()
        t=diag.current()
        if verb=="begin" and self.command_check is not None:
            data["memberCheck"]=self.command_check
        self.seq+=1
        seq=self.seq
        try:
            wire.send(self.sock,dict(v=wire.V,type="rpc",seq=seq,verb=verb,data=data,
                                     op=t.op if t else "unknown",support=t.ref if t else None),
                      wire.MAX_REQUEST)
            reply=wire.read(self.reader,wire.BACKUP_BYTES if verb=="snapshot" else wire.MAX_REPLY)
            if (reply.get("v")!=wire.V or reply.get("type")!="answer" or reply.get("seq")!=seq
                    or type(reply.get("events",[])) is not list):
                raise ValueError()
        except (OSError,ValueError,TypeError):
            self.drop()
            raise wire.offline() from None
        result=wire.result(reply)
        if emit:
            for kind,fields in reply["events"]:emit(kind,fields)
        return result

    def attach(self,sock,reader,hello):
        gw=self.gateway
        with gw.guard,diag.trace(gw.path,"link.attach") as t:
            try:
                wire.verify(hello)
                ensure(hello.get("slot")==self.slot and hello.get("location")==wire.location_tag(self.file),
                       "Die Datei gehört zu einem anderen Laborordner. Die Originaldatei am Spielstand wählen.")
                ensure(wire.matches(wire.BUILD,hello.get("managerVersion"))
                       and wire.valid_port(hello.get("webPort")) and wire.valid_port(hello.get("callback"))
                       and wire.matches(wire.WEBKEY,hello.get("webKey"))
                       and len({hello["webPort"],hello["callback"],self.web_port,self.listener.server_address[1]})==4)
                ensure(not self.closed.is_set())
                if self.stale():self.drop()
                ensure(not self.connected,"Ein Manager ist bereits verbunden. Zuerst sein Startfenster beenden.",
                       code="START_BUSY",status=409)
            except AppError as exc:
                wire.send(sock,dict(type="reject",error=wire.error(exc)))
                t.record("sim","validate",exc.code,level="WARN")
                return
            try:
                # Bereits genutzte Welten nur mit dem vollständigen Dreiersatz öffnen.
                lab_store.init(gw.path)
                self.partner=providers.PartnerHost(lab_store.components(gw.path)[2],hello["callback"])
                self.ticket=secrets.token_hex(32)
                sock.settimeout(30)
                wire.send(sock,wire.profile(type="welcome",ticket=self.ticket,memberCommit=1,
                    generation=self.generation+1,slot=self.slot,clock=gw.initial_clock,
                    simulatorVersion=wire.SIM_VERSION,webPort=self.web_port,webKey=self.secret,
                    partnerPort=self.partner.port,partnerKey=self.partner.key))
                ready=wire.read(reader,4096)
                ensure(ready==dict(type="ready",v=wire.V))
                self.sock,self.reader,self.seq=sock,reader,0
                sock.settimeout(65)
                gw.synchronize()
                self.version=hello["managerVersion"]
                self.brand="brand.v1" in hello["features"]
                self.facility="facility.v1" in hello["features"]
                self.operations="operations.v1" in hello["features"]
                self.kapri_eui64="kapri.eui64.v1" in hello["features"]
                self.peer=f'http://{wire.ADDRESS}:{hello["webPort"]}/#'+hello["webKey"]
                self.generation+=1
                self.online=True
                wire.send(sock,dict(type="online",v=wire.V,generation=self.generation))
                t.record("sim","connect","OK",level="INFO")
            except Exception as exc:
                t.record("sim","connect","PROVIDER_UNAVAILABLE",level="ERROR",exc=exc)
                if self.sock is None:
                    try:wire.send(sock,dict(type="reject",error=wire.error(describe(exc,"link.attach"))))
                    except OSError:pass
                self.drop()
                return
        try:
            while not self.closed.wait(.2):
                with gw.guard:
                    if self.sock is not sock or self.stale():break
        finally:
            with gw.guard:
                if self.sock is sock:
                    self.drop()
                if not self.connected and not self.closed.is_set():self.pause()
                with diag.trace(gw.path,"link.detach") as t:t.record("sim","finish","OK",level="INFO")

    def transaction(self,sock,reader,hello):
        # Die Manager-Oberfläche stellt den Auftrag. Die gemeinsame Transaktion
        # bindet Spieluhr und Bestätigung ein. Der Manager führt die Fachlogik aus.
        if not wire.auth(self.ticket,hello.get("ticket")):return
        if hello.get("v")!=wire.V:return
        packet=wire.read(reader)
        op=packet.get("op")
        if type(op) is not str or op.startswith(("sim.","link.")):return
        data=packet.get("data")
        if type(data) is not dict or "_adapter" in data:return
        support=packet.get("support")
        with self.gateway.guard,diag.trace(self.gateway.path,op) as t:
            if not wire.auth(self.ticket,hello.get("ticket")) or not self.alive:return
            if wire.matches(wire.SUPPORT,support):t.ref=support
            try:
                # Der gemeinsame Schreiber hält gateway.guard bis zur Antwort.
                self.command_check=packet.get("memberCheck")
                try:
                    value=self.gateway.routed("manager",packet.get("session"),op,data)
                finally:
                    self.command_check=None
                response=dict(v=wire.V,result=value)
            except Exception as exc:
                response=dict(v=wire.V,error=wire.error(describe(exc,op)))
        wire.send(sock,response)


class Laboratory(lab.Gateway):
    detached=True

    def __init__(self,path,start_day=None):
        self.path=Path(path).absolute()
        if start_day is not None:
            ensure(not self.path.exists(),"Ein Startdatum gilt nur für einen neuen Spielstand. Für die Fortsetzung --lab-date weglassen.")
            try:
                parsed=date.fromisoformat(start_day)
                ensure(parsed.isoformat()==start_day and 2000<=parsed.year<=2099)
            except (TypeError,ValueError):
                raise AppError("Startdatum als JJJJ-MM-TT von 2000 bis 2099 wählen.") from None
        self.guard=threading.RLock()
        self.start_day=lab_store.init(self.path,start_day)
        self.initial_clock=lab.startup_clock(self.start_day)
        self.backend=Hub(self)

    def start(self,port,secret):
        self.backend.start(port,secret)
        return lab.Driver(self)

    def request(self,session,op,data):
        with self.guard:
            if not self.backend.alive:raise wire.offline()
            ensure(op in ("info","login","logout","diagnostics") or op.startswith("sim."),
                   "Für diese Funktion die separate Verwaltung öffnen.",status=403,code="ACCESS_DENIED")
            return self.routed("server",session,op,data)

    def routed(self,origin,session,op,data):
        # Auch korrekte Sitzungen eines Fensters gelten nur für dessen Seite.
        sessions=self.backend.sessions
        if op not in lab.PUBLIC or op=="logout" and session:
            ensure(type(session) is str and sessions.get(session)==origin,
                   "Bitte an der aktuellen Anwendung erneut anmelden.",code="SESSION",status=401)
        value=super().request(session,op,data)
        if op in ("login","register","setup") and "session" in value:
            sessions[value["session"]]=origin
            if len(sessions)>4096:del sessions[next(iter(sessions))]
        if op=="logout":sessions.pop(session,None)
        return value

    def link_status(self):
        with self.guard:
            h=self.backend
            if h.stale():
                h.drop()
                h.pause()
            out=dict(mode="server",online=h.alive,slot=h.slot,protocol=wire.V,generation=h.generation,
                     managerVersion=h.version,simulatorVersion=wire.SIM_VERSION,peer=h.peer)
            if not h.alive:
                with closing(connect(self.path)) as db:
                    pending=one(db,"SELECT 1 FROM pending")
                    out["pausedAt"]={site:None if pending else
                        (simulator.read(db,"sim.game2."+site) or {}).get("at") for site in SITES}
            return out


def build_server(path,port=0,*,start_day=None):
    return mount(Laboratory(path,start_day),port,simulator=True,split=True)
