"""ShapeMyGym 3.18 · Prüfdienst am Server oder unabhängige Kontrollstelle."""
import argparse
import os
from pathlib import Path
import signal
import sys
import threading
import webbrowser

from app import netz318
from app.monitor317 import PORT,board,observer,sender
from app.alarm316 import address
from app.common import ensure,AppError


def open_window(url):
    if not webbrowser.open(url):print("Browser nicht verfügbar. Fenster später neu öffnen.")


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("--root",type=Path,required=True,help="Eigener Ordner der Kontrollstelle oder beim Sender das Serverprofil")
    parser.add_argument("--profile",type=Path,help="Eigenes Zertifikatsprofil für dieses Gerät")
    parser.add_argument("--port",type=int,default=PORT,help="TLS-Port")
    netz318.add_server_args(parser)
    parser.add_argument("--host",default=netz318.LOCAL,help="Private IPv4-Adresse des Prüfdienstes")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--sender",action="store_true",help="Prüfdienst auf dem Managerrechner")
    mode.add_argument("--open",action="store_true",help="Kontrollstelle starten und Browser öffnen")
    mode.add_argument("--open-only",action="store_true",help="Laufende Kontrollstelle im Browser öffnen")
    mode.add_argument("--check",action="store_true",help="Lokalen Prüfstatus kontrollieren")
    args = parser.parse_args()
    ensure(args.sender or (args.bind==netz318.LOCAL and not args.peer),"Nur der Prüfdienst benötigt --bind und --peer.")
    ensure(args.host==netz318.LOCAL or not (args.sender or args.check or args.open_only),
           "--host nur beim Start der Kontrollstelle verwenden.")
    root = args.root.absolute()
    ensure(1<=args.port<=65535,"Prüfport wählen.")
    if args.open_only or args.check:
        launch = address(root,receiver=True)
        item = board(root)
        ensure("current" in item and launch==address(root,receiver=True),"Kontrollstelle erneut öffnen.")
        if args.check:
            good = item["status"]=="ready" and item["current"] is None
            print("Verbund bereit." if good else "Kontrollstelle prüfen.")
            return 0 if good else 1
        open_window("http://127.0.0.1:"+str(launch["port"])+"/#"+launch["start"])
        return 0
    ensure(args.profile,"Eigenes Prüfprofil angeben.")
    if os.name!="nt":os.umask(0o077)
    stop = threading.Event()
    for sig in (signal.SIGTERM,signal.SIGINT)+((signal.SIGBREAK,) if os.name=="nt" else ()):
        signal.signal(sig,lambda *unused:stop.set())
    service = sender if args.sender else observer
    route = dict(bind=args.bind,peers=args.peer) if args.sender else dict(host=args.host)
    with service(root,args.profile,args.port,**route) as httpd:
        print("ShapeMyGym · "+("Prüfdienst" if args.sender else "Kontrollstelle")+" läuft · Ende mit Strg+C",flush=True)
        if args.open:open_window(httpd.url)
        while not stop.wait(.5):pass
    return 0


if __name__=="__main__":
    try:sys.exit(main())
    except AppError as e:print(e,file=sys.stderr)
    except Exception:print("Prüfung nicht verfügbar. Ordner, Port und Zertifikate prüfen.",file=sys.stderr)
    sys.exit(2)
