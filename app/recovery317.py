"""Abgeschottete Rückspielprobe für den lokalen Server. Keine Umschaltung des Originals."""
from contextlib import closing, ExitStack
from datetime import datetime
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile
import threading
import time

from restore import lock_database
from . import server_backup as backup
from .alarm316 import private_folder, private_file
from .common import AppError, SITES, now, strict_json

REPORT = 'rueckspiel317.json'
LIMIT = 4096
EXTRA = {
    'BACKUP_OK': 'Rückspiel und Start beider Standorte geprüft.',
    'BACKUP_FALLBACK': 'Rückspiel geprüft. Neueste Sicherung möglicherweise nicht verwendbar. Stand abgleichen.',
    'BACKUP_EMPTY': 'Noch keine Sicherung mit eingerichteter Leitung. Nach der Einrichtung neu sichern.',
    'BACKUP_TARGET': 'Neuen privaten Zielordner außerhalb von Server und Archiven wählen.',
    'BACKUP_START': 'Wiederanlauf nicht bestätigt. Profil und offene Vorgänge prüfen.',
    'BACKUP_REVOKE': 'Sperren im wiederhergestellten Testbestand prüfen.',
    'BACKUP_REPORT': 'Lokalen Prüfbericht und Dateirechte prüfen.',
}
MESSAGES = {**backup._MESSAGES, **EXTRA}


