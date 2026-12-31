"""Rechte beim ersten Start und beim Wiederverwenden privater Testprofile."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import os
from pathlib import Path
import secrets
import stat
import subprocess
import sys
import tempfile
import unittest
from tests.ersatz import substitute
from app import betriebsschutz331 as protection

from app import archiv317, db, providers_state, recovery317, server, server_backup, zentrale318
from app.betriebsschutz331 import private_directory, reserve_database, write_new
from app.common import SITES
from app.daemon315 import serve
from scripts import teamprofil316
import restore


class Betriebsschutz(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.root = self.base / "Lokale Übung" / "Betrieb" / "Zentrale"

    def check_private(self, *paths):
        for path in paths:
            with self.subTest(name=path.name):
                self.assertTrue(path.exists())
                if os.name == 'posix':
                    self.assertEqual(stat.S_IMODE(path.stat().st_mode) & 0o077, 0)

    def test_marker_cleanup_while_reading(self):
        path = self.base / "dienst.json"
        write_new(path, b"{}")
        waits = []
        unlink = Path.unlink

        def busy(marker, *, missing_ok):
            self.assertEqual(marker, path)
            self.assertTrue(missing_ok)
            if not waits:
                error = PermissionError()
                error.winerror = 32
                raise error
            return unlink(marker, missing_ok=missing_ok)

        with substitute(Path, "unlink", busy), substitute(protection.time, "sleep", waits.append):
            protection.remove_status(path)
            protection.remove_status(path)
        self.assertEqual(waits, [.01])
        self.assertFalse(path.exists())

    def test_cleanup_propagates_unrelated_errors(self):
        path = self.base / "dienst.json"
        write_new(path, b"{}")
        waits = []
        def denied(*args, **kwargs):
            raise PermissionError()
        with substitute(Path, "unlink", denied), substitute(protection.time, "sleep", waits.append):
            with self.assertRaises(PermissionError):
                protection.remove_status(path)
        self.assertEqual(waits, [])
        self.assertEqual(path.read_bytes(), b"{}")

    def test_parallel_creation(self):
        path = self.root / 'Daten.sqlite3'
        def reserve(_):
            private_directory(path.parent)
            return reserve_database(path)
        with ThreadPoolExecutor(max_workers=6) as pool:
            self.assertEqual(sum(pool.map(reserve, range(24))), 1)
        self.check_private(path, self.root, self.root.parent, self.root.parent.parent)
        path.write_bytes(b'Beleg')
        self.assertFalse(reserve_database(path))
        with self.assertRaises(FileExistsError):
            write_new(path, b'anderer Beleg')
        self.assertEqual(path.read_bytes(), b'Beleg')
        with self.assertRaises(OSError):
            private_directory(path / 'Unterordner')

    def test_existing_modes_and_data(self):
        private_directory(self.root)
        manager = self.root / 'studio.sqlite3'
        journal = self.root / 'partner.sqlite3'
        db.setup(manager)
        with closing(providers_state.open_journal(journal)) as peer, peer:
            peer.execute("INSERT INTO journal VALUES ('probe','1','ok')")
        if os.name == 'posix':
            self.root.chmod(0o750)
            manager.chmod(0o640)
            journal.chmod(0o640)
        paths = (self.root, manager, journal)
        before = [p.stat().st_mode for p in paths]
        private_directory(self.root / 'Neu' / 'Archiv')
        db.setup(manager)
        with closing(providers_state.open_journal(journal)) as peer:
            self.assertEqual(peer.execute("SELECT payload FROM journal").fetchall(), [('ok',)])
        self.assertEqual([p.stat().st_mode for p in paths], before)

    def test_central_configuration_and_local_backup(self):
        root = zentrale318.directory(self.root, create=True)
        config = root / zentrale318.CONFIG
        record = dict(value=zentrale318.DEFAULTS, revision='a' * 24)
        archiv317.write_report(config, record)
        self.assertEqual(zentrale318.load(root), record)
        path = root / 'Einzelbetrieb' / 'studio.sqlite3'
        db.setup(path)
        snapshot = restore.create_backup(path)
        self.assertEqual(restore.inspect_backup(path, snapshot)['members'], 12)
        self.check_private(root, root.parent, root.parent.parent, config, path.parent, path,
                           Path(str(path) + '.run'), Path(str(path) + '.mcp.run'),
                           snapshot.parent, snapshot)

    def test_manager_backup(self):
        path = self.root / 'studio.sqlite3'
        db.setup(path)
        snapshot = self.root / 'Sicherungen' / server.backup(path)
        self.assertEqual(restore.inspect_backup(path, snapshot)['members'], 12)
        self.check_private(path, snapshot.parent, snapshot)

    def test_server_and_restart(self):
        with serve(self.root) as server:
            service = server.service
            token = service.request('', 'setup', dict(password=secrets.token_urlsafe(27)))['session']
            for site in SITES:
                state = service.request(token, 'state', dict(_site=site))
                self.assertEqual(state['ctx']['site'], site)
        profile = self.root / 'profil.id'
        folder = self.root / 'bestand'
        self.check_private(self.root, self.root.parent, self.root.parent.parent, folder,
                           profile, self.root / 'bestand.run', folder / 'manager.sqlite3',
                           folder / 'partner.sqlite3')
        with serve(self.root) as server:
            self.assertEqual(server.service.studio, profile.read_text('ascii'))
            self.assertFalse(server.service.request('', 'info', {})['fresh'])

    def test_encrypted_copy(self):
        if not server_backup.available():
            self.skipTest('Verschlüsselte Sicherung nicht verfügbar.')
        private_directory(self.root)
        key, archive = self.root / 'server.key', self.root / 'stand.studioarchiv'
        copy = self.root / 'kopie.studioarchiv'
        folder = self.root / 'bestand'
        db.setup(folder / 'manager.sqlite3', demo=False, profile='server-local')
        providers_state.open_journal(folder / 'partner.sqlite3').close()
        server_backup.create_key(key)
        server_backup.create_backup(folder, archive, key)
        recovery317._materialize(archive, copy)
        self.check_private(key, archive, copy)
        self.assertEqual(server_backup.verify_backup(copy, key)['profile'], 'server-local')

    def test_team_configuration(self):
        if not (teamprofil316.native_supported() or teamprofil316.executable()):
            self.skipTest('Keine lokale Laufzeit für Testprofile.')
        teamprofil316.create(self.root, number=1, days=2)
        teamprofil316.validate_pair(self.root)
        self.check_private(self.root, self.root.parent, self.root.parent.parent,
                           *self.root.rglob('*'))

    @unittest.skipUnless(os.name == 'posix', 'Umask gilt für POSIX.')
    def test_umask_in_separate_process(self):
        # Die Umask gilt pro Prozess. Laufende Prüfungen dürfen sie nie teilen.
        program = """
import os, sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from app.betriebsschutz331 import private_directory, write_new
root = Path(sys.argv[1])
os.umask(0)
private_directory(root)
write_new(root / 'profil.id', b'test')
assert os.umask(0o200) == 0
write_new(root / 'lesen', b'test')
assert os.umask(0o077) == 0o200
"""
        subprocess.run([sys.executable, '-I', '-B', '-X', 'utf8', '-c', program, self.root],
                       cwd=Path(__file__).resolve().parents[1], check=True, timeout=30)
        self.check_private(self.root, self.root.parent, self.root.parent.parent)
        self.assertEqual(stat.S_IMODE((self.root / 'profil.id').stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE((self.root / 'lesen').stat().st_mode), 0o400)
