"""Vollständiger Abgleich frischer Kopien und bisheriger Selbsttest nach der Einrichtung."""
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import os
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from scripts import check_portable as check
from tests.ersatz import substitute


class Paketstand(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()/"Studio Süd"
        self.folder = self.root/"Übung"
        self.folder.mkdir(parents=True)
        self.file = self.folder/"Start mit Leerzeichen.cmd"
        self.file.write_bytes(b"@echo off\r\n")
        self.manifest = self.root/"SHA256SUMS.txt"
        self.digest = sha256(self.file.read_bytes()).hexdigest()
        self.line = f"{self.digest}  Übung/Start mit Leerzeichen.cmd\n"
        self.manifest.write_bytes(self.line.encode())
        self.enterContext(substitute(check, "ROOT", self.root))
        self.output = self.enterContext(redirect_stdout(StringIO()))

    def reject(self):
        with self.assertRaises(check.CheckError):
            check.verify_files(vollstaendig=True)

    def test_complete_and_portable_ci_manifest(self):
        self.manifest.write_bytes(self.line.replace("\n", "\r\n").encode("utf-8-sig"))
        check.verify_files(vollstaendig=True)
        (self.root/".gitattributes").write_bytes(b"* text=auto\n")
        (self.root/"runtime").mkdir()
        (self.root/"runtime"/"python313._pth").write_bytes(b"python313.zip\n.\n..\n")
        from scripts.ci_portabel331 import inventory
        expected = inventory(self.root)
        self.manifest.write_bytes(expected)
        with substitute(check, "check_start", lambda tmp: self.assertTrue(tmp.is_dir())):
            self.assertEqual(check.main(["--vollstaendig"]), 0)
        self.assertIn("SHA-256 für 3 Dateien", self.output.getvalue())
        self.assertEqual(inventory(self.root), expected)

    def test_manifest_required_before_start_only_in_strict_mode(self):
        self.manifest.unlink()
        starts = []
        with substitute(check, "check_start", starts.append):
            self.assertEqual(check.main(["--vollstaendig"]), 1)
            self.assertFalse(starts)
            self.assertEqual(check.main([]), 0)
            self.assertEqual(len(starts), 1)
            self.assertFalse(starts[0].exists())

    def test_in_use_with_extra_files_and_empty_folder(self):
        data = self.root/"daten"
        data.mkdir()
        self.reject()
        (data/"lokal.txt").write_text("Probe", encoding="utf-8")
        check.verify_files()
        self.reject()
        self.assertNotIn("lokal.txt", self.output.getvalue())
        self.file.write_bytes(b"neu")
        with self.assertRaises(check.CheckError):
            check.verify_files()

    def test_modified_missing_and_unexpected(self):
        self.file.write_bytes(b"neu")
        self.reject()
        self.file.unlink()
        (self.folder/"andere.cmd").write_bytes(b"@echo off\r\n")
        self.reject()
        self.file.write_bytes(b"@echo off\r\n")
        self.reject()

    def test_invalid_duplicate_and_ambiguous_names(self):
        for contents in ("", "kein Beleg\n", self.line*2, self.line.replace("Übung", "übung"),
                         self.line + self.line.replace("Ü", "U\u0308"),
                         self.line + f"{self.digest}  SHA256SUMS.txt\n"):
            with self.subTest(contents=contents):
                self.manifest.write_bytes(contents.encode())
                self.reject()
        for name in ("/Datei", "../Datei", "./Datei", "Ordner//Datei", "C:/Datei", "Ordner\\Datei"):
            with self.subTest(name=name):
                self.manifest.write_bytes(f"{self.digest}  {name}\n".encode())
                self.reject()

    def test_windows_names_and_reparse_points_on_all_platforms(self):
        for name in ("NUL", "con.txt", "aux.dat", "COM1", "LPT2.dok", "x ", "x.", "x|y", "x:y", "x?y"):
            with self.subTest(name=name):
                self.assertFalse(check.portable_part(name))
        original = Path.lstat
        def reparse(path):
            result = original(path)
            if path == self.folder:
                return SimpleNamespace(st_mode=result.st_mode, st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT)
            return result
        with substitute(Path, "lstat", reparse):
            self.reject()

    def test_file_directory_and_broken_symlink(self):
        link = self.root/"Verweis"
        try:
            link.symlink_to(self.file)
        except (OSError, NotImplementedError):
            self.skipTest("Lokale Symbolverknüpfungen nicht verfügbar")
        self.reject()
        link.unlink()
        # Auch eine aufgeführte Datei mit korrektem Hash darf kein Verweis sein.
        original = self.root.parent/"Original"
        self.file.rename(original)
        self.file.symlink_to(original)
        self.reject()
        self.file.unlink()
        original.rename(self.file)
        link.symlink_to(self.folder, target_is_directory=True)
        self.reject()
        link.unlink()
        link.symlink_to(self.root/"fehlt")
        self.reject()
        link.unlink()
        self.manifest.unlink()
        self.manifest.symlink_to(self.root/"fehlt")
        self.reject()

    @unittest.skipUnless(os.name == "nt", "Verzeichnisverbindungen unter Windows")
    def test_windows_junction_with_and_without_target(self):
        from _winapi import CreateJunction
        target = self.root.parent/"Ziel"
        target.mkdir()
        link = self.root/"Verbindung"
        CreateJunction(str(target), str(link))
        self.reject()
        target.rmdir()
        self.reject()
