"""Lokale Integrationsprüfungen, ausschließlich in temporären Ordnern."""
import io
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing, redirect_stdout
from pathlib import Path

from app import db, server
import restore


class RestoreTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name).resolve() / "Prüfung #1"
        self.path = self.data / "studio.sqlite3"
        self.work = self.data / "arbeitsbereich.sqlite3"
        self.folder = self.data / "Sicherungen"
        db.setup(self.path, demo=True)
        db.setup(self.work, demo=False)

    def cli(self, *answers):
        out = io.StringIO()
        data = iter(answers)
        with redirect_stdout(out):
            restore.main(root=self.data, read=lambda _: next(data))
        return out.getvalue()

    def scalar(self, path, sql):
        with closing(db.connect(path)) as conn:
            return conn.execute(sql).fetchone()[0]

    def test_server_backup_and_safety_copy(self):
        with closing(db.connect(self.path)) as conn:
            conn.execute("INSERT INTO ai_keys(active) VALUES(1)")
            conn.execute("INSERT INTO ai_cases(status) VALUES('pending')")
            conn.execute("INSERT INTO access_tickets(digest,site,contract_id,issued,expires) "
                         "VALUES('test','Nord',1,1,100)")
            conn.execute("INSERT INTO access_proofs(site,contract_id) VALUES('Nord',1)")
            conn.execute("INSERT OR REPLACE INTO fin_rules(site,automatic) VALUES('Nord',1)")
            snap = self.folder / server.backup(self.path)
            conn.execute("UPDATE members SET name='Neuer Stand' WHERE id=1")
        original = snap.read_bytes()
        self.assertEqual(restore.inspect_backup(self.path, snap),
                         dict(members=12, contracts=14, fin_invoices=10))
        safety = restore.restore_backup(self.path, snap)
        self.assertEqual(original, snap.read_bytes())
        select = "SELECT name FROM members WHERE id=1"
        self.assertEqual(self.scalar(safety, select), "Neuer Stand")
        self.assertEqual(self.scalar(self.path, select), db.NAMES[0])
        self.assertEqual(self.scalar(self.path, "PRAGMA integrity_check"), "ok")
        self.assertEqual(self.scalar(self.path, "SELECT SUM(active) FROM ai_keys"), 0)
        self.assertEqual(self.scalar(self.path, "SELECT COUNT(*) FROM ai_cases WHERE status='pending'"), 0)
        for table in ("access_tickets", "access_proofs"):
            self.assertEqual(self.scalar(self.path, f"SELECT MIN(used) FROM {table}"), 1)
        self.assertEqual(self.scalar(self.path, "SELECT SUM(automatic) FROM fin_rules"), 0)
        self.assertEqual(self.scalar(self.path, "SELECT COUNT(*) FROM audit WHERE actor='offline'"), 2)
        self.assertEqual(self.scalar(self.work, "SELECT COUNT(*) FROM members"), 0)
        restore.restore_backup(self.path, safety)
        self.assertEqual(self.scalar(self.path, select), "Neuer Stand")
        db.setup(self.path)
        self.assertEqual(self.scalar(self.path, "PRAGMA journal_mode"), "wal")

    def test_two_modes_numbered_and_confirmation_required(self):
        self.assertIn("Noch keine Sicherungen", self.cli(""))
        self.cli("D")
        self.cli("A")
        rows = restore.list_backups(self.data)
        self.assertEqual({pair[0] for pair in rows}, {self.path, self.work})
        first = self.cli("")
        self.assertIn("Arbeitsbereich", first)
        self.assertIn("Demo", first)
        for _, name in rows:
            self.assertIn(name.name, first)
        n = str(next(i for i, row in enumerate(rows, 1) if row[0] == self.work))
        with closing(db.connect(self.work)) as conn:
            conn.execute("INSERT INTO members(site,name,email,created) VALUES('Nord','Test','x','x')")
        self.assertIn("Abgebrochen", self.cli(n, "ja"))
        self.assertEqual(self.scalar(self.work, "SELECT COUNT(*) FROM members"), 1)
        self.assertEqual(len(restore.list_backups(self.data)), 2)
        for invalid in ("0", "100", "-1", "../studio.sqlite3"):
            with self.assertRaises(ValueError):
                self.cli(invalid)
        self.assertIn("Wiederhergestellt", self.cli(n, "WIEDERHERSTELLEN"))
        self.assertEqual(self.scalar(self.work, "SELECT COUNT(*) FROM members"), 0)
        self.assertEqual(len(restore.list_backups(self.data)), 3)

    def test_missing_target_and_sidecar_prevention(self):
        snap = restore.create_backup(self.path)
        self.path.unlink()
        sidecar = Path(str(self.path) + "-wal")
        sidecar.write_bytes(b"unfinished")
        with self.assertRaisesRegex(ValueError, "Begleitdateien"):
            restore.restore_backup(self.path, snap)
        self.assertFalse(self.path.exists())
        self.assertEqual(sidecar.read_bytes(), b"unfinished")
        sidecar.unlink()
        self.assertIsNone(restore.restore_backup(self.path, snap))
        self.assertEqual(self.scalar(self.path, "SELECT COUNT(*) FROM members"), 12)

    def test_wrong_mode_path_and_changed_snapshot(self):
        snapshot = restore.create_backup(self.path)
        outside = self.data / "studio-copy.sqlite3"
        shutil.copyfile(snapshot, outside)
        with self.assertRaises(ValueError):
            restore.restore_backup(self.path, outside)
        renamed = self.folder / "arbeitsbereich-falsch.sqlite3"
        shutil.copyfile(snapshot, renamed)
        with self.assertRaisesRegex(ValueError, "Datenbestand"):
            restore.restore_backup(self.work, renamed)
        with self.assertRaisesRegex(ValueError, "Ziel"):
            restore.restore_backup(self.work, snapshot)
        old = restore._identity(snapshot)
        with closing(db.connect(snapshot)) as conn:
            conn.execute("UPDATE members SET name='Verändert' WHERE id=1")
        os.utime(snapshot, (100, 100))
        with self.assertRaisesRegex(ValueError, "geändert"):
            restore.restore_backup(self.path, snapshot, expected=old)
        self.assertEqual(self.scalar(self.path, "SELECT name FROM members WHERE id=1"), db.NAMES[0])
        self.assertFalse(list(self.data.rglob("*.part")))

    def test_reject_broken_schema_foreign_key_and_corruption(self):
        snapshot = restore.create_backup(self.path)
        for sql in ("DROP TABLE tasks", "UPDATE contracts SET member_id=999 WHERE id=1",
                    "UPDATE meta SET value='2' WHERE key='version'",
                    "CREATE TRIGGER z AFTER UPDATE ON ai_keys BEGIN DELETE FROM users; END"):
            candidate = self.folder / "studio-falsch.sqlite3"
            shutil.copyfile(snapshot, candidate)
            with closing(sqlite3.connect(candidate)) as conn, conn:
                conn.execute("PRAGMA foreign_keys=OFF")
                conn.execute(sql)
            with self.assertRaises(ValueError):
                restore.restore_backup(self.path, candidate)
        candidate.write_bytes(b"kein SQLite")
        with self.assertRaises((ValueError, sqlite3.Error)):
            restore.restore_backup(self.path, candidate)
        target = self.path.read_bytes()
        self.path.write_bytes(b"defekt")
        with self.assertRaises((ValueError, sqlite3.Error)):
            restore.restore_backup(self.path, snapshot)
        self.assertEqual(self.path.read_bytes(), b"defekt")
        self.path.write_bytes(target)
        self.assertTrue(target)
        self.assertEqual(len(restore.list_backups(self.data)), 2)
        self.assertFalse(list(self.data.rglob("*.part")))

    def test_failed_swap_preserves_original_and_safety_copy(self):
        snap = restore.create_backup(self.path)
        self.assertEqual(self.scalar(self.path, "PRAGMA journal_mode"), "wal")
        with closing(db.connect(self.path)) as conn:
            conn.execute("UPDATE members SET name='Unverändert' WHERE id=1")
        def fail(*args):
            raise PermissionError("Testabbruch unmittelbar vor Austausch")
        original = os.replace
        try:
            os.replace = fail
            with self.assertRaises(PermissionError):
                restore.restore_backup(self.path, snap)
        finally:
            os.replace = original
        rows = [p for _, p in restore.list_backups(self.data) if p != snap]
        self.assertEqual(len(rows), 1)
        for path in [self.path, *rows]:
            self.assertEqual(self.scalar(path, "SELECT name FROM members WHERE id=1"), "Unverändert")
        self.assertFalse(list(self.data.rglob("*.part")))

    def test_process_locks(self):
        snapshot = restore.create_backup(self.path)
        code = ("from restore import lock_database\nimport sys\n"
                "try:\n    with lock_database(sys.argv[1]): pass\n"
                "except ValueError:\n    sys.exit(7)")
        def probe():
            return subprocess.run([sys.executable, "-B", "-c", code, str(self.path)],
                                  cwd=db.ROOT, capture_output=True, timeout=15).returncode
        with restore.lock_database(self.path):
            self.assertEqual(probe(), 7)
            with self.assertRaisesRegex(ValueError, "belegt"):
                restore.restore_backup(self.path, snapshot)
            with self.assertRaisesRegex(ValueError, "belegt"):
                restore.create_backup(self.path)
            restore.create_backup(self.work)
        self.assertEqual(probe(), 0)
        with restore.lock_mcp(self.path), restore.lock_mcp(self.path):
            with self.assertRaisesRegex(ValueError, "belegt"):
                restore.restore_backup(self.path, snapshot)
        self.assertTrue(restore.restore_backup(self.path, snapshot).exists())

    def test_mcp_host_can_coexist_with_studio_but_not_restore(self):
        def host():
            frame = json.dumps(dict(id=1, jsonrpc="2.0", method="ping")) + "\n"
            return subprocess.run([sys.executable, "-B", str(db.ROOT / "mcp_stdio.py")],
                                  cwd=db.ROOT, input=frame, text=True, capture_output=True, timeout=15,
                                  env={**os.environ, "SHAPEMYGYM_MCP_TOKEN": "dummy",
                                       "SHAPEMYGYM_DB": str(self.path)})
        with restore.lock_database(self.path), restore.lock_mcp(self.path):
            proc = host()
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(json.loads(proc.stdout)["result"], {})
        with restore.lock_mcp(self.path, shared=False):
            proc = host()
            self.assertEqual(proc.returncode, 2, proc.stderr)
            self.assertEqual(proc.stdout, "")
            self.assertIn("belegt", proc.stderr)


if __name__ == "__main__":
    unittest.main()
