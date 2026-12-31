"""Gleiche Standortgrenzen beim Öffnen, bei der Vorschau und beim Rückspiel."""
from contextlib import closing
import json
from pathlib import Path
import tempfile
import unittest

from app import branding, db, settings322, storage3223
from app.common import AppError
from app.server import Service
import restore


class Standortintegritaet(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "studio.sqlite3"
        db.setup(self.path)
        self.backup = restore.create_backup(self.path)

    def rejected(self):
        with closing(db.connect(self.backup)) as conn:
            self.assertIsNone(conn.execute("PRAGMA foreign_key_check").fetchone())
        before = self.path.read_bytes(), self.backup.read_bytes()
        for operation, args in ((db.setup, (self.backup,)), (restore.inspect_backup, (self.path, self.backup)),
                                (restore.restore_backup, (self.path, self.backup))):
            with self.subTest(operation=operation.__name__), self.assertRaises(AppError) as error:
                operation(*args)
            self.assertEqual(error.exception.code, "START_VERSION")
            self.assertEqual((self.path.read_bytes(), self.backup.read_bytes()), before)
            self.assertEqual(list(self.backup.parent.iterdir()), [self.backup])

    def test_unknown_remote_or_reader_site(self):
        for prefix in (storage3223.REMOTE, storage3223.EDGE):
            key = prefix + "West.receipt.probe"
            with closing(db.connect(self.backup)) as conn:
                conn.execute("INSERT INTO meta(key,value) VALUES(?,?)", (key, "{}"))
            self.rejected()
            with closing(db.connect(self.backup)) as conn:
                conn.execute("DELETE FROM meta WHERE key=?", (key,))

    def test_contract_points_to_member_of_other_site(self):
        with closing(db.connect(self.backup)) as conn:
            conn.execute("UPDATE contracts SET member_id=11 WHERE id=1 AND site='Nord'")
        self.rejected()

    def test_journal_and_payment_must_reference_the_same_invoice(self):
        with closing(db.connect(self.backup)) as conn:
            invoice = conn.execute("SELECT id FROM fin_invoices WHERE site='Nord' ORDER BY id LIMIT 1").fetchone()[0]
            attempt = conn.execute("""INSERT INTO fin_attempts(invoice_id,method,amount,status,created,updated)
                SELECT id,'card',50,'paid',created,created FROM fin_invoices WHERE site='Sued' ORDER BY id LIMIT 1
                """).lastrowid
            conn.execute("""INSERT INTO fin_ledger(invoice_id,code,amount,attempt_id,created)
                            VALUES (?,'Zahlung',-50,?,'2026-12-31T12:00:00Z')""", (invoice, attempt))
        self.rejected()

    def test_brand_of_other_site_rejected_on_live_read_and_restart(self):
        with closing(db.connect(self.backup)) as conn:
            brand = dict(branding._defaults("Sued"), revision=1)
            conn.execute("INSERT INTO meta VALUES('brand.1.Nord',?)", (json.dumps(brand),))
            with self.assertRaises(AppError):
                branding.view(conn, "Nord")
        self.rejected()

    def test_legacy_label_cannot_shadow_implicit_default(self):
        with closing(db.connect(self.backup)) as conn:
            profile = dict(settings322.defaults("Nord"), label="STUDIO   SÜD")
            conn.execute("INSERT INTO meta VALUES(?,?)", (storage3223.profile("Nord"),
                                                           json.dumps(dict(revision=7, profile=profile))))
        self.rejected()

    def test_legacy_without_history_and_missing_module_table(self):
        profile = dict(settings322.defaults("Nord"), label="Trainingsraum", days=7)
        with closing(db.connect(self.path)) as conn:
            conn.execute("DROP TABLE access_links")
            conn.execute("INSERT INTO meta VALUES(?,?)", (storage3223.profile("Nord"),
                                                           json.dumps(dict(revision=7, profile=profile))))
            conn.execute("INSERT INTO access_proofs(contract_id,used) VALUES(1,1)")
        db.setup(self.path)
        snapshot = restore.create_backup(self.path)
        restore.restore_backup(self.path, snapshot)
        with closing(db.connect(self.path)) as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM access_links").fetchone()[0], 0)
            self.assertEqual(conn.execute("SELECT count(*) FROM access_proofs WHERE site IS NULL AND used=1")
                             .fetchone()[0], 1)
            self.assertEqual(json.loads(conn.execute("SELECT value FROM meta WHERE key=?",
                                                     (storage3223.profile("Nord"),)).fetchone()[0]),
                             dict(revision=7, profile=profile))

    def test_previous_name_can_move_and_previous_limits_stay_in_history(self):
        service = Service(self.path)
        token = service.request("", "login", dict(login="admin"))["session"]

        def save(site, revision, label, total, member):
            profile = dict(settings322.defaults(site), label=label, photoLimits=dict(site=total, member=member))
            service.request(token, "studio.profileSet", dict(_site=site, confirmed=True, profile=profile,
                            request_id=f"standortprobe-{site}-{revision}", revision=revision))

        save("Nord", 0, "Saal A", 4, 1)
        save("Nord", 1, "Saal B", 24, 8)
        save("Sued", 0, "Saal A", 24, 8)
        snapshot = restore.create_backup(self.path)
        restore.restore_backup(self.path, snapshot)
        reopened = Service(self.path)
        self.assertEqual(reopened.request("", "info", {})["siteLabels"], {"Nord": "Saal B", "Sued": "Saal A"})
        token = reopened.request("", "login", dict(login="admin"))["session"]
        active = reopened.request(token, "studio.profileRead", dict(_site="Nord"))
        self.assertNotIn("photoLimits", active["profile"])
        book = reopened.request(token, "studio.profileCatalog", dict(_site="Nord"))
        self.assertEqual(book["history"][0]["profile"]["photoLimits"], {"site": 4, "member": 1})
