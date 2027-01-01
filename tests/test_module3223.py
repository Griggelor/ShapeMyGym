"""Abgrenzung der vier Anwendungen, Standortwerte und reproduzierbare Belegungszahlen."""
from contextlib import closing
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

import mitglieder319
import restore
from app import db, message_photo, mobile, operations, settings322, storage3223 as storage
from app import webassets3223 as web
from app.common import AppError, SITES
from app.server import Service
from scripts import modulpruefung3223 as scan
from scripts.mobileprobe39 import request
from tests import test_mobile39
from tests.test_settings322 import session,save
from tests.test_message_photo314 import frame

ROOT=Path(__file__).resolve().parents[1]


class Boundaries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report=scan.inspect()

    def test_inventory_up_to_date(self):
        self.assertEqual(scan.problems(self.report),[])
        self.assertEqual(scan.DEST.read_text(encoding="utf-8"),scan.encoded(self.report))
        self.assertEqual(sum(self.report['counts'].values()),len(self.report['files']))

    def test_entry_points(self):
        for path in ('app/server.py','web/index.html','web/member.html','web/sim/index.html',
                     'app/sim_engine.py','app/operations.py','mitglieder319.py','server315.py',
                     'mobile/ios/Sources/App.swift','mobile/android/app/src/main/java/de/shapemygym/club/AppServer.java'):
            self.assertIn(path,self.report['files'])
        self.assertIn('contracts',self.report['files']['app/studio.py']['tables'])

    def test_configuration_inventory(self):
        for key in ("photoLimits.site","photoLimits.member","brand.1.","brand.receipt.1.",
                    "SHAPEMYGYM_CONTROL_NOTIFY","SHAPEMYGYM_WATCH_RESTART","SHAPEMYGYM_SYSTEM_PYTHON"):
            report=deepcopy(self.report)
            reg=report["registry"]
            if key.startswith("photoLimits."):
                del reg["profiles"]["fields"][key]
            elif key.startswith("brand."):
                reg["storage"]["prefixes"].remove(key)
            else:
                self.assertTrue(reg["process"].pop(key)["internal"])
            self.assertTrue(scan.problems(report),key)
        report=deepcopy(self.report)
        report["files"]["server315.py"]["variables"].append("SHAPEMYGYM_BEISPIEL")
        self.assertIn("Unbekannte Startvariable SHAPEMYGYM_BEISPIEL",scan.problems(report))
        report=deepcopy(self.report)
        report["registry"]["startupReferences"].append("SHAPEMYGYM_BEISPIEL")
        self.assertTrue(scan.problems(report))

    def test_registered_storage_markers(self):
        registry=self.report["registry"]["storage"]
        self.assertEqual(registry["journal"],dict(owner="kontrolljournal330",scope="instance",keys={
            "LAB":"journal330.lab","OWNER":"journal330.owner","POSITION":"journal330.position",
            "TRANSITION":"journal330.transition"}))
        for marker in ("remote.1.","edge.1.","journal330."):
            self.assertEqual(registry["prefixes"].count(marker),1)
            report=deepcopy(self.report)
            report["registry"]["storage"]["prefixes"].remove(marker)
            self.assertIn("Speicherpräfixe",scan.problems(report))
        self.assertEqual(scan.problems(self.report),[])

    def test_journal_schema_and_scope(self):
        for table in ("head","events"):
            report=deepcopy(self.report)
            report["files"]["app/kontrolljournal330.py"]["tables"].remove(table)
            self.assertTrue(scan.problems(report))
        for field in ("owner","scope",*storage.JOURNAL_KEYS):
            report=deepcopy(self.report)
            journal=report["registry"]["storage"]["journal"]
            if field in storage.JOURNAL_KEYS:
                del journal["keys"][field]
            else:
                journal[field]="site"
            self.assertTrue(scan.problems(report))

    def test_unknown_journal_value_is_rejected_without_disclosure(self):
        original=(ROOT/"app/kontrolljournal330.py").read_text(encoding="utf-8")
        for source in (original.replace("journal330.owner","journal330.UnbekannterWert"),
                       original+'\nEXTRA="journal330.UnbekannterWert"\n'):
            report=deepcopy(self.report)
            report["registry"]["storage"]["journal"]["keys"]=scan.journal_markers(source)
            self.assertTrue(scan.problems(report))
            self.assertNotIn("UnbekannterWert",scan.encoded(report))

    def test_only_names_and_positions(self):
        info=scan.collect_py("""import os
VALUE = os.getenv('SHAPEMYGYM_TEST', 'Inhalt darf nicht erscheinen')
db.execute("UPDATE members SET name='Nicht im Bericht'")
Path('beispiel').write_text('Vertraulich')
""")
        self.assertEqual(info['variables'],['SHAPEMYGYM_TEST'])
        self.assertEqual(info['tables'],['members'])
        self.assertEqual(info['locations'],dict(environment=[2],execute=[3],write_text=[4]))
        for needle in ('Inhalt','Nicht im','Vertraulich','beispiel'):
            self.assertNotIn(needle,json.dumps(info))

    def test_disallowed_backend_imports(self):
        for stmt in ('import app.sim_engine as games','from app import lab_store',
                     'from . import simulator','from .twin import feed'):
            report=deepcopy(self.report)
            report['files']['app/studio.py'].update(scan.collect_py(stmt))
            self.assertTrue(scan.problems(report),stmt)

    def test_forbidden_app_call(self):
        report=deepcopy(self.report)
        report['files']['web/member.js'].update(scan.collect_client("call('studio.profileSet',{})",'.js'))
        self.assertTrue(scan.problems(report))
        report=deepcopy(self.report)
        report['registry']['member']['routes']['/v1/admin']='leitung.board'
        self.assertTrue(scan.problems(report))

    def test_unauthorized_browser_storage(self):
        for key in ('localStorage','indexedDB','sessionStorage'):
            report=deepcopy(self.report)
            report['files']['web/member.js'].update(scan.collect_client(key+'.getItem("a")','.js'))
            self.assertTrue(scan.problems(report))

    def test_new_html_reference(self):
        report=deepcopy(self.report)
        report['files']['web/member.html']['assets'].append('reception.js')
        self.assertTrue(scan.problems(report))

    def test_dynamic_classification(self):
        info=scan.collect_client("call('member.'+action);call(act,data);call('access.issue',d)",'.js')
        self.assertEqual(info['calls'],['access.issue','member.*'])
        self.assertIn('dynamicCall',info['locations'])

    def test_portable_and_lab_sets(self):
        for sim,split,expect in [(False,False,web.MEMBER|web.MANAGER),
                (False,True,web.MEMBER|web.MANAGER),(True,True,web.LAB),
                (True,False,web.MEMBER|web.MANAGER|web.LAB)]:
            actual=web.load(ROOT/'web',sim,split)
            self.assertEqual(set(actual),expect)
            self.assertNotIn('monitor317.js',actual)
            self.assertNotIn('native311.js',actual)

    def test_separate_lab_without_manager_files(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            (root/'sim').mkdir()
            for f in web.LAB:(root/f).write_bytes(b'test')
            (root/'sim'/'unbekannt.js').write_bytes(b'zusatz')
            self.assertEqual(set(web.load(root,True,True)),web.LAB)
            with self.assertRaises(FileNotFoundError):web.load(root,False,False)

    def test_qr_compatibility(self):
        qr=(ROOT/'web/access.js').read_bytes()
        self.assertIn(b'function matrix',qr)
        self.assertNotIn(b'call(',qr)
        for folder in ('mobile/Vorschau','mobile/android/app/src/main/assets/club','mobile/ios/Club'):
            self.assertEqual(qr,(ROOT/folder/'static/access.js').read_bytes())
        reception=(ROOT/'web/reception.js').read_text(encoding='utf-8')
        self.assertIn('access.checkin',reception)
        self.assertNotIn('function matrix',reception)
        index=(ROOT/'web/index.html').read_text(encoding='utf-8')
        self.assertLess(index.index('access.js'),index.index('reception.js'))

    def test_separate_test_seat(self):
        pages=mitglieder319.pages()
        self.assertEqual(pages['/static/access.js'][0],(ROOT/'web/access.js').read_bytes())
        self.assertNotIn('/static/reception.js',pages)
        self.assertNotIn('/static/finance.js',pages)
        self.assertIn(b'data-mobile="1"',pages['/studio'][0])

    def test_mobile_listener(self):
        test_mobile39.Mobile.setUp(self)
        self.assertEqual(set(self.server.pairing.http.assets),mobile.FILES)
        self.assertIsNot(self.server.pairing.http.assets,self.server.assets)
        self.server.assets['access.js']=(b'Andere Kopie','text/javascript')
        code,raw,_=request(self.url,'/static/access.js')
        self.assertEqual(code,200)
        self.assertEqual(raw,(ROOT/'web/access.js').read_bytes())
        for name in ('reception.js','finanz319.js','server315.js','sim/world.js'):
            self.assertEqual(request(self.url,'/static/'+name)[0],404)


class Usage(unittest.TestCase):
    def setUp(self):
        self.path=Path(self.enterContext(tempfile.TemporaryDirectory()))/'studio.sqlite3'
        self.s=Service(self.path)
        self.req=session(self.s)
        self.c=self.enterContext(closing(db.connect(self.path)))

    def group(self,site='Nord'):
        result=self.req(_site=site)['storage']['breakdown']
        self.assertEqual(result['site'],site)
        self.assertEqual(result['measuredBytes'],sum(r['bytes'] for r in result['groups']))
        return {r['key']:r for r in result['groups']}

    def test_admin_only(self):
        for user in ('mitglied','service','technik','finanzen'):
            req=session(self.s,user)
            self.assertNotIn('facility',req('state'))
            with self.assertRaises(AppError):req()

    def test_server_limits_are_authoritative(self):
        for loc in SITES:
            bounds=self.req('state',_site=loc)['facility']['limits']
            for k,rule in settings322.RULES.items():
                if 'maximum' in rule:
                    self.assertEqual(bounds[k],{n:rule[n] for n in ('minimum','maximum')})

    def test_measured_areas(self):
        data=self.req()['storage']
        self.assertGreaterEqual(data['databaseBytes'],data['reusableBytes'])
        self.assertEqual(set(self.group()),set(storage.AREAS))
        for t in ('members','contracts','courses','bookings','tasks'):
            count=self.c.execute("SELECT COUNT(*) FROM "+t+" WHERE site='Nord'").fetchone()[0]
            self.assertEqual(count,data[t])

    def test_scope_and_prefix(self):
        with self.assertRaises(AppError):storage.overview(self.c,'all')
        with self.assertRaises(AppError):storage.prefix(storage.CASES,'*')
        with self.assertRaises(AppError):storage.prefix('fremd.','Nord')
        self.assertEqual(storage.profile('Nord'),'facility.1.Nord')
        self.assertEqual(storage.prefix(storage.CASES,'Sued'),'altfall3222.Sued.')

    def test_journal_markers_are_not_site_data(self):
        before={site:self.group(site) for site in SITES}
        for site in SITES:
            for scope in (storage.JOURNAL,*storage.JOURNAL_KEYS.values()):
                with self.assertRaises(AppError):
                    storage.prefix(scope,site)
            for scope in (storage.REMOTE,storage.EDGE):
                self.assertEqual(storage.prefix(scope,site),scope+site+".")
        self.c.executemany("INSERT INTO meta VALUES(?,?)",
                           [(key,"interner Prüfwert") for key in storage.JOURNAL_KEYS.values()])
        for site in SITES:
            self.assertEqual(before[site],self.group(site))
            self.assertNotIn("interner Prüfwert",str(self.req(_site=site)["storage"]))

    def test_exact_unicode_document_bytes(self):
        marker='Übungsbeleg € Nur Test'
        before=self.group()['documents']
        other=self.group('Sued')
        self.c.execute("INSERT INTO docs(site,kind,body) VALUES('Nord','Test',?)",(marker,))
        data=self.group()
        self.assertEqual(data['documents']['bytes']-before['bytes'],len(marker.encode()))
        self.assertEqual(data['documents']['count'],before['count']+1)
        self.assertNotIn(marker,str(data))
        self.assertEqual(other,self.group('Sued'))

    def test_photo_size_without_image_or_member(self):
        before=self.group()['photos']
        other=self.group('Sued')
        photo=frame()
        message_photo.attach(self.c,dict(site='Nord',member_id=1),dict(id=12345678),photo)
        data=self.group()
        p=data['photos']
        self.assertEqual((p['limit'],p['memberLimit']),(24,8))
        self.assertEqual(p['bytes']-before['bytes'],len(operations._dump(photo).encode()))
        self.assertEqual(p['count'],before['count']+1)
        for word in ('12345678',photo['rgb'],'member_id','photo1.'):
            self.assertNotIn(word,str(data))
        self.assertEqual(other,self.group('Sued'))

    def test_separate_mail_namespace(self):
        old=self.group()['mail']
        operations._save(self.c,'Nord','mail',1234,dict(body='Testnachricht'))
        operations._save(self.c,'Nord','mailbox',12,dict(body='Ausnahme'))
        operations._save(self.c,'Nord','mail2',13,dict(body='Test'))
        current=self.group()['mail']
        self.assertEqual(current['count'],old['count']+1)
        self.assertEqual(current['bytes']-old['bytes'],len(operations._dump(dict(body='Testnachricht')).encode()))

    def test_version_one_fields_unchanged(self):
        self.req('studio.profileSet',**save(0,days=13))
        data=self.req()
        self.assertEqual(data['version'],1)
        self.assertEqual(data['fields'][-1]['value'],13)
        self.assertEqual(data['storage']['versions'],self.group()['settings']['count'])
        self.assertEqual(data['storage']['historyBytes'],self.group()['settings']['bytes'])
        self.assertEqual(self.group()['settings']['count'],2)
        self.assertEqual(self.group('Sued')['settings']['count'],0)

    def test_read_only(self):
        self.c.execute('PRAGMA query_only=ON')
        changes=self.c.total_changes
        for site in SITES:
            self.assertEqual(storage.overview(self.c,site),self.req(_site=site)['storage'])
        self.assertEqual(self.c.total_changes,changes)

    def test_snapshot_during_change(self):
        with closing(db.connect(self.path)) as writer:
            writer.execute('BEGIN IMMEDIATE')
            before=self.group()
            operations._save(writer,'Nord','mail',1234,dict(body='Noch offen'))
            self.assertEqual(self.group(),before)
            writer.commit()
            self.assertEqual(self.group()['mail']['count'],before['mail']['count']+1)

    def test_restore_keeps_both_locations(self):
        self.req('studio.profileSet',**save(0,days=16))
        operations._save(self.c,'Sued','mail',1234,dict(body='Test'))
        snapshot=[self.group(loc) for loc in SITES]
        self.c.close()
        backup=restore.create_backup(self.path)
        self.req('studio.profileSet',**save(1,days=12))
        restore.restore_backup(self.path,backup)
        with closing(db.connect(self.path)) as restored:
            for loc,expected in zip(SITES,snapshot):
                row=restored.execute("SELECT action,detail FROM audit WHERE site=? ORDER BY id DESC LIMIT 1",
                                     (loc,)).fetchone()
                self.assertEqual(row["action"],"Wiederherstellung")
                expected["audit"]["count"]+=1
                expected["audit"]["bytes"]+=len(row["detail"].encode())
                self.assertEqual(expected,self.group(loc))
