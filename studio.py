"""Entrypoint for Windows 11 and Linux."""
import sys
import signal
import threading
import argparse
from restore import lock_database
import os
import webbrowser
from pathlib import Path
from app.db import ROOT,default_path
from contextlib import nullcontext
from app.diagnostics import Trace,VERSION
from app.errors import describe
from app.server import build
from app.scheduler import scheduler

def main():
    parser=argparse.ArgumentParser(description="ShapeMyGym · lokale Studioverwaltung")
    parser.add_argument("--empty",action="store_true",help="Getrennte leere Arbeitsdatenbank starten")
    parser.add_argument("--no-browser",action="store_true",help="Nur lokale Adresse anzeigen")
    parser.add_argument("--port",type=int,default=0,help="Lokaler Port (0 = automatisch)")
    parser.add_argument("--db",help="Eigener Pfad zur Datenbank")
    parser.add_argument("--frontend",type=Path,help="Geprüftes Frontend-Paket der lokalen Verwaltung")
    parser.add_argument("--simulator",action="store_true",help="Spielwelt mit separatem Übungsbestand")
    parser.add_argument("--slot",default="1",choices=list("123456789"),help="Spielstand 1 bis 9")
    parser.add_argument("--lab-server",action="store_true",help="Spielwelt starten und auf einen Manager warten")
    parser.add_argument("--lab-manager",action="store_true",help="Manager mit laufender Spielwelt verbinden")
    parser.add_argument("--link",type=Path,help="Verbindungsdatei des Simulator-Spielstands")
    parser.add_argument("--lab-date",help="Starttag JJJJ-MM-TT nur für einen neuen Labor-Spielstand")
    parser.add_argument("--lab-root",type=Path,help="Stammordner für getrennte Simulator-Teststände")
    parser.add_argument("--stop-on-eof",action="store_true",help="Prüfbetrieb beenden, sobald stdin geschlossen wird")
    parser.add_argument("--profil",type=Path,help="Eigenständiger Manager mit lokalem oder externem Partner-Testprofil")
    parser.add_argument("--webhook-port",type=int,help="Eigener Loopback-Port für klassische Zahlungsrückmeldungen")
    args=parser.parse_args()
    if args.frontend is not None and (args.profil or args.simulator or args.lab_server or args.lab_manager):
        parser.error("--frontend nur für die lokale Verwaltung verwenden.")
    if args.webhook_port is not None and not args.profil:parser.error("--webhook-port erfordert ein Partnerprofil.")
    if args.profil:
        if args.lab_server or args.link or args.simulator or args.db or args.empty or args.lab_date or args.slot!="1":
            parser.error("Partnerprofil ohne Spielstand, Datenbankparameter oder Laborverbindung starten.")
        return profile_server(args)
    if args.lab_server or args.lab_manager:
        if args.empty or args.db or args.simulator or (args.lab_manager and args.lab_server):
            parser.error("Genau einen Labormodus ohne Arbeitsdaten wählen.")
        if args.lab_server and args.link or args.lab_manager and (args.lab_root or args.lab_date is not None):
            parser.error("--link gehört zum Manager, --lab-root und --lab-date zum Simulator.")
        return split(args)
    if args.link or args.lab_root or args.lab_date is not None or args.stop_on_eof:parser.error("Bitte einen Labormodus wählen.")
    if args.simulator and (args.db or args.empty):
        parser.error("Spielwelt verwendet ausschließlich eigene Spielstände.")
    path=Path(args.db) if args.db else default_path()
    if args.empty and not args.db:path=path.with_name("arbeitsbereich.sqlite3")
    if args.simulator:
        from app.lab_store import slot_path
        path=slot_path(args.slot)
    t=Trace(path.resolve(),"startup")
    try:
        serve(path,args,t)
    except Exception as exc:
        issue=describe(exc,t.op)
        code, message=issue.code, str(issue)
        if isinstance(exc,OSError) and exc.errno in (98,10048,48) or not 0<=args.port<=65535:
            code="START_PORT"
            message="Der lokale Port ist ungültig oder belegt. Bitte ohne --port starten, um einen freien Port zu wählen."
        t.record("startup","open",code,level="ERROR",exc=exc)
        support="Support-ID "+t.ref if t.available else "Diagnose nicht verfügbar. Ordner und Schreibrechte prüfen."
        sys.exit("Start nicht möglich. "+message+" "+support)


def profile_server(args):
    from app.partner_profile import settings
    from app.partner_manager import build as build_profile
    from app.link_protocol import MANAGER_VERSION
    from app.common import AppError
    try:
        config=settings(args.profil)
        folder=(args.lab_root or ROOT).absolute()/"daten"/"Partnerprofile"/config["mode"]
        with lock_database(folder), build_profile(folder/"manager.sqlite3",config,args.port,args.webhook_port) as httpd:
            if httpd.service.backend.receiver:
                print("Nur Zahlungsrückmeldung auf 127.0.0.1, Port",httpd.service.backend.receiver.server_port)
            name="Anbietertest über HTTPS" if config["mode"]=="sandbox" else "Lokale Partner"
            serve_split(args,httpd,"Manager "+MANAGER_VERSION+" · "+name)
    except KeyboardInterrupt:
        print("Beendet.")
    except AppError as exc:
        sys.exit("Start nicht möglich. "+str(exc))
    except Exception as exc:
        sys.exit("Partnerprofil nicht gestartet. Verzeichnis und Laufzeit prüfen. "+describe(exc,"startup").code)


