"""Nur synthetische Centbeträge in zwei lokalen Monatsjournalen."""
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts.monatsabgleich315 import EXAMPLE, Invalid, compare

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "monatsabgleich315.py"


def reconcile(right, left=EXAMPLE, site="Nord", month="2026-12"):
    return compare(StringIO(left), StringIO(right), site, month)


def cli(cwd, *params):
    return subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPT), *params],
                          cwd=cwd, capture_output=True, timeout=20)


class MonthlyJournal(unittest.TestCase):
    def test_equal_totals_reordered_and_partial_payment(self):
        head, *rows = EXAMPLE.splitlines()
        result = reconcile("\n".join([head, *reversed(rows)]))
        self.assertEqual(result["abweichungen"], 0)
        self.assertEqual(result["virtuagym"]["saldo_cent"], 300)
        self.assertEqual(result["shapemygym"]["gebuehr_cent"], 19)
        self.assertEqual(result["shapemygym"]["je_vorgang"]["zahlung"], {"anzahl":2,"betrag_cent":-4490})

    def test_cancelling_errors_are_still_visible(self):
        changed = EXAMPLE.replace("-2000", "-2001").replace("-2490", "-2489").replace(";19;", ";20;")
        result = reconcile(changed)
        self.assertEqual(result["differenz"], {"anzahl":0,"saldo_cent":0,"gebuehr_cent":1})
        self.assertEqual(result["abweichungen"], 2)
        self.assertEqual(result["details"][0]["felder"], ["betrag_cent", "gebuehr_cent"])

    def test_missing_and_additional_entries_and_data_minimisation(self):
        changed = EXAMPLE.replace("A001", "SECRET_KEY").replace("B001", "SECRET_BILL")
        result = reconcile(changed.replace("2026-12-08", "2026-12-09").replace("rueckbuchung", "erstattung"))
        self.assertEqual(result["gruende"], {"fehlt_shapemygym":1,"fehlt_virtuagym":1,"unterschiedlich":3})
        self.assertEqual(result["details"][3]["felder"], ["buchungstag", "beleg", "vorgang"])
        for sensitive in ("A001", "SECRET", "B001", "2026-12-09"):
            self.assertNotIn(sensitive, json.dumps(result))

    def test_real_calendar_and_separate_sites(self):
        other = EXAMPLE.replace("Nord", "Sued").replace("2026-12", "2024-02").replace("02-08", "02-29")
        self.assertEqual(reconcile(other, other, "Sued", "2024-02")["abweichungen"], 0)
        for text in (other, EXAMPLE.replace("2026-12-08", "2027-01-01"),
                     EXAMPLE.replace("2026-12-08", "2026-12-32"),
                     EXAMPLE.replace("Nord", "Sued", 1)):
            with self.assertRaises(Invalid):
                reconcile(text)
        for site, month in (("Nord", "2026-13"), ("Nord", "2026-1"), ("Fremd", "2026-12")):
            with self.assertRaises(Invalid):
                reconcile(EXAMPLE, site=site, month=month)

    def test_bad_rows_duplicate_ids_csv_and_currency(self):
        replacements = (("A001", "A002"), ("A001", "=FORMEL"), ("B001", ""), ("EUR", "USD"),
                        ("zahlung", "unbekannt"), ("A002", '"A002'), ("standort", "name;standort"),
                        (";EUR", ";EUR;mehr"), (";EUR", ""))
        for text in ["", EXAMPLE.splitlines()[0], *(EXAMPLE.replace(x, y, 1) for x, y in replacements)]:
            with self.assertRaises(Invalid):
                reconcile(text)

    def test_bad_cents_sign_or_fee(self):
        for value in ("0", "44.90", "44,90", "001", "1e2", "１２", " 4490", "-4490", "9999999999999"):
            with self.subTest(value=value), self.assertRaises(Invalid):
                reconcile(EXAMPLE.replace("4490", value))
        for value in ("-1", "2001", "19.0"):
            with self.assertRaises(Invalid):
                reconcile(EXAMPLE.replace(";19;", ";" + value + ";"))
        with self.assertRaises(Invalid):
            reconcile(EXAMPLE.replace("300;0;", "300;1;"))

    def test_maximum_details_does_not_hide_count(self):
        rows = [EXAMPLE.splitlines()[0]]
        for number in range(60):
            rows.append(f"Nord;2026-12-12;K{number};X1;gutschrift;-100;0;EUR")
        sample = "\n".join(rows)
        report = reconcile(sample.replace("-100;", "-101;"), sample)
        self.assertEqual((len(report["details"]),report["abweichungen"]), (50,60))
        self.assertEqual(report["differenz"]["saldo_cent"], -60)

    def test_cli_status_read_only_files_and_no_leakage(self):
        with tempfile.TemporaryDirectory() as folder:
            area = Path(folder)
            a, b = area/"Privat 1.csv", area/"Privat 2.csv"
            command = ["--standort", "Nord", "--monat", "2026-12", "--virtuagym", str(a), "--shapemygym", str(b)]
            a.write_text(EXAMPLE, encoding="utf-8-sig")
            b.write_text(EXAMPLE, encoding="utf-8")
            before = {p:p.read_bytes() for p in area.iterdir()}
            run = cli(area, *command)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertFalse(json.loads(run.stdout)["beispiel"])
            self.assertEqual(before, {p:p.read_bytes() for p in area.iterdir()})
            run = cli(area, "--beispiel")
            self.assertEqual(run.returncode, 1)
            self.assertEqual(json.loads(run.stdout)["differenz"]["saldo_cent"], 1)
            self.assertEqual(json.loads(run.stdout)["details"][0]["zeile_shapemygym"], 5)
            b.write_bytes(b"Privat\xff")
            for params in (command, [*command[:-1], str(a)], [*command, "--beispiel"], ["--Privat"]):
                failed = cli(area, *params)
                self.assertEqual(failed.returncode, 2)
                self.assertFalse(failed.stdout)
                self.assertNotIn(b"Privat", failed.stderr)
                self.assertNotIn(b"Traceback", failed.stderr)


if __name__ == "__main__":
    unittest.main()
