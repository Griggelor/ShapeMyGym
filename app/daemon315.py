"""Geschlossener Testdienst. Keine Demo-Logins, Anbieterzugänge oder Spieluhr."""
from contextlib import contextmanager, closing
from pathlib import Path
import json
import re
import secrets
import shutil
import sqlite3
import threading
import time

from . import ai, diagnostics, finance
from .betriebsschutz331 import private_directory, write_new
from .common import AppError, SITES, audit, ensure, now, one, rows, today
from .errors import describe
from .partner_manager import PartnerService
from .server import Handler, mount
from restore import lock_database
from .server_backup import DEFAULT_INTERVAL

DAILY = 'server.1.daily.'
MIN_FREE = 64 * 1024 * 1024
CHECK_SECONDS = 5


class Admission:
    """Parallele Vorgänge zulassen. Schnappschuss nur bei ruhender Verarbeitung."""
    def __init__(self):
        self.condition = threading.Condition()
        self.active = 0
        self.closing = False

    @contextmanager
    def operation(self):
        with self.condition:
            ensure(not self.closing, "Der Dienst wird beendet.", status=503)
            self.active += 1
        try:
            yield
        finally:
            with self.condition:
                self.active -= 1
                self.condition.notify_all()

    def stage(self, directory):
        from .server_backup import stage_backup
        with self.condition:
            # Niemals eine ausstehende Rückmeldung hinter einer Sicherung anstellen.
            if self.active or self.closing:
                return None
            return stage_backup(directory)

    def finish(self):
        with self.condition:
            self.closing = True
            self.condition.wait_for(lambda: self.active == 0)


def daily(db, site):
    """Fällige Belege und Entwürfe. Der Tagesmarker wird gemeinsam mit den Belegen gespeichert."""
    key = DAILY + site
    day = today()
    record = one(db,"SELECT value FROM meta WHERE key=?", (key,))
    if record:
        previous = json.loads(record['value'])
        ensure(previous['day'] <= day, "Systemdatum prüfen. Der letzte Tageslauf liegt in der Zukunft.")
        if previous['day'] == day:
            return previous
    ensure(not one(db, """SELECT 1 FROM fin_mandates m JOIN contracts c ON c.id=m.contract_id
                           WHERE c.site=? AND m.revoked=''""", (site,)),
           "Aktives Testmandat blockiert den automatischen Lauf.", code='PAYMENT_RULES')
    ctx = dict(site=site, user='Server-Tageslauf', role='finance', member_id=None)
    db.execute('INSERT OR IGNORE INTO fin_rules(site) VALUES(?)', (site,))
    result = finance.handle(db,ctx,'run',{})
    ensure(not result['debits'] and not result['notices'], "Zahlungsautomatik ist im Serverversuch gesperrt.")
    current = dict(day=day, at=now(), issued=result['issued'], drafts=result['drafts'])
    db.execute('INSERT OR REPLACE INTO meta(key,value) VALUES(?,?)', (key,json.dumps(current)))
    audit(db,ctx,'server.daily',day)
    return current


