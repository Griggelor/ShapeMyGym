"""Optionaler HTTPS-Testmelder. Der Standardaufruf prüft ausschließlich lokal."""
import argparse
from contextlib import closing
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import signal
import sqlite3
import ssl
import sys
import threading
import time
from urllib.parse import urlsplit

from app.alarm316 import address, channel, private_file, private_folder
from app.alarm316_receiver import HEADER
from app.common import SITES, ensure, strict_json
from app.remote315 import KINDS
from restore import lock_database

PACKAGE = Path(__file__).resolve().parent
UNITS = {SITES[0]:"A", SITES[1]:"B", "Server":"S"}
SYSTEM = ("offline","unready","channel","storage")
INTERVAL = 5
BATCH = 8


def configuration(path):
    """Absolute, explizit gewählte private Konfiguration. Kein Ziel aus der Inbox."""
    path = Path(path)
    ensure(path.is_absolute() and not path.resolve().is_relative_to(PACKAGE))
    cfg = strict_json(private_file(path,8192))
    ensure(type(cfg) is dict and set(cfg) in ({"test","url","token"},{"test","url","token","ca"})
           and cfg["test"] is True)
    url, token = cfg["url"], cfg["token"]
    ensure(type(token) is str and re.fullmatch(r"[a-zA-Z0-9._~+/-]{20,512}={0,2}", token))
    ensure(type(url) is str and re.fullmatch(r"https://[A-Za-z0-9.-]+(?::[0-9]{1,5})?/[a-zA-Z0-9._~/-]{0,512}", url))
    uri = urlsplit(url)
    ensure(uri.hostname and len(uri.hostname)<=253 and uri.port!=0 and not uri.path.startswith("//")
           and not {".",".."}.intersection(uri.path.split("/"))
           and all(re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?",label)
                   for label in uri.hostname.split(".")))
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    tls.minimum_version = ssl.TLSVersion.TLSv1_2
    if "ca" in cfg:
        ca = Path(cfg["ca"])
        ensure(ca.is_absolute() and ca.is_file() and not ca.is_symlink() and 0<ca.stat().st_size<=262144)
        tls.load_verify_locations(cafile=str(ca))
    else:
        tls.load_default_certs()
    ensure(tls.check_hostname and tls.verify_mode == ssl.CERT_REQUIRED)
    return uri, token, tls


def board(root):
    """Der Empfänger wird nur gelesen. Keine Bestätigung und kein Managerzugang."""
    private_folder(root)
    info = address(root / "alarm", receiver=True)
    with channel(info) as client:
        client.request("POST","/board",b"{}",{"Content-Type":"application/json",
                       "Origin":"http://127.0.0.1:"+str(info["port"]), HEADER:info["start"]})
        response = client.getresponse()
        ensure(response.status==200)
        raw = response.read(131073)
        ensure(len(raw)<=131072)
        data = strict_json(raw)
        ensure(type(data) is dict and type(data.get("cases")) is list and len(data["cases"])<=160)
        return data["cases"]


def events(cases):
    """Nur aus festen Werten neu aufbauen. Kein Empfangsobjekt weiterreichen."""
    for case in cases:
        ensure(type(case) is dict and case["site"] in UNITS and case["current"]==1)
        if case["state"] in ("closed","accepted"):
            continue
        system = case["site"]=="Server"
        ensure(case["state"] in ("waiting","handover")
               and type(case["revision"]) is int and 0<case["revision"]<2**53
               and type(case["level"]) is int and case["level"] in (0,1,2)
               and case["kind"] in (SYSTEM if system else KINDS)
               and type(case["id"]) is str and re.fullmatch(("SYS-" if system else "FD-")+"[0-9A-F]{12}",case["id"]))
        unit = UNITS[case["site"]]
        identity = f"shapemygym.test.v1/{unit}/{case['id']}/{case['revision']}"
        event = hashlib.sha256(identity.encode("ascii")).hexdigest()
        yield dict(type="shapemygym.test.v1",event=event,unit=unit,kind=case["kind"],level=case["level"])


