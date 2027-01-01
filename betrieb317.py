"""ShapeMyGym 3.17 · Beaufsichtigter Testbetrieb mit eigener Kontrollstelle und Rückspielproben."""
import argparse
from contextlib import contextmanager, ExitStack, closing
import sqlite3
import shutil
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time

from app import archiv317, monitor317, recovery317, netz318
from app.betrieb317 import SIGNAL, freshness
from app.betriebsschutz331 import remove_status
from app.common import AppError, ensure, SITES
from betrieb316 import ensemble, finish, child
from scripts.teamprofil316 import create,validate_pair

ROOT=Path(__file__).resolve().parent
DEFAULT=ROOT/'daten'/'Betrieb317'
CHECK_EVERY=3600


class Maintenance:
    """Getrennte Hilfsprozesse. Ein ausgefallenes Kopierziel blockiert keine Datenbank."""
    def __init__(self,root,port,mirror):
        self.root=root
        self.port=port
        self.mirror=mirror
        self.stop=threading.Event()
        self.thread=threading.Thread(target=self.work,daemon=True)
        self.previous=None
        self.next_check=0
        self.pending=[]
        self.task='waiting'
        self.failed_until={}
        self.process=None
        self.last=0

        self.configured=False
        self.archives=None

    def before_setup(self):
        # Nur der Hilfsprozess prüft den Einrichtungsstand. Die Kontrollstelle
        # und der HTTP-Status erhalten ausschließlich ein Ja/Nein.
        if self.configured:return False
        path=self.root/'bestand'/'manager.sqlite3'
        if path.parent.is_symlink() or path.is_symlink() or not path.is_file():return False
        try:
            with closing(sqlite3.connect(path.absolute().as_uri()+'?mode=ro',uri=True,timeout=.25)) as db:
                db.execute("PRAGMA trusted_schema=OFF")
                self.configured=db.execute("SELECT 1 FROM users LIMIT 1").fetchone() is not None
            return not self.configured
        except (sqlite3.Error,OSError,ValueError):
            return False

    def publish(self):
        try:free=shutil.disk_usage(self.root/'sicherungen').free//1048576
        except OSError:free=None
        archiv317.write_report(self.root/SIGNAL,
            dict(stamp=int(time.time()),task=self.task,mirror=self.mirror is not None,port=self.port,
                 initial=self.before_setup(),archives=self.archives,freeMiB=free))
        self.last=time.monotonic()

    def tick(self):
        t=time.monotonic()
        if self.process is not None:
            code=self.process.poll()
            if code is None and t-self.started<1800:return
            if code is None:finish(self.process)
            if code!=0 or self.task in self.failed_until:
                record=recovery317.status(self.root) if self.task=='restore' else archiv317.status(self.root)
                if code!=0:
                    if not record or record['code'] not in ('BACKUP_EMPTY','EMPTY') or not self.before_setup():
                        self.failed_until[self.task]=t+45
                        self.next_check=min(self.next_check,t+60)
                elif record and record['ok'] and not record.get('fallback') and all(freshness(record)):
                    # Nach einer Leerprobe kann bereits die erste echte Sicherung vorliegen.
                    # Die jeweils andere Aufgabe muss ihre Störung selbst entkräften.
                    del self.failed_until[self.task]
            self.process=None
        if not self.pending:
            self.archives=None
            marker=self.root/'sicherung.aktiv'
            if not marker.is_file():
                self.task='waiting'
                return
            signature=tuple((p.name,p.stat().st_size,p.stat().st_mtime_ns) for p in archiv317.inventory(self.root))
            self.archives=len(signature)
            if not signature:
                # Bereits beobachtete Sicherungen sind verschwunden.
                self.task='waiting' if self.before_setup() and not self.previous else 'failure'
                return
            changed=signature!=self.previous
            scheduled=t>=self.next_check
            if changed or scheduled:
                self.previous=signature
                if scheduled:self.next_check=t+CHECK_EVERY
                # Die erste Probe nach Einrichtung und jede explizite Sicherung mitprüfen.
                self.pending.append('restore')
                if self.mirror:self.pending.append('copy')
        if self.pending:
            self.task=self.pending.pop(0)
            self.started=t
            self.process=(child('rueckspiel317.py','--root',self.root,'--json',quiet=True)
                          if self.task=='restore' else
                          child('archiv317.py','--root',self.root,'--target',self.mirror,quiet=True))
        else:self.task='failure' if any(t<end for end in self.failed_until.values()) else 'idle'

    def work(self):
        try:
            while not self.stop.is_set():
                old=self.task
                try:self.tick()
                except (OSError,ValueError,subprocess.SubprocessError):
                    self.task='failure'
                    self.next_check=0
                try:
                    if old!=self.task or time.monotonic()-self.last>=4:self.publish()
                except (OSError,ValueError):pass
                self.stop.wait(2 if self.task!='failure' else 4)
        finally:
            if self.process is not None:finish(self.process)
            remove_status(self.root/SIGNAL)

    def __enter__(self):
        self.publish()
        self.thread.start()
        return self

    def __exit__(self,*args):
        self.stop.set()
        self.thread.join()