class ServerManager(PartnerService):
    db_profile = 'server-local'

    def __init__(self, path):
        self.admission = Admission()
        self.engine = None
        super().__init__(path, {'version':1, 'mode':'local', 'aggregator':'magicline'})

    def require_files(self):
        for name in ('manager.sqlite3','partner.sqlite3'):
            p=self.path.with_name(name)
            ensure(p.is_file() and not p.is_symlink() and p.stat().st_size>0,
                   'Datenbestand prüfen.',code='START_MODE',status=503)

    def receive(self, site, payment):
        with self.admission.operation():
            self.require_files()
            return super().receive(site, payment)

    def request(self, session, op, data, *, member_deadline=None):
        with self.admission.operation():
            self.require_files()
            ensure(op!='backup',"Bitte die verschlüsselte Sicherung im Serverstatus verwenden.",status=403)
            return super().request(session,op,data,member_deadline=member_deadline)

    def context(self,db,token,site):
        ctx = super().context(db,token,site)
        ensure(not ctx['demo'], "Demokonten sind im Dienst gesperrt.", status=403)
        return dict(ctx,server315=True)

    def execute(self,db,token,op,d):
        answer=super().execute(db,token,op,d)
        if op=='info':
            answer['server315']=True
        if op=='setup' and getattr(self,'betrieb317',False) and self.engine.key is not None:
            # Das erste verschlüsselte Archiv kann vor dem Leitungskonto entstanden sein.
            db.execute("INSERT OR IGNORE INTO meta VALUES('server.1.backup.pending','setup317')")
            self.engine.wake.set()
        return answer

    def dispatch(self,db,ctx,op,d):
        if op.startswith('remote.'):
            from .remote315 import handle
            return handle(db,dict(ctx,alarm=self.engine.alarm.enabled),op,d)
        if op.startswith('team.'):
            from .team316 import manage
            return manage(db,ctx,op,d,self.team)
        if op.startswith('server.'):
            ensure(ctx['role']=='admin','Serververwaltung nur für die Leitung.',code='ACCESS_DENIED',status=403)
            if op=='server.status' and not d:
                return self.engine.detail(db,ctx['site'])
            if op=='server.backup':
                ensure(set(d)=={'request_id'} and type(d['request_id']) is str and
                       re.fullmatch('[a-zA-Z0-9_-]{12,72}',d['request_id']),"Vorgangsnummer prüfen.")
                return self.engine.backup_request(db,ctx,d['request_id'])
            raise AppError('Unbekannter Serverauftrag.')
        if op=='state':
            result=super().dispatch(db,ctx,op,d)
            result['server315']=True
            if ctx['role']=='admin':
                result['server']=self.engine.detail(db,ctx['site'])
            if ctx['role'] in ('admin','service','tech'):
                from .remote315 import summary
                result['remote']=summary(db,ctx)
            return result
        return super().dispatch(db,ctx,op,d)


class StatusHandler(Handler):
    def do_POST(self):
        if self.path=='/edge/v1':
            return self.server.service.edge.post(self)
        return super().do_POST()

    def do_GET(self):
        if self.path not in ('/health/live','/health/ready'):
            return super().do_GET()
        if self.headers.get_all('Host') != [self.server.addr]:
            return self.output(403,{})
        live = self.path.endswith('/live')
        ok = live or self.server.service.engine.health()['ready']
        return self.output(200 if ok else 503,{'status':('live' if live else 'ready') if ok else 'unavailable'})


def private_db(path):
    # Verlorene Dateien dürfen beim Hintergrundzugriff nicht leer angelegt werden.
    db=sqlite3.connect(path.as_uri()+'?mode=rw',uri=True,timeout=2,isolation_level=None)
    db.row_factory=sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    return db


