"""Eigenständiges Alarmfenster für den lokalen ShapeMyGym-Testserver."""
import argparse
import os
from pathlib import Path
import signal
import sys
import threading
import webbrowser

from app.alarm316 import address, channel, private_folder
from app.alarm316_receiver import receiver, HEADER
from app.common import AppError, ensure, strict_json


def opening(url):
    if not webbrowser.open(url):
        print("Kein Browser verfügbar. Den Empfänger später mit --open-only öffnen.")


def existing(root, check):
    private_folder(root)
    info = address(root / "alarm", receiver=True)
    origin = "http://127.0.0.1:" + str(info["port"])
    with channel(info) as client:
        client.request("POST","/board",b"{}",{"Content-Type":"application/json","Origin":origin,
                                             HEADER:info["start"]})
        reply = client.getresponse()
        ensure(reply.status == 200, "Alarmempfänger prüfen.")
        board = strict_json(reply.read(128*1024))
    if check:
        good = board["status"] == "ready"
        print("Empfänger verbunden." if good else "Server und lokalen Meldeweg prüfen.")
        return 0 if good else 1
    opening(origin + "/#" + info["start"])
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("--root",type=Path,default=Path(__file__).resolve().parent/"daten"/"Server315")
    flags = parser.add_mutually_exclusive_group()
    flags.add_argument("--open",action="store_true",help="Empfänger und Browser starten")
    flags.add_argument("--open-only",action="store_true",help="Laufenden Empfänger öffnen")
    flags.add_argument("--check",action="store_true",help="Verbindung zum Testserver prüfen")
    args = parser.parse_args()
    root = args.root.absolute()
    if args.open_only or args.check:
        return existing(root,args.check)
    if os.name!="nt":
        os.umask(0o077)
    stop = threading.Event()
    for sig in (signal.SIGTERM,signal.SIGINT)+((signal.SIGBREAK,) if os.name=="nt" else ()):
        signal.signal(sig,lambda *unused:stop.set())
    with receiver(root) as httpd:
        print("ShapeMyGym · Lokaler Alarmempfänger läuft. Beenden mit Strg+C.",flush=True)
        if args.open:
            opening(httpd.url)
        httpd.timeout=.25
        while not stop.is_set():
            httpd.handle_request()
    return 0


if __name__=="__main__":
    try:
        sys.exit(main())
    except AppError as exc:
        print(exc,file=sys.stderr)
    except Exception:
        print("Empfänger nicht verfügbar. Ordner, Zugriffsrechte und laufende Prozesse prüfen.",file=sys.stderr)
    sys.exit(2)
