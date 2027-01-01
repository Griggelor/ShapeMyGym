"""Loopback HTTP UI. All requests with side effects carry a per-launch secret."""
import hashlib,io,json,select,threading,secrets,sqlite3,time,re
from pathlib import Path
from contextlib import closing
from http.server import BaseHTTPRequestHandler
from app import ai,finance,access,studio,incidents,facility,verwaltung325
from app import diagnostics as diag
from app.errors import SessionExpired, failure
from app.common import AppError,strict_json,one,rows,audit,ensure,now,SITES
from app.db import ROOT,default_path,setup,connect,pw_hash,checkpw
from app.loopback_http import LocalWindow, response_headers

class LoginWindow:
    """Laufende und abgelehnte Anfragen zählen. Nur den eigenen Platz freigeben."""

    def __init__(self, clock=time.monotonic):
        self.clock=clock
        self.lock=threading.Lock()
        self.entries={}

    def reserve(self,*scopes):
        with self.lock:
            now=self.clock()
            counts=dict.fromkeys(scopes,0)
            for key,(stamp,groups) in list(self.entries.items()):
                if now-stamp>=60:
                    del self.entries[key]
                else:
                    for group in groups:
                        if group in counts:
                            counts[group]+=1
            ensure(counts and max(counts.values())<5 and len(self.entries)<1024,
                   "Bitte eine Minute warten.",code="LOGIN_LIMIT",status=429)
            ticket=object()
            self.entries[ticket]=(now,tuple(counts))
            return ticket

    def success(self,ticket):
        with self.lock:
            self.entries.pop(ticket,None)

    def member(self,site,login):
        # Auch für unbekannte Anmeldenamen gilt das gleiche Zeitfenster.
        identity=hashlib.sha256(login.strip().lower().encode('utf-8','surrogatepass')).digest()
        return self.reserve(('member',site,identity))


def _check_copy(dst):
    ensure(dst.execute("PRAGMA journal_mode=DELETE").fetchone()[0].lower()=="delete",
           "Sicherungsdatei konnte nicht abgeschlossen werden.")
    ensure(dst.execute("PRAGMA integrity_check").fetchone()[0]=="ok","Sicherung konnte nicht geprüft werden.")
    ensure(not dst.execute("PRAGMA foreign_key_check").fetchone(),"Zuordnungen der Sicherung prüfen.")


def backup(path):
    import os
    from app.betriebsschutz331 import private_directory, reserve_database
    folder=path.parent/"Sicherungen"
    private_directory(folder, windows_mode=0o777)
    name=path.stem+'-'+now().replace(':','')+'-'+secrets.token_hex(3)+'.sqlite3'
    target=folder/name
    staged=target.with_suffix('.part')
    ensure(reserve_database(staged), "Arbeitsdatei bereits vorhanden.")
    try:
        with closing(connect(path)) as db,closing(connect(staged)) as dst:
            db.backup(dst)
            _check_copy(dst)
        # Beide Varianten scheitern bei belegtem Ziel, auch bei Konkurrenz.
        try:
            if os.name=="nt":
                staged.rename(target)
            else:
                os.link(staged,target)
        except FileExistsError:
            ensure(False, "Sicherungsdatei bereits vorhanden.")
    finally:
        staged.unlink(missing_ok=True)
    return name

