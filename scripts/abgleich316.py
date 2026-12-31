"""Vergleicht einen ShapeMyGym-Finanzexport mit einem lokal beschriebenen Fremdjournal."""
import argparse
import csv
from datetime import datetime
import io
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.common import TZ, strict_json
from scripts.monatsabgleich315 import HEADER, SIGN, SITES, MAX_ROWS, Parser, Invalid, compare_records

EXAMPLES = ROOT / "Beispiele" / "Abgleich316"
GYM = ("Standort", "Buchung", "Datum UTC", "Rechnung", "Vertrag", "Periode", "Vorgang",
       "Zahlart", "Soll minus Haben in Cent", "Gebühr in Cent", "Währung", "Zahlungsweg")
GYM_KINDS = {"Erstbeitrag":"beitrag", "Folgebeitrag":"beitrag", "Zahlung":"zahlung",
             "Erstattung":"erstattung", "Gutschrift":"gutschrift", "Widerruf":"gutschrift",
             "Rücklastschrift":"rueckbuchung", "Rückbuchung":"rueckbuchung",
             "Rückbuchung aufgehoben":"aufhebung"}
LINK = ("standort", "monat", "art", "shapemygym", "virtuagym")
CONTROL = ("standort", "monat", "quelle", "anfang_cent", "ende_cent", "buchungen", "gebuehr_cent")
SOURCES = ("shapemygym", "virtuagym")
LABEL = {"shapemygym":"ShapeMyGym", "virtuagym":"Vergleichsjournal", "profil":"Profil",
         "zuordnung":"Zuordnung", "salden":"Salden"}
FIELD_NAMES = {"buchungstag":"Buchungstag", "beleg":"Beleg", "vorgang":"Vorgang",
               "betrag_cent":"Betrag", "gebuehr_cent":"Gebühr"}
OPTIONS = dict(trennzeichen=(";", ",", "\t", "|"), kodierung=("utf-8-sig", "cp1252"),
               datum=("TT.MM.JJJJ", "JJJJ-MM-TT", "UTC"), einheit=("euro_komma","euro_punkt","cent"),
               vorzeichen=("soll_minus_haben", "haben_minus_soll"))


def need(ok, where, reason):
    if not ok:
        raise Invalid(f"{where} – {reason}")


def profile(text):
    try:
        p = strict_json(text)
    except ValueError:
        raise Invalid("Profil – JSON und doppelte Felder prüfen.") from None
    keys = {"version","spalten","standorte","vorgaenge",*OPTIONS}
    need(type(p) is dict and set(p) == keys and type(p["version"]) is int and p["version"] == 1,
         "Profil", "Felder und Version 1 prüfen.")
    for key, allowed in OPTIONS.items():
        need(p[key] in allowed, "Profil", f"Option {key} prüfen.")
    for key in ("spalten", "standorte", "vorgaenge"):
        values = p[key]
        need(type(values) is dict and values and all(isinstance(s, str) and s.strip() == s and
             0 < len(s) <= 128 and s.isprintable() and s[0] not in '+-=@' for pair in values.items() for s in pair),
             "Profil", f"Zuordnung {key} prüfen.")
    need(set(p["spalten"]) == set(HEADER) and len(set(p["spalten"].values())) == len(HEADER),
         "Profil", "Jedes der acht Felder braucht eine eigene Spalte.")
    need(set(p["standorte"].values()) <= set(SITES) and set(p["vorgaenge"].values()) <= set(SIGN),
         "Profil", "Unbekannter Zielstandort oder Zielvorgang.")
    return p


def table(text, label, header, delimiter=";", ordered=True):
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
    try:
        first = tuple(next(reader, ()))
        need(first == header if ordered else len(first)==len(header) and set(first)==set(header),
             label, "Kopfzeile, Spaltennamen und Trennzeichen prüfen.")
        order = [first.index(field) for field in header]
        for row in reader:
            where = f"{label}, Zeile {reader.line_num}"
            need(reader.line_num <= MAX_ROWS+2, where, "Zu viele Zeilen.")
            need(len(row) == len(header) and all(len(s)<=256 and s.isprintable() for s in row),
                 where, "Spaltenzahl, Feldlänge oder Steuerzeichen prüfen.")
            yield reader.line_num, where, [row[i] for i in order]
    except csv.Error:
        raise Invalid(f"{label}, Zeile {reader.line_num} – CSV-Format prüfen.") from None


