"""Ein Gerät pro Übergabedatei. Ausschließlich ein begrenztes Clientprofil, keine Benutzerfreigabe."""
import base64
from datetime import datetime, timezone
import json
import time
import http.client
from pathlib import Path
import re
import secrets
import tempfile

from . import netz318, team316, archiv317, server_backup
from .common import AppError, ensure, strict_json
from .alarm316 import private_file
from .zentrale318 import directory,load
from restore import lock_database

ROLES=('Team-01','Team-02','Kontrolle')
PARTS=('station.crt','station.key','ca.crt','server.sha256')
HEADER=b'ShapeMyGym-Geraet/1\0'
SIZE=49152
RECORD='geraet318.json'
NEXT='naechstes320.json'
BASE={'device','host','port','fingerprint','expiresAt','issued'}
PROFILE_ERROR='Vorgemerktes Profil und Gerätekennung prüfen.'


def _label(label):
    ensure(type(label) is str and label in ROLES,'Einen Teamplatz oder die Kontrollstelle wählen.')
    return label


def _encode(raw):
    return base64.urlsafe_b64encode(raw).decode('ascii').rstrip('=')


def _decode(text):
    ensure(type(text) is str and re.fullmatch('[a-zA-Z0-9_-]+',text),'Übergabeformat prüfen.')
    raw=base64.b64decode(text+'='*(-len(text)%4),altchars=b'-_',validate=True)
    ensure(_encode(raw)==text,'Übergabeformat prüfen.')
    return raw


