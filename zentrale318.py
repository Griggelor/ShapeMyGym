"""ShapeMyGym 3.27.0 · Beaufsichtigte Testzentrale mit geprüftem Wiederanlauf."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import signal
import sys
import threading
import time

from app.betriebsschutz331 import remove_status
from app.common import ensure, AppError, TZ
from app import zentrale318 as center, anlauf320 as start
from app.erneuerung318 import inspect_profiles,ensure_profiles
from betrieb317 import station
from restore import lock_database


def run(root,stop,*,desktop=False,mirror=None,clock=lambda:datetime.now(TZ),interval=300,
        resume=False,wait_seconds=0,notify=False):
    """Prüft alle fünf Minuten. Wechsel im laufenden Betrieb nur im gewählten Wartungsfenster."""
    root=center.directory(root)
    service=start.Notify(notify)
    with lock_database(root/'zentrale318'):
        value=center.load(root)['value']
        renewed=False
        scheduled=False
        while not stop.is_set():
            if not start.preflight(root,value,stop,resume=resume,wait_seconds=wait_seconds):
                return
            previous=inspect_profiles(root)
            cert=ensure_profiles(root,resume=True) if resume and not scheduled else ensure_profiles(root)
            scheduled=False
            renewed=renewed or cert['changed'] and previous['state']!='new'
            if renewed:
                print('Geräteprofile wurden erneuert. Neu verteilen, Kennungen prüfen und Teamgeräte neu freigeben.',flush=True)
            with station(root,stop,bind=value['bind'],peers=value['peers'],team_port=value['team'],
                         monitor_port=value['monitor'],desktop=desktop,mirror=mirror,require=True) as (info,jobs):
                ensure(info.get('teamPort')==value['team'] and info['monitorPort']==value['monitor'],
                       'Die beiden TLS-Dienste müssen erreichbar sein.')
                print('ShapeMyGym 3.27.0 · Testzentrale gestartet. Dienste werden geprüft. Strg+C zum Beenden.',flush=True)
                next_check=time.monotonic()+interval
                generation=cert['generation']
                startup=start.Startup(root,resume,service)
                try:
                    while not stop.is_set():
                        if time.monotonic()>=next_check:
                            cert=inspect_profiles(root)
                            next_check=time.monotonic()+interval
                            if cert['state'] not in ('ready','due') or cert['generation']!=generation:
                                print('Zertifikatssätze prüfen. Automatischer Wechsel ausgesetzt.',flush=True)
                                remove_status(root/center.SIGNAL)
                            elif center.scheduled(value,cert,clock()):
                                print('Bestätigtes Wartungsfenster. Verbund wird für den Zertifikatswechsel beendet.',flush=True)
                                scheduled=True
                                break
                        if cert['state'] in ('ready','due') and cert['generation']==generation:
                            center.announce(root,value,cert,renewed)
                        first=not startup.started
                        if startup.tick(jobs['Manager']) and first:
                            print('Zentrale bereit. Kontrolle am unabhängigen Prüfplatz separat prüfen.',flush=True)
                        stop.wait(min(2,interval))
                finally:
                    if not scheduled:service.stopping()
                    for marker in (center.SIGNAL,start.SIGNAL):
                        remove_status(root/marker)


def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('--root',type=Path,default=center.DEFAULT)
    parser.add_argument('--mirror',type=Path,help='Bereits privat zugeordnetes Zweitziel')
    parser.add_argument('--open',action='store_true')
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--local-init',action='store_true',help='Fehlendes Profil als lokalen Versuch einrichten und starten')
    mode.add_argument('--resume-only',action='store_true',help='Ausschließlich bestehenden, eingerichteten Betrieb fortsetzen')
    mode.add_argument('--check',action='store_true',help='Bereitschaft der Zentrale prüfen. Exit 0 nur bei Bereitschaft')
    mode.add_argument('--status',action='store_true',help='Zertifikate und laufende Dienste prüfen')
    mode.add_argument('--renew',action='store_true',help='Beide Zertifikatssätze nach geordnetem Stopp ersetzen')
    mode.add_argument('--again',choices=['Manager','Alarm'])
    mode.add_argument('--reader',choices=['Nord','Sued'])
    mode.add_argument('--join',choices=['Team-01','Team-02','Kontrolle'])
    parser.add_argument('--confirm-renew',action='store_true')
    parser.add_argument('--wait-seconds',type=int,help='Bis zu 180 Sekunden auf verfügbare lokale Anschlüsse warten')
    parser.add_argument('--notify',action='store_true',help='Lokale Dienstbereitschaft an systemd melden')
    args=parser.parse_args()
    if os.name!='nt':os.umask(0o077)
    ensure(not args.notify or args.resume_only,'Dienstbenachrichtigung nur mit --resume-only verwenden.')
    wait=args.wait_seconds if args.wait_seconds is not None else (60 if args.resume_only else 0)
    ensure(0<=wait<=180,'Wartezeit von 0 bis 180 Sekunden wählen.')
    root=center.directory(args.root,args.local_init)
    if args.check:
        snapshot=start.report(root,probe=True)
        print(json.dumps(snapshot,indent=2))
        return 0 if snapshot['ready'] else 1
    if args.status:
        print(json.dumps(dict(certificates=inspect_profiles(root),service=center.redacted(root)),indent=2))
        return
    if args.renew:
        ensure(args.confirm_renew,'Geräte müssen neu gekoppelt werden. Zum Wechsel --renew --confirm-renew angeben.')
        with lock_database(root/'zentrale318'):
            center.load(root)
            print(json.dumps(ensure_profiles(root,force=True),indent=2))
        return
    if args.again or args.reader or args.join:
        cmd=['betrieb316.py','--root',root]
        if args.join=='Kontrolle':
            value=center.load(root)['value']
            ensure(value['bind']==center.LOCAL,'Im Netzbetrieb Starter 51 am zugelassenen Zweitrechner öffnen.')
            cmd=['monitor317.py','--root',root/'Kontrollplatz','--profile',root/'Pruefprofile'/'Team-01',
                 '--port',value['monitor'],'--open']
        elif args.join:
            ensure(center.load(root)['value']['bind']==center.LOCAL,'Starter 51 am zugelassenen Teamplatz öffnen.')
            cmd+=['--join',args.join]
        elif args.again:cmd+=['--again',args.again]
        else:cmd+=['--reader',args.reader]
        cmd[0]=center.ROOT/cmd[0]
        os.execv(sys.executable,[sys.executable,'-X','utf8','-B',*map(str,cmd)])
    if args.local_init:
        previous=center.load(root,True)
        if previous:ensure(previous['value']['bind']==center.LOCAL,'Netzprofil vorhanden. Lokale Ersteinrichtung abgebrochen.')
        else:center.save(root,center.DEFAULTS,None)
    stop=threading.Event()
    signals(stop)
    run(root,stop,desktop=args.open,mirror=args.mirror,resume=args.resume_only,
        wait_seconds=wait,notify=args.notify)


def signals(stop):
    for sig in (signal.SIGTERM,signal.SIGINT)+((signal.SIGBREAK,) if os.name=='nt' else ()):
        signal.signal(sig,lambda *unused:stop.set())


if __name__=='__main__':
    try:sys.exit(main())
    except AppError as e:
        print(e,file=sys.stderr)
        sys.exit(1 if e.code=='START_BUSY' else 2)
    except Exception:sys.exit('Start fehlgeschlagen. Profil, Zertifikate, Ports und Berechtigungen prüfen.')
