"""Ausfallprobe mit eigenen Prozessen in einem Wegwerfbestand und optionalem Stillstand."""
import argparse
import json
from pathlib import Path
import secrets
import signal
import sys
import tempfile
import threading
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.aufsicht317 import status
from app.team316 import context,exchange as tls,fingerprint
from betrieb316 import ensemble,identifiers
from melder316 import board
from scripts.serverprobe315 import expect,exchange,ready
from scripts.verbundprobe316 import until


def probe(root,hang):
    with ensemble(root,threading.Event(),team_port=0,supervise=True,require=True) as (first,jobs):
        until("Aufsicht aktiv",lambda:status(root)["ok"])
        password=secrets.token_urlsafe(27)
        local=exchange(first,'setup',password=password)['session']
        cli=root/'Teamprofile'/'Team-01'
        device=fingerprint(cli/'station.crt')
        exchange(first,'team.grant',local,user='admin',device=device,hours=1,request_id='aufsicht-grant-01')
        cert=context(cli,False)
        def team_login(info):
            rc,res=tls(cert,info['teamPort'],'',dict(op='login',_site='Nord',login='admin',password=password))
            expect(rc==200,'Neue Teamanmeldung')
            return res['session']
        remote=team_login(first)
        case=exchange(first,'remote.report',local,kind='help',request_id='aufsicht-test-317')['case']
        def matches():
            return [r for r in board(root) if r["id"]==case["id"] and r["site"]=="Nord"]
        until("Testfall empfangen",matches)
        def failure(name,stuck=False):
            before=jobs.copy()
            old=before[name]
            start=time.monotonic()
            if stuck:old.send_signal(signal.SIGSTOP)
            else:old.kill()
            until("Ersetzung "+name,lambda:jobs[name] is not old and status(root)['ok'])
            expect(old.poll() is not None,'Alter Prozess noch vorhanden')
            expect(all(jobs[n] is p and p.poll() is None for n,p in before.items() if n!=name),
                   "Unnötiger Prozesswechsel")
            return round(time.monotonic()-start,3)
        token,keys=identifiers(root)
        result={"readerSeconds":failure('Nord')}
        new_token,new_keys=identifiers(root)
        expect(keys['Nord']!=new_keys['Nord'] and keys['Sued']==new_keys['Sued']
               and token==new_token,'Leserwechsel')
        result["receiverSeconds"]=failure('Alarm',hang)
        expect(identifiers(root)[0]!=token and len(matches())==1,'Wiederanbindung Alarm')
        result["managerSeconds"]=failure('Manager')
        info=ready(jobs['Manager'],root,first)
        expect(info['pid']==jobs['Manager'].pid and info['start']!=first['start'],'Neuer Manager')
        exchange(info,'server.status',local,want=401)
        rc,_=tls(cert,info['teamPort'],remote,dict(op='team.me',_site='Nord'))
        expect(rc==401 and team_login(info)!=remote,'Teamanmeldung nach Wiederanlauf')
        token=exchange(info,'login',login='admin',password=password)['session']
        for site in ('Nord','Sued'):
            detail=exchange(info,'server.status',token,site)
            expect(detail['alarm']['connected'] and detail['edge']['online'],'Anbindung nach Neustart')
            count=sum(c['id']==case['id'] for c in exchange(info,'remote.board',token,site)['cases'])
            expect(count==int(site=='Nord'),'Meldung nach Neustart')
        expect(len(matches())==1 and matches()[0]['ack'] is None,'Keine Doppelmeldung oder ungewollte Quittung')
        state=status(root)
        expect(state['ok'] and state['restarts']==3,'Wiederanlaufzähler')
        result.update(restarts=3,otherReaderStable=True,hangSimulated=hang,oldSessionsDenied=True,
                      newSessions=True,oneOriginalCase=True,receptionUnchanged=True)
    expect(all(p.poll()==0 for p in jobs.values()),'Dienstende')
    return result


if __name__=="__main__":
    arg=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    arg.add_argument('--haenger',action='store_true',help='Alarmempfänger anhalten statt beenden (Linux)')
    args=arg.parse_args()
    if args.haenger and not hasattr(signal,'SIGSTOP'):arg.error('Stillstandsprobe braucht SIGSTOP.')
    with tempfile.TemporaryDirectory(prefix='ShapeMyGym-Aufsicht-') as name:
        print(json.dumps(probe(Path(name),args.haenger),indent=2))