def day(raw, form, where):
    try:
        if form == "UTC" and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", raw):
            return datetime.fromisoformat(raw[:-1]+"+00:00").astimezone(TZ).date().isoformat()
        if form == "TT.MM.JJJJ" and re.fullmatch(r"[0-9]{2}\.[0-9]{2}\.[0-9]{4}", raw):
            raw = "-".join(reversed(raw.split(".")))
        elif form != "JJJJ-MM-TT":
            raise ValueError
        if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", raw):
            return datetime.fromisoformat(raw).date().isoformat()
    except (ValueError, OverflowError):
        pass
    raise Invalid(f"{where} – Buchungsdatum oder Zeitformat prüfen.")


def number(raw, where, unit="cent", limit=12):
    if unit != "cent":
        sep = "," if unit=="euro_komma" else "."
        need(re.fullmatch(r"-?(0|[1-9][0-9]{0,9})" + re.escape(sep) + "[0-9]{2}", raw),
             where, "Euro ohne Tausendertrennzeichen mit zwei Nachkommastellen angeben.")
        return int(raw.replace(sep, ""))
    need(re.fullmatch(r"0|-?[1-9][0-9]*", raw) and len(raw.lstrip("-")) <= limit,
         where, "Ganzzahl, Vorzeichen und Länge prüfen.")
    return int(raw)