def split(args):
    from app import link_protocol as wire
    from app.lab_store import slot_path
    from app.common import AppError
    from app.db import ROOT
    path=slot_path(args.slot,(args.lab_root or ROOT).absolute())
    if not 0<=args.port<=65535:sys.exit("Ungültiger Port.")
    try:
        if args.lab_server:
            from app.link_server import build_server
            with lock_database(path.parent), build_server(path,args.port,start_day=args.lab_date) as httpd:
                serve_split(args,httpd,"Simulator-Server "+wire.SIM_VERSION,wire.NAME)
        else:
            from app.link_manager import build_manager
            with build_manager(args.link or path.with_name(wire.NAME),args.port) as httpd:
                serve_split(args,httpd,"Manager "+wire.MANAGER_VERSION)
    except KeyboardInterrupt:
        print("Beendet.")
    except AppError as exc:
        sys.exit("Start nicht möglich. "+str(exc))
    except Exception as exc:
        sys.exit("Laborstart fehlgeschlagen. Spielstand, Schreibrechte und freie Ports prüfen. "+
                 describe(exc,"startup").code)


def serve_split(args,httpd,title,connection=None):
    service=httpd.service
    slot=service.path.parent.name[-1]
    if args.profil:
        print(f"ShapeMyGym · {title} · Nur Testdaten")
    else:
        print(f"ShapeMyGym · {title} · Spielstand {slot} · Nur lokaler Testbetrieb")
    if args.profil:
        print("Eigenständiger Manager ohne Spieluhr. Nur aktivierte Testdienste.")
    elif connection:
        option="" if slot=="1" else " --slot "+slot
        print("Jetzt 09_Manager.cmd"+option+" oder sh Manager.sh"+option+" im selben Paket starten.")
        print("Verbindungsdatei für einen anderen Manager:",service.path.with_name(connection))
    else:
        print("Mit dem Simulator verbunden. Über Strg+C trennen und die Spieluhr pausieren.")
    print("Startadressen und Verbindungsdatei privat halten. Beenden mit Strg+C.")
    print(httpd.url,flush=True)
    stop=threading.Event()
    def read_eof():
        while os.read(sys.stdin.fileno(),1):pass
        stop.set()
    if args.stop_on_eof:threading.Thread(target=read_eof,daemon=True).start()
    if not args.no_browser:
        try:
            if os.name=="nt":os.startfile(httpd.url)
            else:webbrowser.open(httpd.url,new=2)
        except (OSError,webbrowser.Error):print("Bitte die Adresse im Browser öffnen.")
    httpd.timeout=.2
    while not stop.is_set() and (args.profil or args.lab_server or not service.stopped.is_set()):
        httpd.handle_request()
    if not args.profil and args.lab_manager and service.stopped.is_set():
        print("Verbindung zum Simulator beendet. Vor einer Wiederholung den letzten Stand prüfen.",flush=True)
        if not args.stop_on_eof:sys.exit(1)


def serve_local(httpd):
    """Strg+C vormerken. Eine laufende Übergabe an einen HTTP-Thread abschließen."""
    stopping=False
    def request_stop(*unused):
        nonlocal stopping
        stopping=True

    original=httpd.timeout
    previous=signal.signal(signal.SIGINT,request_stop)
    try:
        httpd.timeout=.2
        while not stopping:
            httpd.handle_request()
    finally:
        httpd.timeout=original
        signal.signal(signal.SIGINT,previous)


def serve(path,args,t):
    with (lock_database(path.parent if args.simulator else path),
          build(path,not args.empty,args.port,simulator=args.simulator,frontend=args.frontend) as httpd,
          (nullcontext() if args.simulator else scheduler(path))):
        t.record("startup","open","OK",level="INFO")
        if not t.available:print("Diagnose nicht verfügbar. Bitte Schreibrechte und Speicherplatz prüfen.")
        title=("Studio-Simulator 3.4 · Spielstand "+args.slot+" · ") if args.simulator else ""
        print(f"\n  ShapeMyGym  |  {title}Studioverwaltung {VERSION}  |  Nur lokaler Testbetrieb\n")
        print("  "+httpd.url+"\n\n  Datenbank:",str(path))
        print("  Zum Beenden Strg+C. Adresse nicht weitergeben.\n",flush=True)
        if not httpd.assets:
            print("Backend ohne Webseiten. Für die Browseransicht mit --frontend und dem Paketordner starten.",flush=True)
        elif not args.no_browser:
            try:
                if os.name=="nt":os.startfile(httpd.url)
                else:webbrowser.open(httpd.url,new=2)
            except (OSError,webbrowser.Error) as exc:
                t.record("browser","open","START_BROWSER",exc=exc)
                print("Bitte die Adresse im Browser öffnen.")
        serve_local(httpd)
        print("Beendet.")
if __name__=="__main__":
    # A launcher started from a background shell may inherit SIG_IGN.
    # Always make Ctrl+C request an orderly server and scheduler shutdown.
    signal.signal(signal.SIGINT,signal.default_int_handler)
    main()
