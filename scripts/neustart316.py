"""Nur in einem eigenen Wegwerfbestand. Neustart im Testverbund und optionale Echtzeitprobe."""
import argparse
import json
import os
from pathlib import Path
import secrets
import signal
import sys
import tempfile
import threading
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from betrieb316 import ensemble,identifiers
from server315 import private
from scripts.serverprobe315 import ready,status,expect,exchange
from scripts.verbundprobe316 import SITES,ui_path,until,tls,fingerprint,context
from app.server_backup import verify_backup


def probe(root,seconds):
    # Gültig formatierte, aber veraltete Adressen eines abgebrochenen Starts.
    (root/'alarm').mkdir(mode=0o700)
    for site in SITES:
        private(ui_path(root,site),dict(port=1,key=secrets.token_hex(32),site=site))
    private(root/'alarm'/'laufend.json',dict(port=1,start=secrets.token_urlsafe(27),pipe=secrets.token_hex(32)))
    previous,stations=identifiers(root)
    expect(previous and all(stations.values()),'Vorbereitung alter Startdateien')
    with ensemble(root,threading.Event(),team_port=0,watch=True,require=True) as (first,jobs):
        now,actual=identifiers(root)
        expect(now and now!=previous and all(actual[s] and actual[s]!=stations[s] for s in SITES),'Startdateien')
        ready(jobs['Manager'],root)
        password=secrets.token_urlsafe(27)
        token=exchange(first,'setup',password=password)['session']
        client=root/'Teamprofile'/'Team-01'
        device=fingerprint(client/'station.crt')
        exchange(first,'team.grant',token,user='admin',device=device,hours=1,request_id='neustart-grant-01')
        cert=context(client,False)
        def team_login(info):
            rc,res=tls(cert,info['teamPort'],'',dict(op='login',_site='Nord',login='admin',password=password))
            expect(rc==200,'Neue Teamanmeldung')
            return res['session']
        old=team_login(first)
        case=exchange(first,'remote.report',token,kind='reader',request_id='restart-test-316')['case']
        def linked(info,token):
            for site in SITES:
                view=exchange(info,'server.status',token,site)
                if not (view['edge']['online'] and view['alarm']['connected'] and not view['alarm']['pending']):return False
            return True
        until('Erste Verbindung',lambda:linked(first,token))
        t=time.monotonic()
        expect(first['pid']!=jobs['Manager'].pid and first['pid']>1,'Eigene Testinstanz')
        os.kill(first['pid'],signal.SIGTERM if os.name=='nt' else signal.SIGKILL)
        info=ready(jobs['Manager'],root,first)
        expect(info['pid']!=first['pid'],'Neuer Prozess')
        exchange(info,'server.status',token,want=401)
        refused,_=tls(cert,info['teamPort'],old,dict(op='team.me',_site='Nord'))
        expect(refused==401,'Alte Teamsitzung')
        expect(team_login(info)!=old,'Neue Sitzung')
        def login():return exchange(info,'login',login='admin',password=password)['session']
        token=login()
        until('Wiederanbindung',lambda:linked(info,token))
        elapsed=round(time.monotonic()-t,3)
        board=exchange(info,'remote.board',token)
        expect(len(board['cases'])==1 and board['cases'][0]['id']==case['id'],'Bestehende Meldung')
        expect(not exchange(info,'remote.board',token,'Sued')['cases'],'Standorttrennung')
        print(json.dumps(dict(staleFilesReplaced=True,secondsToReconnected=elapsed,oldSessionsDenied=True,
                              teamLogin=True,readers=2,alarmConnected=True,oneCase=True)),flush=True)
        started=renew=next_report=time.monotonic()
        count=0
        while True:
            if time.monotonic()-renew>=14400:
                exchange(info,'logout',token)
                token=login()
                renew=time.monotonic()
            expect(all(p.poll() is None for p in jobs.values()),'Prozessausfall')
            status(root,info,token)
            expect(linked(info,token),'Verbindung unterbrochen')
            count+=1
            duration=time.monotonic()-started
            if time.monotonic()>=next_report or duration>=seconds:
                print(json.dumps(dict(cycles=count,realSeconds=round(duration,2),complete=duration>=seconds)),flush=True)
                next_report=time.monotonic()+900
            if duration>=seconds:break
            time.sleep(min(30,seconds-duration))
        verify_backup(max((root/'sicherungen').glob('*.studioarchiv'),key=lambda f:f.stat().st_mtime_ns),root/'server.key')
    expect(all(p.poll()==0 for p in jobs.values()),'Geordnetes Ende')
    print('OK',flush=True)


if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    args.add_argument('--hours',type=int,choices=range(1,169),metavar='1..168')
    with tempfile.TemporaryDirectory(prefix='ShapeMyGym-Neustart-') as name:
        length=args.parse_args().hours
        probe(Path(name),3600*length if length else 0)