def identifier(value, local=False):
    return re.fullmatch(r"[1-9][0-9]{0,18}" if local else r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", value)


def journal(text, site, month, p=None):
    """Prüft auch die Buchungen außerhalb des Monats vor der Auswahl."""
    local = p is None
    label = LABEL["shapemygym" if local else "virtuagym"]
    rows = (table(text,label,GYM) if local else
            table(text,label,tuple(p["spalten"][name] for name in HEADER),p["trennzeichen"],False))
    seen, selected = set(), {}
    total = fees = before = after = 0
    footer = False
    for line, where, row in rows:
        if local:
            need(not footer, where, "Die Kontrollsumme muss am Ende stehen.")
            location,key,stamp,bill,contract,period,kind,method,value,cost,currency,channel = row
            need(location == site and currency=="EUR", where, "Standort oder Währung prüfen.")
            amount, fee = (number(v,where,limit=17 if key=="Kontrollsumme" else 12) for v in (value,cost))
            if key=="Kontrollsumme":
                need(not any(row[2:8]+row[11:]) and (amount, fee)==(total,fees),
                     where, "ShapeMyGym-Kontrollsumme oder Gebühr stimmt nicht mit allen Einzelzeilen überein.")
                footer = True
                continue
            need(identifier(contract,True) and method in ("","PayPal","Kreditkarte","SEPA")
                 and channel in ("","PayPal","Zahlungsdienst"), where, "ShapeMyGym-Vertrag oder Zahlungsweg prüfen.")
            day(period,"JJJJ-MM-TT",where)
            date = day(stamp,"UTC",where)
            if re.fullmatch(r"(Rückbuchung( aufgehoben)?|Erstattung) [1-9][0-9]*", kind):
                kind = kind.rsplit(" ",1)[0]
            category = GYM_KINDS.get(kind)
        else:
            location,stamp,key,bill,kind,value,cost,currency = row
            need(p["standorte"].get(location)==site and currency=="EUR", where, "Standort oder Währung prüfen.")
            date = day(stamp,p["datum"],where)
            category = p["vorgaenge"].get(kind)
            amount, fee = (number(v,where,p["einheit"]) for v in (value,cost))
            if p["vorzeichen"]=="haben_minus_soll":
                amount = -amount
        need(identifier(key,local) and identifier(bill,local), where, "Buchungs- oder Belegschlüssel prüfen.")
        need(key not in seen, where, "Buchungsschlüssel doppelt.")
        need(category in SIGN, where, "Unbekannter Vorgang. Zuordnung prüfen.")
        need(SIGN[category]*amount>0 and (fee==0 or (category=="zahlung" and 0<fee<=-amount)),
             where, "Betrag, Vorzeichen oder Gebühr prüfen.")
        seen.add(key)
        total += amount
        fees += fee
        if date[:7] == month:
            selected[key] = (line,(date,bill,category,amount,fee))
        elif date[:7] < month:
            before += 1
        else:
            after += 1
    need(not local or footer, label, "Abschließende Kontrollsumme fehlt.")
    return selected, dict(gesamt=len(seen), davor=before, danach=after, monatszeilen=len(selected))


def associate(text, site, month, journals):
    """Nur ausdrücklich gepaarte Kennungen zusammenführen, getrennt für Belege und Buchungen."""
    maps = {s:{"buchung":{}, "beleg":{}} for s in SOURCES}
    keys = {s:{"buchung":set(rows), "beleg":{v[1][1] for v in rows.values()}} for s,rows in journals.items()}
    for line, where, (location,period,kind,gym,other) in table(text,"Zuordnung",LINK):
        need((location,period)==(site,month) and kind in ("buchung","beleg"), where, "Standort, Monat und Art prüfen.")
        need(identifier(gym,True) and identifier(other), where, "Schlüssel prüfen.")
        need(gym in keys["shapemygym"][kind] or other in keys["virtuagym"][kind],
             where, "Kein Eintrag im Monat. Zuordnung veraltet oder falscher Zeitraum.")
        for source,key in zip(SOURCES,(gym,other)):
            lookup = maps[source][kind]
            need(key not in lookup, where, f"{LABEL[source]} mehrfach zugeordnet.")
            lookup[key] = line
    normalized, gaps = {}, {}
    for source, records in journals.items():
        refs, bills = maps[source]["buchung"], maps[source]["beleg"]
        normalized[source] = {}
        missing = []
        for key,(n,(date,bill,kind,amount,fee)) in records.items():
            if key not in refs or bill not in bills:
                missing.append(n)
            # Unterschiedliche Quellen bleiben bei fehlender Zuordnung immer getrennt.
            ref = refs.get(key,(source,key))
            normalized[source][ref] = (n,(date,bills.get(bill,(source,bill)),kind,amount,fee))
        gaps[source] = dict(buchungen=len(keys[source]["buchung"]-refs.keys()),
                            belege=len(keys[source]["beleg"]-bills.keys()),zeilen=missing[:50])
    return normalized,gaps


def controls(text, result):
    checks = {}
    issues = []
    for _,where,(site,month,source,*vals) in table(text,"Salden",CONTROL):
        need((site,month)==(result["standort"],result["monat"]) and source in SOURCES and source not in checks,
             where,"Quelle, Standort und Monat prüfen.")
        opening, closing, count, fee = (number(v,where,limit=17) for v in vals)
        need(count>=0 and fee>=0, where, "Anzahl und Gebühr müssen mindestens null sein.")
        journal = result[source]
        actual = opening+journal["saldo_cent"]
        checks[source] = dict(anfang_cent=opening, ende_cent=closing, berechnet_cent=actual,
                              differenz_cent=actual-closing, anzahl=count, gebuehr_cent=fee)
        for expected, found, field in ((closing,actual,"Endsaldo"),(count,journal["anzahl"],"Buchungsanzahl"),
                                       (fee,journal["gebuehr_cent"],"Gebühren")):
            if expected != found:
                issues.append(f"{LABEL[source]} – {field} weicht ab.")
    need(len(checks)==2,"Salden","Je eine Zeile für beide Quellen angeben.")
    for field,name in (("anfang_cent","Anfangssalden"),("ende_cent","Endsalden")):
        if checks["shapemygym"][field]!=checks["virtuagym"][field]:
            issues.append(f"{name} der beiden Quellen weichen ab.")
    return checks,issues


def compare(texts, site, month):
    need(site in SITES and re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])",month) and month[:4]!="0000",
         "Auswahl","Standort und Monat JJJJ-MM prüfen.")
    journals, selection = {}, {}
    p = profile(texts["profil"])
    for source in SOURCES:
        journals[source], selection[source] = journal(texts[source],site,month,p if source=="virtuagym" else None)
    need(any(journals.values()), "Zeitraum", "In beiden Quellen fehlen Buchungen dieses Monats.")
    paired, gaps = associate(texts["zuordnung"],site,month,journals)
    report = compare_records(paired["virtuagym"],paired["shapemygym"],site,month)
    balances, issues = controls(texts["salden"],report) if "salden" in texts else (None,[])
    report.update(auswahl=selection, ohne_zuordnung=gaps, salden=balances, pruefhinweise=issues,
                  stimmt_ueberein=not issues and not report["abweichungen"])
    return report


