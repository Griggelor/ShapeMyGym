"""Profile, Sicherung und konkurrierende Zugriffe nur in temporären Kopien."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
from app import server

import restore
from app import abgleich321, db, finance, settings322
from app.common import AppError, SITES
from app.server import Service


def session(service,login="admin",site="Nord"):
    token=service.request("","login",dict(login=login))["session"]
    return lambda op="studio.profileCatalog",**d:service.request(token,op,dict({"_site":site},**d))


def save(revision,**changes):
    return dict(revision=revision,confirmed=True,request_id=f"profil-auftrag-{revision:04d}",
                profile=dict(settings322.defaults("Nord"),**changes))


def race(actions):
    barrier=threading.Barrier(len(actions))
    def run(action):
        barrier.wait(15)
        try:
            return action()
        except AppError as e:
            return e
    with ThreadPoolExecutor(len(actions)) as pool:
        return list(pool.map(run,actions))


class Profile(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/"studio.sqlite3"
        self.s=Service(self.path)
        self.req=session(self.s)

    def test_defaults(self):
        for site in SITES:
            r=self.req(_site=site)
            self.assertEqual((r["site"],r["revision"],r["origin"],r["history"]),(site,0,"Standard",[]))
            self.assertEqual([x["default"] for x in r["fields"]],[{"Nord":"Studio Nord","Sued":"Studio Süd"}[site],False,45,2])
            self.assertEqual(r["storage"]["members"],6)
            self.assertGreater(r["storage"]["databaseBytes"],0)
            self.assertNotIn("receipt",str(r))

    def test_roles(self):
        for name in ("service","mitglied","finanzen","technik"):
            with self.assertRaises(AppError) as e:
                session(self.s,name)()
            self.assertEqual(e.exception.status,403)

    def test_cursor(self):
        for d in (dict(before=-1),dict(before=True),dict(before=1),dict(before="0"),dict(site="Sued")):
            with self.assertRaises(AppError):
                self.req(**d)

    def test_checked_types(self):
        for bad in (dict(days=3.0),dict(window=True),dict(days=31),dict(window=301),dict(window="45 s"),
                    dict(unstaffed="false"),dict(label="A"*41),dict(label="Sued"),dict(site="Sued")):
            with self.assertRaises(AppError):
                self.req("studio.profileSet",**save(0,**bad))
        self.assertEqual(self.req()["storage"]["versions"],0)

    def test_history(self):
        for i in range(19):
            self.req("studio.profileSet",**save(i,label="Profil "+str(i),window=i+1))
        page=self.req()
        self.assertEqual(page["storage"]["versions"],20)
        versions=[]
        while True:
            versions.extend(h["revision"] for h in page["history"])
            if page["next"] is None:break
            page=self.req(before=page["next"])
        self.assertEqual(versions,list(range(18,-1,-1)))
        original=page["history"][-1]
        answer=self.req("studio.profileSet",**dict(save(19),profile=original["profile"]))
        self.assertEqual(answer["revision"],20)
        self.assertEqual(self.req()["history"][0]["profile"]["window"],19)
        self.assertTrue(self.req("studio.profileSet",**save(0,label="Profil 0",window=1))["repeat"])
        self.assertEqual(self.req()["storage"]["versions"],21)
        self.assertEqual(self.req(_site="Sued")["storage"]["versions"],0)

    def test_old_profile(self):
        with closing(db.connect(self.path)) as conn:
            conn.execute("INSERT INTO meta VALUES (?,?)",("facility.1.Nord",json.dumps(
                dict(revision=7,profile=save(0,days=11)["profile"]))))
        self.assertEqual(self.req()["origin"],"Altbestand")
        self.req("studio.profileSet",**save(7))
        old=self.req()["history"]
        self.assertEqual([(h["revision"],h["origin"],h["at"]) for h in old],[(7,"Altbestand","")])
        restore.create_backup(self.path)

    def test_conflict(self):
        other=session(Service(self.path))
        requests=[self.req,other]
        edits=[dict(save(0,days=5+i),request_id=f"parallel-auftrag-{i}") for i in range(2)]
        answers=race([lambda i=i:requests[i]("studio.profileSet",**edits[i]) for i in range(2)])
        errors=[x for x in answers if isinstance(x,AppError)]
        self.assertEqual([(x.status,x.code) for x in errors],[(409,"DB_CONFLICT")])
        winner=1-answers.index(errors[0])
        self.assertTrue(requests[1-winner]("studio.profileSet",**edits[winner])["repeat"])
        self.assertEqual(other(),self.req())
        self.assertEqual(self.req()["fields"][-1]["value"],5+winner)
        self.assertEqual(session(Service(self.path))()["revision"],1)

    def test_write_failure(self):
        with closing(db.connect(self.path)) as conn:
            conn.execute("""CREATE TRIGGER stop_receipt BEFORE INSERT ON meta
                WHEN NEW.key GLOB 'facility.receipt.*' BEGIN SELECT RAISE(ABORT,'abbruch'); END""")
            with self.assertRaises(sqlite3.IntegrityError):
                self.req("studio.profileSet",**save(0))
            conn.execute("DROP TRIGGER stop_receipt")
            self.assertEqual(self.req()["storage"]["versions"],0)
            self.assertEqual(self.req()["revision"],0)
            self.assertFalse(self.req("studio.profileSet",**save(0))["repeat"])

    def test_full_disk(self):
        with closing(db.connect(self.path)) as conn:
            conn.execute("PRAGMA max_page_count="+str(conn.execute("PRAGMA page_count").fetchone()[0]))
            conn.execute("CREATE TRIGGER full BEFORE INSERT ON meta WHEN NEW.key GLOB 'facility.receipt.*' "
                         "BEGIN INSERT INTO meta VALUES('test-only',zeroblob(524288)); END")
            original=server.connect
            try:
                server.connect=lambda path:conn
                with self.assertRaises(sqlite3.OperationalError) as e:
                    self.req("studio.profileSet",**save(0))
            finally:
                server.connect=original
            self.assertIn("full",str(e.exception))
        self.assertEqual(self.req()["storage"]["versions"],0)
        self.assertEqual(self.req()["revision"],0)

    def test_restore_compare(self):
        self.req("studio.profileSet",**save(0,days=12))
        snap=restore.create_backup(self.path)
        self.req("studio.profileSet",**save(1,days=13))
        with closing(db.connect(self.path)) as right,closing(sqlite3.connect(snap)) as left:
            report=abgleich321.compare(left,right)
            self.assertEqual(abgleich321.compact(report),report)
            self.assertEqual(report["Nord"]["records"]["facility"]["changed"],1)
            self.assertEqual(report["Nord"]["records"]["profileHistory"]["added"],1)
            self.assertFalse(report["Sued"]["records"])
        restore.restore_backup(self.path,snap)
        again=session(Service(self.path))
        self.assertEqual(again()["revision"],1)
        self.assertEqual(again()["fields"][-1]["value"],12)
        self.assertTrue(again("studio.profileSet",**save(0,days=12))["repeat"])

    def test_history_gap(self):
        for i in range(3):self.req("studio.profileSet",**save(i))
        with closing(db.connect(self.path)) as conn:
            conn.execute("DELETE FROM meta WHERE key=?",(settings322._key("Nord",2),))
        with self.assertRaises(AppError):restore.create_backup(self.path)

    def test_corrupt_storage(self):
        self.req("studio.profileSet",**save(0))
        with closing(db.connect(self.path)) as conn:
            conn.execute("UPDATE meta SET value='{}' WHERE key='facility.1.Nord'")
        with self.assertRaises(AppError):self.req()
        with self.assertRaises(AppError):restore.create_backup(self.path)

    def test_mail_draft(self):
        with closing(db.connect(self.path)) as conn:
            conn.execute("""INSERT INTO fin_mail(invoice_id,kind,version,amount,created,planned,status)
              SELECT id,'Test',47,100,'2026-01-01','','entwurf' FROM fin_invoices WHERE member_id=1 LIMIT 1""")
            member=finance.view(conn,dict(role="member",site="Nord",member_id=1))
            self.assertEqual(member["summary"]["drafts"],0)
            self.assertNotIn("entwurf",str(member["messages"]))
            self.assertGreaterEqual(finance.view(conn,dict(role="admin",site="Nord"))["summary"]["drafts"],1)

    def test_paid(self):
        for site in SITES:
            state=self.req("state",_site=site)
            with closing(db.connect(self.path)) as conn:
                for c in state["contracts"]:
                    self.assertEqual(c["paid"],finance.is_paid(conn,c["id"]))
