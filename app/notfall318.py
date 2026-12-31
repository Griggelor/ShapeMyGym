"""Offline-Freigabe eines neuen, einzeln einzurichtenden Ersatzservers für zwei Studios."""
from contextlib import contextmanager, closing, ExitStack
from datetime import datetime
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import sqlite3
import tempfile

from . import recovery317 as recovery, server_backup as backup
from . import storage3223 as store
from .alarm316 import private_folder
from .common import AppError, SITES, now
from .db import pw_hash, checkpw
from restore import lock_database

STALE_SECONDS = 1800
MARKER = 'notfall.318.freigabe'
MESSAGES = dict(recovery.MESSAGES, **{
    'NOTFALL_READY': 'Beide Standorte gestartet. Stand, offene Vorgänge und Ziel vor der Freigabe prüfen.',
    'NOTFALL_REVIEW': 'Archiv älter als 30 Minuten oder Rückfall. Fehlende Änderungen vor dem Wechsel klären.',
    'NOTFALL_CONFIRM': 'Freigabenummer stimmt nicht mehr. Die Probe erneut ausführen und prüfen.',
    'NOTFALL_OFFLINE': 'Alten Server und Aufsicht abschalten und den Stillstand ausdrücklich bestätigen.',
    'NOTFALL_RISK': 'Warnung prüfen und den älteren oder unsicheren Stand ausdrücklich bestätigen.',
    'NOTFALL_PASSWORD': 'Neues, eigenes Kennwort mit 10 bis 200 Zeichen wählen und wiederholen.',
    'NOTFALL_PARTIAL': 'Ziel unvollständig. Gesperrt lassen und neuen Zielnamen wählen.',
    'NOTFALL_CREATED': 'Neuer Ersatzbestand und erste Sicherung geprüft. Nur den Ersatzserver einrichten.',
    'NOTFALL_ACCOUNT': 'Leitungszugang, Standort und gesperrtes Konto im Ersatzbestand prüfen.',
    'NOTFALL_RENEWED': 'Ein Konto mit neuem Kennwort freigegeben. Neue Sicherung nach Neustart prüfen.',
})


