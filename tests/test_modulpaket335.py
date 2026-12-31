"""Ausgelieferte Ordner ohne Projektpfad, Labor oder vorhandene Studiobestände prüfen."""
from contextlib import redirect_stderr
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from scripts import ci_archiv, modulpaket335 as package
from tests.ersatz import substitute


# Die kompakte Laufzeit trägt den ursprünglichen Projektordner über ihre
# ._pth-Datei selbst im isolierten Modus ein. Keinen Ersatzimport von dort zulassen.
ISOLATE = """
import sys
from pathlib import Path
sys.path[:] = [p for p in sys.path if not (Path(p) / 'app').is_dir()]
sys.path.insert(0, str(Path.cwd().resolve()))
import studio
assert Path(studio.__file__).resolve().parent == Path.cwd().resolve()
"""


class Modulpaket(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.target = self.root / "Paket Süd"
        self.source = self.root / "Quellstand"
        self.copy = self.root / "Frische Kopie"

    def sources(self, module):
        names = {"LICENSE.md", "DRITTKOMPONENTEN.md", "docs/Modulpaket335.md", package.CATALOG}
        if module == "verwaltung":
            names.update(package.PYTHON | package.RESOURCES)
            names.update("web/" + item for item in package.web.MANAGER | package.web.MEMBER)
        else:
            names.update("mobile/Vorschau/" + name for name in package.preview())
        for name in names:
            path = self.source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(package.ROOT / name, path)
        self.enterContext(substitute(package, "ROOT", self.source))

    def fresh(self, module):
        count = package.export(module, self.target)
        shutil.copytree(self.target, self.copy)
        shutil.rmtree(self.target)
        self.assertEqual(package.export(module, self.copy, check_only=True), count)
        lines = (self.copy / package.MANIFEST).read_text(encoding="utf-8").splitlines()
        paths = {p.relative_to(self.copy).as_posix() for p in self.copy.rglob("*") if p.is_file()}
        paths.remove(package.MANIFEST)
        self.assertTrue({"LICENSE.md", "DRITTKOMPONENTEN.md", "START.md"} <= paths)
        self.assertEqual(len(paths), count)
        self.assertEqual(lines, [f"{sha256((self.copy / p).read_bytes()).hexdigest()}  {p}"
                                 for p in sorted(paths)])
        return paths

    def test_verwaltung_start_buchung_neustart_nord_sued(self):
        self.sources("verwaltung")
        for name in ("daten/studio.sqlite3", "web/privat.key", "app/extern.py", "app/simulator.py",
                     "runtime/start", "web/sim/index.html", "app/lab.py", "app/manager_node.py"):
            path = self.source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"nur-lokale-testdatei")
        paths = self.fresh("verwaltung")
        self.assertTrue({"web/reception.js", "web/main.js", "web/member.js", "app/vendor/qrencoder.py",
                         "app/vendor/LICENSE.qrencoder.txt", "app/vendor/LICENSE.reportlab.txt",
                         "app/vendor/LICENSE.tzdata.txt", "app/Berlin.tzif"} <= paths)
        self.assertFalse(any(name.startswith(("runtime", "web/sim/", "daten/", "mobile/", "app/sim_"))
                             or name.endswith((".key", ".sqlite3", ".pem")) for name in paths))
        self.assertFalse({"app/extern.py", "app/lab.py", "app/simulator.py", "app/manager_node.py"} & paths)
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("SHAPEMYGYM_", "PYTHONPATH", "PYTHONHOME", "PYTHONOPTIMIZE"))}
        command = [sys.executable, "-B", "-I", "-S", "-X", "utf8"]
        subprocess.run(command + ["scripts/check_portable.py", "--vollstaendig"], cwd=self.copy,
                       env=env, check=True, timeout=100, stdout=subprocess.DEVNULL)
        package.export("verwaltung", self.copy, check_only=True)
        for mode in ("first", "again"):
            subprocess.run(command + ["-c", ISOLATE + ci_archiv.BOOKING, mode], cwd=self.copy,
                           env=env, check=True, timeout=90)

    def test_vorschau_nur_lokale_browserdateien(self):
        paths = self.fresh("vorschau")
        html = (self.copy / "index.html").read_text(encoding="utf-8")
        self.assertIn("connect-src 'none'", html)
        refs = re.findall(r'(?:src|href)="([^"]+)"', html)
        self.assertEqual({name for name in paths if name.startswith("static/")},
                         {name.removeprefix("./") for name in refs})
        self.assertTrue(all(name.startswith("./static/") for name in refs))
        self.assertEqual({p for p in paths if not p.startswith("static/")},
                         {"index.html", "LICENSE.md", "DRITTKOMPONENTEN.md", "START.md"})
        sample = (self.copy / "static/demo311.js").read_text(encoding="utf-8")
        home = json.loads(sample.removeprefix("window.clubSample=").rstrip(";\n"))["home"]
        self.assertEqual(home["site"], "Nord")
        self.assertEqual(home["courses"][0]["booked"], 1)
        if os.getenv("SMG_MODUL_BROWSER") == "1":
            self.browser_start()

    def browser_start(self):
        # Optional im Browser-Job. Auch dort die Datei direkt und ohne Webserver öffnen.
        with substitute(sys, "path", [str(package.ROOT / "tests/browser"), *sys.path]):
            from headless import browser_profile
        chrome = shutil.which("google-chrome") or shutil.which("chromium")
        self.assertIsNotNone(chrome, "Chrome für SMG_MODUL_BROWSER=1 erforderlich")
        with browser_profile() as profile:
            result = subprocess.run(
                [chrome, "--headless", "--no-first-run", "--no-default-browser-check",
                 "--disable-background-networking", "--user-data-dir=" + profile,
                 "--virtual-time-budget=1200", "--dump-dom", (self.copy / "index.html").as_uri()],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True, timeout=45)
        page = result.stdout.decode("utf-8")
        for label in ("Offline-Demo", "Studio Nord", "Dein Training", "Demo neu starten"):
            self.assertTrue(label in page, "Fehlende Anzeige in der App-Vorschau · " + label)

    def test_veraenderte_vorschau_wird_nicht_ausgeliefert(self):
        self.sources("vorschau")
        (self.source / "mobile/Vorschau/static/demo311.js").write_bytes(b"window.clubSample={};")
        with self.assertRaises(ValueError):
            package.export("vorschau", self.target)
        self.assertFalse(self.target.exists())

    def test_ziel_erforderlich_kein_ueberschreiben_kein_verzeichnis_im_projekt(self):
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            package.main(["verwaltung"])
        self.sources("verwaltung")
        with self.assertRaises(ValueError):
            package.export("verwaltung", self.source / "Ausgabe")
        self.target.mkdir()
        with self.assertRaises(ValueError):
            package.export("verwaltung", self.target)
        note = self.target / "behalten"
        note.write_bytes(b"lokal")
        with self.assertRaises(ValueError):
            package.export("verwaltung", self.target)
        self.assertEqual(note.read_bytes(), b"lokal")

    def test_abweichende_modulzuordnung_schluessel_und_fehlende_quelle(self):
        self.sources("verwaltung")
        catalog = self.source / package.CATALOG
        original = catalog.read_bytes()
        report = json.loads(original)
        report["files"]["app/server.py"]["owner"] = "Studio und Labor"
        catalog.write_text(json.dumps(report), encoding="utf-8")
        with self.assertRaises(ValueError):
            package.export("verwaltung", self.target)
        report = json.loads(original)
        report["files"]["app/server.py"]["imports"].append("app.fehlendes_modul")
        catalog.write_text(json.dumps(report), encoding="utf-8")
        with self.assertRaises(ValueError):
            package.export("verwaltung", self.target)
        report = json.loads(original)
        self.assertIn("scripts.monatsabgleich315", report["files"]["app/finanz319.py"]["imports"])
        report["files"]["app/server.py"]["imports"].append("scripts.fehlendes_modul")
        catalog.write_text(json.dumps(report), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Hilfsmodul"):
            package.export("verwaltung", self.target)
        catalog.write_bytes(original)
        path = self.source / "web/main.js"
        for marker in (b"-----BEGIN " + b"PRIVATE KEY-----", b"SQLite format 3\0", b""):
            path.write_bytes(marker)
            with self.assertRaises(ValueError):
                package.export("verwaltung", self.target)
        path.unlink()
        with self.assertRaises(FileNotFoundError):
            package.export("verwaltung", self.target)
        self.assertFalse(self.target.exists())

    def test_neue_pruefliste_kann_abweichungen_nicht_bestaetigen(self):
        package.export("verwaltung", self.target)
        extra = self.target / "weiterer Ordner"
        extra.mkdir()
        with self.assertRaises(ValueError):
            package.export("verwaltung", self.target, check_only=True)
        extra.rmdir()
        path = self.target / "web/main.js"
        old = sha256(path.read_bytes()).hexdigest()
        path.write_bytes(b"abweichend")
        manifest = self.target / package.MANIFEST
        new = sha256(path.read_bytes()).hexdigest()
        manifest.write_bytes(manifest.read_bytes().replace(old.encode(), new.encode()))
        with self.assertRaises(ValueError):
            package.export("verwaltung", self.target, check_only=True)
        self.assertEqual(path.read_bytes(), b"abweichend")

    def test_verknuepfung_in_quelle_und_am_ziel(self):
        self.sources("verwaltung")
        try:
            self.target.symlink_to(self.copy, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Verknüpfungen hier nicht verfügbar.")
        with self.assertRaises(ValueError):
            package.export("verwaltung", self.target)
        self.assertFalse(self.copy.exists())
        self.target.unlink()
        (self.source / "web").rename(self.copy)
        (self.source / "web").symlink_to(self.copy, target_is_directory=True)
        with self.assertRaises(ValueError):
            package.export("verwaltung", self.target)
        self.assertFalse(self.target.exists())


if __name__ == "__main__":
    unittest.main()