class Problem(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(MESSAGES[code])


def need(ok, code):
    if not ok:
        raise Problem(code)


def _direct(path):
    return not any(p.is_symlink() or getattr(p,'is_junction',lambda:False)()
                   for p in (path,*path.parents))


def _binding(ident):
    return hashlib.sha256(('ShapeMyGym Rückspiel 317/'+ident).encode('utf-8')).hexdigest()


def _identity(root):
    need(_direct(root), 'BACKUP_PROFILE')
    private_folder(root)
    ident = backup._input(root/'profil.id', 16, 'BACKUP_PROFILE')
    need(re.fullmatch(b'[a-f0-9]{16}', ident), 'BACKUP_PROFILE')
    return ident.decode('ascii')


def _report():
    return dict(ok=False, code='BACKUP_IO', at=now(), createdAt=None, checked=0, rejected=0,
                fallback=False, durationMs=0, ready=False, retained=False)


def _date(value):
    return (type(value) is str and re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z', value)
            and datetime.fromisoformat(value[:-1]))


def status(root):
    """Nur den aktuellen, fest definierten, pfadfreien Bericht an die UI liefern."""
    root = Path(root)
    try:
        data = strict_json(private_file(root/REPORT, 2048))
        if type(data) is not dict or data.pop('profile', None) != _binding(_identity(root)):
            return None
        if data.keys() != _report().keys() or data['code'] not in MESSAGES:
            return None
        if not _date(data['at']) or (data['createdAt'] is not None and not _date(data['createdAt'])):
            return None
        if not all(type(data[k]) is bool for k in ('ok','ready','fallback','retained')):
            return None
        if not all(type(data[k]) is int and 0 <= data[k] <= 2**53-1 for k in ('durationMs','checked','rejected')):
            return None
        if not 0 <= data['rejected'] <= data['checked'] <= LIMIT:
            return None
        if data['ok'] != (data['code'] in ('BACKUP_OK','BACKUP_FALLBACK')):
            return None
        if data['retained'] and not data['ready']:
            return None
        if data['ok'] and not (data['ready'] and data['createdAt'] and data['checked'] > data['rejected']):
            return None
        if data['fallback'] != (data['code']=='BACKUP_FALLBACK'):
            return None
        return data
    except (OSError,ValueError,TypeError,KeyError,RecursionError,Problem,backup.BackupError):
        return None


def _publish(root, ident, result):
    dest = root/REPORT
    need(not dest.is_symlink() and (not dest.exists() or dest.is_file()), 'BACKUP_REPORT')
    need(_identity(root)==ident, 'BACKUP_PROFILE')
    with tempfile.NamedTemporaryFile(dir=root,delete=False) as out:
        path = Path(out.name)
        try:
            backup._write(out,json.dumps(dict(result,profile=_binding(ident)),separators=(',',':')).encode('ascii'))
            out.close()
            os.replace(path,dest)
            backup._sync_dir(root)
        finally:
            out.close()
            path.unlink(missing_ok=True)


def _materialize(path, copy):
    """Dieselben verschlüsselten Bytes für Prüfung und Auswahl verwenden."""
    try:
        need(not path.is_symlink() and path.is_file() and path.stat().st_nlink==1,'BACKUP_INVALID')
    except OSError:
        raise Problem('BACKUP_INVALID') from None
    raw = backup._input(path,backup._MAX_ARCHIVE,'BACKUP_INVALID')
    with copy.open('xb') as f:
        f.write(raw)
    return hashlib.sha256(raw).digest()


def _inspect(copy, key, ident):
    with ExitStack() as stack:
        info, (db, _) = backup._read_archive(copy,key,stack)
        _check_profile(db,ident)
        need(info['createdAt'] <= now(), 'BACKUP_PROFILE')
        valid = db.execute("""SELECT 1 FROM users WHERE role='admin' AND enabled=1 AND demo=0
                               AND site='*' AND length(password_hash)>0""").fetchone()
        return info['createdAt'], bool(valid)


def _check_profile(db, ident):
    need(db.execute("SELECT value FROM meta WHERE key='profile.instance'").fetchone()==(ident,),
         'BACKUP_PROFILE')


def _candidates(vault, key, ident, copy, report):
    # Die Zeit im authentisierten Archiv ist maßgeblich. Eine Kopie kann eine neue mtime haben.
    choices = []
    rejected = set()
    latest_empty = ''
    for path in vault.iterdir():
        if path.suffix.lower() != '.studioarchiv':
            continue
        need(report['checked'] < LIMIT, 'BACKUP_LIMIT')
        report['checked'] += 1
        try:
            digest = _materialize(path,copy)
            created, admin = _inspect(copy,key,ident)
            if not admin:
                latest_empty = max(latest_empty,created)
                raise Problem('BACKUP_EMPTY')
            choices.append((created,path.stat().st_mtime_ns,digest,path))
        except (Problem,backup.BackupError) as e:
            if e.code not in ('BACKUP_EMPTY','BACKUP_INVALID','BACKUP_PROFILE'):
                raise
            rejected.add(e.code)
            report['rejected'] += 1
        finally:
            copy.unlink(missing_ok=True)
    if not choices:
        for code in ('BACKUP_INVALID','BACKUP_PROFILE','BACKUP_EMPTY'):
            if code in rejected:
                raise Problem(code)
        raise Problem('BACKUP_EMPTY')
    choices.sort(reverse=True)
    # Bei einem unlesbaren Archiv ist dessen Alter unbekannt. Auch das ist eine Warnung.
    warn = bool(rejected-{'BACKUP_EMPTY'}) or latest_empty > choices[0][0]
    return choices, warn


def _offline(folder, ident):
    """Sperren und Profil direkt an beiden wiederhergestellten Dateien nachweisen."""
    def read(name):
        return closing(sqlite3.connect((folder/name).resolve().as_uri()+'?mode=ro', uri=True))
    with read('manager.sqlite3') as db:
        _check_profile(db,ident)
        for query in (
            "SELECT 1 FROM meta WHERE key GLOB 'team.1.*' OR key GLOB 'alarm.1.*' OR key GLOB 'ops.v1.*.photo1.*'",
            "SELECT 1 FROM ai_keys WHERE active IS NOT 0",
            "SELECT 1 FROM ai_cases WHERE status='pending'",
            "SELECT 1 FROM access_tickets WHERE used IS NOT 1",
            "SELECT 1 FROM access_proofs WHERE used IS NOT 1",
            "SELECT 1 FROM fin_rules WHERE automatic IS NOT 0",
        ):
            need(not db.execute(query).fetchone(), 'BACKUP_REVOKE')
        for site in SITES:
            need(db.execute("SELECT 1 FROM audit WHERE action='Wiederherstellung' AND site=?",(site,)).fetchone(),
                 'BACKUP_REVOKE')
    with read('partner.sqlite3') as db:
        need(not db.execute("SELECT 1 FROM journal WHERE bucket IN ('checkins','latest')").fetchone(),
             'BACKUP_REVOKE')


def _start(directory, ident):
    """Echter lokaler Manager ohne Browser, Team, Leser, Versand oder Sicherung."""
    from .daemon315 import serve
    try:
        with serve(directory) as server:
            service = server.service
            need(service.studio==ident and service.backend.local,'BACKUP_PROFILE')
            need(not service.request('','info',{})['fresh'],'BACKUP_EMPTY')
            engine = service.engine
            until = time.monotonic()+15
            while engine.pulse is None and time.monotonic()<until:
                time.sleep(.025)
            need(set(engine.last_site)==set(SITES) and engine.health()['ready'],'BACKUP_START')
            worker = threading.Thread(target=server.serve_forever,args=(.05,),daemon=True)
            worker.start()
            try:
                with closing(http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=3)) as c:
                    c.request('GET','/health/ready')
                    r = c.getresponse()
                    need(r.status==200 and strict_json(r.read(128))=={'status':'ready'},'BACKUP_START')
            finally:
                server.shutdown()
                worker.join()
    except Problem:
        raise
    except (ValueError, OSError, RuntimeError, sqlite3.Error, http.client.HTTPException):
        raise Problem('BACKUP_START') from None


