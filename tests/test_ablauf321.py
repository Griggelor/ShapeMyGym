"""Geschäftsablauf von Teilzahlung bis zur Wiederherstellung ohne Betriebsbestand."""
import json
from pathlib import Path
import secrets
import tempfile
import unittest

from app import daemon315, server_backup as backup, uebernahmeprobe321
from app.uebernahme321 import check, Source
from app.common import today, AppError
from app import notfall318
from app.errors import SessionExpired


class Complete(unittest.TestCase):
    def test_bill_history_unknown_partner_and_assigned_tasks_after_recovery(self):
        with tempfile.TemporaryDirectory() as name:
            folder=Path(name)/'Quelle'
            key=folder/'server.key'
            a,b=uebernahmeprobe321.seed(folder)
            work=Path(name)/'Ersatz'
            secret=secrets.token_urlsafe(27)
            options=dict(target=work,vault=b.parent,key=key)
            dry=notfall318.run(folder,**options)
            self.assertTrue(dry['ok'],dry['code'])
            activated=notfall318.run(folder,**options,confirm=dry['reference'],password=secret,offline=True)
            self.assertTrue(activated['promoted'],activated['code'])
            with daemon315.serve(work) as h:
                s=h.service
                login=s.request('','login',dict(login='admin',password=secret))['session']
                def cmd(op,loc='Nord',**d):
                    return s.request(login,op,dict(d,_site=loc))
                # Solange der Erstbeitrag offen ist, darf niemand die Zuordnung überschreiben.
                self.assertTrue(cmd('vertrag.parties',id=1)['blocked'])
                before=cmd('state')['finance']['invoices'][0]
                self.assertEqual(before['open'],3315)
                cmd('finanz.manual',site='Nord',invoice_id=1,confirmed=True,method='transfer',
                    amount=3315,reference='PROBE-321-REST',version=before['version'])
                parties=cmd('vertrag.parties',id=1)
                self.assertEqual(parties['blocked'],[])
                correction=dict(id=1,action='parties',revision=parties['revision'],version=parties['version'],
                    holder=parties['holder'],payer='Testperson Neu',reason='Schreibfehler',request_id='korrektur-ablauf-321')
                signature=cmd('vertrag.preview',**correction)['proof']
                apply=dict(correction,proof=signature,confirm='yes')
                self.assertFalse(cmd('vertrag.apply',**apply)['repeat'])
                self.assertTrue(cmd('vertrag.apply',**apply)['repeat'])
                for site in ('Nord','Sued'):
                    cmd('leitung.create',location=site,owner='admin',urgent=True,title='Übernahme '+site,
                        due=today(),request_id='uebernahme-321-'+site)
                    view=cmd('studio.task_page',site,filter='urgent',page=0,query='Übernahme')
                    self.assertEqual((view['count'],view['tasks'][0]['title']),(1,'Übernahme '+site))
                self.assertRaises(AppError,cmd,'finance.start','Sued',method='card',invoice_id=3,
                                  request_id='erneuter-zahlungsversuch-321')
            c=work/'sicherungen'/'Dritter.studioarchiv'
            c.parent.mkdir(mode=0o700,exist_ok=True)
            backup.create_backup(work/'bestand',c,work/'server.key')
            change=check(Source(folder,b),Source(work,c))
            self.assertEqual(change['code'],'DIFFERENT',change.get('code'))
            ma,team2=[change['sites'][site] for site in ('Nord','Sued')]
            self.assertEqual(ma['after']['partyChanges'],1)
            self.assertEqual(ma['delta']['openCent'],-3315)
            self.assertEqual(ma['fields']['contracts']['payer'],1)
            self.assertEqual(team2['after']['unknown'],1)
            self.assertTrue(all(v['delta']['urgentTasks']==1 for v in (ma,team2)))
            self.assertNotIn('Testperson Neu',json.dumps(change))
            result=check(Source(work,c))
            self.assertEqual(result['code'],'REVIEW')
            self.assertFalse(result['sites']['Nord']['blockers'],result['sites']['Nord']['blockers'])
            self.assertIn('UNKNOWN',result['sites']['Sued']['blockers'])
            with daemon315.serve(work) as h:
                s=h.service
                self.assertRaises(SessionExpired,s.request,login,'leitung.board',dict(_site='Nord'))
                login=s.request('','login',dict(login='admin',password=secret))['session']
                history=cmd('vertrag.parties',id=1)
                self.assertEqual((history['payer'],history['invoices'][0]['payer']),('Testperson Neu',parties['payer']))
                self.assertTrue(cmd('vertrag.apply',**apply)['repeat'])
