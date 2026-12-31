"""Einmaliger lokaler Einrichtungsdialog. Der Browser erhält keinen allgemeinen Dateizugriff."""
import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import re
import secrets
import sys
import threading
import time
import webbrowser

from app.server import Handler,LocalServer
from app import zentrale318 as center,geraet318 as device,server_backup,wechsel320
from app.erneuerung318 import inspect_profiles
from app.common import ensure,AppError,strict_json
from zentrale318 import signals,run

WEB=center.ROOT/'web'


class Client(LocalServer):
    def handle_error(self,*unused):pass


class Setup:
    def __init__(self,root,devices):
        self.root=Path(root).absolute()
        self.devices=Path(devices).absolute()
        self.launch=threading.Event()
        self.guard=threading.Lock()
        self.deadline=time.monotonic()+1800

    def state(self):
        existing=center.load(self.root,True)
        cert=inspect_profiles(self.root)
        live=center.redacted(self.root)
        return dict(config=existing or dict(revision=None,value=center.DEFAULTS),cert=cert,
                    change=wechsel320.status(self.root),pending=device.pending(self.devices),
                    devices=device.inventory(self.devices),running=bool(live and live['active']))

    def action(self,data):
        ensure(type(data) is dict and type(data.get('op')) is str)
        with self.guard:
            ensure(not self.launch.is_set() and time.monotonic()<self.deadline,
                   'Einrichtung beendet. Starter 49 erneut öffnen.',status=403)
            op=data['op']
            if op=='state' and data.keys()=={'op'}:return self.state()
            if op=='check' and data.keys()=={'op','settings'}:
                return center.preflight(center.directory(self.root,True),data['settings'])
            if op=='save' and data.keys()=={'op','settings','confirm','revision'}:
                center.save(self.root,data['settings'],data['revision'],data['confirm'])
                return self.state()
            if op=='launch' and data.keys()=={'op','revision'}:
                rec=center.load(self.root)
                ensure(rec['revision']==data['revision'],'Änderung erkannt. Einstellungen erneut laden.')
                center.preflight(self.root,rec['value'])
                self.launch.set()
                return dict(launch=True)
            if op=='prepare' and data.keys()=={'op','hours','revision'}:
                ensure(type(data['revision']) is str,'Einstellungen erneut laden.')
                return wechsel320.prepare(self.root,data['hours'],data['revision'])
            if op in ('commit','cancel') and data.keys()=={'op','id','confirmed'}:
                ensure(data['confirmed'] is True,'Änderung ausdrücklich bestätigen.')
                return (wechsel320.commit if op=='commit' else wechsel320.cancel)(self.root,data['id'])
            if op in ('activate','discard') and data.keys()=={'op','device','id','confirmed'}:
                ensure(data['confirmed'] is True,'Gerätewechsel ausdrücklich bestätigen.')
                return device.finish(self.devices,data['device'],data['id'],discard=op=='discard')
            if op=='next' and data.keys()=={'op','device','revision','id'}:
                ensure(center.load(self.root)['revision']==data['revision'] and type(data['id']) is str,'Einstellungen erneut laden.')
                return device.export(self.root,data['device'],prepared=data['id'])
            if op=='export' and data.keys()=={'op','device','revision'}:
                ensure(center.load(self.root)['revision']==data['revision'],'Einstellungen erneut laden.')
                return device.export(self.root,data['device'])
            if op=='preview' and data.keys()=={'op','file','code'}:
                return dict(info=device.unpack(data['file'],data['code'])[0])
            if op=='install' and data.keys()=={'op','file','code','device','replace'}:
                return device.install(self.devices,data['file'],data['code'],data['device'],data['replace'])
            raise AppError('Unbekannter Auftrag.',status=403)


class Wizard(Handler):
    timeout=6
    def do_GET(self):
        if self.headers.get_all('Host')!=[self.server.addr]:return self.output(403,{})
        asset=self.server.pages.get(self.path)
        if not asset:return self.output(404,{})
        self.output(200,*asset)

    def do_POST(self):
        try:
            h=self.headers
            ensure(self.path=='/setup' and h.get_all('Host')==[self.server.addr] and
                   h.get_all('Origin')==['http://'+self.server.addr] and
                   h.get_all('X-Start')==[self.server.secret],'Startadresse prüfen.',status=403)
            ensure(h.get_all('Content-Type')==['application/json'] and
                   not h.get_all('Transfer-Encoding') and len(h.get_all('Content-Length',[]))==1)
            size=h['Content-Length']
            ensure(re.fullmatch('[0-9]{1,6}',size) and 0<int(size)<=100000,'Dateigröße prüfen.')
            result=self.server.setup.action(strict_json(self.rfile.read(int(size))))
            status=200
        except AppError as err:result,status=dict(error=str(err)),err.status
        except server_backup.BackupError:result,status=dict(error='Verschlüsselung und Dateiablage prüfen.'),400
        except Exception:result,status=dict(error='Einrichtung fehlgeschlagen. Private Ordner, Geräteprofil und Zugriffsrechte prüfen.'),400
        self.output(status,result)


@contextmanager
def wizard(root,devices):
    with Client((center.LOCAL,0),Wizard) as httpd:
        httpd.addr=f'{center.LOCAL}:{httpd.server_port}'
        httpd.secret=secrets.token_urlsafe(32)
        httpd.url='http://'+httpd.addr+'/#'+httpd.secret
        httpd.setup=Setup(root,devices)
        httpd.pages={'/':((WEB/'einrichtung318.html').read_bytes(),'text/html'),
                     '/marke.svg':((center.ROOT/'Marke/ShapeMyGym-auf-Hell.svg').read_bytes(),'image/svg+xml')}
        for suffix,mime in (('js','text/javascript'),('css','text/css')):
            httpd.pages['/start.'+suffix]=((WEB/('einrichtung318.'+suffix)).read_bytes(),mime)
        thread=threading.Thread(target=httpd.serve_forever,args=(.15,),daemon=True)
        thread.start()
        try:yield httpd
        finally:
            httpd.shutdown()
            thread.join()


def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('--root',type=Path,default=center.DEFAULT)
    parser.add_argument('--devices',type=Path,default=center.DEVICES)
    args=parser.parse_args()
    stop=threading.Event()
    signals(stop)
    if os.name!='nt':os.umask(0o077)
    with wizard(args.root,args.devices) as httpd:
        print('ShapeMyGym 3.25.0 · Einrichtung für 30 Minuten geöffnet. Strg+C beendet die Einrichtung.',flush=True)
        ensure(webbrowser.open(httpd.url),'Browser nicht verfügbar. Lokales Desktopkonto verwenden.')
        while not stop.wait(.25):
            if httpd.setup.launch.is_set() or time.monotonic()>=httpd.setup.deadline:break
    if not stop.is_set() and httpd.setup.launch.is_set():
        run(args.root,stop,desktop=True)


if __name__=='__main__':
    try:main()
    except AppError as e:sys.exit(str(e))
    except Exception:sys.exit('Dienst nicht gestartet. Profil und Berechtigungen prüfen.')