def load(paths):
    texts = {}
    seen = set()
    encoding = "utf-8-sig"
    for source in ("profil", "shapemygym", "virtuagym", "zuordnung", "salden"):
        path = paths.get(source)
        if path is None and source=="salden":
            continue
        label = LABEL[source]
        limit = 65536 if source=="profil" else 16*1024*1024
        try:
            need(path.is_file() and path.stat().st_size<=limit, label, "Datei fehlt oder ist zu groß.")
            info = path.stat()
            identity = (info.st_dev, info.st_ino)
            need(identity not in seen,label,"Für jede Quelle eine eigene Datei wählen.")
            seen.add(identity)
            with path.open("rb") as stream:
                raw = stream.read(limit+1)
            need(len(raw)<=limit, label, "Datei zu groß.")
            texts[source] = raw.decode(encoding if source=="virtuagym" else "utf-8-sig")
        except (OSError, UnicodeError):
            raise Invalid(f"{label} – Lesezugriff und Zeichensatz prüfen.") from None
        if source=="profil":
            encoding = profile(texts[source])["kodierung"]
    return texts


def sample(site, fault=False):
    paths = dict(profil=EXAMPLES/"Profil.json", shapemygym=EXAMPLES/f"ShapeMyGym-{site}.txt",
                 virtuagym=EXAMPLES/f"Muster-{site}.txt", zuordnung=EXAMPLES/f"Zuordnung-{site}.txt",
                 salden=EXAMPLES/f"Salden-{site}.txt")
    texts = load(paths)
    if fault:
        # Gleicher Saldo trotz vertauschter Centbeträge in zwei Teilzahlungen.
        texts["virtuagym"] = texts["virtuagym"].replace(";4,00;", ";4,01;").replace(";5,90;", ";5,89;")
    return compare(texts,site,"2026-10")


def euro(n):
    return ("-" if n<0 else "") + f"{abs(n)//100},{abs(n)%100:02d} EUR"


def display(report):
    print(f"\n{report['standort']} · {report['monat']}")
    for source in SOURCES:
        j = report[source]
        sel = report["auswahl"][source]
        g = report["ohne_zuordnung"][source]
        print(f"  {LABEL[source]} · {j['anzahl']} Buchungen · Veränderung {euro(j['saldo_cent'])} · Gebühren {euro(j['gebuehr_cent'])}")
        if sel["davor"] or sel["danach"]:
            print(f"    Außerhalb des Monats liegen {sel['davor']} frühere und {sel['danach']} spätere Buchungen.")
        if g["zeilen"]:
            print(f"    Zuordnung fehlt für {g['buchungen']} Buchungen und {g['belege']} Belege.")
        if report["salden"]:
            s = report["salden"][source]
            print(f"    Anfang {euro(s['anfang_cent'])} · Ende berechnet {euro(s['berechnet_cent'])} · vorgegeben {euro(s['ende_cent'])}")
    if not report["salden"]:
        print("  Anfangs- und Endsalden ungeprüft. Für diese Prüfung --salden angeben.")
    print(f"  Abweichende Buchungen {report['abweichungen']} · Differenz ShapeMyGym minus Vergleich {euro(report['differenz']['saldo_cent'])}")
    for item in report["details"]:
        rows = [f"{LABEL[s]} Zeile {item['zeile_'+s]}" for s in SOURCES if item["zeile_"+s]]
        reason = ", ".join(FIELD_NAMES[k] for k in item["felder"]) or "Buchung oder Zuordnung fehlt"
        print("    "+" · ".join(rows+[reason]))
    if report["abweichungen"]>50:
        print("  Angezeigt werden die ersten 50 Abweichungen.")
    for issue in report["pruefhinweise"]:
        print("  "+issue)
    print("  Geprüfte Daten stimmen überein." if report["stimmt_ueberein"] else "  Bitte Abweichungen klären.")


