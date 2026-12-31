"""Vom Testbestand getrenntes Journal und negative Gegenproben."""
import base64
from contextlib import closing
import hashlib
from pathlib import Path
import sqlite3
import tempfile
import unittest
import zlib

from scripts import rechnerwechsel329 as probe


class Wechsel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packet = probe.produce()

    def test_frisches_ziel_und_wiederholung(self):
        result = probe.consume(self.packet)
        self.assertTrue(result["bestanden"])
        self.assertEqual(result["testzahlungen_cent"], 8980)
        self.assertEqual(result["buchungen"], 2)
        self.assertEqual(result["standorte"], ["Nord","Sued"])

    def test_unvollstaendige_uebertragung(self):
        for key in ("snapshot","checksum","journal","receipts"):
            with self.subTest(key=key), self.assertRaises((ValueError, zlib.error)):
                probe.consume(dict(self.packet, **{key:self.packet[key][:-4]}))

    def test_gleiche_summe_abweichende_belege(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "probe.sqlite3"
            file.write_bytes(probe.unpack(self.packet))
            with closing(sqlite3.connect(file)) as conn, conn:
                before = conn.execute("SELECT SUM(amount) FROM fin_invoices WHERE site='Nord'").fetchone()[0]
                conn.execute("UPDATE fin_invoices SET amount=amount+1 WHERE id=2")
                conn.execute("UPDATE fin_invoices SET amount=amount-1 WHERE id=5")
                after = conn.execute("SELECT SUM(amount) FROM fin_invoices WHERE site='Nord'").fetchone()[0]
                self.assertEqual(before, after)
            # Korrekt übertragene Datei mit fachlichem Fehler. Nur der getrennte Vergleich greift.
            data = file.read_bytes()
            packet = dict(self.packet, snapshot=base64.b64encode(zlib.compress(data, 9)).decode(),
                          checksum=hashlib.sha256(data).hexdigest())
            with self.assertRaisesRegex(ValueError, "vor dem Rückspiel"):
                probe.consume(packet)

    def test_groessenlimit_und_zweite_kompressionsfolge(self):
        raw = probe.unpack(self.packet)
        for data in (zlib.compress(bytes(probe.MAX_FILE+1)), zlib.compress(raw, 9)+zlib.compress(b"zwei")):
            with self.assertRaises(ValueError):
                probe.unpack(dict(self.packet, snapshot=base64.b64encode(data).decode()))
