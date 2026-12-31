"""Private Einzelarchive ohne Laufzeitinstallation prüfen."""
from pathlib import Path
import tempfile
import unittest
import zipfile

from scripts import modularchiv339 as archive, modulpaket335 as module
from tests.ersatz import substitute


class Archive(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.target = self.base/"Modul Nord.zip"

    def test_preview_repeated_and_verified(self):
        count,digest = archive.build("vorschau",self.target,set())
        self.assertEqual((count,digest),archive.build("vorschau",self.target,set(),check_only=True))
        self.assertEqual((count,digest),archive.build("vorschau",self.base/"zweite.zip",set()))
        with zipfile.ZipFile(self.target) as z:
            self.assertIn("ShapeMyGym-Vorschau/index.html",z.namelist())
            self.assertFalse(any("runtime" in name for name in z.namelist()))
        with zipfile.ZipFile(self.target,"a") as z:
            z.writestr("weitere.txt","synthetisch")
        with self.assertRaises(ValueError):
            archive.build("vorschau",self.target,set(),check_only=True)

    def test_existing_destination_and_filter(self):
        with self.assertRaises(ValueError):
            archive.build("vorschau",self.target,{"shapemygym"})
        self.assertFalse(self.target.exists())
        self.target.write_bytes(b"erhalten")
        with self.assertRaises(FileExistsError):
            archive.build("vorschau",self.target,set())
        self.assertEqual(self.target.read_bytes(),b"erhalten")

    def test_runtime_requires_full_reference(self):
        with substitute(module,"ROOT",self.base):
            with self.assertRaises(OSError):
                archive.runtime()
            for name in ("runtime","runtime-linux"):
                folder=self.base/name
                folder.mkdir()
                for n in range(20):
                    (folder/f"teil{n}").write_bytes(b"kein Laufzeitbestand")
            with self.assertRaises(ValueError):
                archive.runtime()
            (folder/"teil0").unlink()
            (folder/"teil0").mkdir()
            with self.assertRaises(ValueError):
                archive.runtime()

    def test_manager_layout_and_manifest(self):
        # Strukturprobe ohne ausführbare Testdateien oder fremde Laufzeit.
        standin={"runtime/licence.txt":b"vorlage","runtime-linux/licence.txt":b"vorlage"}
        with substitute(archive,"runtime",lambda:standin):
            files=archive._files("verwaltung",set())
        files={name.removeprefix("ShapeMyGym-Verwaltung/"):data for name,data in files.items()}
        manifest=files.pop(module.MANIFEST)
        self.assertEqual(manifest,archive.reference.manifest(
            {name:archive.reference.sha(blob) for name,blob in files.items()}))
        self.assertTrue({"Start_Linux.sh","Start_Windows.cmd","START_HIER.txt","linux-python.sh",
                         "app/server.py","web/main.js","LICENSE.md","DRITTKOMPONENTEN.md"}<=set(files))
        self.assertNotIn("app/simulator.py",files)
        self.assertIn(b"\r\n",files["Start_Windows.cmd"])
        self.assertNotIn(b"\r",files["Start_Linux.sh"])
        self.assertEqual(archive._mode("runtime-linux/python3.13") & 0o777,0o755)