class Engine:
    def __init__(self,service,*,key=None,vault=None,interval=DEFAULT_INTERVAL,alarm=False):
        self.service=service
        service.engine=self
        self.path=service.path
        self.key=key
        self.vault=vault
        self.interval=interval
        self.started=now()
        self.born=time.monotonic()
        self.lock=threading.Lock()
        self.stop=threading.Event()
        self.wake=threading.Event()
        self.threads=[]
        self.pulse=None
        self.pay_pulse=self.born
        self.copy_pulse=self.born
        self.last_tick=None
        self.backup_ok=None
        self.last_backup=None
        self.backup_running=False
        self.failures={}
        self.last_site={}
        self.cursor={s:0 for s in SITES}
        from .alarm316 import Sender
        self.alarm=Sender(self.path.parent.parent,self,enabled=alarm)

    def stalled(self):
        t=time.monotonic()
        return (t-(self.pulse or self.born)>90 or t-self.pay_pulse>180 or
                (self.key is not None and t-self.copy_pulse>240) or
                any(not worker.is_alive() for worker in self.threads))

    def health(self):
        alarm_ok=not self.alarm.enabled or self.alarm.healthy()
        with self.lock:
            age=None if self.pulse is None else time.monotonic()-self.pulse
            stale=self.key is not None and (self.backup_ok is None or
                    time.monotonic()-self.backup_ok>self.interval+60)
            return dict(ready=alarm_ok and age is not None and age<30 and not self.failures and not self.stalled() and
                        not stale and not self.stop.is_set(), age=None if age is None else int(age),
                        backupStale=stale,alarmOk=alarm_ok)

    def detail(self,db,site):
        result=self.health()
        if getattr(self.service,'betrieb317',False):
            from .betrieb317 import overview
            result['operations']=overview(self.path.parent.parent)
        result['alarm']=self.alarm.status(db,site)
        if getattr(self.service,'edge',None):
            result['edge']=self.service.edge.status(db,site)
        endpoint=getattr(self.service,'team',None)
        if endpoint:
            result['team']=endpoint.summary(db,site)
        with self.lock:
            result.update(started=self.started,uptime=int(time.monotonic()-self.born),
                checked=self.last_tick,lastBackup=self.last_backup,enabled=self.key is not None,
                running=self.backup_running,interval=self.interval,failures=dict(self.failures),
                siteChecks=dict(self.last_site))
        row=one(db,'SELECT value FROM meta WHERE key=?',(DAILY+site,))
        result['daily']=json.loads(row['value']) if row else None
        result['pending']=one(db,"""SELECT COUNT(*) AS n,MIN(a.created) AS oldest,
                     COALESCE(SUM(CASE WHEN a.status='unknown' OR m.value IS NULL THEN 1 ELSE 0 END),0) AS uncertain
                     FROM fin_attempts a JOIN fin_invoices i ON a.invoice_id=i.id
                     LEFT JOIN meta m ON m.key='mollie.id.'||a.id
                     WHERE a.status IN ('pending','unknown') AND i.site=?""",(site,))
        result['queued']=bool(one(db,"SELECT 1 FROM meta WHERE key='server.1.backup.pending'"))
        result['freeMiB']=shutil.disk_usage(self.path.parent).free//1048576
        return result

    def backup_request(self,db,ctx,rid):
        ensure(self.key is not None,"Sicherungsziel und Schlüssel beim Start einrichten.")
        # Keine Rückgabe von Dateipfaden oder Schlüsseln an den Browser.
        ident=json.dumps([ctx['site'],ctx['user'],rid],separators=(',',':'))
        receipt='server.1.backup.request.'+ident
        if one(db,'SELECT 1 FROM meta WHERE key=?',(receipt,)):
            return {'repeat':True}
        ensure(not one(db,"SELECT 1 FROM meta WHERE key='server.1.backup.pending'"),
               "Ein Sicherungsauftrag steht bereits aus.",status=409)
        last=one(db,"SELECT value FROM meta WHERE key='server.1.backup.last'")
        ensure(not last or time.time()-float(last['value'])>=30,
               'Frühestens nach 30 Sekunden erneut sichern.',status=429)
        db.execute('INSERT INTO meta VALUES(?,?)',(receipt,now()))
        db.execute("INSERT INTO meta VALUES('server.1.backup.pending',?)",(ident,))
        audit(db,ctx,'server.backup','Verschlüsselte Sicherung angefordert')
        self.wake.set()
        return {'repeat':False}

    def _checked(self,part,task):
        try:
            task()
            with self.lock:
                self.failures.pop(part,None)
            return True
        except Exception as exc:
            with self.lock:
                if part in self.failures:
                    return False
                t=diagnostics.Trace(self.path,'scheduler')
                self.failures[part]=t.ref
            t.record('backup' if part=='backup' else 'scheduler','daily',describe(exc,'scheduler').code,
                     level='ERROR',exc=exc)
            return False

    @contextmanager
    def transaction(self):
        with self.service.admission.operation(),closing(private_db(self.path)) as db,db:
            db.execute("BEGIN IMMEDIATE")
            yield db

    def _visit(self,site,minute):
        with self.transaction() as db:
            if one(db,"SELECT 1 FROM users WHERE role='admin' AND enabled=1"):
                daily(db,site)
                if minute:
                    ai.tick(db,dict(role='admin',user='Server-Tagesbericht',site=site,member_id=None))
        with self.lock:
            self.last_site[site]=now()

    def _remote(self):
        from .remote315 import tick
        with self.transaction() as db:
            if getattr(self.service,'edge',None):
                self.service.edge.tick(db)
            tick(db)

    def _storage(self):
        ensure(shutil.disk_usage(self.path.parent).free>=MIN_FREE,'Zu wenig freier Speicher.')
        self.service.require_files()

    def step(self,minute=True):
        if self._checked('storage',self._storage):
            self._checked('remote',self._remote)
            for site in SITES:
                self._checked(site,lambda:self._visit(site,minute))
        with self.lock:
            self.pulse=time.monotonic()
            self.last_tick=now()

    def reconcile(self,site):
        # Nur bekannte Referenzen abfragen. Keine Zahlung automatisch neu auslösen.
        with closing(private_db(self.path)) as db:
            batch=rows(db,"""SELECT a.id,m.value AS payment FROM fin_attempts a
                JOIN fin_invoices i ON i.id=a.invoice_id JOIN meta m ON m.key='mollie.id.'||a.id
                WHERE i.site=? AND a.status IN ('pending','unknown')
                ORDER BY CASE WHEN a.id>? THEN 0 ELSE 1 END,a.id LIMIT 8""",(site,self.cursor[site]))
        bad=False
        for item in batch:
            if self.stop.is_set():return
            self.cursor[site]=item['id']
            if self.service.receive(site,item['payment'])!=200:
                bad=True
        ensure(not bad,'Zahlungsabgleich ausstehend.')

    def _backup(self,forced):
        from .server_backup import seal_backup,verify_backup
        with closing(private_db(self.path)) as db:
            pending=one(db,"SELECT value FROM meta WHERE key='server.1.backup.pending'")
        if not forced and not pending:
            return
        ensure(self.vault.is_dir() and not self.vault.is_symlink(),'Sicherungsziel fehlt.')
        target=self.vault/('ShapeMyGym-'+self.service.studio+'-'+now().replace(':','')+'-'+secrets.token_hex(4)+'.studioarchiv')
        with self.lock:self.backup_running=True
        try:
            snap=None
            deadline=time.monotonic()+12
            while snap is None and not self.stop.is_set():
                snap=self.service.admission.stage(self.path.parent)
                if snap is None:
                    ensure(time.monotonic()<deadline,'Datenbestand belegt.')
                    self.stop.wait(.07)
            if snap is None:return
            report=seal_backup(snap,target,self.key)
            verify_backup(target,self.key)
            with self.transaction() as db:
                if pending:
                    db.execute("DELETE FROM meta WHERE key='server.1.backup.pending' AND value=?",(pending['value'],))
                db.execute("INSERT OR REPLACE INTO meta VALUES('server.1.backup.last',?)",(str(time.time()),))
            with self.lock:
                self.last_backup=dict(at=now(),bytes=report['bytes'],photosExcluded=report['photosExcluded'])
                self.backup_ok=time.monotonic()
        finally:
            with self.lock:self.backup_running=False

    def _copies(self):
        while not self.stop.is_set():
            self.copy_pulse=time.monotonic()
            self.wake.wait(2)
            self.wake.clear()
            if self.stop.is_set():break
            with self.lock:
                due=self.backup_ok is None or time.monotonic()-self.backup_ok>=self.interval
            if not self._checked('backup',lambda:self._backup(due)):
                self.stop.wait(15)

    def _tick(self):
        due=0
        while not self.stop.is_set():
            minute=time.monotonic()>=due
            self.step(minute)
            if minute:due=time.monotonic()+60
            self.stop.wait(CHECK_SECONDS)

    def _payments(self):
        while not self.stop.is_set():
            for site in SITES:
                self._checked('payment.'+site,lambda:self.reconcile(site))
            self.pay_pulse=time.monotonic()
            self.stop.wait(60)

    def __enter__(self):
        funcs=[self._tick,self._payments]
        if self.alarm.enabled:
            funcs.append(self.alarm.run)
        if self.key:
            funcs.append(self._copies)
            self.wake.set()
        for func in funcs:
            job=threading.Thread(target=func,name='ShapeMyGym-'+func.__name__,daemon=True)
            job.start()
            self.threads.append(job)
        return self

    def __exit__(self,*args):
        self.stop.set()
        self.wake.set()
        for job in self.threads:job.join()