def _prepare_target(target, root, vault):
    if target is None:
        return
    need(not target.is_symlink() and not target.exists(), 'BACKUP_EXISTS')
    need(_direct(target) and not target.resolve().is_relative_to(root.resolve()) and
         not target.resolve().is_relative_to(vault.resolve()), 'BACKUP_TARGET')
    try:
        private_folder(target.parent)
    except (AppError,OSError):
        raise Problem('BACKUP_TARGET') from None


def _retain(target, copy, key, ident):
    # Exklusive Anlage. Ein vorhandener Ordner wird selbst dann abgewiesen, wenn er leer ist.
    try:
        target.mkdir(mode=0o700)
    except FileExistsError:
        raise Problem('BACKUP_EXISTS') from None
    with lock_database(target/'bestand'):
        with (target/'profil.id').open('x',encoding='ascii') as marker:
            marker.write(ident)
        backup.restore_backup(copy,target/'bestand',key)
        _offline(target/'bestand',ident)
        backup._sync_dir(target)


def _probe(root, ident, key, vault, target, report):
    need(vault.is_dir() and _direct(vault),'BACKUP_IO')
    private_folder(vault)
    need(_direct(key) and not key.resolve().is_relative_to(vault.resolve()),'BACKUP_KEY')
    _prepare_target(target,root,vault)
    backup.check_key(key)
    with tempfile.TemporaryDirectory(prefix='.probe317-',dir=root) as tmp:
        copy = Path(tmp)/'archiv.studioarchiv'
        choices, warn = _candidates(vault,key,ident,copy,report)
        for stamp, _, digest, source in choices:
            try:
                need(_materialize(source,copy)==digest,'BACKUP_INVALID')
                with tempfile.TemporaryDirectory(dir=tmp) as rehearsal:
                    base = Path(rehearsal)
                    backup.restore_backup(copy,base/'bestand',key)
                    _offline(base/'bestand',ident)
                    _start(base,ident)
            except (Problem,backup.BackupError) as e:
                if e.code not in ('BACKUP_START','BACKUP_EMPTY','BACKUP_INVALID','BACKUP_PROFILE'):
                    raise
                report['rejected'] += 1
                warn = True
                copy.unlink(missing_ok=True)
                if report['rejected']==report['checked']:
                    raise
                continue
            report.update(ready=True,createdAt=stamp)
            if target is not None:
                need(_identity(root)==ident,'BACKUP_PROFILE')
                _retain(target,copy,key,ident)
                report['retained'] = True
            return warn


def run(root, *, vault=None, key=None, target=None, publish=True):
    """Prüft die Archive eines Profils. Ohne target bleibt nur der knappe Statusbericht."""
    start = time.monotonic()
    report = _report()
    root = Path(root).absolute()
    try:
        ident = _identity(root)
        need(_direct(root/'rueckspiel317'), 'BACKUP_IO')
        lock = root/'rueckspiel317.run'
        need(not lock.is_symlink() and (not lock.exists() or
             (lock.is_file() and lock.stat().st_nlink==1)), 'BACKUP_IO')
        with lock_database(root/'rueckspiel317'):
            try:
                need((vault is None)==(key is None),'BACKUP_KEY')
                warn = _probe(root,ident,Path(key).absolute() if key else root/'server.key',
                              Path(vault).absolute() if vault else root/'sicherungen',
                              Path(target).absolute() if target is not None else None,report)
                report.update(ok=True,code='BACKUP_FALLBACK' if warn else 'BACKUP_OK',fallback=warn)
            except (Problem,backup.BackupError) as exc:
                report.update(code=exc.code)
            except (OSError,sqlite3.Error,ValueError,RuntimeError,MemoryError):
                report.update(code='BACKUP_IO')
            report.update(at=now(),durationMs=int((time.monotonic()-start)*1000))
            if publish:
                try:
                    _publish(root,ident,report)
                except (OSError,ValueError,Problem,backup.BackupError):
                    report.update(ok=False,code='BACKUP_REPORT',fallback=False)
    except (Problem,backup.BackupError) as exc:
        report.update(code=exc.code)
    except AppError as exc:
        report.update(code='BACKUP_BUSY' if exc.code=='START_BUSY' else 'BACKUP_PROFILE')
    except (OSError,ValueError,RuntimeError):
        report.update(code='BACKUP_IO')
    return report
