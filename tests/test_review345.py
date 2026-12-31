"""Prüft die Pflege des zentralen Backlogs, keine Fachfreigabe."""
from collections import Counter
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


class Review(unittest.TestCase):
    def setUp(self):
        self.body = read("docs/BACKLOG.md")
        self.review = read("docs/Gesamtreview345.md")
        self.cards = re.findall(r"^### ([A-Z]+-\d{2,})\n(.+?)(?=^##|\Z)", self.body, re.S | re.M)
        self.ids = {code for code, _ in self.cards}

    def test_karten_und_summen(self):
        self.assertTrue(self.cards)
        self.assertEqual(len(self.ids), len(self.cards))
        sums = Counter()
        for code, card in self.cards:
            with self.subTest(id=code):
                found = re.findall(r"^(P[123]) · (Befund|Abnahme|Entscheidung|Ausbau) · (Offen|Erledigt)$", card, re.M)
                self.assertEqual(len(found), 1)
                priority, _, state = found[0]
                self.assertIn("**Beleg und Folge** · ", card)
                self.assertRegex(card, r"\*\*(?:Änderung und )?Abnahme\*\* · .{30}")
                if state == "Erledigt":
                    self.assertIn("**Nachweis** · ", card)
                for role in (code.split("-")[0], "Gesamt"):
                    sums[role, priority if state == "Offen" else state] += 1
        for role in {key[0] for key in sums}:
            label = "**Gesamt**" if role == "Gesamt" else f"[{role}](#{role.lower()})"
            values = [str(sums[role, key]) for key in ("P1", "P2", "P3", "Erledigt")]
            self.assertIn(label + " | " + " | ".join(values) + " |", self.body)
        self.assertIn(f"{len(self.cards) - sums['Gesamt', 'Erledigt']} offene und "
                      f"{sums['Gesamt', 'Erledigt']} erledigte Punkte", self.body)

    def test_belege_und_verweise(self):
        for path in ("README.md", "STATUS.md", "ROADMAP.md", "docs/ENTWICKLUNGSZIEL.md",
                     "docs/Konzeptreview319.md", "docs/Einstieg323.md", "scripts/handbook.py"):
            for name in ("Gesamtreview345.md", "BACKLOG.md"):
                self.assertIn(name, read(path))
        targets = {key.lower() for key in self.ids} | {key.split("-")[0].lower() for key in self.ids}
        for source in (self.body, self.review):
            for anchor in re.findall(r"\]\((?:BACKLOG\.md)?#([^)]+)\)", source):
                self.assertIn(anchor, targets)
            for ref in re.findall(r"\b[A-Z]{2,5}-\d{2}\b", source):
                self.assertIn(ref, self.ids)
        # Belegpfade des Standes müssen auch aus der portablen Kopie lesbar sein.
        for code, card in self.cards:
            for fragment in card.split(chr(96))[1::2]:
                path = fragment.partition(":")[0]
                if re.fullmatch(r"[\w./-]+\.(?:py|js|md|html|txt|yml|java|swift)", path):
                    self.assertTrue((ROOT / path).is_file(), (code, path))
