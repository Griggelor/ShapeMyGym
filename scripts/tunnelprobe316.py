"""Getrennten Testclient über eine lokale Weiterleitung prüfen. Nur Loopback, kein SSH."""
from contextlib import contextmanager, closing
import json
from pathlib import Path
import secrets
import select
import shutil
import socket
import socketserver
import subprocess
import sys
import tempfile
import threading
import time

HERE = Path(__file__).resolve().parent
PACKAGE = HERE.parent if HERE.name == "scripts" else Path.cwd().resolve()
LOCAL = "127.0.0.1"
SERVER = "127.0.0.2"
PROFILE = {"station.crt", "station.key", "ca.crt"}


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def client_process(port, code):
    """Der Kindprozess bekommt nur sein temporäres Geräteprofil und den Programmcode."""
    station = Path.cwd().resolve()
    require({x.name for x in station.iterdir()} == PROFILE, "Unzulässiges Clientprofil")
    def local_only(event, args):
        if event == "socket.connect":
            require(args[1] == (LOCAL,port), "Client darf nur den lokalen Tunnel erreichen")
        if event == "open" and isinstance(args[0], (bytes, str)):
            file = Path(args[0].decode() if isinstance(args[0],bytes) else args[0]).resolve()
            if file.is_relative_to(station.parent) and not file.is_relative_to(station):
                raise PermissionError("Kein Zugriff auf den Serverbestand")
    sys.addaudithook(local_only)
    sys.path.insert(0,str(code))
    from team316 import bridge
    with bridge(station, port) as httpd:
        # Nur die private Pipe des Prüfprozesses erhält die Startdaten.
        print(json.dumps({"port":httpd.server_port,"start":httpd.secret}),flush=True)
        httpd.serve_forever(poll_interval=.1)


