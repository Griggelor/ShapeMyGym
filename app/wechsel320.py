"""Vorabverteilung ohne zweite aktive CA. Nur der bestätigte Umstieg öffnet das Wechseljournal."""
import hashlib
import json
import os
import re
import secrets
import shutil
import time

from . import erneuerung318 as cert, zentrale318 as center
from .alarm316 import private_file, private_folder
from .common import AppError, ensure, strict_json
from restore import lock_database

MARK='vormerkung320.json'
PREFIX='.vorgemerkt320-'
MAX_HOURS=72
INVALID='Vormerkung und Zertifikate prüfen. Keine Dateien von Hand austauschen.'
CLOSED='Übernahmefrist beendet. Vormerkung verwerfen und neue Profile vorbereiten.'
MISMATCH='Der Stand der Zentrale hat sich geändert. Erneut prüfen.'


def _now():
    return int(time.time())


def _digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def _pending(root):
    if not cert._direct(root/MARK):return None
    data=strict_json(private_file(root/MARK,4096))
    ensure(type(data) is dict and data.keys()=={'id','revision','settings','created','until','old','new','digest'},INVALID)
    digest=data.pop('digest')
    ensure(_digest(data)==digest and type(data['id']) is str and re.fullmatch('[a-f0-9]{24}',data['id'])
           and type(data['revision']) is str and re.fullmatch('[a-f0-9]{24}',data['revision'])
           and type(data['settings']) is str and re.fullmatch('[a-f0-9]{64}',data['settings']),INVALID)
    old=cert._validate(data['old'])
    ensure(type(data['created']) is int and type(data['until']) is int and
           0<data['created']<data['until']<=data['created']+MAX_HOURS*3600 and
           data['until']<=min(row['expires'] for row in old.values()),INVALID)
    if data['new'] is not None:
        new=cert._validate(data['new'])
        ensure(not {r['ca'] for r in old.values()} & {r['ca'] for r in new.values()} and
               all(row['expires']>data['until'] for row in new.values()),INVALID)
    return data


def _save(root,data):
    cert._write(root/MARK,dict(data,digest=_digest(data)))


def _matches(root,data):
    config=center.load(root)
    return config['revision']==data['revision'] and _digest(config['value'])==data['settings']


def _stage(root,data):
    path=root/(PREFIX+data['id'])
    if cert._direct(path):private_folder(path)
    return path


def _report(data,state):
    return dict(state=state,id=data['id'],created=data['created'],until=data['until'],
                generation=cert._summary(data['new'])['generation'] if data['new'] else None)


def status(root):
    """Lesend, auch vor der Ersteinrichtung. Keine privaten Pfade oder Gerätekennungen."""
    try:
        root=cert._root(root)
        data=_pending(root)
        if not data:return dict(state='none')
        if cert._direct(root/cert.JOURNAL):return _report(data,'recovery')
        if not data['new']:return _report(data,'unfinished')
        if cert._marker(root)==data['new']:return _report(data,'committed')
        if _now()>=data['until']:return _report(data,'expired')
        if (_now()<data['created'] or not _matches(root,data) or cert._marker(root)!=data['old'] or
                cert._read(_stage(root,data))!=data['new']):return _report(data,'changed')
        return _report(data,'prepared')
    except Exception:
        return dict(state='invalid')


def _ready(root,data,ref):
    ensure(data and data['id']==ref and data['new'] and not cert._direct(root/cert.JOURNAL),MISMATCH)
    ensure(_matches(root,data) and cert._marker(root)==data['old'] and cert._read(root)==data['old'],MISMATCH)
    ensure(data['created']<=_now(),'Rechnerzeit der Zentrale prüfen.')
    ensure(_now()<data['until'],CLOSED)
    stage=_stage(root,data)
    try:
        # Zuerst auf Unversehrtheit prüfen, bevor die Laufzeit Schlüsseldateien öffnet.
        for name,count in cert.SETS.items():
            ensure(cert._digest(stage/name,count)==data['new'][name]['digest'],INVALID)
        ensure(cert._read(stage)==data['new'],INVALID)
    except (OSError,ValueError,TypeError):
        raise AppError(INVALID,code='CERT_PROFILE') from None
    return stage