def validate_existing(folder):
    marker=folder.parent/'profil.id'
    ensure(not marker.is_symlink(), 'Profilkennung prüfen.',code='START_MODE')
    main,other=folder/'manager.sqlite3',folder/'partner.sqlite3'
    if not main.exists() and not other.exists():
        ensure(not marker.exists() and not (folder.parent/'sicherung.aktiv').exists()
               and not (folder.parent/'laufend.json').exists(),
               'Bestand fehlt. Zuerst Sicherung prüfen.',code='START_MODE')
        ensure(not any(folder.iterdir()),'Das neue Profil braucht einen leeren Ordner.',code='START_MODE')
        return
    for p in (main,other):
        ensure(p.is_file() and not p.is_symlink() and p.stat().st_size,'Beide Datenbanken prüfen.',code='START_MODE')
    with closing(private_db(main)) as db:
        ident=one(db,"SELECT value FROM meta WHERE key='profile.instance'")
        ensure(ident and re.fullmatch('[a-f0-9]{16}',ident['value']) and
               (not marker.exists() or marker.read_text(encoding='ascii')==ident['value']),
               'Der Bestand gehört zu einem anderen Serverprofil.',code='START_MODE')
        ensure(one(db,"SELECT value FROM meta WHERE key='profile.v1'")=={'value':'server-local'} and
               one(db,"SELECT value FROM meta WHERE key='mode'")=={'value':'leer'} and
               not one(db,"SELECT 1 FROM users WHERE demo<>0"),'Eigenes Serverprofil erforderlich.',code='START_MODE')


