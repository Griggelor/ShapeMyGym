"""Mitgliedervorgänge über den bestehenden TLS-Dienst der Zentrale.

Die Gerätefreigabe erlaubt nur den Verbindungsaufbau. Jede Mitgliedersitzung
ist an Zertifikat, Freigabe, Standort und die konkrete Anmeldung gebunden.
"""
from contextlib import contextmanager
import json
import re
import secrets
import time

from . import mobile, netz318
from .common import AppError, ensure, one, strict_json
from .db import checkpw
from .errors import SessionExpired, describe

PREFIX='/v1/app/'
ROUTES={**mobile.ROUTES,'/v1/check':'devices.check'}
LOGIN='Anmeldung fehlgeschlagen. Mitgliedskonto, Standort oder Einmalcode prüfen.'
EXPIRED='Mitgliedersitzung beendet. Freigabe prüfen und neu anmelden.'
GRANT='Dieser Platz ist für die Mitglieder-App nicht freigegeben. Die Leitung kann den Zugang unter „Geräte verwalten“ erlauben.'
MAX_REPLY=8*1024*1024
TOKEN=r'[A-Za-z0-9_-]{43}'


def valid(ok,message=EXPIRED):
    ensure(ok,message,code='SESSION',status=401)


def user(db,site,login):
    return one(db,"""SELECT login,version,member_id,password_hash FROM users
                     WHERE site=? AND login=? AND enabled=1 AND demo=0 AND role='member'
                     AND member_id IS NOT NULL""",(site,login))


