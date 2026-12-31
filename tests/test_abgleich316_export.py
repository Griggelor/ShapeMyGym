"""Echte ShapeMyGym-Exportfunktion gegen ein unabhängig vorgegebenes Soll. Nur Testdaten."""
from contextlib import closing
import csv
import io
from pathlib import Path
import tempfile
import unittest

from app import finance, mollie_journal, studio
from app.common import sim_time, SITES
from app.db import setup, connect, ROOT


def journal(site):
    """Prüft einen vollständigen Monat samt Buchungen vor und nach dem Zeitfenster."""
    ctx = dict(site=site, role="admin", user="Test", member_id=None)
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "probe.sqlite3"
        setup(path, demo=False)
        with closing(connect(path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            for day in range(32):
                date = f"2026-10-{day:02d}" if day else "2026-09-30"
                instant = "02:30" if day == 25 else "00:15"
                with sim_time(date+"T"+instant):
                    mid = studio.create_member(db, site, dict(name="Probe", birth="1990-01-01",
                                                email=f"test{day}@example.invalid"))
                    bill = studio.open_contract(db, ctx, dict(member_id=mid, confirm="yes",
                                    tariff_id=7 if site=="Nord" else 17, request_id=f"tag-{day}"))["invoice_id"]
                    def pay(cents=990, fee=0):
                        return finance.handle(db, ctx, "pay", dict(invoice_id=bill, method="card",
                                              amount=cents, fee=fee))["attempt_id"]
                    if day == 0:
                        continue
                    if day == 4:
                        pay(400, 15)
                        pay(590, 4)
                    elif day == 7:
                        finance.handle(db, ctx, "cancel", dict(invoice_id=bill))
                    elif day == 8:
                        finance.handle(db, ctx, "refund", dict(attempt_id=pay()))
                    elif day in (9, 20):
                        attempt = pay()
                        value = 250 if day == 9 else 990
                        previous = {"chb_test": value}
                        mollie_journal.record(db, ctx, attempt, {}, previous)
                        if day == 9:
                            mollie_journal.record(db, ctx, attempt, previous, {"chb_test": -value})
                    elif day == 10:
                        pay(700)
                    elif day == 15:
                        trial = finance.handle(db, ctx, "start", dict(invoice_id=bill, method="card"))
                        finance.handle(db, ctx, "finish", dict(attempt_id=trial["attempt_id"], result="failed"))
                    elif day == 31:
                        with sim_time("2026-11-01T00:01"):
                            pay()
                    else:
                        with sim_time(date+"T"+instant, fold=int(day==25)):
                            pay()
            return finance.handle(db, ctx, "export", {})["csv"]


def scenario(site):
    export = journal(site)
    lines = list(csv.reader(io.StringIO(export[1:]), delimiter=";"))
    # Bei der Herstellung der Beispiele ist die Reihenfolge der selbst erzeugten IDs bekannt.
    other = ["Filiale;Tag;Posten;Rechnung;Art;Wert;Kosten;ISO"]
    mapping = ["standort;monat;art;shapemygym;virtuagym"]
    amount = 0
    prefix = site[0]
    for day in range(1, 32):
        def event(kind, cents, fee=0):
            nonlocal amount
            amount += cents
            key = prefix + "K" + str(len(other))
            def euro(n):
                return ("-" if n<0 else "")+f"{abs(n)//100},{abs(n)%100:02d}"
            mapping.append(f"{site};2026-10;buchung;{len(other)+1};{key}")
            other.append(f"{prefix};{day:02d}.10.2026;{key};{prefix}R{day};{kind};{euro(-cents)};{euro(fee)};EUR")
        mapping.append(f"{site};2026-10;beleg;{day+1};{prefix}R{day}")
        event("Anforderung", 990)
        if day == 4:
            event("Eingang", -400, 15)
            event("Eingang", -590, 4)
        elif day == 7:
            event("Korrektur", -990)
        elif day not in (15, 31):
            event("Eingang", -700 if day == 10 else -990)
        if day == 8:
            event("Auszahlung", 990)
        if day in (9, 20):
            event("Rückgabe", 250 if day == 9 else 990)
        if day == 9:
            event("Aufhebung", -250)
    assert len(lines) == len(other)+3
    controls = ["standort;monat;quelle;anfang_cent;ende_cent;buchungen;gebuehr_cent"]
    for source in ("shapemygym", "virtuagym"):
        controls.append(f"{site};2026-10;{source};990;{990+amount};{len(other)-1};19")
    return {"ShapeMyGym": export, "Muster": "\n".join(other)+"\n", "Zuordnung":"\n".join(mapping)+"\n",
            "Salden":"\n".join(controls)+"\n"}


class Exports(unittest.TestCase):
    def test_examples_are_actual_exports(self):
        for site in SITES:
            for name, content in scenario(site).items():
                with self.subTest(site=site, source=name):
                    path = ROOT/"Beispiele"/"Abgleich316"/f"{name}-{site}.txt"
                    self.assertEqual(path.read_text(encoding="utf-8"), content.replace("\r\n","\n"))
