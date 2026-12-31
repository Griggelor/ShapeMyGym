"""Echtzeitprobe in einem Wegwerfbestand. Das Prüfbuch bleibt im gewählten Ordner."""
import argparse
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import secrets
import signal
import sys
import tempfile
import threading
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.common import now,ensure,SITES
from app.alarm316 import private_folder
from app import monitor317
from app.betrieb317 import overview
from app.server_backup import verify_backup
from betrieb316 import finish
from betrieb317 import station
from scripts.betriebsprobe317 import start_observer,healthy,wait
from scripts.serverprobe315 import status,exchange,ready,expect

REPORTS=Path(__file__).resolve().parents[1]/'daten'/'Pruefungen317'
GAP=60


class Log:
    def __init__(self,folder,duration,*,version="3.17"):
        self.version=version
        folder=Path(folder).absolute()
        folder.mkdir(parents=True,mode=0o700,exist_ok=True)
        private_folder(folder)
        self.path=folder/('Dauerlauf-'+now().replace(':','')+'-'+secrets.token_hex(4)+'.jsonl')
        self.file=self.path.open('x',encoding='utf-8')
        self.seconds=duration
        self.cycles=0
        self.put('starting',0)

    def put(self,state,elapsed,**values):
        entry=dict(version=self.version,at=now(),targetSeconds=self.seconds,cycles=self.cycles,
                   elapsed=round(elapsed,3),state=state,**values)
        line=json.dumps(entry,ensure_ascii=True,allow_nan=False)
        self.file.write(line+'\n')
        self.file.flush()
        os.fsync(self.file.fileno())
        print(line,flush=True)

    def finish(self,elapsed):
        expect(self.cycles>=2 and elapsed>=self.seconds,'Prüfzeit nicht erreicht')
        self.put('passed',elapsed)


def summary(path,*,version="3.17"):
    ensure(path.is_file() and not path.is_symlink() and path.stat().st_size<=16*1024*1024)
    previous=None
    with path.open(encoding='utf-8') as src:
        for i,line in enumerate(src):
            if not line.endswith('\n'):return dict(passed=False,reason='Unvollständige letzte Zeile')
            e=json.loads(line)
            ensure(e['version']==version and type(e['cycles']) is int and
                   type(e['elapsed']) in (int,float) and 0<=e['elapsed']<=8*86400)
            stamp=datetime.fromisoformat(e['at'].replace('Z','+00:00'))
            if previous is None:
                ensure(e['state']=='starting' and e['cycles']==0 and e['elapsed']==0)
                ensure(type(e['targetSeconds']) is int and 1<=e['targetSeconds']<=7*86400)
            else:
                ensure(e['targetSeconds']==previous['targetSeconds'] and
                       previous['state'] in ('starting','cycle') and
                       e['state'] in ('cycle','failed','passed','stopped') and
                       e['cycles']==previous['cycles']+(1 if e['state']=='cycle' else 0))
                if previous['state']=='starting' and e['state']=='cycle':ensure(e['elapsed']<=GAP)
                delta=e['elapsed']-previous['elapsed']
                if previous['state']=='cycle' and (not 0<=delta<=GAP or
                     abs((stamp-before).total_seconds()-delta)>5):
                    return dict(passed=False,reason='Zeitlücke oder Uhrsprung')
            previous,before=e,stamp
    ensure(previous is not None)
    passed=(previous['state']=='passed' and previous['cycles']>=2 and
            previous['elapsed']>=previous['targetSeconds'])
    return dict(passed=passed,continuous72h=passed and previous['targetSeconds']>=72*3600,
                seconds=previous['elapsed'],cycles=previous['cycles'],targetSeconds=previous['targetSeconds'],
                lastAt=previous['at'],reason='Abgeschlossen' if passed else 'Kein lückenloser Abschluss')


