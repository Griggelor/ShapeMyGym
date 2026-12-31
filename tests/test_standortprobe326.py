"""Prüfung der Standortgrenzen vor und nach einem Offline-Rückspiel."""
from contextlib import closing
import json
from pathlib import Path
import tempfile
import unittest

import restore
from app import db
from app.common import AppError, SITES
from scripts import standortprobe326 as trial
from tests.ersatz import environment, substitute


class LocationTrial(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory()))/"studio.sqlite3"

    def test_isolated_trial_with_different_identifiers(self):
        self.path.write_bytes(b"unangetastet")
        with environment({"SHAPEMYGYM_DB":str(self.path)}):
            for identifier in ("West","Test-03"):
                result = trial.probe(identifier)
                self.assertEqual(list(result["existing"]),list(SITES))
                self.assertEqual(result["additional"][identifier],dict(
                    members=1,documents=1,invoices=1,invoicedCents=2100,ledgerCents=2100))
                self.assertTrue(all(result[k] for k in ("synthetic","originalUnchanged","restored","activationBlocked")))
                for original in result["existing"].values():
                    self.assertGreater(original["documents"],0)
                    self.assertGreater(original["invoices"],0)
                for hidden in ("@example.invalid","studio.sqlite3","Testbeleg","photoLimits"):
                    self.assertNotIn(hidden,json.dumps(result))
        self.assertEqual(self.path.read_bytes(),b"unangetastet")
        self.assertEqual(SITES,("Nord","Sued"))

    def test_identifiers(self):
        for identifier in (None,"","nord","SUED","all","*","Drei.Vier","../West","w"*33):
            with self.assertRaises(ValueError):
                trial.probe(identifier)

    def test_detect_changed_receipt_with_same_amount(self):
        trial._original(self.path)
        with closing(db.connect(self.path)) as conn:
            before = trial._snapshot(conn)
            with self.assertRaises(ValueError),conn:
                conn.execute("BEGIN IMMEDIATE")
                trial._add_site(conn,"West")
                conn.execute("UPDATE docs SET body='geändert' WHERE site='Nord'")
                trial._verify_candidate(conn,before,"West")
            self.assertEqual(trial._snapshot(conn),before)

    def test_detect_wrong_indirect_link(self):
        trial._original(self.path)
        with closing(db.connect(self.path)) as conn:
            before = trial._snapshot(conn)
            with self.assertRaises(ValueError),conn:
                conn.execute("BEGIN IMMEDIATE")
                trial._add_site(conn,"West")
                conn.execute("UPDATE fin_ledger SET invoice_id=1 WHERE id=(SELECT MAX(id) FROM fin_ledger)")
                self.assertIsNone(conn.execute("PRAGMA foreign_key_check").fetchone())
                trial._verify_candidate(conn,before,"West")
            self.assertEqual(trial._snapshot(conn),before)


class RestoreGuard(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory()))/"studio.sqlite3"
        db.setup(self.path)
        self.snapshot = restore.create_backup(self.path)
        with closing(db.connect(self.path)) as conn:
            conn.execute("UPDATE members SET name='Neuer Stand' WHERE id=1")

    def rejected(self):
        original = self.path.read_bytes()
        source = self.snapshot.read_bytes()
        for action in (restore.inspect_backup,restore.restore_backup):
            with self.assertRaises(AppError) as error:
                action(self.path,self.snapshot)
            self.assertEqual(error.exception.code,"START_VERSION")
            self.assertEqual(self.path.read_bytes(),original)
            self.assertEqual(self.snapshot.read_bytes(),source)
            self.assertEqual(list(self.snapshot.parent.iterdir()),[self.snapshot])
            self.assertFalse(list(self.path.parent.glob("*.part")))

    def test_unknown_site_keeps_destination(self):
        with closing(db.connect(self.snapshot)) as conn:
            conn.execute("UPDATE members SET site='West' WHERE id=1")
        self.rejected()

    def test_cross_site_reference_keeps_destination(self):
        with closing(db.connect(self.snapshot)) as conn:
            conn.execute("UPDATE contracts SET member_id=11 WHERE id=1 AND site='Nord'")
            self.assertIsNone(conn.execute("PRAGMA foreign_key_check").fetchone())
        self.rejected()

    def test_unknown_receipt_keeps_destination(self):
        with closing(db.connect(self.snapshot)) as conn:
            conn.execute("INSERT INTO meta VALUES('facility.receipt.1.West.probe','test')")
        self.rejected()

    def test_final_start_check_before_replacement(self):
        original = self.path.read_bytes()
        called = []
        def reject(path):
            called.append(path)
            raise AppError("Prüfabbruch",code="START_VERSION")
        with substitute(db,"_check_sites",reject),self.assertRaises(AppError):
            restore.restore_backup(self.path,self.snapshot)
        self.assertEqual(len(called),1)
        self.assertFalse(called[0].exists())
        self.assertEqual(self.path.read_bytes(),original)
        self.assertEqual(list(self.snapshot.parent.iterdir()),[self.snapshot])

    def test_unassigned_old_records_only_after_revocation(self):
        with closing(db.connect(self.snapshot)) as conn:
            conn.execute("INSERT INTO ai_keys(active) VALUES(1)")
            conn.execute("INSERT INTO ai_cases(status) VALUES('pending')")
            conn.execute("INSERT INTO access_proofs(contract_id,used) VALUES(1,0)")
        with self.assertRaises(AppError):
            db._check_sites(self.snapshot)
        restore.inspect_backup(self.path,self.snapshot)
        restore.restore_backup(self.path,self.snapshot)
        db._check_sites(self.path)
        with closing(db.connect(self.path)) as conn:
            self.assertEqual(conn.execute("SELECT active FROM ai_keys").fetchone()[0],0)
            self.assertEqual(conn.execute("SELECT status FROM ai_cases").fetchone()[0],"expired")
            self.assertEqual(conn.execute("SELECT used FROM access_proofs").fetchone()[0],1)
