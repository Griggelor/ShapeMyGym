"""Liefert vorbereitete Testereignisse ausschließlich an den lokalen Spiegel."""
import argparse
import getpass
import http.client
import json
import os
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.common import AppError, ensure, strict_json
from app.twin import SITES, decode, wire, pack

def send(port,token,doc):
    ensure(type(doc) is dict and doc.get("site") in SITES,"Standort prüfen.")
    rows,_=decode(doc,doc["site"])
    ensure(1<=len(rows)<=100 and all(r["source"]=="feed" for r in rows),
           "1 bis 100 vorbereitete Eingangssignale pro Paket.")
    conn=http.client.HTTPConnection("127.0.0.1",port,timeout=10)
    try:
        conn.request("POST","/twin/v1/events",wire(pack(doc["site"],rows)),
                     {"Content-Type":"application/json","Authorization":"Bearer "+token})
        result=conn.getresponse()
        ensure(result.status==200,f"Anfrage abgelehnt (HTTP {result.status}). Port, Schlüssel und Auswahl prüfen.")
        obj=strict_json(result.read(2048))
        ensure(set(obj)=={"inserted","duplicates"} and all(type(v) is int for v in obj.values()))
        return obj
    finally:conn.close()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port",type=int,required=True)
    parser.add_argument("datei",help="JSON oder - für fortlaufende, einzelne JSON-Objekte pro Zeile")
    args=parser.parse_args()
    ensure(1<=args.port<=65535)
    token=os.environ.get("SHAPEMYGYM_TWIN_KEY")
    if not token:
        ensure(args.datei!="-" and sys.stdin.isatty(),"SHAPEMYGYM_TWIN_KEY nur im lokalen Prozess setzen.")
        token=getpass.getpass("Kurzlebiger Schlüssel für diesen Start: ")
    ensure(len(token)==43 and token.isascii() and all(c.isalnum() or c in '-_' for c in token))
    if args.datei=="-":
        while raw:=sys.stdin.buffer.readline(65537):
            ensure(len(raw)<=65536)
            print(json.dumps(send(args.port,token,strict_json(raw))),flush=True)
    else:
        with Path(args.datei).open("rb") as f:raw=f.read(65537)
        ensure(len(raw)<=65536)
        print(json.dumps(send(args.port,token,strict_json(raw))))

if __name__=="__main__":
    try:main()
    except AppError as exc:sys.exit(str(exc))
    except (OSError,ValueError,http.client.HTTPException,EOFError):
        sys.exit("Eingang prüfen. Keine automatische Wiederholung.")
