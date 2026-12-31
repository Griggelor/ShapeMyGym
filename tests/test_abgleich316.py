"""Prüfung der lokalen Exportvorbereitung. Ausschließlich synthetische Journale."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts import abgleich316 as tool


def inputs(site="Nord"):
    return {key: (tool.EXAMPLES/name).read_text(encoding="utf-8-sig")
            for key, name in dict(profil="Profil.json",shapemygym=f"ShapeMyGym-{site}.txt",
                                  virtuagym=f"Muster-{site}.txt",zuordnung=f"Zuordnung-{site}.txt",
                                  salden=f"Salden-{site}.txt").items()}


class Preparation(unittest.TestCase):
    def setUp(self):
        self.data = inputs()

    def compare(self, **overrides):
        return tool.compare({**self.data, **overrides}, "Nord", "2026-10")

    def test_calendar_export_and_control_balances(self):
        for site in tool.SITES:
            report = tool.sample(site)
            self.assertTrue(report["stimmt_ueberein"])
            self.assertEqual(report["auswahl"]["shapemygym"], dict(gesamt=67,davor=1,danach=1,monatszeilen=65))
            self.assertEqual(report["shapemygym"]["saldo_cent"],4250)
            self.assertEqual(report["shapemygym"]["gebuehr_cent"],19)
            self.assertEqual(set(report["shapemygym"]["je_vorgang"]),set(tool.SIGN))
            self.assertEqual(report["salden"]["shapemygym"]["berechnet_cent"],5240)
            self.assertEqual(report["salden"]["virtuagym"]["anfang_cent"],990)

    def test_independent_offsets_and_original_line_numbers(self):
        report = tool.sample("Sued", True)
        self.assertFalse(report["stimmt_ueberein"])
        self.assertEqual(report["abweichungen"],2)
        self.assertEqual(report["differenz"]["saldo_cent"],0)
        self.assertEqual(report["details"][0],dict(grund="unterschiedlich",zeile_virtuagym=9,
                                                     zeile_shapemygym=10,felder=["betrag_cent"]))

    def test_utc_conversion_including_both_berlin_clocks_and_leap_day(self):
        for stamp, wanted in (("2026-09-30T22:15:00Z","2026-10-01"),("2026-10-31T23:01:00Z","2026-11-01"),
                              ("2026-10-25T00:30:00Z","2026-10-25"),("2026-10-25T01:30:00Z","2026-10-25"),
                              ("2024-02-28T23:01:00Z","2024-02-29")):
            self.assertEqual(tool.day(stamp,"UTC","Datum"),wanted)
        for stamp in ("2026-02-29T20:00:00Z","2026-10-31T23:01:00","2026-10-01","2026-10-32T01:30:00Z"):
            with self.assertRaises(tool.Invalid):
                tool.day(stamp,"UTC","Datum")

    def test_profile_supports_alternate_column_order_cent_and_encoding(self):
        p = json.loads(self.data["profil"])
        p.update(trennzeichen="|",kodierung="cp1252",einheit="cent",vorzeichen="soll_minus_haben",datum="JJJJ-MM-TT")
        p["spalten"]["betrag_cent"] = "Prüfbetrag"
        lines = ["Prüfbetrag|Art|Filiale|Posten|Rechnung|ISO|Kosten|Tag"]
        for row in self.data["virtuagym"].splitlines()[1:]:
            site,date,key,bill,kind,cents,fee,_ = row.split(";")
            lines.append("|".join((str(-int(cents.replace(",",""))),kind,site,key,bill,"EUR",
                                  str(int(fee.replace(",",""))),"-".join(reversed(date.split("."))))))
        with tempfile.TemporaryDirectory() as temp:
            paths = {}
            self.data.update(profil=json.dumps(p),virtuagym="\n".join(lines))
            for key, content in self.data.items():
                paths[key] = Path(temp)/key
                paths[key].write_text(content, encoding="cp1252" if key=="virtuagym" else "utf-8")
            self.assertTrue(tool.compare(tool.load(paths),"Nord","2026-10")["stimmt_ueberein"])

    def test_footers_must_cover_all_rows_even_outside_month(self):
        gym = self.data["shapemygym"]
        for text in ("\n".join(gym.splitlines()[:-1]), gym+gym.splitlines()[-1], gym.replace(";4250;", ";4251;"),
                     gym.replace(";;;4250;19;", ";;;4250;20;"), gym.replace(";;990;",";;991;",1)):
            with self.assertRaisesRegex(tool.Invalid,"Kontrollsumme"):
                self.compare(shapemygym=text)

    def test_bad_profile_duplicate_columns_unknown_kind_and_formula(self):
        for source,before,after in [
                ("profil",'"version": 1','"version": 1, "version": 1'),
                ("profil",'"Kosten"','"Wert"'),("profil",'"N": "Nord"','"N": "Test"'),
                ("virtuagym","Filiale","Art"),("virtuagym","NK1;","=FREMD;"),
                ("virtuagym","NK1;","NK2;"),("virtuagym","Anforderung","UNBEKANNT"),
                ("virtuagym","-9,90","-9,9"),("virtuagym","-9,90","-1.000,00"),
                ("virtuagym","-9,90","9,90"),("virtuagym","0,00;EUR","0,01;EUR"),
                ("virtuagym","EUR","USD"), ("shapemygym","Erstbeitrag","PRIVAT"),
                ("shapemygym",";2026-09-30;",";=FORMEL;")]:
            with self.subTest(field=before), self.assertRaises(tool.Invalid):
                self.compare(**{source:self.data[source].replace(before,after,1)})

    def test_foreign_site_and_duplicate_or_outdated_mapping(self):
        for key,value in inputs("Sued").items():
            if key!="profil":
                with self.assertRaises(tool.Invalid):
                    self.compare(**{key:value})
        for row in ("buchung;2;NK200","beleg;999;NR1","buchung;300;NK300","beleg;3;NK2"):
            with self.assertRaises(tool.Invalid):
                self.compare(zuordnung=self.data["zuordnung"]+"Nord;2026-10;"+row)

    def test_missing_link_does_not_guess_even_if_same_amount(self):
        data = self.data["zuordnung"].splitlines()
        del data[1:3]
        result = self.compare(zuordnung="\n".join(data))
        self.assertEqual(result["ohne_zuordnung"]["shapemygym"],dict(buchungen=1,belege=1,zeilen=[3,4]))
        self.assertEqual(result["gruende"],dict(fehlt_virtuagym=1,fehlt_shapemygym=1,unterschiedlich=1))
        self.assertEqual(result["differenz"]["saldo_cent"],0)

    def test_crossed_invoices_and_missing_rows(self):
        report = self.compare(virtuagym=self.data["virtuagym"].replace(";NR1;",";NR2;",1))
        self.assertEqual(report["details"][0]["felder"],["beleg"])
        report = self.compare(virtuagym="\n".join(self.data["virtuagym"].splitlines()[:-1]))
        self.assertEqual(report["gruende"]["fehlt_virtuagym"],1)
        self.assertFalse(report["stimmt_ueberein"])
        self.assertEqual(len(report["pruefhinweise"]),2)

    def test_opening_closing_count_and_fee_checked_independently(self):
        for token in (";991;5241;65;19",";990;5241;65;19",";990;5240;66;19",";990;5240;65;20"):
            report = self.compare(salden=self.data["salden"].replace(";990;5240;65;19",token,1))
            self.assertEqual(report["abweichungen"],0)
            self.assertFalse(report["stimmt_ueberein"])
            self.assertTrue(report["pruefhinweise"])
        self.data.pop("salden")
        self.assertIsNone(self.compare()["salden"])

    def test_cli_examples_exit_codes_and_dialog(self):
        cmd = [sys.executable,"-B","-X","utf8",str(tool.ROOT/"scripts"/"abgleich316.py")]
        for extra, expected in (([],0),(["--abweichung"],1)):
            run = subprocess.run(cmd+["--beispiel","--json"]+extra,capture_output=True,timeout=30)
            self.assertEqual(run.returncode,expected,run.stderr)
            report = json.loads(run.stdout)
            self.assertEqual(len(report["berichte"]),2)
            self.assertEqual(report["stimmt_ueberein"],expected==0)
            self.assertNotIn(b"NR1",run.stdout)
        run = subprocess.run(cmd+["--dialog"],input=b"1\n",capture_output=True,timeout=30)
        self.assertEqual(run.returncode,0,run.stderr)
        self.assertIn(b"52,40 EUR",run.stdout)

    def test_cli_paths_immutable_and_values_redacted_on_failure(self):
        with tempfile.TemporaryDirectory(prefix="Ablage mit Leerzeichen ") as temp:
            folder = Path(temp)
            cmd = [sys.executable,"-B","-X","utf8",str(tool.ROOT/"scripts"/"abgleich316.py"),
                   "--json","--standort","Nord","--monat","2026-10"]
            for name,content in self.data.items():
                path = folder / ("Privat-"+name)
                path.write_text(content,encoding="utf-8-sig")
                cmd += ["--"+name,str(path)]
            before = {p:p.read_bytes() for p in folder.iterdir()}
            run = subprocess.run(cmd,cwd=folder,capture_output=True,timeout=30)
            self.assertEqual(run.returncode,0,run.stderr)
            self.assertEqual(before,{p:p.read_bytes() for p in folder.iterdir()})
            (folder/"Privat-virtuagym").write_text(self.data["virtuagym"].replace("Eingang","Privat"),encoding="utf-8")
            run = subprocess.run(cmd,cwd=folder,capture_output=True,timeout=30)
            self.assertEqual(run.returncode,2)
            self.assertFalse(run.stdout)
            self.assertNotIn(b"Privat",run.stderr)
            self.assertIn("Zeile 3",json.loads(run.stderr)["fehler"])


if __name__=="__main__":
    unittest.main()
