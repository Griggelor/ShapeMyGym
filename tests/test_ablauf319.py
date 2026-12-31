"""Vertrag, Nebenbuch, Leitung und lokaler App-Zugang gegen dieselbe Zentrale."""
from contextlib import closing
from pathlib import Path
import secrets
import tempfile
import unittest

from app import app319, team316
from app.common import AppError, today
from app.daemon315 import serve
from app.db import connect
from scripts.teamprofil316 import create, executable, native_supported
from tests.test_app319 import member


class Durchlauf(unittest.TestCase):
    @unittest.skipUnless(native_supported() or executable(),'Lokale Testzertifikate erforderlich')
    def test_from_signup_to_refund_and_restart(self):
        with tempfile.TemporaryDirectory() as name:
            folder=Path(name)
            team=folder/'Team'
            device=create(team)[0]
            tls=team316.context(team/device['label'],False)
            tls.shapemygym_pin=team316.fingerprint(team/'Server'/'station.crt')
            password=secrets.token_urlsafe(27)
            pw=secrets.token_urlsafe(27)

            def manage(op='leitung.board',**d):
                return h.service.request(admin,op,dict(d,_site='Nord'))

            def app(route,key='',expected=200,**body):
                if route=='home':body.update(version=1)
                status,response=app319.exchange(tls,h.service.team.port,'127.0.0.1',key,route,body)
                self.assertEqual(status,expected,(route,response.get('code')))
                return response

            def change(action,**fields):
                c=manage('state')['contracts'][0]
                data=dict(action=action,id=c['id'],revision=c['revision319'],
                          request_id=secrets.token_hex(12),**fields)
                proof=manage('vertrag.preview',**data)['proof']
                return manage('vertrag.apply',**data,confirm='yes',proof=proof)

            with serve(folder/'Zentrale',team=team/'Server') as h:
                admin=h.service.request('','setup',dict(password=password))['session']
                member(h.service,'Nord',pw)
                member(h.service,'Sued',pw)
                manage('team.grant',user='admin',device=device['device'],app=True,hours=1,
                       request_id=secrets.token_hex(12))
                session=app('signin',login='nord',password=pw)['device']
                self.assertFalse(app('home',session)['passes'])
                mid=manage('state')['members'][0]['id']
                c=manage('studio.contract',member_id=mid,tariff_id=2,request_id='probe-abschluss-319',confirm='yes')
                self.assertEqual(app('home',session)['passes'][0]['reason'],'Erstzahlung offen')
                app('ticket',session,400,contract_id=c['id'])
                self.assertEqual(manage()['totals']['outstanding'],4490)
                data=dict(site='Nord',invoice_id=c['invoice_id'],confirmed=True,method='transfer',
                          amount=4490,reference='PROBE-319',version=1)
                paid=manage('finanz.manual',**data)
                self.assertFalse(manage()['totals']['outstanding'])
                self.assertFalse(app('home',session)['passes'][0]['reason'])
                self.assertTrue(app('ticket',session,contract_id=c['id'])['qr'])
                change('pause',**{'from':today(),'to':today()})
                self.assertFalse(manage()['totals']['active'])
                self.assertEqual(app('home',session)['passes'][0]['reason'],'Heute nicht aktiv')
                app('ticket',session,400,contract_id=c['id'])
                change('resume')
                self.assertEqual(manage()['totals']['active'],1)
                app('ticket',session,contract_id=c['id'])
                refund=dict(site='Nord',invoice_id=c['invoice_id'],confirmed=True,attempt_id=paid['attempt_id'])
                with self.assertRaises(AppError) as err:
                    manage('finanz.refund',version=2,**refund)
                self.assertEqual(err.exception.code,'FIN_STALE')
                invoice=manage('state')['finance']['invoices'][0]
                self.assertTrue(invoice['review'])
                self.assertEqual(manage()['totals']['checkPayment'],1)
                manage('finanz.refund',version=invoice['version'],**refund)
                app('ticket',session,400,contract_id=c['id'])
                self.assertEqual(manage()['totals']['outstanding'],4490)
                self.assertEqual(manage()['sites'][1]['values']['outstanding'],0)
                task=manage('leitung.create',location='Sued',title='Kontostand prüfen',owner='admin',
                            urgent=True,due=today(),request_id='aufgabe-durchlauf-319')

            with serve(folder/'Zentrale',team=team/'Server') as h:
                admin=h.service.request('','login',dict(login='admin',password=password))['session']
                app('home',session,401)
                self.assertTrue(manage('finanz.manual',**data)['duplicate'])
                self.assertEqual(manage()['totals']['outstanding'],4490)
                self.assertEqual(manage(filter='urgent')['tasks'][0]['id'],task['id'])
                with closing(connect(h.service.path)) as db:
                    self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0],'ok')
                    self.assertFalse(db.execute('PRAGMA foreign_key_check').fetchall())
