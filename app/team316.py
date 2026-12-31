"""Eng begrenzter TLS-Zugang zum Ferndienst. Keine Manager-Sitzung am Teamgerät."""
from collections import defaultdict, deque
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import socket
import socketserver
import ssl
import stat
import threading
import time

from .common import AppError, SITES, audit, ensure, one, rows, strict_json
from .loopback_http import response_headers
from .db import checkpw
from . import remote315,netz318,verwaltung325

HOST=netz318.LOCAL
BIND='team.1.cert.'
LIFETIME=15*60
SIZE=8192
ROUTES={'remote.board','remote.report','remote.ack','remote.handover','remote.close'}
OPS=ROUTES|{'login','logout','team.me'}
ERROR='Teamzugang prüfen. Gerät, Konto oder Freigabe ist ungültig.'


def allowed(ok):
    ensure(ok,'Dieser Auftrag ist für den Teamzugang gesperrt.',status=403,code='ACCESS_DENIED')


def valid(ok):
    ensure(ok,ERROR,status=401,code='SESSION')


def fingerprint(path):
    der=ssl.PEM_cert_to_DER_cert(Path(path).read_text('ascii'))
    return hashlib.sha256(der).hexdigest()


def context(folder,server):
    folder=Path(folder).absolute()
    ensure(folder.is_dir() and not folder.is_symlink() and not getattr(folder,'is_junction',lambda:False)(),'Zertifikatsordner prüfen.')
    for name in ('ca.crt','station.crt','station.key'):
        f=folder/name
        ensure(not f.is_symlink() and f.is_file() and 0<f.stat().st_size<=65536,'Zertifikatsdateien prüfen.')
    private=folder/'station.key'
    if os.name!='nt':
        s=private.stat()
        ensure(s.st_uid==os.geteuid() and s.st_nlink==1 and not s.st_mode&0o077,'Private Schlüsseldatei schützen.')
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER if server else ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version=ssl.TLSVersion.TLSv1_3
    ctx.verify_mode=ssl.CERT_REQUIRED
    authority=(folder/'ca.crt').read_text('ascii')
    ensure(authority.count('-----BEGIN CERTIFICATE-----')==1,'Genau eine Profil-CA angeben.')
    ctx.shapemygym_root=ssl.PEM_cert_to_DER_cert(authority)
    ctx.load_verify_locations(cadata=authority)
    if not server:
        pin=folder/'server.sha256'
        try:meta=pin.lstat()
        except FileNotFoundError:pass  # Ursprüngliche lokale Übungsprofile ohne Import.
        else:
            message='Gespeicherte Serverkennung prüfen. Geräteprofil erneut importieren.'
            ensure(stat.S_ISREG(meta.st_mode) and not pin.is_symlink() and
                   meta.st_nlink==1 and meta.st_size==64,message)
            raw=pin.read_bytes()
            ensure(re.fullmatch(b'[0-9a-f]{64}',raw),message)
            ctx.shapemygym_pin=raw.decode('ascii')
    ctx.load_cert_chain(str(folder/'station.crt'),str(private),password=lambda:b'')
    if server:ctx.num_tickets=0
    return ctx


def eligible(user,site):
    return (user and user['role'] in remote315.ROLES and user['enabled']==1 and user['demo']==0
            and (user['site']==site or user['role']=='admin' and user['site']=='*'))


def user_record(db,user):
    return one(db,'SELECT login,role,enabled,demo,version,site,password_hash FROM users WHERE login=?',(user,))


def binding(db,fp):
    row=one(db,'SELECT value FROM meta WHERE key=?',(BIND+fp,))
    return strict_json(row['value']) if row else None


def active(row,u):
    return bool(row and row['until']>time.time() and eligible(u,row['site']) and
                row['version']==u['version'] and row['role']==u['role'])


def devices(db,site,authority):
    out=[]
    for item in rows(db,"SELECT key,value FROM meta WHERE key GLOB 'team.1.cert.*' ORDER BY key"):
        row=strict_json(item['value'])
        if row['site']==site:
            out.append(dict(device=item['key'][len(BIND):],user=row['user'],role=row['role'],app=row.get('app') is True,
                            until=row['until'],id=row['id'],active=bool(authority and row.get('authority')==authority and active(row,user_record(db,row['user'])))))
    return out


