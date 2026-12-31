"""Entpackte Spielwelt mit zwei Standorten und unabhängigen Übungsordnern."""
from contextlib import contextmanager
import os
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading
import unittest
import zipfile

from app import lab_store
from scripts import generationstest, modularchiv339 as archive, modulpaket335 as package
from scripts import simulation341 as simulation
from tests.ersatz import substitute


class Simulation(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.target = self.base / "Simulator Süd"
        self.data = self.base / "Meine Spielstände"
        self.unused = self.base / "Fremder Bestand.sqlite3"
        self.unused.write_bytes(b"synthetisch")
        self.env = {k: v for k, v in os.environ.items()
                    if not k.startswith(("SHAPEMYGYM_", "PYTHONPATH", "PYTHONHOME", "PYTHONOPTIMIZE"))}
        self.env.update(SHAPEMYGYM_DB=str(self.unused), PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1")
        self.command = [sys.executable, "-B", "-X", "utf8", "scripts/simulation341.py"]

    @contextmanager
    def child(self, folder, slot="1"):
        command = self.command + ["--daten", str(folder), "--slot", slot, "--no-browser", "--stop-on-eof"]
        with subprocess.Popen(command, cwd=self.target, env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL) as proc:
            ready = queue.Queue()
            reader = threading.Thread(target=generationstest.listen, args=(proc.stdout, "server", ready),
                                      daemon=True)
            reader.start()
            try:
                api = ready.get(timeout=45)
                self.assertIsNotNone(api, "Kein Simulatorstart aus frischer Kopie.")
                api.login()
                yield api
            finally:
                proc.stdin.close()
                try:
                    proc.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)
                    self.fail("Kein reguläres Ende der Simulation.")
                reader.join(timeout=3)
            self.assertEqual(proc.returncode, 0)

    def test_quellpaket_neustart_und_isolation(self):
        package.export("simulator", self.target)
        subprocess.run(self.command + ["--pruefen", "--vollstaendig"], cwd=self.target, env=self.env,
                       check=True, timeout=120, stdout=subprocess.DEVNULL)
        self.assertFalse(self.data.exists())
        self.assertFalse((self.target / "Spielstaende").exists())
        with self.child(self.data) as lab:
            self.assertEqual(lab.call("info")["slot"], "1")
            for site in ("Nord", "Sued"):
                ledger = lab.call("finanz.summary", _site=site, site=site, month="2026-03")
                self.assertEqual((ledger["site"], ledger["month"]), (site, "2026-03"))
                self.assertTrue(ledger["digest"])
            initial = lab.call("sim.twin", _site="Nord", cmd="view")
            self.assertFalse(initial["events"])
            doc = lab.call("sim.twin", _site="Nord", cmd="example")
            saved = lab.call("sim.twin", _site="Nord", cmd="import", document=doc,
                             revision=initial["revision"])
            self.assertEqual(saved["inserted"], 40)
            self.assertFalse(lab.call("sim.twin", _site="Sued", cmd="view")["events"])
        for path in lab_store.components(lab_store.slot_path(1, self.data)):
            self.assertTrue(path.is_file())
        for folder, slot in ((self.base / "Anderes Labor", "1"), (self.data, "2"), (self.data, "1")):
            with self.child(folder, slot) as lab:
                self.assertEqual(lab.call("info")["slot"], slot)
                view = lab.call("sim.twin", _site="Nord", cmd="view")
                self.assertEqual(len(view["events"]), 40 if folder == self.data and slot == "1" else 0)
                self.assertFalse(lab.call("sim.twin", _site="Sued", cmd="view")["events"])
        package.export("simulator", self.target, check_only=True)
        self.assertEqual(self.unused.read_bytes(), b"synthetisch")

    def test_fremde_und_verknuepfte_ordner_ablehnen(self):
        self.data.mkdir()
        (self.data / "Bestand").write_bytes(b"unveraendert")
        with self.assertRaises((OSError, generationstest.Failure)):
            simulation.slot(self.data, 1)
        self.assertEqual([p.name for p in self.data.iterdir()], ["Bestand"])
        other = self.base / "Übung"
        simulation.slot(other, 1)
        (other / "Simulation.txt").write_bytes(b"fremd")
        with self.assertRaises(generationstest.Failure):
            simulation.slot(other, 1)
        try:
            self.target.symlink_to(other, target_is_directory=True)
        except (OSError, NotImplementedError):
            return
        (other / "Simulation.txt").write_bytes(simulation.MARKER)
        with self.assertRaises(generationstest.Failure):
            simulation.slot(self.target, 1)
        (other / "daten").symlink_to(self.data, target_is_directory=True)
        with self.assertRaises(generationstest.Failure):
            simulation.slot(other, 1)
        self.assertEqual([p.name for p in self.data.iterdir()], ["Bestand"])

    def test_veraenderte_beispiele_und_falsche_modulgrenzen(self):
        original = package.read
        for path in package.EXAMPLES:
            def changed(name):
                return b"{}" if name == path else original(name)
            with self.subTest(path=path), substitute(package, "read", changed):
                with self.assertRaises(ValueError):
                    package.export("simulator", self.target)
                self.assertFalse(self.target.exists())
        import json
        report = json.loads(original(package.CATALOG))
        report["files"]["app/twin.py"]["owner"] = "Backend"
        with self.assertRaises(ValueError):
            package.check_catalog(report, simulator=True)

    def test_frisches_archiv_mit_lizenztexten_ohne_bestand(self):
        dest = self.base / "Simulation.zip"
        standin = {"runtime/licence.txt": b"vorlage", "runtime-linux/licence.txt": b"vorlage"}
        with substitute(archive, "runtime", lambda: standin):
            result = archive.build("simulator", dest, set())
            self.assertEqual(result, archive.build("simulator", dest, set(), check_only=True))
        with zipfile.ZipFile(dest) as opened:
            self.assertTrue(all(name.startswith("ShapeMyGym-Simulator/") for name in opened.namelist()))
            opened.extractall(self.base)
        self.target = self.base / "ShapeMyGym-Simulator"
        files = {f.relative_to(self.target).as_posix() for f in self.target.rglob("*") if f.is_file()}
        self.assertTrue({"scripts/twin_compare.py", "scripts/generationstest.py", "scripts/simulation341.py",
                         "app/manager_node.py", "app/providers_local.py", "app/twin.py", "web/sim/twin.html",
                         "web/sim/OFL-dm-sans.txt", "web/sim/OFL-dm-mono.txt", "web/sim/OFL-space-grotesk.txt",
                         "app/vendor/LICENSE.reportlab.txt", "LICENSE.md", "DRITTKOMPONENTEN.md"} <= files)
        self.assertFalse(any(name.startswith(("daten/", "Spielstaende/", "Profile/"))
                             or name.endswith((".key", ".sqlite3", ".pem", ".fitlink", ".mirror.json"))
                             for name in files))
        for start in ("Start_Linux.sh", "Start_Windows.cmd"):
            self.assertIn(b"scripts/simulation341.py --daten Spielstaende", (self.target / start).read_bytes())
        subprocess.run(self.command + ["--pruefen", "--vollstaendig"], cwd=self.target, env=self.env,
                       check=True, timeout=120, stdout=subprocess.DEVNULL)


if __name__ == "__main__":
    unittest.main()
