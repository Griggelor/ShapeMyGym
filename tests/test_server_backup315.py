"""Nur Wegwerfprofile und lokal erzeugte Einmalschlüssel. Kein Netz nach außen."""
from contextlib import closing, contextmanager, ExitStack
import json
import os
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from app import db, message_photo, operations, providers_state, server_backup as backup
from app.common import SITES
from app.daemon315 import Engine, ServerManager
from app.errors import SessionExpired

TOOL = Path(__file__).resolve().parents[1] / "scripts" / "server_backup.py"


@contextmanager
def helper(path):
    previous = os.environ.get("SHAPEMYGYM_BACKUP_PYTHON")
    os.environ["SHAPEMYGYM_BACKUP_PYTHON"] = str(path)
    try:
        yield
    finally:
        if previous is None:
            os.environ.pop("SHAPEMYGYM_BACKUP_PYTHON")
        else:
            os.environ["SHAPEMYGYM_BACKUP_PYTHON"] = previous


@contextmanager
def replace(module, name, value):
    previous = getattr(module, name)
    setattr(module, name, value)
    try:
        yield
    finally:
        setattr(module, name, previous)


class Safety(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.key = self.root / "Schlüssel.key"
        self.archive = self.root / "Nord und Sued.studioarchiv"
        self.new = self.root / "Neuer Bestand"
        self.folder = self.root / "Bestand"
        self.source = self.folder / "manager.sqlite3"
        self.peer = self.folder / "partner.sqlite3"

    def profile(self):
        db.setup(self.source, demo=False, profile="server-local")
        providers_state.open_journal(self.peer).close()

    def failure(self, code, fn, *args):
        with self.assertRaises(backup.BackupError) as err:
            fn(*args)
        self.assertEqual(err.exception.code, code)
        self.assertNotIn(str(self.root), str(err.exception))

    def cli(self, op, *args, status=0):
        proc = subprocess.run([sys.executable, "-B", str(TOOL), op, "--key", str(self.key), *map(str, args)],
                              capture_output=True, timeout=40)
        self.assertEqual(proc.returncode, status, proc.stderr)
        self.assertEqual(proc.stdout if status else proc.stderr, b"")
        result = json.loads(proc.stderr if status else proc.stdout)
        self.assertEqual(result["ok"], not status)
        self.assertNotIn(str(self.root), str(result))
        return result


class ProviderSafety(Safety):
    def test_missing_library_never_falls_back_to_plaintext(self):
        runtime = hasattr(sqlite3.Connection, "serialize") and hasattr(sqlite3.Connection, "deserialize")
        code = "BACKUP_LIBRARY" if runtime else "BACKUP_SQLITE"
        with helper(self.root / "fehlt"):
            self.assertFalse(backup.available())
            self.failure(code, backup.create_key, self.key)
            self.assertEqual(self.cli("keygen", status=1)["code"], code)
            self.assertFalse(self.key.exists())
        with helper("python"):
            self.assertFalse(backup.available())

    def test_no_sqlite_serialization(self):
        with replace(backup.sqlite3, "Connection", object):
            self.assertFalse(backup.available())
            self.failure("BACKUP_SQLITE", backup.create_key, self.key)


@unittest.skipUnless(backup.available(), "Optionale AES-GCM- oder SQLite-Laufzeit fehlt")
class ServerBackup(Safety):
    def setUp(self):
        super().setUp()
        backup.create_key(self.key)

    def test_restart_after_live_snapshot(self):
        self.folder.mkdir()
        original = ServerManager(self.source)
        password = secrets.token_hex(18)
        claim = dict(_site=SITES[0], kind="reader", request_id="server-backup-01")
        with closing(original.backend):
            Engine(original)
            old = original.request("", "setup", dict(password=password))["session"]
            case = original.request(old, "remote.report", claim.copy())["case"]
            with closing(db.connect(self.source)) as source, closing(providers_state.open_journal(self.peer)) as peer:
                source.execute("INSERT INTO meta VALUES('marker','Zeichen-vorher')")
                with peer:
                    providers_state.Bucket(peer, "test.orders").put("A", "vorher")
                staged = original.admission.stage(self.folder)
                self.assertIsNotNone(staged)
                self.addCleanup(staged.close)
                source.execute("UPDATE meta SET value='nachher' WHERE key='marker'")
                with peer:
                    providers_state.Bucket(peer, "test.orders").put("A", "nachher")
                report = backup.seal_backup(staged, self.archive, self.key)
                self.assertFalse(staged.copies)
                self.assertEqual(report["bytes"], self.archive.stat().st_size)
                self.assertNotIn(b"SQLite format", self.archive.read_bytes())
                self.assertNotIn(b"Zeichen-vorher", self.archive.read_bytes())
                self.assertEqual(backup.verify_backup(self.archive, self.key), report)
        self.assertEqual(backup.restore_backup(self.archive, self.new, self.key), report)
        self.assertEqual({p.name for p in self.new.iterdir()}, {self.source.name, self.peer.name})
        with closing(db.connect(self.new / self.source.name)) as source:
            self.assertEqual(source.execute("SELECT value FROM meta WHERE key='marker'").fetchone()[0], "Zeichen-vorher")
        with closing(providers_state.open_journal(self.new / self.peer.name)) as peer:
            self.assertEqual(providers_state.Bucket(peer, "test.orders").get("A"), "vorher")
        manager = ServerManager(self.new / self.source.name)
        with closing(manager.backend):
            Engine(manager)
            self.assertEqual(manager.studio, original.studio)
            self.assertFalse(manager.request("", "info", {})["fresh"])
            with self.assertRaises(SessionExpired):
                manager.request(old, "state", dict(_site=SITES[0]))
            current = manager.request("", "login", dict(login="admin", password=password))["session"]
            for site, count in zip(SITES, (1, 0)):
                state = manager.request(current, "state", dict(_site=site))
                self.assertEqual(state["partnerProfile"]["mode"], "local")
                self.assertEqual(state["remote"]["open"], count)
            repeated = manager.request(current, "remote.report", claim.copy())
            self.assertTrue(repeated["repeat"])
            self.assertEqual(repeated["case"]["id"], case["id"])

    def test_photo_deletion_does_not_roll_back(self):
        self.profile()
        pixels = "_wAAAP8A" * 250
        with closing(db.connect(self.source)) as source:
            for site in SITES:
                mail = dict(id=45, appMember=1, member_id=1, text="Nachricht "+site)
                message_photo.attach(source, dict(site=site, member_id=1), mail,
                                     dict(width=25, height=20, rgb=pixels))
                operations._save(source, site, "mail", 45, mail)
            result = backup.create_backup(self.folder, self.archive, self.key)
            self.assertEqual(result["photosExcluded"], 2)
            for site in SITES:
                mail = operations._get(source, site, "mail", 45)
                self.assertTrue(mail["photo"])
                message_photo.remove(source, dict(site=site), mail, dict(id=45, confirmed=True))
        with ExitStack() as stack:
            _, (snapshot, _) = backup._read_archive(self.archive, self.key, stack)
            self.assertNotIn(pixels[:80].encode(), snapshot.serialize())
        backup.restore_backup(self.archive, self.new, self.key)
        with closing(db.connect(self.new / self.source.name)) as restored:
            for site in SITES:
                mail = operations._get(restored, site, "mail", 45)
                self.assertNotIn("photo", mail)
                self.assertEqual(mail["text"], "Nachricht "+site)
                self.assertIsNone(operations._get(restored, site, "photo1.1", 45))

    def test_revoke_after_restore(self):
        self.profile()
        with closing(db.connect(self.source)) as source:
            source.executescript("""
                INSERT INTO ai_keys(active) VALUES(1);
                INSERT INTO ai_cases(status) VALUES('pending');
                INSERT INTO contracts(id,site,start) VALUES(1,'Nord','2026-01-01');
                INSERT INTO access_tickets VALUES('test','Nord',1,1,2,0);
                INSERT INTO access_proofs(used) VALUES(0);
                INSERT OR REPLACE INTO fin_rules(site,automatic) VALUES('Nord',1);
                INSERT INTO meta VALUES('server.1.backup.pending','anfrage'),('server.1.backup.last','1');
            """)
        with closing(providers_state.open_journal(self.peer)) as peer, peer:
            for bucket in ("checkins", "latest", "payments"):
                providers_state.Bucket(peer, bucket).put("probe", True)
        backup.create_backup(self.folder, self.archive, self.key)
        backup.restore_backup(self.archive, self.new, self.key)
        with closing(db.connect(self.new / self.source.name)) as restored:
            for field, table, value in (("active", "ai_keys", 0), ("status", "ai_cases", "expired"),
                                        ("used", "access_tickets", 1), ("used", "access_proofs", 1),
                                        ("automatic", "fin_rules", 0)):
                self.assertEqual(restored.execute(f"SELECT {field} FROM {table}").fetchone()[0], value)
            self.assertIsNone(restored.execute("SELECT 1 FROM meta WHERE key GLOB 'server.1.backup.*'").fetchone())
            audit = list(restored.execute("SELECT site FROM audit WHERE action='Wiederherstellung' ORDER BY id"))
            self.assertEqual(tuple(row[0] for row in audit), SITES)
        with closing(providers_state.open_journal(self.new / self.peer.name)) as peer:
            self.assertEqual(peer.execute("SELECT bucket FROM journal").fetchall(), [("payments",)])

    def test_wrong_key_damage_and_existing_target(self):
        self.profile()
        backup.create_backup(self.folder, self.archive, self.key)
        wrong = self.root / "anderer.key"
        backup.create_key(wrong)
        self.failure("BACKUP_INVALID", backup.restore_backup, self.archive, self.new, wrong)
        original = self.archive.read_bytes()
        for damaged in (original[:-1], b"X" + original[1:], original[:-1]+bytes([original[-1]^1])):
            self.archive.write_bytes(damaged)
            self.failure("BACKUP_INVALID", backup.restore_backup, self.archive, self.new, self.key)
            self.assertFalse(self.new.exists())
        self.archive.write_bytes(original)
        self.failure("BACKUP_EXISTS", backup.restore_backup, self.archive, self.folder, self.key)
        self.failure("BACKUP_EXISTS", backup.create_backup, self.folder, self.archive, self.key)
        self.assertEqual(self.archive.read_bytes(), original)
        def broken_write(stream, data):
            raise OSError("probe")

        with replace(backup, "_write", broken_write):
            self.failure("BACKUP_IO", backup.restore_backup, self.archive, self.new, self.key)
        self.assertFalse(self.new.exists())
        self.assertFalse(list(self.root.glob(".shapemygym-*")))

    def test_key_and_permissions(self):
        backup.check_key(self.key)
        self.failure("BACKUP_EXISTS", backup.create_key, self.key)
        if os.name == "posix":
            self.assertEqual(self.key.stat().st_mode & 0o777, 0o600)
            self.key.chmod(0o644)
            self.failure("BACKUP_KEY", backup.check_key, self.key)
            self.key.chmod(0o600)
            link = self.root / "link"
            link.symlink_to(self.key)
            self.failure("BACKUP_KEY", backup.check_key, link)
        raw = self.key.read_bytes()
        self.key.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
        self.failure("BACKUP_KEY", backup.check_key, self.key)

    def test_incomplete_or_foreign_profile(self):
        db.setup(self.source, demo=False, profile="server-local")
        self.failure("BACKUP_PROFILE", backup.create_backup, self.folder, self.archive, self.key)
        self.assertFalse(self.peer.exists())
        providers_state.open_journal(self.peer).close()
        with replace(backup, "_MAX_DB", 100):
            self.failure("BACKUP_LIMIT", backup.create_backup, self.folder, self.archive, self.key)
        with closing(db.connect(self.source)) as source:
            source.execute("UPDATE meta SET value='local' WHERE key='profile.v1'")
            self.failure("BACKUP_PROFILE", backup.create_backup, self.folder, self.archive, self.key)
            source.execute("UPDATE meta SET value='server-local' WHERE key='profile.v1'")
        with closing(sqlite3.connect(self.peer)) as peer:
            peer.execute("PRAGMA user_version=74")
        self.failure("BACKUP_PROFILE", backup.create_backup, self.folder, self.archive, self.key)
        self.assertFalse(self.archive.exists())

    def test_cli_and_failed_crypto_during_operation(self):
        self.profile()
        self.key.unlink()
        self.assertTrue(self.cli("keygen")["keyCreated"])
        with helper(self.root / "fehlt"):
            self.failure("BACKUP_LIBRARY", backup.create_backup, self.folder, self.archive, self.key)
        self.assertFalse(self.archive.exists())
        info = backup.create_backup(self.folder, self.archive, self.key)
        self.assertEqual(self.cli("verify", "--archive", self.archive), dict(ok=True, **info))
        self.assertEqual(self.cli("restore", "--archive", self.archive, "--target", self.new), dict(ok=True, **info))


if __name__ == "__main__":
    unittest.main()
