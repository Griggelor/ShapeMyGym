"""Startet einen abgeschlossenen ShapeMyGym-Testverbund. Nur Datensätze der Übung verwenden."""
import argparse
from contextlib import contextmanager, ExitStack, closing
import http.client
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time

from app import netz318
from app.alarm316 import address, private_folder
from app.betriebsschutz331 import private_directory
from app.common import AppError,SITES,ensure
from app.edge316 import private_info
from app.edge316_client import ui_path
from app.server_backup import available
from restore import lock_database
from scripts.teamprofil316 import create,validate_pair

ROOT=Path(__file__).resolve().parent
DEFAULT=ROOT/'daten'/'Betrieb316'


def child(script,*args,quiet=False):
    return subprocess.Popen([sys.executable,'-X','utf8','-B',str(ROOT/script),*map(str,args)],
           cwd=ROOT,creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name=='nt' else 0,
           stdout=subprocess.DEVNULL if quiet else None,stderr=subprocess.DEVNULL if quiet else None)


def finish(proc):
    if proc.poll() is not None:return
    try:
        if os.name=='nt':proc.send_signal(signal.CTRL_BREAK_EVENT)
        else:proc.terminate()
        proc.wait(timeout=20)
    except (OSError,subprocess.TimeoutExpired):
        if proc.poll() is None:proc.kill()
        proc.wait(timeout=10)


def await_live(root,proc,before,stop):
    deadline=time.monotonic()+75
    while time.monotonic()<deadline and not stop.wait(.15):
        ensure(proc.poll() is None,'Managerstart fehlgeschlagen. Datenordner und Teamport prüfen.')
        try:
            info=address(root)
            if info['start']==before:continue
            with closing(http.client.HTTPConnection('127.0.0.1',info['port'],timeout=1)) as conn:
                conn.request('GET','/health/live')
                response=conn.getresponse()
                if response.status==200 and json.loads(response.read(128))=={'status':'live'}:return info
        except (AppError,OSError,ValueError,KeyError,http.client.HTTPException):pass
    raise AppError('Testserver nicht gestartet.')


def profiles_ready(profiles,required):
    try:
        if not profiles.exists():create(profiles)
        validate_pair(profiles)
        return True
    except (OSError,ValueError,AppError,subprocess.SubprocessError,ImportError):
        message='Teamprofile fehlen, sind abgelaufen oder ungültig. Hinweise im Handbuch unter Teamzugang.'
        if required:raise AppError(message) from None
        print('Teamzugang aus. '+message,flush=True)
        return False


def identifiers(root):
    def previous(read):
        try:return read()
        except (AppError,OSError,ValueError,KeyError):return None
    return (previous(lambda:address(root/'alarm',receiver=True)['start']),
            {s:previous(lambda:private_info(ui_path(root,s),s)['key']) for s in SITES})


@contextmanager
def ensemble(root,stop,*,team_port=18736,desktop=False,watch=True,require=False,supervise=False,
             bind=netz318.LOCAL,peers=()):
    bind,peers=netz318.validate(bind,peers)
    root=root.absolute()
    private_directory(root)
    private_folder(root)
    with lock_database(root/'betrieb'),ExitStack() as stack:
        profiles=root/'Teamprofile'
        ensure(not profiles.is_symlink(),'Eigenen Profilordner verwenden.')
        ready=profiles_ready(profiles,require or bind!=netz318.LOCAL)
        if require:ensure(available(),'Für die vollständige Probe fehlt die Sicherungsbibliothek.')
        options=['--root',root,'--alarm','--edge']
        if supervise:options+=['--betrieb317']
        elif watch:options+=['--watch']
        if available():options+=['--auto-backup']
        if ready:options+=['--team',profiles/'Server','--team-port',team_port]
        if bind!=netz318.LOCAL:
            options+=['--bind',bind]
            for peer in peers:options+=['--peer',peer]
        if desktop:options+=['--open']
        before=None
        if (root/'laufend.json').is_file():before=address(root).get('start')
        jobs={}
        if supervise:
            from app.aufsicht317 import Supervisor
            guard=Supervisor(root,jobs,stop,require)
            stack.callback(guard.close)
        def add(name,script,*args):
            if supervise:
                guard.add(name,args)
                return
            jobs[name]=child(script,*args,quiet=require)
            stack.callback(finish,jobs[name])
        add('Manager','server315.py',*options)
        info=await_live(root,jobs['Manager'],before,stop)
        old_alarm,old_readers=identifiers(root)
        add('Alarm','alarm316.py','--root',root,*(['--open'] if desktop else []))
        for site in SITES:add(site,'standort316.py','--root',root,'--site',site)
        end=time.monotonic()+30
        while not stop.wait(.15):
            ensure(all(p.poll() is None for p in jobs.values()),'Dienststart fehlgeschlagen. Keine Doppelstarts zulassen.')
            ensure(time.monotonic()<end,'Standort- oder Alarmfenster fehlt.')
            alarm,readers=identifiers(root)
            if (alarm and alarm!=old_alarm and
                    all(readers[s] and readers[s]!=old_readers[s] for s in SITES)):break
        ensure(not stop.is_set(),'Start abgebrochen.')
        if supervise:guard.start()
        yield info,jobs


