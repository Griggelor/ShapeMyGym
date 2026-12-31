"""Lokaler ShapeMyGym-Testdienst, optional unter Aufsicht eines zweiten Prozesses."""
import argparse
import http.client
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time

from app import netz318
from app.betriebsschutz331 import private_directory, replace_status, remove_status
from app.common import AppError, ensure
from app.daemon315 import serve
from app.server_backup import available, create_key, BackupError, DEFAULT_INTERVAL

ROOT=Path(__file__).resolve().parent
LIVE='laufend.json'


def private(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        try:
            f.write(json.dumps(data).encode('ascii'))
            f.flush()
            os.fsync(f.fileno())
            f.close()
            replace_status(f.name,path)
        finally:
            Path(f.name).unlink(missing_ok=True)


def open_page(url):
    import webbrowser
    if not webbrowser.open(url):
        print('Kein Browser verfügbar. Hinweise im Handbuch beachten.',flush=True)


def existing(root, check):
    path=root/LIVE
    ensure(path.is_file() and not path.is_symlink(),'Kein laufender Testdienst gefunden.')
    info=json.loads(path.read_bytes())
    port=info['port']
    ensure(type(port) is int and 0<port<65536 and re.fullmatch('[a-zA-Z0-9_-]{36}',info['start']),
           'Ungültige Startdatei.')
    client=http.client.HTTPConnection('127.0.0.1',port,timeout=3)
    try:
        uri='/health/ready' if check else '/health/live'
        client.request('GET',uri)
        result=client.getresponse()
        if result.status!=200 or json.loads(result.read(128))!={'status':'ready' if check else 'live'}:
            print('Dienst prüfen.')
            return 1
    finally:
        client.close()
    if check:print('Dienst bereit.')
    else:open_page('http://127.0.0.1:'+str(port)+'/#'+info['start'])
    return 0


def config(args,root):
    ensure((args.key is None)==(args.vault is None) and not (args.auto_backup and args.key),
           'Schlüssel und Ziel gemeinsam angeben oder --auto-backup wählen.')
    if args.key:return args.key.absolute(),args.vault.absolute()
    key=root/'server.key'
    vault=root/'sicherungen'
    if args.auto_backup:
        if not key.exists():
            ensure(not (root/'sicherung.aktiv').exists() and not vault.exists(),
                   'Sicherung bereits eingerichtet. Zuerst Originalschlüssel prüfen.')
            create_key(key)
        return key,vault
    ensure(not (root/'sicherung.aktiv').exists() and not key.exists(),
           'Sicherung war aktiviert. Dieselben Sicherungsoptionen erneut angeben.')
    return None,None


def run(args,root,stop):
    if os.environ.get('SHAPEMYGYM_WATCH_RESTART')=='1':
        ensure((root/'profil.id').is_file(), 'Bestand nach Ausfall prüfen.')
    private_directory(root)
    ensure(not root.is_symlink() and (os.name=='nt' or not root.stat().st_mode & 0o077),
           'Eigener privater Datenordner erforderlich. Linux-Rechte 0700 prüfen.')
    if args.portable:
        args.auto_backup=available()
    key,vault=config(args,root)
    with serve(root,args.port,key=key,vault=vault,interval=args.interval,alarm=args.alarm,
               edge=args.edge,team=args.team,team_port=args.team_port,betrieb317=args.betrieb317,
               bind=args.bind,peers=args.peer) as httpd:
        if key:
            private(root/'sicherung.aktiv',True)
            print('Verschlüsselte Sicherung aktiv. Schlüssel separat verwahren.',flush=True)
        else:
            print('Achtung! Sicherung aus. Nur für lokale Versuche mit Wegwerfdaten.',flush=True)
        try:
            private(root/LIVE,dict(port=httpd.server_port,start=httpd.secret,pid=os.getpid(),
                                   teamPort=httpd.service.team.port if httpd.service.team.enabled else None,
                                   teamRemote=args.bind!=netz318.LOCAL))
            print('ShapeMyGym 3.27.0 · Lokale Testverwaltung auf '+httpd.addr+' · Ende mit Strg+C',flush=True)
            args.started=True
            if args.open or args.portable:open_page(httpd.url)
            httpd.timeout=.25
            engine=httpd.service.engine
            while not stop.is_set():
                httpd.handle_request()
                if engine.stalled():
                    print('Hintergrunddienst ausgefallen. Neustart erforderlich.',flush=True)
                    # Ein möglicherweise blockierter Worker darf den Neustart nicht verhindern.
                    os._exit(3)
            return 0
        finally:
            remove_status(root/LIVE)


def supervise(stop):
    # Fehler bei Start oder Konfiguration (Exit 2) nicht endlos wiederholen.
    args=[a for a in sys.argv[1:] if a!='--watch']
    failures=[]
    while not stop.is_set():
        child=subprocess.Popen([sys.executable,'-B','-X','utf8',str(Path(__file__).resolve()),*args],
                               env=dict(os.environ,SHAPEMYGYM_WATCH_RESTART='1' if failures else '0'))
        while child.poll() is None and not stop.wait(.25):pass
        if stop.is_set():
            if child.poll() is None:
                if os.name!='nt':child.terminate()
                try:child.wait(timeout=12)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
            return 0
        if child.returncode in (0,2):return child.returncode
        t=time.monotonic()
        failures=[v for v in failures if v>t-300]+[t]
        if len(failures)>4:
            print('Mehrere Ausfälle in fünf Minuten. Dienst prüfen.',flush=True)
            return 1
        print('Dienst unerwartet beendet. Neuer Versuch folgt.',flush=True)
        stop.wait(min(30,2**len(failures)))
    return 0


def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('--root',type=Path,default=ROOT/'daten'/'Server315')
    parser.add_argument('--port',type=int,default=0,help='Lokaler Port, 0 für automatische Wahl')
    parser.add_argument('--key',type=Path,help='Vorhandene Schlüsseldatei')
    parser.add_argument('--vault',type=Path,help='Ziel für verschlüsselte Sicherungen')
    parser.add_argument('--interval',type=int,default=DEFAULT_INTERVAL,help='Sicherungsintervall 60 bis 86400 Sekunden')
    parser.add_argument('--auto-backup',action='store_true',help='Lokales Testziel und Schlüssel einrichten')
    parser.add_argument('--betrieb317',action='store_true',help='Status des beaufsichtigten Verbunds')
    parser.add_argument('--edge',action='store_true',help='Standortdienste im lokalen Test zulassen')
    parser.add_argument('--alarm',action='store_true',help='Separaten lokalen Alarmempfänger überwachen')
    parser.add_argument('--team',type=Path,help='Ordner mit Serverzertifikat für den Teamzugang')
    parser.add_argument('--team-port',type=int,default=18736,help='TLS-Port des Teamzugangs')
    netz318.add_server_args(parser)
    parser.add_argument('--watch',action='store_true',help='Kindprozess bei Absturz neu starten')
    ui=parser.add_mutually_exclusive_group()
    ui.add_argument('--open',action='store_true',help='Verwaltung im Browser öffnen')
    ui.add_argument('--portable',action='store_true',help='Browser öffnen und bei vorhandener Bibliothek sichern')
    ui.add_argument('--open-only',action='store_true',help='Laufenden Dienst im Browser öffnen')
    ui.add_argument('--check',action='store_true',help='Bereitschaft des laufenden Dienstes prüfen')
    args=parser.parse_args()
    netz318.validate(args.bind,args.peer)
    ensure(args.bind==netz318.LOCAL or (args.team and not args.check and not args.open_only),
           'Für den Netzbetrieb den Teamdienst mit Profil starten.')
    root=args.root.absolute()
    if args.check or args.open_only:return existing(root,args.check)
    ensure(0<=args.port<=65535 and 0<=args.team_port<=65535 and 60<=args.interval<=86400,'Zeit oder Port prüfen.')
    ensure(not args.portable or not (args.key or args.vault or args.auto_backup),'Startoptionen prüfen.')
    if os.name!='nt':os.umask(0o077)
    stop=threading.Event()
    for sig in (signal.SIGTERM,signal.SIGINT)+((signal.SIGBREAK,) if os.name=="nt" else ()):
        signal.signal(sig,lambda *unused:stop.set())
    if args.watch:return supervise(stop)
    args.started=False
    try:return run(args,root,stop)
    except Exception:
        if not args.started:raise
        print('Betrieb unterbrochen. Dienst prüfen.',file=sys.stderr)
        return 3


if __name__=='__main__':
    try:sys.exit(main())
    except AppError as e:print(e,file=sys.stderr)
    except BackupError as e:print('Sicherung prüfen · '+e.code+' · siehe Handbuch',file=sys.stderr)
    except Exception:print('Dienst nicht verfügbar. Datenordner, Laufzeit und Port prüfen.',file=sys.stderr)
    sys.exit(2)
