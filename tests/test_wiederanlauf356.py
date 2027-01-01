"""Offline-Wiederherstellung im regulären Startweg, nur in Wegwerfordnern."""
from contextlib import closing, redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import restore
from app import db
from app.common import AppError, SITES
from app.server import Service, build
from scripts.rechnerwechsel329 import journal
from tests.test_message_photo314 import frame


class Wiederanlauf(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "studio.sqlite3"
        service = Service(self.path)
        self.ids = {}
        with closing(db.connect(self.path)) as conn:
            for i, site in enumerate(SITES):
                conn.execute("INSERT INTO users(login,role,site,member_id,demo) VALUES(?,'member',?,?,1)",
                             ("konto"+site.lower(), site, i*10+1))
                token = service.request("", "login", {"login":"konto"+site.lower()})["session"]
                self.ids[site] = service.request(token,"member.message",dict(
                    _site=site, version=1, request_id="probe-356-einmal", topic="device",
                    subject="Übung", body="Testmeldung", photo=frame(4,4)))["id"]
        self.snapshot = restore.create_backup(self.path)
        self.original = hashlib.sha256(self.snapshot.read_bytes()).digest()
        self.safety = restore.restore_backup(self.path, self.snapshot)

    def test_startblock(self):
        with self.assertRaisesRegex(AppError,"Postfachabgleich"):
            Service(self.path)
        result = subprocess.run([sys.executable,"-X","utf8","-B","studio.py","--no-browser",
                                 "--db",str(self.path)],cwd=db.ROOT,capture_output=True,timeout=15)
        self.assertNotEqual(result.returncode,0)
        self.assertIn(b"Postfachabgleich",result.stderr)
        self.assertNotIn(b"http://",result.stdout)
        self.assertEqual(self.original,hashlib.sha256(self.snapshot.read_bytes()).digest())
        self.assertEqual(journal(self.snapshot),journal(self.safety))

    def approved(self):
        plan = restore.review_plan(self.path)
        plan["bestaetigt"] = True
        for site, mid in self.ids.items():
            entry = plan["studios"][site][str(mid)]
            entry["entscheidung"] = "foto" if site=="Nord" else "entfernen"
        return plan

    def apply(self,plan):
        raw = json.dumps(plan).encode()
        restore.reconcile(self.path,raw,hashlib.sha256(raw).hexdigest())

    def test_defective_even_with_matching_hash(self):
        wrong = self.approved()
        del wrong["studios"]["Sued"]
        wrong_type = self.approved()
        wrong_type["studios"]["Nord"][str(self.ids["Nord"])]["mitglied"] = True
        incomplete = self.approved()
        incomplete["studios"]["Sued"][str(self.ids["Sued"])]["entscheidung"] = ""
        for plan in (wrong, wrong_type, incomplete, dict(self.approved(),bestaetigt=False),
                     dict(self.approved(),vorgang="alt"), dict(self.approved(),ziel="anderes")):
            with self.assertRaises(AppError):
                self.apply(plan)
            with self.assertRaisesRegex(AppError,"Postfachabgleich"):
                db.setup(self.path)
        correct = self.approved()
        with restore.lock_mcp(self.path):
            with self.assertRaisesRegex(AppError, "belegt"):
                self.apply(correct)
        self.apply(correct)
        with self.assertRaisesRegex(AppError,"Kein offener"):
            self.apply(correct)
        restore.restore_backup(self.path,self.snapshot)
        with self.assertRaisesRegex(AppError,"aktuellen Rückspiel"):
            self.apply(correct)

    def test_dialog_and_restart(self):
        def dialog(checksum):
            args = iter(["PD",checksum])
            with redirect_stdout(io.StringIO()):
                restore.main(root=self.root,read=lambda _:next(args))
        dialog("")
        filename, = self.root.glob("Postfach-*.json")
        self.assertEqual(json.loads(filename.read_bytes()),restore.review_plan(self.path))
        self.assertNotIn(b"Testmeldung",filename.read_bytes())
        filename.write_bytes(json.dumps(self.approved()).encode())
        dialog(hashlib.sha256(filename.read_bytes()).hexdigest())
        with build(self.path,True,0) as httpd:
            self.assertGreater(httpd.server_port,0)
        for _ in range(2):
            service = Service(self.path)
            for site,mid in self.ids.items():
                token = service.request("", "login", {"login":"konto"+site.lower()})["session"]
                items = service.request(token,"member.inbox",dict(_site=site,version=1))["items"]
                self.assertEqual([x["id"] for x in items],[mid] if site=="Nord" else [])
                with self.assertRaises(AppError):
                    service.request(token,"member.inbox",dict(_site=site,id=mid,version=1,photo=True))
        with closing(db.connect(self.path)) as conn:
            self.assertEqual([r[0] for r in conn.execute(
                "SELECT site FROM audit WHERE action='Postfachabgleich' ORDER BY id")], list(SITES))
