"""Verwaltung der lokalen Startkonfiguration. Keine Fernsteuerung und keine frei wählbaren Pfade im Browser."""
from contextlib import ExitStack
from datetime import datetime
import os
import errno
from pathlib import Path
import re
import secrets
import shutil
import socket
import time

from . import archiv317, server_backup
from .common import ensure, AppError, strict_json, TZ
from .alarm316 import private_folder, private_file
from .betriebsschutz331 import private_directory
from restore import lock_database

ROOT=Path(__file__).resolve().parents[1]
DEFAULT=ROOT/'daten'/'Zentrale318'
DEVICES=ROOT/'daten'/'Geraete318'
CONFIG='zentrale318.json'
SIGNAL='dienst318.json'
LOCAL='127.0.0.1'
DEFAULTS=dict(bind=LOCAL,peers=[],team=18736,monitor=18737,maintenance=False)
MIN_FREE=256*1024*1024


def directory(path,create=False):
    path=Path(path).absolute()
    ensure(not any(p.is_symlink() or getattr(p,'is_junction',lambda:False)() for p in (path,*path.parents)),
           'Privaten Ordner ohne Verknüpfungen verwenden.')
    if create:private_directory(path)
    private_folder(path)
    return path


def validate(data):
    from .netz318 import validate as validate_net
    ensure(type(data) is dict and data.keys()==DEFAULTS.keys(),'Startkonfiguration vollständig ausfüllen.')
    ensure(type(data['maintenance']) is bool and type(data['peers']) is list and
           type(data['bind']) is str and all(type(p) is str for p in data['peers']),'Adressliste prüfen.')
    bind,peers=validate_net(data['bind'],data['peers'])
    ensure(bind!=LOCAL or not peers,'Lokales Profil ohne Freigabeliste einrichten.')
    t,m=data['team'],data['monitor']
    ensure(all(type(p) is int and 1024<=p<=65535 for p in (t,m)),'Ports zwischen 1024 und 65535 eintragen.')
    ensure(t!=m,'Team und Kontrollstelle benötigen unterschiedliche Ports.')
    return dict(bind=bind,peers=list(peers),team=t,monitor=m,maintenance=data['maintenance'])


def load(root,optional=False):
    path=root/CONFIG
    if optional and not path.exists() and not path.is_symlink():return None
    ensure(path.is_file(),'Zuerst die Einrichtung mit Starter 49 abschließen.')
    rec=strict_json(private_file(path,4096))
    ensure(type(rec) is dict and rec.keys()=={'value','revision'} and
           type(rec['revision']) is str and re.fullmatch('[a-f0-9]{24}',rec['revision']),
           'Einstellungen beschädigt. Kopie prüfen.')
    return dict(value=validate(rec['value']),revision=rec['revision'])


def preflight(root,settings):
    value=validate(settings)
    directory(root)
    ensure(server_backup.available(),'Verschlüsselte Sicherung nicht verfügbar. Laufzeit prüfen.')
    free=shutil.disk_usage(root).free
    ensure(free>=MIN_FREE,'Für die Einrichtung mindestens 256 MiB Speicher freimachen.')
    with ExitStack() as stack:
        for port in (value['team'],value['monitor']):
            sock=stack.enter_context(socket.socket(socket.AF_INET,socket.SOCK_STREAM))
            if os.name=='nt':sock.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
            else:sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            try:sock.bind((value['bind'],port))
            except OSError as exc:
                busy=exc.errno in (errno.EADDRINUSE,errno.EADDRNOTAVAIL,errno.ENETDOWN) or getattr(exc,'winerror',None) in (10048,10049,10050)
                raise AppError('Adresse ist hier nicht verfügbar oder Port '+str(port)+' ist belegt.',
                               code='START_BUSY' if busy else 'RULE') from None
    return dict(freeMiB=free//1048576,network=value['bind']!=LOCAL,allowed=len(value['peers']))


def save(root,data,revision,confirm=False):
    from .erneuerung318 import ensure_profiles
    value=validate(data)
    ensure(value['bind']==LOCAL or confirm is True,'Freigabe für die ausgewählten Gegenstellen bestätigen.')
    root=directory(root,True)
    with lock_database(root/'zentrale318'):
        current=load(root,True)
        ensure(revision==(current['revision'] if current else None),
               'Einstellungen wurden zwischenzeitlich geändert. Erneut laden.',status=409)
        preflight(root,value)
        ensure_profiles(root)
        result=dict(value=value,revision=secrets.token_hex(12))
        with lock_database(root/'austausch318'):
            ensure(not (root/'vormerkung320.json').exists(),'Zuerst den vorbereiteten Profilwechsel abschließen oder verwerfen.')
            archiv317.write_report(root/CONFIG,result)
        return result


def redacted(root):
    """Schnelle Statusanzeige ohne Schlüssel, Pfade, Gerätebezeichner oder Netzwerkadressen."""
    if not (root/CONFIG).exists():return None
    try:
        info=strict_json(private_file(root/SIGNAL,2048))
        ensure(type(info) is dict and type(info['at']) is int and 0<=time.time()-info['at']<24)
        for k in ('lan','maintenance','due','renewed'):ensure(type(info[k]) is bool)
        ensure(type(info['peers']) is int and 0<=info['peers']<=8)
        expires=info['expiresAt']
        ensure(type(expires) is str and len(expires)<=32 and datetime.fromisoformat(expires.replace('Z','+00:00')).tzinfo)
        ensure(type(info['daysLeft']) is int and -1<=info['daysLeft']<=31)
        return dict(active=True,prepared=(root/'vormerkung320.json').exists(),**{k:info[k] for k in ('lan','maintenance','due','renewed','peers','expiresAt','daysLeft')})
    except (ValueError,TypeError,KeyError,OSError,RecursionError):return dict(active=False)


def announce(root,value,certificates,renewed):
    info=dict(at=int(time.time()),lan=value['bind']!=LOCAL,peers=len(value['peers']),
              maintenance=value['maintenance'],due=certificates['due'],renewed=bool(renewed),
              expiresAt=certificates['expiresAt'],daysLeft=certificates['daysLeft'])
    archiv317.write_report(root/SIGNAL,info)


def scheduled(settings,certificates,when):
    # Berliner Wartungsfenster. Ohne ausdrückliche Wahl nur beim nächsten geplanten Start wechseln.
    local=when.astimezone(TZ)
    return settings['maintenance'] and not certificates.get('prepared') and certificates['state']=='due' and local.hour==3 and local.minute<15
