"""Prüft die getrennte Kontrollstelle, den Ausfall aller Primärdienste und den Ersatzbestand."""
import json
from pathlib import Path
import secrets
import shutil
import sys
import tempfile
import threading
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import archiv317,monitor317,recovery317
from app.betrieb317 import overview
from app.daemon315 import serve
from app.common import SITES
from betrieb316 import child,finish
from betrieb317 import station
from scripts.serverprobe315 import expect,exchange,ready


def wait(label,fn,seconds=75):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        try:
            v=fn()
            if v:return v
        except (OSError,ValueError):pass
        time.sleep(.25)
    raise RuntimeError(label)


def start_observer(base,root,port):
    profile=base/'Kontrollgeraet'
    dest=base/'Kontrollstelle'
    shutil.copytree(root/'Pruefprofile'/'Team-01',profile)
    return child('monitor317.py','--root',dest,'--profile',profile,'--port',port,quiet=True)


def healthy(base):
    data=monitor317.board(base/'Kontrollstelle')
    return data['status']=='ready' and data['current'] is None and data['up']>=2


def trial(base):
    root,mirror=base/'Verwaltung',base/'Medium'
    mirror.mkdir(mode=0o700)
    password=secrets.token_urlsafe(27)
    observer=None
    stop=threading.Event()
    cases={}
    try:
        with station(root,stop,team_port=0,monitor_port=0,require=True) as (first,jobs):
            ready(jobs['Manager'],root)
            port=first['monitorPort']
            observer=start_observer(base,root,port)
            token=exchange(first,'setup',password=password)['session']
            for site in SITES:
                cases[site]=exchange(first,'remote.report',token,site,kind='help',
                    request_id='betriebsprobe-'+site)['case']['id']
            wait('Erstes Rückspiel',lambda:(recovery317.status(root) or {}).get('ok'))
            wait('Kontrollstelle',lambda:healthy(base))
            state=exchange(first,'server.status',token)['operations']
            expect(state['watch']['ok'] and state['monitor']['connected'],'Erste Verbindungen')
            archiv317.bind(root,mirror)
            expect(observer.poll() is None,'Beobachter getrennt')
        t=time.monotonic()
        current=wait('Störung fehlt',lambda:monitor317.board(base/'Kontrollstelle')['current'])
        outage=round(time.monotonic()-t,3)
        expect(current['ack'] is None and observer.poll() is None,'Störung muss offen sein')
        t=time.monotonic()
        with station(root,threading.Event(),team_port=0,monitor_port=port,mirror=mirror,require=True) as (info,jobs):
            ready(jobs['Manager'],root)
            wait('Störung blieb aktiv',lambda:healthy(base))
            elapsed=round(time.monotonic()-t,3)
            history=monitor317.board(base/'Kontrollstelle')['history']
            expect(sum(x['id']==current['id'] for x in history)==1,'Doppelte Störung')
            exchange(info,'server.status',token,want=401)
            token=exchange(info,'login',login='admin',password=password)['session']
            for site in SITES:
                got=exchange(info,'remote.board',token,site)['cases']
                expect([x['id'] for x in got]==[cases[site]],'Fälle nach Wiederkehr')
            wait('Automatische Zweitkopie',lambda:(archiv317.status(root) or {}).get('ok'))
            wait('Kopierauftrag beenden',lambda:overview(root)['task']=='idle' and
                 len(list(mirror.glob('*.studioarchiv')))>=2)
            copy=archiv317.status(root)
            expect(copy['copied']+copy['unchanged']>=2 and copy['rejected']==0 and copy['sameDevice'] is True,'Vorbereitete Zweitkopie')
            expect(not (mirror/'server.key').exists(),'Getrennte Schlüssel')
    finally:
        if observer:finish(observer)
    # Der Ersatzrechner wird durch einen frischen Ordner ohne Originaldatenbank dargestellt.
    isolated=base/'Ersatz'
    isolated.mkdir(mode=0o700)
    shutil.copy2(root/'profil.id',isolated/'profil.id')
    key=base/'separater-schluessel'
    shutil.copy2(root/'server.key',key)
    archived=base/'wiederhergestellt'
    original=(root/'bestand/manager.sqlite3').read_bytes()
    report=recovery317.run(isolated,vault=mirror,key=key,target=archived)
    expect(report['ok'] and report['ready'] and report['retained'],'Rückspiel auf Ersatzbestand')
    expect(original==(root/'bestand/manager.sqlite3').read_bytes(),'Originalbestand verändert')
    with serve(archived) as server:
        mgr=server.service
        token=mgr.request('','login',dict(login='admin',password=password))['session']
        for site in SITES:
            records=mgr.request(token,'remote.board',dict(_site=site))['cases']
            expect(len(records)==1 and records[0]['id']==cases[site],'Fälle im Ersatzbestand')
    (mirror/'Stoerprobe.studioarchiv').write_bytes(b'Absichtlicher Defekt der Testdatei')
    fallback=recovery317.run(isolated,vault=mirror,key=key)
    expect(fallback['ok'] and fallback['fallback'],'Warnung bei beschädigtem Archiv')
    return dict(controlSeparateProcess=True,outageAfterStopSeconds=outage,restoredConnectionSeconds=elapsed,
                oneIncident=True,oldSessionDenied=True,verifiedCopies=copy['copied']+copy['unchanged'],separateKey=True,
                bothSitesRecovered=True,originalUntouched=True,fallbackWarning=True,physicalSecondHost=False)


if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='ShapeMyGym-317-') as name:
        print(json.dumps(trial(Path(name).resolve()),indent=2))
