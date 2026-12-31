"""Mitglieder-App am freigegebenen Testplatz. Kein Verwaltungs- oder Teamlogin im Browser."""
import argparse
from contextlib import contextmanager
import getpass
from pathlib import Path
import re
import secrets
import signal
import ssl
import sys
import threading
import time
import warnings
import webbrowser

from app import app319, geraet318, mobile, netz318, team316, zentrale318
from app.common import AppError, ensure
from app.server import Handler, LocalServer

WEB=Path(__file__).resolve().parent/'web'
DEVICES=('Team-01','Team-02')
NETWORK='Verbindung unterbrochen. Zentrale und Geräteprofil prüfen. Vor einer Wiederholung den letzten Stand prüfen.'


def configuration(label,*,devices=None,root=None):
    """Einen expliziten Import oder das lokale Übungsprofil verwenden."""
    ensure(label in DEVICES and (not devices or not root),'Einen Testplatz auswählen.')
    if devices is not None or (root is None and (zentrale318.DEVICES/label).exists()):
        info,profile=geraet318.current(devices or zentrale318.DEVICES,label)
        return team316.context(profile,False),info['port'],info['host']
    base=zentrale318.directory(root or zentrale318.DEFAULT)
    cfg=zentrale318.load(base)['value']
    ensure(cfg['bind']==netz318.LOCAL,'Im Netzbetrieb Starter 49 am Testplatz zum Import verwenden.')
    profile=zentrale318.directory(base/'Teamprofile'/label)
    tls=team316.context(profile,False)
    tls.shapemygym_pin=team316.fingerprint(profile.parent/'Server'/'station.crt')
    return tls,cfg['team'],netz318.LOCAL


class Window(LocalServer):
    def handle_error(self,*unused):pass

    def send(self,route,data):
        return app319.exchange(self.tls,self.port,self.host,self.remote,route,data)

    def signin(self,login,password):
        # Nur die lokale Konsole ruft diese Methode auf, niemals der HTTP-Handler.
        status,result=self.send('signin',dict(login=login,password=password))
        ensure(status==200,result.get('error',app319.LOGIN))
        self.begin(result)

    def begin(self,result):
        ensure(type(result.get('ttl')) is int and 0<result['ttl']<=mobile.DEVICE_TTL and
               type(result.get('device')) is str and re.fullmatch(app319.TOKEN,result['device']))
        self.remote=result['device']
        self.until=time.monotonic()+result['ttl']

    def enter(self,secret,route,d):
        app319.valid(self.secret and secret==[self.secret] and not self.local)
        if route=='start':
            ensure(not d)
            if not self.remote:return 200,{'connected':False}
        else:
            ensure(not self.remote and set(d)=={'code'})
            status,result=self.send('link',d)
            if status!=200:return status,result
            self.begin(result)
        self.secret=''
        self.local=secrets.token_urlsafe(32)
        return 200,dict(connected=True,device=self.local,ttl=max(1,int(self.until-time.monotonic())))

    def leave(self):
        if self.remote:
            try:self.send('logout',{})
            except Exception:pass  # Bei Verbindungsverlust greift die serverseitige Ablaufzeit.
        self.local=self.remote=''

    def process(self,key,route,d):
        app319.valid(self.local and key==self.local and self.remote)
        if time.monotonic()>=self.until:
            self.leave()
            app319.valid(False)
        if route=='logout':
            ensure(not d)
            self.leave()
            return 200,{}
        status,result=self.send(route,d)
        if status==401:self.local=self.remote=''
        return status,result


