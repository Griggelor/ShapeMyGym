"""Prüft die Auswertung mit künstlichen Protokollen. Kein Hardware- oder Dauerbeleg."""
import json
from pathlib import Path
from types import SimpleNamespace
import unittest

from scripts import paket360 as check


def record():
    lines = ["OK  SHA-256 für 1051 Dateien"]
    for i in range(1,51):
        lines.extend([f"Durchlauf {i} von 50", "OK  Start in 1.000 s",
                      "OK  Lokaler HTTP-Server, Startseite und eingebundene Dateien",
                      "OK  Demo-Anmeldung, Studio, Finanzen, Zutritt, KI und Abmeldung",
                      "OK  Fachabfrage parallel in 0.102 s",
                      f"OK  Abschaltung in 0.{i:03d} s", "OK  Nachprüfung in 0.100 s",
                      "OK  Aufräumen in 0.004 s", "OK  Server beendet und temporäre Daten entfernt"])
    return ("\r\n".join(lines)+"\r\n").encode()


class Abnahme(unittest.TestCase):
    def test_exact_series(self):
        raw = record()
        self.assertEqual(check.readings(raw,1051)["Abschaltung"],dict(p95Ms=48,maxMs=50))
        self.assertEqual(check.readings(raw.replace(b"0.049 s",b"8.000 s"),1051)["Abschaltung"]["maxMs"],8000)
        for source in (raw[:-12],raw + b"\n",raw.replace(b"1051",b"1050"),raw.replace(b"0.049 s",b"8.001 s"),
                       raw.replace(b"Durchlauf 17 ",b"Durchlauf 16 "),raw.replace(b"Abschaltung",b"Start"),
                       raw.replace(b"parallel ",b""),raw.replace(b"Server beendet",b"abgebrochen")):
            with self.assertRaises(check.Rejected):
                check.readings(source,1051)

    def test_mismatch_and_absent_backups(self):
        saved = check.subprocess.run
        try:
            def attempt(change):
                data = dict(continuous72h=True,elapsedMs=259200000,backups=True,samples=8641,maxGapMs=30001)
                first = dict(data,status="VERIFIED")
                second = dict(data,source="a"*64)
                for key in ("elapsedMs","backups","samples","continuous72h"):
                    if key in change:
                        first[key] = change[key]
                second.update(change)
                responses = iter([first,second])
                check.subprocess.run = lambda *a,**k:SimpleNamespace(returncode=0,stdout=json.dumps(next(responses)))
                return check.duration(Path("."),Path("python"),Path("messung"),"a"*64)
            self.assertEqual(attempt({})["samples"],8641)
            for change in (dict(source="f"*64),dict(maxGapMs=29999),dict(backups=False),dict(samples=8640),
                           dict(elapsedMs=259199999),dict(continuous72h=False)):
                with self.assertRaises(check.Rejected):
                    attempt(change)
        finally:
            check.subprocess.run = saved

    def test_missing_or_changed_inventory(self):
        for count in (0,1050,1052):
            with self.assertRaises(check.Rejected):
                check.readings(record(),count)