def prepare(root,hours=24,revision=None):
    """Darf bei laufender Zentrale lediglich in den privaten Zwischenordner schreiben."""
    root=center.directory(root)
    ensure(type(hours) is int and 1<=hours<=MAX_HOURS,'Für den Wechsel 1 bis 72 Stunden wählen.')
    with lock_database(root/'austausch318'):
        config=center.load(root)
        ensure(revision is None or config['revision']==revision,MISMATCH)
        ensure(not cert._direct(root/cert.JOURNAL),'Erst den begonnenen Wechsel abschließen.')
        data=_pending(root)
        if data:
            _ready(root,data,data['id'])
            deadline=min(data['created']+hours*3600,min(row['expires'] for row in data['old'].values()))
            ensure(data['until']==deadline,'Bereits mit anderer Frist vorgemerkt. Den aktuellen Stand prüfen.',status=409)
            return dict(_report(data,'prepared'),repeat=True)
        old=cert._read(root)
        ensure(old and cert._marker(root)==old,INVALID)
        stamp=_now()
        deadline=min(stamp+hours*3600,min(row['expires'] for row in old.values()))
        ensure(deadline>stamp,'Satz abgelaufen. Einen regulären Wechsel nach dem Stopp durchführen.')
        data=dict(id=secrets.token_hex(12),revision=config['revision'],settings=_digest(config['value']),
                  created=stamp,until=deadline,old=old,new=None)
        stage=_stage(root,data)
        ensure(not stage.exists(),INVALID)
        _save(root,data)
        try:
            stage.mkdir(mode=0o700)
            for name,count in cert.SETS.items():
                dest=stage/name
                cert.create(dest,number=count,days=14)
                if os.name!='nt':dest.chmod(0o700)
            data['new']=cert._read(stage,flush=True)
            ensure(data['new'] and all(row['expires']>deadline for row in data['new'].values())
                   and not {r['ca'] for r in old.values()} & {r['ca'] for r in data['new'].values()},INVALID)
            cert._sync(stage)
            _ready(root,data,data['id'])
            _save(root,data)
        except Exception:
            _discard(root,data)
            raise
        return dict(_report(data,'prepared'),repeat=False)


def _discard(root,data):
    stage=_stage(root,data)
    if stage.exists():
        ensure({p.name for p in stage.iterdir()}<=set(cert.SETS),INVALID)
        shutil.rmtree(stage)
    (root/MARK).unlink()
    cert._sync(root)


def cancel(root,ref):
    root=center.directory(root)
    with lock_database(root/'austausch318'):
        data=_pending(root)
        ensure(data and data['id']==ref and not cert._direct(root/cert.JOURNAL)
               and cert._marker(root)==data['old'],MISMATCH)
        _discard(root,data)
        return dict(state='cancelled')


def source(root,ref,folder,label):
    """Nur innerhalb der Ausgabesperre von geraet318.export verwenden."""
    from .team316 import fingerprint
    data=_pending(root)
    stage=_ready(root,data,ref)
    before=root/folder
    change=dict(id=data['id'],generation=cert._summary(data['new'])['generation'],
                created=data['created'],until=data['until'],
                previous=fingerprint(before/label/'station.crt'),
                previousPin=fingerprint(before/'Server'/'station.crt'),
                nextPin=fingerprint(stage/folder/'Server'/'station.crt'))
    return stage,change


def accepts(root,ref):
    # Die Zeit der Zentrale ist maßgeblich, auch wenn die Geräteuhr zurückliegt.
    try:
        info=strict_json(private_file(root/cert.ACTIVE,4096))['change']
        return info['id']==ref and info['created']<=_now()<info['until']
    except (OSError,ValueError,TypeError,KeyError):
        return False


def commit(root,ref):
    root=center.directory(root)
    ensure(type(ref) is str and re.fullmatch('[a-f0-9]{24}',ref),MISMATCH)
    with lock_database(root/'zentrale318'):
        return cert.ensure_profiles(root,confirm=ref)


def resolve(root,old,*,force,confirm):
    """Nur unter allen Dienstsperren. Rückgabe None erlaubt den bisherigen Normalstart."""
    data=_pending(root)
    if data and data['new'] and old==data['new']:
        # Der Wechsel war bereits im Journal verbindlich. Lediglich der Vermerk fehlt noch.
        _discard(root,data)
        data=None
    if confirm is not None:
        ensure(type(confirm) is str and re.fullmatch('[a-f0-9]{24}',confirm),MISMATCH)
        if not data:
            marker=strict_json(private_file(root/cert.ACTIVE,4096))
            ensure(marker.get('change',{}).get('id')==confirm and old and
                   min(v['expires'] for v in old.values())>_now(),MISMATCH)
            return False
        stage=_ready(root,data,confirm)
        plan=dict(stage=stage.name,old=old,new=data['new'])
        ensure(_now()<data['until'],CLOSED)
        cert._write(root/cert.JOURNAL,plan)
        cert._finish(root,plan)
        _discard(root,data)
        return True
    if data:
        ensure(data['old']==old,MISMATCH)
        if force:
            # Bei Verlust auch vorverteilte Geräteprofile unwiderruflich aus dem Plan nehmen.
            _discard(root,data)
            return None
        ensure(min(row['expires'] for row in old.values())>_now(),
               'Der aktive Satz ist abgelaufen. Vormerkung prüfen und Wechsel neu durchführen.')
        return False
    return None
