"""Archivvorschau im lokalen Browser oder als kompakter Prüfbericht."""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import re
import secrets
import signal
import sys
import threading
import time
import webbrowser

from app import archiv320, zentrale318
from app.server import Handler, LocalServer
from app.loopback_http import LoopbackHandler
from app.common import AppError, ensure, strict_json

LOCAL = '127.0.0.1'
ROOT = Path(__file__).resolve().parent
LIMIT = 1800


class Review:
    """Ein lesender Auftrag je Fenster. Veraltete Befehle starten keinen weiteren Lauf."""

    def __init__(self, root, target, executor, *, sanitizer=archiv320.compact):
        self.sanitizer = sanitizer
        self.root, self.target, self.executor = root, target, executor
        self.lock = threading.Lock()
        self.cancel = threading.Event()
        self.stop = threading.Event()
        self.deadline = time.monotonic() + LIMIT
        self.job = None
        self.rev = 0
        self.state = 'idle'
        self.report = None

    def _run(self):
        try:
            raw = self.executor(self.root, self.target, cancel=self.cancel.is_set)
            report = self.sanitizer(raw)
        except Exception:
            report = None
        with self.lock:
            if self.stop.is_set():
                return
            self.report = None if self.cancel.is_set() else report
            self.state = 'cancelled' if self.cancel.is_set() else ('done' if report else 'failed')

    def request(self, data):
        with self.lock:
            ensure(not self.stop.is_set() and time.monotonic() < self.deadline, 'Fenster beendet.', status=403)
            ensure(type(data) is dict and data.get('op') in ('state','run','stop','close'))
            op = data['op']
            if op == 'state':
                ensure(set(data)=={'op'})
            else:
                ensure(set(data)=={'op','revision'} and type(data['revision']) is int)
                ensure(data['revision']==self.rev, 'Ansicht aktualisieren.', status=409)
                if op == 'run':
                    ensure(self.state not in ('running','stopping'), 'Prüfung läuft bereits.', status=409)
                    self.cancel.clear()
                    self.report = None
                    self.state = 'running'
                    self.job = threading.Thread(target=self._run, name='Archivvorschau')
                    self.job.start()
                elif op == 'stop':
                    ensure(self.state=='running','Prüfung bereits abgeschlossen.',status=409)
                    self.state = 'stopping'
                    self.cancel.set()
                else:
                    self.cancel.set()
                    self.stop.set()
                    self.state = 'closed'
                    self.report = None
                self.rev += 1
            return dict(revision=self.rev,state=self.state,report=self.report,mirror=self.target is not None)

    def shutdown(self):
        with self.lock:
            self.stop.set()
            self.cancel.set()
            job = self.job
        if job is not None:
            job.join()


class Server(LocalServer):
    def handle_error(self,*unused):
        pass


# Die allgemeine Ausgabe beibehalten, aber frühe Fehlerantworten am
# lokalen HTTP-Fenster vor dem Schließen vollständig abschließen.
class Page(Handler, LoopbackHandler):
    timeout = 5

    def do_GET(self):
        if self.headers.get_all('Host') != [self.server.addr]:
            return self.output(403,{})
        asset = self.server.pages.get(self.path)
        if not asset:
            return self.output(404,{})
        self.output(200,*asset)

    def do_POST(self):
        try:
            h = self.headers
            ensure(self.path=='/review' and h.get_all('Host')==[self.server.addr] and
                   h.get_all('Origin')==['http://'+self.server.addr] and
                   h.get_all('X-Start')==[self.server.secret] and
                   not any(k in h for k in ('Cookie','Authorization','X-Session')),
                   'Nur über das lokale Vorschaufenster öffnen.',status=403)
            ensure(h.get_all('Content-Type')==['application/json'] and 'Transfer-Encoding' not in h
                   and len(h.get_all('Content-Length',[]))==1 and re.fullmatch('[1-9][0-9]{0,2}',h['Content-Length'])
                   and int(h['Content-Length'])<=128, 'Unbekannter Auftrag.')
            data = self.server.review.request(strict_json(self.rfile.read(int(h['Content-Length']))))
            status = 200
        except AppError as e:
            status,data=e.status,dict(error='Auftrag abgewiesen. Bitte neu laden.')
        except Exception:
            status,data=500,dict(error='Vorschau nicht verfügbar.')
        self.output(status,data)


@contextmanager
def viewer(root,target=None,executor=None,*,sanitizer=archiv320.compact,assets=None):
    with Server((LOCAL,0),Page) as httpd:
        httpd.addr = f'{LOCAL}:{httpd.server_port}'
        httpd.secret = secrets.token_urlsafe(32)
        httpd.url = 'http://'+httpd.addr+'/#'+httpd.secret
        httpd.review = Review(root,target,executor or archiv320.preview,sanitizer=sanitizer)
        files = assets or {'/':('web/archiv320.html','text/html'),'/archiv.js':('web/archiv320.js','text/javascript'),
                 '/archiv.css':('web/archiv320.css','text/css'),'/marke.svg':('Marke/ShapeMyGym-auf-Dunkel.svg','image/svg+xml')}
        httpd.pages = {k:((ROOT/path).read_bytes(),mime) for k,(path,mime) in files.items()}
        try:
            yield httpd
        finally:
            httpd.review.shutdown()


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('--root',type=Path,default=zentrale318.DEFAULT,help='Privater Zentralenordner')
    parser.add_argument('--target',type=Path,help='Bereits zugeordneter privater Zweitordner')
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--open',action='store_true',help='Lokale Ansicht für 30 Minuten öffnen')
    mode.add_argument('--json',action='store_true',help='Nur den pfadfreien Kurzbericht ausgeben')
    args=parser.parse_args()
    if args.open:
        with viewer(args.root,args.target) as httpd:
            for sig in (signal.SIGINT,signal.SIGTERM):
                signal.signal(sig,lambda *unused:httpd.review.stop.set())
            ensure(webbrowser.open(httpd.url),'Browser nicht verfügbar. Für die Textausgabe --json verwenden.')
            print('ShapeMyGym · Archivvorschau für 30 Minuten geöffnet. Strg+C beendet die Vorschau.',flush=True)
            httpd.timeout=.25
            while not httpd.review.stop.is_set() and time.monotonic()<httpd.review.deadline:
                httpd.handle_request()
        return 0
    report=archiv320.compact(archiv320.preview(args.root,args.target))
    ensure(report is not None,'Der Prüfbericht ist unvollständig.')
    if args.json:
        print(json.dumps(report,indent=2))
    else:
        print('ShapeMyGym · Archivvorschau ·',report['code'])
        print('Quelle und Zweitziel bleiben unverändert. Temporäre Prüfkopien werden nach dem Test entfernt.')
        if report['code'] in ('TARGET','KEY','IO','CHANGED','LIMIT','CANCELLED') or (
                report['code']=='SPACE' and not report['target']):
            print('Keine vollständigen Größen und Startzeiten verfügbar.')
            return 1
        for key,title in (('source','Zentrale'),('target','Zweitkopie')):
            item=report[key]
            if item:
                print(title, '·',item['files'],'Dateien ·',item['protected'],'geschützt ·',
                      item['tested'],'Startproben · jüngster Start',item['latest'] or 'offen')
        print('Fehlender Speicherplatz in Byte',report['shortfallBytes'])
    return 0 if report['ok'] else 1


if __name__=='__main__':
    try:sys.exit(main())
    except KeyboardInterrupt:sys.exit('Prüfung abgebrochen.')
    except AppError as err:sys.exit(str(err))
    except Exception:sys.exit('Archivvorschau fehlgeschlagen. Ordner und Rechte prüfen.')