def dialog():
    print("ShapeMyGym · Monatsabgleich mit Testdaten\n1  Beide Beispiele\n2  Zwei Centfehler je Standort\n3  Eigene lokale Testdateien")
    choice = input("Auswahl [1] ").strip() or "1"
    if choice in ("1","2"):
        return ["--beispiel"] + (["--abweichung"] if choice=="2" else [])
    need(choice=="3","Auswahl","1, 2 oder 3 eingeben.")
    site = input("Standort Nord oder Sued [Nord] ").strip() or "Nord"
    month = input("Monat JJJJ-MM ").strip()
    args = ["--standort",site,"--monat",month]
    print("Dateipfade eintippen oder Dateien einzeln in dieses Fenster ziehen.")
    for source,label in LABEL.items():
        path = input(label+(" (optional)" if source=="salden" else "")+" ").strip().strip('"')
        if path or source!="salden":
            args.extend(["--"+source,path])
    return args


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    parser = Parser(description=__doc__,allow_abbrev=False)
    parser.add_argument("--dialog",action="store_true",help="Interaktive Auswahl")
    parser.add_argument("--beispiel",action="store_true",help="Synthetischen Oktober in beiden Studios prüfen")
    parser.add_argument("--abweichung",action="store_true",help="Im Beispiel gegenläufige Centfehler einsetzen")
    parser.add_argument("--json",action="store_true",help="Bericht für automatisierte Auswertung")
    parser.add_argument("--standort",choices=SITES)
    parser.add_argument("--monat",metavar="JJJJ-MM")
    for source,label in LABEL.items():
        parser.add_argument("--"+source,type=Path,metavar="DATEI",help=label+(" (optional)" if source=="salden" else ""))
    try:
        args = parser.parse_args(dialog() if argv==["--dialog"] else argv)
        paths = {key:getattr(args,key) for key in LABEL if getattr(args,key) is not None}
        if args.dialog:
            parser.error("Dialog separat aufrufen.")
        if args.beispiel:
            if paths or args.monat is not None or args.standort is not None:
                parser.error("Beispiel separat aufrufen.")
            reports = [sample(site,args.abweichung) for site in SITES]
        else:
            if args.abweichung or not args.monat or not args.standort or set(LABEL)-{"salden"}-paths.keys():
                parser.error("Argumente")
            reports = [compare(load(paths),args.standort,args.monat)]
        ok = all(r["stimmt_ueberein"] for r in reports)
        if args.json:
            print(json.dumps(dict(beispiel=args.beispiel,stimmt_ueberein=ok,berichte=reports),indent=2))
        else:
            print("ShapeMyGym · Synthetisches Beispiel" if args.beispiel else "ShapeMyGym · Lokaler Journalvergleich")
            for report in reports:
                display(report)
        return 0 if ok else 1
    except (Invalid,EOFError,KeyboardInterrupt) as exc:
        reason = str(exc) if isinstance(exc,Invalid) else "Eingabe abgebrochen."
        print(json.dumps({"fehler":reason}) if "--json" in argv else reason,file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