def manage(db,ctx,op,d,team):
    allowed(ctx['role']=='admin' and ctx['site'] in SITES and not ctx['demo'])
    site=ctx['site']
    if op=='team.list':
        ensure(not d)
        return dict(site=site,enabled=team.enabled,devices=devices(db,site,team.authority),
                    users=remote315._team(db,site),catalog=team.catalog)
    grant=op=='team.grant'
    allowed(grant or op=='team.revoke')
    if grant:
        ensure(set(d) in ({'user','hours','device','request_id'},{'user','hours','device','request_id','app'})
               and type(d.get('app',False)) is bool)
    else:ensure(set(d)=={'id','device','request_id'})
    fp=d['device']
    ensure(type(fp) is str and re.fullmatch('[0-9a-f]{64}',fp),'Prüfsumme des Gerätezertifikats prüfen.')
    rid=d['request_id']
    ensure(type(rid) is str and re.fullmatch('[a-zA-Z0-9_-]{12,72}',rid),'Vorgangsnummer prüfen.')
    key='team.1.request.'+rid
    digest=hashlib.sha256(json.dumps([site,ctx['user'],op,d],sort_keys=True).encode()).hexdigest()
    prior=one(db,'SELECT value FROM meta WHERE key=?',(key,))
    if prior:
        ensure(prior['value']==digest,'Doppelte Vorgangsnummer mit anderen Daten.',status=409)
        return dict(repeat=True,site=site)
    old=binding(db,fp)
    if grant:
        ensure(team.enabled,'Zuerst den TLS-Zugang am Server starten.')
        ensure(type(d['user']) is str and type(d['hours']) is int and 1<=d['hours']<=24,
               'Teamkonto und Freigabezeit von 1 bis 24 Stunden prüfen.')
        u=user_record(db,d['user'])
        allowed(eligible(u,site))
        ensure(not old,'Gerät ist bereits zugeordnet. Vor einem Wechsel zuerst sperren.',status=409)
        ensure(len(devices(db,site,team.authority))<64,'Zuerst nicht mehr benötigte Geräte sperren.')
        record=dict(id=secrets.token_hex(12),site=site,user=d['user'],version=u['version'],
                    role=u['role'],authority=team.authority,app=d.get('app',False),until=int(time.time())+3600*d['hours'])
        db.execute('INSERT INTO meta VALUES(?,?)',(BIND+fp,json.dumps(record)))
    else:
        allowed(old and old['site']==site)
        ensure(old['id']==d['id'],'Freigabe inzwischen geändert. Liste aktualisieren.',status=409)
        db.execute('DELETE FROM meta WHERE key=?',(BIND+fp,))
    db.execute('INSERT INTO meta VALUES(?,?)',(key,digest))
    audit(db,ctx,'Teamgerät freigegeben' if grant else 'Teamgerät gesperrt',fp[:12])
    return dict(repeat=False,site=site)


