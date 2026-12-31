"""Portable Prüfungen für Kapitel, Querverweise und mitgelieferte Beispiele."""
from html import unescape
from pathlib import Path
import re
import unittest
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"


class HandbookTests(unittest.TestCase):
    def assert_local(self, source, link):
        url = urlsplit(unescape(link))
        if url.scheme in {"http", "https", "mailto"} or not url.path:
            return
        self.assertFalse(url.scheme or url.netloc, link)
        target = (source.parent / unquote(url.path)).resolve()
        self.assertTrue(target.is_relative_to(ROOT), link)
        self.assertTrue(target.exists(), f"{source.name} → {link}")

    def test_module_links(self):
        for file in sorted(DOCS.glob("*.md")):
            for link in re.findall(r'\[[^\]\n]+\]\(([^\s)]+)\)', file.read_text(encoding="utf-8")):
                with self.subTest(chapter=file.name, link=link):
                    self.assert_local(file, link)

    def test_monthly_example(self):
        chapter = (DOCS / "abgleich316.md").read_text(encoding="utf-8")
        sample = (ROOT / "Beispiele/Abgleich316/Zuordnung-Nord.txt").read_text(encoding="utf-8-sig")
        self.assertIn("\n".join(sample.splitlines()[:4]), chapter)
        for site, key in (("Nord", "N"), ("Sued", "S")):
            file = ROOT / "Beispiele" / "Abgleich316" / f"Muster-{site}.txt"
            rows = file.read_text(encoding="utf-8-sig").splitlines()[1:]
            self.assertTrue(rows)
            self.assertEqual({row.split(";")[0] for row in rows}, {key})

    def test_manual_entry_points(self):
        entry = (DOCS / "Einstieg323.md").read_text(encoding="utf-8")
        for path in ("Start_Windows.cmd", "Start_Linux.sh", "Start_Leer.cmd", "01_Simulator.cmd",
                     "Simulator.sh", "mobile/Vorschau/index.html", "49_Einrichtung.cmd"):
            self.assertIn(path, entry)
            self.assertTrue((ROOT / path).is_file(), path)
        self.assertIn("Studio Nord", entry)
        self.assertIn("Studio Süd", entry)
        self.assertIn("Standorte323.md", entry)
        self.assertIn("Mobil323.md", entry)

    def test_handbook_links_when_built(self):
        file = ROOT / "Handbuch.html"
        if not file.exists():
            if (ROOT / "SHA256SUMS.txt").exists():
                self.fail("Im portablen Paket fehlt das Handbuch.")
            self.assertTrue((ROOT / "scripts/handbook.py").is_file())
            return
        html = file.read_text(encoding="utf-8")
        ids = re.findall(r' id="([^"]+)"', html)
        self.assertEqual(len(ids), len(set(ids)), "Eine Sprungmarke ist mehrfach vergeben.")
        targets = set(ids)
        self.assertIn('id="toc-search"', html)
        self.assertIn('id="kapitel-1"', html)
        for link in re.findall(r' (?:href|src)="([^"]+)"', html):
            if link.startswith("#"):
                self.assertIn(unquote(link[1:]), targets)
            else:
                self.assert_local(file, link)
        for link in re.findall(r' src="([^"]+)"', html):
            self.assertFalse(urlsplit(link).scheme, link)