class Stop(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(MESSAGES[code])


def need(ok, code):
    if not ok:
        raise Stop(code)


def _error(exc):
    if isinstance(exc, (Stop, backup.BackupError, recovery.Problem)):
        return exc.code
    if isinstance(exc, AppError) and exc.code == 'START_BUSY':
        return 'BACKUP_BUSY'
    return 'BACKUP_IO'


@contextmanager
def _offline(root):
    """Sperrreihenfolge wie beim beaufsichtigten Start. Keine Quell-DB öffnen."""
    ident = recovery._identity(root)
    with ExitStack() as locks:
        for name in ('zentrale318','betrieb','bestand','rueckspiel317','zweitkopie317'):
            base = root/name
            guard = root/(name+'.run')
            need(recovery._direct(base) and recovery._direct(guard)
                 and (not guard.exists() or (guard.is_file() and guard.stat().st_nlink == 1)), 'BACKUP_IO')
            locks.enter_context(lock_database(base))
        live = root/'laufend.json'
        need(not live.exists() and not live.is_symlink(), 'NOTFALL_OFFLINE')
        need(recovery._identity(root) == ident, 'BACKUP_PROFILE')
        yield ident


def _counts(db):
    result = {}
    for site in SITES:
        def count(sql, value=site):
            return db.execute('SELECT COUNT(*) FROM '+sql,(value,)).fetchone()[0]
        result[site] = dict(
            members=count('members WHERE site=?'),
            cases=count('meta WHERE key GLOB ?', store.prefix(store.REMOTE,site)+"live.*"),
            contacts=count('access_events WHERE site=? AND pending=1'),
            payments=count("""fin_attempts a JOIN fin_invoices i ON i.id=a.invoice_id
                               WHERE i.site=? AND a.status IN ('pending','unknown')"""))
    return result


def _renewed(new, previous):
    need(type(new) is str and 10 <= len(new) <= 200 and new.strip() and
         not checkpw(new, previous), 'NOTFALL_PASSWORD')
    return pw_hash(new)


def _secure(folder, ident, password, stamp):
    """Nur die Ersatzkopie ändern. Die Profilkennung gehört zur Zahlungsreferenz."""
    recovery._offline(folder, ident)
    with closing(sqlite3.connect(folder/'manager.sqlite3')) as db:
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA secure_delete=ON')
        with db:
            admin = db.execute("""SELECT password_hash FROM users WHERE login='admin'
                         AND role='admin' AND site='*' AND demo=0 AND member_id IS NULL""").fetchone()
            need(admin, 'BACKUP_PROFILE')
            new_hash = _renewed(password, admin[0])
            db.execute("UPDATE users SET enabled=0, password_hash='', version=version+1")
            db.execute("UPDATE users SET enabled=1, password_hash=? WHERE login='admin'",(new_hash,))
            db.execute("UPDATE ai_keys SET digest=NULL")
            # Firmenfitness-Konten erst nach erneuter Zuordnung verwenden.
            db.execute("DELETE FROM access_links")
            db.execute("INSERT OR REPLACE INTO meta(key,value) VALUES(?,?)",(MARKER,stamp))
            for site in SITES:
                db.execute("""INSERT INTO audit(created,site,actor,action,detail)
                             VALUES(?,?,'offline','Notfallwechsel',?)""",
                           (now(),site,'Stand '+stamp+'. Kennwörter erneuern und Zugänge einzeln prüfen.'))
        db.execute("VACUUM")
        backup._inspect(db)
        need(not db.execute("""SELECT 1 FROM users WHERE login<>'admin'
                                AND (enabled IS NOT 0 OR password_hash<>'')""").fetchone(), 'BACKUP_REVOKE')
        return _counts(db), db.execute('SELECT COUNT(*) FROM users WHERE enabled=0').fetchone()[0]


def _select(tmp, vault, key, ident, password, result):
    image = tmp/'archiv.studioarchiv'
    choices, warning = recovery._candidates(vault,key,ident,image,result)
    base = tmp/'Ersatz'
    for stamp, _, digest, source in choices:
        try:
            need(recovery._materialize(source,image)==digest,'BACKUP_INVALID')
            base.mkdir(mode=0o700)
            backup.restore_backup(image,base/'bestand',key)
            sites, disabled = _secure(base/'bestand',ident,password,stamp)
            # Der Tageslauf darf nur die Wegwerfkopie verändern.
            with tempfile.TemporaryDirectory(dir=tmp) as rehearsal:
                trial = Path(rehearsal)
                shutil.copytree(base/'bestand',trial/'bestand')
                recovery._start(trial,ident)
        except (recovery.Problem, backup.BackupError, Stop) as exc:
            if exc.code not in ('BACKUP_START','BACKUP_EMPTY','BACKUP_INVALID','BACKUP_PROFILE'):
                raise
            result['rejected'] += 1
            if result['checked']==result['rejected']:
                raise
            if base.exists():
                shutil.rmtree(base)
            warning = True
            continue
        finally:
            image.unlink(missing_ok=True)
        age = (datetime.fromisoformat(now()[:-1])-datetime.fromisoformat(stamp[:-1])).total_seconds()
        need(age>=0,'BACKUP_PROFILE')
        result.update(createdAt=stamp, sites=sites, disabled=disabled, fallback=warning,
                      stale=age>STALE_SECONDS, ready=True)
        return base, digest
    raise Stop('BACKUP_EMPTY')


def _reference(root, vault, key, target, ident, digest, result):
    # Die Freigabe gilt für die gewählte Sicherung, Ziel und tatsächlich geprüfte Warnungen.
    # Sie ersetzt weder die Zugriffskontrolle auf die Ordner noch die persönliche Entscheidung.
    fields = ['ShapeMyGym / Notfall 3.18', ident, digest.hex(), result['fallback'], result['stale'],
              result['checked'], result['rejected'], result['createdAt'],
              *(str(p.resolve()) for p in (root, vault, key, target))]
    return hashlib.sha256(json.dumps(fields,ensure_ascii=True).encode('ascii')).hexdigest()[:20].upper()


def _seal(base, ident, old_key):
    # Die Initialkopie wird vor Veröffentlichung mit dem neuen Schlüssel geprüft.
    vault = base/'sicherungen'
    vault.mkdir(mode=0o700)
    key = base/'server.key'
    backup.create_key(key)
    need(not hmac.compare_digest(backup._key(old_key),backup._key(key)),'BACKUP_KEY')
    path = vault/'Notfall-318.studioarchiv'
    backup.create_backup(base/'bestand',path,key)
    with ExitStack() as stack:
        _, (db, _) = backup._read_archive(path,key,stack)
        recovery._check_profile(db,ident)
        need(db.execute("SELECT COUNT(*) FROM users WHERE enabled=1").fetchone()==(1,),'BACKUP_REVOKE')
    return path.name


def _publish(base, target, ident, name):
    """Ziel exklusiv reservieren. Datenbanken erst am Ende gemeinsam bereitstellen."""
    try:
        target.mkdir(mode=0o700)
    except FileExistsError:
        raise Stop('BACKUP_EXISTS') from None
    try:
        with _locks_for_new(target):
            backup._publish(target/'profil.id',ident.encode('ascii'))
            backup._publish(target/'sicherung.aktiv',b'true')
            (target/'sicherungen').mkdir(mode=0o700)
            for relative in (Path('server.key'),Path('sicherungen')/name):
                os.link(base/relative,target/relative)
                (base/relative).unlink()
            backup._sync_dir(target/'sicherungen')
            backup._sync_dir(target)
            need(not (target/'bestand').exists() and not (target/'bestand').is_symlink(),'BACKUP_EXISTS')
            (base/'bestand').rename(target/'bestand')
            backup._sync_dir(target)
            backup._sync_dir(target.parent)
    except (OSError,ValueError,Stop,backup.BackupError):
        raise Stop('NOTFALL_PARTIAL') from None


@contextmanager
def _locks_for_new(target):
    with lock_database(target/'zentrale318'),lock_database(target/'betrieb'),lock_database(target/'bestand'):
        yield


def run(root, *, target, vault=None, key=None, confirm=None, password=None,
        offline=False, accept_risk=False):
    """Ohne Freigabenummer wird ausschließlich die Wegwerfprobe ausgeführt."""
    result = dict(ok=False,code='BACKUP_IO',ready=False,promoted=False,reference=None,createdAt=None,
                  checked=0,rejected=0,stale=False,fallback=False,sites={},disabled=None)
    try:
        root, target = Path(root).absolute(), Path(target).absolute()
        need((key is None)==(vault is None),'BACKUP_KEY')
        vault = root/'sicherungen' if vault is None else Path(vault).absolute()
        key = root/'server.key' if key is None else Path(key).absolute()
        recovery._prepare_target(target,root,vault)
        need(target.name not in ('.','..') and not (target.parent/'profil.id').exists(),'BACKUP_TARGET')
        need(recovery._direct(key) and not key.resolve().is_relative_to(vault.resolve()),'BACKUP_KEY')
        need(recovery._direct(vault),'BACKUP_IO')
        private_folder(vault)
        if confirm is not None:
            need(offline is True, 'NOTFALL_OFFLINE')
            need(type(confirm) is str and re.fullmatch('[A-F0-9]{20}',confirm),'NOTFALL_CONFIRM')
            need(type(password) is str and 10<=len(password)<=200, 'NOTFALL_PASSWORD')
        else:
            need(password is None and not accept_risk, 'NOTFALL_CONFIRM')
        with _offline(root) as ident:
            backup.check_key(key)
            with tempfile.TemporaryDirectory(prefix='.notfall318-',dir=target.parent) as tmp:
                base, digest = _select(Path(tmp),vault,key,ident,
                                       password if confirm else secrets.token_urlsafe(27),result)
                reference = _reference(root,vault,key,target,ident,digest,result)
                warning = result['stale'] or result['fallback']
                if confirm is None:
                    result.update(ok=True, reference=reference, code='NOTFALL_REVIEW' if warning else 'NOTFALL_READY')
                    return result
                need(hmac.compare_digest(reference,confirm), 'NOTFALL_CONFIRM')
                need(not warning or accept_risk is True,'NOTFALL_RISK')
                filename = _seal(base,ident,key)
                need(recovery._identity(root)==ident,'BACKUP_PROFILE')
                _publish(base,target,ident,filename)
                result.update(ok=True,promoted=True,code='NOTFALL_CREATED',reference=reference)
    except (Stop, recovery.Problem, backup.BackupError, OSError, ValueError, TypeError,
            sqlite3.Error, RuntimeError, MemoryError) as exc:
        result.update(code=_error(exc))
    return result


def renew_account(root, *, site, login, admin_password, password):
    """Einzelne gesperrte Altkonten nach Leitungsprüfung nur im Ersatzbestand erneuern."""
    try:
        root = Path(root).absolute()
        need(site in SITES and type(login) is str and re.fullmatch('[a-z0-9._-]{3,48}',login)
             and login!='admin','NOTFALL_ACCOUNT')
        with _offline(root) as ident:
            folder = root/'bestand'
            for file in backup._FILES:
                path = folder/file
                need(recovery._direct(path) and path.is_file() and path.stat().st_nlink==1,'BACKUP_PROFILE')
            private_folder(folder)
            with closing(sqlite3.connect((folder/'manager.sqlite3').as_uri()+'?mode=rw',uri=True)) as db:
                db.execute('PRAGMA trusted_schema=OFF')
                backup._inspect(db)
                recovery._check_profile(db,ident)
                with db:
                    db.execute('BEGIN IMMEDIATE')
                    admin=db.execute("""SELECT password_hash FROM users WHERE login='admin' AND enabled=1
                                        AND demo=0 AND role='admin' AND site='*'""").fetchone()
                    need(admin and checkpw(admin_password,admin[0]) and db.execute(
                        "SELECT 1 FROM meta WHERE key=?", (MARKER,)).fetchone(),'NOTFALL_ACCOUNT')
                    need(password!=admin_password,'NOTFALL_PASSWORD')
                    new_hash = _renewed(password,'')
                    updated = db.execute("""UPDATE users SET password_hash=?, enabled=1, version=version+1
                        WHERE login=? AND enabled=0 AND password_hash='' AND demo=0
                        AND ((site=? AND role IN ('service','finance','tech','member'))
                        OR (site='*' AND role='admin'))""",(new_hash,login,site))
                    need(updated.rowcount==1,'NOTFALL_ACCOUNT')
                    db.execute("""INSERT INTO audit(created,site,actor,action,detail)
                                VALUES(?,?,'admin','Notfallfreigabe','Ein gesperrtes Konto neu eingerichtet.')""",
                               (now(),site))
        return dict(ok=True,code='NOTFALL_RENEWED')
    except (Stop, recovery.Problem, backup.BackupError, OSError, ValueError, TypeError,
            sqlite3.Error, RuntimeError) as exc:
        return dict(ok=False,code=_error(exc))
