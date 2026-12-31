"""Lokale App-Probe. Verknüpfungen leben ausschließlich im Prozess des Managers."""
from hashlib import sha256
import os
import re
import secrets
from .loopback_http import LocalWindow
import threading
import time

from .common import ensure, strict_json
from .errors import SessionExpired
from .server import Handler, LoginWindow, Service
from .webassets3223 import MEMBER as FILES, member_files

# Fest verdrahtete Fachwege. Der Client liefert weder einen Dienstnamen noch eine Rolle.
ROUTES = {"/v1/"+k:"member."+k for k in (
    "privacy","exportData","deletion","home","progress","receipt","calendar","booking","message","inbox","followup","read","workout","logWorkout")}
ROUTES.update({"/v1/signin":"devices.signin","/v1/ticket":"access.issue","/v1/link":"devices.activate","/v1/logout":"devices.logout"})
LINK_TTL, DEVICE_TTL, IDLE_TTL = 180, 3600, 900
APP_WORKERS = 12


def touch(row, now):
    """Nur eine bestätigte Fachanfrage verlängert die Inaktivitätsfrist."""
    row["idle"]=min(row["until"],now+IDLE_TTL)


def deadline(row):
    return min(row["until"],row.get("idle",row["until"]))


def _digest(text):
    return sha256(text.encode("ascii")).digest()


def _tls():
    """Nur vom Betreiber gesetzte Dateinamen zulassen. Ohne TLS-Konfiguration bleibt die lokale Vorschau."""
    from pathlib import Path
    from .common import AppError
    names=("SHAPEMYGYM_APP_CERT","SHAPEMYGYM_APP_KEY")
    if all(name not in os.environ for name in names):return None
    message="App-Zertifikat und Schlüssel prüfen. Der HTTPS-Testzugang wurde nicht gestartet."
    paths=[os.environ.get(name,"") for name in names]
    try:
        ensure(all(Path(p).is_absolute() and not p.startswith(("//",chr(92)*2)) and
                   not Path(p).is_symlink() and Path(p).is_file() and
                   0<Path(p).stat().st_size<=65536 for p in paths),message)
        key=Path(paths[1]).stat()
        ensure(key.st_nlink==1 and (os.name!="posix" or
               (key.st_uid==os.geteuid() and not key.st_mode&0o077)),message)
        import ssl
        context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version=ssl.TLSVersion.TLSv1_3
        context.num_tickets=0
        context.load_cert_chain(*paths,password=lambda:b"")
        return context
    except (OSError,ValueError,ImportError):
        raise AppError(message) from None


class PublicWindow(LocalWindow):
    """Nur IPv4-Loopback, Netzwerknamen und Zugriffsprotokolle entfallen."""
    workers=APP_WORKERS

    def _serve_request(self,request,address):
        try:
            request.settimeout(8)
            if self.tls:
                with self.tls.wrap_socket(request,server_side=True) as channel:
                    super()._serve_request(channel,address)
            else:
                super()._serve_request(request,address)
        except OSError:
            pass
        finally:
            request.close()

    def handle_error(self,request,client_address):
        pass  # HTTP-Fehler werden bereits in Handler.do_POST ohne Inhalte vermerkt.


class AppHandler(Handler):
    timeout=8

    def do_GET(self):
        if self.headers.get_all("Host")!=[self.server.addr]:
            return self.output(403,{})
        key="member.html" if self.path=="/" else self.path.removeprefix("/static/") if self.path.startswith("/static/") else ""
        if key not in FILES or key not in self.server.assets:
            return self.output(404,{})
        page,mime=self.server.assets[key]
        if key=="member.html":
            page=page.replace(b"<body>",b'<body data-mobile="1">')
        return self.output(200,page,mime)

    def _api(self,t):
        addr=self.server.addr
        ensure(self.headers.get_all("Host")==[addr] and self.headers.get_all("Origin")==[self.server.origin]
               and not any(k in self.headers for k in ("X-Start","X-Session","Cookie","Authorization")),
               "Nur im lokalen App-Fenster öffnen.",code="ACCESS_DENIED",status=403)
        op=ROUTES.get(self.path)
        ensure(op,"Unbekannter App-Aufruf.",code="OP_UNKNOWN",status=404)
        t.op=op
        if op=="devices.signin":
            ensure(self.server.tls is not None,"Kennwort-Anmeldung erfordert den HTTPS-Testport.",
                   code="ACCESS_DENIED",status=403)
        key,data=app_body(self,op,t)
        result=self.server.pairing.call(key,op,data)
        t.record("api","finish","OK",level="INFO",status=200)
        return result


