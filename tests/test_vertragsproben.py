"""Vertragsproben nur mit separaten Testkonten und kurzlebigem Testzertifikat."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

from scripts import appvertrag311, verwaltungsprobe, teamprofil316
from tests.test_session310 import temporary_config


class Contracts(unittest.TestCase):
    @unittest.skipUnless(teamprofil316.native_supported() or teamprofil316.executable(),
                         "Testzertifikat benötigt die Windows-Laufzeit oder OpenSSL.")
    def test_sites_and_declared_errors(self):
        validate=importlib.util.find_spec("jsonschema") is not None
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            cert=root/"test"/"Server"
            teamprofil316.create(cert.parent,number=1,days=1)
            with temporary_config(dict(SHAPEMYGYM_APP_CERT=str(cert/"station.crt"),
                                       SHAPEMYGYM_APP_KEY=str(cert/"station.key"))):
                report=appvertrag311.probe(root,cert/"ca.crt",validate=validate)
        self.assertEqual(report["schemaValidation"],validate)
        rows=report["contracts"]
        self.assertEqual(len(rows),2)
        self.assertEqual({(r["site"],r["version"]) for r in rows},{("Nord","1.5.0"),("Sued","1.5.0")})
        for row in rows:
            self.assertEqual((row["routes"],row["pairs"]),(18,30))
            self.assertEqual(row["errors"],{"400":1,"413":1,"415":1})

    def test_frontend_path(self):
        self.assertEqual(verwaltungsprobe.frontend_path(verwaltungsprobe.ROOT),"/api/v1")
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"web").mkdir()
            shell=root/"web/shell.js"
            shell.write_text("fetch('/api',{})")
            self.assertEqual(verwaltungsprobe.frontend_path(root),"/api")
            shell.write_text("fetch('/api/v2',{})")
            with self.assertRaises(verwaltungsprobe.Failure):
                verwaltungsprobe.frontend_path(root)
