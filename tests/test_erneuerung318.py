"""Echte Übungszertifikate und ausschließlich temporäre Testordner."""
from datetime import datetime
import json
import os
from pathlib import Path
import secrets
import shutil
import ssl
import tempfile
import unittest
from contextlib import contextmanager

from app import erneuerung318 as cert, monitor317
from app.common import AppError
from app.daemon315 import serve
from app.team316 import context, exchange, fingerprint
from restore import lock_database
from scripts.teamprofil316 import executable, native_supported


@contextmanager
def substitute(module, key, value):
    original = getattr(module, key)
    setattr(module, key, value)
    try:
        yield
    finally:
        setattr(module, key, original)


def interrupted(*args, **kwargs):
    raise OSError('Vorgang unterbrochen')


@unittest.skipUnless(native_supported() or executable(), 'OpenSSL für die lokalen Testprofile erforderlich.')
class Rotation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.seed = Path(temp.name).resolve() / 'Alt'
        cls.old = cert.ensure_profiles(cls.seed, days=1, threshold=0)
        cls.candidate = cls.seed.with_name('Neu')
        cls.new = cert.ensure_profiles(cls.candidate)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / 'Testübung mit Leerzeichen'
        shutil.copytree(self.seed, self.root)

    def copy_pair(self, dest, *, number, days):
        self.assertEqual(number, cert.SETS[dest.name])
        shutil.copytree(self.candidate / dest.name, dest)

    def test_expiry_report_and_redaction(self):
        fresh = self.root.with_name('Leer')
        self.assertEqual(cert.inspect_profiles(fresh)['state'], 'new')
        self.assertFalse(fresh.exists())
        state = cert.inspect_profiles(self.root)
        self.assertEqual(state['state'], 'due')
        self.assertTrue(state['due'])
        self.assertTrue(self.old['changed'])
        self.assertEqual(state['daysLeft'], 0)
        self.assertEqual(state['expiresAt'], min(state['teamExpiresAt'], state['monitorExpiresAt']))
        encoded = json.dumps(state)
        for word in ('PRIVATE KEY', str(self.root), 'station', 'Team-01', 'device', 'digest'):
            self.assertNotIn(word, encoded)
        previous = (self.root / cert.ACTIVE).read_bytes()
        self.assertFalse(cert.ensure_profiles(self.root, threshold=0)['changed'])
        self.assertEqual(previous, (self.root / cert.ACTIVE).read_bytes())

    def test_live_tls_rotation_and_permissions(self):
        team = self.root / 'Teamprofile'
        probe = self.root / 'Pruefprofile'
        first = context(team / 'Team-01', False)
        observer = context(probe / 'Team-01', False)
        password = secrets.token_urlsafe(27)
        login = dict(op='login', _site='Nord', login='admin', password=password)
        with serve(self.root, team=team / 'Server') as manager:
            service = manager.service
            admin = service.request('', 'setup', dict(password=password))['session']
            service.request(admin, 'team.grant', dict(_site='Nord', user='admin', hours=8,
                            device=fingerprint(team / 'Team-01' / 'station.crt'), request_id='wechsel-alt-318'))
            rc, answer = exchange(first, service.team.port, '', login)
            self.assertEqual(rc, 200)
            session = answer['session']
            with self.assertRaises(AppError):
                cert.ensure_profiles(self.root, force=True)
        changed = cert.ensure_profiles(self.root)
        self.assertTrue(changed['changed'])
        self.assertEqual(changed['state'], 'ready')
        self.assertNotEqual(changed['generation'], self.old['generation'])
        marker = json.loads((self.root / cert.ACTIVE).read_bytes())
        self.assertEqual(marker['previous'], cert._marker(self.seed))
        for group in cert.SETS:
            self.assertNotEqual(marker['previous'][group]['ca'], marker['active'][group]['ca'])
        self.assertFalse(list(self.root.rglob('ca.key')))
        self.assertEqual(len(list(self.root.rglob('station.key'))), 5)
        with serve(self.root, team=team / 'Server') as manager:
            service = manager.service
            port = service.team.port
            current = context(team / 'Team-01', False)
            with self.assertRaises(ssl.SSLError):
                exchange(first, port, '', login)
            self.assertEqual(exchange(current, port, session, dict(op='team.me', _site='Nord'))[0], 401)
            self.assertEqual(exchange(current, port, '', login)[0], 401)
            admin = service.request('', 'login', dict(login='admin', password=password))['session']
            devices = service.request(admin, 'team.list', dict(_site='Nord'))['devices']
            self.assertFalse(devices[0]['active'])
            service.request(admin, 'team.grant', dict(_site='Nord', user='admin', hours=8,
                            device=fingerprint(team / 'Team-01' / 'station.crt'), request_id='wechsel-neu-318'))
            self.assertEqual(exchange(current, port, '', login)[0], 200)
        with monitor317.sender(self.root, probe / 'Server', 0) as listener:
            self.assertEqual(monitor317.probe(observer, listener.server_port), 'tls')
            self.assertEqual(monitor317.probe(context(probe / 'Team-01', False), listener.server_port), 'channel')

    def test_clock_boundary_and_simulated_expiry(self):
        at = datetime.fromisoformat(self.old['expiresAt'].replace('Z', '+00:00')).timestamp()
        with substitute(cert.time, 'time', lambda: at - 1):
            self.assertFalse(cert.inspect_profiles(self.root, 0)['due'])
        with substitute(cert.time, 'time', lambda: at + 1):
            self.assertTrue(cert.inspect_profiles(self.root, 0)['due'])
            with substitute(cert, 'create', self.copy_pair):
                new = cert.ensure_profiles(self.root, threshold=0)
                self.assertEqual(new['generation'], self.new['generation'])

    def test_adopt_intact_legacy_without_new_keys(self):
        (self.root / cert.ACTIVE).unlink()
        info = cert.ensure_profiles(self.root, threshold=0)
        self.assertFalse(info['changed'])
        self.assertEqual(self.old['generation'], info['generation'])
        self.assertTrue((self.root / cert.ACTIVE).is_file())

    def test_missing_set_or_key_never_replaced(self):
        for leaf in ('Teamprofile/Team-02/station.key', 'Pruefprofile', 'Teamprofile/Server/ca.crt'):
            path = self.root / leaf
            spare = self.root / 'Fehlt'
            path.rename(spare)
            self.assertEqual(cert.inspect_profiles(self.root)['state'], 'invalid')
            with self.assertRaises(AppError):
                cert.ensure_profiles(self.root, force=True)
            self.assertFalse(path.exists())
            spare.rename(path)

    def test_configured_root_with_lost_or_damaged_marker(self):
        cert.write_report(self.root / 'zentrale318.json', dict(existing=True))
        path = self.root / cert.ACTIVE
        record = json.loads(path.read_bytes())
        record['active']['Teamprofile']['expires'] = 1
        cert.write_report(path, record)
        self.assertEqual(cert.inspect_profiles(self.root)['state'], 'invalid')
        with self.assertRaises(AppError):
            cert.ensure_profiles(self.root)
        path.unlink()
        self.assertEqual(cert.inspect_profiles(self.root)['state'], 'invalid')
        for name in cert.SETS:
            shutil.rmtree(self.root / name)
        self.assertEqual(cert.inspect_profiles(self.root)['state'], 'invalid')
        with self.assertRaises(AppError):
            cert.ensure_profiles(self.root, force=True)
        self.assertFalse(any((self.root / name).exists() for name in cert.SETS))

    def test_foreign_key_catalog_or_certificate(self):
        for leaf in ('Teamprofile/Team-02/station.key', 'Pruefprofile/Server/geraete.json',
                     'Pruefprofile/Team-01/station.crt', 'Teamprofile/Team-02/ca.crt'):
            path = self.root / leaf
            old = path.read_bytes()
            path.write_bytes((self.candidate / leaf).read_bytes())
            with self.assertRaises(AppError):
                cert.ensure_profiles(self.root)
            self.assertEqual(cert.inspect_profiles(self.root)['state'], 'invalid')
            path.write_bytes(old)

    def test_all_devices_verified_even_without_marker(self):
        (self.root / cert.ACTIVE).unlink()
        team = self.root / 'Teamprofile'
        shutil.rmtree(team / 'Team-02')
        shutil.copytree(self.candidate / 'Teamprofile' / 'Team-02', team / 'Team-02')
        with self.assertRaises(AppError):
            cert.ensure_profiles(self.root, force=True)

    def test_busy_or_bad_parameters(self):
        for name in ('austausch318', 'betrieb', 'bestand', 'pruefdienst317.json'):
            with lock_database(self.root / name), self.assertRaises(AppError):
                cert.ensure_profiles(self.root)
        for values in (dict(force=1), dict(days=True), dict(days=31), dict(threshold=14), dict(threshold=-1)):
            with self.assertRaises(AppError):
                cert.ensure_profiles(self.root, **values)
        self.assertEqual(cert.inspect_profiles(self.root)['generation'], self.old['generation'])

    def test_generation_failure_leaves_old_sets(self):
        def fail(dest, **kwargs):
            if dest.name == 'Pruefprofile':
                raise OSError('Versuchsfehler')
            self.copy_pair(dest, **kwargs)
        with substitute(cert, 'create', fail), self.assertRaises(AppError):
            cert.ensure_profiles(self.root)
        self.assertFalse((self.root / cert.JOURNAL).exists())
        self.assertFalse(list(self.root.glob('.wechsel318-*')))
        self.assertEqual(cert.inspect_profiles(self.root)['generation'], self.old['generation'])

    def test_restart_after_each_rename(self):
        rename = cert._rename
        for cut in (1, 2, 3, 4):
            path = self.root.with_name(f'Unterbrechung-{cut}')
            shutil.copytree(self.seed, path)
            count = 0

            def interrupt(a, b):
                nonlocal count
                rename(a, b)
                count += 1
                if count == cut:
                    raise OSError('Wechsel unterbrochen')

            with substitute(cert, 'create', self.copy_pair), \
                 substitute(cert, '_rename', interrupt), self.assertRaises(AppError):
                cert.ensure_profiles(path)
            self.assertEqual(cert.inspect_profiles(path)['state'], 'recovery')
            with substitute(cert, 'create', interrupted):
                state = cert.ensure_profiles(path)
            self.assertTrue(state['changed'])
            self.assertEqual(state['generation'], self.new['generation'])
            self.assertFalse((path / cert.JOURNAL).exists())
            self.assertFalse(list(path.glob('.wechsel318-*')))

    def test_recover_after_commit_before_cleanup(self):
        with substitute(cert, 'create', self.copy_pair), \
             substitute(cert.shutil, 'rmtree', interrupted), self.assertRaises(AppError):
            cert.ensure_profiles(self.root)
        self.assertEqual(cert.inspect_profiles(self.root)['state'], 'recovery')
        self.assertEqual(cert.ensure_profiles(self.root)['generation'], self.new['generation'])

    def test_untrusted_journal_no_outside_access(self):
        extra = self.root.with_name('Nicht anfassen')
        extra.mkdir(mode=0o700)
        cert.write_report(self.root / cert.JOURNAL, dict(stage='../Nicht anfassen', old=cert._marker(self.root), new=None))
        with self.assertRaises(AppError):
            cert.ensure_profiles(self.root)
        self.assertTrue(extra.exists())

    def test_permissions_and_hard_link(self):
        path = self.root / 'Teamprofile' / 'Team-02' / 'station.key'
        if os.name != 'nt':
            path.chmod(0o644)
            self.assertEqual(cert.inspect_profiles(self.root)['state'], 'invalid')
            path.chmod(0o600)
        os.link(path, self.root / 'zweiter-link')
        with self.assertRaises(AppError):
            cert.ensure_profiles(self.root)