def app_body(self,op,t=None):
    """App-JSON beider Zugänge ohne fremde Rollen, Standorte oder Sitzungen prüfen."""
    ensure(len(self.headers.get_all("Content-Type",[]))==1 and self.headers.get_content_type()=="application/json",
           "JSON erforderlich.",code="MEDIA_TYPE",status=415)
    ensure(not any(h in self.headers for h in ("Content-Encoding","Content-Range","Proxy-Authorization",
                                               "Upgrade","Expect")),
           "Ein vollständiger JSON-Auftrag ist erforderlich.",code="FORMAT")
    size=self.headers.get("Content-Length","")
    limit=344064 if op=="member.message" else 32768
    ensure("Transfer-Encoding" not in self.headers and self.headers.get_all("Content-Length")==[size]
           and re.fullmatch("[0-9]{1,6}",size) and 0<int(size)<=limit,
           "Anfragegröße prüfen.",code="BAD_SIZE",status=413)
    if t:t.step="decode"
    raw=self.rfile.read(int(size))
    ensure(len(raw)==int(size),"Auftrag unvollständig.",code="BAD_SIZE",status=400)
    data=strict_json(raw)
    ensure(type(data) is dict and not any(k.startswith("_") or k in
           ("site","member_id","session","role","user","op") for k in data),"App-Felder prüfen.",code="FORMAT")
    keys=self.headers.get_all("X-Device",[])
    ensure(len(keys)<=1,"Bitte erneut koppeln.",code="SESSION",status=401)
    if t:t.step="authorize"
    return keys[0] if keys else "",data


