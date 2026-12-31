"""Verifizierte Zweitkopien in einen vorab zugeordneten privaten Ordner. Keine Löschfunktion."""
from contextlib import ExitStack
from datetime import datetime, timezone, timedelta
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import tempfile

from . import server_backup as backup
from .alarm316 import private_file, private_folder
from .betriebsschutz331 import replace_status
from .common import TZ, ensure, now, strict_json
from restore import lock_database

TAG='ziel317.id'
INFO='archiv317.json'
MIN_FREE=64*1024*1024
UTC=r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ'


def write_report(dest,report):
    private_folder(dest.parent)
    ensure(not dest.is_symlink(),'Statusdatei prüfen.')
    with tempfile.NamedTemporaryFile(dir=dest.parent,delete=False) as t:
        temp=Path(t.name)
        try:
            t.write(json.dumps(report,ensure_ascii=True,allow_nan=False).encode('ascii'))
            t.flush()
            os.fsync(t.fileno())
            t.close()
            replace_status(temp,dest)
        finally:temp.unlink(missing_ok=True)


def identity(root):
    private_folder(root)
    file=root/'profil.id'
    ensure(file.is_file() and not file.is_symlink() and file.stat().st_size==16,'Profilkennung fehlt.')
    value=file.read_text('ascii')
    ensure(re.fullmatch('[a-f0-9]{16}',value),'Profilkennung prüfen.')
    return value


def folders(root,target):
    root, target=Path(root).absolute(),Path(target).absolute()
    for folder in (root,target):
        private_folder(folder)
        ensure(not any(p.is_symlink() or getattr(p,'is_junction',lambda:False)()
                       for p in (folder,*folder.parents)),'Nur direkte Ordner verwenden.')
    r,t=root.resolve(),target.resolve()
    ensure(not r.is_relative_to(t) and not t.is_relative_to(r) and not r.samefile(t),
           'Eigenes Verzeichnis außerhalb des Serverordners wählen.')
    return r,t


def bind(root,target):
    root,target=folders(root,target)
    identity(root)
    with lock_database(root/'zweitkopie317'):
        ensure(not any(target.iterdir()),'Das neue Zweitziel muss leer sein.')
        ensure(not (root/TAG).exists() and not (root/TAG).is_symlink(),'Es gibt bereits ein zugeordnetes Ziel.')
        tag=secrets.token_hex(32).encode('ascii')
        # Eine fehlende Zielmarke wird im Kopierbetrieb niemals neu erzeugt.
        backup._publish(target/TAG,tag)
        backup._publish(root/TAG,tag)


def check_binding(root,target):
    a=private_file(root/TAG,64)
    b=private_file(target/TAG,64)
    ensure(re.fullmatch(b'[0-9a-f]{64}',a) and hmac.compare_digest(a,b),'Zweitziel stimmt nicht überein.')


def retention(stamps,at):
    """Alle der letzten 24 h, danach Tages- und Wochenstände nach Berliner Datum."""
    keep={0,1}.intersection(range(len(stamps)))
    groups=set()
    for i,stamp in enumerate(sorted(stamps,reverse=True)):
        local=stamp.astimezone(TZ)
        age=(at.astimezone(TZ).date()-local.date()).days
        if at-stamp<=timedelta(days=1):group=('recent',i)
        elif age<=30:group=('day',local.date())
        elif age<=84:group=('week',local.isocalendar()[:2])
        else:continue
        if group not in groups:keep.add(i)
        groups.add(group)
    # Unabhängig vom Alter die zwei jüngsten Stände als Mindestbestand vorschlagen.
    return len(keep)


def inventory(root):
    folder=root/'sicherungen'
    private_folder(folder)
    return sorted(p for p in folder.iterdir() if backup.is_archive(p))


class EmptyArchive(Exception):
    pass


