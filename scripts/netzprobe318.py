"""Laufende Kontrollstelle beobachten. Kein eigener Serverstart, keine Anmeldung, keine Quittung."""
import argparse
import json
import os
from pathlib import Path
import signal
import sys
import threading
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import monitor317,geraet318
from app.alarm316 import address
from app.zentrale318 import DEVICES,ROOT
from app.common import ensure,AppError
from scripts.dauerlauf317 import Log,summary

VERSION='3.18-netz'


def stamp(root):
    # Die Geschichte enthält höchstens acht Einträge. Nur ihre Kennungen im Arbeitsspeicher vergleichen.
    launch=address(root,receiver=True)
    view=monitor317.board(root)
    ensure(view['status']=='ready' and view['current'] is None and view['up']>=2 and
           type(view['checked']) is int and 0<=time.time()-view['checked']<8,
           'Zwei aktuelle Erfolge der Kontrollstelle abwarten.')
    return launch['start'],tuple(row['id'] for row in view['history'])


def observe(folder,log,stop):
    start=last=time.monotonic()
    wall=time.time()
    try:
        info,_=geraet318.current(folder,'Kontrolle')
        watch=folder/'Pruefplatz'/info['fingerprint']
        baseline=stamp(watch)
        while True:
            ensure(not stop.is_set() and stamp(watch)==baseline,'Unterbrechung der Überwachung.')
            current=time.monotonic()
            elapsed=current-start
            ensure(current-last<15 and abs((time.time()-wall)-elapsed)<5,'Uhrsprung oder Prüflücke.')
            last=current
            if not log.cycles or elapsed>=next_write or elapsed>=log.seconds:
                log.cycles+=1
                log.put('cycle',elapsed)
                next_write=elapsed+30
            if elapsed>=log.seconds:break
            stop.wait(min(2,log.seconds-elapsed))
        ensure(not stop.is_set())
        log.finish(elapsed)
    except Exception:
        log.put('stopped' if stop.is_set() else 'failed',time.monotonic()-start)
    finally:
        log.file.close()
    return summary(log.path,version=VERSION)


def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--read',type=Path)
    mode.add_argument('--seconds',type=int,choices=range(5,3601),metavar='5..3600')
    parser.add_argument('--devices',type=Path,default=DEVICES)
    parser.add_argument('--reports',type=Path,default=ROOT/'daten'/'Netzproben318')
    args=parser.parse_args()
    if args.read:result=summary(args.read,version=VERSION)
    else:
        if os.name!='nt':os.umask(0o077)
        stop=threading.Event()
        for sig in (signal.SIGTERM,signal.SIGINT)+((signal.SIGBREAK,) if os.name=='nt' else ()):
            signal.signal(sig,lambda *unused:stop.set())
        print('Netzprobe · Kontrollstelle von Starter 51 muss durchgehend laufen.',flush=True)
        result=observe(args.devices,Log(args.reports,args.seconds or 259200,version=VERSION),stop)
    print(json.dumps(result,ensure_ascii=True))
    return 0 if result['passed'] else 1


if __name__=='__main__':
    try:sys.exit(main())
    except AppError as e:sys.exit(str(e))
    except Exception:sys.exit('Netzprobe nicht abgeschlossen. Kontrollstelle und Protokoll prüfen.')
