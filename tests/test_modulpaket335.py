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


# CLI und lokalen HTTP-Dienst im entpackten Backend testen. Nur die Warteschleife
# erhält einen Testclient, damit das Ende auch ohne Signale reproduzierbar ist.
FRONTEND = """
from contextlib import closing
from http.client import HTTPConnection
from threading import Thread
import json

def exercise(server):
    folder = Path(sys.argv[sys.argv.index('--frontend')+1])
    headers = {'Origin':'http://'+server.addr,'Content-Type':'application/json','X-Start':server.secret}
    def call(path, **data):
        with closing(HTTPConnection('127.0.0.1', server.server_port, timeout=15)) as conn:
            conn.request('POST' if data else 'GET',path,json.dumps(data) if data else None,headers)
            reply = conn.getresponse()
            assert reply.status == 200
            return json.loads(reply.read()) if data else reply.read()
    worker = Thread(target=server.serve_forever,args=(.05,),daemon=True)
    worker.start()
    try:
        for route,name in (('/','index.html'),('/mitglied','member.html'),('/static/shell.js','shell.js')):
            assert call(route) == (folder / 'web' / name).read_bytes()
        for path in (folder / 'web').iterdir():
            assert call('/static/' + path.name) == path.read_bytes()
        api = '/api/v1'
        headers['X-Session'] = call(api,op='login',login='admin')['session']
        for site in ('Nord','Sued'):
            assert call(api,op='state',_site=site)['ctx']['site']==site
            current = call(api,op='studio.profileRead',_site=site)
            label = 'Test '+site
            if current['revision']==0:
                current = call(api,op='studio.profileSet',_site=site,revision=0,confirmed=True,
                               request_id='frontend-test-'+site,profile=dict(current['profile'],label=label))
            assert current['revision']==1 and current['profile']['label']==label
    finally:
        server.shutdown()
        worker.join()
studio.serve_local=exercise
studio.main()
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
        if module in ("verwaltung","backend"):
            names.update(package.PYTHON | package.RESOURCES)
        if module in ("verwaltung","frontend"):
            names.update("web/" + item for item in package.web.MANAGER | package.web.MEMBER)
        if module == "vorschau":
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

    def isolated(self, code, *args, success=True):
        env = {k:v for k,v in os.environ.items()
               if not k.startswith(("SHAPEMYGYM_","PYTHONPATH","PYTHONHOME","PYTHONOPTIMIZE"))}
        result = subprocess.run([sys.executable, "-B", "-I", "-S", "-X", "utf8", "-c",
                                 ISOLATE + code, *args], cwd=self.copy, env=env, timeout=90,
                                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        self.assertEqual(result.returncode == 0, success, result.stderr.decode("utf-8"))
        return result.stderr.decode("utf-8")

    def test_backend_ohne_web_und_neustart(self):
        self.sources("backend")
        paths = self.fresh("backend")
        self.assertFalse(any(path.startswith("web/") for path in paths))
        info = json.loads((self.copy / package.web.PACKAGE).read_bytes())
        self.assertEqual(info, package.web.backend_descriptor())
        self.assertIn("/api/v1", info["managerApi"])
        self.assertFalse((self.source / "web").exists())
        self.isolated("import runpy; runpy.run_path('scripts/check_portable.py',run_name='__main__')",
                      "--vollstaendig")
        for mode in ("first","again"):
            self.isolated(ci_archiv.BOOKING,mode)

    def test_frontend_wechsel_und_rueckweg_mit_demselben_backend(self):
        original = package.ROOT
        package.export("backend", self.copy)
        self.sources("frontend")
        self.assertFalse((self.source / "app").exists())
        before, after = self.root / "Frontend A", self.root / "Frontend B"
        package.export("frontend", before)
        package.export("frontend", before, check_only=True)
        self.assertFalse(any(p.suffix == ".py" for p in before.rglob("*")))
        shell = self.source / "web/shell.js"
        shell.write_bytes(shell.read_bytes() + b"\n// Testausgabe B\n")
        with substitute(package, "FRONTEND_VERSION", "1.1.0"):
            package.export("frontend", after)
            package.export("frontend", after, check_only=True)
        self.assertNotEqual(json.loads((after / "MODUL.json").read_bytes())["version"],
                            json.loads((before / "MODUL.json").read_bytes())["version"])
        db = self.root / "Bestand" / "test.sqlite3"
        for folder in (before,after,before):
            self.isolated(FRONTEND, "--frontend", str(folder), "--db", str(db), "--no-browser")
            self.assertTrue(db.is_file())
        # Der Austausch hat weder Code noch Webdateien im Dienstordner abgelegt.
        if os.getenv("SMG_MODUL_BROWSER") == "1":
            chrome = shutil.which("google-chrome") or shutil.which("chromium")
            self.assertIsNotNone(chrome,"Chrome für die getrennte Frontendprobe erforderlich")
            self.isolated("""
from functools import partial
sys.path.insert(0,sys.argv[1])
import headless
headless.run.build = partial(studio.build, frontend=Path(sys.argv[2]))
sys.exit(headless.check("leitung",sys.argv[3]))
""", str(original / "tests/browser"), str(after), chrome)
        with substitute(package,"ROOT",original):
            package.export("backend", self.copy, check_only=True)

    def test_frontend_inkompatibel_vor_bestandsanlage(self):
        package.export("backend", self.copy)
        package.export("frontend", self.target)
        db = self.root / "Ausgeschlossen" / "test.sqlite3"
        meta = self.target / package.web.PACKAGE
        old = meta.read_bytes()
        meta.write_bytes(json.dumps(dict(json.loads(old),managerApi="/api/v2")).encode())
        manifest = self.target / package.MANIFEST
        manifest.write_bytes(manifest.read_bytes().replace(sha256(old).hexdigest().encode(),
                             sha256(meta.read_bytes()).hexdigest().encode()))
        error = self.isolated("studio.main()", "--frontend", str(self.target), "--db", str(db),
                              "--no-browser",success=False)
        self.assertIn("nicht kompatibel", error)
        self.assertIn("/api/v1", error)
        self.assertFalse(db.exists())

    def test_frontend_inhalt_und_vertrag(self):
        self.sources("frontend")
        self.fresh("frontend")
        for name in ("web/main.js","web/member.js","START.md"):
            path = self.copy / name
            original = path.read_bytes()
            path.write_bytes(original + b"\n")
            with self.assertRaisesRegex(ValueError, "Prüfsummen"):
                package.web.manager_assets(self.source,self.copy)
            path.write_bytes(original)
        (self.copy / "web/extra.js").write_bytes(b"// Test")
        with self.assertRaises(ValueError):
            package.web.manager_assets(self.source,self.copy)
        shell = self.source / "web/shell.js"
        shell.write_bytes(shell.read_bytes().replace(b"/api/v1", b"/api/v2"))
        with self.assertRaisesRegex(ValueError,"nicht kompatibel"):
            package.export("frontend",self.target)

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