def inspect(path,key,profile):
    with ExitStack() as stack:
        info,(db,_)=backup._read_archive(path,key,stack)
        row=db.execute("SELECT value FROM meta WHERE key='profile.instance'").fetchone()
        ensure(row and row[0]==profile,'Fremdes Profil.')
        if not db.execute("SELECT 1 FROM users WHERE role='admin' AND enabled=1 AND demo=0 AND site='*' AND length(password_hash)>0").fetchone():
            raise EmptyArchive()
        return datetime.strptime(info['createdAt'],'%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)


def replicate(root,target):
    root=Path(root).absolute()
    private_folder(root)
    with lock_database(root/'zweitkopie317'):
        report=dict(ok=False,code='TARGET',at=now(),total=0,copied=0,unchanged=0,rejected=0,
                    empty=0,kept=0,bytes=0,latest=None,sameDevice=None,freeMiB=None)
        try:
            root,target=folders(root,target)
            check_binding(root,target)
            profile=identity(root)
            key=root/'server.key'
            files=inventory(root)
            report['total']=len(files)
            report['sameDevice']=root.stat().st_dev==target.stat().st_dev
            stamps=[]
            for src in reversed(files):
                try:
                    check_binding(root,target)
                    ensure(not src.is_symlink() and src.is_file() and src.stat().st_nlink==1,'Datei prüfen.')
                    raw=backup._input(src,backup._MAX_ARCHIVE,'BACKUP_INVALID')
                    dest=target/('Stand-'+hashlib.sha256(raw).hexdigest()+'.studioarchiv')
                    def verify(path):
                        check_binding(root,target)
                        stamp=inspect(path,key,profile)
                        ensure(stamp<=datetime.now(timezone.utc)+timedelta(seconds=30),'Rechnerzeit prüfen.')
                        return stamp
                    if dest.exists() or dest.is_symlink():
                        ensure(not dest.is_symlink() and dest.is_file() and dest.stat().st_nlink==1 and
                               backup._input(dest,backup._MAX_ARCHIVE,'BACKUP_INVALID')==raw,'Zielkonflikt.')
                        stamp=verify(dest)
                        report['unchanged']+=1
                    else:
                        if shutil.disk_usage(target).free < MIN_FREE+len(raw):
                            report['code']='SPACE'
                            break
                        # Erst nach der Entschlüsselungs- und Profilprüfung atomar veröffentlichen.
                        checked=[]
                        backup._publish(dest,raw,lambda tmp:checked.append(verify(tmp)))
                        stamp=checked[0]
                        report['copied']+=1
                    report['bytes']+=len(raw)
                    stamps.append(stamp)
                except EmptyArchive:report['empty']+=1
                except (ValueError,OSError,backup.BackupError):report['rejected']+=1
            check_binding(root,target)
            report['freeMiB']=shutil.disk_usage(target).free//1048576
            report['targetCount']=sum(1 for path in target.iterdir() if backup.is_archive(path))
            report['latest']=max(stamps).strftime('%Y-%m-%dT%H:%M:%SZ') if stamps else None
            report['kept']=retention(stamps,datetime.now(timezone.utc))
            if report['code']!='SPACE':
                code='REJECTED' if report['rejected'] else 'OK' if stamps else 'EMPTY'
                report.update(code=code,ok=code=='OK')
        except (ValueError,OSError,backup.BackupError):
            report.update(code='TARGET',ok=False)
        report['at']=now()
        write_report(root/INFO,report)
        return report


def status(root):
    try:
        v=strict_json(private_file(root/INFO,4096))
        if (type(v) is dict and v['code'] in ('OK','EMPTY','REJECTED','SPACE','TARGET')
            and v['ok'] is (v['code']=='OK') and re.fullmatch(UTC,v['at'])
            and (v['latest'] is None or re.fullmatch(UTC,v['latest']))
            and (v['sameDevice'] is None or type(v['sameDevice']) is bool)
            and (v['freeMiB'] is None or type(v['freeMiB']) is int)
            and all(type(v[k]) is int and v[k]>=0 for k in ('total','copied','unchanged','rejected','empty','kept','bytes'))):
            result={k:v[k] for k in ('code','ok','at','latest','sameDevice','freeMiB','total','copied','unchanged','rejected','empty','kept','bytes')}
            if 'targetCount' in v:
                if type(v['targetCount']) is not int or v['targetCount']<0:return None
                result['targetCount']=v['targetCount']
            return result
    except (OSError,ValueError,TypeError,KeyError):pass
    return None
