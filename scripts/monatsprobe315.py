"""31 vollständig synthetische Tage mit einem unabhängig berechneten Solljournal."""
import csv
from datetime import datetime
import io
import json
from pathlib import Path
import secrets
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.common import sim_time, SITES, TZ
from app.daemon315 import ServerManager, Engine
from app import studio
from app.mollie_api import Order
from app.providers_wire import signature
from scripts.monatsabgleich315 import HEADER, compare


def require(ok, message):
    if not ok:raise RuntimeError(message)


def table(entries):
    buf=io.StringIO()
    writer=csv.writer(buf,delimiter=';')
    writer.writerow(HEADER)
    writer.writerows(entries)
    buf.seek(0)
    return buf


def run(folder):
    service=ServerManager(Path(folder)/'manager.sqlite3')
    engine=Engine(service)
    refs={}
    expected={s:[] for s in SITES}
    try:
        token=service.request('','setup',dict(password=secrets.token_urlsafe(27)))['session']
        def request(name,**d):
            return service.request(token,name,dict(_site=site,**d))
        for day in range(1,32):
            date=f'2026-10-{day:02d}'
            # Auch an der UTC-Monatsgrenze zählt der Berliner Buchungstag.
            with sim_time(date+'T00:15'):
                engine.step()
                require(not engine.failures,'Tageslauf')
                for i,site in enumerate(SITES):
                    ref=site+'-'+str(day)
                    with engine.transaction() as db:
                        mid=studio.create_member(db,site,dict(name='Testkonto '+str(day),
                                  email=f'monat-{ref}@example.invalid',birth='1990-01-01'))
                        invoice=studio.open_contract(db,dict(role='admin',user='admin',site=site,member_id=None),
                            dict(member_id=mid,tariff_id=i*10+7,request_id='vertrag-'+ref,confirm='yes'))['invoice_id']
                    refs[site,invoice]=ref
                    expected[site].append([site,date,ref+'-B',ref,'beitrag',990,0,'EUR'])
                    method='card' if i==0 else 'paypal'
                    args=dict(invoice_id=invoice,method=method,amount=990,request_id=ref)
                    result=request('finance.pay',**args)
                    require(result['status']=='pending','Erste Antwort')
                    payment=Order(method,signature([service.studio,site,ref]),invoice,990)
                    # Rückmeldung geht verloren. Nur der Hintergrundabgleich erfährt vom Ergebnis.
                    failed=day%10==0
                    service.backend.simulate_result(site,payment,'failed' if failed else 'paid')
                    engine.reconcile(site)
                    engine.reconcile(site)
                    detail=request('server.status')
                    require(detail['pending']['n']==0 and detail['daily']['day']==date,'Klärung')
                    if not failed:expected[site].append([site,date,ref+'-Z',ref,'zahlung',-990,0,'EUR'])
                engine.step()
                require(not engine.failures,'Wiederholung')
        results=[]
        for site in SITES:
            original=request('finance.export')
            lines=list(csv.reader(io.StringIO(original['csv'].lstrip(chr(0xfeff))),delimiter=';'))
            require(lines[-1][1]=='Kontrollsumme' and int(lines[-1][8])==2970 and int(lines[-1][9])==0,
                    'Kontrollsumme')
            actual=[]
            for row in lines[1:-1]:
                ref=refs[site,int(row[3])]
                suffix,code={'Erstbeitrag':('-B','beitrag'),'Zahlung':('-Z','zahlung')}[row[6]]
                date=datetime.fromisoformat(row[2].replace('Z','+00:00')).astimezone(TZ).date().isoformat()
                actual.append([row[0],date,ref+suffix,ref,code,row[8],row[9],row[10]])
            check=compare(table(expected[site]),table(actual),site,'2026-10')
            require(check['abweichungen']==0 and check['shapemygym']['anzahl']==59,'Journalvergleich')
            with engine.transaction() as db:
                count=db.execute("SELECT COUNT(*) FROM audit WHERE action='server.daily' AND site=?",(site,)).fetchone()[0]
            require(count==31,'Tagesmarker')
            results.append(dict(site=site,days=count,paymentsPaid=28,paymentsFailed=3,entries=len(actual),
                                balanceCent=original['balance'],differences=check['abweichungen']))
        return dict(month='2026-10',synthetic=True,externalData=False,sites=results)
    finally:
        service.backend.close()


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as folder:
        print(json.dumps(run(folder),ensure_ascii=False,indent=2))