class Pairing:
    """Gekoppelte Geräte nutzen den Portal-Login. HTTPS-Direktzugänge erhalten eine eigene Sitzung."""
    def __init__(self,parent,clock=time.monotonic):
        self.parent=parent
        self.clock=clock
        self.http=None
        self.lock=threading.RLock()
        self.pending={}
        self.devices={}
        self.failures=[]
        self.issued=LoginWindow(lambda:self.clock())
        self.verifying={}
        self.closed=False

    def _start(self):
        ensure(not self.closed)
        if self.http:return
        context=_tls()
        assets=member_files(self.parent.assets)
        listener=PublicWindow(("127.0.0.1",0),AppHandler)
        listener.addr=f"127.0.0.1:{listener.server_port}"
        listener.tls=context
        listener.origin=("https://" if context else "http://")+listener.addr
        listener.assets=assets
        listener.pairing=self
        listener.service=self.parent.service
        worker=threading.Thread(target=listener.serve_forever,args=(.1,),daemon=True)
        try:
            worker.start()
        except BaseException:
            listener.server_close()
            raise
        self.http=listener

    def close(self):
        with self.lock:
            self.closed=True
            srv,self.http=self.http,None
            for key in list(self.devices):self._drop(self.devices,key)
            self.pending.clear()
            self.verifying.clear()
        if srv:
            srv.shutdown()
            srv.server_close()

    def _retire(self,session):
        try:
            self.parent.service.request(session,"logout",{})
        except Exception:
            # Auch bei getrennter Managerverbindung ist der Geräteschlüssel bereits entfernt.
            # Die nur serverseitig bekannte Sitzung läuft dann im Manager von selbst ab.
            pass

    def _drop(self,table,key):
        row=table.pop(key)
        if row.get("independent"):self._retire(row["parent"])

    def _prune(self,now):
        for table in (self.pending,self.devices):
            for key in [k for k,row in table.items() if deadline(row)<=now]:
                self._drop(table,key)
        self.failures=[x for x in self.failures if now-x<60]

    def forget(self,session,ref="all"):
        with self.lock:
            for table in (self.pending,self.devices):
                keys=[k for k,r in table.items() if r["parent"]==session and ref in ("all",r["id"])]
                for key in keys:self._drop(table,key)

    def _validate(self,session,site):
        return self.parent.service.request(session,"member.binding",dict(version=1,_site=site))["binding"]

    def control(self,session,op,data):
        d=data.copy()
        site=d.pop("_site",None)
        with self.lock:
            account=self._validate(session,site)
            now=self.clock()
            self._prune(now)
            result={}
            expanded=op in ("devices.account","devices.block")
            if op=="devices.block":
                ref=d.get("id")
                ensure(type(ref) is str and (ref=="all" or re.fullmatch("[a-f0-9]{20}",ref)),
                       "Verbindung wählen.")
                if ref=="all":
                    ensure(set(d)=={"id","request_id","confirmed"} and d["confirmed"] is True,
                           "Bitte die Kontosperre der App-Verbindungen bestätigen.")
                    result=self.parent.service.request(session,"member.lockTickets",dict(
                        version=1,_site=site,request_id=d["request_id"],confirmed=True))
                else:
                    ensure(set(d)=={"id"},"Verbindung wählen.")
                if not result.get("duplicate"):
                    if ref=="all":
                        # Vor der Verlustmeldung begonnene Direktanmeldungen
                        # am Testplatz dürfen keine Freigabe mehr erhalten.
                        self.verifying={k:v for k,v in self.verifying.items() if v!=account}
                    for table in (self.pending,self.devices):
                        for key in [k for k,r in table.items() if r["account"]==account and
                                    ref in ("all",r["id"])]:
                            self._drop(table,key)
            elif op=="devices.open":
                ensure(not d,"Aufruf prüfen.")
                self._start()
            elif op=="devices.pair":
                name=d.get("label")
                ensure(set(d)=={"label"} and type(name) is str and
                       re.fullmatch(r"[a-zA-Z0-9öäüÖÄÜß ()_.-]{1,36}",name.strip()),
                       "Testgerät benennen. Bitte 1 bis 36 Zeichen verwenden.")
                ensure(sum(r["account"]==account for r in self.devices.values())+
                       sum(r["account"]==account and r["parent"]!=session for r in self.pending.values())<5 and
                       len(self.devices)+len(self.pending)<100,"Bitte zuerst eine Verbindung beenden.")
                self._start()
                # Ein erneutes Anfordern ersetzt den vorigen, noch ungenutzten Code.
                self.pending={k:v for k,v in self.pending.items() if v["parent"]!=session}
                while True:
                    code=f"{secrets.randbelow(10**10):010d}"
                    if _digest(code) not in self.pending:break
                self.pending[_digest(code)]=dict(id=secrets.token_hex(10),parent=session,site=site,
                                                label=name.strip(),account=account,until=now+LINK_TTL)
                result.update(code=code,ttl=LINK_TTL)
            elif op=="devices.revoke":
                ref=d.get("id")
                ensure(set(d)=={"id"} and type(ref) is str and (ref=="all" or re.fullmatch("[a-f0-9]{20}",ref)),
                       "Verbindung wählen.")
                self.forget(session,ref)
            else:
                ensure(op in ("devices.list","devices.account") and not d,"Aufruf prüfen.")
            result["items"]=[dict(id=r["id"],label=r["label"],pending=table is self.pending,
                                  ttl=max(1,int(deadline(r)-now)))
                             for table in (self.pending,self.devices) for r in table.values()
                             if (r["account"]==account if expanded else r["parent"]==session)]
            if expanded:
                own={r["id"] for table in (self.pending,self.devices) for r in table.values()
                     if r["parent"]==session}
                for item in result["items"]:item["current"]=item["id"] in own
            if self.http:result["url"]=self.http.origin+"/"
            return result

    def _activate(self,key,d,now):
        ensure(len(self.failures)<5,"Bitte eine Minute warten und den aktuellen Code prüfen.",
               code="LOGIN_LIMIT",status=429)
        code=d.get("code")
        valid=not key and set(d)=={"code"} and type(code) is str and re.fullmatch("[0-9]{10}",code)
        row=self.pending.get(_digest(code)) if valid else None
        if not row:
            self.failures.append(now)
            ensure(False,"Code ungültig oder abgelaufen. Im Portal einen neuen Code anfordern.",code="INVALID_LOGIN")
        if self._validate(row["parent"],row["site"])!=row["account"]:raise SessionExpired()
        now=self.clock()
        if deadline(row)<=now:raise SessionExpired()
        self.issued.reserve(row["account"])
        self.pending.pop(_digest(code))
        key=secrets.token_urlsafe(32)
        row["until"]=now+DEVICE_TTL
        touch(row,now)
        self.devices[_digest(key)]=row
        return dict(device=key,ttl=DEVICE_TTL)

    def _signin(self,key,d,now):
        ensure(self.http and self.http.tls is not None,"HTTPS erforderlich.",code="ACCESS_DENIED",status=403)
        ensure(not key and set(d)=={"login","password","label"}
               and all(type(v) is str for v in d.values())
               and re.fullmatch(r"[a-zA-Z0-9._-]{3,48}",d["login"])
               and 1<=len(d["password"])<=256 and
               re.fullmatch(r"[a-zA-Z0-9öäüÖÄÜß ()_.-]{1,36}",d["label"].strip()),
               "Anmeldenamen, Kennwort und Gerätenamen prüfen.")
        ensure(len(self.devices)+len(self.pending)<100,"Bitte zuerst eine Verbindung beenden.")
        # Keine Kennwörter, Kontonamen oder Gerätekennungen protokollieren.
        login=self.parent.service.request("","login",dict(
            login=d["login"],password=d["password"],_member_login=True))
        session=login["session"]
        try:
            ensure(login["role"]=="member","Anmeldung fehlgeschlagen.",code="INVALID_LOGIN")
            account=self._validate(session,login["site"])
            ensure(sum(r["account"]==account for table in (self.pending,self.devices)
                       for r in table.values())<5,"Bitte zuerst eine Verbindung beenden.")
            self.issued.reserve(account)
            now=self.clock()
            token=secrets.token_urlsafe(32)
            self.devices[_digest(token)]=dict(id=secrets.token_hex(10),parent=session,site=login["site"],
                label="App · "+d["label"].strip(),account=account,until=now+DEVICE_TTL,independent=True)
            touch(self.devices[_digest(token)],now)
            return dict(device=token,ttl=DEVICE_TTL)
        except BaseException:
            self._retire(session)
            raise

    def call(self,key,op,d):
        with self.lock:
            if self.closed:raise SessionExpired()
            now=self.clock()
            self._prune(now)
            if op=="devices.signin":
                return self._signin(key,d,now)
            if op=="devices.activate":
                return self._activate(key,d,now)
            if not re.fullmatch("[0-9A-Za-z_-]{43}",key):raise SessionExpired()
            ref=_digest(key)
            row=self.devices.get(ref)
            if not row or row.get("remote"):raise SessionExpired()
            if op=="devices.logout":
                ensure(not d,"Abmeldung ohne Zusatzfelder senden.")
                self._drop(self.devices,ref)
                return {}
            ensure(op in ROUTES.values(),"Nur Mitgliedervorgänge verfügbar.",code="ACCESS_DENIED",status=403)
            if op=="access.issue":
                ensure(set(d)=={"contract_id"} and type(d["contract_id"]) is int,"Vertrag prüfen.")
            try:
                service=self.parent.service
                # Die lokale Verwaltung besitzt die Transaktion. Im abgetrennten
                # Spielmanager gilt unverändert die vor dem Aufruf geprüfte Frist.
                options={}
                if isinstance(service,Service):
                    options["member_deadline"]=lambda:self.clock()<deadline(row)
                result=service.request(row["parent"],op,dict(d,_site=row["site"]),**options)
            except Exception as exc:
                if isinstance(exc,SessionExpired) or getattr(exc,"status",0)==401:self._drop(self.devices,ref)
                raise
            touch(row,self.clock())
            if op=="access.issue":
                return dict(ttl=result["ttl"],qr=result["qr"])
            return result
