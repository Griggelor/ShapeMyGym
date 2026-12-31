"""Clientgrenzen der separaten Abnahmeprobe. Der Verbundlauf ist ein eigener Befehl."""
from io import BytesIO
import json
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import unittest

from scripts import generationstest as test


class GenerationClient(unittest.TestCase):
    def test_exact_manager_socket_and_no_redirects(self):
        ticket = b"f" * 36
        lines = [
            b"http://localhost:1234/#" + ticket,
            b"http://127.0.0.1:99999/#" + ticket,
            b"http://127.0.0.1:1234/spiel#" + ticket,
            b"http://127.0.0.1:1234/#" + ticket + b"?other",
            b"  http://127.0.0.1:2468/#" + ticket + b"  ",
        ]
        ready = queue.Queue()
        test.listen(BytesIO(b"\r\n".join(lines)), "manager", ready)
        self.assertEqual(ready.get_nowait().port, 2468)
        self.assertIsNone(ready.get_nowait())

    def test_only_closed_data_files_duplicated(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            slot = root / test.SLOT
            slot.mkdir(parents=True)
            for name in (*test.FILES, "Manager.fitlink", "Test.log"):
                (slot / name).write_bytes(b"fixture")
            test.clone(root, root / "copy")
            self.assertEqual(sorted(f.name for f in (root / "copy" / test.SLOT).iterdir()), sorted(test.FILES))
            (slot / "spiel-1.sqlite3-wal").touch()
            with self.assertRaises(test.Failure):
                test.clone(root, root / "copy2")

    def test_failed_cli_never_prints_package_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            child = subprocess.run(
                [sys.executable, "-B", str(test.ROOT / "scripts/generationstest.py"), "--json",
                 "--manager", str(Path(tmp) / "SENSITIV")], cwd=test.ROOT, timeout=20,
                capture_output=True, check=False)
            self.assertEqual(child.returncode, 1)
            self.assertNotIn(b"SENSITIV", child.stdout + child.stderr)
            self.assertFalse(json.loads(child.stdout)["passed"])