@contextmanager
def station(root,stop,*,team_port=18736,monitor_port=18737,mirror=None,desktop=False,require=False,
            bind=netz318.LOCAL,peers=()):
    bind,peers=netz318.validate(bind,peers)
    root=Path(root).absolute()
    ensure(0<=team_port<=65535 and 0<=monitor_port<=65535 and (not team_port or team_port!=monitor_port),
           'Zwei unterschiedliche TLS-Ports wählen.')
    if mirror is not None:
        mirror=Path(mirror).absolute()
        ensure((root/archiv317.TAG).is_file(),'Vor dem ersten Start mit Zweitziel den Ordner zuordnen.')
    with ensemble(root,stop,team_port=team_port,desktop=desktop,supervise=True,require=require,
                  bind=bind,peers=peers) as (info,jobs),ExitStack() as stack:
        profiles=root/'Pruefprofile'
        port=0
        try:
            ensure(not profiles.is_symlink(),'Prüfprofile prüfen.')
            if not profiles.exists():create(profiles,number=1,days=7)
            if (profiles/'Team-01').exists():validate_pair(profiles)
            check=stack.enter_context(monitor317.sender(root,profiles/'Server',monitor_port,bind=bind,peers=peers))
            port=check.server_port
        except (OSError,ValueError,ImportError,subprocess.SubprocessError):
            if require or bind!=netz318.LOCAL:raise
            print('Prüfdienst aus. Prüfprofile, Zertifikatslaufzeit und Prüfport prüfen.',flush=True)
        stack.enter_context(Maintenance(root,port,mirror))
        yield dict(info,monitorPort=port),jobs


def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('--root',type=Path,default=DEFAULT)
    parser.add_argument('--team-port',type=int,default=18736)
    parser.add_argument('--monitor-port',type=int,default=18737)
    parser.add_argument('--mirror',type=Path,help='Zuvor mit archiv317.py zugeordnetes Zweitziel')
    netz318.add_server_args(parser)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--open',action='store_true')
    mode.add_argument('--again',choices=['Manager','Alarm'])
    mode.add_argument('--reader',choices=SITES)
    mode.add_argument('--join',choices=['Team-01','Team-02'])
    args=parser.parse_args()
    if args.again or args.reader or args.join:
        ensure(args.bind==netz318.LOCAL and not args.peer,'Netzparameter nur beim Start des Verbunds verwenden.')
        command=['--again',args.again] if args.again else ['--reader',args.reader] if args.reader else ['--join',args.join]
        os.execv(sys.executable,[sys.executable,'-X','utf8','-B',str(ROOT/'betrieb316.py'),'--root',str(args.root),*command])
    stop=threading.Event()
    if os.name!='nt':os.umask(0o077)
    for sig in (signal.SIGTERM,signal.SIGINT)+((signal.SIGBREAK,) if os.name=='nt' else ()):
        signal.signal(sig,lambda *unused:stop.set())
    with station(args.root,stop,team_port=args.team_port,monitor_port=args.monitor_port,
                 mirror=args.mirror,desktop=args.open,bind=args.bind,peers=args.peer) as (info,jobs):
        print('ShapeMyGym 3.18 · Testbetrieb mit Prozessaufsicht. Nur erfundene Daten verwenden.',flush=True)
        if args.bind!=netz318.LOCAL:
            print('Teamzugang und Prüfdienst an freigegebener Netzadresse aktiv. Verwaltung bleibt lokal.',flush=True)
            print('Kontrollstelle am freigegebenen Gerät mit --host starten. Ende mit Strg+C.',flush=True)
        elif info['monitorPort']:
            print('Prüfdienst aktiv. Kontrollstelle separat mit Starter 44 öffnen. Ende mit Strg+C.',flush=True)
        if (args.root/archiv317.TAG).exists() and not args.mirror:
            print('Zweitziel zugeordnet, aber nicht aktiv. Mit --mirror und dem zugeordneten Ordner starten.',flush=True)
        while not stop.wait(.5):pass


if __name__=='__main__':
    try:main()
    except AppError as exc:sys.exit(str(exc))
    except Exception:sys.exit('Testverbund nicht verfügbar. Ordner, Ports und Berechtigungen prüfen.')