class Page(Handler):
    timeout=8

    def do_GET(self):
        if self.headers.get_all('Host')!=[self.server.addr]:return self.output(403,{})
        asset=self.server.pages.get(self.path)
        if not asset:return self.output(404,{})
        self.output(200,*asset)

    def request_data(self):
        s=self.server
        h=self.headers
        ensure(h.get_all('Host')==[s.addr] and h.get_all('Origin')==['http://'+s.addr] and
               not any(k in h for k in ('Cookie','Authorization','X-Session')),
               'Nur im lokalen App-Fenster öffnen.',status=403)
        op=app319.ROUTES.get(self.path)
        if self.path=='/v1/start':op='start'
        ensure(op and op!='devices.signin','Unbekannter App-Aufruf.',status=404)
        key,d=mobile.app_body(self,op)
        route=self.path[4:]
        with s.guard:
            ensure(not s.closed,'Das Startfenster wurde beendet.',status=503)
            if op in ('start','devices.activate'):
                ensure('X-Device' not in h,status=403)
                return s.enter(h.get_all('X-Start'),route,d)
            ensure('X-Start' not in h,status=403)
            return s.process(key,route,d)

    def do_POST(self):
        try:status,result=self.request_data()
        except AppError as err:status,result=err.status,dict(error=str(err),code=err.code)
        except ssl.SSLError:
            status,result=503,dict(error='Zertifikat prüfen. Nach einem Wechsel das Geräteprofil neu übernehmen.')
        except Exception:status,result=503,dict(error=NETWORK)
        self.output(status,result)


def pages():
    result={}
    for file in (mobile.FILES-{'member.html'})|{'app319.css','app319.js'}:
        result['/static/'+file]=((WEB/file).read_bytes(),'text/css' if file.endswith('.css') else 'text/javascript')
    entry=(WEB/'app319.html').read_bytes()
    studio=(WEB/'member.html').read_bytes().replace(b'<body>',b'<body data-mobile="1">')
    studio=studio.replace(b'</head>',b'<script defer src="/static/app319.js"></script></head>')
    result['/']=(entry,'text/html')
    result['/studio']=(studio,'text/html')
    return result


@contextmanager
def bridge(tls,port,host):
    ensure(getattr(tls,'shapemygym_pin',None),'Die gespeicherte Serverkennung fehlt.')
    netz318.host(host)
    with Window((netz318.LOCAL,0),Page) as s:
        s.guard=threading.Lock()
        s.closed=False
        s.remote=s.local=''
        s.secret=secrets.token_urlsafe(32)
        s.addr=netz318.LOCAL+':'+str(s.server_port)
        s.url='http://'+s.addr+'/#'+s.secret
        s.tls,s.port,s.host=tls,port,host
        s.pages=pages()
        try:yield s
        finally:
            with s.guard:
                s.closed=True
                s.leave()


def direct(s):
    ensure(sys.stdin.isatty(),'Für die verdeckte Kennworteingabe ein eigenes Startfenster öffnen.')
    login=input('Anmeldename des Testmitglieds  ').strip()
    with warnings.catch_warnings():
        warnings.simplefilter('error',getpass.GetPassWarning)
        s.signin(login,getpass.getpass('Mitgliedskennwort  '))


def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    source=parser.add_mutually_exclusive_group()
    source.add_argument('--devices',type=Path,help='Ordner für importierte Geräteprofile')
    source.add_argument('--root',type=Path,help='Lokaler Übungsordner der Zentrale')
    parser.add_argument('--device',choices=DEVICES,default=DEVICES[0])
    parser.add_argument('--anmelden',action='store_true',help='Im Startfenster mit Mitgliedskennwort anmelden')
    args=parser.parse_args()
    stop=threading.Event()
    print('ShapeMyGym · Mitglieder-App · '+args.device+' · Nur erfundene Testdaten verwenden.',flush=True)
    with bridge(*configuration(args.device,devices=args.devices,root=args.root)) as s:
        if args.anmelden:direct(s)
        for sig in (signal.SIGTERM,signal.SIGINT):
            signal.signal(sig,lambda *unused:stop.set())
        ensure(webbrowser.open(s.url),'Kein Browser verfügbar.')
        print('Startfenster offen lassen. Zum Beenden Strg+C drücken.',flush=True)
        s.timeout=.3
        end=time.monotonic()+mobile.DEVICE_TTL
        while not stop.is_set() and time.monotonic()<end:
            s.handle_request()
            # Dem Browser Zeit für die neutrale Abschlussseite lassen.
            if not s.secret:
                end=s.until+45 if s.remote else min(end,time.monotonic()+45)


if __name__=='__main__':
    try:main()
    except (KeyboardInterrupt,EOFError):sys.exit('Anmeldung beendet.')
    except AppError as err:sys.exit(str(err))
    except ssl.SSLError:sys.exit('Zertifikat oder Serverkennung prüfen. Geräteprofil erneut übernehmen.')
    except Exception:sys.exit(NETWORK)
