"""Annahme eigener Testbestände vor der ersten Änderung, einschließlich Wiederanlauf."""
import base64
import json
import shutil
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Barrier

from app import access, branding, db
from app.common import AppError, SITES
from app.server import Service
from tests.ersatz import substitute
import restore


def files(path):
    return {p.name:(p.stat().st_mtime_ns,p.read_bytes()) for p in path.parent.iterdir()
            if p==path or p.name.startswith(path.name+"-")}


class Bestand(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.target = self.root / "studio.sqlite3"
        db.setup(self.target)
        self.copy = restore.create_backup(self.target)
        self.clean = self.copy.read_bytes()

    def changed(self, sql, args=()):
        self.copy.write_bytes(self.clean)
        with closing(sqlite3.connect(self.copy,isolation_level=None)) as conn:
            conn.execute(sql,args)

    def rejected(self, path=None, *, restore_too=False, code="START_VERSION", **options):
        candidate = path or self.copy
        original, target = files(candidate), files(self.target)
        with self.assertRaises(AppError) as error:
            db.setup(candidate, **options)
        self.assertEqual(error.exception.code,code)
        self.assertEqual(files(candidate),original)
        if restore_too:
            for check in (restore.inspect_backup,restore.restore_backup):
                with self.assertRaises(AppError):
                    check(self.target,candidate)
                self.assertEqual(files(candidate),original)
                self.assertEqual(files(self.target),target)
                self.assertFalse(list(self.root.glob("*.part")))

    def test_new_zero_byte_and_empty_sqlite(self):
        for demo in (True,False):
            for state in ("neu","reserviert","leer"):
                path = self.root / f"{state}-{demo}.sqlite3"
                if state=="reserviert":
                    path.touch()
                if state=="leer":
                    with closing(sqlite3.connect(path)) as conn:
                        conn.execute("VACUUM")
                    self.assertGreater(path.stat().st_size,0)
                db.setup(path,demo)
                with closing(db.connect(path)) as conn:
                    self.assertEqual(conn.execute("PRAGMA journal_mode").fetchone()[0],"wal")
                    counts = restore.inspect_database(conn,"demo" if demo else "leer")
                    self.assertEqual(counts["members"],12 if demo else 0)

    def test_foreign_or_missing_identity(self):
        for demo in (True,False):
            for i,statement in enumerate(("CREATE TABLE fremd(id INTEGER)",
                                           "CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)",
                                           "PRAGMA user_version=1","PRAGMA application_id=16")):
                path = self.root / f"Datei #{demo}-{i}.sqlite3"
                with closing(sqlite3.connect(path)) as conn:
                    conn.execute(statement)
                self.rejected(path,demo=demo,code="START_MODE" if i==3 else "START_VERSION")
            for key in ("mode","version"):
                self.changed("DELETE FROM meta WHERE key=?",(key,))
                self.rejected(demo=demo,restore_too=True)
        self.copy.write_bytes(b"kein SQLite-Bestand")
        self.rejected()

    def test_version_structure_and_indexes(self):
        for sql in ("UPDATE meta SET value='2' WHERE key='version'","PRAGMA user_version=3",
                    "ALTER TABLE members ADD COLUMN zusatz TEXT","CREATE TABLE sqliteXprobe(id INTEGER)",
                    "DROP TABLE tasks","DROP TABLE fin_ledger","DROP INDEX fin_busy",
                    "CREATE VIEW erweiterung AS SELECT id FROM members"):
            with self.subTest(sql=sql):
                self.changed(sql)
                self.rejected(restore_too=True)

    def test_mode_profile_and_game_slot_before_wal(self):
        self.rejected(code="START_MODE",demo=False)
        self.rejected(code="START_MODE",profile="local")
        self.changed("INSERT INTO meta VALUES('sim.slot','anderer-stand')")
        self.rejected(code="START_MODE",simulator=True)
        self.changed("INSERT INTO meta VALUES('profile.v1','local')")
        self.rejected(code="START_MODE",profile="local",restore_too=True)
        self.changed("PRAGMA application_id=1")
        self.rejected(code="START_MODE",restore_too=True)

    def test_missing_foreign_keys(self):
        for n,site in enumerate(SITES):
            for sql,args in (
                ("INSERT INTO bookings(site,member_id,course_id) VALUES(?,999,?)",(site,n+1)),
                ("INSERT INTO bookings(site,member_id,course_id) VALUES(?,?,999)",(site,n*10+1)),
                ("INSERT INTO participants VALUES(?,?,?)",(990+n,site,site))):
                with self.subTest(site=site,sql=sql):
                    self.changed(sql,args)
                    self.rejected(restore_too=True)

    def test_contract_owner_and_separate_payer(self):
        for n,site in enumerate(SITES):
            for wrong in (n*10+2,None):
                self.changed("UPDATE fin_invoices SET member_id=? WHERE contract_id=?",(wrong,n*10+1))
                self.rejected(restore_too=True)
        self.changed("UPDATE participants SET payer='Abweichender Testzahler'")
        with closing(db.connect(self.copy)) as conn:
            for site in SITES:
                conn.execute("INSERT INTO tasks(site,title) VALUES(?,'Ohne Mitglied')",(site,))
                conn.execute("INSERT INTO docs(site,kind) VALUES(?,'Ohne Vertrag')",(site,))
            before = list(map(tuple,conn.execute("SELECT id,member_id,amount FROM fin_invoices ORDER BY id")))
        restore.restore_backup(self.target,self.copy)
        db.setup(self.target)
        with closing(db.connect(self.target)) as conn:
            self.assertEqual(before,list(map(tuple,conn.execute(
                "SELECT id,member_id,amount FROM fin_invoices ORDER BY id"))))
            self.assertEqual(conn.execute(
                "SELECT COUNT(*) FROM participants WHERE payer='Abweichender Testzahler'").fetchone()[0],14)

    def test_stored_brand_uses_import_contract_and_revision(self):
        for site in SITES:
            valid = dict(branding._defaults(site),revision=1)
            for key,value in (("revision",None),("revision",True),("revision",0),("revision",2**53),
                              ("name",None),("format","studio/2"),("logo","AAAA"),("accent","#fff"),
                              ("operator",False),("zusatz","Test")):
                with self.subTest(site=site,key=key,value=value):
                    wrong = dict(valid)
                    if value is None:
                        del wrong[key]
                    else:
                        wrong[key]=value
                    self.changed("INSERT INTO meta VALUES(?,?)",("brand.1."+site,json.dumps(wrong)))
                    with closing(db.connect(self.copy)) as conn,self.assertRaises(AppError):
                        branding.view(conn,site)
                    self.rejected(restore_too=True)

    def test_brand_import_restart_and_restore(self):
        for revision,logo in enumerate(("",base64.b64encode(b"\x00\x55\x22\xff"*96**2).decode())):
            service = Service(self.target)
            token = service.request("", "login", {"login":"admin"})["session"]
            for site in SITES:
                profile = dict(branding._defaults(site),name="Test "+site,logo=logo)
                preview = service.request(token,"studio.brandPreview",dict(_site=site,source=json.dumps(profile)))
                service.request(token,"studio.brandSet",dict(_site=site,profile=preview["profile"],
                                confirmed=True,request_id="markenprobe-"+site+str(revision),revision=revision))
            snapshot = restore.create_backup(self.target)
            restore.restore_backup(self.target,snapshot)
            reopened = Service(self.target)
            token = reopened.request("", "login", {"login":"admin"})["session"]
            for site in SITES:
                data = reopened.request(token,"studio.brandRead",dict(_site=site))
                self.assertEqual(data.pop("revision"),revision+1)
                data.pop("label")
                self.assertEqual(data,dict(branding._defaults(site),name="Test "+site,logo=logo))

    def test_known_migrations_and_rollback(self):
        bare = self.root/"kern.sqlite3"
        with closing(db.connect(bare)) as conn:
            conn.executescript(db.SQL)
            db.seed(conn,False)
        db.setup(bare,False)
        with closing(db.connect(bare)) as conn:
            self.assertEqual(restore.inspect_database(conn,"leer")["members"],0)
        self.changed("DROP TABLE access_links")
        with self.assertRaises(AppError):
            restore.inspect_backup(self.target,self.copy)
        db._legacy_schemas()
        before = files(self.copy)
        original = access.init
        def abort(conn):
            original(conn)
            raise RuntimeError("Testabbruch")
        with substitute(access,"init",abort), self.assertRaises(RuntimeError):
            db.setup(self.copy)
        self.assertEqual(files(self.copy),before)
        db.setup(self.copy)
        with closing(db.connect(self.copy)) as conn:
            self.assertEqual(restore.inspect_database(conn,"demo")["fin_invoices"],10)

    def test_open_wal_and_uncheckpointed_copy(self):
        with closing(db.connect(self.target)) as conn:
            conn.execute("PRAGMA wal_autocheckpoint=0")
            conn.execute("UPDATE meta SET value='9' WHERE key='version'")
            copy = self.root/"wal.sqlite3"
            for suffix in ("","-wal"):
                shutil.copyfile(str(self.target)+suffix,str(copy)+suffix)
            self.rejected(copy)
            with self.assertRaises(AppError):
                db.setup(self.target)
            self.assertEqual(conn.execute("SELECT value FROM meta WHERE key='version'").fetchone()[0],"9")
            conn.execute("UPDATE meta SET value='1' WHERE key='version'")
            db.setup(self.target)

    def test_change_between_preflight_and_write_reservation(self):
        original = db._check_sites
        changed = []
        def switch(path,**options):
            original(path,**options)
            with closing(sqlite3.connect(path,isolation_level=None)) as other:
                other.execute("ALTER TABLE users ADD COLUMN extra INTEGER")
            changed.append(files(path))
        with substitute(db,"_check_sites",switch), self.assertRaises(AppError):
            db.setup(self.copy)
        self.assertEqual(changed,[files(self.copy)])

    def test_parallel_first_start_creates_only_one_mode(self):
        path = self.root/"erststart.sqlite3"
        barrier = Barrier(8)
        def start(demo):
            barrier.wait(timeout=15)
            try:
                db.setup(path,demo)
            except AppError as error:
                return error.code
            return "demo" if demo else "leer"
        with ThreadPoolExecutor(max_workers=8) as pool:
            result = list(pool.map(start,(True,False)*4))
        with closing(db.connect(path)) as conn:
            mode = conn.execute("SELECT value FROM meta WHERE key='mode'").fetchone()[0]
            self.assertCountEqual(result,[mode]*4+["START_MODE"]*4)
            self.assertEqual(conn.execute("PRAGMA journal_mode").fetchone()[0],"wal")
            info = restore.inspect_database(conn,mode)
            self.assertEqual(info["members"],12 if mode=="demo" else 0)
