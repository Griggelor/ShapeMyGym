"""Verbundprobe 3.18 mit drei Rollen und Ersatzserver auf demselben Testrechner."""
from contextlib import ExitStack
from pathlib import Path
import hmac
import json
import secrets
import socket
import ssl
import sys
import tempfile
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import zentrale318 as center,geraet318 as device,monitor317 as control,team316 as team
from app import notfall318, recovery317
from app.erneuerung318 import ensure_profiles
from scripts.serverprobe315 import ready,exchange,expect
from scripts.betriebsprobe317 import wait
from betrieb316 import child,finish


def config(server):
    with ExitStack() as ports:
        def choose():
            sock=ports.enter_context(socket.socket())
            sock.bind((server,0))
            return sock.getsockname()[1]
        return dict(bind=server,peers=['127.0.0.1'] if server!=center.LOCAL else [],
                    team=choose(),monitor=choose(),maintenance=False)


def verify(base):
    root,worker,watch=base/'Server',base/'Arbeitsplatz',base/'Prüfplatz'
    key=secrets.token_urlsafe(27)
    server='127.0.0.2'
    cfg=config(server)
    center.save(root,cfg,None,True)
    prior=None
    cases={}
    times=[]
    for i in range(2):
        before=time.monotonic()
        if i:ensure_profiles(root,force=True)
        for loc,role in ((worker,'Team-01'),(watch,'Kontrolle')):
            report=device.export(root,role)
            result=device.install(loc,report['file'],report['code'],role,replace=i>0)
            expect(not result['repeat'],'Profilübernahme')
        with ExitStack() as processes:
            manager=child('zentrale318.py','--root',root,quiet=True)
            processes.callback(finish,manager)
            info=ready(manager,root)
            wait('Zentrale',lambda:center.redacted(root)['active'])
            expect(info['teamRemote'] and info['teamPort']==cfg['team'],'TLS-Start')
            ctl,_=device.current(watch,'Kontrolle')
            watcher=child('geraet318.py','--devices',watch,'--device','Kontrolle','--headless',quiet=True)
            processes.callback(finish,watcher)
            watchroot=watch/'Pruefplatz'/ctl['fingerprint']
            wait('Kontrolle',lambda:control.board(watchroot)['status']=='ready')
            admin=exchange(info,'login',login='admin',password=key)['session'] if i else exchange(info,'setup',password=key)['session']
            member,profile=device.current(worker,'Team-01')
            initial=team.context(profile,False)
            login=dict(op='login',_site='Nord',login='admin',password=key)
            if prior:
                try:team.exchange(prior,cfg['team'],'',login,server)
                except ssl.SSLError:pass
                else:raise RuntimeError('Altes Profil nicht abgewiesen.')
                expect(member['fingerprint']!=oldinfo['fingerprint'],'Gerätewechsel')
            expect(team.exchange(initial,cfg['team'],'',login,server)[0]==401,'Gerät ohne Freigabe')
            exchange(info,'team.grant',admin,'Nord',device=member['fingerprint'],hours=1,user='admin',
                     request_id='vergabe-geraet-318-'+str(i))
            code,result=team.exchange(initial,cfg['team'],'',login,server)
            expect(code==200,'Anmeldung mit Freigabe')
            code,_=team.exchange(initial,cfg['team'],result['session'],dict(op='remote.board',_site='Sued'),server)
            expect(code==403 and control.status(root)['connected'],'Standortgrenze und Kontrollstelle')
            for site in ('Nord','Sued'):
                if not i:
                    cases[site]=exchange(info,'remote.report',admin,site,kind='help',
                                         request_id='probe-318-'+site)['case']['id']
                rows=exchange(info,'remote.board',admin,site)['cases']
                expect([c['id'] for c in rows]==[cases[site]],'Fälle nach Wechsel')
            wait('Rückspiel',lambda:(recovery317.status(root) or {}).get('ok'))
            expect(not notfall318.run(root,target=base/'Unerlaubt')['ok'],'Aktiver Originalbestand')
            oldinfo,prior=member,initial
            times.append(round(time.monotonic()-before,3))
        expect(not (root/'laufend.json').exists(),'Ordentliches Dienstende')
    target=base/'Ersatz'
    original=(root/'bestand/manager.sqlite3').read_bytes()
    start=time.monotonic()
    report=notfall318.run(root,target=target)
    expect(report['ok'] and not report['fallback'] and not report['stale'] and not target.exists(),'Notfallprobe')
    expect(all(v['cases']==1 for v in report['sites'].values()),'Fallanzahlen der Probe')
    updated=secrets.token_urlsafe(27)
    final=notfall318.run(root,target=target,confirm=report['reference'],password=updated,offline=True)
    expect(final['ok'] and final['promoted'],'Übernahme')
    expect(not hmac.compare_digest((target/'server.key').read_bytes(),(root/'server.key').read_bytes()),'Schlüsselwechsel')
    center.save(target,config(center.LOCAL),None)
    with ExitStack() as stack:
        app=child('zentrale318.py','--root',target,quiet=True)
        stack.callback(finish,app)
        recovered=ready(app,target)
        exchange(recovered,'server.status',admin,want=401)
        exchange(recovered,'login',login='admin',password=key,want=400)
        fresh=exchange(recovered,'login',login='admin',password=updated)['session']
        for site in cases:
            rows=exchange(recovered,'remote.board',fresh,site)['cases']
            expect([c['id'] for c in rows]==[cases[site]],'Ersatzbestand')
        wait('Neue Sicherung',lambda:(recovery317.status(target) or {}).get('ok'))
        elapsed=round(time.monotonic()-start,3)
    expect(original==(root/'bestand/manager.sqlite3').read_bytes(),'Originalbestand verändert')
    return dict(localAddresses=2,physicalSecondHost=False,encryptedImports=4,oldTeamRejected=True,
                secondGrantRequired=True,otherSiteDenied=True,activePromotionDenied=True,
                restoredCases=len(cases),originalUnchanged=True,newKey=True,initialSeconds=times[0],
                rotationRoundSeconds=times[1],recoveryRoundSeconds=elapsed)


if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='ShapeMyGym-318-') as name:
        print(json.dumps(verify(Path(name)),indent=2))
