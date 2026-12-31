"""Prüfung der 3.20-Betriebsabläufe ohne Zugriff auf bestehende Studioordner."""
from pathlib import Path
import json
import secrets
import ssl
import sys
import tempfile
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import anlauf320, archiv317, archiv320, server_backup, wechsel320
from app import zentrale318 as center, geraet318 as device, monitor317 as control, team316 as team
from app import recovery317
from app.common import today
from scripts.verbundprobe318 import config, ready, wait, exchange, expect, child, finish


def transfer(root, devices, ref=None):
    for label, folder in devices.items():
        report=device.export(root,label,prepared=ref)
        device.install(folder,report['file'],report['code'],label,replace=bool(ref))
        if ref:
            expect(device.pending(folder)[0]['id']==ref,'Vormerkung')


def study(base):
    root, target = base/'Übungszentrale', base/'Zweitablage'
    devices = {role:base/role for role in device.ROLES}
    password = secrets.token_urlsafe(27)
    host = '127.0.0.2'
    cfg = config(host)
    center.save(root,cfg,None,True)
    transfer(root,devices)
    old, jobs = {}, {}
    sites = ('Nord','Sued')
    start = time.monotonic()
    key = previous = None
    for cycle in range(2):
        args = ('--resume-only','--wait-seconds','10') if cycle else ()
        manager = child('zentrale318.py','--root',root,*args,quiet=True)
        try:
            info=ready(manager,root)
            wait('Zentrale',lambda:center.redacted(root)['active'])
            if not cycle:
                session=exchange(info,'setup',password=password)['session']
                for site in sites:
                    task=exchange(info,'leitung.create',session,location=site,owner='admin',urgent=True,
                                  title='Schichtübergabe '+site,due=today(),request_id='starttest-320-'+site)
                    jobs[site]=task['id']
                previous=session
            else:
                exchange(info,'leitung.board',previous,want=401)
                session=exchange(info,'login',login='admin',password=password)['session']
                for label,folder in devices.items():
                    device.finish(folder,label,key)
                    expect(not device.pending(folder),'Vormerkung abgeschlossen')
                expect(not control.status(root)['connected'],'Profilprüfung ersetzt keine Kontrollstelle')
            board=exchange(info,'leitung.board',session,filter='urgent')
            expect(set(jobs.values()).issubset({t['id'] for t in board['tasks']}),'Beide Aufgaben')
            wait('Betriebsbereitschaft',lambda:anlauf320.report(root,probe=True)['ready'])
            expect(anlauf320.report(root,probe=True)['resume']==bool(cycle),'Startmodus')
            for label,site in zip(('Team-01','Team-02'),sites):
                member,profile=device.current(devices[label],label)
                client=team.context(profile,False)
                login=dict(op='login',_site=site,login='admin',password=password)
                if cycle:
                    try:
                        team.exchange(old[label],cfg['team'],'',login,host)
                    except ssl.SSLError:
                        pass
                    else:
                        raise RuntimeError('Alte Gerätegeneration noch angenommen.')
                expect(team.exchange(client,cfg['team'],'',login,host)[0]==401,'Getrennte Freigabe')
                exchange(info,'team.grant',session,site,device=member['fingerprint'],hours=1,user='admin',
                         request_id=f'freigabe-320-{cycle}-{label}')
                expect(team.exchange(client,cfg['team'],'',login,host)[0]==200,'Teamanmeldung')
                old[label]=client
            watcher=child('geraet318.py','--devices',devices['Kontrolle'],'--device','Kontrolle','--headless',quiet=True)
            try:
                wait('Kontrollstelle',lambda:control.status(root)['connected'])
                wait('Startprobe',lambda:(recovery317.status(root) or {}).get('ok'))
                if not cycle:
                    key=wechsel320.prepare(root)['id']
                    transfer(root,devices,key)
                    expect(center.redacted(root)['prepared'],'Plan sichtbar')
                    expect(team.exchange(client,cfg['team'],'',login,host)[0]==200,'Bisheriger Zugang')
            finally:
                finish(watcher)
        finally:
            finish(manager)
        if not cycle:
            wechsel320.commit(root,key)
    for name in ('Früh','Spät'):
        time.sleep(1.05)
        server_backup.create_backup(root/'bestand',root/'sicherungen'/(name+'.studioarchiv'),root/'server.key')
    target.mkdir(mode=0o700)
    archiv317.bind(root,target)
    archiv317.replicate(root,target)
    report=archiv320.compact(archiv320.preview(root,target))
    expect(report and report['ok'] and report['code']=='OK','Archivvorschau nach Wiederanlauf')
    expect(report['source']['older'] and report['target']['older'],'Zwei Startzeitpunkte je Ablage')
    expect(report['sameDevice'] is True,'Warnung bei gleicher Ablage')
    return dict(ok=True,seconds=round(time.monotonic()-start,2),devices=len(devices),sites=len(sites),
                tasks=len(jobs),restart=True,oldAccessRejected=True,approvalRenewed=True,
                archiveStarts=[report[k]['tested'] for k in ('source','target')],sameDevice=True)


if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='ShapeMyGym-320-') as name:
        print(json.dumps(study(Path(name)),indent=2))
