from contextlib import closing
import json
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import unittest
from app import db, settings322, storage3223
from app.common import AppError, SITES
from app.server import Service
from scripts.standortwechsel323 import transfer, transfer323


class Kopie(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.src=Path(folder.name)/'original.sqlite3'
        self.dst=Path(folder.name)/'ziel.sqlite3'
        db.setup(self.src,False)
        with closing(db.connect(self.src)) as c:
            for t, in c.execute("SELECT name FROM sqlite_master WHERE type='table'"):
                if not any(r[1]=="site" for r in c.execute("PRAGMA table_info("+t+")")):continue
                for a,b in (("Nord","TestA"),("Sued","TestB")):
                    c.execute("UPDATE "+t+" SET site=? WHERE site=?",(b,a))
        self.raw=self.src.read_bytes()

    def move(self,a="TestA",b="TestB"):
        return transfer(self.src,self.dst,a,b)

    def test_isolated_copy(self):
        self.assertEqual(self.move()["members"],0)
        self.assertEqual(self.raw,self.src.read_bytes())
        db.setup(self.dst,False)
        with closing(db.connect(self.dst)) as conn:
            self.assertEqual(dict(conn.execute('SELECT site,count(*) FROM tariffs GROUP BY site')),{"Nord":8,"Sued":8})

    def test_reject_partial_or_invalid(self):
        for a,b in (("TestA","TestA"),("TestA","Nord"),("TestA","Fremd"),("","TestB")):
            with self.assertRaises((ValueError,AppError)):self.move(a,b)
            self.assertFalse(self.dst.exists())
            self.assertEqual(self.raw,self.src.read_bytes())

    def test_unrecognized_meta(self):
        with closing(db.connect(self.src)) as conn:
            conn.execute("INSERT INTO meta VALUES('andere.version','x')")
        self.assertRaises(ValueError,self.move)
        self.assertFalse(self.dst.exists())

    def test_no_overwrite(self):
        self.dst.write_bytes(b'vorhanden')
        self.assertRaises(ValueError,self.move)
        self.assertEqual(self.dst.read_bytes(),b'vorhanden')

    def test_live_copy(self):
        Path(str(self.src)+'-wal').touch()
        self.assertRaises(ValueError,self.move)
        self.assertFalse(self.dst.exists())


class Kopie323(unittest.TestCase):
    """Der private Programmordner und sämtliche Bestände entstehen pro Test neu."""

    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root=Path(folder.name)
        self.src=self.root/"Kopie alt.sqlite3"
        self.dst=self.root/"Kopie neu.sqlite3"
        self.old=self.root/"Programm vorher"
        app=self.old/"app"
        app.mkdir(parents=True)
        self.fmt="testfirma.standort/1"
        self.format_file=app/"settings322.py"
        self.format_file.write_text('FORMAT = "'+self.fmt+'"\nraise RuntimeError("Kein Import")\n',encoding="utf-8")
        self.version_file=app/"link_protocol.py"
        self.version_file.write_text('SIM_VERSION = "3.23.0"\nMANAGER_VERSION = "0.22.0"\n',encoding="utf-8")

    def configured(self):
        self.names={"Nord":"Nord","Sued":"Saal Süd"}
        self.password=secrets.token_urlsafe(16)
        s=Service(self.src,False)
        s.request("","setup",dict(password=self.password,siteLabels=self.names))
        with closing(db.connect(self.src)) as conn:
            for key,raw in conn.execute("SELECT key,value FROM meta WHERE key NOT IN ('mode','version')").fetchall():
                item=json.loads(raw)
                item["profile"]["format"]=self.fmt
                conn.execute("UPDATE meta SET value=? WHERE key=?",(json.dumps(item),key))

    def reject(self):
        original=self.src.read_bytes()
        with self.assertRaises((AppError,ValueError)):
            transfer323(self.src,self.dst,self.old)
        self.assertFalse(self.dst.exists())
        self.assertEqual(self.src.read_bytes(),original)

    def test_demo_preserves_records_and_site_access(self):
        db.setup(self.src,True)
        raw=self.src.read_bytes()
        counts=transfer323(self.src,self.dst,self.old)
        self.assertEqual(counts,dict(members=12,contracts=14,fin_invoices=10))
        with closing(db.connect(self.src)) as old, closing(db.connect(self.dst)) as new:
            self.assertEqual(list(old.iterdump()),list(new.iterdump()))
        service=Service(self.dst)
        for site,user in zip(SITES,("service","team2")):
            token=service.request("","login",dict(login=user))["session"]
            state=service.request(token,"state",dict(_site=site))
            self.assertEqual(state["sites"],[site])
            self.assertEqual(len(state["tariffs"]),8)
        self.assertEqual(self.src.read_bytes(),raw)

    def test_empty_cli_preserves_setup(self):
        db.setup(self.src,False)
        raw=self.src.read_bytes()
        script=Path(__file__).resolve().parents[1]/"scripts"/"standortwechsel323.py"
        result=subprocess.run([sys.executable,"-B",str(script),"--von-323",str(self.old),
                               str(self.src),str(self.dst)],cwd=self.root,capture_output=True,
                              stdin=subprocess.DEVNULL,timeout=60)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertTrue(Service(self.dst,False).request("","info",{})["fresh"])
        self.assertEqual(self.src.read_bytes(),raw)

    def test_active_history_and_login_after_restart(self):
        self.configured()
        raw=self.src.read_bytes()
        transfer323(self.src,self.dst,self.old)
        self.assertEqual(Service(self.dst,False).request("","info",{})["siteLabels"],self.names)
        service=Service(self.dst,False)
        token=service.request("","login",dict(login="admin",password=self.password))["session"]
        for site in SITES:
            book=service.request(token,"studio.profileCatalog",dict(_site=site))
            self.assertEqual(book["revision"],1)
            self.assertEqual(book["history"][0]["profile"],settings322.defaults(site))
            current=service.request(token,"studio.profileRead",dict(_site=site))
            self.assertEqual(current["profile"],dict(settings322.defaults(site),label=self.names[site]))
        self.assertEqual(self.src.read_bytes(),raw)

    def test_wrong_version_or_ambiguous_format(self):
        db.setup(self.src,False)
        initial=self.version_file.read_text()
        self.version_file.write_text(initial.replace("3.23.0","3.23.1"))
        self.reject()
        self.version_file.write_text(initial)
        self.format_file.write_text(self.format_file.read_text()*2)
        self.reject()

    def test_mixed_format_and_incomplete_history(self):
        self.configured()
        key=storage3223.PROFILE_LOG+"Nord.0000000000000001"
        with closing(db.connect(self.src)) as conn:
            conn.execute("UPDATE meta SET value=replace(value,?,?) WHERE key=?",
                         (self.fmt,"other.standort/1",key))
        self.reject()
        with closing(db.connect(self.src)) as conn:
            conn.execute("DELETE FROM meta WHERE key=?",(key,))
        self.reject()

    def test_conflicting_names(self):
        self.configured()
        with closing(db.connect(self.src)) as conn:
            for key,raw in conn.execute("SELECT key,value FROM meta WHERE key LIKE '%Nord%'").fetchall():
                item=json.loads(raw)
                if item["revision"]:
                    item["profile"]["label"]="SAAL   SÜD"
                    conn.execute("UPDATE meta SET value=? WHERE key=?",(json.dumps(item),key))
        self.reject()

    def test_unknown_profile_and_receipt_not_dropped(self):
        db.setup(self.src,False)
        for key in ("profile.v1","sim.slot",storage3223.PROFILE_ACK+"Nord.testauftrag","fremd"):
            with self.subTest(key=key):
                with closing(db.connect(self.src)) as conn:
                    conn.execute("INSERT INTO meta VALUES (?,?)",(key,"test"))
                self.reject()
                with closing(db.connect(self.src)) as conn:
                    conn.execute("DELETE FROM meta WHERE key=?",(key,))

    def test_schema_or_cross_site_reference(self):
        db.setup(self.src,True)
        with closing(db.connect(self.src)) as conn:
            conn.execute("UPDATE contracts SET member_id=11 WHERE id=1")
        self.reject()
        with closing(db.connect(self.src)) as conn:
            conn.execute("UPDATE contracts SET member_id=1 WHERE id=1")
            conn.execute("CREATE TABLE weitere(id INTEGER)")
        self.reject()

    def test_target_appears_before_publication(self):
        db.setup(self.src,False)
        original=self.src.read_bytes()
        self.addCleanup(setattr,db,"_check_sites",db._check_sites)
        db._check_sites=lambda _:self.dst.write_bytes(b"belegt")
        self.assertRaises(ValueError,transfer323,self.src,self.dst,self.old)
        self.assertEqual(self.dst.read_bytes(),b"belegt")
        self.assertEqual(self.src.read_bytes(),original)

    def test_sidecar_blocks_publication(self):
        db.setup(self.src,False)
        for base in (self.src,self.dst):
            for suffix in ("-wal","-shm","-journal",".run",".mcp.run"):
                with self.subTest(path=base.name,suffix=suffix):
                    extra=Path(str(base)+suffix)
                    extra.touch()
                    self.reject()
                    extra.unlink()
