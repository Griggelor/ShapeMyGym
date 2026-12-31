"""Katalog, Profilwechsel und echte Hinweisanfragen in temporären Testbeständen."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from tests.ersatz import environment, substitute

import restore
from app import db, diagnostics, settings322, storage3223 as storage
from app.common import AppError, SITES
from app.server import Service, backup
from tests import test_member38
from tests.test_message_photo314 import frame
from tests.test_settings322 import race, session


def change(site,revision,total,member,slot=0):
    profile = dict(settings322.defaults(site),photoLimits=dict(site=total,member=member))
    return dict(revision=revision,request_id=f"profil-fotos-{site}-{revision}-{slot}",
                confirmed=True,profile=profile)


def photos(book):
    return next(g for g in book["storage"]["breakdown"]["groups"] if g["key"]=="photos")


class Configuration(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory()))/"studio.sqlite3"
        self.service = Service(self.path)
        self.req = session(self.service)

    def test_catalog_versions_and_types(self):
        self.assertNotIn("entries",self.req())
        self.assertNotIn("instance",self.req()["storage"])
        for bad in (False,True,None,-1,2.0,"2",3):
            with self.assertRaises(AppError):
                self.req(catalogVersion=bad)
        for site in SITES:
            book = self.req(_site=site,catalogVersion=2)
            self.assertEqual((book["version"],book["revision"],book["site"]),(2,0,site))
            entries = {item["key"]:item for item in book["entries"]}
            self.assertEqual(len(entries),len(book["entries"]))
            for item in entries.values():
                self.assertTrue({"key","purpose","title","scope","kind","unit","minimum",
                                 "maximum","default","value","readRole","writeRole","levels",
                                 "origin","revision","change","lifetime","restart","effective",
                                 "owner"} <= item.keys())
                if item["scope"]=="Standort":
                    self.assertEqual((item["revision"],item["value"],item["origin"]),
                                     (book["revision"],item["default"],"Standard"))
            state = self.req("state",_site=site)["facility"]
            self.assertEqual(state["catalogVersion"],2)
            self.assertEqual(entries["profileBytes"]["value"],state["profileBytes"])
            for key,rule in state["photoRules"].items():
                self.assertEqual({k:entries["photoLimits."+key][k] for k in rule},rule)
            self.assertEqual(entries["diagnostics.limit"]["value"],diagnostics.LIMIT)

    def test_references_and_permissions(self):
        secret = "Nur-Ein-Testwert"
        with environment({"SHAPEMYGYM_APP_KEY":secret,"SHAPEMYGYM_DB":secret,
                                    "SHAPEMYGYM_UNUSED":secret}):
            book = self.req(catalogVersion=2)
            refs = {x["key"]:x["value"] for x in book["entries"] if x.get("referenceOnly")}
            self.assertTrue(refs["SHAPEMYGYM_APP_KEY"])
            self.assertNotIn("SHAPEMYGYM_UNUSED",refs)
            for hidden in (secret,str(self.path.parent),".sqlite3"):
                self.assertNotIn(hidden,str(book))
            with self.assertRaises(AppError):
                self.req(catalogVersion=2,key="SHAPEMYGYM_DB")
            for who in ("mitglied","service","technik","finanzen"):
                other = session(self.service,who)
                self.assertNotIn("facility",other("state"))
                with self.assertRaises(AppError) as error:
                    other(catalogVersion=2)
                self.assertEqual(error.exception.status,403)
            with closing(db.connect(self.path)) as conn:
                conn.execute("UPDATE users SET site='Nord' WHERE login='admin'")
            scoped = self.req(catalogVersion=2)
            self.assertNotIn("instance",scoped["storage"])
            self.assertNotIn("databaseBytes",scoped["storage"])
            self.assertNotIn("reusableBytes",scoped["storage"])
            self.assertNotIn("SHAPEMYGYM_",str(scoped))
            with self.assertRaises(AppError):
                self.req(catalogVersion=2,_site="Sued")

    def test_local_files_without_names_or_creation(self):
        initial = self.req(catalogVersion=2)["storage"]["instance"]
        self.assertGreater(initial["freeBytes"],0)
        self.assertEqual(initial["diagnosticsBytes"],0)
        self.assertFalse(diagnostics.store_path(self.path).parent.exists())
        from app import server
        folder = self.path.parent/"Sicherungen"
        folder.mkdir(mode=0o700,exist_ok=True)
        (folder/(self.path.stem+"-2026-01-02T000000Z-000000.sqlite3")).touch()
        def abort(*_):
            self.assertEqual(storage._copies(self.path),initial["localCopies"])
            raise OSError("Abbruch")
        for stage in ("connect","_check_copy"):
            with substitute(server,stage,abort), self.assertRaises(OSError):
                backup(self.path)
            self.assertFalse(list(folder.glob("*.part")))
            self.assertEqual(self.req(catalogVersion=2)["storage"]["instance"]["localCopies"],initial["localCopies"])
        first = restore.create_backup(self.path)
        second = first.parent/backup(self.path)
        (first.parent/"fremd-2026-01-02T000000Z-000000.sqlite3").write_bytes(b"test")
        (first.parent/"studio-2026-01-02T000000Z-000000.part").write_bytes(b"test")
        def unavailable(path):
            raise OSError()
        with substitute(storage.shutil,"disk_usage",unavailable):
            info = self.req(catalogVersion=2)["storage"]["instance"]
        self.assertIsNone(info["freeBytes"])
        self.assertEqual(info["localCopies"],dict(count=2,bytes=first.stat().st_size+second.stat().st_size))
        self.assertNotIn(first.name,str(info))
        with closing(sqlite3.connect(":memory:")) as conn:
            self.assertIsNone(storage.instance(conn)["freeBytes"])

    def test_invalid_quota_and_legacy_profiles(self):
        for bad in (None, {}, {"site":2}, {"site":3,"member":2,"unit":"MB"},
                    {"site":0,"member":1}, {"site":2,"member":3}, {"site":4,"member":"2 Fotos"},
                    {"site":24,"member":9}, {"site":25,"member":8}, {"site":3,"member":True},
                    {"site":4.0,"member":1}, {"site":4,"member":0}):
            data = change("Nord",0,3,1)
            data["profile"]["photoLimits"] = bad
            with self.assertRaises(AppError):
                self.req("studio.profilePreview",source=json.dumps(data["profile"]))
            with self.assertRaises(AppError):
                self.req("studio.profileSet",**data)
        self.assertEqual(self.req()["revision"],0)
        first = change("Nord",0,4,2)
        self.req("studio.profileSet",**first)
        legacy = change("Nord",1,4,2)
        del legacy["profile"]["photoLimits"]
        legacy["profile"]["days"] = 5
        answer = self.req("studio.profileSet",**legacy)
        self.assertEqual(answer["profile"]["photoLimits"],dict(site=4,member=2))
        self.assertTrue(self.req("studio.profileSet",**legacy)["repeat"])
        restored = self.req("studio.profileSet",**change("Nord",2,24,8))
        self.assertEqual(restored["profile"],settings322.defaults("Nord"))
        self.assertTrue(self.req("studio.profileSet",**first)["repeat"])
        self.assertEqual(photos(self.req())["limit"],24)
        self.assertEqual(self.req()["history"][0]["profile"]["photoLimits"],dict(site=4,member=2))

    def test_independent_conflicts_restart_and_restore(self):
        expected = {site:(0,24,8) for site in SITES}
        def verify():
            for _ in range(2):
                reader = session(Service(self.path))
                for site in SITES:
                    book = reader(_site=site,catalogVersion=2)
                    item = photos(book)
                    self.assertEqual((book["revision"],item["limit"],item["memberLimit"]),expected[site])
                    for entry in book["entries"]:
                        if entry["scope"]=="Standort":
                            self.assertEqual(entry["revision"],expected[site][0])
        for n,site in enumerate(SITES):
            names = ("admin","leitung"+str(n))
            with closing(db.connect(self.path)) as conn:
                conn.execute("INSERT INTO users(login,role,site,demo) VALUES(?,'admin',?,1)",(names[1],site))
            clients = [session(Service(self.path),name,site) for name in names]
            edits = [change(site,0,4+n*4+i,1+i,i) for i in range(2)]
            answers = race([lambda i=i:clients[i]("studio.profileSet",**edits[i]) for i in range(2)])
            errors = [x for x in answers if isinstance(x,AppError)]
            self.assertEqual([(e.status,e.code) for e in errors],[(409,"DB_CONFLICT")])
            winner = 1-answers.index(errors[0])
            with self.assertRaises(AppError):
                clients[1-winner]("studio.profileSet",**edits[winner])
            again = session(Service(self.path),names[winner],site)
            self.assertTrue(again("studio.profileSet",**edits[winner])["repeat"])
            expected[site] = (1,4+n*4+winner,1+winner)
            verify()
        snapshot = restore.create_backup(self.path)
        for site in SITES:
            self.req("studio.profileSet",_site=site,**change(site,1,1,1))
        restore.restore_backup(self.path,snapshot)
        verify()


class Quotas(unittest.TestCase):
    def setUp(self):
        self.member = test_member38.Members()
        self.addCleanup(self.member.doCleanups)
        self.member.setUp()
        self.req = session(self.member.f.app)

    def test_lowering_keeps_photos_and_messages(self):
        m = self.member
        ids = [m.send(photo=frame())["id"] for _ in range(2)]
        self.req("studio.profileSet",**change("Nord",0,1,1))
        item = photos(self.req(catalogVersion=2))
        self.assertEqual((item["count"],item["limit"],item["remaining"]),(2,1,0))
        self.assertEqual(photos(self.req(_site="Sued"))["remaining"],24)
        with self.assertRaises(AppError):
            m.send(user="gast",photo=frame())
        m.send()
        for mid in ids:
            self.assertTrue(m.app("inbox",id=mid,photo=True)["image"].startswith("data:image/png"))
        self.req("studio.profileSet",**change("Nord",1,4,2))
        with self.assertRaises(AppError):
            m.send(photo=frame())
        m.send(user="gast",photo=frame())
        self.assertEqual(photos(self.req())["remaining"],1)
        self.assertNotIn(frame()["rgb"],str(self.req(catalogVersion=2)))
        self.assertNotIn("photoLimits",str(m.app()))

    def test_final_slot_is_atomic(self):
        self.req("studio.profileSet",**change("Nord",0,1,1))
        answers = race([lambda user=user:self.member.send(user=user,photo=frame(),request_id="foto-letzter-"+user)
                        for user in ("gast","mitglied")])
        self.assertEqual(sum(isinstance(x,AppError) for x in answers),1)
        self.assertEqual(photos(self.req())["count"],1)
        self.assertEqual(self.member.ops()["mailTotal"],1)