@contextmanager
def serve(root,port=0,*,key=None,vault=None,interval=DEFAULT_INTERVAL,alarm=False,edge=False,team=None,team_port=0,betrieb317=False,
          bind='127.0.0.1',peers=()):
    from . import netz318
    bind,peers=netz318.validate(bind,peers)
    ensure(team is not None or bind==netz318.LOCAL,'Netzbetrieb benötigt ein Teamprofil.')
    folder=root/'bestand'
    ensure(not root.is_symlink() and not folder.is_symlink(),'Eigenen Serverordner verwenden.')
    private_directory(root)
    private_directory(folder)
    folder=folder.resolve()
    ensure((key is None)==(vault is None) and 60<=interval<=86400,'Zeit oder Sicherungsziel prüfen.')
    if key is not None:
        from .server_backup import check_key
        ensure(not key.is_symlink() and not vault.is_symlink() and not key.resolve().is_relative_to(folder)
               and not key.resolve().is_relative_to(vault.resolve()) and not vault.resolve().is_relative_to(folder),
               'Schlüssel, Sicherung und Bestand getrennt ablegen.')
        check_key(key)
        private_directory(vault)
    with lock_database(folder):
        validate_existing(folder)
        service=ServerManager(folder/'manager.sqlite3')
        service.betrieb317=betrieb317
        with mount(service,port,handler=StatusHandler) as server:
            marker=root/'profil.id'
            if not marker.exists():
                write_new(marker, service.studio.encode('ascii'))
            try:
                from .edge316 import EdgeHub
                from .team316 import Team
                with EdgeHub(root,service,server.server_port,enabled=edge) as service.edge:
                    service.team=Team(service,team,team_port,bind=bind,peers=peers)
                    if service.team.enabled:
                        from .app319 import Members
                        service.team.members=Members(service.team,server.pairing)
                    with Engine(service,key=key,vault=vault,interval=interval,alarm=alarm),service.team:
                        yield server
            finally:
                service.admission.finish()
