"""Verteilt die reguläre unittest-Sammlung modulweise auf unabhängige Runner."""
import argparse
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def partition(suite, index, total):
    """Einsbasierte Gruppennummer. Die Modulreihenfolge entspricht der üblichen Discovery."""
    if not 1 <= index <= total:
        raise ValueError("Gruppennummer außerhalb des gültigen Bereichs")
    return unittest.TestSuite(list(suite)[index - 1::total])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gruppe", type=int)
    parser.add_argument("anzahl", type=int)
    args = parser.parse_args()
    if not 1 <= args.gruppe <= args.anzahl:
        parser.error("Die Gruppe muss zwischen 1 und der Gesamtzahl der Gruppen liegen.")
    all_tests = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
    selected = partition(all_tests, args.gruppe, args.anzahl)
    if not selected.countTestCases():
        parser.error("Keine Tests in dieser Gruppe.")
    print(f"Gruppe {args.gruppe}/{args.anzahl} · {selected.countTestCases()} "
          f"von {all_tests.countTestCases()} Tests", flush=True)
    result = unittest.TextTestRunner(verbosity=2).run(selected)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
