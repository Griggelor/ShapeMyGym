"""Geschützte Klärung, konkurrierende Bearbeitung und Rückspiel mit isolierten Daten."""
from contextlib import closing
from pathlib import Path
import json
import sqlite3
import tempfile
import threading
import unittest

import restore
from app import abgleich321, altfaelle3222 as cases, db, studio
from app.common import sim_time, AppError
from app.server import Service
from tests.altfaelle3222 import add,seed


class Cases(unittest.TestCase):
    def setUp(self):
        self.enterContext(sim_time('2026-03-29T00:15'))
        self.path=Path(self.enterContext(tempfile.TemporaryDirectory()))/'studio.sqlite3'
        self.s=Service(self.path)
        a,b=seed(self.s,1)
        self.cid,self.original=a[0]
        self.other=b[0]
        self.session=self.login('admin')
        self.conn=self.enterContext(closing(db.connect(self.path)))
        self.n=0

    def login(self,name):
        return self.s.request('', 'login',dict(login=name))['session']

    def req(self,op,site='Nord',session=None,**args):
        return self.s.request(session or self.session,'vertrag.legacy'+op,dict(args,_site=site))

    def item(self,**kw):
        return self.req('Detail',contract=self.cid,**kw)

    def form(self,act='assign',**kw):
        detail=self.item()
        self.n+=1
        data=dict(action=act,contract=self.cid,request_id=f'altfall-id-nummer-{self.n}',revision=detail['revision'])
        if act=='close':
            e=detail['evidence']
            data.update(confirmed=True,document=e['document'],invoice=e['invoice'])
        else:
            data.update(owner='admin',due='2026-03-30')
        data.update(kw)
        return data

    def save(self,*args,**kw):
        return self.req('Save',**self.form(*args,**kw))

    def report(self):
        return abgleich321.compact(abgleich321.compare(self.conn,self.conn))

    def test_scoped_list_and_missing_signature(self):
        data=self.req('List')
        self.assertEqual(data['counts'],dict(open=1,done=0,due=1,all=1))
        self.assertEqual(data['items'][0]['contract'],self.cid)
        for text in ('Übungsmitglied','Altbestand','example.invalid','evidence'):
            self.assertNotIn(text,json.dumps(data,ensure_ascii=False))
        self.assertEqual(self.req('List','Sued')['items'][0]['contract'],self.other)
        self.assertEqual(self.req('Detail','Sued',contract=self.other)['owners'],['admin'])
        self.assertEqual(self.item()['errors'],[])

    def test_every_role_and_site(self):
        for login in ('service','mitglied','technik','finanzen','team2'):
            session=self.login(login)
            site='Sued' if login=='team2' else 'Nord'
            for action,data in [('List',{}),('Detail',dict(contract=self.cid)),('Save',self.form())]:
                with self.assertRaises(AppError) as exc:self.req(action,site,session,**data)
                self.assertEqual(exc.exception.status,403)
        with self.assertRaises(AppError):self.req('List','Sued',self.login('leitung2'))
        with self.assertRaises(AppError):self.item(site='Sued')
        with self.assertRaises(AppError):self.req('Save','Sued',**self.form())

    def test_profile_and_simulation_boundaries(self):
        for key,value in [('sim.slot','1'),('profile.v1','sandbox'),('profile.v1','server-local')]:
            self.conn.execute("INSERT INTO meta VALUES(?,?)",(key,value))
            with self.assertRaises(AppError):self.req('List')
            if value=='server-local':
                self.assertEqual(cases.handle(self.conn,dict(role='admin',user='admin',site='Nord',
                    server315=True),'vertrag.legacyList',{})['counts']['all'],1)
            self.conn.execute("DELETE FROM meta WHERE key=?",(key,))

    def test_required_strict_values(self):
        for args in [dict(contract=True),dict(contract=2**65),dict(owner='service'),dict(owner='team2'),
                     dict(owner='niemand'),dict(request_id='kurz'),dict(freitext='x'),dict(revision='a'*64),
                     dict(due='2026-03-28'),dict(due='2027-03-30'),dict(due='2026-02-29'),dict(due=42)]:
            with self.assertRaises(AppError):self.save(**args)
        for args in [dict(page=False),dict(page=0),dict(status='site'),dict(offset=5)]:
            with self.assertRaises(AppError):self.req('List',**args)
        self.assertEqual(self.item()['history'],[])

    def test_berlin_due_date_and_filter(self):
        self.save(due='2026-03-29')
        self.assertEqual(self.req('List',status='due')['counts']['due'],1)
        self.save('defer',due='2027-03-29')
        self.assertEqual(self.req('List',status='due')['items'],[])
        with sim_time('2027-03-29T00:01'):
            self.assertEqual(self.req('List',status='due')['items'][0]['contract'],self.cid)

    def test_ownership_change(self):
        with self.assertRaises(AppError):self.save('close')
        self.save(owner='leitung2')
        for action in ('defer','close'):
            with self.assertRaises(AppError):self.save(action)
        self.req('Save',session=self.login('leitung2'),**self.form('close'))
        self.assertTrue(self.item()['done'])
        with self.assertRaises(AppError):self.save('assign')
        self.save('reopen')
        self.assertFalse(self.item()['done'])
        self.assertEqual(self.item()['version'],3)

    def test_disabled_owner(self):
        self.conn.execute("UPDATE users SET enabled=0 WHERE login='leitung2'")
        self.assertEqual(self.item()['owners'],['admin'])
        with self.assertRaises(AppError):self.save(owner='leitung2')

    def test_evidence_and_confirmation(self):
        self.save()
        for args in [dict(document=True),dict(document=100),dict(invoice=None),dict(invoice=1),
                     dict(confirmed=False),dict(confirmed=1),dict(confirmed='yes')]:
            with self.assertRaises(AppError):self.save('close',**args)
        self.assertEqual(self.item()['version'],1)

    def test_no_replacement_of_purchase_proof(self):
        def originals():
            return [list(map(tuple,self.conn.execute('SELECT * FROM '+t)))
                    for t in ('contracts','docs','fin_invoices','fin_ledger','participants')]
        before=originals()
        self.save()
        self.save('close')
        with self.assertRaises(AppError) as error:
            studio.open_contract(self.conn,dict(user='admin',role='admin',member_id=None,site='Nord'),self.original)
        self.assertEqual(error.exception.status,409)
        self.assertEqual(before,originals())
        self.assertFalse(self.conn.execute("SELECT value FROM meta WHERE key=?",
                                         ('vertrag.v1.abschluss.'+str(self.cid),)).fetchone())

    def test_changed_evidence_opens_again(self):
        self.save()
        self.save('close')
        self.conn.execute("UPDATE docs SET body=body||' Zusatz' WHERE contract_id=?",(self.cid,))
        self.assertFalse(self.item()['done'])
        self.assertTrue(self.item()['changed'])
        self.assertIn('LEGACY',self.report()['Nord']['blockers'])
        self.save('close')
        self.assertEqual(self.req('List',status='done')['counts']['done'],1)

    def test_wrong_document_and_foreign_member(self):
        self.save()
        self.conn.execute("UPDATE docs SET member_id=1 WHERE contract_id=?",(self.cid,))
        self.assertIsNone(self.item()['evidence']['body'])
        with self.assertRaises(AppError):self.save('close')
        self.conn.execute("DELETE FROM docs WHERE contract_id=?",(self.cid,))
        with self.assertRaises(AppError):self.save('close')

    def test_wrong_finances_and_party(self):
        self.save()
        payload=self.form('close')
        ctx=dict(user='admin',role='admin',site='Nord')
        for sql in ["UPDATE fin_invoices SET dispute=1","UPDATE fin_invoices SET review='offen'",
                    "UPDATE fin_invoices SET amount=amount+1","UPDATE fin_invoices SET member_id=1",
                    "UPDATE fin_invoices SET initial=0","DELETE FROM participants"]:
            self.conn.execute("SAVEPOINT probe")
            self.conn.execute(sql+" WHERE contract_id=?",(self.cid,))
            item=cases.handle(self.conn,ctx,'vertrag.legacyDetail',dict(contract=self.cid))
            self.assertTrue(item['errors'],sql)
            with self.assertRaises(AppError):
                cases.handle(self.conn,ctx,'vertrag.legacySave',dict(payload,revision=item['revision']))
            self.conn.execute("ROLLBACK TO probe")
            self.conn.execute("RELEASE probe")
        self.save('close')

    def test_unsettled_payment_and_journal(self):
        self.save()
        iid=self.item()['evidence']['invoice']
        self.conn.execute("""INSERT INTO fin_attempts(invoice_id,method,amount,status,created,updated)
                          VALUES(?,'Karte',4490,'unknown','a','b')""",(iid,))
        with self.assertRaises(AppError):self.save('close')
        self.conn.execute("DELETE FROM fin_attempts WHERE invoice_id=?",(iid,))
        self.conn.execute("UPDATE fin_ledger SET amount=amount+1 WHERE invoice_id=?",(iid,))
        with self.assertRaises(AppError):self.save('close')

    def test_no_invoice_when_free(self):
        self.conn.execute('UPDATE tariffs SET fee=0,price=0 WHERE id=7')
        self.cid,_=add(self.conn,'Nord',100,7)
        self.assertIsNone(self.item()['evidence']['invoice'])
        self.save()
        self.save('close')
        self.assertTrue(self.item()['done'])

    def test_invalid_proof_never_cleared(self):
        self.conn.execute('INSERT INTO meta VALUES(?,?)',('vertrag.v1.abschluss.'+str(self.cid),'bad'))
        self.save()
        with self.assertRaises(AppError):self.save('close')
        self.assertIn('LEGACY',self.report()['Nord']['blockers'])

    def test_lost_reply_and_new_service(self):
        data=self.form()
        self.assertFalse(self.req('Save',**data)['replay'])
        self.s=Service(self.path)
        self.session=self.login('admin')
        self.assertTrue(self.req('Save',**data)['replay'])
        with self.assertRaises(AppError):self.req('Save',**dict(data,owner='leitung2'))
        with self.assertRaises(AppError):self.req('Save',session=self.login('leitung2'),**data)
        self.assertEqual(self.item()['version'],1)

    def test_stale_after_change(self):
        self.save()
        item=self.form('close')
        self.conn.execute("UPDATE participants SET holder='Andere Person' WHERE contract_id=?",(self.cid,))
        with self.assertRaises(AppError) as exc:self.req('Save',**item)
        self.assertEqual(exc.exception.status,409)

    def test_two_services_one_version(self):
        second=Service(self.path)
        other=second.request('','login',dict(login='leitung2'))['session']
        sync=threading.Barrier(2)
        results=[]
        def run(s,session,args):
            with sim_time('2026-03-29T00:20'):
                sync.wait(timeout=10)
                try:
                    results.append(s.request(session,'vertrag.legacySave',dict(args,_site='Nord'))['version'])
                except AppError as exc:
                    results.append(exc.status)
        threads=[threading.Thread(target=run,args=args) for args in [
            (self.s,self.session,self.form()),(second,other,self.form(owner='leitung2'))]]
        for t in threads:t.start()
        for t in threads:t.join(20)
        self.assertEqual(sorted(results),[1,409])
        self.assertEqual(len(self.item()['history']),1)

    def test_rollback_failed_journal(self):
        self.conn.execute("""CREATE TRIGGER broken BEFORE INSERT ON audit
                           BEGIN SELECT RAISE(ABORT,'Testabbruch'); END""")
        with self.assertRaises(sqlite3.IntegrityError):self.save()
        self.assertEqual(self.item()['version'],0)
        self.conn.execute("DROP TRIGGER broken")
        self.save()

    def test_reviewed_count_keeps_raw_marker_and_other_blockers(self):
        self.save()
        self.save('close')
        report=self.report()
        m=report['Nord']
        self.assertEqual(m['before']['oldReferences'],1)
        self.assertEqual(m['before']['legacyReviewed'],1)
        self.assertNotIn('LEGACY',m['blockers'])
        self.assertIn('PARTNER_CHECK',m['blockers'])
        self.assertIn('LEGACY',report['Sued']['blockers'])
        self.assertNotIn('Übungsmitglied',json.dumps(report,ensure_ascii=False))
        m['after']['legacyReviewed']=2
        self.assertIsNone(abgleich321.compact(report))

    def test_comparison_and_restore(self):
        self.save()
        self.save('close')
        snap=restore.create_backup(self.path)
        self.save('reopen')
        with closing(sqlite3.connect(snap)) as old:
            m=abgleich321.compare(old,self.conn)['Nord']
            self.assertEqual(m['delta'],dict(legacyReviewed=-1))
            self.assertEqual(m['records']['legacyHistory']['added'],1)
            self.assertIn('LEGACY',m['blockers'])
            for word in ('Altbestand','leitung2','admin','V-','Übungsmitglied'):
                self.assertNotIn(word,json.dumps(m,ensure_ascii=False))
        self.conn.close()
        restore.restore_backup(self.path,snap)
        self.assertTrue(self.item()['done'])

    def test_damaged_journal_and_missing_history(self):
        self.save()
        self.save('close')
        for sql in ["DELETE FROM audit WHERE action='Altfall bearbeitet'",
                    "DELETE FROM meta WHERE key GLOB 'altfall3222.*'",
                    "UPDATE meta SET value=replace(value,'admin','leitung2') WHERE key GLOB 'altfall3222.*'"]:
            self.conn.execute("SAVEPOINT probe")
            self.conn.execute(sql)
            with self.assertRaises(AppError):cases.verify_history(self.conn)
            with self.assertRaises(abgleich321.ComparisonError):self.report()
            with self.assertRaises(AppError):restore.inspect_database(self.conn,'demo')
            self.conn.execute("ROLLBACK TO probe")
            self.conn.execute("RELEASE probe")

    def test_paging_no_duplicates(self):
        for n in range(2,19):add(self.conn,'Nord',n)
        first=self.req('List')
        second=self.req('List',page=100)
        self.assertEqual((len(first['items']),len(second['items']),second['page']),(15,3,2))
        self.assertEqual(len({i['contract'] for i in first['items']+second['items']}),18)

    def test_scoped_paging_after_migration_conflict_and_restore(self):
        ids = {'Nord':[self.cid], 'Sued':[self.other]}
        for site in ids:
            ids[site].extend(add(self.conn,site,n)[0] for n in range(2,19))
        def originals(conn):
            return list(conn.execute("SELECT id,request_id,pause_from,pause_to FROM contracts ORDER BY id"))
        before = list(map(tuple, originals(self.conn)))
        # Unterstützter Altbestand vor Einführung der Standortverknüpfungen.
        self.conn.execute("DROP TABLE access_links")
        self.conn.close()
        self.s = Service(self.path)
        self.session = self.login('admin')
        first = self.req('List')
        sued = self.req('List','Sued')
        self.assertNotEqual(first['snapshot'],sued['snapshot'])
        self.assertRaises(AppError,self.req,'List','Sued',page=2,snapshot=first['snapshot'])
        self.save()
        self.save('close')
        with self.assertRaises(AppError) as changed:
            self.req('List',page=2,snapshot=first['snapshot'])
        self.assertEqual(changed.exception.status,409)
        self.assertEqual(self.req('List','Sued',page=2,snapshot=sued['snapshot'])['snapshot'],sued['snapshot'])
        saved = self.item()['history']
        snap = restore.create_backup(self.path)
        self.save('reopen')
        restore.restore_backup(self.path,snap)
        self.s = Service(self.path)
        self.session = self.login('admin')
        self.assertEqual(self.item()['history'],saved)
        self.assertTrue(self.item()['done'])
        for site,known in ids.items():
            first = self.req('List',site)
            second = self.req('List',site,page=2,snapshot=first['snapshot'])
            self.assertEqual([x['contract'] for x in first['items']+second['items']],
                             [x for x in known if x!=self.cid])
        with closing(db.connect(self.path)) as conn:
            self.assertEqual(before,list(map(tuple,originals(conn))))