def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('--root',type=Path,default=DEFAULT)
    parser.add_argument('--team-port',type=int,default=18736)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--open',action='store_true',help='Verwaltung und Alarmfenster öffnen')
    mode.add_argument('--join',choices=['Team-01','Team-02'],help='Separates Teamfenster öffnen')
    mode.add_argument('--reader',choices=SITES,help='Leserfenster öffnen')
    mode.add_argument('--again',choices=['Manager','Alarm'],help='Laufendes Fenster erneut öffnen')
    args=parser.parse_args()
    root=args.root.absolute()
    if args.reader or args.again or args.join:
        if args.join:
            info=address(root)
            ensure(not info.get('teamRemote'),'Bei Netzbetrieb das freigegebene Teamgerät mit --host verwenden.')
            port=info.get('teamPort')
            ensure(port,'Teamzugang ist deaktiviert. Testprofile und Serverstart prüfen.')
            cmd=['team316.py','--profile',root/'Teamprofile'/args.join,'--port',port]
        else:
            cmd=['server315.py' if args.again=='Manager' else 'alarm316.py','--open-only','--root',root]
            if args.reader:cmd=['standort316.py','--open-only','--root',root,'--site',args.reader]
        os.execv(sys.executable,[sys.executable,'-X','utf8','-B',str(ROOT/cmd[0]),*map(str,cmd[1:])])
    if os.name!='nt':os.umask(0o077)
    stop=threading.Event()
    for sig in (signal.SIGTERM,signal.SIGINT)+((signal.SIGBREAK,) if os.name=='nt' else ()):
        signal.signal(sig,lambda *unused:stop.set())
    with ensemble(root,stop,team_port=args.team_port,desktop=args.open) as (info,jobs):
        print('ShapeMyGym 3.16 · Lokaler Testverbund. Ende mit Strg+C. Nur erfundene Daten verwenden.',flush=True)
        if info.get('teamPort'):print('Teamzugang aktiv. Unter Serverstatus → Geräte verwalten freigeben.',flush=True)
        failed=set()
        while not stop.wait(.5):
            for name,proc in jobs.items():
                if proc.poll() is not None and name not in failed:
                    # Andere Prozesse weiterlaufen lassen, damit der Ausfall beobachtbar bleibt.
                    failed.add(name)
                    print(name+' ausgefallen. Meldungen prüfen. Testverbund geordnet neu starten.',flush=True)


if __name__=='__main__':
    if len(sys.argv)>=5 and sys.argv[1]=='--worker317' and sys.argv[3]=='--root':
        from app.aufsicht317 import worker
        name,root=sys.argv[2],Path(sys.argv[4])
        del sys.argv[1:3]
        try:sys.exit(worker(name,root))
        except Exception:sys.exit(2)
    try:main()
    except AppError as e:sys.exit(str(e))
    except Exception:sys.exit('Start fehlgeschlagen. Testprofil und Laufzeit prüfen.')