class Team:
    def __init__(self,service,folder,port=0,*,bind=HOST,peers=()):
        self.bind,self.peers=netz318.validate(bind,peers)
        self.service=service
        self.enabled=folder is not None
        self.port=port
        self.catalog=[]
        self.authority=None
        self.guard=threading.Lock()
        self.sessions={}
        self.attempts=defaultdict(deque)
        if self.enabled:
            self.profile_root=Path(folder).absolute().parent.parent
            self.tls=context(folder,True)
            self.authority=fingerprint(Path(folder)/'ca.crt')
            path=Path(folder)/'geraete.json'
            if path.exists():
                ensure(not path.is_symlink() and path.stat().st_size<=65536)
                self.catalog=strict_json(path.read_bytes())
                ensure(type(self.catalog) is list and len(self.catalog)<=64 and all(
                    set(v)=={'label','device'} and re.fullmatch('[0-9a-f]{64}',v['device']) and
                    re.fullmatch('[a-zA-Z0-9_-]{1,32}',v['label']) for v in self.catalog))

    def __enter__(self):
        if self.enabled:
            self.http=SecureServer((self.bind,self.port),Transport,peers=self.peers)
            self.port=self.http.server_port
            self.http.team=self
            self.thread=threading.Thread(target=self.http.serve_forever,args=(.15,),daemon=True)
            self.thread.start()
        return self

    def __exit__(self,*args):
        if self.enabled:
            self.http.shutdown()
            self.thread.join()
            self.http.server_close()
        with self.guard:self.sessions.clear()

    def summary(self,db,site):
        return dict(enabled=self.enabled,port=self.port if self.enabled else None,
                    count=sum(1 for v in devices(db,site,self.authority) if v['active']))

    def _identity(self,db,fp):
        b=binding(db,fp)
        valid(b and b.get('authority')==self.authority)
        u=user_record(db,b['user'])
        valid(active(b,u))
        return b,u

    def login(self,fp,d):
        valid(set(d)=={'login','password'} and type(d['password']) is str)
        with self.service.engine.transaction() as db:
            b,u=self._identity(db,fp)
        with self.guard:
            t=time.monotonic()
            recent=self.attempts[fp]
            while recent and recent[0]<=t-60:recent.popleft()
            ensure(len(recent)<5,'Bitte eine Minute warten.',status=429)
            recent.append(t)
        # Rechenintensive Kennwortprüfung ohne Schreibsperre. Freigabe anschließend erneut prüfen.
        valid(checkpw(d['password'],u['password_hash']) and d['login']==b['user'])
        with self.service.engine.transaction() as db:
            latest,current=self._identity(db,fp)
            valid(latest==b and u['password_hash']==current['password_hash'])
            audit(db,dict(user=b['user'],site=b['site']),'Team angemeldet',fp[:12])
        token=secrets.token_urlsafe(32)
        with self.guard:
            self.attempts.pop(fp,None)
            self.sessions={k:v for k,v in self.sessions.items() if v[0]!=fp and v[2]>time.monotonic()}
            self.sessions[token]=(fp,b['id'],time.monotonic()+LIFETIME)
        return dict(session=token,site=b['site'],role=b['role'],user=b['user'])

    def call(self,fp,op,token,site,d):
        allowed(self.enabled and op in OPS)
        if op=='login':return self.login(fp,d)
        with self.service.engine.transaction() as db:
            b,u=self._identity(db,fp)
            with self.guard:
                auth=self.sessions.get(token)
                valid(auth and auth[:2]==(fp,b['id']) and auth[2]>time.monotonic())
                allowed(site==b['site'])
                if op=='logout':
                    ensure(not d)
                    del self.sessions[token]
                    return {}
            if op=='team.me':
                ensure(not d)
                return dict(user=b['user'],role=b['role'],site=site)
            ctx=dict(site=site,user=b['user'],role=b['role'],member_id=None,demo=False,
                     alarm=self.service.engine.alarm.enabled)
            return remote315.handle(db,ctx,op,d)


class SecureServer(ThreadingHTTPServer):
    """TLS-Handshake im begrenzten Arbeitspool mit Zeitlimit."""
    allow_reuse_address=os.name!='nt'
    allow_reuse_port=False

    def server_bind(self):
        # Keine Rückwärtsauflösung der für diese Installation gewählten Adresse.
        if os.name=='nt':self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        socketserver.TCPServer.server_bind(self)
        self.server_name,self.server_port=self.server_address[:2]

    def __init__(self,address,handler,*,peers=()):
        bind,permitted=netz318.validate(address[0],peers)
        self.peers=frozenset(permitted or (HOST,))
        self.gate=threading.BoundedSemaphore(12)
        super().__init__((bind,address[1]),handler)

    def verify_request(self,request,address):
        # Vor dem TLS-Handshake und vor der Belegung eines Arbeiters abweisen.
        return address[0] in self.peers

    def process_request(self,request,address):
        if not self.gate.acquire(False):
            self.shutdown_request(request)
            return
        try:super().process_request(request,address)
        except BaseException:
            self.gate.release()
            raise

    def process_request_thread(self,request,address):
        try:
            request.settimeout(5)
            with self.team.tls.wrap_socket(request,server_side=True) as tls:
                netz318.check_peer(tls)
                self.finish_request(tls,address)
        except (OSError,ValueError):pass
        finally:
            request.close()
            self.gate.release()

    def handle_error(self,*unused):pass


