"""Startet je Standort eine isolierte HTTP-Probe ohne externe Geräte."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.common import SITES
from app.kapri_probe import run_probe


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--standort", choices=SITES, help="ohne Auswahl beide Studios prüfen")
    parser.add_argument("--json", action="store_true", help="Prüfbericht als JSON ausgeben")
    args = parser.parse_args()
    reports = []
    for site in ((args.standort,) if args.standort else SITES):
        try:
            reports.append(run_probe(site))
        except Exception:
            # Fehler aus HTTP, lokalen Dateien und Testdaten nie ungefiltert ausgeben.
            reports.append({"site": site, "passed": False, "messages": None,
                            "checks": [{"name": "Abbruch", "passed": False,
                                        "detail": "Lokalen HTTP-Zugriff und temporären Ordner prüfen."}]})
    ok = all(item["passed"] for item in reports)
    if args.json:
        print(json.dumps({"passed": ok, "sites": reports}, ensure_ascii=True))
    else:
        print("Kapri CLOUD · lokale Testgeräte und temporäre Verwaltung")
        for report in reports:
            print("\n" + report["site"])
            for check in report["checks"]:
                print("  " + ("OK" if check["passed"] else "FEHLER") +
                      "  " + check["name"] + " · " + check["detail"])
            print(f"{len(report['checks'])} Prüfungen · {report['messages']} HTTP-Anfragen")
        print("\n" + ("Probe bestanden" if ok else "Probe fehlgeschlagen"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
