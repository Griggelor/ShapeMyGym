"""Durchgehende Probe mit vier getrennten Diensten, TLS-Teamclient und Wegwerfdaten."""
from contextlib import closing
import http.client
import json
from pathlib import Path
import secrets
import sys
import tempfile
import threading
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from betrieb316 import ensemble, address, private_info, ui_path
from app.team316 import exchange as tls,context,fingerprint
from app.common import SITES
from scripts.serverprobe315 import exchange, expect
from scripts.abgleich316 import sample


def until(name,operation):
    end=time.monotonic()+35
    while time.monotonic()<end:
        result=operation()
        if result:return result
        time.sleep(.25)
    raise RuntimeError(name)


def call(meta,route,header,**payload):
    host='127.0.0.1:'+str(meta['port'])
    with closing(http.client.HTTPConnection('127.0.0.1',meta['port'],timeout=8)) as c:
        c.request('POST','/'+route,json.dumps(payload).encode(),
                  {'Origin':'http://'+host,'Content-Type':'application/json',header:meta.get('start') or meta.get('key')})
        r=c.getresponse()
        expect(r.status==200,route+' nicht verfügbar')
        return json.loads(r.read())


def check(root):
    with ensemble(root,threading.Event(),team_port=0,desktop=False,watch=False,require=True) as (info,jobs):
        alarm=address(root/'alarm',receiver=True)
        readers={s:private_info(ui_path(root,s),s) for s in SITES}
        def notify(route='board',**params):return call(alarm,route,'X-Alarm-Start',**params)
        def reader(site,route='state',**params):return call(readers[site],route,'X-Start',**params)
        until('Alarmempfänger',lambda:notify()['status']=='ready')
        until('Beide Standorte',lambda:all(reader(s)['online'] for s in SITES))
        password=secrets.token_urlsafe(27)
        admin=exchange(info,'setup',password=password)['session']
        def manager(op,site='Nord',**d):return exchange(info,op,admin,site,**d)
        cli=root/'Teamprofile'/'Team-01'
        device=fingerprint(cli/'station.crt')
        manager('team.grant',user='admin',device=device,hours=1,request_id='freigabe-316-01')
        cert=context(cli,False)
        session=''
        def team(op,site='Nord',want=200,**data):
            rc,reply=tls(cert,info['teamPort'],session,dict(data,op=op,_site=site))
            expect(rc==want,op+' unerwartete Antwort '+str(rc))
            return reply
        session=team('login',login='admin',password=password)['session']
        team('remote.board','Sued',want=403)
        team('finance.run',want=403)
        member=manager('studio.member',name='Testperson Nord',email='probe@example.invalid',birth='1990-01-01')
        contract=manager('studio.contract',member_id=member['id'],tariff_id=4,request_id='vertrag-316-01',confirm='yes')
        pay=manager('finance.pay',invoice_id=contract['invoice_id'],method='card',amount=8990,request_id='karte-316-01')
        expect(manager('finance.probe',attempt_id=pay['attempt_id'],result='paid')['status']=='paid','Testzahlung')
        def scan(door):
            qr=manager('access.issue',contract_id=contract['id'])['token']
            return reader('Nord','scan',token=qr,door=door,at=int(time.time()*1000))
        result=scan('no_contact')
        expect(result['result']=='no_contact','Ausgebliebener Kontakt')
        def event(state):
            return next((c for c in notify()['cases'] if c['site']=='Nord' and c['kind']=='contact'
                         and c['state']==state),None)
        case=until('Alarmzustellung',lambda:event('waiting'))
        expect(not manager('remote.board','Sued')['cases'],'Standorttrennung')
        notify('ack',site='Nord',id=case['id'],revision=case['revision'])
        expect(event('waiting')['ack'] is not None,'Empfang')
        live=team('remote.board')['cases'][0]
        expect(live['state']=='waiting' and live['id']==case['id'],'Empfang ist keine Fallübernahme')
        accepted=team('remote.ack',request_id='uebernahme-316',id=case['id'],revision=live['revision'])['case']
        until('Übernahme',lambda:event('accepted'))
        close=dict(request_id='abschluss-316',id=case['id'],revision=accepted['revision'],outcome='checked')
        team('remote.close',want=409,**close)
        manager('access.resolve',id=result['event'],resolution='failed')
        until('Türklärung',lambda:not manager('server.status')['edge']['alarm'])
        team('remote.close',**close)
        expect(team('remote.close',**close)['repeat'],'Doppelter Abschluss')
        until('Abschluss',lambda:event('closed'))
        grant=manager('team.list')['devices'][0]
        manager('team.revoke',id=grant['id'],device=device,request_id='widerrufen-316')
        team('remote.board',want=401)
        expect(all(reader(s)['openings']==0 for s in SITES),'Unerwarteter Impuls')
        expect(all(p.poll() is None for p in jobs.values()),'Dienst beendet')
        report=dict(processes=len(jobs),encryptedTeam=True,contactFailure=True,alarmReceived=True,
                    receiptSeparate=True,otherSiteDenied=True,closeBlockedUntilChecked=True,
                    completedOnce=True,revoked=True,doorPulses=0)
    expect(all(p.poll()==0 for p in jobs.values()),'Geordnetes Ende')
    for s in SITES:
        expect(sample(s)['stimmt_ueberein'] and not sample(s,True)['stimmt_ueberein'],'Journal')
    return dict(report,bothJournalsCompared=True,deliberateErrorsDetected=True)


if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='ShapeMyGym-316-') as name:
        print(json.dumps(check(Path(name)),indent=2))
