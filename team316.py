"""Eigenständiges Teamfenster. Lokal oder über die freigegebene TLS-Verbindung."""
import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import secrets
import signal
import ssl
import sys
import threading
import webbrowser

from app import netz318
from app.server import Handler,LocalServer
from app.team316 import HOST,OPS,allowed,body,context,exchange,fingerprint
from app.common import ensure,AppError

WEB=Path(__file__).resolve().parent/'web'


class ClientHandler(Handler):
    def do_GET(self):
        if self.headers.get_all('Host')!=[self.server.addr]:return self.output(403,{})
        asset=self.server.pages.get(self.path)
        if not asset:return self.output(404,{})
        return self.output(200,*asset)

    def do_POST(self):
        try:
            allowed(self.headers.get_all('X-Start')==[self.server.secret])
            payload=body(self,self.server.addr,True)
            op=payload['op']
            if op=='team.device':
                return self.output(200,{'device':self.server.device})
            if op=='client.report':return self.output(200,{})
            allowed(op in OPS)
            status,result=exchange(self.server.tls,self.server.destination,self.headers.get('X-Session',''),payload,self.server.remote_host)
        except AppError as e:
            result={'error':str(e)}
            if e.code=='API_VERSION':result['code']=e.code
            return self.output(e.status,result)
        except ssl.SSLError:
            return self.output(503,{'error':'Zertifikat prüfen. Nach einem Wechsel das Geräteprofil neu übernehmen.'})
        except (ValueError,TypeError):return self.output(400,{'error':'Eingaben prüfen.'})
        except Exception:return self.output(503,{'error':'Teamdienst nicht erreichbar. Zertifikate, Freigabe und Verbindung prüfen.'})
        self.output(status,result)


class ClientServer(LocalServer):
    def handle_error(self,*unused):pass


@contextmanager
def bridge(profile,port,host=HOST):
    netz318.host(host)
    ensure(1<=port<=65535,'Port prüfen.')
    tls=context(profile,False)
    with ClientServer((HOST,0),ClientHandler) as server:
        server.tls=tls
        server.destination=port
        server.remote_host=host
        server.device=fingerprint(Path(profile)/'station.crt')
        server.secret=secrets.token_urlsafe(27)
        server.addr=f'{HOST}:{server.server_port}'
        server.url='http://'+server.addr+'/#'+server.secret
        server.pages={'/':((WEB/'team316.html').read_bytes(),'text/html')}
        for asset in ('style.css','teamalarm316.css','teamalarm316.js','team316.css','remote315.css','shell.js','remote315.js','team316.js'):
            server.pages['/static/'+asset]=((WEB/asset).read_bytes(),'text/css' if asset.endswith('.css') else 'text/javascript')
        for f in WEB.glob('*.woff2'):
            server.pages['/static/'+f.name]=(f.read_bytes(),'font/woff2')
        yield server


def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('--profile',required=True,type=Path)
    parser.add_argument('--port',type=int,default=18736)
    parser.add_argument('--host',default=HOST,help='Private IPv4-Adresse des Teamdienstes')
    args=parser.parse_args()
    stop=threading.Event()
    for sig in (signal.SIGTERM,signal.SIGINT):
        signal.signal(sig,lambda *unused:stop.set())
    with bridge(args.profile,args.port,args.host) as httpd:
        print('Teamfenster · Nur Ferndienst · Zum Beenden Strg+C',flush=True)
        if not webbrowser.open(httpd.url):sys.exit('Kein Browser verfügbar.')
        httpd.timeout=.25
        while not stop.is_set():httpd.handle_request()


if __name__=='__main__':
    try:main()
    except AppError as err:sys.exit(str(err))
    except Exception:sys.exit('Teamfenster nicht verfügbar. Profil, Port und Rechte prüfen.')