class Service:
    def __init__(self,path,demo=True,simulator=False,*,profile=None):
        ensure(not simulator or demo,"Spielwelt nur mit Testdaten.")
        self._init_service_context(path,simulator)
        setup(self.path,demo,simulator=simulator,profile=profile)

    def _init_service_context(self,path,simulator):
        """Prozesszustand ohne Datenbanköffnung, auch für eine laufende Rückspielprüfung."""
        self.simulator=simulator
        self.backend=None
        self.path=Path(path).resolve()
        self.sessions={}
        self.guard=threading.RLock()
        self.journals=None
        self.failures=[]
        self.member_logins=LoginWindow()

    def request(self,session,op,data,*,member_deadline=None):
        t=diag.current()
        if t:t.step="connect"
        with closing(connect(self.path)) as db:
            if op!="ai.infer":
                # Der Monatsexport schreibt ins Audit. Freigaben prüfen erneut unter Schreibsperre.
                reading=op in ("vertrag.legacyList","vertrag.legacyDetail","leitung.board","finanz.page",
                               "finanz.summary","finanz.chunk","finanz.abort","finanz.compare",
                               "studio.task_page","studio.profileCatalog","studio.profileRead")
                db.execute("BEGIN" if op=="diagnostics" or (reading and not self.simulator) else "BEGIN IMMEDIATE")
            try:
                if t:t.step="authorize"
                app_site=data.get("_site") if member_deadline is not None else None
                ans=self.execute(db,session,op,data)
                if member_deadline is not None:
                    # Interne App-Frist. Kein Feld im HTTP- oder Laborprotokoll.
                    ensure(db.in_transaction and (op.startswith("member.") or op=="access.issue"))
                    self.context(db,session,app_site)
                    if not member_deadline():
                        raise SessionExpired()
                if db.in_transaction:
                    if t:t.step="commit"
                    db.commit()
                    if t and op not in ("info","state","sim.state","diagnostics"):
                        # Eigene Verbindung pro Auftrag. Die Fallübersicht kann auch eskalieren.
                        t.record("database","commit","COMMIT",level="INFO",
                                 read_only_commit=(db.total_changes==0 and t.op==op))
            except BaseException:
                if db.in_transaction:
                    try:
                        db.rollback()
                        diag.event("database","rollback","ROLLBACK",level="INFO")
                    except sqlite3.Error as rollback:
                        if t:t.record("database","rollback","ROLLBACK_FAILED",level="ERROR",exc=rollback)
                raise
            if op=='backup':
                if t:t.step="backup"
                ans={"name":backup(self.path)}
            return ans

    def _register(self,db,d,login):
        mid=studio.create_member(db,d['site'],d)
        db.execute("INSERT INTO users(login,role,site,member_id,password_hash) VALUES(?,'member',?,?,?)",
                   (login,d['site'],mid,pw_hash(d["password"])))
        audit(db,dict(site=d['site'],user=login),"Selbstregistrierung",f"M-{mid}")

    def execute(self,db,token,op,d):
        mode=one(db,"SELECT value FROM meta WHERE key='mode'")["value"]
        fresh=not one(db,'SELECT 1 FROM users')
        if op=='info':
            from .settings322 import RULES
            slot=self.path.stem[-1] if self.simulator and re.fullmatch("spiel-[1-9]",self.path.stem) else None
            return {"simulator":self.simulator,"slot":slot,"mode":mode,"fresh":fresh,
                    "siteLabels":facility.labels(db,SITES),"siteLabelMax":RULES["label"]["maximum"],
                    "demo":rows(db,"SELECT login,role,site FROM users WHERE demo=1 AND enabled=1 ORDER BY rowid")}
        if op=='setup':
            ensure(fresh,"Bereits eingerichtet.")
            if "siteLabels" in d:
                facility.initialize(db,d["siteLabels"])
            db.execute("INSERT INTO users(login,role,site,password_hash) VALUES('admin','admin','*',?)",(pw_hash(d['password']),))
            d['login']='admin'
            op='login'
        if op=='register':
            ensure(not fresh and d.get('site') in SITES,"Zuerst die Leitung einrichten und Standort prüfen.")
            login=d.get("login")
            ensure(isinstance(login,str) and re.fullmatch('[a-zA-Z0-9._-]{3,48}',login.strip()),
                   "Benutzername mit 3 bis 48 Zeichen wählen. Erlaubt sind A bis Z, a bis z, Ziffern, Punkt, Bindestrich und Unterstrich.",
                   code="LOGIN_FORMAT",field="login")
            login=login.strip().lower()
            ensure(d.get("birth"),"Bitte den Geburtstag angeben.",code="BIRTH_REQUIRED",field="birth")
            ensure(d.get("consent")=="yes","Bitte die Testbedingungen bestätigen.",code="CONSENT",field="consent")
            if self.simulator:
                from app.lab_bridge322 import game
                with game(db,dict(site=d['site']),self.backend).clock():
                    self._register(db,d,login)
            else:
                self._register(db,d,login)
            op='login'
        if op=='login':
            self.failures=[x for x in self.failures if time.monotonic()-x<60]
            ensure(len(self.failures)<10,"Zu viele Anmeldeversuche. Bitte eine Minute warten und die Zugangsdaten prüfen.",code="LOGIN_LIMIT",status=429)
            ensure(isinstance(d.get("login"),str) and d["login"].strip(),"Bitte den Benutzernamen eintragen.",code="LOGIN_FORMAT",field="username")
            u=one(db,"SELECT * FROM users WHERE login=? AND enabled=1",(str(d["login"]).strip().lower(),))
            # Das Mitglied teilt seine Grenze mit dem App-Testplatz.
            # Leitung und Team haben eigene Anmeldewege.
            ticket=None
            if u and not u["demo"] and u["role"]=="member" and u["member_id"]:
                ticket=self.member_logins.member(u["site"],d["login"])
            elif not u or d.get("_member_login") is True:
                ticket=self.member_logins.member(None,d["login"])
            if not u or (d.get("_member_login") is True and
                         (u["demo"] or u["role"]!="member" or not u["member_id"])) or not ((mode=="demo" and u["demo"]) or checkpw(d.get("password"),u["password_hash"])):
                self.failures.append(time.monotonic())
                raise AppError("Anmeldung fehlgeschlagen. Bitte Benutzernamen und Kennwort prüfen.",code="INVALID_LOGIN")
            if ticket is not None:
                self.member_logins.success(ticket)
            token=secrets.token_urlsafe(32)
            with self.guard:
                self.sessions={k:v for k,v in self.sessions.items() if v[2]>time.monotonic()}
                self.sessions[token]=(u['login'],u['version'],time.monotonic()+3600*6)
            return {"session":token,"site":SITES[0] if u["site"]=="*" else u["site"],"role":u["role"]}
        if op=="logout":
            with self.guard:
                self.sessions.pop(token,None)
                if self.journals and isinstance(token,str):
                    self.journals.logout(hashlib.sha256(token.encode()).digest())
            return {}
        ctx=self.context(db,token,d.pop("_site",None))
        ctx=self.journal_context(ctx,token,op)
        t=diag.current()
        if t:t.step="execute"
        if op=="diagnostics":
            ensure(ctx["role"]=="admin","Nur die Studioleitung kann die technische Diagnose öffnen.",code="ACCESS_DENIED",status=403)
            return diag.report(self.path,d.get("ref",""),only_issues=d.get("issues") is True,
                               limit=500 if d.get("export") is True else 60)
        if self.simulator and op not in ("sim.case","sim.custom","sim.catalog","sim.custom_catalog"):
            from app.lab_bridge322 import game
            engine=game(db,ctx,self.backend)
            return engine.request(op,d,lambda:self.dispatch(db,ctx,op,d))
        return self.dispatch(db,ctx,op,d)

    def journal_context(self,ctx,token,op):
        if op not in ("finanz.chunk","finanz.abort","finanz.compare","finanz.close"):
            return ctx
        # Nur innerhalb des Managers. Weder Sitzung noch Bindung an den Simulator geben.
        with self.guard:
            if token not in self.sessions:raise SessionExpired()
            if self.journals is None:
                from .finanz319 import JournalTransfers
                self.journals=JournalTransfers()
        return dict(ctx,_journal=hashlib.sha256(token.encode()).digest())

    def context(self,db,token,site):
        with self.guard:
            saved=self.sessions.get(token)
        if not saved or saved[2]<=time.monotonic():raise SessionExpired()
        u=one(db,"SELECT * FROM users WHERE login=? AND version=? AND enabled=1",saved[:2])
        if not u:raise SessionExpired()
        ensure(site in SITES and (u["site"]==site or (u["site"]=="*" and u["role"]=="admin")),"Dieser Standort ist für dein Konto nicht freigegeben. Bitte den Standort wechseln oder die Studioleitung ansprechen.",code="ACCESS_DENIED",status=403)
        return dict(site=site,role=u["role"],user=u["login"],member_id=u["member_id"],demo=bool(u["demo"]))

    def dispatch(self,db,ctx,op,d):
        if op.startswith("leitung."):
            from . import leitung319
            return leitung319.handle(db,ctx,op,d)
        if op.startswith("vertrag.legacy"):
            from . import altfaelle3222
            return altfaelle3222.handle(db,ctx,op,d)
        if op.startswith("vertrag."):
            from . import vertrag319
            return vertrag319.handle(db,ctx,op,d)
        if op=="finanz.page":
            from . import finanzlisten3221
            return dict(finance=finanzlisten3221.view(db,ctx,d))
        if op.startswith("finanz."):
            from . import finanz319
            return finanz319.handle(db,ctx,op,d,transfers=self.journals)
        if op=="member.calendar":
            from . import member_calendar
            return member_calendar.export(db,ctx,d)
        if op in ("member.binding","member.lockTickets","member.receipt"):
            from . import member_session
            return member_session.handle(db,ctx,op,d)
        if op in ("member.workout","member.logWorkout","member.progress"):
            from . import workout
            return workout.handle(db,ctx,op,d)
        if op in ("member.privacy","member.deletion","member.exportData"):
            from . import privacy
            return privacy.handle(db,ctx,op,d)
        if op.startswith("member.") or op=="ops.postReply":
            from . import member
            return member.handle(db,ctx,op,d)
        if op in ("ops.analysis","ops.hours","ops.report","ops.publishReport"):
            from . import analysis
            return analysis.handle(db,ctx,op,d)
        if op.startswith("ops."):
            from . import operations
            return operations.handle(db,ctx,op[4:],d)
        if op=="access.kapriProbe":
            ensure(ctx["role"] in ("admin","tech") and not d,"Nur für Leitung und Technik.",
                   code="ACCESS_DENIED",status=403)
            from .kapri_probe import run_probe
            return run_probe(ctx["site"])
        if op=="state":
            state={**studio.state(db,ctx,task_view=d.get("taskView"),finance_view=d.get("financeView")),"simulator":self.simulator}
            if cases:=incidents.view(db,ctx):state["incidents"]=cases
            return state
        if self.simulator and (op.startswith("sim.") or op in ("access.kapri","access.scan","access.resolve")):
            from app import lab_bridge322
            return lab_bridge322.dispatch(db,ctx,op,d)
        if op=="backup":
            ensure(ctx["role"]=="admin","Nur für die Leitung.")
            audit(db,ctx,'Sicherung','Sicherung angefordert')
            return {}
        prefix,_,action=op.partition('.')
        mo={"incidents":incidents,"access":access,"finance":finance,"ai":ai,"studio":studio}.get(prefix)
        ensure(mo is not None,"Funktion nicht verfügbar. Bitte die Anwendung neu laden und die Version prüfen.",code="OP_UNKNOWN")
        return mo.handle(db,ctx,action,d)