@contextmanager
def separate_client(folder, port):
    with subprocess.Popen([sys.executable,"-B",str(Path(__file__).resolve()),"--client",
                           str(port),str(PACKAGE)],cwd=folder,stdout=subprocess.PIPE,
                           stdin=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as proc:
        try:
            line = proc.stdout.readline()
            require(line and proc.poll() is None, "Teamfenster konnte nicht starten")
            yield json.loads(line)
        finally:
            proc.terminate()
            try: proc.wait(timeout=5)
            except subprocess.TimeoutExpired: proc.kill();proc.wait()


class Forward(socketserver.BaseRequestHandler):
    """Nur bidirektionale Byteweiterleitung. Der Testhelfer terminiert keine TLS-Sitzung."""
    def handle(self):
        if self.client_address[0] != LOCAL:
            return
        try:
            with closing(socket.create_connection((SERVER,self.server.server_address[1]),timeout=3)) as upstream:
                self.request.settimeout(3)
                with self.server.guard:
                    self.server.transfers += 1
                sockets = {self.request:upstream,upstream:self.request}
                while not self.server.cut.is_set():
                    reading,_,_=select.select(list(sockets),[],[],.1)
                    for source in reading:
                        chunk = source.recv(65536)
                        if not chunk:
                            return
                        sockets[source].sendall(chunk)
        except OSError:
            return


class Tunnel(socketserver.ThreadingTCPServer):
    allow_reuse_address=True
    daemon_threads=False
    def __init__(self, port):
        self.guard=threading.Lock()
        self.transfers=0
        self.cut=threading.Event()
        super().__init__((LOCAL,port),Forward)
    def __enter__(self):
        self.job=threading.Thread(target=self.serve_forever,args=(.05,),daemon=True)
        self.job.start()
        return self
    def __exit__(self,*args):
        self.cut.set()
        self.shutdown()
        self.job.join()
        self.server_close()


@contextmanager
def manager(server_data, server_cert):
    from app import team316 as tls
    from app.daemon315 import serve
    original=tls.SecureServer
    class SecondLoopback(original):
        # Nur die Bindeadresse des Testservers ändern. Host, Portprüfung, Zertifikate,
        # TLS, Anmelderegeln und die komplette Clientanwendung bleiben unverändert.
        def server_bind(self):
            require(self.server_address[0]==LOCAL,"Nur lokale Bindung")
            self.server_address=(SERVER,self.server_address[1])
            socketserver.TCPServer.server_bind(self)
            self.server_name,self.server_port=self.server_address
    tls.SecureServer=SecondLoopback
    try:
        with serve(server_data,team=server_cert,team_port=0) as h:
            require(h.service.team.http.server_address[0]==SERVER,"Zweite Loopback-Adresse fehlt")
            worker=threading.Thread(target=h.serve_forever,args=(.05,),daemon=True)
            worker.start()
            try:
                yield {"port":h.server_port,"start":h.secret},h.service.team.port
            finally:
                h.shutdown();worker.join()
    finally:
        tls.SecureServer=original


def run(root):
    sys.path.insert(0,str(PACKAGE))
    from scripts.teamprofil316 import create
    from scripts.serverprobe315 import exchange
    profiles=root/"Ausgabe"
    entry=create(profiles,number=1)[0]
    client=root/"Teamplatz"
    client.mkdir(mode=0o700)
    for name in PROFILE:
        shutil.copy2(profiles/"Team-01"/name,client/name)
    shutil.rmtree(profiles/"Team-01")
    who="bereitschaft"
    credentials=dict(login=who,password=secrets.token_urlsafe(27))
    with manager(root/"Verwaltung",profiles/"Server") as (service,port), separate_client(client,port) as station:
        admin=exchange(service,"setup",password=secrets.token_urlsafe(27))["session"]
        def manage(op,**data):return exchange(service,op,admin,**data)
        def team(op,token="",**data):return exchange(station,op,token,**data)
        def login():return team("login",**credentials)["session"]
        def revoke():
            grant=manage("team.list")["devices"][0]
            manage("team.revoke",id=grant["id"],device=grant["device"],request_id="tunnel-revoke-316")
        manage("studio.user",role="service",**credentials)
        require(team("team.device")["device"]==entry["device"],"Abweichende Gerätekennung")
        team("login",want=503,**credentials)
        with Tunnel(port) as first:
            team("login",want=401,**credentials)
            manage("team.grant",user=who,hours=1,device=entry["device"],request_id="tunnel-grant-316")
            old=login()
            team("remote.board",old,site="Sued",want=403)
            team("server.status",old,want=403)
            item=team("remote.report",old,kind="help",request_id="tunnel-report-316")["case"]
            require(first.transfers>=4,"Kein nachgewiesener Transport")
        print("Teamplatz ohne Serverprofil, gleicher TCP-Port, Freigabe und Standortbindung OK",flush=True)
        attempted=dict(id=item["id"],revision=item["revision"],request_id="tunnel-action-316")
        team("remote.ack",old,want=503,**attempted)
        team("login",want=503,**credentials)
        require(manage("remote.board")["cases"][0]["state"]=="waiting","Auftrag während Unterbrechung")
        require(not manage("remote.board",site="Sued")["cases"],"Standortgrenze")
        with Tunnel(port) as second:
            require(team("team.me",old)["user"]==who,"Verbindung kann nicht fortgesetzt werden")
            new=login()
            require(new!=old,"Alte Sitzung wiederverwendet")
            team("team.me",old,want=401)
            replay=team("remote.report",new,kind="help",request_id="tunnel-report-316")
            require(replay["repeat"] and replay["case"]["id"]==item["id"],"Doppelter Fall")
            accepted=team("remote.ack",new,**attempted)
            require(not accepted["repeat"] and accepted["case"]["owner"]==who,"Übernahme fehlt")
            require(team("remote.ack",new,**attempted)["repeat"],"Doppelte Übernahme")
            team("remote.close",new,id=item["id"],revision=accepted["case"]["revision"],
                 outcome="checked",request_id="tunnel-close-316")
            board=manage("remote.board")
            require(len(board["cases"])==1 and board["cases"][0]["state"]=="closed","Abschluss fehlt")
            team("logout",new)
            team("team.me",new,want=401)
            require(second.transfers>=8,"Keine erneute Verbindung")
            valid=login();revoke()
            team("remote.board",valid,want=401)
            team("login",want=401,**credentials)
        result={"clientProfileFiles":len(PROFILE),"samePort":True,"tlsRequests":first.transfers+second.transfers,
                "disconnected":503,"oldSessionAfterLogin":401,"foreignSite":403,
                "singleCase":True,"browser":False}
        print("Abbruch, Wiederanmeldung, bisherige Sitzung, Dubletten und Abschluss OK",flush=True)
        result["revoked"]=401
        return result


if __name__=="__main__":
    if len(sys.argv)==4 and sys.argv[1]=="--client":
        client_process(int(sys.argv[2]),PACKAGE)
    else:
        with tempfile.TemporaryDirectory() as loc:
            print(json.dumps(run(Path(loc).resolve()),sort_keys=True),flush=True)