def body(handler,allowed_host,local=False):
    h=handler.headers
    allowed((verwaltung325.is_route(handler.path) if local else handler.path=='/v1/team')
            and h.get_all('Host')==[allowed_host])
    allowed(h.get_all('Origin')==(['http://'+allowed_host] if local else None))
    allowed(not h.get_all('Transfer-Encoding') and len(h.get_all('Content-Length',[]))==1 and
            len(h.get_all('Content-Type',[]))==1 and h.get_content_type()=='application/json' and
            len(h.get_all('X-Session',[]))<=1)
    length=h['Content-Length']
    ensure(re.fullmatch('[0-9]{1,4}',length) and 0<int(length)<=SIZE,'Anfragegröße prüfen.')
    allowed(not any(k in h for k in ('Content-Encoding','Content-Range','Proxy-Authorization',
                                     'Authorization','Cookie','Upgrade','Expect','X-Device')))
    raw=handler.rfile.read(int(length))
    allowed(len(raw)==int(length))
    if local:handler.api_version=verwaltung325.version(handler.path)
    data=strict_json(raw)
    ensure(type(data) is dict and type(data.get('op')) is str and type(data.get('_site')) is str)
    return data


class Transport(BaseHTTPRequestHandler):
    def version_string(self):
        return 'ShapeMyGym'
    def log_message(self,*args):pass

    def send_error(self,code,*args):
        self.reply(code,dict(error='Unbekannte Anfrage.'))

    def reply(self,status,data):
        payload=json.dumps(data,allow_nan=False).encode()
        self.send_response(status)
        response_headers(self)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
        if status >= 400:
            # Früh abgelehnte Anfragen können noch Daten im TLS-Kanal haben.
            # Die Antwort ist vollständig. Den TLS-Kanal bis zum Ende erhalten.
            from .loopback_http import discard_pending
            self.close_connection = True
            self.wfile.flush()
            discard_pending(self.connection)

    def do_HEAD(self):
        # Reine Geräteprobe nach dem Profilwechsel, ohne Sitzung oder Kontrollimpuls.
        cert=hashlib.sha256(self.connection.getpeercert(binary_form=True)).hexdigest()
        known=getattr(self.server,'device',None)==cert or any(
            row['device']==cert for row in getattr(self.server.team,'catalog',()))
        valid=(self.path=='/v1/wechsel320' and known and
               self.headers.get_all('Host')==[HOST+':'+str(self.server.server_port)] and
               not any(k in self.headers for k in ('Origin','Content-Length','Transfer-Encoding',
                                                   'Authorization','Cookie','X-Session','X-Device','X-Start')))
        if valid and 'X-ShapeMyGym-Change' in self.headers:
            from .wechsel320 import accepts
            root=self.server.root if hasattr(self.server,'root') else self.server.team.profile_root
            keys=self.headers.get_all('X-ShapeMyGym-Change')
            valid=len(keys)==1 and accepts(root,keys[0])
        self.send_response(204 if valid else 403)
        response_headers(self)
        self.end_headers()

    def do_POST(self):
        try:
            fp=hashlib.sha256(self.connection.getpeercert(binary_form=True)).hexdigest()
            if self.path.startswith('/v1/app/') and getattr(self.server.team,'members',None):
                return self.server.team.members.post(self,fp)
            data=body(self,HOST+':'+str(self.server.server_port))
            result=self.server.team.call(fp,data.pop('op'),self.headers.get('X-Session',''),data.pop('_site'),data)
        except AppError as e:self.reply(e.status,dict(error=str(e),code=e.code))
        except (ValueError,TypeError):self.reply(400,dict(error='Datenformat prüfen.'))
        except Exception:self.reply(503,dict(error='Teamdienst derzeit nicht verfügbar.'))
        else:self.reply(200,result)


def exchange(ctx,port,token,payload,host=HOST):
    with netz318.connection(ctx,port,host,timeout=8) as conn:
        conn.request('POST','/v1/team',json.dumps(payload,separators=(',',':'),ensure_ascii=False).encode(),
                    {'Host':HOST+':'+str(port),'Content-Type':'application/json','X-Session':token})
        response=conn.getresponse()
        ensure(response.status in (200,400,401,403,409,429,503) and
               response.headers.get_content_type()=='application/json','Teamdienst prüfen.',status=503)
        result=strict_json(response.read(1024*1024))
        ensure(type(result) is dict)
        return response.status,result
