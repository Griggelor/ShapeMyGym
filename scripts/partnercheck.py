"""Gezielte Offline-Abnahme von Studio und Gegenstellen. Keine Anmeldedaten notwendig."""
import argparse
import json
from pathlib import Path
import sys
import time
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.link_protocol import SIM_VERSION, MANAGER_VERSION

GROUPS = (
    ("Anfragen aus 3.3", ["test_partner_equivalence"]),
    ("Wellpass und Testkarten", ["test_wellpass34.Protocol.test_wire_equivalence","test_wellpass_dynamic"]),
    ("Mollie, Rückbuchung und Aufhebung", ["test_mollie_roundtrip",
        "test_mollie34.Profile.test_equivalent_refund_paths","test_mollie34.Profile.test_equivalent_chargeback_paths"]),
    ("SEPA-Mandate", ["test_protocols34.Mandates"]),
    ("Magicline-Testformat", ["test_protocols34.Callback"]),
    ("Rollen, Konten und Wiederanlauf", ["test_protocols34.Profile"]),
    ("Kapri CLOUD", ["test_kapri34.KapriProbe","test_kapri34.ManagerAccess"]),
    ("HTTP-Testprofil", ["test_partner_https"]),
)


def run(quiet):
    rows=[]
    for title, items in GROUPS:
        started=time.monotonic()
        result=unittest.TestResult()
        suite=unittest.defaultTestLoader.loadTestsFromNames(["tests."+i for i in items])
        suite.run(result)
        ok=(result.wasSuccessful() and not result.skipped and not result.expectedFailures and result.testsRun>0)
        failed=[test.id().split(".")[-1] for test,_ in result.failures+result.errors+result.skipped]
        rows.append(dict(group=title,tests=result.testsRun,passed=ok,failed=failed,
                         durationMs=round((time.monotonic()-started)*1000)))
        if not quiet:
            print(("OK" if ok else "PRÜFEN")+f" · {title} · {result.testsRun} Tests",flush=True)
            for name in failed:print("  "+name)
    return dict(passed=all(r["passed"] for r in rows),tests=sum(r["tests"] for r in rows),
                manager=MANAGER_VERSION,simulator=SIM_VERSION,external=False,groups=rows)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json",action="store_true",help="Strukturierter Bericht ohne Identitäten oder Geschäftsdaten")
    args=parser.parse_args()
    if not args.json:print("Partnerprüfung · lokal mit temporären Daten. Keine Abnahme beim Anbieter.",flush=True)
    report=run(args.json)
    if args.json:print(json.dumps(report,indent=2))
    else:print(f"{report['tests']} Tests · "+("bestanden" if report["passed"] else "Fehler, bitte Selbsttest starten"))
    sys.exit(0 if report["passed"] else 1)
