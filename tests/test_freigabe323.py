"""Alle Negativbeispiele sind erfunden. Keine private Prüfliste im Git-Stand."""
import io
from pathlib import Path
import tempfile
import unittest
import zipfile
from scripts.freigabe323 import check, normalize, terms_file


class Freigabe(unittest.TestCase):
    def test_normal(self):
        check("app/studio.py",b"ShapeMyGym",{"probeverein"})

    def test_spelling(self):
        for codec in ("utf-8","utf-16le","utf-16be","utf-32le","utf-32be"):
            for name in ("Probe-Verein","PROBE.VEREIN", "probe vere!n"):
                with self.subTest(codec=codec,name=name), self.assertRaises(ValueError):
                    check("ok.txt",name.encode(codec),{"probeverein"})

    def test_location(self):
        with self.assertRaises(ValueError):
            check("docs/Probe-Verein/ok.txt",b"",{"probeverein"})

    def test_no_private_files(self):
        for p in (".env","daten/a","x.key","a.sqlite3","laufzeit/p","Quelle.bundle","a.exe",
                  "test/a.PDF","daten/alt.json","../test","/x","test\\bad","vergleich/a","a.apk",
                  "kopie.studioarchiv","profil.STUDIOPROFIL"):
            with self.subTest(file=p), self.assertRaises(ValueError):
                check(p,b"",set())

    def test_archive(self):
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w") as archive:archive.writestr("assets/name.html","Probe-Verein")
        with self.assertRaises(ValueError):
            check("mobile/ShapeMyGym_3.26.0_Offline.apk",buf.getvalue(),{"probeverein"},package=True)
        with self.assertRaises(ValueError):
            check("picture.png",buf.getvalue(),set())

    def test_allow_only_explicit_terms(self):
        with tempfile.TemporaryDirectory() as where:
            file=Path(where)/"check.txt"
            file.write_text("# leer\n",encoding="utf-8")
            self.assertRaises(ValueError,terms_file,file)
            file.write_text("Probe-Verein\n PROBEVEREIN",encoding="utf-8")
            self.assertEqual(terms_file(file),{"probeverein"})
        self.assertRaises(ValueError,terms_file,Path(__file__))

    def test_unexpected_content(self):
        for data in (b"SQLite format 3\0",b"%PDF-1.6",b"-----BEGIN "+"PRIVATE KEY-----".encode()):
            with self.assertRaises(ValueError):
                check("ok.txt",data,set())
