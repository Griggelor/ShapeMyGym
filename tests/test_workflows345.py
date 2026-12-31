"""Vergleiche die beiden einfachen Positivlisten für die erweiterten Jobs."""
from fnmatch import fnmatchcase
from pathlib import Path
import re
import unittest


class WorkflowTests(unittest.TestCase):
    def test_gemeinsame_dateien(self):
        tree = Path(__file__).resolve().parents[1]
        workflow = (tree / ".github/workflows/extended.yml").read_text(encoding="utf-8")
        lists = re.findall(r"^    paths:\n((?:      - '[^'\n]+'\n)+)", workflow, re.M)
        self.assertEqual(len(lists), 2)
        self.assertEqual(lists[0], lists[1])
        for event, body in zip(("push", "pull_request"), lists):
            block = workflow.split("  " + event + ":\n", 1)[1]
            self.assertIn("    paths:\n" + body, re.split(r"^  [a-z_]+:", block, maxsplit=1, flags=re.M)[0])
            patterns = re.findall(r"'([^']+)'", body)
            for path in ("app/common.py", "app/server_backup.py", "scripts/pgabsicht342.py",
                         "app/finanz319.py", "scripts/monatsabgleich315.py", "studio.py",
                         "web/main.js", "tests/browser/run.py", "docs/Mitglieder-App.openapi.json"):
                with self.subTest(event=event, path=path):
                    self.assertTrue((tree / path).is_file())
                    self.assertTrue(any(fnmatchcase(path, p) for p in patterns
                                        if "/" not in path or "/" in p))
        self.assertIn("  schedule:", workflow)
        self.assertIn("  postgres:", workflow)
