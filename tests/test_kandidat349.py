"""Nur neutrale Prozesskennzahlen werden in den Paketbericht übernommen."""
import unittest
from scripts import kandidat349 as teststand


class Report(unittest.TestCase):
    def test_decisions_and_evidence(self):
        card = "### A-01\n\nP1 · Abnahme · Offen\n"
        self.assertEqual(teststand.pending(card),["A-01"])
        done = card.replace("Offen","Erledigt")
        for text in ("",card+card,done,card.replace("Offen","Unklar")):
            with self.assertRaises(ValueError):
                teststand.pending(text)
        self.assertEqual(teststand.pending(done+"**Nachweis** · Test\n"),[])

    def test_skipped_and_incomplete_groups(self):
        line = "Gruppe 1/4 · 10 von 40 Tests\n\nRan 10 tests in 4.011s\n\nOK (skipped=2)\n"
        row = teststand.group_result(line,1)
        self.assertEqual(teststand.totals([row]*4),dict(gesamt=40,bestanden=32,ausgelassen=8))
        for bad in (line.replace("OK","FAILED"),line.replace("Ran 10","Ran 8"),line+"weiter"):
            with self.assertRaises(ValueError):
                teststand.group_result(bad,1)
        for incomplete in ([row]*3,[row]*3+[(10,41,0)]):
            with self.assertRaises(ValueError):
                teststand.totals(incomplete)
