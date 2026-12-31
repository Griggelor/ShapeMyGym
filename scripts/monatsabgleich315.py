"""Vergleicht zwei bereits normalisierte Monatsjournale lokal und nur lesend."""
import argparse
import csv
from datetime import date
import io
import json
from pathlib import Path
import re
import sys


HEADER = ("standort", "buchungstag", "referenz", "beleg", "vorgang", "betrag_cent", "gebuehr_cent", "waehrung")
SITES = ("Nord", "Sued")
SIGN = {"beitrag": 1, "zahlung": -1, "gutschrift": -1, "erstattung": 1,
        "rueckbuchung": 1, "aufhebung": -1}
FIELDS = ("buchungstag", "beleg", "vorgang", "betrag_cent", "gebuehr_cent")
MAX_ROWS = 100_000
MAX_DETAILS = 50
EXAMPLE = """standort;buchungstag;referenz;beleg;vorgang;betrag_cent;gebuehr_cent;waehrung
Nord;2026-12-01;A001;B001;beitrag;4490;0;EUR
Nord;2026-12-02;A002;B001;zahlung;-2000;19;EUR
Nord;2026-12-03;A003;B001;zahlung;-2490;0;EUR
Nord;2026-12-08;A004;B001;rueckbuchung;300;0;EUR
"""


class Invalid(ValueError):
    """Nur feste Feldnamen, Quelle und Zeilennummern zur Ausgabe verwenden."""


def parse(stream, source, site, month):
    reader = csv.reader(stream, delimiter=";", strict=True)
    records = {}

    def check(ok, field):
        if not ok:
            raise Invalid(f"{source}, Zeile {reader.line_num} – {field} prüfen.")

    try:
        check(tuple(next(reader, ())) == HEADER, "Kopfzeile")
        for row in reader:
            check(len(records) < MAX_ROWS, "Zeilenzahl")
            check(len(row) == len(HEADER), "Spaltenzahl")
            location, day, key, bill, kind, amount, fee, currency = row
            check(location == site, "Standort")
            check(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", day) and day[:7] == month, "Monat und Buchungstag")
            try:
                date.fromisoformat(day)
            except ValueError:
                raise Invalid(f"{source}, Zeile {reader.line_num} – ungültiger Kalendertag.") from None
            for value, field in ((key, "Referenz"), (bill, "Beleg")):
                check(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", value), field)
            check(key not in records, "doppelte Referenz")
            check(kind in SIGN, "Vorgang")
            check(currency == "EUR", "Währung")
            check(re.fullmatch(r"-?[1-9][0-9]{0,11}", amount) and int(amount) * SIGN[kind] > 0, "Centbetrag und Vorzeichen")
            check(re.fullmatch(r"0|[1-9][0-9]{0,11}", fee), "Gebühr in Cent")
            check(int(fee) == 0 or (kind == "zahlung" and int(fee) <= -int(amount)), "Zahlungsgebühr")
            records[key] = (reader.line_num, (day, bill, kind, int(amount), int(fee)))
    except (csv.Error, UnicodeError, OSError):
        raise Invalid(f"{source} – Lesefehler, UTF-8 und CSV-Format prüfen.") from None
    if not records:
        raise Invalid(f"{source} – keine Buchungszeilen.")
    return records


def totals(records):
    kinds = {}
    balance = fees = 0
    for _, (_, _, kind, amount, fee) in records.values():
        group = kinds.setdefault(kind, dict(anzahl=0, betrag_cent=0))
        group["anzahl"] += 1
        group["betrag_cent"] += amount
        balance += amount
        fees += fee
    return dict(anzahl=len(records), saldo_cent=balance, gebuehr_cent=fees, je_vorgang=kinds)


def compare(virtuagym, shapemygym, site, month):
    if site not in SITES or not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", month) or month.startswith("0000"):
        raise Invalid("Standort und Monat im Format JJJJ-MM prüfen.")
    left = parse(virtuagym, "Virtuagym", site, month)
    right = parse(shapemygym, "ShapeMyGym", site, month)
    return compare_records(left, right, site, month)


def compare_records(left, right, site, month):
    """Bereits geprüfte Buchungen mit Originalzeilennummern aus beiden Quellen."""
    counts = dict(fehlt_shapemygym=0, fehlt_virtuagym=0, unterschiedlich=0)
    details = []
    # In Dateireihenfolge berichten. Keine Referenzen, Dateinamen oder Einzelbeträge ausgeben.
    for key in dict.fromkeys((*left, *right)):
        n, a = left.get(key, (None, None))
        m, b = right.get(key, (None, None))
        if a == b:
            continue
        issue = "fehlt_shapemygym" if b is None else "fehlt_virtuagym" if a is None else "unterschiedlich"
        counts[issue] += 1
        if len(details) < MAX_DETAILS:
            fields = [k for k, x, y in zip(FIELDS, a, b) if x != y] if a and b else []
            details.append(dict(grund=issue, zeile_virtuagym=n, zeile_shapemygym=m, felder=fields))
    old, new = totals(left), totals(right)
    diff = {k: new[k] - old[k] for k in ("anzahl", "saldo_cent", "gebuehr_cent")}
    return dict(standort=site, monat=month, waehrung="EUR", virtuagym=old, shapemygym=new,
                differenz=diff, abweichungen=sum(counts.values()), gruende=counts, details=details)


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # argparse würde bei Tippfehlern u.a. Namen privater Eingabedateien wiederholen.
        self.exit(2, "Argumente prüfen. Aufruf mit --help anzeigen.\n")


def main(argv=None):
    parser = Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--standort", choices=SITES)
    parser.add_argument("--monat", metavar="JJJJ-MM")
    parser.add_argument("--virtuagym", type=Path, metavar="CSV")
    parser.add_argument("--shapemygym", type=Path, metavar="CSV")
    parser.add_argument("--beispiel", action="store_true", help="Nur synthetische Daten mit einer Centabweichung")
    args = parser.parse_args(argv)
    params = (args.virtuagym, args.shapemygym, args.standort, args.monat)
    if (args.beispiel and any(params)) or (not args.beispiel and not all(params)):
        parser.error("Optionen")
    try:
        if args.beispiel:
            result = compare(io.StringIO(EXAMPLE), io.StringIO(EXAMPLE.replace(";300;", ";301;")), "Nord", "2026-12")
        else:
            for path in (args.virtuagym, args.shapemygym):
                if not path.is_file() or path.stat().st_size > 16 * 1024 * 1024:
                    raise Invalid("Zwei lesbare reguläre Dateien bis je 16 MiB angeben.")
            if args.virtuagym.samefile(args.shapemygym):
                raise Invalid("Zwei verschiedene Dateien angeben.")
            with args.virtuagym.open(encoding="utf-8-sig", newline="") as a, args.shapemygym.open(encoding="utf-8-sig", newline="") as b:
                result = compare(a, b, args.standort, args.monat)
    except (Invalid, OSError, UnicodeError) as exc:
        reason = str(exc) if isinstance(exc, Invalid) else "Eingabedateien und Leserechte prüfen."
        print(json.dumps(dict(fehler=reason)), file=sys.stderr)
        return 2
    print(json.dumps(dict(beispiel=args.beispiel, **result), indent=2))
    return int(result["abweichungen"] > 0)


if __name__ == "__main__":
    sys.exit(main())