class Members:
    def __init__(self,team,pairing):
        self.team=team
        self.service=team.service
        self.pairing=pairing
        self.attempts=mobile.LoginWindow(lambda:pairing.clock())

    def post(self,h,fp):
        op=ROUTES.get('/v1/'+h.path[len(PREFIX):])
        try:
            ensure(op,'Unbekannter App-Aufruf.',status=404)
            ensure(h.headers.get_all('Host')==[netz318.LOCAL+':'+str(h.server.server_port)] and
                   not any(k in h.headers for k in ('Origin','Cookie','Authorization','X-Start','X-Session')),
                   'Nur über den App-Zugang öffnen.',status=403)
            key,data=mobile.app_body(h,op)
            result=self.call(fp,key,op,data)
        except Exception as exc:
            err=describe(exc,op)
            return h.reply(err.status,dict(error=str(err),code=err.code))
        h.reply(200,result)

    def grant(self,db,fp):
        try:
            grant,_=self.team._identity(db,fp)
        except AppError:
            valid(False,GRANT)
        valid(grant.get('app') is True,GRANT)
        return grant

    @contextmanager
    def transaction(self):
        p=self.pairing
        with p.lock:
            # Abgelaufene lokale HTTPS-Geräte können eine eigene Abmeldung
            # mit Schreibzugriff erfordern. Zuerst aufräumen, dann DB sperren.
            p._prune(p.clock())
            with self.service.engine.transaction() as db:
                yield db

    def begin(self,db,grant,op,d):
        p=self.pairing
        now=p.clock()
        site=grant['site']
        if op=='devices.activate':
            valid(set(d)=={'code'} and type(d['code']) is str and re.fullmatch('[0-9]{10}',d['code']),LOGIN)
            ref=mobile._digest(d['code'])
            pending=p.pending.get(ref)
            valid(pending and pending['until']>now and pending['site']==site,LOGIN)
            ctx=self.service.context(db,pending['parent'],site)
            valid(ctx['role']=='member' and ctx['member_id'],LOGIN)
            u=user(db,site,ctx['user'])
            valid(u and u['member_id']==ctx['member_id'],LOGIN)
            return u,ref
        valid(set(d)=={'login','password'} and all(type(v) is str for v in d.values()) and
              re.fullmatch('[a-zA-Z0-9._-]{3,48}',d['login']) and 1<=len(d['password'])<=200,LOGIN)
        return user(db,site,d['login'].lower()),None

    def account(self,db,site,u):
        # Keine Leitungssitzung und keine Rolle des freigegebenen Teamkontos übernehmen.
        ctx=dict(user=u['login'],role='member',site=site,member_id=u['member_id'],demo=False,server315=True)
        binding=self.service.dispatch(db,ctx,'member.binding',dict(version=1))['binding']
        return ctx,binding

    def signin(self,fp,op,d):
        p=self.pairing
        attempt=None
        try:
            with self.transaction() as db:
                grant=self.grant(db,fp)
                attempt=self.attempts.reserve(fp)
                u,ref=self.begin(db,grant,op,d)
                if ref is None:
                    site=grant['site']
                    try:
                        account_attempt=self.service.member_logins.member(site,d['login'])
                    except AppError:
                        self.attempts.success(attempt)
                        raise
                    if u:
                        _,p.verifying[attempt]=self.account(db,site,u)
            if ref is None:
                # Kennwortprüfung ohne Schreibsperre. Gleiche Arbeit für fehlende Konten.
                digest=u['password_hash'] if u else '00'*16+':'+'00'*32
                valid(checkpw(d['password'],digest) and u,LOGIN)
                self.service.member_logins.success(account_attempt)
            # Eine abgewiesene Vergabe nach gültiger Identifizierung ist kein Fehlversuch.
            self.attempts.success(attempt)
            return self.issue(fp,grant,u,ref,attempt)
        finally:
            if attempt is not None:
                with p.lock:
                    p.verifying.pop(attempt,None)

    def issue(self,fp,grant,u,ref,attempt):
        p=self.pairing
        with p.lock:
            with self.transaction() as db:
                valid(not p.closed and grant==self.grant(db,fp),GRANT)
                now=p.clock()
                site=grant['site']
                valid(u==user(db,site,u['login']),LOGIN)
                ctx,account=self.account(db,site,u)
                if ref is not None:
                    pending=p.pending.get(ref)
                    valid(pending and pending['until']>now and pending['account']==account and pending['site']==site,LOGIN)
                    valid(self.service.context(db,pending['parent'],site)['user']==ctx['user'],LOGIN)
                else:
                    valid(p.verifying.get(attempt)==account)
                    ensure(len(p.devices)+len(p.pending)<100 and
                           sum(r['account']==account for table in (p.pending,p.devices) for r in table.values())<5,
                           'Bitte im Portal zuerst eine Verbindung beenden.')
            # Die Wartefrist lässt einen noch gültigen Einmalcode unangetastet.
            p.issued.reserve(account)
            if ref is not None:
                row=p.pending.pop(ref)
            else:
                row=dict(id=secrets.token_hex(10),parent=None,site=site,label='Direktanmeldung',account=account)
            ttl=min(mobile.DEVICE_TTL,max(1,int(grant['until']-time.time())))
            row.update(remote=fp,grant=grant['id'],until=now+ttl,label='Testplatz · '+row['label'],
                       login=u['login'],version=u['version'])
            token=secrets.token_urlsafe(32)
            mobile.touch(row,now)
            p.devices[mobile._digest(token)]=row
            return dict(device=token,ttl=ttl)

    def call(self,fp,key,op,d):
        p=self.pairing
        self.service.require_files()
        ensure(op in ROUTES.values(),'Nur Mitgliedervorgänge sind verfügbar.',status=403)
        if op in ('devices.signin','devices.activate'):
            valid(not key,LOGIN)
            return self.signin(fp,op,d)
        valid(re.fullmatch(TOKEN,key))
        ref=mobile._digest(key)
        # Dieselbe Sperrreihenfolge wie im Geräteportal. Die Freigabe gilt in
        # genau der Transaktion, in der auch der Fachvorgang geschrieben wird.
        with p.lock:
            with self.transaction() as db:
                row=p.devices.get(ref)
                now=p.clock()
                valid(row and mobile.deadline(row)>now and not p.closed and row.get('remote')==fp)
                if op=='devices.logout':
                    ensure(not d)
                    p._drop(p.devices,ref)
                    return {}
                try:
                    grant=self.grant(db,fp)
                    valid(row['grant']==grant['id'] and row['site']==grant['site'])
                    u=user(db,row['site'],row['login'])
                    valid(u and u['version']==row['version'])
                    ctx,account=self.account(db,row['site'],u)
                    valid(account==row['account'])
                    if row['parent']:
                        valid(self.service.context(db,row['parent'],row['site'])['user']==ctx['user'])
                except (AppError,SessionExpired):
                    p._drop(p.devices,ref)
                    valid(False)
                if op=='devices.check':
                    ensure(not d)
                    return dict(active=True)
                if op=='access.issue':
                    ensure(set(d)=={'contract_id'} and type(d['contract_id']) is int,'Vertrag prüfen.')
                    issued=self.service.dispatch(db,ctx,op,d)
                    result=dict(ttl=issued['ttl'],qr=issued['qr'])
                else:
                    result=self.service.dispatch(db,ctx,op,d)
                # Eine während der Facharbeit abgelaufene Freigabe verwirft auch die Quittung.
                try:
                    valid(mobile.deadline(row)>p.clock() and grant['until']>time.time())
                    if row['parent']:
                        valid(self.service.context(db,row['parent'],row['site'])['user']==ctx['user'])
                except (AppError,SessionExpired):
                    p._drop(p.devices,ref)
                    valid(False)
            # Ein gescheiterter Commit verlängert die Inaktivitätsfrist nicht.
            mobile.touch(row,p.clock())
            return result


def exchange(ctx,port,host,key,route,data):
    """Genau ein Aufruf. Keine Weiterleitung oder automatische Wiederholung."""
    ensure('/v1/'+route in ROUTES,'Unbekannter App-Aufruf.',status=404)
    headers={'Host':netz318.LOCAL+':'+str(port),'Content-Type':'application/json'}
    if key:headers['X-Device']=key
    with netz318.connection(ctx,port,host,timeout=12) as conn:
        body=json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
        conn.request('POST',PREFIX+route,body,headers)
        response=conn.getresponse()
        ensure(response.status in (200,400,401,403,404,409,413,415,429,500,503,504) and
               response.headers.get_content_type()=='application/json','Antwort der Zentrale prüfen.',status=503)
        raw=response.read(MAX_REPLY+1)
        ensure(len(raw)<=MAX_REPLY,'Antwort zu groß. Stand in der Zentrale prüfen.',status=503)
        result=strict_json(raw)
        ensure(type(result) is dict,'Antwort der Zentrale prüfen.',status=503)
        return response.status,result