def _validate(info,*,stored=False,history=False):
    ensure(type(info) is dict and (info.keys() in (BASE,BASE|{'change'}) or
           stored and info.keys()==BASE|{'activated'}))
    if 'activated' in info:
        entered=info['activated']
        ensure(type(entered) is dict and entered.keys()=={'id','pin'} and
               re.fullmatch('[a-f0-9]{24}',entered['id']) and re.fullmatch('[a-f0-9]{64}',entered['pin']),PROFILE_ERROR)
    if 'change' in info:
        plan=info['change']
        ensure(type(plan) is dict and plan.keys()=={'id','generation','previous','previousPin','nextPin','created','until'}
               and type(plan['id']) is str and re.fullmatch('[a-f0-9]{24}',plan['id'])
               and type(plan['generation']) is str and re.fullmatch('[a-f0-9]{16}',plan['generation'])
               and all(type(plan[k]) is str and re.fullmatch('[a-f0-9]{64}',plan[k])
                       for k in ('previous','previousPin','nextPin'))
               and plan['previous']!=info['fingerprint'] and plan['previousPin']!=plan['nextPin']
               and type(plan['created']) is int and type(plan['until']) is int and type(info['issued']) is int
               and 0<plan['created']<=info['issued']<plan['until']<=plan['created']+72*3600,PROFILE_ERROR)
        if not history:
            ensure(info['issued']<=int(time.time())<plan['until'],
                   'Übernahmefrist oder Rechnerzeit prüfen. Das bisherige Profil bleibt unverändert.')
    _label(info['device'])
    netz318.host(info['host'])
    ensure(type(info['port']) is int and 1024<=info['port']<=65535)
    ensure(type(info['fingerprint']) is str and re.fullmatch('[a-f0-9]{64}',info['fingerprint']))
    ensure(type(info['issued']) is int and 0<info['issued'] and (history or info['issued']<=int(time.time())+300),
           'Rechnerzeit am Gerät und an der Zentrale prüfen.')
    ensure(type(info['expiresAt']) is str and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ',info['expiresAt']),'Zertifikatslaufzeit prüfen.')
    expires=datetime.fromisoformat(info['expiresAt'].replace('Z','+00:00'))
    if 'change' in info:ensure(info['change']['until']<expires.timestamp(),PROFILE_ERROR)
    ensure(history or expires.timestamp()>time.time(),'Profil abgelaufen. Einen aktuellen Export anfordern.')
    return info


def export(root,label,*,prepared=None):
    from .erneuerung318 import inspect_profiles
    _label(label)
    root=directory(root)
    with lock_database(root/'austausch318'):
        settings=load(root)['value']
        metadata=inspect_profiles(root)
        ensure(metadata['state'] in ('ready','due'),'Zertifikate in der Zentrale prüfen.')
        control=label=='Kontrolle'
        folder='Pruefprofile' if control else 'Teamprofile'
        name='Team-01' if control else label
        source=root
        extra={}
        if prepared is not None:
            from .wechsel320 import source as planned
            source,change=planned(root,prepared,folder,name)
            extra['change']=change
            metadata=inspect_profiles(source)
        profile=directory(source/folder/name)
        port=settings['monitor' if control else 'team']
        files={name:(profile/name).read_text('ascii') for name in PARTS[:-1] if
               (profile/name).is_file() and not (profile/name).is_symlink() and (profile/name).stat().st_size<=8192}
        files['server.sha256']=team316.fingerprint(profile.parent/'Server'/'station.crt')
        ensure(files.keys()==set(PARTS))
        team316.context(profile,False)
        info=_validate(dict(device=label,host=settings['bind'],port=port,
                    fingerprint=team316.fingerprint(profile/'station.crt'),expiresAt=metadata['expiresAt'],
                    issued=int(time.time()),**extra))
        ensure(metadata['generation']==inspect_profiles(source)['generation'] and load(root)['value']==settings,
               'Zentrale wurde geändert. Bitte neu laden.')
        message=json.dumps(dict(version='shapemygym.device/2' if extra else 'shapemygym.device/1',info=info,files=files),ensure_ascii=True).encode('ascii')
        key,nonce=secrets.token_bytes(32),secrets.token_bytes(12)
        blob=HEADER+nonce+server_backup._cipher('seal',key,nonce,message)
        ensure(len(blob)<=SIZE)
        return dict(file=_encode(blob),code=_encode(key),info=info)


def unpack(file,code):
    try:
        ensure(type(file) is str and 32<=len(file)<=2*SIZE and type(code) is str and len(code)==43)
        blob=_decode(file)
        key=_decode(code)
        ensure(blob.startswith(HEADER) and len(HEADER)+28<len(blob)<=SIZE and len(key)==32)
        nonce=blob[len(HEADER):len(HEADER)+12]
        message=server_backup._cipher('open',key,nonce,blob[len(HEADER)+12:])
        data=strict_json(message)
        ensure(type(data) is dict and data.keys()=={'version','info','files'} and type(data['info']) is dict and
               data['version']==('shapemygym.device/2' if 'change' in data['info'] else 'shapemygym.device/1'))
        files=data['files']
        ensure(type(files) is dict and files.keys()==set(PARTS) and re.fullmatch('[a-f0-9]{64}',files['server.sha256']) and
               all(type(v) is str and v.isascii() and 0<len(v)<=8192 for v in files.values()))
    except (ValueError,TypeError,KeyError,AttributeError,RecursionError,server_backup.BackupError):
        raise AppError('Datei oder Übergabecode passt nicht. Originaldatei und Code prüfen.') from None
    return _validate(data['info']),files


def _record(base,label,file=RECORD,history=False):
    info=_validate(strict_json(private_file(base/file,2048)),stored=True,history=history)
    ensure(info['device']==label and (file==NEXT)==('change' in info),PROFILE_ERROR)
    return info


def _profile(base,info):
    path=directory(base/info['fingerprint'])
    pin=private_file(path/'server.sha256',64)
    ensure(re.fullmatch(b'[a-f0-9]{64}',pin),'Serverkennung fehlt.')
    if 'change' in info:ensure(info['change']['nextPin']==pin.decode('ascii'),PROFILE_ERROR)
    if 'activated' in info:ensure(info['activated']['pin']==pin.decode('ascii'),PROFILE_ERROR)
    team316.context(path,False)
    ensure(team316.fingerprint(path/'station.crt')==info['fingerprint'],'Gerätekennung prüfen.')
    return path


def current(folder,label):
    base=directory(folder)/_label(label)
    info=_record(directory(base),label)
    return info,_profile(base,info)


def _lineage(base,before,info):
    change=info['change']
    ensure(before and before['fingerprint']==change['previous'] and before['host']==info['host']
           and before['port']==info['port'],'Diese Übergabe gehört zu einem anderen Ausgangsprofil.')
    path=_profile(base,before)
    ensure(private_file(path/'server.sha256',64).decode('ascii')==change['previousPin'],PROFILE_ERROR)


def _probe(path,info):
    try:
        tls=team316.context(path,False)
        with netz318.connection(tls,info['port'],info['host'],timeout=4) as conn:
            headers={'Host':netz318.LOCAL+':'+str(info['port'])}
            if 'change' in info:headers['X-ShapeMyGym-Change']=info['change']['id']
            conn.request('HEAD','/v1/wechsel320',headers=headers)
            ensure(conn.getresponse().status==204,PROFILE_ERROR)
    except (OSError,http.client.HTTPException,ValueError):
        raise AppError('Neuer Dienst noch nicht bestätigt. Zentrale starten, Uhrzeit und Freigabe prüfen. '
                       'Die Zuordnung bleibt unverändert.') from None


def pending(folder):
    result=[]
    if Path(folder).exists():
        for label in ROLES:
            base=directory(folder)/label
            if (base/NEXT).exists():
                try:
                    info=_record(directory(base),label,NEXT,True)
                    plan=info['change']
                    result.append(dict(device=label,id=plan['id'],generation=plan['generation'],
                                       fingerprint=info['fingerprint'],until=plan['until'],
                                       expired=time.time()>=plan['until']))
                except (ValueError,OSError,KeyError,TypeError,AttributeError):
                    result.append(dict(device=label,invalid=True))
    return result


def finish(folder,label,ref,*,discard=False):
    from .erneuerung318 import _sync
    ensure(type(ref) is str and re.fullmatch('[a-f0-9]{24}',ref) and type(discard) is bool,PROFILE_ERROR)
    folder=directory(folder)
    with lock_database(folder/'geraete318'):
        base=directory(folder/_label(label))
        before=_record(base,label,history=True)
        if not (base/NEXT).exists():
            ensure(not discard and before.get('activated',{}).get('id')==ref and ref,PROFILE_ERROR)
            current(folder,label)
            return dict(repeat=True,device=label)
        info=_record(base,label,NEXT,True)
        ensure(info['change']['id']==ref,PROFILE_ERROR)
        done=before.get('activated',{}).get('id')==ref
        if not discard and not done:
            _validate(info)
            _lineage(base,before,info)
            path=_profile(base,info)
            _probe(path,info)
            _validate(info)  # Eine während der Verbindung abgelaufene Frist zählt bereits.
            changed=info.pop('change')
            info['activated']=dict(id=ref,pin=changed['nextPin'])
            archiv317.write_report(base/RECORD,info)
            _sync(base)
        if done:current(folder,label)
        (base/NEXT).unlink()
        _sync(base)
        return dict(repeat=done,device=label,discarded=discard and not done)


def inventory(folder):
    devices=[]
    if Path(folder).exists():
        folder=directory(folder)
        for label in ROLES:
            if (Path(folder)/label/RECORD).exists():
                try:devices.append(current(folder,label)[0])
                except (ValueError,OSError,KeyError,TypeError,AttributeError):
                    devices.append(dict(device=label,invalid=True))
    return devices


def install(folder,file,code,expected,replace=False):
    info,files=unpack(file,code)
    label=info['device']
    ensure(label==_label(expected) and type(replace) is bool,'Falscher Gerätetyp. Zuordnung prüfen.')
    folder=directory(folder,True)
    with lock_database(folder/'geraete318'):
        base=directory(folder/label,True)
        path=base/info['fingerprint']
        before=_record(base,label,history=True) if (base/RECORD).exists() else None
        planned='change' in info
        if before and {k:v for k,v in before.items() if k!='activated'}==info:
            current(folder,label)
            return dict(info=info,repeat=True)
        if before:ensure(replace is True,'Vorhandene Zuordnung zuerst prüfen und Wechsel bestätigen.')
        if planned:
            _lineage(base,before,info)
            ensure(files['server.sha256']==info['change']['nextPin'],PROFILE_ERROR)
        if (base/NEXT).exists():
            draft=_record(base,label,NEXT,True)
            ensure(draft==info,'Erst die gespeicherte Vormerkung abschließen oder verwerfen.')
            _profile(base,info)
            return dict(info=info,repeat=True,prepared=True)
        if before and not planned:
            ensure(before['issued']<=info['issued'],'Ältere Übergabe abgewiesen. Neues Profil anfordern.')
        with tempfile.TemporaryDirectory(dir=base) as tmp:
            stage=Path(tmp)/'Profil'
            stage.mkdir(mode=0o700)
            for name in PARTS:
                server_backup._publish(stage/name,files[name].encode('ascii'))
            team316.context(stage,False)
            ensure(team316.fingerprint(stage/'station.crt')==info['fingerprint'],'Gerätekennung stimmt nicht.')
            if before and 'activated' in before and not planned:
                # Ein erneuter regulärer Import darf keine ältere Generation aktivieren.
                _probe(stage,info)
                info['activated']=dict(id=secrets.token_hex(12),pin=files['server.sha256'])
            if path.exists():
                directory(path)
                ensure(all(private_file(path/n,8192)==(stage/n).read_bytes() for n in PARTS),
                       'Profil vorhanden und abweichend. Eigenen Geräteordner wählen.')
            else:
                ensure(not path.is_symlink())
                stage.rename(path)
        from .erneuerung318 import _sync
        _sync(base)
        if planned:_validate(info)
        archiv317.write_report(base/(NEXT if planned else RECORD),info)
        _sync(base)
        return dict(info=info,repeat=False,prepared=planned)