def trial(base,log,stop):
    root=base/'Verbund'
    pw=secrets.token_urlsafe(27)
    observer=None
    begin=None
    try:
        with station(root,stop,team_port=0,monitor_port=0,require=True) as (info,jobs):
            ready(jobs['Manager'],root)
            observer=start_observer(base,root,info['monitorPort'])
            token=exchange(info,'setup',password=pw)['session']
            wait('Erstes Rückspiel oder Kontrollstelle',lambda:stop.is_set() or
                 ((overview(root)['rehearsal'] or {}).get('ok') and healthy(base)))
            begin=renew=prior=time.monotonic()
            wall=time.time()
            while not stop.is_set():
                if time.monotonic()-renew>=14400:
                    exchange(info,'logout',token)
                    token=exchange(info,'login',login='admin',password=pw)['session']
                    renew=time.monotonic()
                expect(observer.poll() is None and healthy(base),'Kontrollstelle')
                expect(not monitor317.board(base/'Kontrollstelle')['history'],'Unterbrechung')
                status(root,info,token)
                for site in SITES:
                    detail=exchange(info,'server.status',token,site)
                    expect(detail['edge']['online'] and detail['alarm']['connected'],'Anbindung')
                view=detail['operations']
                copy=view['rehearsal']
                expect(view['active'] and view['watch']['ok'] and view['watch']['restarts']==0
                       and view['monitor']['connected'] and copy and copy['ok'] and
                       not copy['fallback'] and copy['fresh'] and view['task']!='failure','Prüfstatus')
                t=time.monotonic()
                expect(t-prior<=GAP and abs(time.time()-wall-(t-begin))<5,'Zeitlücke')
                prior=t
                log.cycles+=1
                log.put('cycle',t-begin,archives=len(list((root/'sicherungen').glob('*.studioarchiv'))),
                        recoveryAt=copy['at'],freeMiB=detail['freeMiB'])
                if t-begin>=log.seconds:break
                stop.wait(min(30,log.seconds-(t-begin)))
            expect(not stop.is_set(),'Abgebrochen')
            verify_backup(max((root/'sicherungen').glob('*.studioarchiv'),key=lambda f:f.stat().st_mtime_ns),root/'server.key')
        expect(all(j.poll()==0 for j in jobs.values()),'Dienstende')
        finish(observer)
        observer=None
        expect(not stop.is_set() and time.monotonic()-prior<=GAP,'Dienstende prüfen')
        log.finish(prior-begin)
        return True
    except Exception:
        log.put('stopped' if stop.is_set() else 'failed',time.monotonic()-begin if begin else 0)
        return False
    finally:
        if observer:finish(observer)
        log.file.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--hours',type=int,choices=range(1,169),metavar='1..168')
    mode.add_argument('--seconds',type=int,choices=range(1,3601),metavar='1..3600')
    mode.add_argument('--read',type=Path,help='Gespeicherten Bericht auswerten')
    parser.add_argument('--reports',type=Path,default=REPORTS)
    args=parser.parse_args()
    if args.read:
        report=summary(args.read)
        print(json.dumps(report,indent=2,ensure_ascii=True))
        return 0 if report['passed'] else 1
    if os.name!='nt':os.umask(0o077)
    stop=threading.Event()
    for sig in (signal.SIGTERM,signal.SIGINT)+((signal.SIGBREAK,) if os.name=='nt' else ()):
        signal.signal(sig,lambda *unused:stop.set())
    with tempfile.TemporaryDirectory(prefix='ShapeMyGym-Dauer-') as name:
        log=Log(args.reports,args.hours*3600 if args.hours else args.seconds or 60)
        success=trial(Path(name).resolve(),log,stop)
        report=summary(log.path)
        print(json.dumps(report,ensure_ascii=True))
        return 0 if success and report['passed'] else 1


if __name__=='__main__':
    try:sys.exit(main())
    except Exception:sys.exit('Dauerprobe unvollständig. Bericht, Laufzeit und privaten Ordner prüfen.')
