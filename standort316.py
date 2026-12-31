"""Standortdienst für einen lokalen ShapeMyGym-Testeingang starten."""
import argparse
import os
from pathlib import Path
import signal
import sys
import threading
import webbrowser

from app.common import SITES
from app.edge316 import private_info
from app.edge316_client import serve_reader, ui_path


def show(url):
    if not webbrowser.open(url):
        print("Browser nicht verfügbar. Einstellungen prüfen.",flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("--root",type=Path,default=Path(__file__).resolve().parent/"daten"/"Server315")
    parser.add_argument("--site",choices=SITES,required=True)
    parser.add_argument("--port",type=int,default=0)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--open",action="store_true")
    options.add_argument("--open-only",action="store_true")
    args = parser.parse_args()
    if args.open_only:
        info = private_info(ui_path(args.root,args.site),args.site)
        show("http://127.0.0.1:"+str(info["port"])+"/#"+info["key"])
        return 0
    stop = threading.Event()
    for sig in (signal.SIGINT,signal.SIGTERM)+((signal.SIGBREAK,) if os.name=="nt" else ()):
        signal.signal(sig,lambda *unused:stop.set())
    with serve_reader(args.root,args.site,args.port) as httpd:
        print("ShapeMyGym · Standortdienst",args.site,"· Nur Lesertest · Ende mit Strg+C",flush=True)
        if args.open:
            show(httpd.url)
        httpd.timeout = .25
        while not stop.is_set():
            httpd.handle_request()
    return 0


if __name__=="__main__":
    try:
        sys.exit(main())
    except Exception:
        print("Standortdienst nicht verfügbar. Serverordner, laufende Leser und Dateirechte prüfen.",file=sys.stderr)
        sys.exit(2)
