"""Interne Übungsbestände. Die Prüfung verwendet nur neu angelegte temporäre Ordner."""
from datetime import date,timedelta
from pathlib import Path
import secrets
import tempfile
import time

from .common import today, AppError, ensure
from .daemon315 import serve
from . import server_backup as backup


def seed(folder):
    """Erzeugt zwei unterschiedliche Sicherungen im neuen, leeren Übungsordner."""
    folder=Path(folder)
    folder.mkdir(mode=0o700,parents=False,exist_ok=False)
    vault=folder/'Vergleich'
    vault.mkdir(mode=0o700)
    a,b=vault/'Vorher.studioarchiv',vault/'Nachher.studioarchiv'
    key=folder/'server.key'
    backup.create_key(key)
    password=secrets.token_urlsafe(27)
    with serve(folder) as h:
        s=h.service
        admin=s.request('','setup',dict(password=password))['session']
        for i,site in enumerate(('Nord','Sued','Sued')):
            mid=s.request(admin,'studio.member',dict(_site=site,name='Archiv Test '+str(i),
                          email=f'probe{i}@example.invalid',birth='1990-04-04'))['id']
            s.request(admin,'studio.contract',dict(_site=site,member_id=mid,tariff_id=2 if not i else 12,
                      request_id='archiv-auftrag-321-'+str(i),confirm='yes'))
    backup.create_backup(folder/'bestand',a,key)
    # Die Archivzeit hat Sekundenauflösung. Beide Übungsstände klar trennen.
    started=time.time()
    with serve(folder) as h:
        s=h.service
        admin=s.request('','login',dict(login='admin',password=password))['session']
        def cmd(op,loc='Nord',**d):
            return s.request(admin,op,dict(d,_site=loc))
        start=date.fromisoformat(today())+timedelta(days=12)
        cmd('studio.change','Sued',action='pause',id=3,confirm='yes',
            **{'from':start.isoformat(),'to':(start+timedelta(days=11)).isoformat()})
        pay=s.backend.pay['Sued']

        class LoseConfirmation:
            def create(self,*args,**kwargs):
                pay.create(*args,**kwargs)
                raise TimeoutError('Übung zur ausbleibenden Rückmeldung')

        s.backend.pay['Sued']=LoseConfirmation()
        try:
            result=cmd('finance.start','Sued',method='card',invoice_id=3,request_id='offene-zuordnung-321')
        finally:
            s.backend.pay['Sued']=pay
        ensure(result['status']=='unknown','Übung zur unklaren Zahlung prüfen.')
        cmd('finanz.manual',site='Nord',invoice_id=1,confirmed=True,method='transfer',
            amount=1175,reference='PROBE-ARCHIV',version=1)
        cmd('finanz.hold','Sued',site='Sued',invoice_id=2,until=today(),reason='Rücksprache',version=1)
        try:
            cmd('finance.start','Sued',method='card',invoice_id=3,request_id='nicht-erneut-senden-321')
        except AppError:
            pass
        else:
            raise RuntimeError('Sperre des Folgeauftrags prüfen.')
    remaining=int(started)+1.01-time.time()
    if 0 < remaining <= 1.01:time.sleep(remaining)
    backup.create_backup(folder/'bestand',b,key)
    return a,b


def exercise(*,cancel=None):
    """Nur synthetische Daten. Keine Dateiauswahl und keine bestehenden Bestände."""
    from . import uebernahme321 as transfer
    if cancel and cancel():
        return dict(code='CANCELLED',mode='DEMO',at=transfer.now(),durationMs=0)
    with tempfile.TemporaryDirectory(prefix='ShapeMyGym-Probe321-') as name:
        root=Path(name)/'Übung'
        left,right=seed(root)
        return transfer.check(transfer.Source(root,left),transfer.Source(root,right),demo=True,cancel=cancel)
