"""Lokale Ende-zu-Ende-Probe. Ein eigener beaufsichtigter Prozess, temporäre Daten, optional Echtzeitlauf."""
import argparse
from contextlib import closing
import http.client
import json
import os
from pathlib import Path
import secrets
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.server_backup import available, restore_backup, verify_backup
from app.common import SITES


def expect(ok, name):
    if not ok: raise RuntimeError(name)


def exchange(info, op='', session='', site='Nord', *, want=200, **args):
    addr='127.0.0.1:'+str(info['port'])
    with closing(http.client.HTTPConnection('127.0.0.1',info['port'],timeout=12)) as c:
        if op.startswith('/'):
            c.request('GET',op)
        else:
            c.request('POST','/api',json.dumps(dict(op=op,_site=site,**args)).encode(),
                {'Origin':'http://'+addr,'Content-Type':'application/json','X-Session':session,'X-Start':info['start']})
        r=c.getresponse()
        data=json.loads(r.read())
        expect(r.status==want,op+' HTTP '+str(r.status))
        return data


def ready(proc,root,old=None):
    end=time.monotonic()+65
    while time.monotonic()<end:
        expect(proc.poll() is None,'Dienst beendet')
        try:
            info=json.loads((root/'laufend.json').read_bytes())
            if (not old or info['start']!=old['start']) and exchange(info,'/health/ready')=={'status':'ready'}:
                return info
        except (RuntimeError,OSError,http.client.HTTPException):
            pass
        time.sleep(.2)
    raise RuntimeError('Dienststart')


def status(root,info,token):
    expect(exchange(info,'/health/live')=={'status':'live'},'Liveness')
    expect(exchange(info,'/health/ready')=={'status':'ready'},'Bereitschaft')
    for site in SITES:
        d=exchange(info,'server.status',token,site)
        expect(d['ready'] and not d['failures'] and len(d['siteChecks'])==2, 'Standortprüfung')
        expect(d['enabled'] and d['lastBackup']['bytes']>0,'Sicherung')
    expect((root/'laufend.json').is_file(),'Startdatei')


def trial(root,duration,interval):
    password=secrets.token_urlsafe(27)
    expect(available(),'Sicherungsbibliothek fehlt')
    # Der überwachte Dienst und seine Testdaten entstehen nur in diesem privaten Wegwerfverzeichnis.
    cmd=[sys.executable,'-B',str(ROOT/'server315.py'),'--root',str(root),'--auto-backup','--watch',
         '--interval',str(interval)]
    with subprocess.Popen(cmd,cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name=='nt' else 0) as proc:
        try:
            first=ready(proc,root)
            expect(exchange(first,'info')['fresh'],'Startbestand')
            session=exchange(first,'setup',password=password)['session']
            status(root,first,session)
            item=exchange(first,'remote.report',session,request_id='start-probe-315',kind='help')['case']
            expect(item['state']=='waiting','Meldung')
            start=time.monotonic()
            expect(first['pid']!=proc.pid and first['pid']>1,'Kindprozess')
            os.kill(first['pid'],signal.SIGTERM if os.name=='nt' else signal.SIGKILL)
            info=ready(proc,root,first)
            elapsed=round(time.monotonic()-start,3)
            expect(info['pid']!=first['pid'],'Prozesswechsel')
            exchange(dict(info,start=first['start']),'info',want=403)
            exchange(info,'server.status',session,want=401)
            token=exchange(info,'login',login='admin',password=password)['session']
            status(root,info,token)
            board=exchange(info,'remote.board',token)
            expect(len(board['cases'])==1 and board['cases'][0]['id']==item['id'],'Wiederanlauf')
            expect(not exchange(info,'remote.board',token,'Sued')['cases'],'Standortgrenze')
            case=board['cases'][0]
            accepted=exchange(info,'remote.ack',token,request_id='acknowledge-315',
                              id=case['id'],revision=case['revision'])['case']
            expect(accepted['state']=='accepted','Quittung')
            final=exchange(info,'remote.close',token,request_id='close-probe-315',outcome='resolved',
                           id=case['id'],revision=accepted['revision'])['case']
            expect(final['state']=='closed','Abschluss')
            vault=root/'sicherungen'
            key=root/'server.key'
            archive=max(vault.glob('*.studioarchiv'),key=lambda f:f.stat().st_mtime_ns)
            verify_backup(archive,key)
            target=root/'probe'/'bestand'
            target.parent.mkdir(mode=0o700)
            restore_backup(archive,target,key)
            with closing(sqlite3.connect(target/'manager.sqlite3')) as db:
                expect(db.execute("SELECT COUNT(*) FROM users WHERE login='admin'").fetchone()[0]==1,
                       'Wiederhergestellte Leitung')
                row=db.execute("SELECT value FROM meta WHERE key=?",('remote.1.Nord.live.'+item['id'],)).fetchone()
                restored=json.loads(row[0]) if row else {}
                expect(all(restored.get(k)==item[k] for k in ('site','id','kind','state','created')),
                       'Gesicherte offene Fallakte')
            print(json.dumps(dict(restartSeconds=elapsed,oldLaunchRejected=True,oldSessionRejected=True,
                  restored=True,isolated=True,closed=True)),flush=True)
            begin=renew=time.monotonic()
            cycles=0
            next_print=begin
            while True:
                if time.monotonic()-renew>=14400:
                    exchange(info,'logout',token)
                    token=exchange(info,'login',login='admin',password=password)['session']
                    renew=time.monotonic()
                status(root,info,token)
                cycles+=1
                age=time.monotonic()-begin
                if time.monotonic()>=next_print or age>=duration:
                    print(json.dumps(dict(realSeconds=round(age,2),cycles=cycles,
                          archives=len(list(vault.glob('*.studioarchiv'))),completed=age>=duration)),flush=True)
                    next_print=time.monotonic()+900
                if age>=duration:
                    break
                time.sleep(min(30,duration-age))
            for site in SITES:
                expect(exchange(info,'server.status',token,site)['daily'],'Tageslauf')
            verify_backup(max(vault.glob('*.studioarchiv'),key=lambda f:f.stat().st_mtime_ns),key)
        finally:
            if proc.poll() is None:
                if os.name=='nt':proc.send_signal(signal.CTRL_BREAK_EVENT)
                else:proc.terminate()
                try:proc.wait(timeout=45)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
                    raise RuntimeError('Dienstende')
        expect(proc.returncode==0 and not (root/'laufend.json').exists(),'Aufräumen')
        print('OK',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--hours',type=int,choices=range(1,169),metavar='1..168')
    parser.add_argument('--seconds',type=int,default=7)
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='ShapeMyGym-Probe-') as name:
        trial(Path(name),args.hours*3600 if args.hours else max(7,args.seconds),900 if args.hours else 60)