class _LocalInput(io.RawIOBase):
    """Stop idle HTTP reads without changing the timeout for a normal request."""
    def __init__(self, connection, stop):
        super().__init__()
        self.connection = connection
        self.stop = stop

    def readable(self):
        return True

    def readinto(self, buffer):
        if not len(buffer):
            return 0
        deadline = time.monotonic() + self.connection.gettimeout()
        while not self.stop.is_set():
            left = deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError("timed out")
            ready, _, _ = select.select([self.connection], [], [], min(.1, left))
            if ready:
                return self.connection.recv_into(buffer)
        return 0


class Handler(BaseHTTPRequestHandler):
    timeout=20

    def setup(self):
        super().setup()
        if isinstance(self.server, LocalServer):
            # Only the plain one-request loopback server uses this reader.
            self.rfile.close()
            self.rfile = io.BufferedReader(_LocalInput(self.connection, self.server.stop_reading))

    def version_string(self):return "ShapeMyGym"
    def log_message(self,*args):pass
    def send_error(self, code, message=None, explain=None):
        # BaseHTTPRequestHandler otherwise echoes fragments of malformed requests.
        self.output(code,{"error":"Anfrage nicht lesbar. Bitte die Startadresse und das Übertragungsformat prüfen."})
    def output(self,status,data,mime="application/json"):
        if mime=="application/json":data=json.dumps(data,ensure_ascii=False,allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type",mime+"; charset=utf-8")
        # Auf dem separaten App-Port ist die Mitgliederseite die Startseite.
        page=self.path if mime=="text/html" else None
        assets=getattr(self.server,"assets",{})
        reception=page=="/static/index.html" or (page=="/" and "reception.js" in assets)
        photos=page in ("/mitglied","/static/member.html","/studio") or (page=="/" and "member.js" in assets)
        response_headers(self,html=page is not None,camera=reception or photos,clipboard=reception,
                         fullscreen=page in ("/spiel","/static/sim/index.html"))
        if diag.current():
            self.send_header("X-Support-ID",diag.current().ref)
        if getattr(self,"api_version",None):
            self.send_header("X-ShapeMyGym-API",self.api_version)
            self.send_header(verwaltung325.SUPPORTED,", ".join(verwaltung325.VERSIONS.values()))
        self.send_header("Content-Length",str(len(data)))
        self.end_headers();self.wfile.write(data)
    def do_GET(self):
        if self.headers.get_all("Host")!=[self.server.addr]:return self.output(403,{})
        file=self.path.removeprefix("/static/") if self.path.startswith("/static/") else 'index.html' if self.path=='/' else ''
        if self.path=="/mitglied":file="member.html"
        if self.path=="/spiel" and self.server.service.simulator:file="sim/index.html"
        if not file or file not in self.server.assets:return self.output(404,{})
        return self.output(200,*self.server.assets[file])
    def _api(self,t):
        ensure(not any(h in self.headers for h in ("Content-Range","Content-Encoding","Upgrade",
                                                   "Proxy-Authorization","Expect","X-Device"))
               and len(self.headers.get_all("Content-Type",[]))<=1,
               "Ein vollständiger JSON-Auftrag ist erforderlich.",code="FORMAT")
        if self.path=="/twin/v1/events":
            ensure(self.server.service.simulator and self.headers.get_all("Host")==[self.server.addr]
                   and not self.headers.get_all("Origin") and len(self.headers.get_all("Authorization",[]))==1,
                   "Nur über den lokalen Laboreingang.",status=403)
            auth=self.headers.get("Authorization","")
            ensure(auth.startswith("Bearer "),"Zugangsschlüssel fehlt.",status=403)
            length=self.headers.get("Content-Length","")
            ensure(self.headers.get_content_type()=="application/json","JSON senden.",status=415)
            ensure(not self.headers.get_all("Transfer-Encoding") and len(self.headers.get_all("Content-Length",[]))==1
                   and re.fullmatch("[0-9]{1,5}",length) and 0<int(length)<=65536,"Größe prüfen.",status=413)
            from .lab_bridge322 import feed
            raw=self.rfile.read(int(length))
            ensure(len(raw)==int(length),"Auftrag unvollständig.",code="BAD_SIZE")
            return feed(self.server.service,auth[7:],strict_json(raw))
        adapter=re.fullmatch(r"/labor/([a-z0-9-]{3,30})",self.path)
        ensure((verwaltung325.is_route(self.path) or adapter) and self.headers.get_all("Host")==[self.server.addr] and
               self.headers.get_all("Origin")==["http://"+self.server.addr] and
               self.headers.get_all("X-Start")==[self.server.secret] and
               len(self.headers.get_all("X-Session",[]))<=1 and "Authorization" not in self.headers,
               "Die Startadresse ist nicht mehr gültig. Bitte die vollständige Adresse aus dem aktuellen Startfenster öffnen.",
               code="START_KEY",status=403)
        ensure(self.headers.get_content_type()=="application/json","Als JSON mit dem Inhaltstyp application/json und UTF-8 senden.",
               code="MEDIA_TYPE",status=415)
        length=self.headers.get("Content-Length","")
        ensure("Transfer-Encoding" not in self.headers and len(self.headers.get_all("Content-Length",[]))==1 and
               re.fullmatch("[0-9]{1,7}", length) and 0<int(length)<=1500000,
               "Eine vollständige Anfrage mit höchstens 1,5 MB senden. Große Dateien bitte aufteilen.",code="BAD_SIZE",status=413)
        t.step="decode"
        raw=self.rfile.read(int(length))
        ensure(len(raw)==int(length),"Auftrag unvollständig.",code="BAD_SIZE")
        if not adapter:self.api_version=verwaltung325.version(self.path)
        data=strict_json(raw)
        ensure(type(data) is dict and type(data.get("op")) is str and data["op"],
               "JSON-Objekt mit dem Textfeld „op“ für die gewünschte Funktion senden.", code="JSON_OBJECT")
        ensure("_adapter" not in data and "_member_login" not in data)
        op=data.pop("op")
        if adapter:
            ensure(self.server.service.simulator and op in ("sim.action","sim.state"),"Nur Laboraktionen.")
            data["_adapter"]=adapter.group(1)
        t.op=diag.choice(op,diag.OPS,"unknown")
        if op=="link.status":
            ensure(not adapter and not data,"Verbindungsstatus ohne Zusatzfelder abfragen.")
            status=getattr(self.server.service,"link_status",None)
            return status() if status else dict(mode="classic",online=True)
        if op=="client.report":
            code=diag.choice(data.get("code"),diag.CLIENT_CODES)
            ensure(code,"Unbekannte Browsermeldung.",code="FORMAT")
            script=diag.choice(data.get("script"),diag.SCRIPTS) if code=="UI_SCRIPT" else None
            line=data.get("line") if script else None
            t.record("browser","execute" if code.startswith("UI_") else "validate",code,
                     field=data.get("field"),level="ERROR" if code.startswith("UI_") else "WARN",
                     script=script,line=line if type(line) is int and 0<line<10000 else None)
            return {"ref":t.ref,"logged":t.available}
        if op not in ("info","state","sim.state","diagnostics"):
            t.record("api","start","BEGIN",level="INFO")
        session=self.headers.get("X-Session","")
        if op in ("devices.list","devices.open","devices.pair","devices.revoke","devices.account","devices.block") and self.server.pairing:
            res=self.server.pairing.control(session,op,data)
        else:
            res=self.server.service.request(session,op,data)
            if op=="logout" and self.server.pairing:self.server.pairing.forget(session)
        t.step="reply"
        component=t.op.partition(".")[0] if "." in t.op else "api"
        if op=="ai.infer" and isinstance(res,dict) and res.get("error"):
            res.update(ref=t.ref,logged=t.available)
        elif op in ("access.kapri","access.scan") and (res["decision"]!="granted" or res["pending"]):
            res.update(ref=t.ref,logged=t.available)
        elif op in ("finance.finish","finance.pay","finance.start","finance.refresh","finance.probe") and res.get("status") in ("unknown","failed"):
            t.record("finance","finish","PAYMENT_UNKNOWN" if res["status"]=="unknown" else "PAYMENT_FAILED",status=200)
            res.update(ref=t.ref,logged=t.available)
        if t.elapsed()>1500:
            t.record(component,"finish","SLOW",status=200)
        handled = isinstance(res, dict) and res.get("ref")==t.ref
        t.record(component,"finish","HANDLED" if handled else "OK",level="INFO",status=200)
        if handled:
            res["logged"]=t.available
        return res

    def do_POST(self):
        with diag.trace(self.server.service.path,"unknown") as t:
            try:
                res=self._api(t)
                status=200
            except Exception as exc:
                status,res=failure(t,exc)
            try:
                self.output(status,res)
            except OSError as exc:
                t.record("api","reply","REPLY_LOST",level="ERROR",exc=exc)
            except (TypeError,ValueError,OverflowError) as exc:
                t.record("api","reply","UNEXPECTED",level="ERROR",exc=exc,status=500)
                self.output(500,dict(error="Die Rückmeldung konnte nicht angezeigt werden. Zuerst den letzten Stand prüfen.",
                                     code="UNEXPECTED",ref=t.ref,logged=t.available))


class LocalServer(LocalWindow):
    driver=None
    daemon_threads=False
    block_on_close=True

    def __init__(self,*args,**kwargs):
        self.stop_reading = threading.Event()
        self._active = 0
        self._drain = threading.Condition()
        super().__init__(*args,**kwargs)

    def _serve_request(self,request,address):
        with self._drain:
            self._active += 1
        try:
            super()._serve_request(request,address)
        finally:
            with self._drain:
                self._active -= 1
                self._drain.notify_all()

    def server_close(self):
        # Finish accepted work before closing pairing, simulator and backend.
        with self._drain:
            self._drain.wait_for(lambda: not self._active,timeout=.25)
            self.stop_reading.set()
        try:
            super().server_close()
        finally:
            if getattr(self,"pairing",None):self.pairing.close()
            if self.driver:
                self.driver.close()
                self.driver=None
            if getattr(self,"service",None) and self.service.backend:
                self.service.backend.close()

    def handle_error(self,request,client_address):
        # No client addresses or arbitrary exception messages on stderr.
        import sys
        with diag.trace(self.service.path,"unknown") as t:
            t.record("api","receive","UNEXPECTED",level="ERROR",exc=sys.exception())


def build(path=None,demo=True,port=0,simulator=False,*,isolated_test=False,frontend=None):
    from .webassets3223 import manager_assets
    ensure(not simulator or frontend is None,"Separates Frontend nur für die lokale Verwaltung auswählen.")
    # Die Wahl des Pakets muss vor einer Datenbankanlage oder Migration feststehen.
    assets=None if simulator else manager_assets(ROOT,frontend)
    if simulator and not isolated_test:
        from app.lab_bridge322 import gateway
        ensure(path and demo,"Getrennter Spielstand erforderlich.")
        service=gateway(path)
    else:
        service=Service(path or default_path(),demo,simulator)
    return mount(service,port,simulator,isolated_test=isolated_test,assets=assets)


def mount(service,port,simulator=False,*,isolated_test=False,split=False,handler=Handler,assets=None):
    """Einen Webserver an einen isolierten Dienst binden."""
    try:
        from .webassets3223 import load
        if assets is None:
            assets=load(ROOT/"web",simulator,split)
        srv=LocalServer(("127.0.0.1",port),handler)
    except BaseException:
        if service.backend:service.backend.close()
        raise
    srv.secret=secrets.token_urlsafe(27)
    srv.addr=f"127.0.0.1:{srv.server_port}"
    srv.url="http://"+srv.addr+"/#"+srv.secret
    srv.service=service
    from .mobile import Pairing
    srv.pairing=None if simulator else Pairing(srv)
    srv.assets=assets
    if simulator:
        srv.url="http://"+srv.addr+"/spiel#"+srv.secret
        from app import lab_bridge322
        try:
            srv.driver=lab_bridge322.start(srv,split,isolated_test)
        except BaseException:
            srv.server_close()
            raise
    return srv