def deliver(config, item):
    uri, token, tls = config
    # HTTPSConnection folgt keinen Weiterleitungen. Keine Antworttexte ausgeben.
    with closing(http.client.HTTPSConnection(uri.hostname,uri.port or 443,context=tls,timeout=4)) as client:
        client.request("POST",uri.path,json.dumps(item,separators=(",",":")).encode("ascii"),
                       {"Authorization":"Bearer "+token, "Idempotency-Key":item["event"],
                        "Content-Type":"application/json", "Connection":"close"})
        with client.getresponse() as reply:
            return 200 <= reply.status < 300


def cycle(root, config, *, clock=time.time, stop=None):
    """Aktuelle offene Standorte bevorzugen. Alte Alarmstufen nie nachliefern."""
    items = list(events(board(root)))
    path = root/"alarm"/"melder316.sqlite3"
    ensure(not path.is_symlink())
    if not path.exists():
        path.touch(exist_ok=False,mode=0o600)
    ensure(path.is_file() and path.stat().st_nlink==1 and
           (os.name=="nt" or path.stat().st_uid==os.geteuid() and not path.stat().st_mode & 0o077))
    with closing(sqlite3.connect(path.as_uri()+"?mode=rw",uri=True,timeout=2,isolation_level=None)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("""CREATE TABLE IF NOT EXISTS delivery(
            event TEXT PRIMARY KEY, attempts INTEGER NOT NULL, retry INTEGER)""")
        due = []
        pending = 0
        for item in items:
            row = db.execute("SELECT attempts,retry FROM delivery WHERE event=?", (item["event"],)).fetchone()
            if row and row[1] is None:
                continue
            pending += 1
            if not row or row[1] <= clock():
                due.append((item, row[0] if row else 0))
        for item, attempts in due[:BATCH]:
            if stop and stop.is_set():
                break
            try:
                accepted = deliver(config,item)
            except (OSError,ValueError,http.client.HTTPException):
                accepted = False
            retry = None if accepted else int(clock()) + min(300,INTERVAL * 2**min(6,attempts))
            db.execute("INSERT OR REPLACE INTO delivery VALUES(?,?,?)",(item["event"],attempts+1,retry))
            if accepted:
                pending -= 1
            else:
                break  # Keine Serienanfragen bei Ausfall eines gemeinsamen Ziels.
        return pending


class Options(argparse.ArgumentParser):
    def error(self, message):
        # Auch versehentlich als Argument angegebene Geheimnisse nie wiederholen.
        self.exit(2, "Optionen prüfen. Ziel und Zugang nur in der geschützten Datei hinterlegen.\n")


def main():
    parser = Options(description=__doc__,allow_abbrev=False)
    parser.add_argument("--root", type=Path,required=True,help="Privater Serverordner")
    parser.add_argument("--config", type=Path,required=True,help="Absolute private JSON-Datei außerhalb des Pakets")
    parser.add_argument("--send", action="store_true",help="Freigegebenes HTTPS-Testziel ausdrücklich aktivieren")
    parser.add_argument("--once", action="store_true",help="Nur einen Durchgang ausführen")
    args = parser.parse_args()
    root = args.root.absolute()
    private_folder(root)
    config = configuration(args.config)
    if not args.send:
        count = len(list(events(board(root))))
        print("Nur lokale Prüfung.",count,"aktuelle Testmeldungen.")
        return 0
    stop = threading.Event()
    for sig in (signal.SIGTERM,signal.SIGINT)+((signal.SIGBREAK,) if os.name=="nt" else ()):
        signal.signal(sig,lambda *unused:stop.set())
    previous = None
    private_folder(root/"alarm")
    with lock_database(root/"alarm"/"melder316"):
        while not stop.is_set():
            try:
                pending = cycle(root,config,stop=stop)
                state = "Versand ausstehend." if pending else "Keine offenen Übertragungen."
            except Exception:
                pending = True
                state = "Lokalen Empfänger und Versandjournal prüfen."
            if state != previous:
                print(state,flush=True)
                previous = state
            if args.once:
                return int(bool(pending))
            stop.wait(INTERVAL)
    return 0


if __name__=="__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit("Testmelder nicht verfügbar. Freigabe, Konfiguration und Zugriffsrechte prüfen.")
